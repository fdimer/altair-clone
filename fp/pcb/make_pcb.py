# Builds the front panel board of the Altair 8800 clone from the placement (board.py) and the Freerouting result (routes.json):
#   altair-sio.kicad_pcb (KiCad 7), Gerbers + Excellon drills (gerbers/), BOM and placement files (assembly/), previews.
# A ground pour fills both layers (not on the edge tab). A built-in check verifies clearances and that every net is
# connected exactly as the schematic says.   python3 make_pcb.py [--check]
import json, math, sys, pathlib, collections, csv, zipfile
from shapely.geometry import MultiPoint, Point, LineString, Polygon, MultiPolygon, box
from shapely.ops import unary_union
from shapely import affinity
from shapely.strtree import STRtree
from board import PLACE, PADS, OUTLINE, PARTS, W, H as BODY_H, HT, rot, fp as FPOF, natural, CUT, HOLES, ACOL, COL, CTLX, ROW1, ROW2, SWROW, CTLROW
HERE = pathlib.Path(__file__).resolve().parent
NAME = 'altair-fp'
H = HT                 # Gerber y flip uses the full height to the finger tips
CLR = 0.2
POUR_CLR = 0.35
EDGE_CLR = 0.5
REFS = list(PLACE)
FP = {r: FPOF(r) for r in REFS}
fpof = {r: PARTS[r]['footprint'] for r in REFS}
valof = {r: PARTS[r]['value'] for r in REFS}
R = json.loads((HERE / 'routes.json').read_text())
assert {k: tuple(v) for k, v in R['place'].items()} == {k: tuple(v) for k, v in PLACE.items()}, 'placement changed: run route.py again'
TRK = [(n, l, w, [tuple(p) for p in pts]) for n, l, w, pts in R['tracks']]
VIA = [tuple(v) for v in R['vias']]
for p in PADS:
    if p['net'].startswith('NC_'): p['net'] = ''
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
outline = OUTLINE
def copper_items(layer):   # (net, shape, kind)
    items = [(p['net'], pad_shape(p), 'finger' if p['layer'] else 'pad') for p in PADS if p['plated'] or (p['layer'] == layer)]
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
        if s_.distance(outline.boundary) < EDGE_CLR - 0.01: problems.append(f'{layer}: {n} {k} within {EDGE_CLR} mm of the edge')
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
    roots = {f_(i) for p in PADS if p['net'] == net for i in ptree.query(Point(p['x'], p['y'])) if pieces[i][1] == net and pieces[i][2].contains(Point(p['x'], p['y'])) and (not p['layer'] or pieces[i][0] == p['layer'])}
    if len(roots) != 1:
        grp = collections.defaultdict(list)
        for p in PADS:
            if p['net'] == net:
                for i in ptree.query(Point(p['x'], p['y'])):
                    if pieces[i][1] == net and pieces[i][2].contains(Point(p['x'], p['y'])) and (not p['layer'] or pieces[i][0] == p['layer']): grp[f_(i)].append(f"{p['ref']}.{p['num']}"); break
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
REFPOS = {}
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
    if r.startswith('MH') or r.startswith('SW') or (r.startswith('D') and r[1:].isdigit()): continue
    if r.startswith('U') or r in ('J1', 'J2', 'J3', 'Y1'):
        c = MultiPoint([(p['x'], p['y']) for p in PADS if p['ref'] == r]).centroid
        lab = r + ('  ' + valof[r].split(' (')[0] if r.startswith('U') else '')
        SILK.append(text_poly(lab, c.x, c.y, 1.0))
    else:
        c = MultiPoint([(p['x'], p['y']) for p in PADS if p['ref'] == r]).centroid
        SILK.append(text_poly(r, c.x, c.y - (2.2 if fa == 0 else 0), 0.8))
import sys as _s; _s.path.insert(0, str(HERE.parent))
from fp_parts import LAMPS, CTRL
LABELS = [('ALTAIR 8800 CLONE   FRONT PANEL   REV A   2026', 70, 168, 1.4, 'c'), ('after MITS 880-104/105/106', 70, 171.5, 0.9, 'c'),
          ('FIT J1-J7 ON THE BACK', 120, 168, 1.0, 'c'), ('FACEPLATE ON 12 mm M3 STANDOFFS', 120, 171.5, 0.8, 'c'),
          ('VFD MODULE', (CUT[0] + CUT[2]) / 2, CUT[1] - 1.6, 1.0, 'c'),
          ('CABLE A (50) FROM TAP J2', 45, 186.5, 0.9, 'c'), ('CABLE B (40) FROM TAP J3', 112, 186.5, 0.9, 'c'), ('CPU J2', 156, 186.5, 0.9, 'c')]
for i, (name, sig) in enumerate(LAMPS):
    x = COL[i % 18] if i < 18 else COL[i - 18]
    LABELS.append((name, x, (ROW1 if i < 18 else ROW2) - 4.6, 0.8, 'c'))
for k in range(16): LABELS.append((f'SA{k}', ACOL[k], SWROW - 8.0, 0.8, 'c')); LABELS.append(('UP=1', ACOL[k], SWROW + 8.0, 0.6, 'c'))
for k, (ref, name, *_) in enumerate(CTRL): LABELS.append((name.split(':')[0].split(' (')[0], CTLX[k], CTLROW - 8.0, 0.7, 'c'))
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
        hdr = ['G04 Altair 8800 clone front panel, generated by make_pcb.py*', f'%TF.FileFunction,{self.func}*%',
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
        if p['plated'] or p['layer'] == layer: pad_flash(G, p)
    for t in TRK:
        if t[1] == layer: G.line(G.aperture('C', t[2]), t[3])
    for v in VIA: G.flash(G.aperture('C', v[4]), v[1], v[2])
    G.write(OUT / f'{NAME}-{layer.replace(".", "_")}.{ext}')
for side, ext, func in (('F', 'gts', 'Soldermask,Top'), ('B', 'gbs', 'Soldermask,Bot')):
    G = Gerber(func)
    for p in PADS:
        if p['plated'] or (p['layer'] or '').startswith(side): pad_flash(G, p, 0.05)
    G.write(OUT / f'{NAME}-{side}_Mask.{ext}')
G = Gerber('Legend,Top'); G.polygons(SILK_ALL); G.write(OUT / f'{NAME}-F_Silkscreen.gto')
G = Gerber('Profile,NP'); G.line(G.aperture('C', 0.1), list(OUTLINE.exterior.coords))
for ring in OUTLINE.interiors: G.line(G.aperture('C', 0.1), list(ring.coords))
G.write(OUT / f'{NAME}-Edge_Cuts.gm1')
def excellon(path, holes, plated):
    # holes: (diameter, x, y) or (width, x, y, x2, y2) for a slot (routed with G85)
    tools = sorted({round(h_[0], 3) for h_ in holes})
    L = ['M48', '; Altair 8800 clone front panel, generated by make_pcb.py', f'; #@! TF.FileFunction,{"Plated" if plated else "NonPlated"},1,2,{"PTH" if plated else "NPTH"}', 'FMAT,2', 'METRIC']
    L += [f'T{i + 1}C{d:.3f}' for i, d in enumerate(tools)] + ['%', 'G90', 'G05']
    for i, d in enumerate(tools):
        L.append(f'T{i + 1}')
        for h_ in holes:
            if round(h_[0], 3) != d: continue
            if len(h_) == 3: L.append(f'X{h_[1]:.3f}Y{H - h_[2]:.3f}')
            else: L.append(f'X{h_[1]:.3f}Y{H - h_[2]:.3f}G85X{h_[3]:.3f}Y{H - h_[4]:.3f}')
    path.write_text('\n'.join(L + ['T0', 'M30']) + '\n')
def drill_of(p):
    kind, a, b = p['drill']
    if kind != 'oval' or abs(a - b) < 1e-6: return (a, p['x'], p['y'])
    w, L = min(a, b), (max(a, b) - min(a, b)) / 2
    ang = p['ang'] + (0 if a > b else 90)
    dx, dy = math.cos(math.radians(ang)) * L, -math.sin(math.radians(ang)) * L
    return (w, p['x'] - dx, p['y'] - dy, p['x'] + dx, p['y'] + dy)
excellon(OUT / f'{NAME}-PTH.drl', [drill_of(p) for p in PADS if p['plated']] + [(v[3], v[1], v[2]) for v in VIA], True)
if NPTH: excellon(OUT / f'{NAME}-NPTH.drl', [drill_of(p) for p in NPTH], False)
else: (OUT / f'{NAME}-NPTH.drl').unlink(missing_ok=True)
with zipfile.ZipFile(HERE / f'{NAME}-gerbers.zip', 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(OUT.iterdir()): z.write(f, f.name)

# ------------------------------------------------------------------ assembly files
ASM = HERE / 'assembly'; ASM.mkdir(exist_ok=True)
groups = collections.OrderedDict()
for r in REFS:
    fpn = fpof[r].split(':')[1]; key = (valof[r], fpn)
    groups.setdefault(key, []).append(r)
with open(ASM / f'{NAME}-BOM.csv', 'w', newline='') as fh:
    w_ = csv.writer(fh); w_.writerow(['Item', 'Designator', 'Qty', 'Value', 'Footprint'])
    for i, ((val, fpn), refs) in enumerate(sorted(groups.items(), key=lambda kv: natural(sorted(kv[1], key=natural)[0]))):
        refs = sorted(refs, key=natural)
        w_.writerow([i + 1, ','.join(refs), len(refs), val, fpn])
with open(ASM / f'{NAME}-placement.csv', 'w', newline='') as fh:
    w_ = csv.writer(fh); w_.writerow(['Designator', 'Mid X(mm)', 'Mid Y(mm)', 'Rotation', 'Layer', 'Footprint'])
    for r in sorted(REFS, key=natural):
        if r in cy: cx_, cy_ = cy[r].centroid.x, cy[r].centroid.y
        else: cx_, cy_ = PLACE[r][:2]
        w_.writerow([r, f'{cx_:.3f}', f'{H - cy_:.3f}', PLACE[r][2], 'Top', fpof[r].split(':')[1]])

# ------------------------------------------------------------------ KiCad board file
nets = [''] + sorted({p['net'] for p in PADS if p['net']} | {t[0] for t in TRK})
nid = {n: i for i, n in enumerate(nets)}
q = lambda s_: '"' + str(s_).replace('"', '\\"') + '"'
def fmt(v): return f'{v:.4f}'.rstrip('0').rstrip('.')
L = ['(kicad_pcb (version 20221018) (generator make_pcb_py)', '  (general (thickness 1.6))', '  (paper "A3")',
     '  (title_block (title "Altair 8800 clone: front panel") (date "2026-12-04") (rev "A") (company "fdimer"))',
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
        net = f' (net {nid[p["net"]]} {q(p["net"])})' if p['net'] else ''
        if p['layer']:
            L.append(f'    (pad {q(p["num"])} smd {p["shape"]} (at {fmt(lp["x"])} {fmt(lp["y"])} {fmt(p["ang"])}) (size {fmt(p["w"])} {fmt(p["h"])}) (layers {q(p["layer"])} {q(p["layer"][0] + ".Mask")}){net})')
        else:
            kind = 'thru_hole' if p['plated'] else 'np_thru_hole'
            dr = f'oval {fmt(p["drill"][1])} {fmt(p["drill"][2])}' if p['drill'][0] == 'oval' else fmt(p['drill'][1])
            L.append(f'    (pad {q(p["num"])} {kind} {p["shape"]} (at {fmt(lp["x"])} {fmt(lp["y"])} {fmt(p["ang"])}) (size {fmt(p["w"])} {fmt(p["h"])}) (drill {dr}) (layers "*.Cu" "*.Mask"){net})')
    L.append('  )')
for t in TRK:
    for a, b in zip(t[3], t[3][1:]):
        L.append(f'  (segment (start {fmt(a[0])} {fmt(a[1])}) (end {fmt(b[0])} {fmt(b[1])}) (width {t[2]}) (layer {q(t[1])}) (net {nid[t[0]]}))')
for v in VIA: L.append(f'  (via (at {fmt(v[1])} {fmt(v[2])}) (size {v[4]}) (drill {v[3]}) (layers "F.Cu" "B.Cu") (net {nid[v[0]]}))')
L.append('  (gr_poly (pts ' + ' '.join(f'(xy {fmt(x)} {fmt(y)})' for x, y in list(OUTLINE.exterior.coords)[:-1]) + ') (stroke (width 0.1) (type solid)) (fill none) (layer "Edge.Cuts"))')
for s_, x, y, sz, an in LABELS:
    just = {'c': '', 'l': ' (justify left)', 'r': ' (justify right)'}[an]
    L.append(f'  (gr_text {q(s_)} (at {fmt(x)} {fmt(y)}) (layer "F.SilkS") (effects (font (size {sz} {sz}) (thickness 0.18)){just}))')
for layer in LAYERS:
    L.append(f'  (zone (net {nid["GND"]}) (net_name "GND") (layer {q(layer)}) (hatch edge 0.5) (connect_pads (clearance {POUR_CLR}))'
             f' (min_thickness 0.3) (fill yes (thermal_gap {POUR_CLR}) (thermal_bridge_width 0.6))'
             f' (polygon (pts (xy {EDGE_CLR} {EDGE_CLR}) (xy {W - EDGE_CLR} {EDGE_CLR}) (xy {W - EDGE_CLR} {BODY_H - EDGE_CLR}) (xy {EDGE_CLR} {BODY_H - EDGE_CLR}))))')
L.insert(-1, '  (gr_poly (pts ' + ' '.join(f'(xy {fmt(x)} {fmt(y)})' for x, y in list(OUTLINE.interiors[0].coords)[:-1]) + ') (stroke (width 0.1) (type solid)) (fill none) (layer "Edge.Cuts"))')
L.append(')')
(HERE / f'{NAME}.kicad_pcb').write_text('\n'.join(L) + '\n')

# ------------------------------------------------------------------ preview
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath
def patch(geom, **kw):
    from shapely.geometry.polygon import orient
    polys = list(geom.geoms) if hasattr(geom, 'geoms') else [geom]
    for poly in polys:
        if poly.is_empty or not hasattr(poly, 'exterior'): continue
        poly = orient(poly)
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
    patch(unary_union([pad_shape(p) for p in PADS if p['plated'] or p['layer'] in layers]), facecolor='#d4af37', lw=0)
    for p in PADS:
        if p['drill']: ax.add_patch(plt.Circle((p['x'], p['y']), min(p['drill'][1:]) / 2, color='black'))
    for v in VIA: ax.add_patch(plt.Circle((v[1], v[2]), v[4] / 2, color='#d4af37')); ax.add_patch(plt.Circle((v[1], v[2]), v[3] / 2, color='black'))
    if name_ == 'preview': patch(SILK_ALL, facecolor='white', lw=0)
    fig.savefig(HERE / f'{name_}.png', bbox_inches='tight', facecolor='#202020'); plt.close(fig)
print('wrote', NAME + '.kicad_pcb, gerbers/, assembly/, preview PNGs')
