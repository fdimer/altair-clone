# The front panel board's parts, placement and pads, shared by route.py, finish.py and make_pcb.py.
# 284 x 190 mm. Lamps and switches on the octal grid of the original panel: two lamp rows, the 16 address/data
# switches, the 7 control switches; the logic below them, and a cut-out at the bottom right for the VFD module's back.
# Everything sits on the front (under the faceplate, 12 mm standoffs) except the cable headers, which go on the back.
import json, math, pathlib, collections, sys
from shapely.geometry import Polygon, Point, MultiPoint, box
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fplib import load

HERE = pathlib.Path(__file__).resolve().parent
NET = json.loads((HERE.parent / 'altair-fp.net.json').read_text())
PARTS = NET['parts']
W, H = 284.0, 190.0
CUT = (168.0, 148.0, 276.0, 180.0)              # VFD cut-out (x0, y0, x1, y1)
OUTLINE = Polygon([(0, 0), (W, 0), (W, H), (0, H)], [list(box(*CUT).exterior.coords)])
HT = H
HOLES = [(5, 5), (142, 5), (279, 5), (5, 95), (279, 95), (5, 186), (142, 186), (279, 186)]    # M3, also in the faceplate
for i, (x, y) in enumerate(HOLES):
    PARTS[f'MH{i + 1}'] = dict(sym='MH', value='M3 mounting hole', footprint='MountingHole:MountingHole_3.2mm_M3', pins={})

def rot(x, y, a):    # KiCad: rotation a (degrees, counter-clockwise on screen, y down)
    c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
    return x * c + y * s_, -x * s_ + y * c

# ------------------------------------------------------------------ the panel grid
P, GAP = 12.7, 6.35
def columns():
    xs, x = [], 15.0
    groups = [2, 1, 3, 3, 3, 3, 3]          # INTE/WAIT + PROT/HLDA, then A15, then octal triples
    for g in groups:
        for k in range(g): xs.append(x); x += P
        x += GAP
    return xs                                # 18 columns: c0, c1, A15 .. A0
COL = columns()
ACOL = {15 - k: COL[2 + k] for k in range(16)}   # address bit -> column x
ROW1, ROW2, SWROW, CTLROW = 12.0, 38.0, 58.0, 86.0
CTLX = [ACOL[15] + k * 31.75 for k in range(7)]

PLACE = {}
for i in range(18):
    PLACE[f'D{i + 1}'] = (COL[i] - 1.27, ROW1, 0)            # LED body centred on the column
    PLACE[f'D{19 + i}'] = (COL[i] - 1.27, ROW2, 0)
    PLACE[f'R{30 + i}'] = (COL[i] - 3.81, ROW1 + 6.5, 0)      # its resistor just below
    PLACE[f'R{48 + i}'] = (COL[i] - 3.81, ROW2 + 6.5, 0)
for k in range(16): PLACE[f'SW{k + 1}'] = (ACOL[k], SWROW, 0)
for k in range(7): PLACE[f'SW{17 + k}'] = (CTLX[k], CTLROW, 0)
for i in range(6): PLACE[f'U{25 + i}'] = (22 + 45 * i, 31.0, 90)      # lamp drivers between the lamp rows
for i, (x, y) in enumerate(HOLES): PLACE[f'MH{i + 1}'] = (x, y, 0)
# logic rows: DIPs at rotation 90 (pin 1 at the point, pins running right)
def row(refs, y, x0=8.0, gap=4.0):
    x = x0
    for r in refs:
        n = len(PARTS[r]['pins'])
        PLACE[r] = (x, y, 90); x += (n // 2 - 1) * 2.54 + 2.65 + gap + 1.55
    return x
row(['U31', 'U32', 'U33', 'U34', 'U35', 'U17'], 74.0, x0=60.0, gap=3.0)     # between the switch rows
row(['U1', 'U2', 'U3', 'U4', 'U5', 'U9', 'U8', 'U10', 'U12', 'U15', 'U6', 'U18'], 110.0, gap=3.0)
row(['U7', 'U11', 'U14', 'U16', 'U13', 'U19', 'U20', 'U21', 'U22', 'U23', 'U24'], 132.0, gap=3.0)
row(['U36'], 154.0, gap=3.0)
# headers (on the back): cables along the bottom edge; ISP and serial by the ATmega; the VFD header by the cut-out
PLACE.update({'J1': (14.0, 178.5, 90), 'J2': (87.0, 178.5, 90), 'J3': (149.5, 178.5, 90),
              'J4': (58.0, 156.0, 90), 'J5': (58.0, 166.0, 90), 'J6': (162.0, 152.0, 0), 'J7': (243.0, 141.0, 90),
              'Y1': (30.0, 164.0, 0)})
DECOUPLE = {}
for r, (s, v, f, p) in [(r, (PARTS[r]['sym'], PARTS[r]['value'], PARTS[r]['footprint'], PARTS[r]['pins'])) for r in PARTS]:
    if r.startswith('C1') and len(r) == 4 and v == '0.1uF' and p == {'1': '+5V', '2': 'GND'}: pass
sys.path.insert(0, str(HERE.parent))
from fp_parts import DECOUPLE as _DEC
DECOUPLE = dict(_DEC)
NEAR = {'C12': 'Y1', 'C13': 'Y1', 'C14': 'U36', 'C15': 'U36', 'R71': 'U36', 'C20': 'J2', 'C22': 'U16', 'C21': 'J6', 'R72': 'J6'}
POWER = {'+5V', 'GND', '+5V_VFD'}

FPS = {}
def fp(ref):
    if ref not in FPS: FPS[ref] = load(PARTS[ref]['footprint'])
    return FPS[ref]

def pads_of(ref, x, y, a):
    out = []
    for p in fp(ref)['pads']:
        dx, dy = rot(p['x'], p['y'], a)
        smd = p['kind'] == 'smd'
        out.append(dict(ref=ref, num=p['num'], net=PARTS[ref]['pins'].get(p['num'], ''), x=x + dx, y=y + dy, shape=p['shape'],
                        w=p['w'], h=p['h'], ang=(a + p['rot']) % 360, drill=p['drill'], plated=p['kind'] == 'thru_hole',
                        layer=(p['layers'][0] if smd else None)))
    return out

def courtyard(ref, x, y, a):
    pts = []
    for g in fp(ref)['gfx']:
        if g['layer'] != 'F.CrtYd': continue
        for k in ('start', 'end'):
            if k in g: pts.append(g[k])
        if g['kind'] == 'fp_rect':
            (x1, y1), (x2, y2) = g['start'], g['end']; pts += [(x1, y2), (x2, y1)]
        if g['kind'] == 'fp_circle':
            r = math.dist(g['center'], g['end']); pts += [(g['center'][0] + r * math.cos(t / 8 * math.pi), g['center'][1] + r * math.sin(t / 8 * math.pi)) for t in range(16)]
    if not pts:
        ps = fp(ref)['pads']; pts = [(p['x'] + sx * p['w'] / 2, p['y'] + sy * p['h'] / 2) for p in ps for sx in (-1, 1) for sy in (-1, 1)]
    return MultiPoint([(x + rot(px, py, a)[0], y + rot(px, py, a)[1]) for px, py in pts]).convex_hull

# ------------------------------------------------------------------ automatic placement of the other passives
FREE = OUTLINE.buffer(-2.5)
taken = [courtyard(r, *PLACE[r]).buffer(0.6) for r in PLACE]
taken.append(box(CUT[0] - 3, CUT[1] - 3, CUT[2] + 3, CUT[3] + 3))
for x, y in HOLES: taken.append(Point(x, y).buffer(4.0))
def anchor_pts(ref):
    if ref in DECOUPLE:
        u = DECOUPLE[ref]; x, y, a = PLACE[u]
        vcc = [p for p in pads_of(u, x, y, a) if p['net'] == '+5V']
        return [(vcc[0]['x'], vcc[0]['y'])]
    if ref in NEAR:
        x, y, a = PLACE[NEAR[ref]]; return [(x, y)]
    pts = []
    for net in PARTS[ref]['pins'].values():
        if net in POWER: continue
        for r2 in PLACE:
            x, y, a = PLACE[r2]
            pts += [(p['x'], p['y']) for p in pads_of(r2, x, y, a) if p['net'] == net]
    return pts or [(W / 2, H / 2)]
def natural(r): return (r.rstrip('0123456789'), int(r[len(r.rstrip('0123456789')):]))
todo = sorted([r for r in PARTS if r not in PLACE], key=lambda r: (r not in DECOUPLE, natural(r)))
for ref in todo:
    pts = anchor_pts(ref)
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    best = None
    for rad in [0] + [0.635 * k for k in range(1, 260)]:
        n = max(1, int(2 * math.pi * rad / 1.27))
        for k in range(n):
            t = 2 * math.pi * k / n
            x, y = round((cx + rad * math.cos(t)) / 0.635) * 0.635, round((cy + rad * math.sin(t)) / 0.635) * 0.635
            for a in (0, 90):
                c = courtyard(ref, x, y, a)
                if not FREE.contains(c): continue
                cb = c.buffer(0.4)
                if any(cb.intersects(o) for o in taken): continue
                best = (x, y, a); break
            if best: break
        if best: break
    assert best, f'no room for {ref}'
    PLACE[ref] = best; taken.append(courtyard(ref, *best).buffer(0.4))

PADS = []
for r in PLACE: PADS += pads_of(r, *PLACE[r])
missing = [(r, n) for r in PARTS for n in PARTS[r]['pins'] if not any(p['ref'] == r and p['num'] == n for p in PADS)]
assert not missing, missing
