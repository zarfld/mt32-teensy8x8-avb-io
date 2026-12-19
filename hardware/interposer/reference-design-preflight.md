# Interposer reference-design preflight

Status: reference evidence only; not a released schematic, verified physical pin map, or manufacturing authorization.

## Scope and governing constraints

The target remains one 8x8 codec board driven directly by the MT32, without the Teensy MCU. This investigation evaluates a Teensy 4.0 socket replacement as a candidate, not an accepted architecture change.

The prerequisites in [KiCad README](kicad/README.md) and [initial task list](../../docs/initial-issues.md) remain applicable. The numbered tasks in the document are not the actual GitHub issue numbers. Existing physical verification flags remain unchanged. No MT32 power rails may be directly joined to the audio board by default.

## Pinned reference evidence

- [MT32 EVK Eagle schematic](https://github.com/JOYNED-GmbH/joyned_mt32-evk/blob/753cdde5c3fbe8bc127641b5ab82252ce4f25d2b/xmos_avb_brd_V4.sch), connector X3; gates -1 through -30 map to pads 1 through 30.
- [AudioBoard Rev M PADS netlist](https://github.com/palmerr23/Teensy8x8AudioBoard/blob/e83a21894800ae222299c6dba281cb6c750b46de/Board%20Files/Main%20Board%20-%20Rev%20M/tlv320aic3104%20audio%20rev%20M%20twist.asc), MC1 and J2.
- [AudioBoard Rev M source directory](https://github.com/palmerr23/Teensy8x8AudioBoard/tree/e83a21894800ae222299c6dba281cb6c750b46de/Board%20Files/Main%20Board%20-%20Rev%20M) contains a STEP model, placement drawing, Gerber archive and a design ZIP. Their existence is confirmed; geometry has not yet been extracted or compared.
- [PJRC dimensions](https://www.pjrc.com/teensy/dimensions.html), [Teensy 4.0 product](https://www.pjrc.com/store/teensy40_pins.html), [14-pin header](https://www.pjrc.com/store/header_14x1.html).
- [JOYNED MT32 product](https://joyned.io/pages/mt32-oem-milan-endpoint).

## Reference net findings

These are source-side observations, not proof of compatibility or cable continuity. See the existing [candidate pin map](pinmap/mt32-to-teensy8x8-pinmap.csv) for the project's current working assumptions.

| X3 pad | Eagle net | Rev M candidate endpoint / evidence |
| --- | --- | --- |
| 1, 2 | 5V0 | Leave open by default |
| 3, 4 | 3V3 | Leave open by default |
| 5 | GPIO_OUT | Unassigned |
| 6 | ADC_RST_N_OUT | MC1.D22/; J2.11; reset net |
| 7 | GPIO_IN | Unassigned |
| 8, 10, 12, 14, 16, 18, 20, 22, 25, 26, 28, 30 | GND | MC1.GND@ / DGND candidate; verify return path |
| 9 | SDIOD_I2S_IN | MC1.D8 through JP5 to DOUT_TX, conditional on jumper |
| 11 | SDIOC_IN | Unassigned |
| 13 | SDIOB_I2S_OUT | MC1.D7 through JP4 to DIN_RX, conditional on jumper |
| 15 | SDIOA_OUT | Unassigned; firmware port selection unresolved |
| 17 | SCLK_OUT | MC1.D21/ through IC2 or bypass via JP6 |
| 19 | LRCK_OUT | MC1.D20/ through IC4 |
| 21 | MCLK_AUDIO | MC1.D23/ through IC3 |
| 23 | SDA | MC1.D18/; J2.8 |
| 24 | SCL | MC1.D19/; J2.9 |
| 27 | SDIOE_OUT | Unassigned |
| 29 | SDIOF_IN | Unassigned |

JP6 common is pad 2 (to R5), pad 1 is IC2 output, pad 3 is BCX (MC1.D21/). The netlist names JP6 as a bridged-1-2 footprint; actual population and polarity must be checked. JP4/JP5 actual solder bridging must also be confirmed.

J2 does not carry the MC1 clock or D7/D8 nets in the inspected Rev M PADS netlist. The socket replacement candidate therefore merits mechanical evaluation before choosing an architecture.

X3 deviceset is CON-MOLEX_52559-3092, while its MPN attribute specifies 52559-3072 and an alternate Wuerth 687330124422. Its library description specifies vertical ZIF and 0.50 mm pitch. Actual fitted connector, matching cable contact orientation, and adapter connector footprint are unresolved. Do not equate schematic library identifier with fitted part number.

## Mechanical baseline and outstanding evidence

| Parameter | Nominal candidate | Evidence status |
| --- | --- | --- |
| Teensy 4.0 body | 1.4 x 0.7 inch (35.56 x 17.78 mm) | PJRC nominal form factor |
| Main header pitch | 2.54 mm | PJRC header spec |
| Main header rows | 2 x 14 | Candidate Teensy 4.0 standard footprint |
| Row separation | 15.24 mm | Nominal; compare PJRC drawing and Rev M CAD |
| First-to-last pad distance per row | 33.02 mm | Calculated: 13 x 2.54 mm |
| MT32 PCB | 80 x 40 mm | JOYNED product specification |
| FFC | 30 positions, 0.50 mm | Eagle X3 description and pad mapping |

Before final layout:

- Extract actual MC1 pad coordinates and board-side component keep-outs from pinned Rev M CAD/STEP and compare to PJRC dimensional drawing.
- Identify the user's actual AudioBoard revision and fitted header type; inspect front/back and confirm orientation.
- Establish socket engagement, standoff height, underside clearances, maximum component height and FFC exit direction.
- Identify actual MT32 connector and cable part number/contact orientation, confirm end-to-end pin numbering, and determine required length/bend clearance.
- Decide whether the board must remain within the Teensy outline or may extend beyond it.
- Complete electrical pin, power, timing and codec initialization checks specified in existing project documents.

No hardware measurements or KiCad ERC/DRC have been performed. No schematic, PCB, or Gerber files are released by this preflight.
