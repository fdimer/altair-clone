# Generates altair-mem.kicad_sch: a 16K static memory card for the Altair 8800 clone, following the MITS 88-16MCS
# (16K Static Memory, schematic in the April 1977 manual) with its 32 x 4200 RAMs (4K x 1) replaced by 8 x 6116-type
# 2K x 8 static RAMs (6116, 2128). KiCad 7 format; every connection is a net label on a pin. Also writes
# altair-mem.net.json for the PCB script. IC Values keep the MITS letters ("74LS04 (IC R)").
import sys, uuid, json, pathlib, collections

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / 'altair-mem.kicad_sch'
PROJECT = 'altair-mem'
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
CARD_USES = {1, 50, 51, 100, 79, 80, 81, 31, 30, 29, 82, 83, 84, 34, 37, 87, 33, 85, 86, 32,   # power, A0-A15
             36, 35, 88, 89, 38, 39, 40, 90, 95, 94, 41, 42, 91, 92, 93, 43,                   # DO0-7, DI0-7
             76, 25, 68, 47, 78, 77, 45}                                                      # PSYNC PHI1 MWRITE SMEMR PDBIN PWR/ SOUT

FP = dict(DIP24W='Package_DIP:DIP-24_W15.24mm', DIP20='Package_DIP:DIP-20_W7.62mm', DIP16='Package_DIP:DIP-16_W7.62mm',
          DIP14='Package_DIP:DIP-14_W7.62mm', TO220='Package_TO_SOT_THT:TO-220-3_Vertical', SW4='Button_Switch_THT:SW_DIP_SPSTx04_Slide_9.78x12.34mm_W7.62mm_P2.54mm',
          R='Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', C='Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm',
          CP='Capacitor_THT:CP_Radial_D6.3mm_P2.50mm', H1x3='Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',
          EDGE='altair:S100_Card_Edge_2x50_P3.175mm')
PARTS = {}
def part(ref, sym, value, fp, nets): PARTS[ref] = (sym, value, FP[fp], {str(k): v for k, v in nets.items()})
V5 = {7: 'GND', 14: '+5V'}
# ---- address: R and T invert A0-A11 (as the original); H inverts A12-A15 and DO7
part('U1', '7404', '74LS04 (IC R)', 'DIP14', {**V5, 1: 'A0', 2: 'RA0', 3: 'A1', 4: 'RA1', 5: 'A2', 6: 'RA2', 9: 'A3', 8: 'RA3', 11: 'A4', 10: 'RA4', 13: 'A5', 12: 'RA5'})
part('U2', '7404', '74LS04 (IC T)', 'DIP14', {**V5, 1: 'A6', 2: 'RA6', 13: 'A7', 12: 'RA7', 3: 'A8', 4: 'RA8', 11: 'A9', 10: 'RA9', 9: 'A10', 8: 'RA10', 5: 'A11', 6: '~{A11}'})
part('U3', '7404', '74LS04 (IC H)', 'DIP14', {**V5, 1: 'A12', 2: '~{A12}', 3: 'A13', 4: '~{A13}', 11: 'A14', 10: '~{A14}', 13: 'A15', 12: '~{A15}',
                                               9: 'DO7', 8: '~{DO7}', 5: 'WR_SEL', 6: '~{WBUF_EN}'})
# ---- board select: G (74LS139) half 2 decodes A14/A15; SW1 picks the 16K block -> TP1 (low = this card)
part('U4', '74139', '74LS139 (IC G)', 'DIP16', {8: 'GND', 16: '+5V', 15: 'GND', 14: '~{A14}', 13: '~{A15}', 12: 'BLK_C000', 11: 'BLK_8000', 10: 'BLK_4000', 9: 'BLK_0000',
                                                 1: 'GND', 2: 'GND', 3: 'GND', 4: 'NC_G4', 5: 'NC_G5', 6: 'NC_G6', 7: 'NC_G7'})
part('SW1', 'SW4', '16K block: 1 = 0000, 2 = 4000, 3 = 8000, 4 = C000', 'SW4',
     {1: 'BLK_0000', 8: '~{TP1}', 2: 'BLK_4000', 7: '~{TP1}', 3: 'BLK_8000', 6: '~{TP1}', 4: 'BLK_C000', 5: '~{TP1}'})
part('R1', 'R', '10k', 'R', {1: '~{TP1}', 2: '+5V'})       # new: no switch on = card off, not floating
# ---- 2K chip select: 74LS138 in place of G half 1 + F + E + R1-R4 (the 4200s wanted 12 V chip selects)
part('U5', '74138', '74LS138 (new: chip select)', 'DIP16', {8: 'GND', 16: '+5V', 1: '~{A11}', 2: '~{A12}', 3: '~{A13}', 6: '+5V', 4: '~{CS}', 5: '~{TP1}',
     15: '~{CS7}', 14: '~{CS6}', 13: '~{CS5}', 12: '~{CS4}', 11: '~{CS3}', 10: '~{CS2}', 9: '~{CS1}', 7: '~{CS0}'})
# ---- control: L (74LS04) inverts the bus inputs; M (74LS27), N (74LS02) and K (74LS74) time the read, as the original
part('U6', '7404', '74LS04 (IC L)', 'DIP14', {**V5, 3: 'PSYNC', 4: '~{PSYNC_I}', 11: 'PHI1', 10: '~{PHI1_I}', 13: 'MWR', 12: '~{MWR_I}',
                                               5: 'SMEMR', 6: '~{SMEMR_I}', 9: 'PDBIN', 8: '~{PDBIN_I}', 1: 'M8', 2: '~{BUS_EN}'})
part('U7', '7427', '74LS27 (IC M)', 'DIP14', {**V5, 13: '~{TP1}', 2: '~{DO7}', 1: '~{PSYNC_I}', 12: 'RD_START',
                                               3: 'TP2', 4: 'WR_SEL', 5: 'GND', 6: '~{CS}', 10: '~{TP1}', 11: '~{SMEMR_I}', 9: '~{PDBIN_I}', 8: 'M8'})
part('U8', '7402', '74LS02 (IC N)', 'DIP14', {**V5, 5: '~{PHI1_I}', 6: 'GND', 4: 'PHI1_CLK', 3: '~{TP1}', 2: '~{MWR_I}', 1: 'WR_SEL',
                                               11: '~{CS}', 12: 'GND', 13: 'STB', 8: '~{PWR}', 9: 'SOUT', 10: 'MWR_LOCAL'})
part('U9', '7474', '74LS74 (IC K)', 'DIP14', {**V5, 12: 'RD_START', 11: 'PHI1_CLK', 9: 'TP2', 8: 'NC_K8', 10: '+5V', 13: '+5V',
                                               1: '+5V', 4: '+5V', 2: 'GND', 3: 'GND', 5: 'NC_K5', 6: 'NC_K6'})
part('JP1', 'JUMP3', 'MWRITE: 1-2 from bus (front panel), 2-3 local (new)', 'H1x3', {1: 'MWRITE', 2: 'MWR', 3: 'MWR_LOCAL'})
# ---- read/write lines: E (7406) with R5 makes /OE (high while writing); W buffers /WE
part('U10', '7406', '7406 (IC E)', 'DIP14', {**V5, 3: '~{MWR_I}', 4: '~{OE}', 1: 'GND', 2: 'NC_E2', 5: 'GND', 6: 'NC_E6', 9: 'GND', 8: 'NC_E8',
                                              11: 'GND', 10: 'NC_E10', 13: 'GND', 12: 'NC_E12'})
part('R5', 'R', '1k', 'R', {1: '~{OE}', 2: '+5V'})
# ---- data in: U (74LS244 in place of the 74L04 inverters) drives the RAM I/O only while writing to this card
part('U11', '74244', '74LS244 (IC U, new type)', 'DIP20', {10: 'GND', 20: '+5V', 1: '~{WBUF_EN}', 19: '~{WBUF_EN}',
     2: 'DO0', 18: 'RD0', 4: 'DO1', 16: 'RD1', 6: 'DO2', 14: 'RD2', 8: 'DO3', 12: 'RD3', 11: 'DO4', 9: 'RD4', 13: 'DO5', 7: 'RD5', 15: 'DO6', 5: 'RD6', 17: 'DO7', 3: 'RD7'})
# ---- data out: S (8212) latches the RAM output while the card is selected (STB) and holds it for the front panel
part('U12', '8212', '8212 (IC S)', 'DIP24W', {12: 'GND', 24: '+5V', 1: 'GND', 2: 'GND', 13: '+5V', 14: '+5V', 11: 'STB', 23: 'NC_S23',
     3: 'RD4', 4: 'LD4', 5: 'RD5', 6: 'LD5', 7: 'RD6', 8: 'LD6', 9: 'RD7', 10: 'LD7', 16: 'RD0', 15: 'LD0', 18: 'RD1', 17: 'LD1', 20: 'RD2', 19: 'LD2', 22: 'RD3', 21: 'LD3'})
# V and W (74LS367): latched data onto DI0-7 while PDBIN, SMEMR and the card are all true
part('U13', '74367', '74LS367 (IC V)', 'DIP16', {8: 'GND', 16: '+5V', 1: '~{BUS_EN}', 15: '~{BUS_EN}', 6: 'LD0', 7: 'DI0', 10: 'LD1', 9: 'DI1', 14: 'LD3', 13: 'DI3',
     2: 'LD5', 3: 'DI5', 4: 'LD6', 5: 'DI6', 12: 'LD7', 11: 'DI7'})
part('U14', '74367', '74LS367 (IC W)', 'DIP16', {8: 'GND', 16: '+5V', 1: '~{BUS_EN}', 15: 'GND', 4: 'LD2', 5: 'DI2', 2: 'LD4', 3: 'DI4',
     14: '~{MWR_I}', 13: '~{WE}', 6: 'GND', 7: 'NC_W7', 10: 'GND', 9: 'NC_W9', 12: 'GND', 11: 'NC_W11'})
# ---- the RAMs: 8 x 2K x 8, one per 2K of the card's 16K
for k in range(8):
    n = {12: 'GND', 24: '+5V', 18: f'~{{CS{k}}}', 20: '~{OE}', 21: '~{WE}'}
    for a, p in zip(range(11), [8, 7, 6, 5, 4, 3, 2, 1, 23, 22, 19]): n[p] = f'RA{a}'
    for d, p in zip(range(8), [9, 10, 11, 13, 14, 15, 16, 17]): n[p] = f'RD{d}'
    part(f'U{15 + k}', '6116', '6116 / 2128 2K x 8 SRAM', 'DIP24W', n)
part('U23', '7805', '7805 (VR-2), on a heatsink', 'TO220', {1: '+8V', 2: 'GND', 3: '+5V'})
part('J1', 'EDGE', 'S-100 card edge', 'EDGE', {n: (BUS[n] if n in CARD_USES else f'NC_EDGE{n}') for n in range(1, 101)})
part('C1', 'CP', '47uF 25V', 'CP', {1: '+8V', 2: 'GND'})
part('C2', 'CP', '47uF 25V', 'CP', {1: '+5V', 2: 'GND'})
for i in range(1, 24): part(f'C{100 + i}', 'C', '0.1uF', 'C', {1: '+5V', 2: 'GND'})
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
             ('74123', 'U'), ('7805', 'U'), ('OSC', 'U'), ('JUMP3', 'JP'), ('XTAL', 'Y'), ('NPN', 'Q'), ('H2x5', 'J'), ('7427', 'U'), ('74139', 'U'), ('74138', 'U'), ('74244', 'U'), ('6116', 'U'), ('SW4', 'SW')]:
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
order = ['J1'] + [f'U{i}' for i in range(1, 24)] + ['SW1', 'JP1']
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
    'ALTAIR 8800 CLONE: 16K STATIC MEMORY CARD, after the MITS 88-16MCS (1976-77). IC letters in each Value are the MITS ones.',
    'Changes from the original, all from the RAM swap (32 x 4200, 4K x 1, to 8 x 6116/2128, 2K x 8):',
    ' - Chip select: one 74LS138 (A11-A13, enabled by TP1/ and CS/) replaces G half 1, F, E and R1-R4 (the 4200s wanted +12 V chip selects).',
    ' - The 6116 has common I/O: U is a 74LS244 that drives the RAM only while this card is written (U3 pin 6 = not WR_SEL); the',
    '   original\'s inverters U are gone, as is the data inversion inside the 4200.',
    ' - /OE = E4 (with R5): high during a write. /WE = buffered MWRITE/ (W14-13), the original\'s TP4 path.',
    ' - Only +5 V: the 7812 (VR-1), R6 and the -5 V zener are gone.',
    ' - JP1 (new): MWRITE from the bus (the front panel makes it) or made here as PWR and not SOUT (N 8,9 -> 10), for use without a front panel.',
    ' - R1 (new): 10k pull-up on TP1/ so the card is off when no switch is on.',
    'SW1: turn on ONE switch: 1 = 0000-3FFF, 2 = 4000-7FFF, 3 = 8000-BFFF, 4 = C000-FFFF.',
]
for i, n in enumerate(NOTES): text(n, 25.4, 20.32 + i * 2.54, 1.5)

lib = '\n    '.join(d for d, _ in LIB.values())
sch = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid "{ROOT}")
  (paper "A0")
  (title_block (title "Altair 8800 clone: 16K static memory card") (date "2026-12-03") (rev "A") (company "fdimer")
    (comment 1 "Circuit after the MITS 88-16MCS, RAMs changed to 6116/2128")
    (comment 2 "Generated by make_mem.py: edit the script, not the sheet"))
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
(HERE / 'altair-mem.net.json').write_text(json.dumps({'parts': {r: {'sym': s, 'value': v, 'footprint': fp, 'pins': nm} for r, (s, v, fp, nm) in PARTS.items()},
                                                     'nets': nets}, indent=0))
print(f'wrote {OUT.name}: {len(PARTS)} parts, {len(labels)} labels, {len(nets)} nets')
