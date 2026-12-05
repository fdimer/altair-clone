# Generates altair-backplane.kicad_sch: the S-100 backplane of the Altair 8800 clone, with its power section.
# KiCad 7 file format (KiCad 8 and 9 open it). Every connection is a net label placed on a pin's connection point;
# there are no wires, so the netlist is exactly the labels.
#
# Bus: MITS drawing 880-110 "System Bus Structure" (Altair Schematics, 1975). Pins 1 and 51 are drawn there as
# "+5 V" but carry the power supply's unregulated +8 V (drawing 880-109; each card has its own 7805); pins 2 and 52
# carry +16 V and -16 V unregulated (the drawing says 15 V). Pins 20 (UNPROTECT), 53 (SSW DSB) and 70 (PROTECT) are
# Altair signals: IEEE-696 later made them ground, so this backplane must NOT ground them.
#
# Power (the clone's plan): an ATX supply through a breakout board (+12 V, -12 V, GND), a buck module set to 8.0 V
# for the +8 V lines, and the ATX +/-12 V straight onto the +/-16 V lines, each through its own fuse with an LED after
# it. Cards regulate as the originals did (7805 from +8 V); where an original card regulates +/-16 V down to +/-12 V,
# the clone's card fits a jumper instead.
#
# Usage: python3 make_backplane.py [slots]   (default 8)
import sys, uuid, pathlib

SLOTS = int(sys.argv[1]) if len(sys.argv) > 1 else 8
OUT = pathlib.Path(__file__).with_name('altair-backplane.kicad_sch')
PROJECT = 'altair-backplane'
G = 1.27                       # KiCad's 50 mil grid
U = lambda: str(uuid.uuid4())
ROOT = U()
def f(v): return ('%.2f' % v).rstrip('0').rstrip('.')

# ---- the bus, pin by pin (880-110). ~{...} draws an overbar (active low) ----
BUS = {1: '+8V', 2: '+16V', 3: 'XRDY', **{4 + i: f'~{{VI{i}}}' for i in range(8)},
       18: '~{STAT_DSB}', 19: '~{C/C_DSB}', 20: 'UNPROT', 21: 'SS', 22: '~{ADD_DSB}', 23: '~{DO_DSB}', 24: 'PHI2', 25: 'PHI1',
       26: 'PHLDA', 27: 'PWAIT', 28: 'PINTE', 29: 'A5', 30: 'A4', 31: 'A3', 32: 'A15', 33: 'A12', 34: 'A9', 35: 'DO1', 36: 'DO0',
       37: 'A10', 38: 'DO4', 39: 'DO5', 40: 'DO6', 41: 'DI2', 42: 'DI3', 43: 'DI7', 44: 'SM1', 45: 'SOUT', 46: 'SINP', 47: 'SMEMR',
       48: 'SHLTA', 49: 'CLOCK', 50: 'GND',
       51: '+8V', 52: '-16V', 53: '~{SSW_DSB}', 54: '~{EXT_CLR}', 68: 'MWRITE', 69: '~{PS}', 70: 'PROT', 71: 'RUN', 72: 'PRDY',
       73: '~{PINT}', 74: '~{PHOLD}', 75: '~{PRESET}', 76: 'PSYNC', 77: '~{PWR}', 78: 'PDBIN', 79: 'A0', 80: 'A1', 81: 'A2', 82: 'A6',
       83: 'A7', 84: 'A8', 85: 'A13', 86: 'A14', 87: 'A11', 88: 'DO2', 89: 'DO3', 90: 'DO7', 91: 'DI4', 92: 'DI5', 93: 'DI6',
       94: 'DI1', 95: 'DI0', 96: 'SINTA', 97: '~{SWO}', 98: 'SSTACK', 99: '~{POC}', 100: 'GND'}
for n in list(range(12, 18)) + list(range(55, 68)): BUS[n] = f'BUS{n}'   # unused on the Altair, bussed for later cards
assert sorted(BUS) == list(range(1, 101))

# ---- symbol library (embedded in the schematic) ----
FONT = '(effects (font (size 1.27 1.27)))'
HIDE = '(effects (font (size 1.27 1.27)) hide)'
def prop(name, val, x=0, y=0, hide=False, i=0):
    return f'(property "{name}" "{val}" (at {f(x)} {f(y)} 0) {HIDE if hide else FONT})'
def pin(kind, x, y, ang, length, name, num):
    return f'(pin {kind} line (at {f(x)} {f(y)} {ang}) (length {f(length)}) (name "{name}" {FONT}) (number "{num}" {FONT}))'
LIB = {}   # lib_id -> (definition text, {pin number: (x, y)} connection points in library coordinates)
def libsym(name, ref, graphics, pins, desc='', pin_names=True):
    pts = {num: (x, y) for (_, x, y, _, _, _, num) in pins}
    body = ' '.join(pin(*p) for p in pins)
    pn = '(pin_names (offset 1.016))' if pin_names else '(pin_names hide)'
    LIB['altair:' + name] = (f'''(symbol "altair:{name}" {pn} (in_bom yes) (on_board yes)
      {prop("Reference", ref, 0, 0)} {prop("Value", name, 0, 0)} {prop("Footprint", "", hide=True)} {prop("Datasheet", "", hide=True)} {prop("Description", desc, hide=True)}
      (symbol "{name}_0_1" {graphics})
      (symbol "{name}_1_1" {body}))''', pts)
rect = lambda x1, y1, x2, y2: f'(rectangle (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) (stroke (width 0.254) (type default)) (fill (type background)))'
poly = lambda pts, fill='none': '(polyline (pts ' + ' '.join(f'(xy {f(x)} {f(y)})' for x, y in pts) + f') (stroke (width 0.254) (type default)) (fill (type {fill})))'

# S-100 slot: pins 1-50 down the left, 51-100 down the right, as on the card's two sides
slot_pins = []
for k in range(50):
    y = (24.5 - k) * 2.54
    slot_pins.append(('passive', -12.7, y, 0, 5.08, BUS[k + 1], str(k + 1)))
    slot_pins.append(('passive', 12.7, y, 180, 5.08, BUS[k + 51], str(k + 51)))
libsym('S100_Slot', 'J', rect(-7.62, 64.77, 7.62, -64.77), slot_pins, 'S-100 (Altair) bus slot, 100 contacts at 0.125 in')
# two-terminal parts, vertical: pin 1 at the top, pin 2 at the bottom (LED: anode on top)
libsym('R', 'R', rect(-1.016, 2.54, 1.016, -2.54), [('passive', 0, 3.81, 270, 1.27, '~', '1'), ('passive', 0, -3.81, 90, 1.27, '~', '2')], 'Resistor', False)
libsym('C', 'C', poly([(-2.032, 0.762), (2.032, 0.762)]) + ' ' + poly([(-2.032, -0.762), (2.032, -0.762)]),
       [('passive', 0, 3.81, 270, 3.048, '~', '1'), ('passive', 0, -3.81, 90, 3.048, '~', '2')], 'Capacitor', False)
libsym('CP', 'C', poly([(-2.286, 0.762), (2.286, 0.762)]) + ' ' + rect(-2.286, -0.762, 2.286, -1.27) + ' ' + poly([(-1.778, 2.286), (-0.762, 2.286)]) + ' ' + poly([(-1.27, 2.794), (-1.27, 1.778)]),
       [('passive', 0, 3.81, 270, 3.048, '+', '1'), ('passive', 0, -3.81, 90, 2.54, '-', '2')], 'Polarised capacitor', False)
libsym('Fuse', 'F', rect(-0.762, 2.54, 0.762, -2.54) + ' ' + poly([(0, 2.54), (0, -2.54)]), [('passive', 0, 3.81, 270, 1.27, '~', '1'), ('passive', 0, -3.81, 90, 1.27, '~', '2')], 'Fuse', False)
libsym('LED', 'D', poly([(-1.27, -0.635), (1.27, -0.635)]) + ' ' + poly([(-1.27, 1.27), (1.27, 1.27), (0, -0.635), (-1.27, 1.27)]),
       [('passive', 0, 3.81, 270, 2.54, 'A', '2'), ('passive', 0, -3.81, 90, 3.175, 'K', '1')], 'LED: anode (2) up, cathode (1) down', False)
def conn(n, names=None):
    top = (n - 1) * 1.27
    libsym(f'Conn_01x{n:02d}', 'J', rect(-2.54, top + 2.54, 2.54, -top - 2.54),
           [('passive', -7.62, top - 2.54 * i, 0, 5.08, (names or {}).get(i + 1, 'Pin_' + str(i + 1)), str(i + 1)) for i in range(n)], f'{n}-way connector')
conn(4); conn(8)
libsym('INA219_Module', 'U', rect(-7.62, 8.89, 7.62, -8.89),
       [('passive', -12.7, 6.35 - 2.54 * i, 0, 5.08, nm, str(i + 1)) for i, nm in enumerate(['VCC', 'GND', 'SCL', 'SDA', 'VIN-', 'VIN+'])],
       'INA219 current/voltage monitor breakout, 6-pin 0.1 in header (check your module\'s pin order)')
libsym('TestPoint', 'TP', '(circle (center 0 3.302) (radius 0.762) (stroke (width 0.254) (type default)) (fill (type none)))',
       [('passive', 0, 0, 90, 2.54, '1', '1')], 'Test point', False)
libsym('Buck_Module', 'U', rect(-7.62, 5.08, 7.62, -5.08),
       [('passive', -12.7, 2.54, 0, 5.08, 'IN+', '1'), ('passive', -12.7, -2.54, 0, 5.08, 'IN-', '2'), ('passive', 12.7, 2.54, 180, 5.08, 'OUT+', '3'), ('passive', 12.7, -2.54, 180, 5.08, 'OUT-', '4')],
       'DC-DC buck module (XL4016 type), four solder points')

# ---- placing things ----
items, labels, placed = [], [], []    # placed: (ref, lib_id, sx, sy) for checking
def place(lib_id, ref, value, sx, sy, fp='', ref_at=None, val_at=None, netmap=None, desc_side='right', on_board=True):
    """put a symbol at (sx, sy) and a label on each pin given in netmap {pin: net}"""
    defn, pts = LIB[lib_id]
    rx, ry = ref_at or (sx + 3.81, sy - 1.27); vx, vy = val_at or (sx + 3.81, sy + 1.27)
    pins = ' '.join(f'(pin "{n}" (uuid "{U()}"))' for n in pts)
    items.append(f'''(symbol (lib_id "{lib_id}") (at {f(sx)} {f(sy)} 0) (unit 1) (in_bom yes) (on_board {'yes' if on_board else 'no'}) (dnp no) (uuid "{U()}")
    (property "Reference" "{ref}" (at {f(rx)} {f(ry)} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Value" "{value}" (at {f(vx)} {f(vy)} 0) (effects (font (size 1.27 1.27)) (justify left)))
    (property "Footprint" "{fp}" (at {f(sx)} {f(sy)} 0) {HIDE})
    (property "Datasheet" "" (at {f(sx)} {f(sy)} 0) {HIDE})
    {pins}
    (instances (project "{PROJECT}" (path "/{ROOT}" (reference "{ref}") (unit 1)))))''')
    placed.append((ref, lib_id, sx, sy))
    for n, net in (netmap or {}).items():
        lx, ly = pts[n]; x, y = sx + lx, sy - ly    # library y points up, the sheet's y points down
        side = 'left' if lx < 0 else 'right' if lx > 0 else ('up' if ly > 0 else 'down')
        label(net, x, y, side)
def label(net, x, y, side):
    ang, just = {'left': (180, 'right'), 'right': (0, 'left'), 'up': (90, 'left'), 'down': (270, 'right')}[side]
    labels.append((net, round(x, 3), round(y, 3)))
    items.append(f'(label "{net}" (at {f(x)} {f(y)} {ang}) (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid "{U()}"))')
def text(s, x, y, size=1.27):
    s = s.replace('"', '\\"')
    items.append(f'(text "{s}" (at {f(x)} {f(y)} 0) (effects (font (size {f(size)} {f(size)})) (justify left bottom)) (uuid "{U()}"))')

# power section, top left
FP_R = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal'
FP_C = 'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm'
FP_LED = 'LED_THT:LED_D3.0mm'
FP_FUSE = 'Fuse:Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open'
text('POWER: ATX supply through its breakout board; the buck module makes +8 V for the cards\' 7805s; ATX +/-12 V go onto the bus\'s +/-16 V lines.', 25.4, 22.86, 1.6)
FP_TB4 = 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4_1x04_P5.00mm_Horizontal'
place('altair:Conn_01x04', 'J1', 'ATX breakout (+12, GND, -12, GND)', 38.1, 50.8, FP_TB4,
      netmap={'1': '+12V_IN', '2': 'GND', '3': '-12V_IN', '4': 'GND'})
place('altair:Buck_Module', 'U1', 'XL4016 300W buck CC/CV, off board', 88.9, 50.8, '', ref_at=(81.28, 43.18), val_at=(81.28, 58.42),
      netmap={'1': '+12V_IN', '2': 'GND', '3': '+8V_BUCK', '4': 'GND'}, on_board=False)
place('altair:Conn_01x04', 'J10', 'to buck U1: IN+, IN-, OUT+, OUT-', 63.5, 68.58, FP_TB4,
      netmap={'1': '+12V_IN', '2': 'GND', '3': '+8V_BUCK', '4': 'GND'})
place('altair:Fuse', 'F1', 'T6.3A', 127, 50.8, FP_FUSE, netmap={'1': '+8V_BUCK', '2': '+8V_FUSED'})
place('altair:Fuse', 'F2', 'T1A', 152.4, 50.8, FP_FUSE, netmap={'1': '+12V_IN', '2': '+16V'})
place('altair:Fuse', 'F3', 'T0.5A', 177.8, 50.8, FP_FUSE, netmap={'1': '-12V_IN', '2': '-16V'})
place('altair:CP', 'C1', '1000uF 16V', 203.2, 50.8, 'Capacitor_THT:CP_Radial_D10.0mm_P5.00mm', netmap={'1': '+8V', '2': 'GND'})
place('altair:CP', 'C2', '220uF 25V', 223.52, 50.8, 'Capacitor_THT:CP_Radial_D8.0mm_P3.50mm', netmap={'1': '+16V', '2': 'GND'})
place('altair:CP', 'C3', '220uF 25V', 243.84, 50.8, 'Capacitor_THT:CP_Radial_D8.0mm_P3.50mm', netmap={'1': 'GND', '2': '-16V'})   # negative rail: + to ground
for i, (net, r, d, rv) in enumerate([('+8V', 'R1', 'D1', '1k'), ('+16V', 'R2', 'D2', '2.2k')]):
    x = 269.24 + i * 25.4
    place('altair:R', r, rv, x, 45.72, FP_R, netmap={'1': net, '2': f'LED{i + 1}'})
    place('altair:LED', d, f'{net} (after its fuse)', x, 58.42, FP_LED, netmap={'2': f'LED{i + 1}', '1': 'GND'})
place('altair:R', 'R3', '2.2k', 320.04, 45.72, FP_R, netmap={'1': 'LED3', '2': '-16V'})
place('altair:LED', 'D3', '-16V (after its fuse)', 320.04, 58.42, FP_LED, netmap={'2': 'GND', '1': 'LED3'})
# the LED on the negative rail: anode to ground (top), cathode through R3 to -16 V

# monitoring: 10 mOhm shunt in +8V read by an INA219 breakout; rail sense lines and I2C to the front panel's microcontroller
text('MONITOR: rails and +8 V current to the front panel microcontroller (shown on the VFD)', 345.44, 33.02, 1.6)
place('altair:R', 'R4', '0.01R 2W (FUKUSHIMA metal plate)', 350.52, 50.8, 'altair:R_Box_L13.0mm_W4.0mm_P10.00mm',
      netmap={'1': '+8V_FUSED', '2': '+8V'})
place('altair:INA219_Module', 'U2', 'INA219 breakout (I2C 0x40)', 381, 50.8, 'Connector_PinSocket_2.54mm:PinSocket_1x06_P2.54mm_Vertical',
      ref_at=(373.38, 39.37), val_at=(373.38, 62.23),
      netmap={'1': 'MON_VCC', '2': 'GND', '3': 'SCL', '4': 'SDA', '5': '+8V', '6': '+8V_FUSED'})
for i, (net, r) in enumerate([('+8V', 'R5'), ('+16V', 'R6'), ('-16V', 'R7')]):
    x = 406.4 + i * 12.7
    place('altair:R', r, '10k', x, 50.8, FP_R, netmap={'1': net, '2': 'VMON' + net.replace('+', 'P').replace('-', 'N')})
place('altair:Conn_01x08', 'J11', 'to front panel: rail monitor', 469.9, 50.8, 'Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical',
      netmap={'1': 'GND', '2': 'VMONP8V', '3': 'VMONP16V', '4': 'VMONN16V', '5': 'SDA', '6': 'SCL', '7': 'MON_VCC', '8': 'GND'})
for i, net in enumerate(['+8V', '+16V', '-16V', 'GND']):
    place('altair:TestPoint', f'TP{i + 1}', net, 345.44 + i * 12.7, 71.12, 'TestPoint:TestPoint_Loop_D2.50mm_Drill1.0mm',
          ref_at=(345.44 + i * 12.7 + 1.27, 66.04), val_at=(345.44 + i * 12.7 + 1.27, 68.58), netmap={'1': net})
notes = ['F1-F3: slow-blow 5x20 mm. The LEDs are after the fuses: a dark LED is a blown fuse.',
         'U1 out set to 8.0 V before fitting any card (7805 needs 7 V in). A failed-short buck puts 12 V on +8V: the 7805s survive it.',
         'U1 sits off the board on standoffs, wired to J10. Set its CC pot to about 5 A as a current limit. It has no reverse-polarity protection.',
         'R4 (10 mOhm) sits in parallel with the INA219 breakout\'s own 0.1 Ohm shunt: 9.1 mOhm in all. Use that in the software calibration (range about 35 A, 1 mA steps).',
         'J11: the 10k resistors only limit current if the cable shorts; the dividers to the ADC are on the front panel (count the 10k in the top leg). -16 V needs a divider pulled up to the ADC reference.',
         'C3 on the negative rail: its + goes to GND.',
         'Bus pins 20 UNPROT, 53 SSW DSB, 70 PROT are Altair signals: do not ground them (IEEE-696 boards do).',
         'Pins 12-17 and 55-67 are unused by the Altair; bussed as BUS12... for later cards.',
         'Bus: MITS 880-110. Pins 1 and 51 carry +8 V unregulated (880-110 labels them +5 V; the supply, 880-109, gives +8 V).']
for i, n in enumerate(notes): text(n, 25.4, 81.28 + i * 3.175)

# the slots
X0, Y0, DX = 45.72, 190.5, 66.04
text(f'S-100 BUS: {SLOTS} slots, all 100 lines bussed. Each slot: J{2}..J{SLOTS + 1}; 0.1 uF on +8V at each slot.', 25.4, 116.84, 1.6)
for s in range(SLOTS):
    x = X0 + s * DX
    place('altair:S100_Slot', f'J{s + 2}', f'Slot {s + 1}', x, Y0, 'altair:S100_Edge_2x50_P3.175mm_Row6.35mm', ref_at=(x - 5.08, Y0 - 67.31), val_at=(x - 5.08, Y0 + 67.31),
          netmap={str(n): BUS[n] for n in range(1, 101)})
    place('altair:C', f'C{s + 4}', '0.1uF', x, Y0 + 80.01, FP_C, netmap={'1': '+8V', '2': 'GND'})

W = X0 + (SLOTS - 1) * DX + 45     # right edge of the last slot's labels
paper = 'A2' if W <= 580 else 'A1'
lib = '\n    '.join(d for d, _ in LIB.values())
sch = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid "{ROOT}")
  (paper "{paper}")
  (title_block (title "Altair 8800 clone: S-100 backplane and power") (date "2026-12-02") (rev "A") (company "fdimer")
    (comment 1 "Bus per MITS 880-110 System Bus Structure; power per the clone's ATX plan")
    (comment 2 "Generated by make_backplane.py: edit the script, not the sheet"))
  (lib_symbols
    {lib})
  {chr(10).join("  " + it for it in items)}
  (sheet_instances (path "/" (page "1")))
)
'''
OUT.write_text(sch, encoding='utf-8')
# hand back what the checker needs
import json
OUT.with_suffix('.check.json').write_text(json.dumps({'labels': labels, 'placed': placed, 'pins': {k: v[1] for k, v in LIB.items()}}))
print(f'wrote {OUT.name}: {SLOTS} slots, {len(labels)} labels, {len(placed)} symbols, paper {paper}')
