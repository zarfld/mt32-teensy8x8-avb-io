"""Synthetic fixture tests, including deliberate faults; not interposer hardware evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate_interposer as v
import run_kicad_checks as native


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.c = v.contract(v.ROOT)
        self.rows = [[("J2", str(i)) for i in range(1, 15)], [("J2", str(i)) for i in range(15, 29)]]
        names = {s["socket"] for s in self.c["reference"]["signals"]} | {"GND","AGND","VIN","3.3V"}
        self.mapping = {name: self.rows[i][j] for i, r in enumerate(self.c["candidate_geometry_mm"]["socket_logical_rows"])
                        for j, name in enumerate(r) if name in names}
        self.b = {"ffc_ref": "J1", "ffc_footprint": "Fixture:FFC", "ffc_mounting_pads": []}
        self.nets = [[("J1", str(s["ffc"])), self.mapping[s["socket"]]] for s in self.c["reference"]["signals"]]
        self.nets.append([("J1", str(i)) for i, n in enumerate(self.c["reference"]["mt32_nets_by_pad"], 1) if n == "GND"]
                         + [self.mapping[g] for g in self.c["reference"]["grounds"]])
        self.xml = self.root/"test.xml"
        self.pcb = self.root/"test.kicad_pcb"

    def write_xml(self):
        doc = ET.Element("export")
        comps = ET.SubElement(doc, "components")
        libs = ET.SubElement(doc, "libparts")
        for ref, count in (("J1", 30), ("J2", 28)):
            comp = ET.SubElement(comps, "comp", ref=ref)
            ET.SubElement(comp, "libsource", lib="fixture", part=ref)
            lib = ET.SubElement(libs, "libpart", lib="fixture", part=ref)
            pins = ET.SubElement(lib, "pins")
            for i in range(1, count+1):
                ET.SubElement(pins, "pin", num=str(i))
        nets = ET.SubElement(doc, "nets")
        for i, group in enumerate(self.nets):
            net = ET.SubElement(nets, "net", name=f"N{i}")
            for ref, pin in group:
                ET.SubElement(net, "node", ref=ref, pin=pin)
        ET.ElementTree(doc).write(self.xml, encoding="utf-8")

    def connectivity(self):
        self.write_xml()
        v.check_connectivity(self.c, self.b, self.mapping, self.rows, self.xml)

    def geometry(self, pitch=0.5, row_spacing=15.24, socket_pitch=2.54, footprint="Fixture:FFC"):
        # Synthetic flat footprints; used only by the geometry parser unit tests.
        fp = lambda ref, name, pads: f'(footprint "{name}" (at 0 0) (layer "F.Cu") (property "Reference" "{ref}") ' + " ".join(
            f'(pad "{i}" smd rect (at {x} {y}) (size 0.2 0.2) (layers "F.Cu"))' for i, x, y in pads) + ")"
        self.pcb.write_text("(kicad_pcb " + fp("J1", footprint, [(i, (i-1)*pitch, 60) for i in range(1,31)]) +
                            fp("J2", "Fixture:Socket", [(i, 0 if i<=14 else row_spacing, ((i-1)%14)*socket_pitch) for i in range(1,29)]) + ")")
        v.check_geometry(self.c, self.b, self.rows, self.pcb)

    def test_correct_candidate_connectivity(self):
        self.connectivity()

    def test_swapped_audio_data(self):
        self.nets[0][1], self.nets[1][1] = self.nets[1][1], self.nets[0][1]
        with self.assertRaisesRegex(v.ValidationError, "TC-PIN"):
            self.connectivity()

    def test_missing_mclk(self):
        del self.nets[4]
        with self.assertRaisesRegex(v.ValidationError, "TC-PIN-005"):
            self.connectivity()

    def test_short_between_signals(self):
        self.nets[0] += self.nets.pop(1)
        with self.assertRaisesRegex(v.ValidationError, "TC-PIN"):
            self.connectivity()

    def test_5v_connected_to_socket_vin(self):
        self.nets.append([("J1", "1"), self.mapping["VIN"]])
        with self.assertRaisesRegex(v.ValidationError, "TC-PWR/NC"):
            self.connectivity()

    def test_3v3_connected_to_socket_supply(self):
        self.nets.append([("J1", "3"), self.mapping["3.3V"]])
        with self.assertRaisesRegex(v.ValidationError, "TC-PWR/NC"):
            self.connectivity()

    def test_supply_to_supply_short(self):
        self.nets.append([("J1", "1"), ("J1", "3")])
        with self.assertRaisesRegex(v.ValidationError, "TC-PWR/NC"):
            self.connectivity()

    def test_unused_gpio_connected(self):
        self.nets.append([("J1", "5"), ("J2", "28")])
        with self.assertRaisesRegex(v.ValidationError, "TC-PWR/NC"):
            self.connectivity()

    def test_missing_ground(self):
        self.nets[-1].pop(0)
        with self.assertRaisesRegex(v.ValidationError, "TC-GND"):
            self.connectivity()

    def test_missing_schematic_pin(self):
        self.write_xml()
        xml = ET.parse(self.xml)
        pins = xml.getroot().find("./libparts/libpart/pins")
        pins.remove(pins.find("pin[@num='30']"))
        xml.write(self.xml)
        with self.assertRaises(v.ValidationError):
            v.check_connectivity(self.c, self.b, self.mapping, self.rows, self.xml)

    def test_missing_netlist(self):
        with self.assertRaises(FileNotFoundError):
            v.check_connectivity(self.c, self.b, self.mapping, self.rows, self.xml)

    def test_malformed_netlist(self):
        self.xml.write_text("<broken")
        with self.assertRaises(ET.ParseError):
            v.check_connectivity(self.c, self.b, self.mapping, self.rows, self.xml)

    def test_nominal_geometry(self):
        self.geometry()

    def test_two_layer_limit_passes(self):
        self.pcb.write_text('(kicad_pcb (layers (0 "F.Cu" signal) (2 "B.Cu" signal) (5 "F.SilkS" user)))')
        self.assertEqual(v.check_layer_limit(self.c, self.pcb), ["F.Cu", "B.Cu"])

    def test_four_layer_limit_fails(self):
        self.pcb.write_text('(kicad_pcb (layers (0 "F.Cu" signal) (4 "In1.Cu" signal) (6 "In2.Cu" signal) (2 "B.Cu" signal)))')
        with self.assertRaisesRegex(v.ValidationError, "TC-LAYER-001"):
            v.check_layer_limit(self.c, self.pcb)

    def test_missing_layer_inventory_fails(self):
        self.pcb.write_text('(kicad_pcb (layers (5 "F.SilkS" user)))')
        with self.assertRaisesRegex(v.ValidationError, "TC-LAYER-001"):
            v.check_layer_limit(self.c, self.pcb)

    def test_wrong_ffc_pitch(self):
        with self.assertRaisesRegex(v.ValidationError, "TC-MECH-003"):
            self.geometry(pitch=1.0)

    def test_wrong_ffc_footprint(self):
        with self.assertRaisesRegex(v.ValidationError, "TC-MECH-003"):
            self.geometry(footprint="Fixture:Wrong")

    def test_wrong_row_spacing(self):
        with self.assertRaisesRegex(v.ValidationError, "TC-MECH-002"):
            self.geometry(row_spacing=17.78)

    def test_mirrored_rows(self):
        with self.assertRaisesRegex(v.ValidationError, "mirrored"):
            self.geometry(row_spacing=-15.24)

    def test_wrong_socket_binding(self):
        d = self.root/v.VALIDATION
        d.mkdir(parents=True)
        binding = dict(self.b, schema_version=1, status="DESIGN_BOUND",
                       socket_pads={k: list(p) for k,p in self.mapping.items()},
                       socket_rows=[[list(p) for p in row] for row in self.rows])
        (d/"design-binding.json").write_text(json.dumps(binding))
        v.bindings(self.root, self.c)
        binding["socket_pads"]["D7"], binding["socket_pads"]["D8"] = binding["socket_pads"]["D8"], binding["socket_pads"]["D7"]
        (d/"design-binding.json").write_text(json.dumps(binding))
        with self.assertRaisesRegex(v.ValidationError, "TC-MECH-004"):
            v.bindings(self.root, self.c)

    def test_wrong_socket_pitch(self):
        with self.assertRaisesRegex(v.ValidationError, "TC-MECH-001"):
            self.geometry(socket_pitch=2.0)

    def test_unresolved_binding(self):
        d = self.root/v.VALIDATION
        d.mkdir(parents=True)
        (d/"design-binding.json").write_text(json.dumps({"schema_version": 1, "status": "UNRESOLVED"}))
        with self.assertRaisesRegex(v.ValidationError, "BLOCKED"):
            v.bindings(self.root, self.c)



class Reports(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"report.json"
        self.drc = {"kicad_version": native.VERSION, "included_severities": ["error","warning","exclusion"],
                    "ignored_checks": [], "violations": [], "unconnected_items": [], "schematic_parity": []}

    def check(self, data, kind="drc"):
        self.path.write_text(json.dumps(data))
        native.check_report(self.path, kind)

    def test_clean_report(self):
        self.check(self.drc)

    def test_unconnected_track(self):
        self.drc["unconnected_items"] = [{"type": "unconnected_items"}]
        with self.assertRaises(v.ValidationError):
            self.check(self.drc)

    def test_parity_mismatch(self):
        self.drc["schematic_parity"] = [{"type": "net_conflict"}]
        with self.assertRaises(v.ValidationError):
            self.check(self.drc)

    def test_short(self):
        self.drc["violations"] = [{"type": "shorting_items"}]
        with self.assertRaises(v.ValidationError):
            self.check(self.drc)

    def test_missing_json_collection(self):
        del self.drc["unconnected_items"]
        with self.assertRaises(KeyError):
            self.check(self.drc)

    def test_suppressed_rule(self):
        self.drc["ignored_checks"] = [{"key": "shorting_items"}]
        with self.assertRaisesRegex(v.ValidationError, "ignored rules"):
            self.check(self.drc)

    def test_omitted_warning_severity(self):
        self.drc["included_severities"] = ["error"]
        with self.assertRaises(v.ValidationError):
            self.check(self.drc)

    def test_erc_violation(self):
        erc = {k: self.drc[k] for k in ("kicad_version","included_severities","ignored_checks")}
        erc["sheets"] = [{"violations": [{"type": "pin_not_connected"}]}]
        with self.assertRaises(v.ValidationError):
            self.check(erc, "erc")

    def test_empty_erc_report_fails(self):
        erc = {k: self.drc[k] for k in ("kicad_version","included_severities","ignored_checks")}
        erc["sheets"] = []
        with self.assertRaises(v.ValidationError):
            self.check(erc, "erc")


if __name__ == "__main__":
    unittest.main()
