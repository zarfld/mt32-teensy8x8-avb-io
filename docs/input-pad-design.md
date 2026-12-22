# Four-channel balanced line input pad — Rev A schematic candidate

Status: **schematic only, not fabrication-ready**. See [issue #9](https://github.com/zarfld/mt32-teensy8x8-avb-io/issues/9).
First objective is 8×8 at 48 kHz with the existing ordered interposer and codec
board, then 16×16 using four input modules. Passive input pad only; no changes
to the interposer, no new rail, no microphone/phantom or output-stage design.

## Source and revision evidence

- [TI TLV320AIC3104 datasheet (SLAS510G), §8.5 and §10.3](https://www.ti.com/lit/ds/symlink/tlv320aic3104.pdf):
  0.707 Vrms single-ended ADC nominal input; differential MIC1 input resistance
  80 kΩ typical at input mix attenuation 0 dB (320 kΩ at 12 dB). Differential
  input SNR 92 dB typical at 48 kHz/PGA 0 dB, THD −94 dB typical under listed
  test conditions. Input mix attenuation and PGA are distinct controls.
- Upstream [hardware notes and board files](https://github.com/palmerr23/Teensy8x8AudioBoard)
  describe 1.42 Vrms differential input, 10 µF input coupling capacitors and
  four channels per wing. 1.42 Vrms is +5.26 dBu, not +10 dBu. Treat this as a
  provisional full-scale value until a real clipping-level measurement.
- [Older TRS schematic Rev K](https://github.com/palmerr23/Teensy8x8AudioBoard/blob/e83a21894800ae222299c6dba281cb6c750b46de/Board%20Files/TRS%20Wing/TRS%20Wing%20Board%20Schematic.pdf)
  shows R1–R8 series and R9–R16 bleeders. **Do not use these designators to wire a Mk IV board.**
- [Mk IV top copper](https://github.com/palmerr23/Teensy8x8AudioBoard/blob/e83a21894800ae222299c6dba281cb6c750b46de/Board%20Files/TRS%20Wing/gerber/Wing%20Board%204%20TRS%20Mk%20IV-CuTop.gbr)
  (blob 37a9df236b8c7d9a92eaf3d1d13d158725d735d4) and
  [bottom copper](https://github.com/palmerr23/Teensy8x8AudioBoard/blob/e83a21894800ae222299c6dba281cb6c750b46de/Board%20Files/TRS%20Wing/gerber/Wing%20Board%204%20TRS%20Mk%20IV-CuBottom.gbr)
  (blob 1ff25a5f9a79115c23fccbbbef6b9241027b6d7b) independently agree via
  Gerber X2 pad/net attributes: R9–R16 series, R1–R8 bleeders to AGND.
  Note R9 pad order differs from all seven other series resistors.

### Mk IV TRS harness (logical channel numbering, not mechanical orientation)

| Daughterboard connector | Wing raw + | Wing raw − | Wing selected + | Wing selected − | Ground |
| --- | --- | --- | --- | --- | --- |
| J1 | R9.1 | R10.2 | R9.2 | R10.1 | R1.2 / R2.2 |
| J2 | R11.2 | R12.2 | R11.1 | R12.1 | R3.2 / R4.2 |
| J3 | R13.2 | R14.2 | R13.1 | R14.1 | R5.2 / R6.2 |
| J4 | R15.2 | R16.2 | R15.1 | R16.1 | R7.2 / R8.2 |

Daughterboard J1–J4 pins: 1 raw +, 2 raw −, 3 selected +, 4 selected −,
5 AGND. Wing Xn+/− are raw and XHn+/− are selected, before the existing
C1–C8. Existing 470 kΩ bleeders R1–R8 and 10 µF coupling capacitors remain.
Remove/omit the series resistors or links R9–R16 on **verified Mk IV inputs
only**, rather than paralleling them with this pad. No connection to V+/V−,
no output/headphone wing use. Confirm each actual pad and connector pin by
continuity before fitting a harness; verify the wing itself is Mk IV.

### XLR and Combo variant

The daughterboard interface is independent of connector type. However, the
[actual XLR schematic](https://github.com/palmerr23/Teensy8x8AudioBoard/blob/main/Board%20Files/XLR%20Wing/XLR%20Input%20Output%20Wing%20Board%20Schematic.pdf)
shows direct AC coupling and bleeders, not the TRS series access. The file
named XLR schematic Rev B in that folder actually contains a TRS Mk IV
schematic; it is not evidence of XLR routing.

For non-phantom XLR adaptation, the proposed reversible concept is to lift
and relocate the relevant coupling capacitor(s) into the return harness,
with the raw capacitor pad feeding pins 1/2, pad output pins 3/4 feeding the
relocated capacitor(s) and their codec sides returning to the appropriate
wing pad. Retain the required coupling polarity, add pre-capacitor output
bleeders if needed, and confirm complete channel/pin order (the older XLR
schematic orders D,C,B,A on IDC pins 3–10). This is an interface concept,
**not an approved wiring map**, no direct-plug compatibility claim. Combo
and other revisions need analogous verification. No phantom power.

## Topology and operating assumptions

A floating shunt-only U/H pad can preserve differential symmetry yet passes
substantial common-mode voltage to a high-impedance ADC; therefore use a
matched ground-referenced tapped ladder on *each* leg in this candidate:

```text
 RAW+ -- 8.25k -- T12+ -- 1.69k -- T20+ -- 1.13k -- AGND
 RAW- -- 8.25k -- T12- -- 1.69k -- T20- -- 1.13k -- AGND
                             pair of selected taps -> wing AC coupling
```

All ladder resistors are always connected; switch/tap selection is after
the ladder. The pre-capacitor network attenuates both differential and common
mode in pad modes, does not alter the codec-side DC bias, and presents
roughly constant bridging impedance when attenuated. The 0 mode still
loads the signal; it is not an open-circuit bypass. Common mode *can* become
differential from resistor-ratio mismatch, source impedance mismatch and
ground coupling. The topology is explicitly experimental; an active high
CMRR receiver may be required for a live-sound specification.

Model only: symmetric balanced source, 50 Ω source resistance per leg
(also check 0/100 Ω and unequal legs), 40 kΩ and 80 kΩ effective per-leg
AC loads bracket possible interpretations of the datasheet differential
80 kΩ typical input resistance; not a claim that either is measured pin
impedance. An existing 470 kΩ bleeder per selected leg is parallel. Input
mode differential, input mix attenuation 0 dB, PGA 0 dB, 48 kHz; actual
codec signal routing and load model must be verified. No 600 Ω termination.
Assume 10 µF wing coupling caps, no DC or phantom on line inputs; simple
resistive model is midband only. The optional paired 100 pF C0G
selected-output-to-AGND capacitors are DNP pending RF/CMRR tests; they are
not transient clamps. Test points are the accessible headers.

Candidate resistor values are preliminary, not released values. From the
model (see [calculate_pad.py](../hardware/input-pad/calculate_pad.py)):

| Setting | Gain range (dB, 50 Ω/leg) | Differential input resistance | Estimated clipping dBu (1.42 Vrms assumed) |
| --- | ---: | ---: | ---: |
| 0 | −0.05 to −0.04 | 17.0–19.1 kΩ | +5.31 |
| −12 | −12.40 to −12.18 | 21.7–21.9 kΩ | +17.45 to +17.66 |
| −20 | −20.10 to −19.99 | 22.1 kΩ | +25.25 to +25.36 |

Balanced +24 dBu (12.28 Vrms differential) produces approximately
1.21–1.23 Vrms differential in −20 mode. +4 dBu produces approximately
0.121–0.123 Vrms. The model predicts only ~1.25 dB clipping margin above
+24 dBu; measure/calibrate before accepting the requirement. The −12
mode is not guaranteed for +18 dBu; restrict to measured lower peaks.
0 mode is only for known low-level sources. High-level TS/unbalanced,
common-mode offsets and hot-plug transients are not accepted by this
calculation; the single-leg limit may be exceeded even when differential
level looks adequate. Any +24 dBu claim must specify balanced source.

With ideal resistors, the load model and 100 Ω difference between source
leg impedances, estimated pad-only CMRR is around 39–41 dB. It is not a
system CMRR spec. Measure and compare against an explicit product target.
Select 0.1% THT metal film and match corresponding leg resistors before
assembly; ratio matching is more important than absolute tolerance.
For the compact production design compare 0.01% ratio networks or active
receivers. Nominal continuous dissipation of the largest resistor is about
10 mW or less for a 12.28 Vrms one-leg test in the ideal unloaded ladder;
0.25 W axial resistors provide substantial nominal margin, not proof of
fault/phantom/transient survival.

## Mode selection / construction

Use J5–J8 for independently selecting the modes of channels 1–4. Install
**exactly one pair** of vertical shunts per channel; do not install
additional links (can short ladder taps and defeat attenuation). With an
external DP3T break-before-make switch, wire each pole common to output
pins 1/2 and each throw to the corresponding tap pins 3/4, 7/8, 11/12.
Use no header shunts simultaneously with the switch. No live switching;
disconnect source and power for prototype mode changes. Start with −20.

| Mode | Two shunts |
| --- | --- |
| 0 | 1–3 and 2–4 |
| −12 | 5–7 and 6–8 |
| −20 (initial) | 9–11 and 10–12 |

Unkeyed 2.54 mm pin headers and wired harnesses are bench candidates,
not a verified direct-mating mechanical design. A single mechanically
ganged/keyed mode plug or locking switch is preferred for the final board.
A 4-channel PCB is useful if switchability is needed; for fixed −20 dB
proof of concept a hand-wired ladder on perfboard may be sufficient.
Do not add power rails. No rear PCB geometry frozen yet.

## Acceptance and release gates

1. Confirm real board revision, raw/selected pads and AGND, capacitor
   polarity and measured ADC load; test independent low-amplitude signals.
2. With MT32 or Teensy configured as intended, measure ADC clipping
   voltage, input impedance, actual gain and audio path at 48 kHz.
3. At low amplitude test all three modes; measure DC on connector-side
   nodes and polarity across coupling capacitors.
4. In −20 mode, gradually increase a known balanced input to +24 dBu
   and verify no clipping; record threshold and maximum safe common
   mode. Establish explicit overload and protection targets separately;
   do not assume common mode or phantom safety. No large input in other
   modes or high-level TS until separately characterized.
5. Measure gain agreement, insertion loss, 20 Hz–20 kHz response, noise,
   THD+N, channel crosstalk and CMRR with balanced and deliberately
   unbalanced source impedance. Compare original board and pad.
6. Verify connector pin orientation, actual mechanical envelope, strain
   relief, cable screening/ground returns and rack clearance. Approve
   physical mode selector and protection requirements before final layout.
7. Route and run existing PCB ERC/DRC/parity/netlist gate and mechanical
   checks; only then consider a fabrication candidate. No production
   release until measurements and fault tests justify claims.

Local schematic candidate: native KiCad 10.0.8 ERC zero errors/warnings,
native XML topology validated separately. No PCB file, DRC, physical
test or complete CI gate pass yet. The registered draft project therefore
intentionally blocks the full PCB gate until layout exists; do not merge
as a passing PCB project or bypass the gate.
