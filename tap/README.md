# Altair 8800 clone: front panel bus tap card

The MITS Display/Control board was wired straight to the bus. Here an S-100 card in any slot takes the front panel's
signals to two ribbon cables and makes the panel's +5 V. It has no logic.

`make_tap.py` writes the schematic (`altair-tap.kicad_sch`) and netlist; `check_sheet.py` checks it. The cable pinouts
come from `../fp/fp_parts.py`, so the panel and this card can't disagree. The PCB is in `pcb/` (built like the other
cards: `board.py`, `route.py`, `finish.py`, `make_pcb.py`).

## Connectors

- **J2, cable A (2x25, 50-way)** to the panel's J1: A0-A15, DI0-DI7, the eight status lines, PINTE, PS/, PWAIT, PHLDA.
  A ground after every three signals.
- **J3, cable B (2x20, 40-way)** to the panel's J2: PWR/, SOUT, DO5, PHI2, PSYNC, POC/, SINP, PDBIN in; MWRITE, RUN,
  PRDY, SS, SSW DSB/, PROT, UNPROT, PRESET/, EXT CLR/ out; each beside a ground. Pins 35-38 carry the panel's +5 V,
  39-40 the VFD module's +5 V.

Both headers are box headers along the top edge, so the cables leave the card cage upwards. Crimp both ends the
same way round (pin 1 to pin 1, red stripe on pin 1). Keep the cables short: 30-40 cm is plenty.

## Power

Two 7805s lie flat with their tabs bolted (M3) onto ground pads on the pour: U1 for the panel's logic and lamps
(about 0.5 A), U2 for the VFD module. With the 8 V bus they drop 3 V, so U1 dissipates about 1.5 W; the pads and
the ground pour spread it. If U1 runs too hot to touch for long, add a small stick-on heatsink on top.

D1 lights when the panel's +5 V is on.

## Parts

2 × 7805, 3 × 47 µF 25 V, 3 × 0.1 µF, a 3 mm LED and 1 k, a 2x25 and a 2x20 box header, 2 M3 screws and nuts.
Cable: 50-way and 40-way ribbon with two IDC sockets each. `pcb/assembly/altair-tap-BOM.csv` has the list.
