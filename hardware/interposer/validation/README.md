# Interposer verification gates

These checks implement the reference and digital-design validation stage. They are not a manufacturing or power-up release. All existing physical verification prerequisites remain applicable.

## Execution

GitHub Actions runs [pcb-validation.yml](../../../.github/workflows/pcb-validation.yml) on every push and pull request. The workflow has three independent jobs:

- Validator tests, including synthetic negative fixtures.
- Reference validation against the two upstream submodules at their Gitlink revisions and the existing candidate CSV.
- Native KiCad checks, candidate connectivity assertions and nominal PCB geometry checks.

KiCad 10.0.8 is the CI baseline (official image `kicad/kicad:10.0.8`; version checked at execution). Use the same version locally. The [KiCad 10 CLI manual](https://docs.kicad.org/10.0/en/cli/cli.html) documents the ERC, DRC, zone refill, schematic parity and XML export commands.

From the repository root on Windows (with Python and KiCad CLI on PATH) or Linux:

```powershell
git submodule update --init external/joyned_mt32-evk external/Teensy8x8AudioBoard
python -m unittest discover -s scripts/tests -v
python scripts/validate_interposer.py reference --report output/pcb-validation/reference/summary.json
python scripts/run_kicad_checks.py
```

On Linux with Docker, use `python3 scripts/run_kicad_checks.py --docker` for the pinned image instead. Build output is ignored in Git and uploaded by CI, including failure logs and JSON reports. The native runner validates both warning and error severities and checks exclusions; any reported violation fails the gate. The small default ignored-rule allowlist is taken from KiCad 10.0.8; additional ignored rules fail. No manufacturing exports are made.

## Contract and design binding

- [contract.json](contract.json) records the source-side reference pinout for all FFC contacts, the candidate logical signal paths, upstream Rev M codec connectivity and nominal Teensy 4.0 socket geometry. The existing candidate CSV is retained and independently cross-checked against the reference data. CSV aliases are explicitly identified; physical verification flags are not promoted.
- [design-binding.json](design-binding.json) starts deliberately unresolved. Once the candidate architecture is agreed and actual schematic and footprints exist, bind the actual references and pad identifiers. Do not populate this file from a guess or copy unrelated fixture IDs.
- The initial check profile is the direct passive, socket-replacement candidate from the [preflight](../reference-design-preflight.md), with all FFC power and unused pins isolated. This is a conservative test profile, not approval of the architecture. A reviewed extension is necessary for intentional resistor/buffer paths, alternative connector architectures or optional power links.

The binding schema is version 1. Set the status to `DESIGN_BOUND` only after defining the design-side endpoints. It does not assert physical verification.

| Field | Meaning |
| --- | --- |
| `ffc_ref` | Actual schematic/PCB connector reference |
| `ffc_footprint` | Exact footprint library identifier selected for the design |
| `ffc_mounting_pads` | Optional list of named, electrically isolated non-signal mounting pads |
| `socket_pads` | Logical names D7, D8, D18-D23, GND, AGND, VIN and 3.3V, each mapped to an actual [reference, pad number] pair |
| `socket_rows` | Two arrays of 14 actual [reference, pad number] pairs in physical order, both from the USB end, top view: left row then right row |

Use the [PJRC Teensy 4.0 pinout card](https://www.pjrc.com/teensy/card10a_rev2_web.pdf) and pinned AudioBoard data to map socket positions. Each binding is checked against the nominal top-view pin order; the geometry checker rejects mirror, pitch and row-spacing mismatches. Cable contact orientation and mechanical clearance still need separate reference and physical verification. The provisional coordinate tolerance (0.05 mm) is a CAD consistency threshold, not a component tolerance or fit guarantee.

## Acceptance and evidence

| Check | Evidence | Stage |
| --- | --- | --- |
| Reference pinout and codec nets | Reference JSON and Gitlink revisions | Candidate |
| TC-PIN-001 through TC-PIN-008 | XML netlist endpoints | Candidate |
| TC-GND-001 | Reference GND contacts and both socket grounds | Candidate |
| TC-PWR/NC | No supply or unused-interface pad shares a net | Initial passive candidate |
| TC-MECH-001/002/003/004 | Pad inventory, nominal pitch, row spacing, footprint identity, position and handedness | Candidate |
| Native ERC | All severities and ignored-rule audit | Digital |
| Native DRC | Refilling, clearance, shorts and missing copper | Digital |
| Native parity | Schematic and PCB consistency | Digital |
| Mechanical collision, cable orientation, logic levels, timing, power-up and codec initialization | Reviewed CAD/physical evidence | Not proven by CI |

A missing project, schematic, board or binding is not a pass. Before design work, the native gate is intentionally RED/BLOCKED. If a schematic alone is present, ERC and XML export still run; PCB and parity remain blocked. A green native gate after implementation means the digital candidate checks passed; it never waives the remaining [bring-up requirements](../../../docs/bringup-plan.md).

The validator tests intentionally use synthetic inputs to demonstrate detection of invalid connections, geometry, malformed/absent data and suppressed rules. They are not physical measurements and are not a substitute for testing the actual KiCad design. The initial reference checks demonstrate documentary consistency only.
