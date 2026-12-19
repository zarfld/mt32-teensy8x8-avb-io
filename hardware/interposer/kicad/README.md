# KiCad interposer — revision A engineering candidate

This is a complete editable schematic and routed PCB for the **passive Teensy
4.0 socket-replacement candidate**, targeting one MT32 and one 8x8AudioBoard
Rev M. It is not a manufacturing or power-up release.

Open `mt32-teensy8x8-interposer.kicad_pro` in KiCad 10.0.8. The schematic,
board and project-local footprint library are version-controlled. The project
does not transfer MT32 power rails to the AudioBoard.

## PCB layout preview — latest successfully validated main design

![KiCad render of the MT32 interposer PCB top side](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/top.png)

[Bottom view](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/bottom.png) · [Top copper](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/copper-f-cu.svg) · [Inner ground plane](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/copper-in1-cu.svg) · [Inner signal layer](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/copper-in2-cu.svg) · [Bottom copper](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/copper-b-cu.svg) · [Source commit and checksums](https://github.com/zarfld/mt32-teensy8x8-avb-io/blob/pcb-previews/mt32-interposer/manifest.json)

KiCad generates these images from the real board, not from an illustration. The README uses the managed `pcb-previews` branch, which successful main-branch CI runs update automatically. PRs and failed CI runs do not replace the published preview. The initial preview was rendered from the validated main commit; component models and physical fit are not implied by the images.

## Geometry and electrical design

- Nominal PCB envelope: 35.56 mm × 17.78 mm; nominal thickness: 1.6 mm.
- J2/J3: two 14-position, 2.54 mm pitch through-hole rows on 15.24 mm
  centers. Both rows match the **28 MC1 pad centers and top-view order**
  in the pinned upstream Rev M native KiCad PCB.
- J1: Hirose FH12-30S-0.5SH(55) horizontal bottom-contact FFC candidate,
  30 positions, 0.50 mm pitch. See the [manufacturer product page][hirose].
  Cable insertion is toward the J2 side of the interposer.
- Four copper layers: F.Cu breakout, In1.Cu solid ground return, In2.Cu
  and B.Cu signals. All eight required signal nets and twelve FFC ground
  pins are connected to the specified socket endpoints/ground.
- Trace widths: 0.15 mm at the FFC escape, 0.25 mm for signal routing;
  0.50 mm vias with 0.30 mm drill, 0.20 mm copper clearance.
- FFC contacts 1–4 and the unused FFC/socket pins are explicitly marked
  no-connect, including VIN and 3.3V. The two J1 mounting pads form one
  isolated mechanical terminal; they are not tied to signal or ground.

## Mechanical evidence and open physical gates

The reference is the [pinned Rev M design ZIP][ref], containing a native
KiCad board, blob SHA `0779af64f7e8e22396bf6091d433f8c2291b36ac`. The
native board has MC1 pad-center rows at Y=55.9308 and 40.6908 mm; both start
at X=63.1444 mm, with 33.02 mm between the first and last centers. The
older Gerber archive independently matches the nominal footprint pattern
but its net labels differ from the newer source; it is not the electrical
authority. The native source and PADS candidate mapping are the relevant
reference evidence.

The planar-CAD CI plugin compares all ordered source pad centers in a
rotation/translation-independent coordinate frame and verifies this
candidate's nominal rectangular outline. The schematic and layout use
a project-specific header footprint derived from the stock KiCad header
with edge-overlapping silk lines removed; electrical pads, drills,
fabrication and courtyard geometry are unchanged.

The actual Rev M CAD places components below the MC1 envelope, including
JP6, clock buffers IC2/IC3/IC4, resistors R3/R4/R5 and capacitors C11/C15.
Consequently **vertical clearance is an actual outstanding mechanical
requirement**, not confirmed by the 2D fit check. No assumption of an
empty board under the interposer is made.

Before fabrication or connection:

1. Verify the actual AudioBoard revision, fitted socket type, pin size,
   engagement and standoff. The interposer requires mating male pins
   protruding toward the AudioBoard; choose the physical header/assembly
   option with sufficient clearance above the existing components.
2. Confirm cable contact orientation, continuity from MT32 X3 pin 1–30
   to J1 pin 1–30, and matching thickness/contact type. The proposed J1
   is a candidate cable termination, not a confirmed mating assembly.
3. Check FFC insertion/actuation and bend clearance. The cable exits
   toward and crosses the J2 row; the installed pin tails and solder
   protrusions must not obstruct or damage it. Select a different
   connector placement/orientation or revise the board envelope if
   needed; do not assume normal full-height top-side headers fit.
4. Verify independent AudioBoard power strategy, common ground, voltage
   levels, JP4/JP5/JP6 actual bridging, clock polarity and TDM setup,
   and reset/I2C/codec startup according to the existing bring-up plan.

## Automatic verification

The [repository-wide PCB CI](../../../docs/pcb-validation.md) runs on
every push and pull request. The [interposer gates](../validation/README.md)
check ERC, DRC including zone refill and schematic parity, all pin
connections, geometric layout, the independent reference mapping, and
the planar MC1 CAD comparison. Passing these checks does not clear
the physical gates above.

[ref]: https://github.com/palmerr23/Teensy8x8AudioBoard/blob/e83a21894800ae222299c6dba281cb6c750b46de/Board%20Files/Main%20Board%20-%20Rev%20M/tlv320aic3104%20audio%20rev%20M%20twist.zip
[hirose]: https://www.hirose.com/en/product/p/CL0586-0525-1-55
