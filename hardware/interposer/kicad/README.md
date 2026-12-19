# KiCad interposer — revision A engineering candidate

This is a complete editable schematic and routed PCB for the **passive Teensy
4.0 socket-replacement candidate**, targeting one MT32 and one 8x8AudioBoard
Rev M. It is not a manufacturing or power-up release.

Open `mt32-teensy8x8-interposer.kicad_pro` in KiCad 10.0.8. The schematic,
board and project-local footprint library are version-controlled. The project
does not transfer MT32 power rails to the AudioBoard.

## PCB layout preview — latest successfully validated main design

![All copper routing viewed from the top: front red, back blue](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/routing.svg)

![KiCad render of the MT32 interposer PCB top side](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/top.png)

[Bottom view](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/bottom.png) · [Top copper](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/copper-f-cu.svg) · [Bottom copper](https://raw.githubusercontent.com/zarfld/mt32-teensy8x8-avb-io/pcb-previews/mt32-interposer/copper-b-cu.svg) · [Source commit and checksums](https://github.com/zarfld/mt32-teensy8x8-avb-io/blob/pcb-previews/mt32-interposer/manifest.json)

KiCad generates these images from the real board, not from an illustration. The README uses the managed `pcb-previews` branch, which successful main-branch CI runs update automatically. PRs and failed CI runs do not replace the published preview. The combined routing view shows both copper layers in the same top-view orientation, with front copper in red and back copper in blue. Copper pours are omitted in this visualization only, to expose the actual routes, pads and vias. Individual copper plots include filled zones. Component models and physical fit are not implied by the images. Until the new main build publishes successfully, the previously published preview remains visible.

## Geometry and electrical design

- Nominal PCB envelope: 35.56 mm × 17.78 mm; nominal thickness: 1.6 mm.
- J2/J3: two 14-position, 2.54 mm pitch through-hole rows on 15.24 mm
  centers. Both rows match the **28 MC1 pad centers and top-view order**
  in the pinned upstream Rev M native KiCad PCB.
- J1: Hirose FH12-30S-0.5SH(55) horizontal bottom-contact FFC candidate,
  30 positions, 0.50 mm pitch. See the [manufacturer product page][hirose].
  Cable insertion is toward the J2 side of the interposer.
- Two copper layers: F.Cu and B.Cu, with ground pours on both layers,
  four signal vias and four ground stitching vias. All eight required signal
  nets and twelve FFC ground pins are connected to the specified socket
  endpoints/ground. No jumper wire is required. Neither layer is an
  uninterrupted ground plane.
- Trace width: 0.15 mm; 0.50 mm vias with 0.30 mm drill and 0.20 mm
  copper clearance per the existing design rules. Signal integrity and
  return-path performance remain unverified on hardware.
- Single-layer routing with unchanged connector positions was investigated,
  including a one-jumper option; no complete valid route was found in the
  attempted layouts. This does not prove single-layer routing impossible.
  The two-layer design is the selected candidate, enforced by CI.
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
   option with sufficient clearance above the existing components. The
   plated through-holes allow soldering from the top with mating pin ends
   protruding underneath; this does not remove the need to verify height,
   pin length and cable clearance.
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
connections, geometric layout, the two-copper-layer limit, the independent reference mapping, and
the planar MC1 CAD comparison. Passing these checks does not clear
the physical gates above.

[ref]: https://github.com/palmerr23/Teensy8x8AudioBoard/blob/e83a21894800ae222299c6dba281cb6c750b46de/Board%20Files/Main%20Board%20-%20Rev%20M/tlv320aic3104%20audio%20rev%20M%20twist.zip
[hirose]: https://www.hirose.com/en/product/p/CL0586-0525-1-55
