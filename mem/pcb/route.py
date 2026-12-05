# Routes the 16K memory card with Freerouting: writes a Specctra DSN of the placed board, runs the router headless, and reads
# its session file back into routes.json (tracks and vias). make_pcb.py builds the board from that.
#   python3 route.py [passes]      needs java, xvfb-run and the Freerouting jar at /tmp/fr.jar
import json, math, subprocess, pathlib, sys, re, collections
import sexpdata
from board import PLACE, PADS, OUTLINE, PARTS, POWER, HERE, PIN1_X, TAB_X0, TAB_W, H as BODY_H, HT

S = lambda x: x.value() if isinstance(x, sexpdata.Symbol) else x
UM = lambda v: int(round(v * 1000))
q = lambda s: '"' + s + '"'
SIG_W, CLR, VIA_D, VIA_DIA = 0.25, 0.2, 0.4, 0.8
STUB_Y = BODY_H - 2.0      # each finger gets a straight stub up to here, on its own layer
WIDE = {'+5V': 0.8, 'GND': 0.8, '+8V': 1.0, '+12V': 0.6, '-5V': 0.5, '+16V': 0.6, '-16V': 0.5, 'PHI1_12V': 0.4, 'PHI2_12V': 0.4}

def padstack(p):
    """padstack name and definition for a pad (shape already rotated)"""
    w, h = p['w'], p['h']
    if p['ang'] % 180 == 90: w, h = h, w
    layers = [p['layer']] if p['layer'] else ['F.Cu', 'B.Cu']
    name = f"{p['shape']}_{UM(w)}x{UM(h)}_{'_'.join(l[0] for l in layers)}"
    shapes = []
    for L in layers:
        if p['shape'] == 'circle': shapes.append(f'(shape (circle {L} {UM(w)}))')
        elif p['shape'] == 'rect':
            shapes.append(f'(shape (rect {L} {-UM(w / 2)} {-UM(h / 2)} {UM(w / 2)} {UM(h / 2)}))')
        else:   # oval: a path as wide as the short side
            r = min(w, h); L2 = (max(w, h) - r) / 2
            seg = (-UM(L2), 0, UM(L2), 0) if w >= h else (0, -UM(L2), 0, UM(L2))
            shapes.append(f'(shape (path {L} {UM(r)} {seg[0]} {seg[1]} {seg[2]} {seg[3]}))')
    return name, f'(padstack {q(name)} {" ".join(shapes)} (attach off))'

def write_dsn(path):
    stacks, images, comps = {}, [], []
    for ref in PLACE:
        x0, y0, a = PLACE[ref]
        pins = []
        for i, p in enumerate([p for p in PADS if p['ref'] == ref]):
            if ref == 'J1':      # the router sees the end of each finger's stub, inside the card body
                if not p['net'] or p['net'].startswith('NC_'): continue
                sp = dict(p, y=STUB_Y, w=1.0, h=1.0, shape='rect', ang=0)
                nm, d = padstack(sp); stacks[nm] = d
                pins.append(f'(pin {q(nm)} {q(p["num"])} {UM(sp["x"] - x0)} {UM(-(sp["y"] - y0))})'); continue
            if not p['plated'] and not p['layer']: continue      # mounting holes: none on this card
            nm, d = padstack(p); stacks[nm] = d
            pins.append(f'(pin {q(nm)} {q(p["num"])} {UM(p["x"] - x0)} {UM(-(p["y"] - y0))})')
        images.append(f'(image {q("IMG_" + ref)} {" ".join(pins)})')
        comps.append(f'(component {q("IMG_" + ref)} (place {q(ref)} {UM(x0)} {UM(-y0)} front 0))')
    via = f'Via_{UM(VIA_DIA)}_{UM(VIA_D)}'
    stacks[via] = f'(padstack {q(via)} (shape (circle F.Cu {UM(VIA_DIA)})) (shape (circle B.Cu {UM(VIA_DIA)})) (attach off))'
    nets = collections.defaultdict(list)
    for p in PADS:
        if p['net'] and not p['net'].startswith('NC_'): nets[p['net']].append(f'{q(p["ref"])}-{q(p["num"])}')
    nets = {n: v for n, v in nets.items() if len(v) > 1}
    from shapely.geometry import box as _box
    bnd = ' '.join(f'{UM(x)} {UM(-y)}' for x, y in _box(0.3, 0.3, OUTLINE.bounds[2] - 0.3, STUB_Y + 0.6).exterior.coords)
    classes = [f'(class default {" ".join(q(n) for n in nets if n not in WIDE)} (circuit (use_via {q(via)})) (rule (width {UM(SIG_W)}) (clearance {UM(CLR)})))']
    for n, w in WIDE.items():
        if n in nets: classes.append(f'(class {q("C_" + re.sub("[^A-Za-z0-9]", "_", n))} {q(n)} (circuit (use_via {q(via)})) (rule (width {UM(w)}) (clearance {UM(CLR)})))')
    # keep tracks off the fingers' tab: keep-outs between the fingers and beside the end ones, so tracks reach each
    # finger from above only
    keep = ''
    dsn = f'''(pcb altair_cpu
  (parser (string_quote ") (space_in_quoted_tokens on) (host_cad "make_cpu") (host_version "1"))
  (resolution um 1)
  (unit um)
  (structure
    (layer F.Cu (type signal) (property (index 0)))
    (layer B.Cu (type signal) (property (index 1)))
    (boundary (path pcb 0 {bnd}))
    (via {q(via)})
    (rule (width {UM(SIG_W)}) (clearance {UM(CLR)}) (clearance {UM(CLR)} (type default_smd)) (clearance {UM(0.15)} (type smd_smd)))
    {keep}
  )
  (placement
    {chr(10).join('    ' + c for c in comps)}
  )
  (library
    {chr(10).join('    ' + i for i in images)}
    {chr(10).join('    ' + s for s in stacks.values())}
  )
  (network
    {chr(10).join(f'    (net {q(n)} (pins {" ".join(v)}))' for n, v in nets.items())}
    {chr(10).join('    ' + c for c in classes)}
  )
  (wiring)
)
'''
    path.write_text(dsn)
    return nets

def read_ses(path):
    t = sexpdata.loads(path.read_text())
    def find(n, name): return [x for x in n if isinstance(x, list) and x and S(x[0]) == name]
    routes = find(t, 'routes')[0]
    res = find(routes, 'resolution')[0]; scale = {'um': 1e-3, 'mm': 1, 'mil': 0.0254, 'inch': 25.4}[str(S(res[1]))] / res[2]
    tracks, vias = [], []
    for net in find(find(routes, 'network_out')[0], 'net'):
        name = str(S(net[1]))
        for w in find(net, 'wire'):
            pth = find(w, 'path')[0]
            layer, width = str(S(pth[1])), pth[2] * scale
            c = pth[3:]; pts = [(c[i] * scale, -c[i + 1] * scale) for i in range(0, len(c) - 1, 2)]
            tracks.append((name, layer, round(width, 4), pts))
        for v in find(net, 'via'):
            vias.append((name, v[2] * scale, -v[3] * scale, VIA_D, VIA_DIA))
    return tracks, vias

if __name__ == '__main__':
    passes = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    JAR = sys.argv[2] if len(sys.argv) > 2 else '/tmp/fr.jar'
    EXTRA = ['--gui.enabled=false'] if 'fr2' in JAR else []
    dsn, ses = HERE / 'altair-mem.dsn', HERE / 'altair-mem.ses'
    nets = write_dsn(dsn)
    print(f'DSN: {len(PLACE)} parts, {len(nets)} nets')
    if ses.exists(): ses.unlink()
    cmd = ['xvfb-run', '-a', 'java', '-jar', JAR, '-de', str(dsn), '-do', str(ses), '-mp', str(passes)] + EXTRA
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=3000)
    log = (r.stdout + r.stderr).splitlines()
    (HERE / 'route.log').write_text('\n'.join(log))
    print('\n'.join(l for l in log if 'INFO' in l)[-3000:])
    tracks, vias = read_ses(ses)
    for p in PADS:     # the finger stubs
        if p['ref'] == 'J1' and p['net'] and not p['net'].startswith('NC_'):
            w = WIDE.get(p['net'], 0.6)
            tracks.append((p['net'], p['layer'], min(w, 1.2), [(p['x'], p['y'] - 2.5), (p['x'], STUB_Y)]))
    (HERE / 'routes.json').write_text(json.dumps({'tracks': tracks, 'vias': vias, 'place': PLACE}))
    print(f'{len(tracks)} tracks, {len(vias)} vias')
