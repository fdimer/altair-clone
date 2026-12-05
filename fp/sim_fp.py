# Gate-level simulation of the front panel netlist (fp_parts.py) against a model of the 8080 bus at 2 MHz, the CPU
# card's data buffers (DI on when (DBIN or HLDA) and (RUN or SS) and SSW DSB/ high) and 64K of memory.
# Event-driven: CPU clock phases every 250 ns, one-shot ends, switch actions; zero-delay logic settles after each.
#   python3 sim_fp.py        runs the scenarios and prints PASS/FAIL for each check
import heapq, re, sys, collections
from fp_parts import PARTS, INV

def val(s):
    m = re.match(r'([\d.]+)\s*([kMunp]?)', s); v = float(m.group(1))
    return v * {'': 1, 'k': 1e3, 'M': 1e6, 'u': 1e-6, 'n': 1e-9, 'p': 1e-12}[m.group(2)]

# ------------------------------------------------------------------ build the gate list from the netlist
GATES = []        # (kind, inputs, output)   kind: inv, oc, nand, nor, buf
FFS, OSS, SWITCHES = [], [], {}
PULLUP = set()
for ref, (sym, value, fp, pins) in PARTS.items():
    p = lambda n: pins.get(str(n))
    if sym in ('7404', '74LS04'):
        for i, o in INV: GATES.append(('inv', [p(i)], p(o)))
    elif sym == '7405':
        for i, o in INV: GATES.append(('oc', [p(i)], p(o)))
    elif sym == '7400':
        for ins, o in [((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11)]: GATES.append(('nand', [p(x) for x in ins], p(o)))
    elif sym == '7402':
        for ins, o in [((2, 3), 1), ((5, 6), 4), ((8, 9), 10), ((11, 12), 13)]: GATES.append(('nor', [p(x) for x in ins], p(o)))
    elif sym == '7410':
        for ins, o in [((1, 2, 13), 12), ((3, 4, 5), 6), ((9, 10, 11), 8)]: GATES.append(('nand', [p(x) for x in ins], p(o)))
    elif sym == '7430':
        GATES.append(('nand', [p(x) for x in (1, 2, 3, 4, 5, 6, 11, 12)], p(8)))
    elif sym == '74367':
        for i, o in [(2, 3), (4, 5), (6, 7), (10, 9), (12, 11), (14, 13)]: GATES.append(('buf', [p(i)], p(o)))
    elif sym == '7473':
        for ck, clr, j, k, q, qn in [(1, 2, 14, 3, 12, 13), (5, 6, 7, 10, 9, 8)]:
            FFS.append(dict(ck=p(ck), clr=p(clr), j=p(j), k=p(k), q=p(q), qn=p(qn), state=0, name=f'{ref}'))
    elif sym == '74123':
        for a, b, q, qn, cx in [(1, 2, 13, 4, 1), (9, 10, 5, 12, 2)]:
            r = [v for rr, (s2, vv, f2, pp) in PARTS.items() if s2 == 'R' and pp['1'] == f'{ref}_RC{cx}' for v in [val(vv)]][0]
            c = [v for rr, (s2, vv, f2, pp) in PARTS.items() if s2 == 'C' and pp['1'] == f'{ref}_C{cx}' for v in [val(vv)]][0]
            tw = 0.28 * r * c * (1 + 700 / r) + (40e-9 if c < 1e-9 else 0)
            OSS.append(dict(a=p(a), b=p(b), q=p(q), qn=p(qn), tw=tw, until=-1, name=f'{ref}.{cx} ({value})'))
    elif sym == 'TOG':
        SWITCHES[ref] = (pins['1'], pins['2'], pins['3'])
    elif sym == 'R' and '+5V' in pins.values():
        PULLUP.update(n for n in pins.values() if n != '+5V')
print('one-shot widths:', ', '.join(f"{o['name'].split(' ')[0]} {o['tw'] * 1e6:.3g} us" for o in OSS))

# ------------------------------------------------------------------ simulation state
class Sim:
    def __init__(s):
        s.t = 0.0; s.ev = []; s.seq = 0
        s.ext = {}                  # nets driven from outside the panel (the bus): value
        s.cpu_cd = None             # byte the 8080 drives on its data pins, or None
        s.sw = {}                   # switch -> 'up' / 'down' / None
        s.pulses = {}               # contact net -> time its RC pulse ends (stopped-only switches)
        s.v = collections.defaultdict(lambda: 1)
        s.mem = bytearray(65536); s.log = []; s.errors = []; s.mwrites = []
        s.prev = {}
        for n in ('+5V',): s.ext[n] = 1
        s.ext['GND'] = 0
    def at(s, dt, fn): s.seq += 1; heapq.heappush(s.ev, (s.t + dt, s.seq, fn))

    # ---- net resolution: groups joined by closed switches, wired-AND of drivers, TTL inputs float high
    def groups(s):
        parent = {}
        def f(x):
            while parent.get(x, x) != x: x = parent[x]
            return x
        def u(a, b): parent[f(a)] = f(b)
        for ref, (p1, p2, p3) in SWITCHES.items():
            pos = s.sw.get(ref)
            if pos == 'down': u(p1, p2)
            elif pos == 'up': u(p3, p2)
        return f
    def settle(s):
        f = s.groups()
        for it in range(60):
            pending = []
            drv = collections.defaultdict(list)
            for n, v in s.ext.items(): drv[f(n)].append(('ext', v))
            if s.cpu_cd is not None:
                for k in range(8): drv[f(f'CD{k}')].append(('cpu', (s.cpu_cd >> k) & 1))
            if s.di_en():
                for k in range(8): drv[f(f'CD{k}')].append(('di', (s.di_bus >> k) & 1))
            drv[f('PHI2_SW')].append(('r23', s.v['PHI2']))
            for n, end in s.pulses.items():
                if s.t < end: drv[f(n)].append(('rc', 0))
            for kind, ins, out in s.gates_out():
                drv[f(out)].append((kind, ins))
            new = {}
            nets = set(s.v) | set(f(n) for n in drv)
            for g in set(f(n) for n in list(s.v)) | set(drv):
                ds = drv.get(g, [])
                tot = [v for k, v in ds if k != 'oc']
                oc = [v for k, v in ds if k == 'oc']
                if len(set(tot)) > 1 and not g.startswith(('+', 'GND')):
                    who = sorted(set(k for k, v in ds if k != 'oc'))
                    if 'rc' not in who and not ('r23' in who and len(who) == 2 and 'ext' not in who): pending.append(f'conflict on {g}: {who}')
                if any(o == 0 for o in oc) and any(k in ('di', 'cpu') for k, v in ds):
                    pending.append(f'panel jam fights {[k for k, v in ds if k in ("di", "cpu")]} on {g}')
                val = min(tot) if tot else 1
                if any(o == 0 for o in oc): val = 0
                new[g] = val
            changed = False
            allnets = set(s.v) | set(PARTS_NETS)
            for n in allnets:
                nv = new.get(f(n), 1)
                if s.v[n] != nv: s.v[n] = nv; changed = True
            # edge-triggered parts
            for ff in FFS:
                if s.v[ff['clr']] == 0: ff['state'] = 0
                elif s.prev.get(ff['ck'], 1) == 1 and s.v[ff['ck']] == 0:
                    j, k = s.v[ff['j']], s.v[ff['k']]
                    ff['state'] = (1 - ff['state']) if j and k else (1 if j else 0 if k else ff['state'])
                    changed = True
            for o in OSS:
                a0, b0 = s.prev.get(o['a'], 1), s.prev.get(o['b'], 1)
                a1, b1 = s.v[o['a']], s.v[o['b']]
                if (a0 == 1 and a1 == 0 and b1 == 1) or (b0 == 0 and b1 == 1 and a1 == 0):
                    o['until'] = s.t + o['tw']; s.at(o['tw'] + 1e-12, lambda: None); changed = True
                    s.log.append((s.t, 'trig ' + o['name']))
            for n in allnets: s.prev[n] = s.v[n]
            if not changed:
                for m in pending: s.err(m)     # only what is still there once the logic has settled
                return
        s.err('logic does not settle')
    def gates_out(s):
        out = []
        for kind, ins, o in GATES:
            x = [s.v[i] for i in ins]
            if kind == 'inv': out.append(('g', 1 - x[0], o))
            elif kind == 'buf': out.append(('g', x[0], o))
            elif kind == 'nand': out.append(('g', 0 if all(x) else 1, o))
            elif kind == 'nor': out.append(('g', 0 if any(x) else 1, o))
            elif kind == 'oc': out.append(('oc', 0 if x[0] else 1, o))
        for ff in FFS: out += [('g', ff['state'], ff['q']), ('g', 1 - ff['state'], ff['qn'])]
        for o in OSS:
            on = 1 if s.t < o['until'] else 0
            out += [('g', on, o['q']), ('g', 1 - on, o['qn'])]
        return [(('oc' if k == 'oc' else 'g'), v, n) for k, v, n in out]
    def err(s, m):
        if m not in s.errors: s.errors.append(m); print(f'  !! {s.t * 1e6:9.3f} us: {m}')
    # CPU card's DI buffers onto the 8080's data pins
    di_bus = 0xFF; hlda = 0
    def di_en(s):
        return (s.ext.get('PDBIN', 0) or s.hlda) and (s.v['RUN'] or s.v['SS']) and s.v['~{SSW_DSB}']

    cpu = None
    def run_until(s, t_end):
        while True:
            c = s.cpu
            if c and c.sleeping and (s.v['PRDY'] or s.sw.get('SW17') is not None):
                c.sleeping = False; s.at(250e-9, c.tick)
            if not (s.ev and s.ev[0][0] <= t_end): break
            t, _, fn = heapq.heappop(s.ev); s.t = t; fn(); s.settle()
        s.t = t_end; s.settle()

PARTS_NETS = sorted({n for r, (sy, v, f, p) in PARTS.items() for n in p.values()})
gates_fix = []
for kind, ins, o in GATES: pass

# ------------------------------------------------------------------ the 8080 model
STATUS = dict(fetch=0xA2, read=0x82, write=0x00, inp=0x42, out=0x10)
class CPU:
    def __init__(s, sim):
        s.sim = sim; s.pc = 0; s.a = 0; s.cycles = []; s.halted = False
        s.gen = None; s.phase = 0; s.sleeping = False; sim.cpu = s
    def program(s):
        """yields machine cycles (kind, address, data out) and receives the byte read"""
        while True:
            op = yield ('fetch', s.pc, None); s.pc = (s.pc + 1) & 0xFFFF
            if op == 0x00: continue
            if op == 0xC3:
                lo = yield ('read', s.pc, None); hi = yield ('read', s.pc + 1, None); s.pc = lo | hi << 8
            elif op == 0x3E: s.a = yield ('read', s.pc, None); s.pc += 1
            elif op == 0x3C: s.a = (s.a + 1) & 0xFF
            elif op in (0x32, 0x3A):
                lo = yield ('read', s.pc, None); hi = yield ('read', s.pc + 1, None); s.pc += 2
                if op == 0x32: yield ('write', lo | hi << 8, s.a)
                else: s.a = yield ('read', lo | hi << 8, None)
            elif op == 0xDB: p = yield ('read', s.pc, None); s.pc += 1; s.a = yield ('inp', p | p << 8, None)
            elif op == 0xD3: p = yield ('read', s.pc, None); s.pc += 1; yield ('out', p | p << 8, s.a)
            else: raise RuntimeError(f'opcode {op:02x} not modelled; last cycles {s.cycles[-8:]}')
    def start(s):
        s.gen = s.program(); s.cur = next(s.gen); s.tstate = 'T1'; s.half = 0
        s.sim.at(250e-9, s.tick)
    def tick(s):
        sim = s.sim; kind, addr, dout = s.cur
        s.half ^= 1
        sim.ext['PHI2'] = s.half         # second half of each T state is PHI2
        A = addr & 0xFFFF
        for k in range(16): sim.ext[f'A{k}'] = (A >> k) & 1
        st = STATUS[kind]
        if s.tstate == 'T1':
            sim.ext['PSYNC'] = 1; sim.cpu_cd = st
            if s.half == 1:    # status latched on the CPU card at the end of SYNC
                for name, bit in (('SM1', 5), ('SINP', 6), ('SOUT', 4), ('SMEMR', 7)): sim.ext[name] = (st >> bit) & 1
                sim.ext['SINP_D'] = sim.ext['SINP']; sim.ext['SOUT_D'] = sim.ext['SOUT']; sim.ext['~{SWO}'] = (st >> 1) & 1
                sim.ext['SINTA'] = 0; sim.ext['SSTACK'] = 0; sim.ext['SHLTA'] = 0
        else:
            sim.ext['PSYNC'] = 0
        reading = kind in ('fetch', 'read', 'inp')
        if s.tstate in ('T2', 'TW', 'T3'):
            sim.cpu_cd = None if reading else dout
            sim.ext['PDBIN'] = 1 if reading else 0
            sim.ext['~{PWR}'] = 0 if (not reading and s.tstate == 'T3') else 1
            sim.di_bus = (sim.mem[A] if kind in ('fetch', 'read') else 0xFF) if reading else 0xFF
        elif s.tstate in ('T1', 'T4'):
            sim.ext['PDBIN'] = 0; sim.ext['~{PWR}'] = 1
        sim.ext['DO5'] = ((sim.cpu_cd if sim.cpu_cd is not None else s.cd_now()) >> 5) & 1
        sim.ext['PWAIT'] = 1 if s.tstate == 'TW' else 0
        s.sim.settle()
        if s.half == 1:       # end of the T state: advance
            if s.tstate == 'T1': s.tstate = 'T2'
            elif s.tstate in ('T2', 'TW'):
                s.tstate = 'T3' if sim.v['PRDY'] else 'TW'
                if s.tstate == 'TW' and (not s.cycles or s.cycles[-1] != ('wait', kind, A)):
                    s.cycles.append(('wait', kind, A))
            elif s.tstate == 'T3':
                if not reading: sim.ext['~{PWR}'] = 1; sim.settle()     # WR/ ends while address and data still hold
                data = s.cd_now() if reading else None
                s.cycles.append((kind, A, data if reading else dout))
                if kind == 'fetch': s.tstate = 'T4'; s._fetched = data
                else: s.next(data)
            elif s.tstate == 'T4': s.next(s._fetched)
        if s.tstate == 'TW' and s.half == 1 and not sim.v['PRDY'] and sim.sw.get('SW17') is None:
            s.sleeping = True; return          # waiting: wake when PRDY goes high (see Sim.run_until)
        sim.at(250e-9, s.tick)
    def cd_now(s):
        v = 0
        for k in range(8): v |= s.sim.v[f'CD{k}'] << k
        return v
    def next(s, data):
        s.cur = s.gen.send(data); s.tstate = 'T1'

# memory writes: the falling edge of MWRITE (end of the pulse) stores the DO bus (= the 8080's data pins via the CPU
# card's DO buffers, which are always on)
def watch_mwrite(sim, cpu):
    last = [0]
    def chk():
        m = sim.v['MWRITE']
        if last[0] == 1 and m == 0:
            a = sum(sim.ext.get(f'A{k}', 0) << k for k in range(16))
            sim.mem[a] = cpu.cd_now(); sim.mwrites.append((round(sim.t * 1e6, 2), a, cpu.cd_now()))
        last[0] = m
    return chk

# ------------------------------------------------------------------ switch actions
def set_sa(sim, value):
    for k in range(16): sim.sw[f'SW{k + 1}'] = 'up' if (value >> k) & 1 else 'down'
CTRL = {'STOP': ('SW17', 'up'), 'RUN': ('SW17', 'down'), 'SS': ('SW18', 'up'), 'EXM': ('SW19', 'up'), 'EXN': ('SW19', 'down'),
        'DEP': ('SW20', 'up'), 'DNX': ('SW20', 'down'), 'PROT': ('SW22', 'up'), 'UNPROT': ('SW22', 'down')}
def press(sim, name, hold=2e-3):
    ref, pos = CTRL[name]
    p1, p2, p3 = SWITCHES[ref]
    contact = p3 if pos == 'up' else p1
    sim.sw[ref] = pos
    if p2 == 'SWCOM':
        # C11 + R20: the common follows RUN_Q; a press while stopped (RUN_Q low) gives one ~100 us low pulse
        # (1k charging 0.1 uF), while running none. The switch itself is modelled open; the pulse is the effect.
        sim.sw[ref] = None
        if sim.v['RUN_Q'] == 0: sim.pulses[contact] = sim.t + 100e-6; sim.at(100e-6, lambda: None)
    sim.at(0, lambda: None)
    def release(): sim.sw[ref] = None
    sim.at(hold, release)

# ------------------------------------------------------------------ scenarios
def main():
    sim = Sim(); cpu = CPU(sim); chk = watch_mwrite(sim, cpu)
    old_settle = sim.settle
    def settle():
        old_settle(); chk()
    sim.settle = settle
    for n in ('PDBIN', 'PSYNC', 'SINP', 'SOUT', 'SINP_D', 'SOUT_D', 'SM1', 'SMEMR', 'PHI2', 'DO5'): sim.ext[n] = 0
    sim.ext['~{PWR}'] = 1; sim.ext['~{POC}'] = 0; sim.ext['~{PS}'] = 1
    for k in range(16): sim.ext[f'A{k}'] = 0
    set_sa(sim, 0)
    results = []
    def check(name, ok, detail=''):
        results.append((name, ok)); print(f'{"PASS" if ok else "FAIL"}  {name}  {detail}')
    def addr(): return sum(sim.ext.get(f'A{k}', 0) << k for k in range(16))
    def stopped_at():
        return cpu.tstate == 'TW' and cpu.cur[0], addr()
    # program at 0x0010: MVI A,42h; STA 0080h; IN 0FFh (sense switches); STA 0081h; INR A; OUT 10h; JMP 0010h
    prog = [0x3E, 0x42, 0x32, 0x80, 0x00, 0xDB, 0xFF, 0x32, 0x81, 0x00, 0x3C, 0xD3, 0x10, 0xC3, 0x10, 0x00]
    sim.settle(); sim.prev = dict(sim.v)
    for o in OSS: o['until'] = -1
    sim.ev.clear(); sim.log.clear(); sim.settle(); sim.mwrites.clear()
    sim.run_until(5e-6)
    sim.ext['~{POC}'] = 1; cpu.start(); sim.run_until(20e-6)
    check('power-on: stopped in T2 of the first fetch, address 0000', stopped_at() == ('fetch', 0), str(stopped_at()))
    check('power-on: PRDY low, RUN low', sim.v['PRDY'] == 0 and sim.v['RUN'] == 0)
    # deposit the program: EXAMINE 0010, DEPOSIT the first byte, then DEPOSIT NEXT for the rest
    set_sa(sim, 0x0010); press(sim, 'EXM'); sim.run_until(sim.t + 5e-3)
    check('EXAMINE 0010: stops at a fetch of 0010', stopped_at() == ('fetch', 0x10), str(stopped_at()))
    check('EXAMINE: counter back to 0', sim.v['Q1'] == 0 and sim.v['Q2'] == 0)
    jam_cycles = [c for c in cpu.cycles if c[0] != 'wait'][-4:]
    check('EXAMINE: the 8080 read C3 10 00 from the panel', [c[2] for c in jam_cycles[:3]] == [0xC3, 0x10, 0x00], str(jam_cycles))
    set_sa(sim, prog[0]); press(sim, 'DEP'); sim.run_until(sim.t + 3e-3)
    check('DEPOSIT 3E at 0010', sim.mem[0x10] == 0x3E and addr() == 0x10, f'mem={sim.mem[0x10]:02x} addr={addr():04x}')
    for i, b in enumerate(prog[1:], 1):
        set_sa(sim, b); press(sim, 'DNX'); sim.run_until(sim.t + 4e-3)
    check('DEPOSIT NEXT x15: program in memory', bytes(sim.mem[0x10:0x10 + len(prog)]) == bytes(prog),
          sim.mem[0x10:0x10 + len(prog)].hex())
    check('DEPOSIT NEXT: address now 001F', addr() == 0x10 + len(prog) - 1, f'{addr():04x}')
    n_writes = len(sim.mwrites); print('   writes:', sim.mwrites[:3])
    check('MWRITE pulsed once per deposit', n_writes == len(prog), str(n_writes))
    # examine next steps the address without writing
    press(sim, 'EXN'); sim.run_until(sim.t + 3e-3)
    check('EXAMINE NEXT: address 0020, no write', addr() == 0x20 and len(sim.mwrites) == n_writes, f'{addr():04x}')
    # run the program with the sense switches at 5A
    set_sa(sim, 0x0010); press(sim, 'EXM'); sim.run_until(sim.t + 3e-3)
    set_sa(sim, 0x5A00)
    sim.sw['SW17'] = 'down'; sim.run_until(sim.t + 2e-6); sim.sw['SW17'] = None    # RUN
    check('RUN: RUN high, PRDY high', sim.v['RUN'] == 1 and sim.v['PRDY'] == 1)
    w0 = len(sim.mwrites); sim.run_until(sim.t + 150e-6)
    check('program ran: STA 0080 stored 42', sim.mem[0x80] == 0x42, f'{sim.mem[0x80]:02x}')
    check('IN 377 read the sense switches (5A) and stored it', sim.mem[0x81] == 0x5A, f'{sim.mem[0x81]:02x}')
    outs = [w for w in sim.mwrites[w0:] if w[1] not in (0x80, 0x81)]
    check('no MWRITE for the OUT instruction or reads', not outs, str(outs[:3]))
    press(sim, 'EXM'); sim.run_until(sim.t + 3e-3)
    check('switches ignored while running (EXAMINE did nothing)', sim.v['Q1'] == 0 and sim.v['Q2'] == 0 and sim.v['RUN'] == 1)
    sim.sw['SW17'] = 'up'; sim.run_until(sim.t + 10e-6); sim.sw['SW17'] = None       # STOP
    sim.run_until(sim.t + 10e-6)
    check('STOP: stopped in T2 of an instruction fetch', stopped_at()[0] == 'fetch', str(stopped_at()))
    check('STOP: RUN low', sim.v['RUN'] == 0)
    # single step: one machine cycle per press
    before = len([c for c in cpu.cycles if c[0] != 'wait'])
    press(sim, 'SS'); sim.run_until(sim.t + 3e-3)
    after = [c for c in cpu.cycles if c[0] != 'wait']
    check('SINGLE STEP: exactly one machine cycle', len(after) - before == 1, str(after[before:]))
    check('SINGLE STEP: SS low again, stopped', sim.v['SS'] == 0 and cpu.tstate == 'TW')
    press(sim, 'SS'); sim.run_until(sim.t + 3e-3)
    after2 = [c for c in cpu.cycles if c[0] != 'wait']
    check('SINGLE STEP again: one more cycle', len(after2) - len(after) == 1, str(after2[len(after):]))
    # protect lines
    press(sim, 'PROT', 1e-3); sim.run_until(sim.t + 0.5e-3)
    check('PROTECT drives PROT high while held', sim.v['PROT'] == 1 and sim.v['UNPROT'] == 0)
    sim.run_until(sim.t + 1e-3)
    check('PROT low after release', sim.v['PROT'] == 0)
    print(f"\n{sum(ok for _, ok in results)}/{len(results)} checks passed; {len(sim.errors)} bus conflicts or logic errors")
    return 0 if all(ok for _, ok in results) and not sim.errors else 1

if __name__ == '__main__':
    sys.exit(main())
