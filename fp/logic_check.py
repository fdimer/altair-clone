# Checks the front panel netlist for drive problems: one totem-pole driver per net (open-collector 7405 outputs may
# share), every IC input driven, pulled up, tied, or fed from a cable, a switch or the bus.
import json, collections
d = json.load(open('altair-fp.net.json'))
INV_O = {2, 4, 6, 8, 10, 12}
OUTS = {'7404': INV_O, '7405': INV_O, '7400': {3, 6, 8, 11}, '7402': {1, 4, 10, 13}, '7410': {6, 8, 12}, '7430': {8},
        '7473': {8, 9, 12, 13}, '74123': {4, 5, 12, 13}, '74367': {3, 5, 7, 9, 11, 13}, '74165': {7, 9}, '7805': {3},
        'ATMEGA328': set()}
OC = {'7405'}
drivers = collections.defaultdict(list); inputs = collections.defaultdict(list)
for ref, p in d['parts'].items():
    k = p['sym']
    if k not in OUTS: continue
    for pin, net in p['pins'].items():
        if int(pin) in OUTS[k]: drivers[net].append((ref, pin, k in OC))
        elif net not in ('+5V', 'GND', '+8V') and not net.startswith('NC_'): inputs[net].append(f'{ref}.{pin}')
sources = set()
for ref, p in d['parts'].items():
    if p['sym'] in ('R', 'C', 'TOG', 'IDC50', 'IDC40', 'IDC10', 'H1x8', 'H1x6', 'H2x3', 'XTAL'): sources.update(p['pins'].values())
problems = []
for net, dr in drivers.items():
    tot = [x for x in dr if not x[2]]
    if len(tot) > 1 or (tot and len(dr) > len(tot)): problems.append(f'{net}: drivers {dr}')
for net, ins in inputs.items():
    if net not in drivers and net not in sources: problems.append(f'{net}: inputs {ins} not driven')
unused = [n for n, dr in drivers.items() if n not in inputs and not any(n in p['pins'].values() for r, p in d['parts'].items() if p['sym'] in ('LED', 'TOG', 'IDC50', 'IDC40', 'IDC10', 'R', 'H1x8'))]
print('outputs going nowhere:', unused)
print('\n'.join(problems) or 'no drive problems')
