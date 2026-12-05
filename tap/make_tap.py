# Generates altair-tap.kicad_sch: the bus tap card that connects the Altair 8800 clone's front panel to the S-100 bus.
import sys, uuid, json, pathlib, collections

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / 'altair-tap.kicad_sch'
PROJECT = 'altair-tap'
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

FP = dict(TO220='altair:TO-220-3_Horizontal_TabDown_GndPad', C='Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm',
          CP='Capacitor_THT:CP_Radial_D6.3mm_P2.50mm', IDC40='Connector_IDC:IDC-Header_2x20_P2.54mm_Vertical',
          IDC50='Connector_IDC:IDC-Header_2x25_P2.54mm_Vertical', LED='LED_THT:LED_D3.0mm',
          R='Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', EDGE='altair:S100_Card_Edge_2x50_P3.175mm')
PARTS = {}
def part(ref, sym, value, fp, nets): PARTS[ref] = (sym, value, FP[fp], {str(k): v for k, v in nets.items()})
sys.path.insert(0, str(HERE.parent / 'fp'))
from fp_parts import cable_a_pins, cable_b_pins, BUSPIN
def busnet(sig): return BUS[BUSPIN[sig]] if sig in BUSPIN else sig
part('J2', 'IDC50', 'Cable A to the front panel J1', 'IDC50', {k: busnet(v) for k, v in cable_a_pins().items()})
part('J3', 'IDC40', 'Cable B to the front panel J2', 'IDC40', {k: busnet(v) for k, v in cable_b_pins().items()})
used = {n for p in ('J2', 'J3') for n in PARTS[p][3].values()}
CARD_USES = {n for n, name in BUS.items() if name in used} | {1, 51, 50, 100}
part('J1', 'EDGE', 'S-100 card edge', 'EDGE', {n: (BUS[n] if n in CARD_USES else f'NC_EDGE{n}') for n in range(1, 101)})
# the panel's 7805s (880-104's IC P, and a second for the VFD module), flat on the card: the tab is ground, on the pour
part('U1', '7805', '7805 (panel 5V; flat, tab bolted to the ground pad)', 'TO220', {1: '+8V', 2: 'GND', 3: '+5V'})
part('U2', '7805', '7805 (VFD 5V; flat, tab bolted to the ground pad)', 'TO220', {1: '+8V', 2: 'GND', 3: '+5V_VFD'})
part('C1', 'CP', '47uF 25V', 'CP', {1: '+8V', 2: 'GND'})
part('C2', 'CP', '47uF 25V', 'CP', {1: '+5V', 2: 'GND'})
part('C3', 'CP', '47uF 25V', 'CP', {1: '+5V_VFD', 2: 'GND'})
part('C4', 'C', '0.1uF', 'C', {1: '+8V', 2: 'GND'})
part('C5', 'C', '0.1uF', 'C', {1: '+5V', 2: 'GND'})
part('C6', 'C', '0.1uF', 'C', {1: '+5V_VFD', 2: 'GND'})
part('D1', 'LED', 'LED: panel +5 V', 'LED', {1: 'GND', 2: 'LED_A'})
part('R1', 'R', '1k', 'R', {1: 'LED_A', 2: '+5V'})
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
PINNAMES['IDC50'] = {i: str(i) for i in range(1, 51)}
PINNAMES['IDC40'] = {i: str(i) for i in range(1, 41)}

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
for k, r in [('7805', 'U'), ('IDC50', 'J'), ('IDC40', 'J')]:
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
libsym('LED', 'D', poly([(-1.27, -1.27), (1.27, -1.27)]) + ' ' + poly([(-1.27, 1.27), (1.27, 1.27), (0, -1.27), (-1.27, 1.27)]),
       [('passive', 0, -3.81, 90, 2.54, 'K', '1'), ('passive', 0, 3.81, 270, 2.54, 'A', '2')], 'LED: cathode (1) down', False)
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
order = ['J1', 'J2', 'J3', 'U1', 'U2']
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
    'ALTAIR 8800 CLONE: BUS TAP CARD for the front panel. The original D/C board was wired to the bus; here an S-100 card',
    'takes the panel\'s signals to two ribbon cables (pinout shared with the panel: fp/fp_parts.py) and makes its +5 V.',
    'J2: cable A (50-way) display signals, a ground after every three. J3: cable B (40-way) control signals each beside a ground, +5 V.',
]
for i, n in enumerate(NOTES): text(n, 25.4, 20.32 + i * 2.54, 1.5)

lib = '\n    '.join(d for d, _ in LIB.values())
sch = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid "{ROOT}")
  (paper "A0")
  (title_block (title "Altair 8800 clone: front panel bus tap card") (date "2026-12-04") (rev "A") (company "fdimer")
    (comment 1 "Front panel connections, MITS 880-110 bus")
    (comment 2 "Generated by make_tap.py: edit the script, not the sheet"))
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
(HERE / 'altair-tap.net.json').write_text(json.dumps({'parts': {r: {'sym': s, 'value': v, 'footprint': fp, 'pins': nm} for r, (s, v, fp, nm) in PARTS.items()},
                                                     'nets': nets}, indent=0))
print(f'wrote {OUT.name}: {len(PARTS)} parts, {len(labels)} labels, {len(nets)} nets')
