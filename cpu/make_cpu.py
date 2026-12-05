# Generates altair-cpu.kicad_sch: the CPU card of the Altair 8800 clone, an S-100 card that follows the MITS 8800 CPU
# board circuit (drawings 880-101 Computer CPU & Buffers, 880-102 System Clock, 880-103 CPU On-Board Regulators,
# Altair Schematics, 1975) with a modern layout. KiCad 7 format; every connection is a net label on a pin, so the
# netlist is exactly the labels. Also writes altair-cpu.net.json (parts, footprints, nets) for the PCB script.
#
# Reference designators are new (U1...); each IC's Value keeps the MITS letter, e.g. "74LS367 (IC B)", so the card can
# be checked against the 1975 drawings. Changes from the original are listed in NOTES below and in the README.
import sys, uuid, json, pathlib, collections

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / 'altair-cpu.kicad_sch'
PROJECT = 'altair-cpu'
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
CARD_USES = {1, 2, 3, 18, 19, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46,
             47, 48, 49, 50, 51, 52, 53, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93,
             94, 95, 96, 97, 98, 99, 100}

# ------------------------------------------------------------------ footprints
FP = dict(
    DIP40='Package_DIP:DIP-40_W15.24mm', DIP24='Package_DIP:DIP-24_W15.24mm', DIP16='Package_DIP:DIP-16_W7.62mm',
    DIP14='Package_DIP:DIP-14_W7.62mm', OSC14='Oscillator:Oscillator_DIP-14',
    TO220='Package_TO_SOT_THT:TO-220-3_Vertical', TO92='Package_TO_SOT_THT:TO-92_Inline',
    XTAL='Crystal:Crystal_HC49-U_Vertical', TRIM='Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical',
    R='Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', R2W='Resistor_THT:R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal',
    C='Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm', CP='Capacitor_THT:CP_Radial_D6.3mm_P2.50mm',
    DZ='Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal', H2x5='Connector_PinHeader_2.54mm:PinHeader_2x05_P2.54mm_Vertical',
    H1x3='Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical', EDGE='altair:S100_Card_Edge_2x50_P3.175mm')

# ------------------------------------------------------------------ parts: ref -> (symbol kind, value, footprint, {pin: net})
PARTS = {}
def part(ref, sym, value, fp, nets): PARTS[ref] = (sym, value, FP[fp], {str(k): v for k, v in nets.items()})

# U1: 8080A, IC A
cpu = {1: 'CA10', 2: 'GND', 3: 'CD4', 4: 'CD5', 5: 'CD6', 6: 'CD7', 7: 'CD3', 8: 'CD2', 9: 'CD1', 10: 'CD0', 11: '-5V', 12: 'RESET',
       13: 'HOLD', 14: 'INT', 15: 'PHI2_12V', 16: 'INTE', 17: 'DBIN', 18: '~{WR}', 19: 'SYNC', 20: '+5V', 21: 'HLDA', 22: 'PHI1_12V',
       23: 'READY', 24: 'WAIT', 25: 'CA0', 26: 'CA1', 27: 'CA2', 28: '+12V', 29: 'CA3', 30: 'CA4', 31: 'CA5', 32: 'CA6', 33: 'CA7',
       34: 'CA8', 35: 'CA9', 36: 'CA15', 37: 'CA12', 38: 'CA13', 39: 'CA14', 40: 'CA11'}
part('U1', '8080', '8080A (IC A)', 'DIP40', cpu)

# 74LS367 (8T97) hex buffers: (in, out) pairs; enable pin 1 drives the four on 2/4/6/10, pin 15 the two on 12/14
def buf(ref, letter, pairs, en1, en15):
    n = {8: 'GND', 16: '+5V', 1: en1, 15: en15}
    for i, o, a, b in pairs: n[i] = a; n[o] = b
    part(ref, '74367', f'74LS367 (IC {letter})', 'DIP16', n)
ADEN, DOEN, DIEN, STEN, CCEN = '~{ADDR_EN}', '~{DO_EN}', '~{DI_EN}', '~{STAT_EN}', '~{CC_EN}'
buf('U3', 'B', [(2, 3, 'CA0', 'A0'), (4, 5, 'CA1', 'A1'), (6, 7, 'CA2', 'A2'), (10, 9, 'CA3', 'A3'), (12, 11, 'CA4', 'A4'), (14, 13, 'CA5', 'A5')], ADEN, ADEN)
buf('U4', 'C', [(2, 3, 'CA6', 'A6'), (4, 5, 'CA7', 'A7'), (6, 7, 'CA8', 'A8'), (10, 9, 'CA9', 'A9'), (12, 11, 'CA12', 'A12'), (14, 13, 'CA15', 'A15')], ADEN, ADEN)
buf('U5', 'D', [(10, 9, 'CA10', 'A10'), (6, 7, 'CA11', 'A11'), (2, 3, 'CA13', 'A13'), (4, 5, 'CA14', 'A14'), (12, 11, 'CD0', 'DO0'), (14, 13, 'CD1', 'DO1')], ADEN, DOEN)
buf('U6', 'E', [(4, 5, 'CD2', 'DO2'), (2, 3, 'CD3', 'DO3'), (14, 13, 'CD4', 'DO4'), (12, 11, 'CD5', 'DO5'), (10, 9, 'CD6', 'DO6'), (6, 7, 'CD7', 'DO7')], DOEN, DOEN)
buf('U7', 'F', [(12, 11, 'DI2', 'CD2'), (14, 13, 'DI3', 'CD3'), (2, 3, 'DI4', 'CD4'), (4, 5, 'DI5', 'CD5'), (6, 7, 'DI6', 'CD6'), (10, 9, 'DI7', 'CD7')], DIEN, DIEN)
buf('U8', 'G', [(2, 3, 'ST_INTA', 'SINTA'), (4, 5, 'ST_WO', '~{SWO}'), (6, 7, 'ST_STACK', 'SSTACK'), (10, 9, 'ST_HLTA', 'SHLTA'),
                (14, 13, '~{CLK_2M}', 'CLOCK'), (12, 11, 'POC_RAW', '~{POC}')], STEN, 'GND')
buf('U9', 'H', [(4, 5, 'ST_OUT', 'SOUT'), (2, 3, 'ST_M1', 'SM1'), (6, 7, 'ST_INP', 'SINP'), (10, 9, 'ST_MEMR', 'SMEMR'),
                (14, 13, 'DI0', 'CD0'), (12, 11, 'DI1', 'CD1')], STEN, DIEN)
buf('U10', 'I', [(10, 9, 'RDY_Q', 'READY'), (4, 5, 'HOLD_N', 'HOLD'), (6, 7, 'INT_N', 'INT'), (2, 3, 'RESET_N', 'RESET'),
                 (14, 13, 'PH1', 'PHI1'), (12, 11, 'PH2', 'PHI2')], 'GND', 'GND')
buf('U11', 'J', [(2, 3, 'SYNC', 'PSYNC'), (6, 7, 'DBIN', 'PDBIN'), (12, 11, 'WAIT', 'PWAIT'), (4, 5, '~{WR}', '~{PWR}'),
                 (14, 13, 'HLDA', 'PHLDA'), (10, 9, 'INTE', 'PINTE')], CCEN, CCEN)

# U2: 8212 status latch, IC K. Latches the status byte at PHI1 of each SYNC (DS1/ = PHI1/, DS2 = PSYNC; MD high)
part('U2', '8212', '8212 (IC K)', 'DIP24', {
    1: '~{PH1}', 2: 'MD_STB', 11: 'MD_STB', 13: 'PSYNC', 14: '~{PRESET}', 23: 'NC_8212_INT', 12: 'GND', 24: '+5V',
    16: 'CD0', 15: 'ST_INTA', 18: 'CD1', 17: 'ST_WO', 20: 'CD2', 19: 'ST_STACK', 22: 'CD3', 21: 'ST_HLTA',
    9: 'CD4', 10: 'ST_OUT', 7: 'CD5', 8: 'ST_M1', 5: 'CD6', 6: 'ST_INP', 3: 'CD7', 4: 'ST_MEMR'})

# U12: 7474, IC L. Ready and hold synchronised to PHI2
part('U12', '7474', '74LS74 (IC L)', 'DIP14', {
    1: 'FF_PULL', 4: 'FF_PULL', 10: 'FF_PULL', 13: 'FF_PULL', 2: 'RDY_AND', 3: 'PHI2', 5: 'RDY_Q', 6: 'NC_L6',
    12: '~{PHOLD}', 11: 'PHI2', 9: 'HOLD_Q', 8: 'NC_L8', 7: 'GND', 14: '+5V'})
# U13: 74LS04, IC M
part('U13', '7404', '74LS04 (IC M)', 'DIP14', {
    1: '~{ADD_DSB}', 2: ADEN, 3: '~{DO_DSB}', 4: DOEN, 5: '~{C/C_DSB}', 6: CCEN,
    11: 'HOLD_Q', 10: 'HOLD_N', 9: '~{PINT}', 8: 'INT_N', 13: '~{PRESET}', 12: 'RESET_N', 7: 'GND', 14: '+5V'})
# U14: 7406, IC N. Open-collector drivers pulled to +12 V: the 8080's 12 V clock inputs
part('U14', '7406', '7406 (IC N)', 'DIP14', {
    1: '~{PH1}', 3: '~{PH1}', 5: '~{PH1}', 2: 'PHI1_12V', 4: 'PHI1_12V', 6: 'PHI1_12V',
    9: '~{PH2}', 11: '~{PH2}', 13: '~{PH2}', 8: 'PHI2_12V', 10: 'PHI2_12V', 12: 'PHI2_12V', 7: 'GND', 14: '+5V'})
# U15: 74LS02, IC O. Data-in enable = (DBIN or HLDA) and (RUN or SS); status enable from STAT DSBL
part('U15', '7402', '74LS02 (IC O)', 'DIP14', {
    2: 'PDBIN', 3: 'PHLDA', 1: 'NOR_DBIN', 5: 'RUN', 6: 'SS', 4: 'NOR_RUN', 12: 'NOR_DBIN', 11: 'NOR_RUN', 13: 'DI_GATE',
    8: '~{STAT_DSB}', 9: '~{STAT_DSB}', 10: STEN, 7: 'GND', 14: '+5V'})
# U16: 7404, IC P. 2 MHz crystal oscillator and clock buffers (880-102)
part('U16', '7404', '7404 (IC P)', 'DIP14', {
    1: 'OSC_A', 2: 'OSC_B', 3: 'OSC_C', 4: 'OSC_OUT', 5: 'OSC_OUT', 6: 'XTAL_CLK', 13: 'CLK_SEL', 12: 'CLK_2M',
    11: 'CLK_2M', 10: '~{CLK_2M}', 9: 'GND', 8: 'NC_P8', 7: 'GND', 14: '+5V'})
# U17: 74123, IC Q. Two one-shots make PHI1 and PHI2 from the 2 MHz clock
part('U17', '74123', '74LS123 (IC Q)', 'DIP16', {
    1: 'CLK_2M', 2: '+5V', 3: '+5V', 4: '~{PH1}', 13: 'PH1', 14: 'Q_C1', 15: 'Q_RC1',
    9: 'PH1_DLY', 10: '+5V', 11: '+5V', 5: 'PH2', 12: '~{PH2}', 6: 'Q_C2', 7: 'Q_RC2', 8: 'GND', 16: '+5V'})
# U18: 74LS00, IC R. READY = PRDY and XRDY; data-in buffers off while SSW DSB is low
part('U18', '7400', '74LS00 (IC R)', 'DIP14', {
    4: 'PRDY', 5: 'XRDY', 6: 'RDY_NAND', 12: 'RDY_NAND', 13: 'RDY_NAND', 11: 'RDY_AND', 9: 'DI_GATE', 10: '~{SSW_DSB}', 8: DIEN,
    1: 'GND', 2: 'GND', 3: 'NC_R3', 7: 'GND', 14: '+5V'})
# U19: 7805, IC S (880-103)
part('U19', '7805', '7805 (IC S), on a heatsink', 'TO220', {1: '+8V', 2: 'GND', 3: '+5V'})
# U20: optional 2 MHz can oscillator, selected with JP1 instead of the crystal oscillator (new)
part('U20', 'OSC', '2 MHz oscillator, optional (new)', 'OSC14', {1: 'NC_OSC1', 7: 'GND', 8: 'CAN_CLK', 14: '+5V'})
part('JP1', 'JUMP3', 'Clock: 1-2 crystal, 2-3 can (new)', 'H1x3', {1: 'XTAL_CLK', 2: 'CLK_SEL', 3: 'CAN_CLK'})
part('Y1', 'XTAL', '2.000 MHz', 'XTAL', {1: 'OSC_A', 2: 'OSC_OUT'})
# Q1: power-on clear (R26-R28, C1)
part('Q1', 'NPN', '2N3904 (C5410 on the drawing)', 'TO92', {1: 'GND', 2: 'POC_B', 3: 'POC_RAW'})
# J1: the card edge; J2: the front panel's tap on the 8080's own data bus ("TO DISPLAY/CONTROL BD", 880-101)
part('J1', 'EDGE', 'S-100 card edge', 'EDGE', {n: (BUS[n] if n in CARD_USES else f'NC_EDGE{n}') for n in range(1, 101)})
part('J2', 'H2x5', 'Front panel: 8080 data D0-D7', 'H2x5', {1: 'CD0', 2: 'CD1', 3: 'CD2', 4: 'CD3', 5: 'CD4', 6: 'CD5', 7: 'CD6', 8: 'CD7', 9: 'GND', 10: 'GND'})

# resistors (original numbers kept)
RES = [('R1', '1k', 'DI0', '+5V'), ('R2', '1k', 'DI1', '+5V'), ('R3', '1k', 'DI2', '+5V'), ('R4', '1k', 'DI3', '+5V'),
       ('R5', '1k', 'DI4', '+5V'), ('R6', '1k', 'DI5', '+5V'), ('R7', '1k', 'DI6', '+5V'), ('R8', '1k', 'DI7', '+5V'),
       ('R9', '4.7k', 'CD0', '+5V'), ('R10', '4.7k', 'CD1', '+5V'), ('R11', '4.7k', 'CD2', '+5V'), ('R12', '4.7k', 'CD3', '+5V'),
       ('R13', '4.7k', 'CD4', '+5V'), ('R14', '4.7k', 'CD5', '+5V'), ('R15', '4.7k', 'CD6', '+5V'), ('R16', '4.7k', 'CD7', '+5V'),
       ('R17', '1k', 'PRDY', '+5V'), ('R18', '1k', 'XRDY', '+5V'), ('R19', '1k', '~{ADD_DSB}', '+5V'), ('R20', '1k', '~{DO_DSB}', '+5V'),
       ('R21', '1k', '~{STAT_DSB}', '+5V'), ('R22', '1k', '~{C/C_DSB}', '+5V'), ('R23', '1k', '~{PHOLD}', '+5V'),
       ('R24', '1k', '~{PINT}', '+5V'), ('R25', '1k', '~{PRESET}', '+5V'),
       ('R26', '47k', '+5V', 'POC_TOP'), ('R27', '47k', 'POC_B', 'GND'), ('R28', '20k', 'POC_TOP', 'POC_RAW'),
       ('R29', '470', 'PHI1_12V', '+12V'), ('R30', '470', 'PHI1_12V', '+12V'), ('R32', '470', 'PHI2_12V', '+12V'), ('R33', '470', 'PHI2_12V', '+12V'),
       ('R35', '1k', 'MD_STB', '+5V'), ('R36', '1k', 'FF_PULL', '+5V'),
       ('R37', '1k', '+5V', 'OSC_A'), ('R38', '330', 'OSC_A', 'GND'), ('R39', '1k', '+5V', 'OSC_C'), ('R40', '330', 'OSC_C', 'GND'),
       ('R41', '10k', '+5V', 'R41_TRIM'), ('R42', '4.7k', '+5V', 'R42_TRIM'), ('R43', '560', 'PH1', 'PH1_DLY'),
       ('R44', '1k', 'RUN', '+5V'), ('R47', '10k', '~{SSW_DSB}', '+5V')]
for r, v, a, b in RES: part(r, 'R', v, 'R', {1: a, 2: b})
part('R45', 'R', '220 1W', 'R2W', {1: '-16V', 2: '-5V'})
part('R46', 'R', '0 (wire link) for ATX; 33 2W for +16 V', 'R2W', {1: '+16V', 2: '+12V'})
part('RV1', 'TRIM', '10k trim (PHI1 width)', 'TRIM', {1: 'R41_TRIM', 2: 'Q_RC1', 3: 'Q_RC1'})
part('RV2', 'TRIM', '5k trim (PHI2 width)', 'TRIM', {1: 'R42_TRIM', 2: 'Q_RC2', 3: 'Q_RC2'})
part('D1', 'ZENER', '1N4742A 12V: NOT fitted for ATX', 'DZ', {1: '+12V', 2: 'GND'})      # 1 = cathode
part('D2', 'ZENER', '1N4733A 5.1V', 'DZ', {1: 'GND', 2: '-5V'})
# capacitors
CAPS = [('C1', '0.1uF', 'POC_TOP', 'POC_B'), ('C2', '0.1uF', '+5V', 'GND'), ('C3', '0.01uF', 'OSC_B', 'OSC_C'),
        ('C4', '10pF', 'Q_C1', 'Q_RC1'), ('C5', '100pF', 'Q_C2', 'Q_RC2'), ('C6', '22pF', 'PH1_DLY', 'GND'),
        ('C7', '0.1uF', '+12V', 'GND'), ('C8', '0.1uF', '-5V', 'GND')]
for c, v, a, b in CAPS: part(c, 'C', v, 'C', {1: a, 2: b})
part('C9', 'CP', '47uF 25V', 'CP', {1: 'GND', 2: '-5V'})
part('C10', 'CP', '47uF 25V', 'CP', {1: '+12V', 2: 'GND'})
part('C11', 'CP', '47uF 25V', 'CP', {1: '+8V', 2: 'GND'})
part('C12', 'CP', '47uF 25V', 'CP', {1: '+5V', 2: 'GND'})
for i in range(1, 21): part(f'C{100 + i}', 'C', '0.1uF', 'C', {1: '+5V', 2: 'GND'})    # SC1-SC20 suppressor caps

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
             ('74123', 'U'), ('7805', 'U'), ('OSC', 'U'), ('JUMP3', 'JP'), ('XTAL', 'Y'), ('NPN', 'Q'), ('H2x5', 'J')]:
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
order = ['J1', 'U1', 'U2', 'U3', 'U4', 'U5', 'U6', 'U7', 'U8', 'U9', 'U10', 'U11', 'U12', 'U13', 'U14', 'U15', 'U16', 'U17', 'U18',
         'U19', 'U20', 'JP1', 'Y1', 'Q1', 'J2']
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
    'ALTAIR 8800 CLONE: CPU CARD. Circuit after MITS 880-101 (CPU & buffers), 880-102 (system clock), 880-103 (on-board regulators), 1975.',
    'IC letters (IC A, IC B...) in each Value are the MITS drawing letters. Resistor numbers R1-R46 are the drawing\'s; C1-C12 too; C101-C120 are SC1-SC20.',
    'Changes from the original:',
    ' - 8T97 bus buffers replaced by their pin-for-pin equivalent, the 74LS367 (8T97 / DM8097 also fit).',
    ' - R41 and R42 (one-shot timing) are a fixed resistor plus a 3296W trimmer (RV1, RV2) so PHI1 and PHI2 can be set on a scope.',
    ' - C4 is 10 pF: its first digit is lost in the scan (it reads "0pF"); trim RV1 for PHI1 width. R43 reads "580"; 560 is fitted.',
    ' - JP1 and U20 (new): a 2 MHz can oscillator can replace the crystal oscillator.',
    ' - +12 V: the bus carries ATX +12 V on the +16 V line, so R46 is a wire link and the 12 V zener D1 is NOT fitted.',
    '   With a real +16 V supply fit R46 = 33 ohm 2 W and D1.',
    ' - -5 V: R45 220 ohm and D2 5.1 V zener from the -16 V line, as the original (works from ATX -12 V: about 31 mA).',
    ' - R47 10k pull-up on SSW DSB (new) so the card runs without the front panel.',
    ' - J2 (2x5) is the front panel\'s tap on the 8080\'s own data bus (880-101: "TO DISPLAY/CONTROL BD").',
    ' - Q1 power-on clear: 2N3904 or any small NPN (drawing: C5410). TO-92 pins E-B-C.',
]
for i, n in enumerate(NOTES): text(n, 25.4, 20.32 + i * 2.54, 1.5)

lib = '\n    '.join(d for d, _ in LIB.values())
sch = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid "{ROOT}")
  (paper "A0")
  (title_block (title "Altair 8800 clone: CPU card") (date "2026-12-03") (rev "A") (company "fdimer")
    (comment 1 "Circuit per MITS 880-101, 880-102, 880-103 (1975)")
    (comment 2 "Generated by make_cpu.py: edit the script, not the sheet"))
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
(HERE / 'altair-cpu.net.json').write_text(json.dumps({'parts': {r: {'sym': s, 'value': v, 'footprint': fp, 'pins': nm} for r, (s, v, fp, nm) in PARTS.items()},
                                                     'nets': nets}, indent=0))
print(f'wrote {OUT.name}: {len(PARTS)} parts, {len(labels)} labels, {len(nets)} nets')
