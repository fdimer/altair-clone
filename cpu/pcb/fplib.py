# Loads KiCad footprints (.kicad_mod) into simple Python structures.
import sexpdata, math, pathlib
S = lambda x: x.value() if isinstance(x, sexpdata.Symbol) else x
KFP = pathlib.Path('/tmp/kfp'); LOCAL = pathlib.Path(__file__).resolve().parent.parent / 'altair.pretty'
def find(n, name): return [x for x in n if isinstance(x, list) and x and S(x[0]) == name]
def one(n, name, d=None):
    r = find(n, name); return r[0] if r else d
def load(libid):
    lib, name = libid.split(':')
    p = (LOCAL if lib == 'altair' else KFP / f'{lib}.pretty') / f'{name}.kicad_mod'
    txt = p.read_text(); t = sexpdata.loads(txt)
    pads = []
    for pd in find(t, 'pad'):
        at = one(pd, 'at'); sz = one(pd, 'size'); dr = one(pd, 'drill')
        drill = None
        if dr:
            v = [S(a) for a in dr[1:]]
            drill = ('oval', v[1], v[2]) if v and v[0] == 'oval' else ('circle', v[0], v[0])
        rr = one(pd, 'roundrect_rratio')
        pads.append(dict(num=str(S(pd[1])), kind=S(pd[2]), shape=S(pd[3]), x=at[1], y=at[2], rot=at[3] if len(at) > 3 else 0,
                         w=sz[1], h=sz[2], drill=drill, rratio=rr[1] if rr else 0.25,
                         layers=[str(S(l)) for l in one(pd, 'layers')[1:]]))
    gfx = []
    for kind in ('fp_line', 'fp_rect', 'fp_circle', 'fp_arc', 'fp_poly'):
        for g in find(t, kind):
            layer = str(S(one(g, 'layer')[1]))
            st = one(g, 'stroke'); w = one(st, 'width')[1] if st else (one(g, 'width') or [0, 0.12])[1]
            d = dict(kind=kind, layer=layer, w=w)
            for k in ('start', 'end', 'center', 'mid'):
                v = one(g, k)
                if v: d[k] = (v[1], v[2])
            a = one(g, 'angle')
            if a: d['angle'] = a[1]          # KiCad 5 arc: start = centre, end = arc start, angle = sweep
            if kind == 'fp_poly': d['pts'] = [(q[1], q[2]) for q in find(one(g, 'pts'), 'xy')]
            gfx.append(d)
    texts = []
    for ft in find(t, 'fp_text'):
        at = one(ft, 'at'); texts.append(dict(kind=str(S(ft[1])), x=at[1], y=at[2], layer=str(S(one(ft, 'layer')[1]))))
    return dict(name=name, libid=libid, text=txt, tree=t, pads=pads, gfx=gfx, texts=texts)
def bounds(fp, layer='F.CrtYd'):
    xs, ys = [], []
    for g in fp['gfx']:
        if g['layer'] != layer: continue
        for k in ('start', 'end', 'center', 'mid'):
            if k in g: xs.append(g[k][0]); ys.append(g[k][1])
        if g['kind'] == 'fp_circle':
            r = math.dist(g['center'], g['end']); xs += [g['center'][0] - r, g['center'][0] + r]; ys += [g['center'][1] - r, g['center'][1] + r]
        for q in g.get('pts', []): xs.append(q[0]); ys.append(q[1])
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None
