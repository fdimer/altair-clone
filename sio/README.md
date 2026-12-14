# Altair 8800 clone: 2-port serial card

An S-100 card that follows the MITS **88-2SIO** (manual of March 1977): two 6850 ACIAs, their address decode, the
wait-state flip-flop for IN instructions, the bus buffers and the 14702 + 93L34 baud-rate generator, as the original.
The interface side is modern: RS-232 (1488/1489) and a TTL header on each port.

`make_sio.py` writes the schematic (`altair-sio.kicad_sch`) and netlist; `check_sheet.py` and `logic_check.py` check
them. The PCB is in `pcb/`, built like the CPU and memory cards' (`board.py`, `route.py`, `finish.py`, `make_pcb.py`).

## How it works (as the 88-2SIO)

- **Address:** A2-A7 select the card (four addresses); A1 picks the port (0 = IC D, 1 = IC E) and A0 the register
  (0 = control/status, 1 = data). O (74LS30) goes low when A2-A7 match; with SINP or SOUT, P (74LS00) selects the ACIAs.
- **OUT:** SOUT and the match turn on the data-out buffers (A, B); R/W is low; PWR/ makes the ACIA's E pulse.
- **IN:** SINP and the match turn on the data-in buffers (A, B, C) and clock V (74LS73), which pulls PRDY low for one
  wait state to give the ACIA its address set-up time; PWAIT (or POC/) clears it. PDBIN makes the E pulse.
- **Baud:** the 14702 scans its eight rates and the 93L34 latches each on its own output: 110, 9600, 4800, 1800,
  1200, 2400, 300, 150 (the HD-4702 data sheet's "eight simultaneous frequencies" circuit). Each port's ACIA clock
  (16 × the baud rate) takes one jumper on its 2x8 header.
- **Interrupts:** each ACIA's IRQ/ goes to one of VI0-VI7 or PINT/ by a jumper on its 2x9 header (or none).

## Changes from the original

- **Address switch:** SW1 (6-way DIP) and two 74LS86 replace the solder pads that fed O with A or /A.
  Switch 1 is A2, switch 6 is A7; **ON = 1**. The standard 2SIO address,
  **10h (020 octal)**, which the 8080 Bench Altair emulator and MITS software use, is **A4 ON, the rest OFF**.
- **Baud generator:** sockets for the original 14702 (an HD-4702 is the same chip) and 93L34 (a 74LS259 fits);
  or, instead, a **74HC4060** (U16) with its own 2.4576 MHz crystal. **Fit one set, not both.** With the 4060 the
  header positions give 150, 300, 1200, 2400, 4800, 9600 as marked, the "110" position gives 600, and "1800" gives
  nothing.
- **RS-232:** each port has a 10-pin header wired like a PC motherboard serial header (1 DCD, 2 RXD, 3 TXD, 4 DTR,
  5 GND, 7 RTS, 8 CTS), so a common 10-pin-to-DB-9 bracket cable fits. DTR carries the same signal as RTS.
  The bracket's DB-9 is wired as a PC's (DTE). The Wyse WY-55's MODEM port (DB-25 socket) is DTE too, so use a
  **null-modem** DB-9 socket to DB-25 plug cable (TXD and RXD crossed, ground to pin 7); a straight adapter won't work
  there. Set the terminal to 9600 8N1, and tie CTS and DCD on (JP2/JP3 or JP5/JP6 at 2-3).
- **TTL:** a 4-pin header per port (GND, TXD, RXD, +5 V), with a 10k pull-up on RXD, for the Minitel's 5 V serial
  socket. JP1 (port 0) and JP4 (port 1): RXD from RS-232 (1-2) or TTL (2-3).
- **CTS and DCD:** the 6850 won't transmit without CTS and DCD. JP2/JP3 (port 0) and JP5/JP6 (port 1): 1-2 takes
  them from the RS-232 header, 2-3 ties them on. The manual says the same: tie them if not connected. Use 2-3 for
  TTL and for a terminal that doesn't drive them.
- **+/-12 V for the 1488:** from the bus +/-16 V lines; with the ATX supply R11 and R12 are **wire links** and the 12 V
  zeners D1 and D2 are not fitted (original: 100 Ω 1 W and 12 V zeners).
- No current loop (Teletype) interface; 8T97 → 74LS367; 7473 → 74LS73 (same pinout).

## Parts

`pcb/assembly/altair-sio-BOM.csv` has the full list. ICs: 2 × 6850, 3 × 74LS367, 2 × 74LS04, 74LS00, 74LS02,
74LS30, 74LS73, 2 × 74LS86, 1 × MC1488, 2 × MC1489, 7805; and either 14702 + 93L34/74LS259 or 74HC4060.

From your stock: the MC6850Ps (4), MC1488s, MC1489APs (5, on order), 74LS367s, 74LS04/00/02, 74LS30 (on order),
74S86 (fits for the 74LS86), DIP switches (your 6-way packs). To order: a **74LS73** (or check your mixed 74LS order),
a **74HC4060** (or a 14702/HD-4702 and 74LS259), a **2.4576 MHz** crystal (for whichever set you fit), a 7805,
two 10-pin IDC box headers and cables, 2x8 / 2x9 / 1x3 / 1x4 pin headers and jumpers, sockets.
