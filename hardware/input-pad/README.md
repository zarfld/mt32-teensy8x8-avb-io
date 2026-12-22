# Input pad — four-channel Rev A schematic candidate

Tracked in [issue #9](https://github.com/zarfld/mt32-teensy8x8-avb-io/issues/9).
See the [design notes](../../docs/input-pad-design.md) before connecting
anything. The [editable schematic](kicad/input-pad.kicad_sch) opens in
KiCad 10.0.8. The schematic is a bench candidate, not an ordered or routed
PCB, and its values are preliminary. Complete PCB validation deliberately
cannot pass until layout is implemented.

The [BOM](bom.csv) uses axial THT resistors and 2.54 mm headers for manual
assembly, with optional RF capacitors DNP. No active ICs or additional
power rails. Use exactly one mode-link pair per channel, initially −20 dB.
Keep the existing TRS wing coupling capacitors and bleeders. The connector
is a wired harness proposal, not a direct plug-in mechanical verification.

Run the model with `python3 hardware/input-pad/calculate_pad.py`.
For local schematic checks:

```sh
kicad-cli sch erc --exit-code-violations -o /tmp/input-pad-erc.rpt hardware/input-pad/kicad/input-pad.kicad_sch
kicad-cli sch export netlist --format kicadxml -o /tmp/input-pad.xml hardware/input-pad/kicad/input-pad.kicad_sch
python3 scripts/validate_input_pad.py --root . --project hardware/input-pad/kicad/input-pad --netlist /tmp/input-pad.xml --report /tmp/input-pad-topology.json
```

PCB routing, XLR/Combo harness qualification, component and mode-selector
selection, verified input levels, CMRR and protection/fault tests are open.
No phantom support. Do not fabricate from this schematic phase.
