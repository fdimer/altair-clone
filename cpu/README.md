# Altair 8800 clone: CPU card

An S-100 card that follows the MITS 8800 CPU board circuit, drawn from the 1975 schematics:
880-101 (Computer CPU & Buffers), 880-102 (System Clock) and 880-103 (CPU On-Board Regulators).
The layout is new; the circuit is the original's, with the changes listed below.

`make_cpu.py` writes the schematic (`altair-cpu.kicad_sch`, KiCad 7 format) and the netlist (`altair-cpu.net.json`).
Edit the script, not the sheet, then run `python3 check_sheet.py` (every pin labelled, no one-pin nets) and
`python3 logic_check.py` (one driver per net, every input driven or pulled up).

The PCB is in `pcb/`: `board.py` places the parts, `route.py` routes them with Freerouting (to a stub above each edge
finger, so no track touches the tab), `finish.py` joins anything the autorouter left with a grid maze router, and
`make_pcb.py` adds the ground pour, runs the clearance and connectivity check, and writes the Gerbers, drill file, BOM
and KiCad board (`altair-cpu.kicad_pcb`; press B in KiCad to fill the pours).

## What is on the card

| Part | MITS | What it does |
|---|---|---|
| U1 8080A | IC A | the CPU |
| U2 8212 | IC K | status latch: catches the status byte at PHI1 of each SYNC (DS1/ = PHI1/, DS2 = PSYNC, MD high), cleared by PRESET/ |
| U3-U6 74LS367 | IC B-E | address A0-A15 and data out DO0-DO7 onto the bus; ADDR DSBL/ and DO DSBL/ turn them off |
| U7, half of U9 | IC F, H | data in DI0-DI7 onto the 8080's data bus (DBIN or HLDA, with RUN or SS, and not SSW DSB/) |
| U8, half of U9 | IC G, H | the eight status lines, CLOCK (2 MHz) and POC/; STATUS DSBL/ turns the status ones off |
| U10 | IC I | PHI1 and PHI2 (TTL) onto the bus; READY, HOLD, INT, RESET into the 8080 |
| U11 | IC J | PSYNC, PDBIN, PWAIT, PWR/, PHLDA, PINTE onto the bus; C/C DSBL/ turns them off |
| U12 74LS74 | IC L | PRDY and XRDY (ANDed in U18), and PHOLD/, synchronised to PHI2 |
| U13 74LS04 | IC M | the disable inputs, PINT/, PRESET/ and HOLD inverted |
| U14 7406 | IC N | open-collector drivers pulled to +12 V by R29-R33: the 8080's 12 V clock inputs |
| U15 74LS02, U18 74LS00 | IC O, R | gating for the data-in and status buffers, and READY |
| U16 7404, Y1 | IC P | 2.000 MHz crystal oscillator and clock buffers |
| U17 74LS123 | IC Q | two one-shots that make PHI1 and PHI2 from the 2 MHz clock |
| U19 7805 | IC S | +5 V from the bus +8 V |
| R46, D1 / R45, D2 | | +12 V and -5 V for the 8080 from the bus +16 V and -16 V |
| Q1 | | power-on clear: holds POC/ low for a moment at power-up |
| J2 (2x5) | | the front panel's tap on the 8080's own data bus D0-D7 ("TO DISPLAY/CONTROL BD" on 880-101) |

The card edge: pins 1-50 on the component side, 51-100 on the solder side, pin 1 at the left with the fingers down
(MITS 880-110). The tab is 6.375 in wide and starts 1.5 in from the left edge; the card is 10 x 5 in plus the tab.

## Changes from the original

- **Bus buffers:** 74LS367 in place of the 8T97 (same pinout; 8T97 or DM8097 fit too).
- **Clock trimmers:** R41 and R42 (the one-shot timing resistors, 13k and 6.2k on the drawing) are a fixed resistor
  plus a 3296W trimmer (R41 10k + RV1 10k, R42 4.7k + RV2 5k), so PHI1 and PHI2 can be set on a scope. The original
  74123 and the 74LS123 time differently, so set them on the card either way.
- **C4 is 10 pF.** Its first digit is lost in the scan (it reads "0pF", beside "13K" whose 1 is also faint).
  RV1 covers the uncertainty. R43 reads "580 Ω"; 560 Ω is fitted. C6 is 22 pF (20 pF on the drawing).
- **Optional can oscillator:** U20 (a 2 MHz DIP-14 oscillator) and JP1. JP1 1-2 uses the crystal oscillator,
  2-3 the can.
- **+12 V:** the backplane carries ATX +12 V on the "+16 V" line, so R46 is a **wire link** and the 12 V zener D1 is
  **not fitted**. With a real +16 V supply, fit R46 = 33 Ω 2 W and D1 = 1N4742A.
- **-5 V:** as the original, R45 220 Ω and a 5.1 V zener from the -16 V line. From ATX -12 V that's about 31 mA,
  0.2 W in R45 (a 1 W part is fitted).
- **R47** (new): 10k pull-up on SSW DSB/ so the card works without the front panel. SS has no pull-up, as on the
  original; RUN has R44.
- **Q1:** the drawing says "C5410"; any small NPN works. The footprint is E-B-C (2N3904, BC547). A BC639 is E-C-B:
  don't use one here.
- **Decoupling:** C101-C120 are the original's twenty 0.1 µF suppressor caps (SC1-SC20), one by each IC.

## Setting up the clock

The 8080A at 2 MHz (500 ns cycle) wants, from the Intel data sheet: PHI1 at least 60 ns wide, PHI2 at least 220 ns,
PHI2 starting after PHI1 ends, and at least 70 ns from the end of PHI2 to the next PHI1. Check these numbers
against your 8080's own data sheet.

1. Before fitting U1, power the card and check +5 V, +12 V and -5 V at U1's socket (pins 20, 28, 11; ground is 2).
2. Scope PHI1 and PHI2 at U1's socket (pins 22 and 15): they should swing from 0 to about 12 V.
3. Set PHI1's width with RV1 and PHI2's with RV2.
4. Fit U1 last.

## The board

- 2 layers, 1.6 mm, 10 x 5 in plus the edge tab. Signal tracks 0.2-0.25 mm, 0.2 mm clearance, 0.4/0.8 mm vias
  (155 of them); power tracks 0.5-1.0 mm; a ground pour on both layers. All within JLCPCB's and PCBWay's standard
  process.
- **Edge fingers:** ask the fab for **gold fingers with a 45° bevel** (JLCPCB and PCBWay both offer it). Plain HASL
  fingers work but wear faster.
- **7805:** stands up at the left with room behind its tab for a clip-on TO-220 heatsink: it drops 3 V at about
  0.4 A, roughly 1.2 W.
- Use sockets for every IC.

## Parts

See `pcb/assembly/altair-cpu-BOM.csv` for the full list. From your stock (IC stock sheet):

- **Have:** P8080A (2, in transit), P8212 (3), 74LS74, 74LS04, 74LS02, 74LS00, SN7406, 74LS123 (on order),
  10 pF NP0, 0.1 µF ceramic, 47 µF 25 V electrolytics, 40-pin machined socket, 14- and 16-pin sockets.
- **Probably have (check the kits):** 5.1 V 1 W zener (zener kit), 10k and 5k 3296W trimmers (3296W kit),
  2.000 MHz crystal (crystal kit).
- **To order:** 9 × 74LS367 (or 8T97), 1 × 7404 (or use a 74S04 from stock), 1 × 7805 and a TO-220 heatsink,
  1 × 2N3904, 100 pF and 22 pF ceramic, 0.01 µF ceramic, a 1/4 W resistor kit (1k, 4.7k, 10k, 20k, 47k, 470, 330, 560),
  220 Ω 1 W, a 24-pin wide socket, a 2x5 header and a 1x3 header with a jumper.
