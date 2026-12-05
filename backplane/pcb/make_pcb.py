# Generates the backplane PCB of the Altair 8800 clone from the schematic:
#   altair-backplane.kicad_pcb (KiCad 7), Gerbers + Excellon drills (gerbers/), BOM and placement files (assembly/),
#   and a preview PNG. Parts, footprints and nets come from ../altair-backplane.kicad_sch (via its .check.json);
#   placement and routing are set out below; a ground pour fills both layers. A built-in check verifies clearances
#   and that every net is connected exactly as the schematic says.
#
# Board: 2 layers, 1.6 mm, 228 x 200 mm. Eight S-100 slots at 0.75 in (19.05 mm), power section on the left.
# Bus routing: row A (pins 1-50) runs on the top layer, row B (51-100) on the bottom; each line jogs between two
# pins of the other row's column. +8 V (pins 1/51) and GND (50/100) share a row, so they run straight and wide on
# both layers.
import json, math, sys, pathlib, collections, csv, zipfile
import sexpdata
from shapely.geometry import MultiPoint, Point, LineString, Polygon, MultiPolygon, box
from shapely.ops import unary_union
from shapely import affinity
from shapely.strtree import STRtree
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fplib import load, find, one, S

HERE = pathlib.Path(__file__).resolve().parent
SCH = HERE.parent / 'altair-backplane.kicad_sch'
NAME = 'altair-backplane'
W, H = 228.0, 200.0
CLR = 0.3            # copper clearance used for routing checks (PCBWay minimum is 0.1)
POUR_CLR = 0.4       # pour to other copper
EDGE_CLR = 0.5

# ------------------------------------------------------------------ netlist from the schematic
chk = json.loads(SCH.with_suffix('.check.json').read_text())
lab = collections.defaultdict(list)
for net, x, y in chk['labels']: lab[(round(x, 2), round(y, 2))].append(net)
sch = sexpdata.loads(SCH.read_text())
fpof, valof, onboard = {}, {}, {}
for s in find(sch, 'symbol'):
    if not one(s, 'lib_id'): continue
    props = {str(p[1]): p[2] for p in find(s, 'property')}
    ref = props['Reference']; fpof[ref] = props.get('Footprint', ''); valof[ref] = props.get('Value', '')
    onboard[ref] = str(S(one(s, 'on_board')[1])) == 'yes'
NETS = {}            # ref -> {pin: net}
for ref, lib_id, sx, sy in chk['placed']:
    pins = {}
    for num, (lx, ly) in chk['pins'][lib_id].items():
        k = (round(sx + lx, 2), round(sy - ly, 2))
        if k in lab: pins[num] = lab[k][0]
    NETS[ref] = pins

# ------------------------------------------------------------------ placement: ref -> (x, y, rotation)
X0, Y0, P, ROW, PITCH = 80.0, 22.0, 3.175, 6.35, 19.05
NSLOT = 8
PLACE = {
    'J10': (7, 8, 270),  'J1': (7, 47, 270),                    # terminal blocks: wire entry (footprint +y) faces the left edge
    'F1': (17, 18, 0),   'R4': (45, 18, 0),  'C1': (64, 22, 90),
    'F3': (17, 52, 0),   'F2': (17, 63, 0),
    'U2': (48, 30, 0),   'J11': (62, 45.24, 180),
    'R5': (55, 50, 0),   'R1': (55, 56, 0),  'D1': (65.16, 63.54, 90), 'TP1': (55, 62, 0),
    'C3': (34, 40, 0),   'C2': (35, 72, 270),
    'R7': (46, 76, 0),   'R6': (46, 82, 0),
    'R2': (46, 88, 0),   'D2': (62, 90.54, 90),
    'R3': (56.16, 94, 180), 'D3': (62, 94, 270),
    'TP2': (48, 100, 0), 'TP3': (48, 106, 0), 'TP4': (56, 106, 0),
}
for s in range(NSLOT):
    PLACE[f'J{s + 2}'] = (X0 + s * PITCH, Y0, 270)
    PLACE[f'C{s + 4}'] = (X0 + s * PITCH + ROW, Y0, 90)
HOLES = [(28, 4), (W - 4, 4), (5, H - 5), (W - 4, H - 5), (12, 140), (70, H - 5)]
for i, (x, y) in enumerate(HOLES): PLACE[f'H{i + 1}'] = (x, y, 0); fpof[f'H{i + 1}'] = 'MountingHole:MountingHole_3.2mm_M3'; NETS[f'H{i + 1}'] = {}; valof[f'H{i + 1}'] = 'M3'
REFS = [r for r in PLACE]
missing = [r for r in NETS if onboard.get(r, True) and r not in PLACE and not r.startswith('H')]
assert not missing, f'not placed: {missing}'

def rot(x, y, a):    # KiCad: rotation a (degrees, counter-clockwise on screen, y down)
    c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
    return x * c + y * s_, -x * s_ + y * c

FP = {r: load(fpof[r]) for r in REFS}
PADS = []            # dict(ref, num, net, x, y, shape, w, h, ang, drill, plated)
for r in REFS:
    fx, fy, fa = PLACE[r]
    for p in FP[r]['pads']:
        dx, dy = rot(p['x'], p['y'], fa)
        net = NETS[r].get(p['num'], '') if p['kind'] != 'np_thru_hole' else ''
        PADS.append(dict(ref=r, num=p['num'], net=net, x=fx + dx, y=fy + dy, shape=p['shape'], w=p['w'], h=p['h'],
                         ang=(fa + p['rot']) % 360, drill=p['drill'], plated=p['kind'] == 'thru_hole'))
def pad(ref, num): return next(p for p in PADS if p['ref'] == ref and p['num'] == str(num))
for p in PADS:   # every schematic pin of a placed part must exist as a pad, and vice versa
    if p['plated']: assert p['net'], f"{p['ref']} pad {p['num']} has no net"
for r in REFS:
    for num in NETS[r]: pad(r, num)

# ------------------------------------------------------------------ routing
TRK, VIA = [], []    # (net, layer, width, [pts]); (net, x, y, drill, dia)
def T(net, layer, w, *pts): TRK.append((net, layer, w, [tuple(map(float, q)) for q in pts]))
def V(net, x, y, d=0.6, dia=1.2): VIA.append((net, x, y, d, dia))
A = lambda s, k: (X0 + s * PITCH, Y0 + k * P)
B = lambda s, k: (X0 + s * PITCH - ROW, Y0 + k * P)
g = P / 2
bus = {int(n): pad('J2', n)['net'] for n in range(1, 101)}
for k in range(1, 49):
    wa = 0.5 if k == 1 else 0.3
    for s in range(NSLOT - 1):
        xa, y = A(s, k); xb, _ = B(s, k)
        T(bus[k + 1], 'F.Cu', wa, (xa, y), (xa + 9.0, y), (xa + 10.5, y + g), (xa + 14.9, y + g), (xa + 16.4, y), (xa + PITCH, y))
        T(bus[k + 51], 'B.Cu', wa, (xb, y), (xb + 1.75, y), (xb + 3.25, y + g), (xb + 9.45, y + g), (xb + 10.95, y), (xb + PITCH, y))
assert bus[1] == bus[51] == '+8V' and bus[50] == bus[100] == 'GND' and bus[2] == '+16V' and bus[52] == '-16V'
xl, y8 = B(0, 0)[0], Y0; xr = A(NSLOT - 1, 0)[0]; yg = Y0 + 49 * P
T('+8V', 'F.Cu', 3.5, (55, 18), (55, Y0), (xr + ROW, Y0))   # to the last slot's capacitor                 # R4 -> bus, top
T('+8V', 'B.Cu', 3.5, (xl, Y0), (xr, Y0))
T('GND', 'F.Cu', 2.0, (10, yg), (xr, yg)); T('GND', 'B.Cu', 2.0, (10, yg), (xr, yg))
# +8 V supply: J10 OUT+ -> F1 -> R4 (shunt) -> +8V
T('+8V_BUCK', 'F.Cu', 2.5, (7, 18), (17, 18))
T('+8V_FUSED', 'F.Cu', 2.5, (39.5, 18), (45, 18))
T('+8V_FUSED', 'F.Cu', 0.5, (45, 18), (45, 42.7), (48, 42.7))       # to INA219 VIN+
T('+8V', 'F.Cu', 1.0, (55, Y0), (55, 62))                           # spine: INA219, R5, R1, TP1
T('+8V', 'F.Cu', 0.5, (55, 40.16), (48, 40.16))                     # INA219 VIN-
# INA219 -> J11 (bottom layer)
T('MON_VCC', 'B.Cu', 0.4, (48, 30), (62, 30))
T('SCL', 'B.Cu', 0.3, (48, 35.08), (51, 35.08), (53.54, 32.54), (62, 32.54))
T('SDA', 'B.Cu', 0.3, (48, 37.62), (51, 37.62), (53.54, 35.08), (62, 35.08))
T('VMONP8V', 'F.Cu', 0.3, (65.16, 50), (65.16, 42.7), (62, 42.7))
T('LED1', 'F.Cu', 0.4, (65.16, 56), (65.16, 61))
# +12 V: J10 IN+ and J1 +12 -> F2 (bottom layer); -12 V: J1 -> F3 (top layer)
T('+12V_IN', 'B.Cu', 1.5, (7, 8), (13.5, 8), (13.5, 62), (14.5, 63), (17, 63))
T('+12V_IN', 'B.Cu', 1.5, (13.5, 47), (7, 47))
T('-12V_IN', 'F.Cu', 1.5, (7, 57), (11, 57), (15, 53), (17, 52))
# -16 V: F3 -> bus pin 52 (bottom), and down to its parts (top)
T('-16V', 'B.Cu', 1.0, (39.5, 52), (68, 52), (68, Y0 + P), (xl, Y0 + P))
T('-16V', 'B.Cu', 0.8, (39.5, 52), (39.5, 42), (37.5, 40))                     # C3
T('-16V', 'F.Cu', 0.6, (39.5, 52), (44.5, 57), (44.5, 106), (48, 106))        # R7, R3, TP3
T('-16V', 'F.Cu', 0.6, (44.5, 76), (46, 76)); T('-16V', 'F.Cu', 0.6, (44.5, 94), (46, 94))
# +16 V: F2 -> bus pin 2: bottom layer round the monitor parts, then a via and the top layer through B0's pin gap
T('+16V', 'B.Cu', 1.0, (39.5, 63), (39.5, 70), (70, 70), (70, 30))
V('+16V', 70, 30)
T('+16V', 'F.Cu', 0.5, (70, 30), (71.5, Y0 + P + g), (76.5, Y0 + P + g), (78.2, Y0 + P), (80, Y0 + P))
T('+16V', 'B.Cu', 0.8, (39.5, 70), (39.5, 72), (35, 72))                      # C2
T('+16V', 'B.Cu', 0.8, (42, 70), (42, 100), (48, 100))                       # R6, R2, TP2
T('+16V', 'B.Cu', 0.6, (42, 82), (46, 82)); T('+16V', 'B.Cu', 0.6, (42, 88), (46, 88))
# monitor outputs to J11 (top layer)
T('VMONN16V', 'F.Cu', 0.3, (56.16, 76), (58, 76), (58, 37.62), (62, 37.62))
T('VMONP16V', 'F.Cu', 0.3, (56.16, 82), (60, 82), (60, 40.16), (62, 40.16))
T('LED2', 'F.Cu', 0.4, (56.16, 88), (62, 88))
T('LED3', 'F.Cu', 0.4, (56.16, 94), (62, 94))
# GND trunk from the power terminals to the bus GND line (both layers; the pours join the rest)
T('GND', 'B.Cu', 2.0, (7, 23), (2.5, 23), (2.5, yg), (10, yg))
T('GND', 'F.Cu', 2.0, (7, 62), (2.5, 62), (2.5, yg), (10, yg))

# ------------------------------------------------------------------ geometry
def pad_shape(p, grow=0.0):
    w, h = p['w'] + 2 * grow, p['h'] + 2 * grow
    if p['shape'] == 'circle': return Point(p['x'], p['y']).buffer(w / 2, 32)
    if p['shape'] == 'rect': g_ = box(-w / 2, -h / 2, w / 2, h / 2)
    else:
        r = min(w, h) / 2; L = (max(w, h) - min(w, h)) / 2
        g_ = (LineString([(-L, 0), (L, 0)]) if w >= h else LineString([(0, -L), (0, L)])).buffer(r, 32)
    return affinity.translate(affinity.rotate(g_, -p['ang'], origin=(0, 0)), p['x'], p['y'])
def trk_shape(t, grow=0.0): return LineString(t[3]).buffer(t[2] / 2 + grow, 16)
LAYERS = ('F.Cu', 'B.Cu')
outline = box(0, 0, W, H)
def copper_items(layer):   # (net, shape, kind)
    items = [(p['net'], pad_shape(p), 'pad') for p in PADS if p['plated'] or p['drill'] is None]
    items += [(t[0], trk_shape(t), 'track') for t in TRK if t[1] == layer]
    items += [(v[0], Point(v[1], v[2]).buffer(v[4] / 2, 24), 'via') for v in VIA]
    return items
NPTH = [p for p in PADS if not p['plated'] and p['drill']]

# ------------------------------------------------------------------ ground pour with thermal reliefs
POUR = {}
for layer in LAYERS:
    keep = outline.buffer(-EDGE_CLR)
    other = [s_.buffer(POUR_CLR) for n, s_, k in copper_items(layer) if n != 'GND']
    other += [Point(p['x'], p['y']).buffer(p['drill'][1] / 2 + 0.5) for p in NPTH]
    area = keep.difference(unary_union(other))
    gpads = [p for p in PADS if p['net'] == 'GND' and p['plated']]
    rings = unary_union([pad_shape(p, POUR_CLR) for p in gpads])
    area = area.difference(rings)
    spokes = []
    for p in gpads:
        r = max(p['w'], p['h']) / 2 + POUR_CLR + 0.2
        for ang in (0, 90, 180, 270):
            dx, dy = math.cos(math.radians(ang + 45)), math.sin(math.radians(ang + 45))
            spokes.append(LineString([(p['x'], p['y']), (p['x'] + dx * r, p['y'] + dy * r)]).buffer(0.3, 8))
    sp = unary_union(spokes).difference(unary_union(other))
    gnd_cu = unary_union([s_ for n, s_, k in copper_items(layer) if n == 'GND'])
    full = unary_union([area, sp.intersection(keep)]).buffer(-0.15).buffer(0.15)      # drop slivers under 0.3 mm
    polys = list(full.geoms) if isinstance(full, MultiPolygon) else [full]
    POUR[layer] = [q for q in polys if q.area > 4 and q.buffer(0.01).intersects(gnd_cu)]   # keep islands touching GND

# ------------------------------------------------------------------ checks
problems = []
for layer in LAYERS:
    items = copper_items(layer) + [('GND', q, 'pour') for q in POUR[layer]]
    tree = STRtree([s_ for n, s_, k in items])
    for i, (ni, si, ki) in enumerate(items):
        for j in tree.query(si.buffer(POUR_CLR)):
            if j <= i: continue
            nj, sj, kj = items[j]
            if ni == nj or (not ni and not nj): continue
            lim = POUR_CLR - 0.01 if 'pour' in (ki, kj) else (CLR - 0.01 if 'track' in (ki, kj) else 0.2)
            d = si.distance(sj)
            if d < lim:
                problems.append(f'{layer}: {ni} {ki} and {nj} {kj} only {d:.2f} mm apart near {tuple(round(c, 1) for c in si.intersection(sj.buffer(lim)).centroid.coords[0]) if not si.intersection(sj.buffer(lim)).is_empty else "?"}')
    for n, s_, k in items:
        if s_.distance(outline.exterior) < EDGE_CLR - 0.01: problems.append(f'{layer}: {n} {k} within {EDGE_CLR} mm of the edge')
        for h_ in NPTH:
            if s_.distance(Point(h_['x'], h_['y'])) < h_['drill'][1] / 2 + 0.25: problems.append(f'{layer}: {n} {k} too close to hole {h_["ref"]}')
# connectivity: union-find over copper pieces, joined through plated holes and vias
parent = {}
def f_(a):
    while parent.setdefault(a, a) != a: a = parent[a]
    return a
def u_(a, b): parent[f_(a)] = f_(b)
pieces = []
for layer in LAYERS:
    for n, s_, k in copper_items(layer) + [('GND', q, 'pour') for q in POUR[layer]]: pieces.append((layer, n, s_))
ptree = STRtree([q[2] for q in pieces])
for i, (li, ni, si) in enumerate(pieces):
    for j in ptree.query(si.buffer(0.001)):
        lj, nj, sj = pieces[j]
        if j > i and li == lj and ni == nj and si.distance(sj) < 1e-6: u_(i, j)
for x_ in [(p['x'], p['y'], p['net']) for p in PADS if p['plated']] + [(v[1], v[2], v[0]) for v in VIA]:
    ids = [i for i in ptree.query(Point(x_[0], x_[1])) if pieces[i][1] == x_[2] and pieces[i][2].contains(Point(x_[0], x_[1]))]
    for a, b in zip(ids, ids[1:]): u_(a, b)
for net in sorted({p['net'] for p in PADS if p['net']}):
    roots = {f_(i) for p in PADS if p['net'] == net and p['plated'] for i in ptree.query(Point(p['x'], p['y'])) if pieces[i][1] == net and pieces[i][2].contains(Point(p['x'], p['y']))}
    if len(roots) != 1:
        grp = collections.defaultdict(list)
        for p in PADS:
            if p['net'] == net and p['plated']:
                for i in ptree.query(Point(p['x'], p['y'])):
                    if pieces[i][1] == net and pieces[i][2].contains(Point(p['x'], p['y'])): grp[f_(i)].append(f"{p['ref']}.{p['num']}"); break
        problems.append(f'net {net} is in {len(roots)} separate pieces: ' + ' | '.join(', '.join(v[:6]) for v in grp.values()))
# courtyards
cy = {}
for r in REFS:
    gs = [g_ for g_ in FP[r]['gfx'] if g_['layer'] == 'F.CrtYd']
    pts = []
    for g_ in gs:
        for k in ('start', 'end'):
            if k in g_: pts.append(g_[k])
        if g_['kind'] == 'fp_circle':
            rr = math.dist(g_['center'], g_['end']); pts += [(g_['center'][0] + rr * math.cos(t / 8 * math.pi), g_['center'][1] + rr * math.sin(t / 8 * math.pi)) for t in range(16)]
    if not pts: continue
    fx, fy, fa = PLACE[r]
    cy[r] = MultiPoint([(fx + rot(x, y, fa)[0], fy + rot(x, y, fa)[1]) for x, y in pts]).convex_hull
for i, a in enumerate(cy):
    for b in list(cy)[i + 1:]:
        if cy[a].intersection(cy[b]).area > 0.05: problems.append(f'courtyards of {a} and {b} overlap')
    if not outline.contains(cy[a]): problems.append(f'{a} courtyard leaves the board')
print(f'{len(PADS)} pads, {len(TRK)} tracks, {len(VIA)} vias; pour pieces F {len(POUR["F.Cu"])}, B {len(POUR["B.Cu"])}')
print('\n'.join(problems) if problems else 'checks passed: clearances, edges, holes, courtyards, every net connected')
if '--check' in sys.argv: sys.exit(1 if problems else 0)

# ------------------------------------------------------------------ silkscreen (footprint outlines + text)
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
FONT = FontProperties(family='DejaVu Sans', weight='bold')
def text_poly(s_, x, y, size=1.2, anchor='c'):
    tp = TextPath((0, 0), s_, size=size * 1.38, prop=FONT)
    polys = []
    for ring in tp.to_polygons():
        if len(ring) >= 3: polys.append(Polygon([(px, -py) for px, py in ring]))
    shp = None
    for q in polys:
        q = q.buffer(0)
        shp = q if shp is None else shp.symmetric_difference(q)
    if shp is None: return Polygon()
    bx = shp.bounds; dx = {'c': -(bx[0] + bx[2]) / 2, 'l': -bx[0], 'r': -bx[2]}[anchor]; dy = -(bx[1] + bx[3]) / 2
    return affinity.translate(shp, x + dx, y + dy)
def arc_pts(g_):
    if 'angle' in g_: c, st, sweep = g_['start'], g_['end'], g_['angle']
    else:
        c = g_['center'] if 'center' in g_ else None
        if 'mid' in g_:    # 3-point arc
            (x1, y1), (x2, y2), (x3, y3) = g_['start'], g_['mid'], g_['end']
            d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
            ux = ((x1**2 + y1**2) * (y2 - y3) + (x2**2 + y2**2) * (y3 - y1) + (x3**2 + y3**2) * (y1 - y2)) / d
            uy = ((x1**2 + y1**2) * (x3 - x2) + (x2**2 + y2**2) * (x1 - x3) + (x3**2 + y3**2) * (x2 - x1)) / d
            c = (ux, uy); a1 = math.atan2(y1 - uy, x1 - ux); a2 = math.atan2(y2 - uy, x2 - ux); a3 = math.atan2(y3 - uy, x3 - ux)
            sweep = math.degrees((a3 - a1) % (2 * math.pi)); st = (x1, y1)
            if (a2 - a1) % (2 * math.pi) > (a3 - a1) % (2 * math.pi): sweep -= 360
    r = math.dist(c, st); a0 = math.atan2(st[1] - c[1], st[0] - c[0]); n = max(8, int(abs(sweep) / 6))
    return [(c[0] + r * math.cos(a0 + math.radians(sweep) * i / n), c[1] + r * math.sin(a0 + math.radians(sweep) * i / n)) for i in range(n + 1)]
SILK = []
REFPOS = {'J11': (62, 24.9)}
for r in REFS:
    fx, fy, fa = PLACE[r]
    tw = lambda q: (fx + rot(q[0], q[1], fa)[0], fy + rot(q[0], q[1], fa)[1])
    for g_ in FP[r]['gfx']:
        if g_['layer'] != 'F.SilkS': continue
        w = max(g_['w'], 0.15)
        if g_['kind'] == 'fp_line': SILK.append(LineString([tw(g_['start']), tw(g_['end'])]).buffer(w / 2, 8))
        elif g_['kind'] == 'fp_circle':
            c = tw(g_['center']); rr = math.dist(g_['center'], g_['end'])
            SILK.append(Point(c).buffer(rr + w / 2, 48).difference(Point(c).buffer(rr - w / 2, 48)))
        elif g_['kind'] == 'fp_arc': SILK.append(LineString([tw(q) for q in arc_pts(g_)]).buffer(w / 2, 8))
        elif g_['kind'] == 'fp_rect':
            (x1, y1), (x2, y2) = g_['start'], g_['end']
            SILK.append(LineString([tw(q) for q in [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]]).buffer(w / 2, 8))
    if r.startswith('H'): continue
    t = next((t for t in FP[r]['texts'] if t['kind'] == 'reference'), None)
    if r.startswith('J') and (2 <= int(r[1:]) <= 9 or r in ('J1', 'J10')): continue
    tx, ty = REFPOS.get(r) or (tw((t['x'], t['y'])) if t else (fx, fy - 3))
    SILK.append(text_poly(r, tx, ty, 1.0))
LABELS = [('ALTAIR 8800 CLONE  S-100 BACKPLANE  REV A  2026', 150, 196.2, 1.6, 'c'),
          ('J10 BUCK', 7, 2.4, 0.9, 'c'), ('J1 ATX', 7, 42.4, 0.9, 'c'),
          ('IN+', 12.7, 8, 0.8, 'l'), ('G', 12.7, 13, 0.8, 'l'), ('+8', 12.7, 18, 0.8, 'l'), ('G', 12.7, 23, 0.8, 'l'),
          ('+12', 12.7, 47, 0.8, 'l'), ('G', 12.7, 52, 0.8, 'l'), ('-12', 12.7, 57, 0.8, 'l'), ('G', 12.7, 62, 0.8, 'l'),
          ('T6.3A', 28.25, 20.9, 0.9, 'c'), ('T0.5A', 28.25, 54.9, 0.9, 'c'), ('T1A', 28.25, 65.9, 0.9, 'c'),
          ('+8V', 65.16, 67.2, 0.9, 'c'), ('+16V', 66.0, 86.0, 0.9, 'c'), ('-16V', 66.0, 99.7, 0.9, 'c'),
          ('INA219', 48, 46.4, 0.9, 'c'), ('+8', 52.6, 62, 0.8, 'r'), ('+16', 50.4, 100, 0.8, 'l'), ('-16', 50.4, 106, 0.8, 'l'), ('GND', 58.4, 106, 0.8, 'l')]
for s in range(NSLOT):
    xa = X0 + s * PITCH
    LABELS += [(f'SLOT {s + 1}', xa - 3.175, 6.2, 1.1, 'c'), (f'J{s + 2}', xa - 3.175, 192.6, 1.0, 'c'),
               ('1', xa + 2.0, Y0, 0.9, 'l'), ('51', xa - ROW - 1.6, Y0 - 2.6, 0.8, 'c'), ('50', xa + 2.0, yg, 0.8, 'l')]
for s_, x, y, sz, an in LABELS: SILK.append(text_poly(s_, x, y, sz, an))
masks_open = unary_union([pad_shape(p, 0.15) for p in PADS] + [Point(v[1], v[2]).buffer(v[4] / 2 + 0.15) for v in VIA])
SILK_ALL = unary_union(SILK).difference(masks_open).intersection(outline.buffer(-0.3))

# ------------------------------------------------------------------ Gerber writer
OUT = HERE / 'gerbers'; OUT.mkdir(exist_ok=True)
def gx(v): return int(round(v * 1e6))
class Gerber:
    def __init__(self, func):
        self.ap, self.body, self.func = {}, [], func
    def aperture(self, kind, *dims):
        key = (kind,) + tuple(round(d, 4) for d in dims)
        if key not in self.ap: self.ap[key] = 10 + len(self.ap)
        return self.ap[key]
    def use(self, d): self.body.append(f'D{d}*')
    def flash(self, d, x, y): self.use(d); self.body.append(f'X{gx(x)}Y{gx(H - y)}D03*')
    def line(self, d, pts):
        self.use(d); x, y = pts[0]; self.body.append(f'X{gx(x)}Y{gx(H - y)}D02*')
        for x, y in pts[1:]: self.body.append(f'X{gx(x)}Y{gx(H - y)}D01*')
    def region(self, ring):
        pts = list(ring.coords); self.body.append('G36*'); x, y = pts[0]; self.body.append(f'X{gx(x)}Y{gx(H - y)}D02*')
        for x, y in pts[1:]: self.body.append(f'X{gx(x)}Y{gx(H - y)}D01*')
        self.body.append('G37*')
    def polygons(self, geom):
        polys = list(geom.geoms) if hasattr(geom, 'geoms') else [geom]
        for q in sorted([q for q in polys if not q.is_empty], key=lambda q: -q.area):
            self.body.append('%LPD*%'); self.region(q.exterior)
            if q.interiors:
                self.body.append('%LPC*%')
                for i in q.interiors: self.region(i)
                self.body.append('%LPD*%')
    def write(self, path):
        hdr = ['G04 Altair 8800 clone S-100 backplane, generated by make_pcb.py*', f'%TF.FileFunction,{self.func}*%',
               '%FSLAX46Y46*%', '%MOMM*%', '%LPD*%', 'G01*']
        for key, d in self.ap.items():
            kind, *dims = key
            hdr.append(f'%ADD{d}{kind},' + 'X'.join(f'{v:.4f}' for v in dims) + '*%')
        path.write_text('\n'.join(hdr + self.body + ['M02*']) + '\n')
def pad_flash(G, p, grow=0.0):
    w, h = p['w'] + 2 * grow, p['h'] + 2 * grow
    if p['ang'] % 180 == 90: w, h = h, w
    if p['shape'] == 'circle': G.flash(G.aperture('C', w), p['x'], p['y'])
    elif p['shape'] == 'rect': G.flash(G.aperture('R', w, h), p['x'], p['y'])
    else: G.flash(G.aperture('O', w, h), p['x'], p['y'])
for layer, ext, func in (('F.Cu', 'gtl', 'Copper,L1,Top'), ('B.Cu', 'gbl', 'Copper,L2,Bot')):
    G = Gerber(func)
    G.polygons(unary_union(POUR[layer]))
    for p in PADS:
        if p['plated']: pad_flash(G, p)
    for t in TRK:
        if t[1] == layer: G.line(G.aperture('C', t[2]), t[3])
    for v in VIA: G.flash(G.aperture('C', v[4]), v[1], v[2])
    G.write(OUT / f'{NAME}-{layer.replace(".", "_")}.{ext}')
for side, ext, func in (('F', 'gts', 'Soldermask,Top'), ('B', 'gbs', 'Soldermask,Bot')):
    G = Gerber(func)
    for p in PADS: pad_flash(G, p, 0.05)
    G.write(OUT / f'{NAME}-{side}_Mask.{ext}')
G = Gerber('Legend,Top'); G.polygons(SILK_ALL); G.write(OUT / f'{NAME}-F_Silkscreen.gto')
G = Gerber('Profile,NP'); G.line(G.aperture('C', 0.1), [(0, 0), (W, 0), (W, H), (0, H), (0, 0)]); G.write(OUT / f'{NAME}-Edge_Cuts.gm1')
def excellon(path, holes, plated):
    tools = sorted({round(d, 3) for d, x, y in holes})
    L = ['M48', '; Altair 8800 clone S-100 backplane, generated by make_pcb.py', f'; #@! TF.FileFunction,{"Plated" if plated else "NonPlated"},1,2,{"PTH" if plated else "NPTH"}', 'FMAT,2', 'METRIC']
    L += [f'T{i + 1}C{d:.3f}' for i, d in enumerate(tools)] + ['%', 'G90', 'G05']
    for i, d in enumerate(tools):
        L.append(f'T{i + 1}')
        L += [f'X{x:.3f}Y{H - y:.3f}' for dd, x, y in holes if round(dd, 3) == d]
    path.write_text('\n'.join(L + ['T0', 'M30']) + '\n')
excellon(OUT / f'{NAME}-PTH.drl', [(p['drill'][1], p['x'], p['y']) for p in PADS if p['plated']] + [(v[3], v[1], v[2]) for v in VIA], True)
excellon(OUT / f'{NAME}-NPTH.drl', [(p['drill'][1], p['x'], p['y']) for p in NPTH], False)
with zipfile.ZipFile(HERE / f'{NAME}-gerbers.zip', 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(OUT.iterdir()): z.write(f, f.name)

# ------------------------------------------------------------------ assembly files
ASM = HERE / 'assembly'; ASM.mkdir(exist_ok=True)
DESC = {'S100_Edge_2x50_P3.175mm_Row6.35mm': ('S-100 card edge connector, 100 contacts (2x50), 0.125 in pitch, 0.250 in row spacing, through hole, solder tails 0.062 in card',
                                              'EDAC 346-100-520-202 or equivalent with 0.250 in row spacing')}
groups = collections.OrderedDict()
for r in REFS:
    if r.startswith('H'): continue
    fpn = fpof[r].split(':')[1]; key = (valof[r], fpn)
    groups.setdefault(key, []).append(r)
def natural(r): return (r.rstrip('0123456789'), int(r[len(r.rstrip('0123456789')):]))
with open(ASM / f'{NAME}-BOM.csv', 'w', newline='') as fh:
    w_ = csv.writer(fh); w_.writerow(['Item', 'Designator', 'Qty', 'Value', 'Footprint', 'Description', 'Manufacturer part', 'Mount type', 'Assemble'])
    for i, ((val, fpn), refs) in enumerate(sorted(groups.items(), key=lambda kv: natural(sorted(kv[1], key=natural)[0]))):
        refs = sorted(refs, key=natural); d, mpn = DESC.get(fpn, (val, ''))
        w_.writerow([i + 1, ','.join(refs), len(refs), 'S-100 slot' if fpn.startswith('S100') else val, fpn, d, mpn, 'THT', 'YES' if fpn.startswith('S100') else 'NO (fitted by owner)'])
with open(ASM / f'{NAME}-connectors-only-BOM.csv', 'w', newline='') as fh:
    w_ = csv.writer(fh); w_.writerow(['Item', 'Designator', 'Qty', 'Description', 'Manufacturer part', 'Mount type'])
    refs = [f'J{s + 2}' for s in range(NSLOT)]
    w_.writerow([1, ','.join(refs), len(refs), DESC['S100_Edge_2x50_P3.175mm_Row6.35mm'][0], DESC['S100_Edge_2x50_P3.175mm_Row6.35mm'][1], 'THT'])
with open(ASM / f'{NAME}-placement.csv', 'w', newline='') as fh:
    w_ = csv.writer(fh); w_.writerow(['Designator', 'Mid X(mm)', 'Mid Y(mm)', 'Rotation', 'Layer', 'Footprint'])
    for r in sorted([r for r in REFS if not r.startswith('H')], key=natural):
        if r in cy: cx_, cy_ = cy[r].centroid.x, cy[r].centroid.y
        else: cx_, cy_ = PLACE[r][:2]
        w_.writerow([r, f'{cx_:.3f}', f'{H - cy_:.3f}', PLACE[r][2], 'Top', fpof[r].split(':')[1]])

# ------------------------------------------------------------------ KiCad board file
nets = [''] + sorted({p['net'] for p in PADS if p['net']} | {t[0] for t in TRK})
nid = {n: i for i, n in enumerate(nets)}
q = lambda s_: '"' + str(s_).replace('"', '\\"') + '"'
def fmt(v): return f'{v:.4f}'.rstrip('0').rstrip('.')
L = ['(kicad_pcb (version 20221018) (generator make_pcb_py)', '  (general (thickness 1.6))', '  (paper "A3")',
     '  (title_block (title "Altair 8800 clone: S-100 backplane") (date "2026-12-02") (rev "A") (company "fdimer"))',
     '  (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (34 "B.Paste" user) (35 "F.Paste" user) (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")',
     '    (38 "B.Mask" user) (39 "F.Mask" user) (44 "Edge.Cuts" user) (46 "B.CrtYd" user "B.Courtyard") (47 "F.CrtYd" user "F.Courtyard") (48 "B.Fab" user) (49 "F.Fab" user))',
     '  (setup (pad_to_mask_clearance 0.05))']
L += [f'  (net {i} {q(n)})' for i, n in enumerate(nets)]
for r in REFS:
    fx, fy, fa = PLACE[r]; f = FP[r]
    L.append(f'  (footprint {q(fpof[r])} (layer "F.Cu") (at {fmt(fx)} {fmt(fy)} {fmt(fa)})')
    t = next((t for t in f['texts'] if t['kind'] == 'reference'), dict(x=0, y=-3))
    L.append(f'    (fp_text reference {q(r)} (at {fmt(t["x"])} {fmt(t["y"])} {fmt(fa)}) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))')
    L.append(f'    (fp_text value {q(valof[r])} (at 0 0 {fmt(fa)}) (layer "F.Fab") hide (effects (font (size 1 1) (thickness 0.15))))')
    for g_ in f['gfx']:
        lay = g_['layer']; w = g_['w']
        if g_['kind'] == 'fp_line': L.append(f'    (fp_line (start {fmt(g_["start"][0])} {fmt(g_["start"][1])}) (end {fmt(g_["end"][0])} {fmt(g_["end"][1])}) (stroke (width {w}) (type solid)) (layer {q(lay)}))')
        elif g_['kind'] == 'fp_circle': L.append(f'    (fp_circle (center {fmt(g_["center"][0])} {fmt(g_["center"][1])}) (end {fmt(g_["end"][0])} {fmt(g_["end"][1])}) (stroke (width {w}) (type solid)) (fill none) (layer {q(lay)}))')
        elif g_['kind'] == 'fp_rect': L.append(f'    (fp_rect (start {fmt(g_["start"][0])} {fmt(g_["start"][1])}) (end {fmt(g_["end"][0])} {fmt(g_["end"][1])}) (stroke (width {w}) (type solid)) (fill none) (layer {q(lay)}))')
        elif g_['kind'] == 'fp_arc':
            pts = arc_pts(g_); a, m, b = pts[0], pts[len(pts) // 2], pts[-1]
            L.append(f'    (fp_arc (start {fmt(a[0])} {fmt(a[1])}) (mid {fmt(m[0])} {fmt(m[1])}) (end {fmt(b[0])} {fmt(b[1])}) (stroke (width {w}) (type solid)) (layer {q(lay)}))')
    for p in [p for p in PADS if p['ref'] == r]:
        lp = next(lp for lp in f['pads'] if lp['num'] == p['num'] and abs(fx + rot(lp['x'], lp['y'], fa)[0] - p['x']) < 1e-6 and abs(fy + rot(lp['x'], lp['y'], fa)[1] - p['y']) < 1e-6)
        kind = 'thru_hole' if p['plated'] else 'np_thru_hole'
        net = f' (net {nid[p["net"]]} {q(p["net"])})' if p['net'] else ''
        L.append(f'    (pad {q(p["num"])} {kind} {p["shape"]} (at {fmt(lp["x"])} {fmt(lp["y"])} {fmt(p["ang"])}) (size {fmt(p["w"])} {fmt(p["h"])}) (drill {fmt(p["drill"][1])}) (layers "*.Cu" "*.Mask"){net})')
    L.append('  )')
for t in TRK:
    for a, b in zip(t[3], t[3][1:]):
        L.append(f'  (segment (start {fmt(a[0])} {fmt(a[1])}) (end {fmt(b[0])} {fmt(b[1])}) (width {t[2]}) (layer {q(t[1])}) (net {nid[t[0]]}))')
for v in VIA: L.append(f'  (via (at {fmt(v[1])} {fmt(v[2])}) (size {v[4]}) (drill {v[3]}) (layers "F.Cu" "B.Cu") (net {nid[v[0]]}))')
L.append(f'  (gr_rect (start 0 0) (end {fmt(W)} {fmt(H)}) (stroke (width 0.1) (type solid)) (fill none) (layer "Edge.Cuts"))')
for s_, x, y, sz, an in LABELS:
    just = {'c': '', 'l': ' (justify left)', 'r': ' (justify right)'}[an]
    L.append(f'  (gr_text {q(s_)} (at {fmt(x)} {fmt(y)}) (layer "F.SilkS") (effects (font (size {sz} {sz}) (thickness 0.18)){just}))')
for layer in LAYERS:
    L.append(f'  (zone (net {nid["GND"]}) (net_name "GND") (layer {q(layer)}) (hatch edge 0.5) (connect_pads (clearance {POUR_CLR}))'
             f' (min_thickness 0.3) (fill yes (thermal_gap {POUR_CLR}) (thermal_bridge_width 0.6))'
             f' (polygon (pts (xy {EDGE_CLR} {EDGE_CLR}) (xy {W - EDGE_CLR} {EDGE_CLR}) (xy {W - EDGE_CLR} {H - EDGE_CLR}) (xy {EDGE_CLR} {H - EDGE_CLR}))))')
L.append(')')
(HERE / f'{NAME}.kicad_pcb').write_text('\n'.join(L) + '\n')

# ------------------------------------------------------------------ preview
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath
def patch(geom, **kw):
    polys = list(geom.geoms) if hasattr(geom, 'geoms') else [geom]
    for poly in polys:
        if poly.is_empty or not hasattr(poly, 'exterior'): continue
        verts, codes = [], []
        for ring in [poly.exterior] + list(poly.interiors):
            c = list(ring.coords); verts += c; codes += [MPath.MOVETO] + [MPath.LINETO] * (len(c) - 2) + [MPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MPath(verts, codes), **kw))
for name_, layers in (('preview', ('B.Cu', 'F.Cu')), ('preview-top', ('F.Cu',)), ('preview-bottom', ('B.Cu',))):
    fig, ax = plt.subplots(figsize=(W / 12, H / 12), dpi=110)
    ax.set_xlim(-2, W + 2); ax.set_ylim(H + 2, -2); ax.set_aspect('equal'); ax.axis('off')
    patch(outline, facecolor='#0b3d1e', edgecolor='#c8c800', lw=1)
    colors = {'F.Cu': '#c83434', 'B.Cu': '#3c6fd1'}
    for layer in layers:
        patch(unary_union(POUR[layer]), facecolor=colors[layer], alpha=0.35, lw=0)
        patch(unary_union([trk_shape(t) for t in TRK if t[1] == layer]), facecolor=colors[layer], alpha=0.95, lw=0)
    patch(unary_union([pad_shape(p) for p in PADS if p['plated']]), facecolor='#d4af37', lw=0)
    for p in PADS:
        if p['drill']: ax.add_patch(plt.Circle((p['x'], p['y']), p['drill'][1] / 2, color='black'))
    for v in VIA: ax.add_patch(plt.Circle((v[1], v[2]), v[4] / 2, color='#d4af37')); ax.add_patch(plt.Circle((v[1], v[2]), v[3] / 2, color='black'))
    if name_ == 'preview': patch(SILK_ALL, facecolor='white', lw=0)
    fig.savefig(HERE / f'{name_}.png', bbox_inches='tight', facecolor='#202020'); plt.close(fig)
print('wrote', NAME + '.kicad_pcb, gerbers/, assembly/, preview PNGs')
