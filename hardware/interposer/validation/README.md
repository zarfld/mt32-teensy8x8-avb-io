# Interposer verification gates

These checks implement the reference and digital-design validation stage. They are not a manufacturing or power-up release. All existing physical verification prerequisites remain applicable.

## Execution

The [repository-wide PCB CI](../../../docs/pcb-validation.md) runs automatically on every push and pull request. This board is registered as `mt32-interposer` in the [central registry](../../pcb-projects.json). GitHub builds the test matrix and executes the reference and native checks without any manual invocation.

The shared runner pins KiCad 10.0.8, runs ERC, DRC with zone refill and schematic parity, exports the XML netlist, and dispatches the interposer-specific assertions. Reports and logs are uploaded under this project's own artifact names. All prior fail-closed behavior and physical verification requirements remain unchanged.

## Contract and design binding

- [contract.json](contract.json) records the source-side reference pinout for all FFC contacts, the candidate logical signal paths, upstream Rev M codec connectivity and nominal Teensy 4.0 socket geometry. The contract also sets `max_copper_layers` to 2 for this board. The existing candidate CSV is retained and independently cross-checked against the reference data. CSV aliases are explicitly identified; physical verification flags are not promoted.
- [design-binding.json](design-binding.json) now binds the actual revision A candidate references and pad identifiers. It does not confirm the physical mating assembly.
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
| TC-LAYER-001 | Enabled native copper layer inventory does not exceed the contract maximum of two | Digital |
| Native ERC | All severities and ignored-rule audit | Digital |
| Native DRC | Refilling, clearance, shorts and missing copper | Digital |
| Native parity | Schematic and PCB consistency | Digital |
| Mechanical collision, cable orientation, logic levels, timing, power-up and codec initialization | Reviewed CAD/physical evidence | Not proven by CI |

A missing project, schematic, board or binding is not a pass. The revision A design now supplies all native KiCad files. If these or any required bindings are removed, the native gate is RED/BLOCKED. If a schematic alone is present, ERC and XML export still run; PCB and parity remain blocked. A green native gate after implementation means the digital candidate checks passed; it never waives the remaining [bring-up requirements](../../../docs/bringup-plan.md).

The validator tests intentionally use synthetic inputs to demonstrate detection of invalid connections, geometry, malformed/absent data and suppressed rules. They are not physical measurements and are not a substitute for testing the actual KiCad design. The upstream pin-map checks demonstrate documentary consistency. The additional reference-planar-cad test compares all 28 actual Rev M MC1 CAD pad centers and checks the nominal outline; vertical fit and hardware remain unverified.
