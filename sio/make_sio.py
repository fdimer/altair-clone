# Generates altair-sio.kicad_sch: the two-port serial card of the Altair 8800 clone, following the MITS 88-2SIO
# (schematic in the March 1977 manual): two 6850 ACIAs, address decode, wait-state flip-flop and bus buffers as the
# original; the 14702 + 93L34 baud generator as the original, with a 74HC4060 alternative; RS-232 (1488/1489) and a
# TTL header on each port. KiCad 7 format; every connection is a net label on a pin. Also writes altair-sio.net.json.
# IC Values keep the MITS letters ("6850 (IC D)").
import sys, uuid, json, pathlib, collections

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / 'altair-sio.kicad_sch'
PROJECT = 'altair-sio'
U = lambda: str(uuid.uuid4())
ROOT = U()
def f(v): return ('%.2f' % v).rstrip('0').rstrip('.')
# ------------------------------------------------------------------ the S-100 bus, as on the backplane (880-110)
BUS = {1: '+8V', 2: '+16V', 3: 'XRDY', **{4 + i: f'~{{VI{i}}}' for i in range(8)},
       18: '~{STAT_DSB}', 19: '~{C/C_DSB}', 20: 'UNPROT', 21: 'SS', 22: '~{ADD_DSB}', 23: '~{DO_DSB}', 24: 'PHI2', 25: 'PHI1',
       26: 'PHLDA', 27: 'PWAIT', 28: 'PINTE', 29: 'A5', 30: 'A4', 31: 'A3', 32: 'A15', 33: 'A12', 34: 'A9', 35: 'DO1', 36: 'DO0',
       37: 'A10', 38: 'DO4', 39: 'DO5', 40: 'DO6', 41: 'DI2', 42: 'DI3', 43: 'DI7', 44: 'SM1', 45: 'SOUT', 46: 'SINP', 47: 'SMEMR',
       48: 'SHLTA', 49: 'CLOCK', 50: 'GND',
       51: '+8V', 52: '-16V', 53: '~{SSW_DSB}', 54: '~{EXT_CLR}', 68: 'MWRITE', 69: '~{PS}', 70: 'PROT', 71: 'RUN', 72: 'PRDY',
       73: '~{PINT}', 74: '~{PHOLD}', 75: '~{PRESET}', 76: 'PSYNC', 77: '~{PWR}', 78: 'PDBIN', 79: 'A0', 80: 'A1', 81: 'A2', 82: 'A6',
       83: 'A7', 84: 'A8', 85: 'A13', 86: 'A14', 87: 'A11', 88: 'DO2', 89: 'DO3', 90: 'DO7', 91: 'DI4', 92: 'DI5', 93: 'DI6',
       94: 'DI1', 95: 'DI0', 96: 'SINTA', 97: '~{SWO}', 98: 'SSTACK', 99: '~{POC}', 100: 'GND'}
for n in list(range(12, 18)) + list(range(55, 68)): BUS[n] = f'BUS{n}'
CARD_USES = {1, 51, 2, 52, 50, 100, 79, 80, 81, 31, 30, 29, 82, 83,          # power, A0-A7
             36, 35, 88, 89, 38, 39, 40, 90, 95, 94, 41, 42, 91, 92, 93, 43,  # DO0-7, DI0-7
             46, 45, 77, 78, 99, 27, 72, 4, 5, 6, 7, 8, 9, 10, 11, 73}        # SINP SOUT PWR/ PDBIN POC/ PWAIT PRDY VI0-7 PINT/

FP = dict(DIP24W='Package_DIP:DIP-24_W15.24mm', DIP16='Package_DIP:DIP-16_W7.62mm', DIP14='Package_DIP:DIP-14_W7.62mm',
          TO220='Package_TO_SOT_THT:TO-220-3_Vertical', SW6='Button_Switch_THT:SW_DIP_SPSTx06_Slide_9.78x17.42mm_W7.62mm_P2.54mm',
          R='Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', R2W='Resistor_THT:R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal',
          C='Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm', CP='Capacitor_THT:CP_Radial_D6.3mm_P2.50mm', DZ='Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal',
          XTAL='Crystal:Crystal_HC49-U_Vertical', IDC='Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical',
          H1x3='Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical', H1x4='Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical',
          H2x8='Connector_PinHeader_2.54mm:PinHeader_2x08_P2.54mm_Vertical', H2x9='Connector_PinHeader_2.54mm:PinHeader_2x09_P2.54mm_Vertical',
          EDGE='altair:S100_Card_Edge_2x50_P3.175mm')
PARTS = {}
def part(ref, sym, value, fp, nets): PARTS[ref] = (sym, value, FP[fp], {str(k): v for k, v in nets.items()})
V5 = {7: 'GND', 14: '+5V'}
# ---- the ACIAs: D is port 0 (A1 low), E is port 1 (A1 high); RS = A0 (0 control/status, 1 data)
for ref, letter, p, cs1 in (('U1', 'D', '0', '~{A1}'), ('U2', 'E', '1', 'A1B')):
    part(ref, '6850', f'6850 (IC {letter}), port {p}', 'DIP24W', {1: 'GND', 12: '+5V', 2: f'RXD{p}', 3: f'CK{p}', 4: f'CK{p}', 5: f'~{{RTS{p}}}',
         6: f'TXD{p}', 7: f'~{{IRQ{p}}}', 8: '+5V', 9: '~{CS2}', 10: cs1, 11: 'A0B', 13: '~{SOUT_I}', 14: 'E', 23: f'~{{DCD{p}}}', 24: f'~{{CTS{p}}}',
         **{15 + k: f'ID{7 - k}' for k in range(8)}})
# ---- bus buffers A, B, C (8T97 -> 74LS367): DO onto the ACIAs' data bus for an OUT, their data onto DI for an IN
part('U3', '74367', '74LS367 (IC A)', 'DIP16', {8: 'GND', 16: '+5V', 1: '~{DO_EN}', 15: '~{DI_EN}',
     2: 'DO7', 3: 'ID7', 4: 'DO6', 5: 'ID6', 6: 'DO5', 7: 'ID5', 10: 'DO4', 9: 'ID4', 12: 'ID0', 11: 'DI0', 14: 'ID1', 13: 'DI1'})
part('U4', '74367', '74LS367 (IC B)', 'DIP16', {8: 'GND', 16: '+5V', 1: '~{DO_EN}', 15: '~{DI_EN}',
     2: 'DO3', 3: 'ID3', 4: 'DO2', 5: 'ID2', 6: 'DO1', 7: 'ID1', 10: 'DO0', 9: 'ID0', 12: 'ID2', 11: 'DI2', 14: 'ID3', 13: 'DI3'})
part('U5', '74367', '74LS367 (IC C)', 'DIP16', {8: 'GND', 16: '+5V', 1: '~{DI_EN}', 2: 'ID4', 3: 'DI4', 4: 'ID5', 5: 'DI5', 6: 'ID6', 7: 'DI6',
     10: 'ID7', 9: 'DI7', 14: 'V_QN', 15: 'V_QN', 13: 'PRDY', 12: 'GND', 11: 'NC_C11'})     # 14/15 tied: pulls PRDY low only
# ---- address match: A2-A7 against SW1 (ON = 1), through XORs into O (74LS30) as the original's jumper pads did
part('SW1', 'SW6', 'Address A2-A7 (ON = 1)', 'SW6', {1: 'SWA2', 12: 'GND', 2: 'SWA3', 11: 'GND', 3: 'SWA4', 10: 'GND', 4: 'SWA5', 9: 'GND',
     5: 'SWA6', 8: 'GND', 6: 'SWA7', 7: 'GND'})
for i, b in enumerate(range(2, 8)): part(f'R{1 + i}', 'R', '10k', 'R', {1: f'SWA{b}', 2: '+5V'})
part('U12', '7486', '74LS86 (new: address)', 'DIP14', {**V5, 1: 'A2', 2: 'SWA2', 3: 'X2', 4: 'A3', 5: 'SWA3', 6: 'X3', 9: 'A4', 10: 'SWA4', 8: 'X4',
     12: 'A5', 13: 'SWA5', 11: 'X5'})
part('U13', '7486', '74LS86 (new: address)', 'DIP14', {**V5, 1: 'A6', 2: 'SWA6', 3: 'X6', 4: 'A7', 5: 'SWA7', 6: 'X7', 9: 'GND', 10: 'GND', 8: 'NC_X8',
     12: 'GND', 13: 'GND', 11: 'NC_X11'})
part('U6', '7430', '74LS30 (IC O)', 'DIP14', {**V5, 1: 'X2', 2: 'X3', 3: 'X4', 4: 'X5', 5: 'X6', 6: 'X7', 11: '+5V', 12: '+5V', 8: '~{MATCH}', 9: 'NC_O9', 10: 'NC_O10', 13: 'NC_O13'})
# ---- control: Q, T (74LS04), P (74LS00), U (74LS02), V (74LS73) as the original
part('U8', '7404', '74LS04 (IC Q)', 'DIP14', {**V5, 1: 'A0', 2: '~{A0}', 3: 'A1', 4: '~{A1}', 5: '~{A1}', 6: 'A1B', 9: '~{A0}', 8: 'A0B',
     11: 'SINP', 10: '~{SINP_I}', 13: 'SOUT', 12: '~{SOUT_I}'})
part('U9', '7404', '74LS04 (IC T)', 'DIP14', {**V5, 1: '~{PWR}', 2: 'PWR_I', 3: '~{POC}', 4: 'POC_I', 5: 'NOR_E', 6: 'E', 9: '~{SOUT_I}', 8: 'SOUT_I',
     11: '~{MATCH}', 10: 'SEL', 13: 'GND', 12: 'NC_T12'})
part('U7', '7400', '74LS00 (IC P)', 'DIP14', {**V5, 12: '~{SINP_I}', 13: '~{SOUT_I}', 11: 'IO', 1: 'SEL', 2: 'IO', 3: '~{CS2}',
     9: 'SEL', 10: 'SINP', 8: '~{DI_EN}', 4: 'SEL', 5: 'SOUT_I', 6: '~{DO_EN}'})
part('U10', '7402', '74LS02 (IC U)', 'DIP14', {**V5, 5: 'PWR_I', 6: 'PDBIN', 4: 'NOR_E', 2: 'POC_I', 3: 'PWAIT', 1: '~{V_CLR}',
     8: 'GND', 9: 'GND', 10: 'NC_U10', 11: 'GND', 12: 'GND', 13: 'NC_U13'})
part('U11', '7473', '74LS73 (IC V)', 'DIP14', {4: '+5V', 11: 'GND', 1: '~{DI_EN}', 2: '~{V_CLR}', 14: '+5V', 3: 'GND', 13: 'V_QN', 12: 'NC_V12',
     5: 'GND', 6: '+5V', 7: 'GND', 10: 'GND', 8: 'NC_V8', 9: 'NC_V9'})
# ---- baud rates: the original's 14702 + 93L34 (eight rates at once), OR a 74HC4060 (new). Fit one set, not both.
part('U14', '4702', '14702 / HD-4702 (IC F)', 'DIP16', {16: '+5V', 8: 'GND', 7: 'XI', 6: 'XO', 4: '+5V', 5: 'GND', 15: 'GND', 11: '+5V',
     1: 'SQ0', 14: 'SQ0', 2: 'SQ1', 13: 'SQ1', 3: 'SQ2', 12: 'SQ2', 9: 'BR_CO', 10: 'BR_Z'})
part('Y1', 'XTAL', '2.4576 MHz (CR1)', 'XTAL', {1: 'XI', 2: 'XO'})
part('R28', 'R', '10M', 'R', {1: 'XI', 2: 'XO'})
part('C9', 'C', '56pF', 'C', {1: 'XI', 2: 'GND'})
part('C10', 'C', '56pF', 'C', {1: 'XO', 2: 'GND'})
part('U15', '74259', '93L34 / 74LS259 (IC G)', 'DIP16', {16: '+5V', 8: 'GND', 1: 'SQ0', 2: 'SQ1', 3: 'SQ2', 13: 'BR_Z', 14: 'BR_CO', 15: '+5V',
     4: 'B110', 5: 'B9600', 6: 'B4800', 7: 'B1800', 9: 'B1200', 10: 'B2400', 11: 'B300', 12: 'B150'})
part('U16', '4060', '74HC4060 (new; instead of U14/U15)', 'DIP16', {16: '+5V', 8: 'GND', 12: 'GND', 11: 'H_XI', 10: 'H_XO', 9: 'NC_H9',
     7: 'B9600', 5: 'B4800', 4: 'B2400', 6: 'B1200', 14: 'B110', 13: 'B300', 15: 'B150', 1: 'NC_H1', 2: 'NC_H2', 3: 'NC_H3'})
part('Y2', 'XTAL', '2.4576 MHz (for U16)', 'XTAL', {1: 'H_XI', 2: 'H_XO'})
part('R29', 'R', '1M', 'R', {1: 'H_XI', 2: 'H_XO'})
part('C11', 'C', '22pF', 'C', {1: 'H_XI', 2: 'GND'})
part('C12', 'C', '22pF', 'C', {1: 'H_XO', 2: 'GND'})
for p in '01':
    part(f'J{2 + int(p)}', 'H2x8', f'Port {p} baud: one jumper', 'H2x8',
         {1: 'B110', 3: 'B150', 5: 'B300', 7: 'B1200', 9: 'B1800', 11: 'B2400', 13: 'B4800', 15: 'B9600', **{k: f'CK{p}' for k in range(2, 17, 2)}})
# ---- interrupts: each ACIA's IRQ/ to any of VI0-VI7 or PINT/ by one jumper (the original's DI and EI pads)
INTS = ['~{VI0}', '~{VI1}', '~{VI2}', '~{VI3}', '~{VI4}', '~{VI5}', '~{VI6}', '~{VI7}', '~{PINT}']
for p in '01':
    part(f'J{4 + int(p)}', 'H2x9', f'Port {p} interrupt: one jumper or none', 'H2x9',
         {**{2 * k + 1: f'~{{IRQ{p}}}' for k in range(9)}, **{2 * k + 2: INTS[k] for k in range(9)}})
# ---- RS-232: 1488 (N) drives TXD and RTS (also on DTR); 1489s (I, J) receive RXD, CTS, DCD
part('U17', '1488', 'MC1488 (IC N)', 'DIP14', {14: '+12V', 1: '-12V', 7: 'GND', 2: 'TXD0', 3: 'TX0_232', 4: '~{RTS0}', 5: '~{RTS0}', 6: 'RTS0_232',
     9: 'TXD1', 10: 'TXD1', 8: 'TX1_232', 12: '~{RTS1}', 13: '~{RTS1}', 11: 'RTS1_232'})
for ref, letter, p in (('U18', 'I', '0'), ('U19', 'J', '1')):
    part(ref, '1489', f'MC1489 (IC {letter}), port {p}', 'DIP14', {**V5, 1: f'RX{p}_232', 3: f'RX{p}_RS', 4: f'CTS{p}_232', 6: f'CTS{p}_RS',
         10: f'DCD{p}_232', 8: f'DCD{p}_RS', 13: 'GND', 11: f'NC_{letter}11', 2: f'NC_{letter}2', 5: f'NC_{letter}5', 9: f'NC_{letter}9', 12: f'NC_{letter}12'})
for p in '01':
    k = int(p)
    # PC-style 10-pin serial header (fits the common 10-pin to DB-9 cables): 1 DCD 2 RXD 3 TXD 4 DTR 5 GND 6 DSR 7 RTS 8 CTS 9 RI
    part(f'J{6 + k}', 'IDC10', f'Port {p} RS-232 (PC 10-pin to DB-9 cable)', 'IDC', {1: f'DCD{p}_232', 2: f'RX{p}_232', 3: f'TX{p}_232', 4: f'RTS{p}_232',
         5: 'GND', 6: f'NC_J{6+k}_6', 7: f'RTS{p}_232', 8: f'CTS{p}_232', 9: f'NC_J{6+k}_9', 10: f'NC_J{6+k}_10'})
    part(f'J{8 + k}', 'H1x4', f'Port {p} TTL: GND, TXD, RXD, +5V', 'H1x4', {1: 'GND', 2: f'TXD{p}', 3: f'RX{p}_TTL', 4: '+5V'})
    part(f'R{7 + k}', 'R', '10k', 'R', {1: f'RX{p}_TTL', 2: '+5V'})
    part(f'JP{1 + 3 * k}', 'JUMP3', f'Port {p} RXD: 1-2 RS-232, 2-3 TTL', 'H1x3', {1: f'RX{p}_RS', 2: f'RXD{p}', 3: f'RX{p}_TTL'})
    part(f'JP{2 + 3 * k}', 'JUMP3', f'Port {p} CTS: 1-2 RS-232, 2-3 always on', 'H1x3', {1: f'CTS{p}_RS', 2: f'~{{CTS{p}}}', 3: 'GND'})
    part(f'JP{3 + 3 * k}', 'JUMP3', f'Port {p} DCD: 1-2 RS-232, 2-3 always on', 'H1x3', {1: f'DCD{p}_RS', 2: f'~{{DCD{p}}}', 3: 'GND'})
# ---- power: 7805 (VR1) from +8 V; +/-12 V for the 1488 from the +/-16 V lines (R11/R12 + 12 V zeners on the original)
part('U20', '7805', '7805 (VR1)', 'TO220', {1: '+8V', 2: 'GND', 3: '+5V'})
part('R11', 'R', '0 (wire link) for ATX; 100 1W for +16 V', 'R2W', {1: '+16V', 2: '+12V'})
part('R12', 'R', '0 (wire link) for ATX; 100 1W for -16 V', 'R2W', {1: '-16V', 2: '-12V'})
part('D1', 'ZENER', '1N4742A 12V: NOT fitted for ATX', 'DZ', {1: '+12V', 2: 'GND'})
part('D2', 'ZENER', '1N4742A 12V: NOT fitted for ATX', 'DZ', {1: 'GND', 2: '-12V'})
part('C1', 'CP', '47uF 25V', 'CP', {1: '+8V', 2: 'GND'})
part('C2', 'CP', '47uF 25V', 'CP', {1: '+5V', 2: 'GND'})
part('C3', 'CP', '47uF 25V', 'CP', {1: '+12V', 2: 'GND'})
part('C4', 'CP', '47uF 25V', 'CP', {1: 'GND', 2: '-12V'})
part('J1', 'EDGE', 'S-100 card edge', 'EDGE', {n: (BUS[n] if n in CARD_USES else f'NC_EDGE{n}') for n in range(1, 101)})
for i in range(1, 20): part(f'C{100 + i}', 'C', '0.1uF', 'C', {1: '+5V', 2: 'GND'})
part('C120', 'C', '0.1uF', 'C', {1: '+12V', 2: 'GND'})
part('C121', 'C', '0.1uF', 'C', {1: '-12V', 2: 'GND'})
# ------------------------------------------------------------------ symbols: pin names for each kind
PINNAMES = {
    '8080': {1: 'A10', 2: 'GND', 3: 'D4', 4: 'D5', 5: 'D6', 6: 'D7', 7: 'D3', 8: 'D2', 9: 'D1', 10: 'D0', 11: '-5V', 12: 'RESET', 13: 'HOLD',
             14: 'INT', 15: 'PHI2', 16: 'INTE', 17: 'DBIN', 18: '~{WR}', 19: 'SYNC', 20: '+5V', 21: 'HLDA', 22: 'PHI1', 23: 'READY', 24: '~{WAIT}',
             25: 'A0', 26: 'A1', 27: 'A2', 28: '+12V', 29: 'A3', 30: 'A4', 31: 'A5', 32: 'A6', 33: 'A7', 34: 'A8', 35: 'A9', 36: 'A15',
             37: 'A12', 38: 'A13', 39: 'A14', 40: 'A11'},
    '8212': {1: '~{DS1}', 2: 'MD', 3: 'DI1', 4: 'DO1', 5: 'DI2', 6: 'DO2', 7: 'DI3', 8: 'DO3', 9: 'DI4', 10: 'DO4', 11: 'STB', 12: 'GND',
             13: 'DS2', 14: '~{CLR}', 15: 'DO5', 16: 'DI5', 17: 'DO6', 18: 'DI6', 19: 'DO7', 20: 'DI7', 21: 'DO8', 22: 'DI8', 23: '~{INT}', 24: 'VCC'},
    '74367': {1: '~{G1}', 2: '1A1', 3: '1Y1', 4: '1A2', 5: '1Y2', 6: '1A3', 7: '1Y3', 8: 'GND', 9: '1Y4', 10: '1A4', 11: '2Y1', 12: '2A1',
              13: '2Y2', 14: '2A2', 15: '~{G2}', 16: 'VCC'},
    '7474': {1: '~{1CLR}', 2: '1D', 3: '1CLK', 4: '~{1PRE}', 5: '1Q', 6: '~{1Q}', 7: 'GND', 8: '~{2Q}', 9: '2Q', 10: '~{2PRE}', 11: '2CLK',
             12: '2D', 13: '~{2CLR}', 14: 'VCC'},
    '7404': {1: '1A', 2: '1Y', 3: '2A', 4: '2Y', 5: '3A', 6: '3Y', 7: 'GND', 8: '4Y', 9: '4A', 10: '5Y', 11: '5A', 12: '6Y', 13: '6A', 14: 'VCC'},
    '7402': {1: '1Y', 2: '1A', 3: '1B', 4: '2Y', 5: '2A', 6: '2B', 7: 'GND', 8: '3A', 9: '3B', 10: '3Y', 11: '4A', 12: '4B', 13: '4Y', 14: 'VCC'},
    '7400': {1: '1A', 2: '1B', 3: '1Y', 4: '2A', 5: '2B', 6: '2Y', 7: 'GND', 8: '3Y', 9: '3A', 10: '3B', 11: '4Y', 12: '4A', 13: '4B', 14: 'VCC'},
    '74123': {1: '~{1A}', 2: '1B', 3: '~{1CLR}', 4: '~{1Q}', 5: '2Q', 6: '2Cext', 7: '2RCext', 8: 'GND', 9: '~{2A}', 10: '2B', 11: '~{2CLR}',
              12: '~{2Q}', 13: '1Q', 14: '1Cext', 15: '1RCext', 16: 'VCC'},
    '7805': {1: 'IN', 2: 'GND', 3: 'OUT'},
    'OSC': {1: 'NC', 7: 'GND', 8: 'OUT', 14: 'VCC'},
    'JUMP3': {1: '1', 2: '2', 3: '3'}, 'XTAL': {1: '1', 2: '2'}, 'NPN': {1: 'E', 2: 'B', 3: 'C'},
    'H2x5': {i: str(i) for i in range(1, 11)}, 'EDGE': {n: str(n) for n in range(1, 101)},
}
# The 7406 has the 7404's pinout. KiCad shows "~{...}" with an overbar.
PINNAMES['7406'] = PINNAMES['7404']
PINNAMES['7427'] = {1: '1A', 2: '1B', 3: '2A', 4: '2B', 5: '2C', 6: '2Y', 7: 'GND', 8: '3Y', 9: '3A', 10: '3B', 11: '3C', 12: '1Y', 13: '1C', 14: 'VCC'}
PINNAMES['74139'] = {1: '~{1G}', 2: '1A', 3: '1B', 4: '~{1Y0}', 5: '~{1Y1}', 6: '~{1Y2}', 7: '~{1Y3}', 8: 'GND', 9: '~{2Y3}', 10: '~{2Y2}', 11: '~{2Y1}', 12: '~{2Y0}', 13: '2B', 14: '2A', 15: '~{2G}', 16: 'VCC'}
PINNAMES['74138'] = {1: 'A', 2: 'B', 3: 'C', 4: '~{G2A}', 5: '~{G2B}', 6: 'G1', 7: '~{Y7}', 8: 'GND', 9: '~{Y6}', 10: '~{Y5}', 11: '~{Y4}', 12: '~{Y3}', 13: '~{Y2}', 14: '~{Y1}', 15: '~{Y0}', 16: 'VCC'}
PINNAMES['74244'] = {1: '~{1OE}', 2: '1A1', 3: '2Y4', 4: '1A2', 5: '2Y3', 6: '1A3', 7: '2Y2', 8: '1A4', 9: '2Y1', 10: 'GND', 11: '2A1', 12: '1Y4', 13: '2A2', 14: '1Y3', 15: '2A3', 16: '1Y2', 17: '2A4', 18: '1Y1', 19: '~{2OE}', 20: 'VCC'}
PINNAMES['6116'] = {1: 'A7', 2: 'A6', 3: 'A5', 4: 'A4', 5: 'A3', 6: 'A2', 7: 'A1', 8: 'A0', 9: 'IO1', 10: 'IO2', 11: 'IO3', 12: 'GND', 13: 'IO4', 14: 'IO5', 15: 'IO6', 16: 'IO7', 17: 'IO8', 18: '~{CS}', 19: 'A10', 20: '~{OE}', 21: '~{WE}', 22: 'A9', 23: 'A8', 24: 'VCC'}
PINNAMES['SW4'] = {i: str(i) for i in range(1, 9)}
PINNAMES['SW6'] = {i: str(i) for i in range(1, 13)}
PINNAMES['6850'] = {1: 'VSS', 2: 'RXD', 3: 'RXCLK', 4: 'TXCLK', 5: '~{RTS}', 6: 'TXD', 7: '~{IRQ}', 8: 'CS0', 9: '~{CS2}', 10: 'CS1', 11: 'RS', 12: 'VDD',
                    13: 'R/~{W}', 14: 'E', 15: 'D7', 16: 'D6', 17: 'D5', 18: 'D4', 19: 'D3', 20: 'D2', 21: 'D1', 22: 'D0', 23: '~{DCD}', 24: '~{CTS}'}
PINNAMES['7486'] = {1: '1A', 2: '1B', 3: '1Y', 4: '2A', 5: '2B', 6: '2Y', 7: 'GND', 8: '3Y', 9: '3A', 10: '3B', 11: '4Y', 12: '4A', 13: '4B', 14: 'VCC'}
PINNAMES['7430'] = {1: 'A', 2: 'B', 3: 'C', 4: 'D', 5: 'E', 6: 'F', 7: 'GND', 8: 'Y', 9: 'NC', 10: 'NC', 11: 'G', 12: 'H', 13: 'NC', 14: 'VCC'}
PINNAMES['7473'] = {1: '~{1CLK}', 2: '~{1CLR}', 3: '1K', 4: 'VCC', 5: '~{2CLK}', 6: '~{2CLR}', 7: '2J', 8: '~{2Q}', 9: '2Q', 10: '2K', 11: 'GND', 12: '1Q', 13: '~{1Q}', 14: '1J'}
PINNAMES['4702'] = {1: 'Q0', 2: 'Q1', 3: 'Q2', 4: 'ECP', 5: 'CP', 6: 'OX', 7: 'IX', 8: 'GND', 9: 'CO', 10: 'Z', 11: 'S3', 12: 'S2', 13: 'S1', 14: 'S0', 15: 'IM', 16: 'VCC'}
PINNAMES['74259'] = {1: 'A0', 2: 'A1', 3: 'A2', 4: 'Q0', 5: 'Q1', 6: 'Q2', 7: 'Q3', 8: 'GND', 9: 'Q4', 10: 'Q5', 11: 'Q6', 12: 'Q7', 13: 'D', 14: '~{E}', 15: '~{CLR}', 16: 'VCC'}
PINNAMES['4060'] = {1: 'Q12', 2: 'Q13', 3: 'Q14', 4: 'Q6', 5: 'Q5', 6: 'Q7', 7: 'Q4', 8: 'GND', 9: 'CTC', 10: 'RTC', 11: 'RS', 12: 'MR', 13: 'Q9', 14: 'Q8', 15: 'Q10', 16: 'VCC'}
PINNAMES['1488'] = {1: 'VEE', 2: '1A', 3: '1Y', 4: '2A', 5: '2B', 6: '2Y', 7: 'GND', 8: '3Y', 9: '3A', 10: '3B', 11: '4Y', 12: '4A', 13: '4B', 14: 'VCC'}
PINNAMES['1489'] = {1: '1A', 2: '1RC', 3: '1Y', 4: '2A', 5: '2RC', 6: '2Y', 7: 'GND', 8: '3Y', 9: '3RC', 10: '3A', 11: '4Y', 12: '4RC', 13: '4A', 14: 'VCC'}
PINNAMES['IDC10'] = {i: str(i) for i in range(1, 11)}
PINNAMES['H2x8'] = {i: str(i) for i in range(1, 17)}
PINNAMES['H2x9'] = {i: str(i) for i in range(1, 19)}
PINNAMES['H1x4'] = {i: str(i) for i in range(1, 5)}

FONT = '(effects (font (size 1.27 1.27)))'
HIDE = '(effects (font (size 1.27 1.27)) hide)'
def prop(name, val, x=0, y=0, hide=False):
    return f'(property "{name}" "{val}" (at {f(x)} {f(y)} 0) {HIDE if hide else FONT})'
def pin(kind, x, y, ang, length, name, num):
    return f'(pin {kind} line (at {f(x)} {f(y)} {ang}) (length {f(length)}) (name "{name}" {FONT}) (number "{num}" {FONT}))'
LIB = {}
def libsym(name, ref, graphics, pins, desc='', pin_names=True):
    pts = {num: (x, y) for (_, x, y, _, _, _, num) in pins}
    body = ' '.join(pin(*p) for p in pins)
    pn = '(pin_names (offset 1.016))' if pin_names else '(pin_names hide)'
    LIB['altair:' + name] = (f'''(symbol "altair:{name}" {pn} (in_bom yes) (on_board yes)
      {prop("Reference", ref)} {prop("Value", name)} {prop("Footprint", "", hide=True)} {prop("Datasheet", "", hide=True)} {prop("Description", desc, hide=True)}
      (symbol "{name}_0_1" {graphics})
      (symbol "{name}_1_1" {body}))''', pts)
rect = lambda x1, y1, x2, y2: f'(rectangle (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) (stroke (width 0.254) (type default)) (fill (type background)))'
poly = lambda pts, fill='none': '(polyline (pts ' + ' '.join(f'(xy {f(x)} {f(y)})' for x, y in pts) + f') (stroke (width 0.254) (type default)) (fill (type {fill})))'

def ic_symbol(kind, ref):
    names = PINNAMES[kind]; nums = sorted(names); half = (len(nums) + 1) // 2
    left, right = nums[:half], nums[half:][::-1]       # DIP order: 1..n/2 down the left, the rest up the right
    h = max(len(left), len(right)) * 2.54
    top = h / 2 + 1.27
    pins = []
    for i, n in enumerate(left): pins.append(('passive', -12.7, top - 2.54 - i * 2.54, 0, 5.08, names[n], str(n)))
    for i, n in enumerate(right): pins.append(('passive', 12.7, top - 2.54 - i * 2.54, 180, 5.08, names[n], str(n)))
    libsym(kind, ref, rect(-7.62, top, 7.62, top - h - 2.54), pins, f'{kind}')
for k, r in [('8080', 'U'), ('8212', 'U'), ('74367', 'U'), ('7474', 'U'), ('7404', 'U'), ('7406', 'U'), ('7402', 'U'), ('7400', 'U'),
             ('74123', 'U'), ('7805', 'U'), ('OSC', 'U'), ('JUMP3', 'JP'), ('XTAL', 'Y'), ('NPN', 'Q'), ('H2x5', 'J'), ('7427', 'U'), ('74139', 'U'), ('74138', 'U'), ('74244', 'U'), ('6116', 'U'), ('SW4', 'SW'), ('SW6', 'SW'), ('6850', 'U'), ('7486', 'U'), ('7430', 'U'), ('7473', 'U'), ('4702', 'U'), ('74259', 'U'), ('4060', 'U'), ('1488', 'U'), ('1489', 'U'), ('IDC10', 'J'), ('H2x8', 'J'), ('H2x9', 'J'), ('H1x4', 'J')]:
    ic_symbol(k, r)
# card edge: 1-50 left (component side), 51-100 right (solder side)
edge = []
for k in range(50):
    y = (24.5 - k) * 2.54
    edge.append(('passive', -12.7, y, 0, 5.08, BUS[k + 1], str(k + 1)))
    edge.append(('passive', 12.7, y, 180, 5.08, BUS[k + 51], str(k + 51)))
libsym('EDGE', 'J', rect(-7.62, 64.77, 7.62, -64.77), edge, 'S-100 card edge: 1-50 component side, 51-100 solder side')
two = lambda: [('passive', 0, 3.81, 270, 1.27, '~', '1'), ('passive', 0, -3.81, 90, 1.27, '~', '2')]
libsym('R', 'R', rect(-1.016, 2.54, 1.016, -2.54), two(), 'Resistor', False)
libsym('C', 'C', poly([(-2.032, 0.762), (2.032, 0.762)]) + ' ' + poly([(-2.032, -0.762), (2.032, -0.762)]),
       [('passive', 0, 3.81, 270, 3.048, '~', '1'), ('passive', 0, -3.81, 90, 3.048, '~', '2')], 'Capacitor', False)
libsym('CP', 'C', poly([(-2.286, 0.762), (2.286, 0.762)]) + ' ' + rect(-2.286, -0.762, 2.286, -1.27) + ' ' + poly([(-1.778, 2.286), (-0.762, 2.286)]) + ' ' + poly([(-1.27, 2.794), (-1.27, 1.778)]),
       [('passive', 0, 3.81, 270, 3.048, '+', '1'), ('passive', 0, -3.81, 90, 2.54, '-', '2')], 'Polarised capacitor', False)
libsym('ZENER', 'D', poly([(-1.27, 0.635), (1.27, 0.635), (1.27, 1.016)]) + ' ' + poly([(-1.27, -1.27), (1.27, -1.27), (0, 0.635), (-1.27, -1.27)]),
       [('passive', 0, 3.81, 270, 3.175, 'K', '1'), ('passive', 0, -3.81, 90, 2.54, 'A', '2')], 'Zener diode: cathode (1) up', False)
libsym('TRIM', 'RV', rect(-1.016, 2.54, 1.016, -2.54) + ' ' + poly([(2.54, 0), (1.27, 0)]),
       [('passive', 0, 3.81, 270, 1.27, '1', '1'), ('passive', 3.81, 0, 180, 2.54, 'W', '2'), ('passive', 0, -3.81, 90, 1.27, '3', '3')], 'Trimmer, 3296W', False)

# ------------------------------------------------------------------ place everything on an A1 sheet, labels on every pin
items, labels, placed = [], [], []
def place(lib_id, ref, value, sx, sy, fp, netmap):
    defn, pts = LIB[lib_id]
    pins = ' '.join(f'(pin "{n}" (uuid "{U()}"))' for n in pts)
    items.append(f'''(symbol (lib_id "{lib_id}") (at {f(sx)} {f(sy)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{U()}")
    (property "Reference" "{ref}" (at {f(sx - 7.62)} {f(sy - pin_top(lib_id) - 3.81)} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "{value}" (at {f(sx - 7.62)} {f(sy - pin_top(lib_id) - 1.27)} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "{fp}" (at {f(sx)} {f(sy)} 0) {HIDE})
    (property "Datasheet" "" (at {f(sx)} {f(sy)} 0) {HIDE})
    {pins}
    (instances (project "{PROJECT}" (path "/{ROOT}" (reference "{ref}") (unit 1)))))''')
    placed.append((ref, lib_id, sx, sy))
    for n, net in netmap.items():
        lx, ly = pts[n]; x, y = sx + lx, sy - ly
        side = 'left' if lx < 0 else 'right' if lx > 0 else ('up' if ly > 0 else 'down')
        label(net, x, y, side)
def pin_top(lib_id): return max(y for (x, y) in LIB[lib_id][1].values())
def label(net, x, y, side):
    ang, just = {'left': (180, 'right'), 'right': (0, 'left'), 'up': (90, 'left'), 'down': (270, 'right')}[side]
    labels.append((net, round(x, 3), round(y, 3)))
    items.append(f'(label "{net}" (at {f(x)} {f(y)} {ang}) (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid "{U()}"))')
def text(s, x, y, size=1.27):
    s = s.replace('"', '\\"')
    items.append(f'(text "{s}" (at {f(x)} {f(y)} 0) (effects (font (size {f(size)} {f(size)})) (justify left bottom)) (uuid "{U()}"))')

def natural(r): return (r.rstrip('0123456789'), int(r[len(r.rstrip('0123456789')):]))
def snap(v): return round(v / 2.54) * 2.54
# columns of parts: ICs first, then the small parts
order = ['J1'] + [f'U{i}' for i in range(1, 21)] + ['SW1'] + [f'J{i}' for i in range(2, 10)]
small = sorted([r for r in PARTS if r not in order], key=natural)
x, y, colw, ymax = 50.8, 50.8, 0, 520
for ref in order:
    sym, val, fp, nets = PARTS[ref]
    lib_id = 'altair:' + sym
    pts = LIB[lib_id][1]; h = max(p[1] for p in pts.values()) - min(p[1] for p in pts.values()) + 15
    if y + h > ymax: x += 90; y = 50.8
    place(lib_id, ref, val, snap(x), snap(y + max(p[1] for p in pts.values()) + 6), fp, nets)
    y += h + 8
x += 90; y = 50.8
for i, ref in enumerate(small):
    sym, val, fp, nets = PARTS[ref]
    if y > ymax: x += 40.64; y = 50.8
    place('altair:' + sym, ref, val, snap(x), snap(y + 8), fp, nets)
    y += 25.4

NOTES = [
    'ALTAIR 8800 CLONE: 2-PORT SERIAL CARD, after the MITS 88-2SIO (1976-77). IC letters in each Value are the MITS ones.',
    'Changes from the original:',
    ' - Address: SW1 (ON = 1 for A2-A7) and two 74LS86 replace the solder pads that fed O (74LS30) with A or /A.',
    ' - Baud: the original 14702 + 93L34 (U14, U15; a 74LS259 fits for the 93L34), or a 74HC4060 (U16) with its own crystal: FIT ONE SET.',
    '   With the 4060 the "110" position gives 600 baud and "1800" gives nothing. Each port takes one jumper on its 2x8 header.',
    ' - Interfaces: RS-232 (1488/1489) on a 10-pin PC-style header and a TTL header per port; no current loop.',
    '   JP: RXD from RS-232 or TTL; CTS and DCD from RS-232 or tied on (the manual: tie them if not connected).',
    ' - +/-12 V: R11/R12 are wire links and the 12 V zeners are not fitted with the ATX supply.',
    ' - 8T97 -> 74LS367; 7473 -> 74LS73 (same pinout).',
]
for i, n in enumerate(NOTES): text(n, 25.4, 20.32 + i * 2.54, 1.5)

lib = '\n    '.join(d for d, _ in LIB.values())
sch = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid "{ROOT}")
  (paper "A0")
  (title_block (title "Altair 8800 clone: two-port serial card") (date "2026-12-03") (rev "A") (company "fdimer")
    (comment 1 "Circuit after the MITS 88-2SIO")
    (comment 2 "Generated by make_sio.py: edit the script, not the sheet"))
  (lib_symbols
    {lib})
  {chr(10).join("  " + it for it in items)}
  (sheet_instances (path "/" (page "1")))
)
'''
OUT.write_text(sch, encoding='utf-8')
OUT.with_suffix('.check.json').write_text(json.dumps({'labels': labels, 'placed': placed, 'pins': {k: v[1] for k, v in LIB.items()}}))
nets = collections.defaultdict(list)
for ref, (sym, val, fp, nm) in PARTS.items():
    for p, n in nm.items(): nets[n].append((ref, p))
(HERE / 'altair-sio.net.json').write_text(json.dumps({'parts': {r: {'sym': s, 'value': v, 'footprint': fp, 'pins': nm} for r, (s, v, fp, nm) in PARTS.items()},
                                                     'nets': nets}, indent=0))
print(f'wrote {OUT.name}: {len(PARTS)} parts, {len(labels)} labels, {len(nets)} nets')
