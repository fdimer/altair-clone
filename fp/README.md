# Altair 8800 clone: front panel

The Display/Control board after MITS 880-104/105/106 (1975): the lamps, the address/data and control switches, and
the TTL logic that runs RUN/STOP, SINGLE STEP, EXAMINE (NEXT), DEPOSIT (NEXT), PROTECT and the sense switches. Added:
an ATmega328P that shows the address and data in hex on a VFD module and monitors the supply rails.

Three boards:

| Folder | Board | What it is |
|---|---|---|
| `pcb/` | front panel, 284 x 190 mm | lamps, switches, logic, ATmega; a cut-out for the VFD module's back |
| `face/` | faceplate, 284 x 190 mm | bare PCB, black mask and white legend: the front you see; no copper |
| `../tap/` | bus tap card, S-100 | the bus to two ribbon cables, and the panel's two 7805s |

- `fp_parts.py`: every part and net (shared by the schematic and the simulation).
- `make_fp.py` writes `altair-fp.kicad_sch` and `altair-fp.net.json`; `check_sheet.py`, `logic_check.py` check them.
- `sim_fp.py`: gate-level simulation of the netlist against an 8080 bus model (below).
- `firmware/altair_panel/altair_panel.ino`: the ATmega's program (Arduino, 16 MHz).

## Where the logic comes from

The first scan of 880-106 was too poor to follow every wire, so the control logic was rebuilt from the legible parts
(every chip, the timing parts, the switch wiring, the PRDY gate O, the 7405 jam groups, the 2-bit counter J) and the
MITS Theory of Operation, then checked against the cleaner, hand-traced copy of 880-106 in `Altair 8800
Schematics.pdf` (pages 9-10). Every region checked there matches: the examine counter's clock (L's pulse OR PSYNC
while examining, through N, R and V), the SGL STP flip-flop (set by M's second half, reset by PSYNC through V), EXAMINE
NEXT (S into K, K into the N flip-flop), DEPOSIT (G's two halves started together: the short one writes, the long one
holds the data) and DEPOSIT NEXT (F's first half starts EXAMINE NEXT, its second starts DEPOSIT). Pin and gate
assignments are this board's own.

`sim_fp.py` drives the netlist through power-on, EXAMINE, DEPOSIT, 15 x DEPOSIT NEXT (a test program), EXAMINE NEXT,
RUN (the program stores a constant and the sense switches, does an OUT), STOP, SINGLE STEP twice and PROTECT,
checking the result of each and that the panel never drives the 8080's data lines while the CPU card or the 8080
does. 22 of 22 checks pass. It's a zero-delay logic model: it proves the logic, not the nanosecond timing.

## How it works

- **PRDY** = RUN + SS + EXM + EXM NXT (gate O, 7430). Any one high lets the 8080 run; all low hold it in a wait state.
- **RUN/STOP:** STOP sets the flip-flop only in T1 of an instruction fetch (PSYNC and DO5, the M1 status bit), so the
  8080 stops in T2 of a fetch with that address on the lamps. The RUN/STOP switch's common is PHI2 through R23.
- **The other switches** work only while stopped: their common follows RUN through R20 (270k) and C11 (0.1 uF), so
  each press gives one short low pulse, and none while running.
- **SINGLE STEP:** M debounces; the SGL STP flip-flop releases PRDY for one machine cycle (the next PSYNC resets it).
  SS goes to the bus so the CPU card's input buffers work during the step.
- **EXAMINE:** L debounces and starts J; for counts 1, 2 and 3 the 7405s put JMP (303), SA0-SA7 and SA8-SA15 on the
  8080's own data lines (cable to the CPU card's J2), and the 8080 jumps to the switch address and stops there.
- **EXAMINE NEXT:** K sets the EXM NXT flip-flop; the 7405s put NOP on the data lines for one fetch.
- **DEPOSIT:** G puts SA0-SA7 on the data lines for 84 us and pulses MWRITE for 8.4 us inside that.
- **DEPOSIT NEXT:** F runs EXAMINE NEXT, then DEPOSIT 1.3 ms later.
- **Sense switches:** IN 377 (0FFh) puts SA8-SA15 on the data lines and pulls SSW DSB/ low.
- **MWRITE** = (PWR/ low and not SOUT) or DEPOSIT's pulse. The memory card's JP1 goes back to 1-2 (bus MWRITE) once
  the panel is in.

## Changes from the original

- **PRDY and SSW DSB/ are open collector** (two spare gates of E, 7405). The original drove PRDY high and low, so it
  fought any other card pulling PRDY low (the 2SIO does). Mike Douglas's 8800c front panel manual lists this as one of
  the original's errors.
- **Power-on:** POC/ forces STOP and clears the step flip-flops and the counter, so the machine powers up stopped
  instead of in an undefined state (also on the 8800c's list).
- **Lamps:** each is sunk by a 74LS04 (six "lamp driver" chips), so the lamps don't load the bus; 1k each. The original
  hung most of them straight on the bus lines.
- **Switches:** paddle toggles, soldered to the board. UP = 1 on the address/data switches.
- **R1/R2** 2.2k (1k): a held RUN or STOP contact sits about 0.5 V above ground against PHI2's 100 ohm, inside the TTL
  low limit (the 1k gave about 0.7 V).
- **The 7805s** are on the bus tap card (no room under the faceplate for a heatsink); +5 V comes over cable B.
- **New:** five 74LS165s and an ATmega328P (VFD, rail monitor, AUX switch); the rail monitor plugs into the
  backplane's J11 (same pin order on J7).
- 74L73 -> 74LS73; 8T97 -> 74LS367. Two extra 74LS10s and the chip choices are this board's own.

Not changed, worth knowing: the 8800c manual says the original STOP "doesn't always stop on an M1 cycle" (a timing
race) and that RESET isn't synchronised to PHI2. This board keeps the original's STOP gating, and the CPU card
passes RESET to the 8080 unsynchronised, as the original did; watch for both on the bench. If the 8080 sometimes
misbehaves after RESET, a 74LS74 clocked by PHI2 between PRESET/ and the 8080 is the fix (the 8224 on the 8800b
does this).

## Switches

- 16 x **3P ON-ON** (SA0-SA15) and 7 x **3P (ON)-OFF-(ON)** (STOP/RUN, SINGLE STEP, EXAMINE, DEPOSIT, RESET/CLR,
  PROTECT, AUX) from the AliExpress flat-handle 6 mm listing.
- Footprint (from the seller's drawing): 3 flat pins, 4.7 mm apart, slots 2.6 x 1.2 mm; body 6.7 x 12.8 mm. Measure one
  switch before ordering the boards.
- Pin 1 is the top, 2 the common, 3 the bottom. **Lever DOWN must close 2-1, UP must close 2-3.** Check one with a meter;
  if yours is the other way round, turn every switch round 180 degrees (the footprint is symmetric).
- SINGLE STEP works either way. AUX goes to the ATmega (UP / DOWN = next / previous VFD page).

## Assembly

- Everything except the headers goes on the front. **J1-J7 go on the back** (the cables leave behind the panel).
- The faceplate sits on **12 mm M3 standoffs** (8 holes) and on the switch bushings, with one nut each side.
- **Lamps:** 5 mm red LEDs, flat (cathode) side as on the silkscreen. Fit the faceplate first, push each LED up into its
  hole, then solder (as the 8800c manual does with its dress panel as a jig).
- **ICs and parts under the faceplate** must stay below 12 mm: the crystal is an HC-49/S (low), the 10 uF capacitors
  are ceramic.
- **VFD:** the cut-out (108 x 32 mm) takes the back of the module; the module fixes to the back of the faceplate behind
  its 100 x 24 mm window. J6 is a 1x8 header (GND, +5 V, DIN, CLK, CS, RST, EN, BUSY): wire it to your module with
  jumper leads. **Check the window and cut-out against your module before ordering the faceplate.**

## Cables

- **Cable A**, 50-way: panel J1 to tap card J2. **Cable B**, 40-way: panel J2 to tap card J3. Pin 1 to pin 1.
- **CPU data:** 10-way, panel J3 to the CPU card's J2 (CD0-CD7 + ground on both).
- **Rail monitor:** 8-way, panel J7 to the backplane's J11, pin 1 to pin 1.

## Firmware

`firmware/altair_panel/altair_panel.ino`, Arduino IDE, board "Arduino Uno" (ATmega328P, 16 MHz). Program it through J4
(ISP) or, after burning the bootloader, through J5 with a 5 V FTDI cable. Pages: address/data in hex, the low address
byte and data in octal, status, +8 V volts and amps, +/-12 V. The VFD code is for a PT6302-type 8-digit module (the
common "8-MD-06INKM"); other modules need `vfdInit()` and `vfdShow()` changed. It hasn't been compiled here.

## Parts (panel)

`pcb/assembly/altair-fp-BOM.csv` has the full list. ICs: 5 x 7405, 9 x 74LS04, 4 x 74LS10, 2 x 74LS00, 74LS02,
2 x 74LS30 (one is the 7430 O), 74LS73, 5 x 74LS123, 74LS367, 5 x 74LS165 (or 74HCT165; not 74HC165), ATmega328P-PU,
16 MHz HC-49/S crystal. 36 red 5 mm LEDs. Use LS parts throughout: several inputs are tied straight to +5 V.
