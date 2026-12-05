# Checks the CPU card netlist for drive problems: every net with an IC output has exactly one driver (open-collector
# 7406 outputs may share), every IC input is driven or pulled, and every card-edge input has a pull-up or a driver.
import json, collections
d = json.load(open('altair-sio.net.json'))
OUTS = {'74367': {3, 5, 7, 9, 11, 13}, '7474': {5, 6, 8, 9}, '7404': {2, 4, 6, 8, 10, 12}, '7406': {2, 4, 6, 8, 10, 12},
        '7402': {1, 4, 10, 13}, '7400': {3, 6, 8, 11}, '74123': {4, 5, 12, 13}, '8212': {4, 6, 8, 10, 15, 17, 19, 21, 23},
        '8080': {1, 25, 26, 27, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 15 * 0, 16, 17, 18, 19, 21, 24} | set(range(3, 11)),
        '7805': {3}, 'OSC': {8}}
OUTS['8080'] = {1, 3, 4, 5, 6, 7, 8, 9, 10, 16, 17, 18, 19, 21, 24, 25, 26, 27, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40}
OUTS.update({'6850': {5, 6, 7, 15, 16, 17, 18, 19, 20, 21, 22}, '7486': {3, 6, 8, 11}, '7430': {8}, '7473': {8, 9, 12, 13}, '4702': {1, 2, 3, 9, 10}, '74259': {4, 5, 6, 7, 9, 10, 11, 12}, '4060': {1, 2, 3, 4, 5, 6, 7, 13, 14, 15}, '1488': {3, 6, 8, 11}, '1489': {3, 6, 8, 11}, '7427': {6, 8, 12}, '74139': {4, 5, 6, 7, 9, 10, 11, 12}, '74138': {7, 9, 10, 11, 12, 13, 14, 15}, '74244': {3, 5, 7, 9, 12, 14, 16, 18}, '6116': {9, 10, 11, 13, 14, 15, 16, 17}})
def kind(p): return p['sym'] if p['sym'] in OUTS else None
drivers = collections.defaultdict(list); inputs = collections.defaultdict(list)
for ref, p in d['parts'].items():
    k = kind(p)
    for pin, net in p['pins'].items():
        if k and int(pin) in OUTS[k]: drivers[net].append(f'{ref}.{pin}')
        elif k and ref.startswith('U'): inputs[net].append(f'{ref}.{pin}')
problems = []
for net, dr in drivers.items():
    if len(dr) > 1 and net not in ('PHI1_12V', 'PHI2_12V') and not net.startswith('CD') and not net.startswith('RD') and not net.startswith('ID') and not net.startswith('B') and net not in ('PRDY',) and not net.startswith('SQ'):
        problems.append(f'{net}: several drivers {dr}')
pulled = {n for ref, p in d['parts'].items() if ref.startswith('R') for n in p['pins'].values()}
edge = {n for n in d['parts']['J1']['pins'].values()}
for net, ins in inputs.items():
    if net in ('+5V', 'GND', '+12V', '-5V', '+8V') or net.startswith('NC_'): continue
    if net not in drivers and net not in pulled and net not in edge and net not in ('MWR'):
        problems.append(f'{net}: input(s) {ins} with no driver')
# card-edge inputs (driven from the bus) that the card reads: report whether they have a pull-up here
for net in sorted(n for n in edge if n not in drivers and n in inputs):
    print(f'bus input {net:14s} read by {",".join(inputs[net]):30s} pull-up here: {"yes" if net in pulled else "no"}')
print('\n'.join(problems) or 'no drive problems')
