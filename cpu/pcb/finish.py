# Finishes what the autorouter left: for every net still in two or more pieces, a grid maze router (both layers, vias
# allowed) joins the pieces, keeping clear of every other net's copper. Adds the new tracks and vias to routes.json.
#   python3 finish.py
import json, math, heapq, collections, pathlib
import numpy as np
from shapely.geometry import Point, LineString, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from board import PADS, OUTLINE, W, H as BODY_H
HERE = pathlib.Path(__file__).resolve().parent
import sys
SRC = HERE / (sys.argv[1] if len(sys.argv) > 1 else 'routes.json')
R = json.loads(SRC.read_text())
TRK = [(n, l, w, [tuple(p) for p in pts]) for n, l, w, pts in R['tracks']]
VIA = [tuple(v) for v in R['vias']]
for p in PADS:
    if p['net'].startswith('NC_'): p['net'] = ''
LAYERS = ('F.Cu', 'B.Cu')
G = 0.1                      # grid step, mm
TW, CLR, VD, VDIA = 0.2, 0.21, 0.4, 0.8
NX, NY = int(W / G) + 1, int((BODY_H - 0.8) / G) + 1

def pad_shape(p):
    w, h = p['w'], p['h']
    if p['shape'] == 'circle': return Point(p['x'], p['y']).buffer(w / 2, 24)
    from shapely import affinity
    if p['shape'] == 'rect': g = box(-w / 2, -h / 2, w / 2, h / 2)
    else:
        r = min(w, h) / 2; L = (max(w, h) - min(w, h)) / 2
        g = (LineString([(-L, 0), (L, 0)]) if w >= h else LineString([(0, -L), (0, L)])).buffer(r, 24)
    return affinity.translate(affinity.rotate(g, -p['ang'], origin=(0, 0)), p['x'], p['y'])

def items(layer):
    out = [(p['net'], pad_shape(p)) for p in PADS if p['plated'] or p['layer'] == layer]
    out += [(t[0], LineString(t[3]).buffer(t[2] / 2, 12)) for t in TRK if t[1] == layer]
    out += [(v[0], Point(v[1], v[2]).buffer(v[4] / 2, 16)) for v in VIA]
    return out

def pieces_of(net):
    """connected pieces of a net: list of sets of (layer, shape index)"""
    ps = []
    for L in LAYERS:
        for n, s in items(L):
            if n == net: ps.append((L, s))
    parent = list(range(len(ps)))
    def f(a):
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            li, si = ps[i]; lj, sj = ps[j]
            if li == lj and si.distance(sj) < 1e-6: parent[f(i)] = f(j)
    holes = [(p['x'], p['y']) for p in PADS if p['net'] == net and p['plated']] + [(v[1], v[2]) for v in VIA if v[0] == net]
    for (x, y) in holes:
        ids = [i for i, (l, s) in enumerate(ps) if s.contains(Point(x, y))]
        for a, b in zip(ids, ids[1:]): parent[f(a)] = f(b)
    grp = collections.defaultdict(list)
    for i, q in enumerate(ps): grp[f(i)].append(q)
    return list(grp.values())

WIDTH = {'+8V': 1.0, '+5V': 0.6, '+12V': 0.5, '-5V': 0.4, '+16V': 0.5, '-16V': 0.4}
def blocked_grid(net):
    TW = WIDTH.get(net, 0.2)
    """per layer: True where a track centre of this net may not go"""
    grids = {}
    xs = np.arange(NX) * G; ys = np.arange(NY) * G
    for L in LAYERS:
        g = np.zeros((NY, NX), bool)
        obs = [s for n, s in items(L) if n != net]
        keep = OUTLINE.buffer(-0.6).intersection(box(0, 0, W, BODY_H - 0.8))
        for s in obs:
            bx = s.buffer(CLR + TW / 2).bounds
            i0, i1 = max(0, int(bx[0] / G)), min(NX - 1, int(bx[2] / G) + 1)
            j0, j1 = max(0, int(bx[1] / G)), min(NY - 1, int(bx[3] / G) + 1)
            sb = s.buffer(CLR + TW / 2, 8)
            from shapely import contains_xy
            X, Y = np.meshgrid(xs[i0:i1 + 1], ys[j0:j1 + 1])
            g[j0:j1 + 1, i0:i1 + 1] |= contains_xy(sb, X, Y)
        from shapely import contains_xy
        X, Y = np.meshgrid(xs, ys)
        g |= ~contains_xy(keep, X, Y)
        grids[L] = g
    # a via needs room on both layers
    vb = {}
    for L in LAYERS:
        g = np.zeros((NY, NX), bool)
        r = int(math.ceil((VDIA / 2 + CLR - TW / 2) / G))
        src = grids[L]
        for dj in range(-r, r + 1):
            for di in range(-r, r + 1):
                if (di * di + dj * dj) * G * G > (VDIA / 2 + CLR) ** 2: continue
                g |= np.roll(np.roll(src, dj, 0), di, 1)
        vb[L] = g
    return grids, vb['F.Cu'] | vb['B.Cu']

def route(net):
    TW = WIDTH.get(net, 0.2)
    ps = pieces_of(net)
    if len(ps) < 2: return True
    ps.sort(key=lambda q: -sum(s.area for l, s in q))
    grids, viablock = blocked_grid(net)
    from shapely import contains_xy
    xs = np.arange(NX) * G; ys = np.arange(NY) * G
    X, Y = np.meshgrid(xs, ys)
    def cells_in(piece):
        out = set()
        for L, s in piece:
            m = contains_xy(s, X, Y)
            for j, i in zip(*np.nonzero(m)): out.add((LAYERS.index(L), j, i))
        return out
    target = cells_in(ps[0])
    for other in ps[1:]:
        start = cells_in(other)
        tx = np.array([[i, j] for k, j, i in target]); tcx, tcy = tx[:, 0].mean(), tx[:, 1].mean()
        rad = max(np.ptp(tx[:, 0]), np.ptp(tx[:, 1])) / 2
        def h(i, j): return max(0.0, math.hypot(i - tcx, j - tcy) - rad)
        # A* (Dijkstra-ish) with octile moves, via cost
        dist = {}; prev = {}; pq = []
        for c in start:
            dist[c] = 0; heapq.heappush(pq, (h(c[2], c[1]), 0, c))
        goal = None; steps = 0
        moves = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
        while pq:
            _, d, c = heapq.heappop(pq)
            if d > dist.get(c, 1e18): continue
            if c in target: goal = c; break
            steps += 1
            if steps > 4_000_000: break
            k, j, i = c
            g = grids[LAYERS[k]]
            for di, dj, cost in moves:
                ni, nj = i + di, j + dj
                if not (0 <= ni < NX and 0 <= nj < NY): continue
                nc = (k, nj, ni)
                if g[nj, ni] and nc not in target: continue
                nd = d + cost + (0.2 if k == 1 else 0)
                if nd < dist.get(nc, 1e18): dist[nc] = nd; prev[nc] = c; heapq.heappush(pq, (nd + h(ni, nj), nd, nc))
            nc = (1 - k, j, i)
            if not viablock[j, i]:
                nd = d + 50
                if nd < dist.get(nc, 1e18): dist[nc] = nd; prev[nc] = c; heapq.heappush(pq, (nd + h(i, j), nd, nc))
        if goal is None:
            print(f'  {net}: no path for a piece'); return False
        path = [goal]
        while path[-1] in prev: path.append(prev[path[-1]])
        path.reverse()
        # turn the cell path into tracks and vias
        seg = [path[0]]
        for a, b in zip(path, path[1:]):
            if a[0] != b[0]:
                if len(seg) > 1: TRK.append((net, LAYERS[seg[0][0]], TW, simplify(seg)))
                VIA.append((net, a[2] * G, a[1] * G, VD, VDIA)); seg = [b]
            else: seg.append(b)
        if len(seg) > 1: TRK.append((net, LAYERS[seg[0][0]], TW, simplify(seg)))
        target |= set(path)
        grids, viablock = blocked_grid(net)    # (own copper never blocks; others unchanged)
    return True

def simplify(seg):
    pts = [(c[2] * G, c[1] * G) for c in seg]
    out = [pts[0]]
    for k in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = out[-1], pts[k], pts[k + 1]
        if abs((x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)) > 1e-9: out.append(pts[k])
    out.append(pts[-1])
    return out

nets = sorted({p['net'] for p in PADS if p['net']})
todo = [n for n in nets if len(pieces_of(n)) > 1]
print('to finish:', todo)
for n in todo:
    ok = route(n); print(n, 'done' if ok else 'FAILED')
R['tracks'] = TRK; R['vias'] = VIA
SRC.write_text(json.dumps(R))
