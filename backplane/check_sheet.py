# Checks the generated schematic: it parses as an S-expression, every pin of every symbol has a label exactly on its
# connection point, no label sits off a pin, and every net joins at least two pins.
import json, sys, pathlib, collections, sexpdata
p = pathlib.Path(__file__).with_name('altair-backplane.kicad_sch')
tree = sexpdata.loads(p.read_text())
assert str(tree[0]) == 'kicad_sch'
chk = json.loads(p.with_suffix('.check.json').read_text())
# from the parsed file itself: symbols with their position, labels with theirs
def find(node, name): return [n for n in node if isinstance(n, list) and n and str(n[0]) == name]
libs = {}
for s in find(find(tree, 'lib_symbols')[0], 'symbol'):
    pts = {}
    for sub in find(s, 'symbol'):
        for pn in find(sub, 'pin'):
            at = find(pn, 'at')[0]; num = find(pn, 'number')[0][1]
            pts[num] = (at[1], at[2])
    libs[s[1]] = pts
labels = collections.defaultdict(list)
for l in find(tree, 'label'): at = find(l, 'at')[0]; labels[(round(at[1], 3), round(at[2], 3))].append(l[1])
pinpts, nets, bad = set(), collections.defaultdict(list), []
syms = find(tree, 'symbol')
for s in syms:
    lib = find(s, 'lib_id')[0][1]; at = find(s, 'at')[0]; ref = [x for x in find(s, 'property') if x[1] == 'Reference'][0][2]
    for num, (lx, ly) in libs[lib].items():
        pt = (round(at[1] + lx, 3), round(at[2] - ly, 3)); pinpts.add(pt)
        here = labels.get(pt)
        if not here: bad.append(f'{ref} pin {num} has no label'); continue
        if len(here) > 1: bad.append(f'{ref} pin {num}: two labels {here}')
        nets[here[0]].append(f'{ref}.{num}')
off = [f'{v} at {k}' for k, v in labels.items() if k not in pinpts]
single = [n for n, ps in nets.items() if len(ps) < 2]
print(f'{len(syms)} symbols, {sum(len(v) for v in labels.values())} labels, {len(nets)} nets')
for n in ['+8V', 'GND', '+16V', '-16V', 'A0', '~{PINT}', 'UNPROT', 'PROT', '~{SSW_DSB}']: print(f'  {n}: {len(nets[n])} pins')
for m in bad[:10] + off[:10]: print('PROBLEM', m)
print('single-pin nets:', single)
sys.exit(1 if bad or off or single else 0)
