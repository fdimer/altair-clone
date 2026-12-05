# Altair 8800 clone: 16K static memory card

An S-100 card that follows the MITS **88-16MCS** 16K static memory board (manual of April 1977), with its 32 × 4200
RAMs (4K × 1, long obsolete) replaced by **8 × 6116-type 2K × 8 static RAMs**. SY2128-4, SY2128L-4 and UM6116-3 all
fit: same 24-pin, 0.6 in pinout.

`make_mem.py` writes the schematic (`altair-mem.kicad_sch`) and netlist (`altair-mem.net.json`); `check_sheet.py`
and `logic_check.py` check them. The PCB is in `pcb/` and is built the same way as the CPU card's:
`board.py` (placement), `route.py` (Freerouting), `finish.py` (leftovers), `make_pcb.py` (pour, checks, Gerbers, BOM).

## How it works (as the 88-16MCS)

- **Board select:** G (74LS139) decodes A14-A15; **SW1** connects one of its outputs to TP1/, so the card answers
  in one 16K block. Turn on **one** switch: 1 = 0000-3FFF, 2 = 4000-7FFF, 3 = 8000-BFFF, 4 = C000-FFFF.
- **Read:** at PSYNC, with the card selected and DO7 high (the MEMR status bit, used instead of SMEMR because it is
  valid earlier), K (74LS74) sets on PHI1 and selects the RAMs for one state. The 8212 (S) follows the RAM output
  while it is selected and latches it when the select ends, so the front panel can still show the data when the
  machine is stopped. V and W (74LS367) put the latched byte on DI0-DI7 while PDBIN, SMEMR and the card are true.
- **Write:** MWRITE with the card selected (N1) selects the RAMs and writes the DO byte.
- **Address:** R and T (74LS04) invert A0-A11 on the way to the RAMs, as the original; it only reorders where bytes
  sit inside the chips.

## Changes from the original

- **Chip select:** one 74LS138 (A11-A13, enabled by TP1/ and CS/) does the work of G's first half, F (74L02), E's
  chip-select inverters and R1-R4. The 4200s wanted +12 V chip selects; the 6116s want TTL.
- **Common I/O:** the 4200 had separate data in and out pins and inverted its data; the 6116 has one set of I/O pins
  and doesn't. So U (the data-in inverters) is now a **74LS244** that drives the RAMs only while this card is being
  written, and the RAM output goes straight to the 8212.
- **/OE and /WE:** E4 with R5 (the original TP4 path) is now /OE, high during a write; W14-13 buffers MWRITE/ as /WE.
- **Only +5 V:** the 7812, R6 and the -5 V zener are gone. The 7805 sits at the left with room for a heatsink.
- **JP1 (new):** MWRITE comes from the bus (pin 68), which the **front panel** generates. Until the front panel is
  built, set JP1 to 2-3: the card then makes MWRITE itself from PWR/ and SOUT (spare N gate), so memory can be
  written with only the CPU card. Set it back to 1-2 when the front panel is in.
- **R1 (new):** a 10k pull-up on TP1/ so the card is off, not floating, with no switch on.

## Parts per card

8 × 6116/2128, 1 × 8212, 4 × 74LS04, 1 × 74LS27, 1 × 74LS02, 1 × 74LS74, 1 × 7406, 1 × 74LS139, 1 × 74LS138,
1 × 74LS244, 2 × 74LS367, 1 × 7805 and a TO-220 heatsink, 1 × 4-way DIP switch, a 1x3 header and jumper,
a 10k and a 1k resistor, 2 × 47 µF 25 V, 23 × 0.1 µF. Full list: `pcb/assembly/altair-mem-BOM.csv`.

Sockets per card: 9 × 24-pin wide (0.6 in), 8 × 14-pin, 4 × 16-pin, 1 × 20-pin.

For two cards (32K) from your stock: the nineteen 2K × 8 RAMs cover 16 (three spare); the three 8212s cover the CPU
card and two memory cards exactly; the 7406s, 74LS04s, 74LS02s, 74LS74s, 74LS138s and 74LS244s are covered.
To order: **74LS27** (1 per card), **74LS367** (2 per card, on top of the CPU card's 9), a **7805** and heatsink per
card, **4-way DIP switches**, and sockets. Check you have two 74LS139s.

## The board

10 × 5 in plus the edge tab, 2 layers, same rules as the CPU card; checks pass (clearances, edges, every net
connected). Ask for gold fingers with a bevelled edge.
