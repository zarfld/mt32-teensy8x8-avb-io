# mt32-teensy8x8-avb-io

MT32 Milan/AVB to TDM 8x8 audio I/O integration prototype

> This repository contains a digitally validated engineering candidate, not a production-ready hardware design. Physical fit, electrical compatibility and safe bring-up remain unverified.

---

## What Is This Project?

`mt32-teensy8x8-avb-io` is a documentation and prototype repository for building a Milan/AVB audio I/O system using:

- The **[JOYNED MT32](https://github.com/JOYNED-GmbH/joyned_mt32-evk)** Milan Endpoint module as the network and TDM/I2S master clock source.
- The **[palmerr23 Teensy8x8AudioBoard](https://github.com/palmerr23/Teensy8x8AudioBoard)** as the first 8-channel codec and connector platform, populated with TRS, XLR, or Combo wings.
- A custom **MT32 FFC-to-Teensy8x8AudioBoard interposer** that connects the MT32's 30-pin FFC system connector directly to the audio board's TDM/clock/I2C/reset pins, bypassing the Teensy microcontroller in the long run.

The Teensy microcontroller is used in the **initial bring-up stage** with the original Teensy8x8AudioBoard firmware ecosystem. It is **not** the intended long-term host once the MT32 can drive the codec bank directly.

---

## Architecture Summary

```text
Milan/AVB network
  └─> JOYNED MT32
        └─> MT32 30-pin FFC system connector
              └─> custom interposer (this project)
                    └─> Teensy8x8AudioBoard TDM/audio/control pins
                          └─> TLV320AIC3104 codec bank (×4, via PCA9546 I2C mux)
                                └─> IDC wing connectors
                                      └─> TRS / XLR / Combo wing boards
```

For full architecture detail see [`docs/architecture.md`](docs/architecture.md).

---

## First Target: 8×8 Bring-Up

The **first milestone** is a working 8-input / 8-output audio path between the MT32 and one Teensy8x8AudioBoard. A 16-channel (16×16) or higher-channel-count configuration is future work.

The Teensy8x8AudioBoard is an acceptable bring-up platform even though it does not provide +24 dBu pro-line headroom. Future work may include:

- [Four-channel passive input pad](hardware/input-pad/README.md) for balanced +24 dBu — schematic candidate only, PCB and hardware acceptance pending ([#9](https://github.com/zarfld/mt32-teensy8x8-avb-io/issues/9)).
- Active balanced line receivers.
- Higher-headroom output stages.
- A custom MT32 daughterboard replacing the interposer.
- A 1U Milan/AVB patchbay or rack I/O unit.

---

## MT32 Interposer — KiCad Revision A

The editable [KiCad project](hardware/interposer/kicad/) is available in the repository.
Open [mt32-teensy8x8-interposer.kicad_pro](hardware/interposer/kicad/mt32-teensy8x8-interposer.kicad_pro) with KiCad 10.0.8.

- [Electrical schematic](hardware/interposer/kicad/mt32-teensy8x8-interposer.kicad_sch)
- [Routed two-layer PCB](hardware/interposer/kicad/mt32-teensy8x8-interposer.kicad_pcb)
- [Design decisions, reference CAD and outstanding physical checks](hardware/interposer/kicad/README.md)
- [Pin-mapping and mechanical validation contract](hardware/interposer/validation/README.md)

### PCB layout preview — latest successfully validated main design

![All copper routing viewed from the top: front red, back blue](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/routing.svg)

![KiCad render of the MT32 interposer PCB top side](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/top.png)

[Bottom view](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/bottom.png) · [Top copper](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/copper-f-cu.svg) · [Bottom copper](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/copper-b-cu.svg) · [Source commit and checksums](https://github.com/zarfld/mt32-teensy8x8-avb-io/blob/pcb-previews/mt32-interposer/manifest.json)

KiCad generates these images from the real board, not from an illustration. The README uses the managed `pcb-previews` branch, which successful main-branch CI runs update automatically. PRs and failed CI runs do not replace the published preview. The combined routing view shows both copper layers in the same top-view orientation, with front copper in red and back copper in blue. Copper pours are omitted in this visualization only, to expose the actual routes, pads and vias. Individual copper plots include filled zones. Component models and physical fit are not implied by the images. Until the new main build publishes successfully, the previously published preview remains visible.

Revision A is a passive, two-copper-layer Teensy 4.0 socket-replacement candidate without jumper wires. It connects the eight required audio/control signals and common ground, with the MT32 power rails and unused pins intentionally isolated. The nominal 35.56 mm × 17.78 mm PCB has two rows of 14 socket pads on 2.54 mm pitch, spaced 15.24 mm apart, and a 30-position 0.50 mm-pitch FFC connector candidate. CI compares the actual socket pad positions against the pinned Rev M native AudioBoard CAD.

**Do not use a green CI result as a manufacturing or power-up release.** Socket height, component clearance, FFC cable orientation and insertion clearance, independent power, clocking and codec operation still require verification.

## Automated PCB Validation

[GitHub Actions — PCB validation](https://github.com/zarfld/mt32-teensy8x8-avb-io/actions/workflows/pcb-validation.yml) runs after every push and pull request. The workflow checks the project registry, runs validator tests, native KiCad ERC and DRC with zone refill, schematic-to-PCB parity, pin mapping, the interposer's maximum two-copper-layer constraint and the planar CAD comparison. Per-project reports are uploaded as artifacts; all required checks must pass the aggregate PCB validation gate.

Additional PCB projects and their specific tests are registered in [hardware/pcb-projects.json](hardware/pcb-projects.json) without changing the common workflow. See [the PCB CI architecture and extension guide](docs/pcb-validation.md).

---

## Third-Party Projects (Submodules)

Third-party repositories are referenced as Git submodules under `external/`. They keep their own licenses; this repository does not relicense upstream material. See [`LICENSES.md`](LICENSES.md) and [`docs/submodules.md`](docs/submodules.md).

| Submodule path | Repository |
|---|---|
| `external/joyned_mt32-evk` | <https://github.com/JOYNED-GmbH/joyned_mt32-evk> |
| `external/Teensy8x8AudioBoard` | <https://github.com/palmerr23/Teensy8x8AudioBoard> |
| `external/control_TLV320AIC3104` | <https://github.com/palmerr23/control_TLV320AIC3104> |
| `external/TeensyAudio` | <https://github.com/PaulStoffregen/Audio> |

---

## Repository Layout

```text
.
├── README.md
├── LICENSES.md
├── docs/                  Project documentation and working notes
├── hardware/              Hardware design files (interposer, pads, stages, wings)
├── firmware/              Codec init notes and future firmware
├── scripts/               Helper scripts
└── .github/               Issue templates and CI workflows
```

---

## Long-Term Vision

The long-term goal of this project is to produce a compact 1U (or similar form-factor) Milan/AVB patchbay or I/O unit with professional-grade analog levels, built around the JOYNED MT32 as the network endpoint. The Teensy8x8AudioBoard ecosystem is the first stepping stone toward that goal.

---

## Status

**Pre-alpha — Revision A interposer designed and digitally validated.** The schematic and routed PCB are present, with automated electrical, layout and planar mechanical checks. Physical assembly, measured electrical behavior and end-to-end 8×8 audio bring-up have not been verified.
