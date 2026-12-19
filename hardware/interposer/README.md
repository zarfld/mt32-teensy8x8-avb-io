# Interposer

This directory contains design files for the custom MT32 FFC to Teensy8x8AudioBoard interposer.

## Purpose

Revision A is a passive Teensy 4.0 socket-replacement adapter PCB candidate that:

- Connects the JOYNED MT32 30-pin FFC system connector to the Teensy8x8AudioBoard MC1 socket footprint.
- Routes TDM/I2S audio clocks and data (MCLK, BCLK, LRCK, DI, DO).
- Routes I2C control bus (SDA, SCL) for codec initialisation.
- Routes codec reset / GPIO signal.
- Routes common ground; the MT32 5 V and 3.3 V rails and unused contacts remain isolated.

## Power Safety Rule

> ⚠️ **The initial interposer revision must not directly connect MT32 5 V or 3.3 V rails to the Teensy8x8AudioBoard by default.**
>
> Revision A has no optional supply links. Any future jumper, solder bridge, or DNP (Do Not Populate) link requires a reviewed design and validation-contract change.
>
> Initial safe bring-up:
>
> - Teensy8x8AudioBoard powered from a separate current-limited bench 5 V supply.
> - MT32 and Teensy8x8 grounds connected only after checking for shorts and ground strategy.
> - MT32 5 V and 3.3 V left unconnected unless explicitly enabled by a verified jumper strategy.
> - No back-feeding of regulators.

## Status

**Revision A engineering candidate:** editable schematic and routed two-layer PCB are present in [kicad/](kicad/). Native ERC, DRC, schematic-to-PCB parity, candidate pin mapping, the maximum two-copper-layer constraint and the planar CAD comparison run automatically in GitHub CI. The physical pin map, actual connector and electrical bring-up remain unverified. See [design details and open physical gates](kicad/README.md).

## Directory Layout

```text
hardware/interposer/
├── README.md          (this file)
├── pinmap/
│   └── mt32-to-teensy8x8-pinmap.csv   Machine-readable pin map
├── validation/       Candidate interface contract and design binding
├── reference-design-preflight.md
└── kicad/
    ├── mt32-teensy8x8-interposer.kicad_pro
    ├── mt32-teensy8x8-interposer.kicad_sch
    ├── mt32-teensy8x8-interposer.kicad_pcb
    ├── Connector_Interposer.pretty/
    ├── fp-lib-table
    ├── sym-lib-table
    └── README.md
```

## Next Steps

1. Verify actual mating socket, mounting height, cable orientation and clearance.
2. Verify independent power, common ground and logic levels before connecting.
3. Resolve BCLK inversion, jumper population, reset and TDM setup.
4. Complete physical verification and controlled bring-up; release for fabrication only after the open gates are resolved.

See the [bring-up plan](../../docs/bringup-plan.md) and [repository-wide PCB CI](../../docs/pcb-validation.md).
