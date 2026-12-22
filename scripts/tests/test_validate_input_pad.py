"""Small positive and mutation tests for the input pad topology contract."""
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_input_pad import validate


def make_xml():
    root = ET.Element("export")
    comps = ET.SubElement(root, "components")
    nets = ET.SubElement(root, "nets")
    conn = {}

    def add(ref, value, pinmap, dnp=False):
        c = ET.SubElement(comps, "comp", ref=ref)
        ET.SubElement(c, "value").text = value
        if dnp:
            ET.SubElement(c, "property", name="dnp")
        for idx, name in enumerate(pinmap, 1):
            if name not in conn:
                conn[name] = ET.SubElement(nets, "net", name="/"+name)
            ET.SubElement(conn[name], "node", ref=ref, pin=str(idx))

    for channel in range(1, 5):
        h = f"CH{channel}_"
        p, n, op, on = [h+x for x in ("RAW_P", "RAW_N", "OUT_P", "OUT_N")]
        a, b, c, d = [h+x for x in ("T12_P", "T12_N", "T20_P", "T20_N")]
        add(f"J{channel}", "WING", [p,n,op,on,"AGND"])
        add(f"J{channel+4}", "MODE", [op,on,p,n,op,on,a,b,op,on,c,d])
        base = 6*(channel-1)
        for offset, value, pins in [(1,"8.25k",[p,a]),(2,"1.69k",[a,c]),(3,"1.13k",[c,"AGND"]),
                                    (4,"8.25k",[n,b]),(5,"1.69k",[b,d]),(6,"1.13k",[d,"AGND"])]:
            add(f"R{base+offset}", value, pins)
        add(f"C{2*channel-1}", "100p DNP", [op,"AGND"], True)
        add(f"C{2*channel}", "100p DNP", [on,"AGND"], True)
    return root


class TestInputPad(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"net.xml"
        self.root = make_xml()

    def check(self):
        ET.ElementTree(self.root).write(self.path)
        return validate(self.path)

    def test_good(self):
        self.assertEqual(self.check()["components"], 40)

    def test_incorrect_resistance(self):
        self.root.find("./components/comp[@ref='R1']/value").text = "10k"
        with self.assertRaises(ValueError):
            self.check()

    def test_disconnected_pin(self):
        net = self.root.find("./nets/net[@name='/CH1_RAW_P']")
        net.remove(net.find("node[@ref='R1']"))
        with self.assertRaises(ValueError):
            self.check()

    def test_rf_cap_must_be_dnp(self):
        c = self.root.find("./components/comp[@ref='C1']")
        c.remove(c.find("property"))
        with self.assertRaises(ValueError):
            self.check()


if __name__ == "__main__":
    unittest.main()
