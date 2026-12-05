# The 16K memory card's parts, placement and pads, shared by route.py and make_pcb.py.
# Card: S-100, 10.0 x 5.0 in (254 x 127 mm) plus the edge tab, 6.375 in wide and 0.3 in deep, starting 1.5 in from the
# left edge (MITS 880-110, viewed from the component side, fingers down). Pin 1 is at the left on the component side.
import json, math, pathlib, collections, sys
from shapely.geometry import Polygon, Point, MultiPoint, box
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fplib import load

HERE = pathlib.Path(__file__).resolve().parent
NET = json.loads((HERE.parent / 'altair-mem.net.json').read_text())
PARTS = NET['parts']
IN = 25.4
W, H = 10 * IN, 5 * IN                      # card body
TAB_X0, TAB_W, TAB_H = 1.5 * IN, 6.375 * IN, 0.3 * IN
HT = H + TAB_H                               # 134.62 mm to the tip of the fingers
OUTLINE = Polygon([(0, 0), (W, 0), (W, H), (TAB_X0 + TAB_W, H), (TAB_X0 + TAB_W, HT), (TAB_X0, HT), (TAB_X0, H), (0, H)])
PIN1_X = TAB_X0 + (TAB_W - 49 * 3.175) / 2  # contacts centred on the tab
FINGER_Y = HT - 3.5                          # 7 mm pads reach the tip

def rot(x, y, a):    # KiCad: rotation a (degrees, counter-clockwise on screen, y down)
    c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
    return x * c + y * s_, -x * s_ + y * c

# ------------------------------------------------------------------ placement of the ICs and fixed parts: ref -> (x, y, rot)
# DIPs at rotation 90: pin 1 at the given point, pins 1..n/2 running right along the lower row, the other row above.
PLACE = {
    'J1': (PIN1_X, FINGER_Y, 0),
    # bus side, above the contacts they serve: address inverters over A0-A11, data in over DO, latch and drivers over DI
    'U1': (114, 117, 90), 'U2': (133, 117, 90), 'U11': (152, 117, 90), 'U13': (179, 117, 90), 'U14': (201, 117, 90),
    'U12': (168, 99, 90),
    # control and decode, left of the bus side
    'U3': (94, 117, 90), 'U6': (74, 117, 90), 'U7': (54, 117, 90), 'U8': (32, 117, 90),
    'U9': (32, 99, 90), 'U10': (54, 99, 90), 'U4': (76, 99, 90), 'U5': (100, 99, 90),
    # the RAMs: two rows of four
    'U15': (40, 74, 90), 'U16': (76, 74, 90), 'U17': (112, 74, 90), 'U18': (148, 74, 90),
    'U19': (40, 44, 90), 'U20': (76, 44, 90), 'U21': (112, 44, 90), 'U22': (148, 44, 90),
    # board-select switch and MWRITE jumper at the top edge, easy to reach in a card cage
    'SW1': (200, 18, 90), 'JP1': (225, 14, 90),
    'U23': (10, 74, 0),
}
DECOUPLE = {f'C{100 + i + 1}': u for i, u in enumerate([f'U{k}' for k in range(1, 23)] + ['U12'])}
NEAR = {'C1': 'U23', 'C2': 'U23'}
POWER = {'+5V', 'GND', '+12V', '-5V', '+8V', '+16V', '-16V'}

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

# ------------------------------------------------------------------ automatic placement of the passives
FREE = box(3, 14, W - 3, H - 9.5)       # keep 9.5 mm above the card edge clear for the fingers' fan-out
taken = [courtyard(r, *PLACE[r]).buffer(0.6) for r in PLACE if r != 'J1']
# keep-outs: the 7805's heatsink, the header's ribbon
taken.append(box(2, 56, 24, 71))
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
            if r2 == 'J1': continue
            x, y, a = PLACE[r2]
            pts += [(p['x'], p['y']) for p in pads_of(r2, x, y, a) if p['net'] == net]
        if not pts:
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
    for rad in [0] + [0.635 * k for k in range(1, 160)]:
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
