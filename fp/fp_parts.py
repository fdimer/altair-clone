# The front panel's parts and nets (Display/Control board after MITS 880-104/105/106), shared by make_fp.py (schematic)
# and sim_fp.py (gate-level simulation). Every connection is a net name on a pin.
#
# The 880-106 scan is legible chip by chip but several long wires can't be followed with certainty, so the control
# logic below is rebuilt from what is legible (chips, timing parts, switch wiring, the PRDY gate, the 7405 jam groups,
# the 2-bit examine counter) and the MITS Theory of Operation, and then proved by sim_fp.py. Gate and pin assignments
# are this board's own.
PARTS = {}
FPN = dict(DIP14='Package_DIP:DIP-14_W7.62mm', DIP16='Package_DIP:DIP-16_W7.62mm', DIP28='Package_DIP:DIP-28_W7.62mm',
           TO220='Package_TO_SOT_THT:TO-220-3_Vertical', R='Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal',
           C='Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm', CP='Capacitor_THT:CP_Radial_D6.3mm_P2.50mm',
           XTAL='Crystal:Crystal_HC49-4H_Vertical', LED='LED_THT:LED_D5.0mm', TOG='altair:Toggle_Mini_3P_P4.7mm',
           IDC10='Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical', IDC40='Connector_IDC:IDC-Header_2x20_P2.54mm_Vertical',
           IDC50='Connector_IDC:IDC-Header_2x25_P2.54mm_Vertical', H1x8='Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical',
           H1x6='Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical', H2x3='Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical')
def part(ref, sym, value, fp, nets): PARTS[ref] = (sym, value, FPN[fp], {str(k): v for k, v in nets.items()})
V5 = {7: 'GND', 14: '+5V'}
INV = [(1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12)]            # 7404/7405 gates: input, output
def hex_inv(ref, sym, value, pairs):
    nets = dict(V5)
    for (i, o), (a, y) in zip(INV, pairs): nets[i] = a; nets[o] = y
    for i, o in INV[len(pairs):]: nets[i] = 'GND'; nets[o] = f'NC_{ref}_{o}'
    part(ref, sym, value, 'DIP14', nets)

# ------------------------------------------------------------------ cables
# Cable A (50-way, J1): the display signals, a ground after every three. Cable B (40-way, J2): the control signals,
# each beside a ground, and +5 V for the logic and the VFD (regulated on the tap card). The bus tap card (../tap) has the same pinout.
CABLE_A = ['A0', 'A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A7', 'A8', 'A9', 'A10', 'A11', 'A12', 'A13', 'A14', 'A15',
           'DI0', 'DI1', 'DI2', 'DI3', 'DI4', 'DI5', 'DI6', 'DI7',
           'SINTA', '~{SWO}', 'SSTACK', 'SHLTA', 'SOUT_D', 'SM1', 'SINP_D', 'SMEMR', 'PINTE', '~{PS}', 'PWAIT', 'PHLDA']
CABLE_B = ['~{PWR}', 'SOUT', 'DO5', 'PHI2', 'PSYNC', '~{POC}', 'SINP', 'PDBIN',
           'MWRITE', 'RUN', 'PRDY', 'SS', '~{SSW_DSB}', 'PROT', 'UNPROT', '~{PRESET}', '~{EXT_CLR}']
def cable_a_pins():
    pins, k = {}, 0
    for n in range(1, 51):
        if n % 4 == 0 or n > 48: pins[n] = 'GND'
        else: pins[n] = CABLE_A[k]; k += 1
    assert k == len(CABLE_A); return pins
def cable_b_pins():
    pins = {}
    for k, s in enumerate(CABLE_B): pins[2 * k + 1] = s; pins[2 * k + 2] = 'GND'
    for n in (35, 36, 37, 38): pins[n] = '+5V'
    for n in (39, 40): pins[n] = '+5V_VFD'
    return pins
# bus pin of each cable signal (the tap card uses this); SOUT_D/SINP_D are second copies of SOUT/SINP for the LEDs
BUSPIN = {'A0': 79, 'A1': 80, 'A2': 81, 'A3': 31, 'A4': 30, 'A5': 29, 'A6': 82, 'A7': 83, 'A8': 84, 'A9': 34, 'A10': 37,
          'A11': 87, 'A12': 33, 'A13': 85, 'A14': 86, 'A15': 32, 'DI0': 95, 'DI1': 94, 'DI2': 41, 'DI3': 42, 'DI4': 91,
          'DI5': 92, 'DI6': 93, 'DI7': 43, 'SINTA': 96, '~{SWO}': 97, 'SSTACK': 98, 'SHLTA': 48, 'SOUT_D': 45, 'SM1': 44,
          'SINP_D': 46, 'SMEMR': 47, 'PINTE': 28, '~{PS}': 69, 'PWAIT': 27, 'PHLDA': 26, '~{PWR}': 77, 'SOUT': 45, 'DO5': 39,
          'PHI2': 24, 'PSYNC': 76, '~{POC}': 99, 'SINP': 46, 'PDBIN': 78, 'MWRITE': 68, 'RUN': 71, 'PRDY': 72, 'SS': 21,
          '~{SSW_DSB}': 53, 'PROT': 70, 'UNPROT': 20, '~{PRESET}': 75, '~{EXT_CLR}': 54}
part('J1', 'IDC50', 'Cable A: display signals (to bus tap J2)', 'IDC50', cable_a_pins())
part('J2', 'IDC40', 'Cable B: control signals, +5 V (to bus tap J3)', 'IDC40', cable_b_pins())
part('J3', 'IDC10', "To CPU card J2: the 8080's own D0-D7", 'IDC10', {**{k + 1: f'CD{k}' for k in range(8)}, 9: 'GND', 10: 'GND'})

# ------------------------------------------------------------------ switches (paddle toggles, PCB-mounted)
# Pin 1 top, 2 common, 3 bottom. Lever UP closes 2-3, DOWN closes 2-1 (check one with a meter; turning the switch
# round swaps them). Address/data switches: UP = 1 (open), DOWN = 0 (2-1 closed: the 7405 pulls the data line low).
for k in range(16):
    part(f'SW{k + 1}', 'TOG', f'SA{k}: ON-ON (UP = 1)', 'TOG', {1: f'CD{k % 8}', 2: f'JAM_SA{k}', 3: f'NC_SA{k}'})
# control switches: (ON)-OFF-(ON) momentary. UP closes pin 3, DOWN pin 1 (as above).
CTRL = [('SW17', 'STOP / RUN', 'PHI2_SW', '~{STOP_SW}', '~{RUN_SW}'),
        ('SW18', 'SINGLE STEP (either way)', 'SWCOM', '~{SS_SW}', '~{SS_SW}'),
        ('SW19', 'EXAMINE / EXAMINE NEXT', 'SWCOM', '~{EXM_SW}', '~{EXN_SW}'),
        ('SW20', 'DEPOSIT / DEPOSIT NEXT', 'SWCOM', '~{DEP_SW}', '~{DNX_SW}'),
        ('SW21', 'RESET / CLR', 'GND', '~{PRESET}', '~{EXT_CLR}'),
        ('SW22', 'PROTECT / UNPROTECT', 'GND', '~{PROT_SW}', '~{UNP_SW}'),
        ('SW23', 'AUX (to the microcontroller)', 'GND', '~{AUX_UP}', '~{AUX_DN}')]
for ref, name, com, up, dn in CTRL:
    part(ref, 'TOG', f'{name}: (ON)-OFF-(ON)', 'TOG', {1: dn, 2: com, 3: up})
# contact pull-ups (MITS R1, R2, R13-R19, R22) and the RUN/STOP common's 100 ohm from PHI2 (R23)
# R1/R2 2.2k (1k on 880-106): a held RUN or STOP contact then sits at about 0.5 V against PHI2's 100 ohm, inside TTL low
part('R1', 'R', '2.2k', 'R', {1: '~{RUN_SW}', 2: '+5V'})
part('R2', 'R', '2.2k', 'R', {1: '~{STOP_SW}', 2: '+5V'})
for ref, net in [('R13', '~{PROT_SW}'), ('R14', '~{UNP_SW}'), ('R15', '~{SS_SW}'),
                 ('R16', '~{EXM_SW}'), ('R17', '~{EXN_SW}'), ('R18', '~{DEP_SW}'), ('R19', '~{DNX_SW}'), ('R22', '~{EXT_CLR}')]:
    part(ref, 'R', '1k', 'R', {1: net, 2: '+5V'})
part('R23', 'R', '100', 'R', {1: 'PHI2', 2: 'PHI2_SW'})
# R20 / C11: the stopped-only switches' common follows RUN through 270k; the 0.1 uF turns each press (while stopped)
# into one short low pulse on the contact, and none while running
part('R20', 'R', '270k', 'R', {1: 'RUN_Q', 2: 'SWCOM'})
part('C11', 'C', '0.1uF', 'C', {1: 'RUN_Q', 2: 'SWCOM'})

# ------------------------------------------------------------------ 7405 jam drivers (open collector) onto the 8080's D0-D7
# A, B: SA0-SA7 (address low byte for EXAMINE; data for DEPOSIT). B, C: SA8-SA15 (high byte; the sense switches).
# C, D: JMP (303 octal: pulls D2-D5 low). D, E: NOP (00: all low). E: the open-collector bus drivers PRDY, SSW DSB/.
hex_inv('U1', '7405', '7405 (IC A)', [('E_LO', 'JAM_SA0'), ('E_LO', 'JAM_SA1'), ('E_LO', 'JAM_SA2'), ('E_LO', 'JAM_SA3'),
                                     ('E_LO', 'JAM_SA4'), ('E_LO', 'JAM_SA5')])
hex_inv('U2', '7405', '7405 (IC B)', [('E_LO', 'JAM_SA6'), ('E_LO', 'JAM_SA7'), ('E_HI', 'JAM_SA8'), ('E_HI', 'JAM_SA9'),
                                     ('E_HI', 'JAM_SA10'), ('E_HI', 'JAM_SA11')])
hex_inv('U3', '7405', '7405 (IC C)', [('E_HI', 'JAM_SA12'), ('E_HI', 'JAM_SA13'), ('E_HI', 'JAM_SA14'), ('E_HI', 'JAM_SA15'),
                                     ('E_JMP', 'CD2'), ('E_JMP', 'CD3')])
hex_inv('U4', '7405', '7405 (IC D)', [('E_JMP', 'CD4'), ('E_JMP', 'CD5'), ('NOP_EN', 'CD0'), ('NOP_EN', 'CD1'),
                                     ('NOP_EN', 'CD2'), ('NOP_EN', 'CD3')])
hex_inv('U5', '7405', '7405 (IC E)', [('NOP_EN', 'CD4'), ('NOP_EN', 'CD5'), ('NOP_EN', 'CD6'), ('NOP_EN', 'CD7'),
                                     ('~{PRDY_I}', 'PRDY'), ('SENSE', '~{SSW_DSB}')])
# X (8T97 -> 74LS367): the totem-pole bus outputs
part('U6', '74367', '74LS367 (IC X)', 'DIP16', {8: 'GND', 16: '+5V', 1: 'GND', 15: 'GND',
     2: 'MWRITE_I', 3: 'MWRITE', 4: 'SS_Q', 5: 'SS', 6: 'PROT_P', 7: 'PROT', 10: 'UNPROT_P', 9: 'UNPROT',
     12: 'RUN_Q', 11: 'RUN', 14: 'GND', 13: 'NC_X13'})

# ------------------------------------------------------------------ control logic
# 74LS10: 1A 1, 1B 2, 1C 13 -> 1Y 12; 2A 3, 2B 4, 2C 5 -> 2Y 6; 3A 9, 3B 10, 3C 11 -> 3Y 8
def nand3(ref, value, gates):
    pins = [((1, 2, 13), 12), ((3, 4, 5), 6), ((9, 10, 11), 8)]
    nets = dict(V5)
    for (ins, o), (a, y) in zip(pins, gates):
        for p, n in zip(ins, a): nets[p] = n
        nets[o] = y
    for ins, o in pins[len(gates):]:
        for p in ins: nets[p] = 'GND'
        nets[o] = f'NC_{ref}_{o}'
    part(ref, '7410', value, 'DIP14', nets)
def nand2(ref, value, gates, sym='7400'):
    pins = [((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11)] if sym == '7400' else [((2, 3), 1), ((5, 6), 4), ((8, 9), 10), ((11, 12), 13)]
    nets = dict(V5)
    for (ins, o), (a, y) in zip(pins, gates):
        for p, n in zip(ins, a): nets[p] = n
        nets[o] = y
    for ins, o in pins[len(gates):]:
        for p in ins: nets[p] = 'GND'
        nets[o] = f'NC_{ref}_{o}'
    part(ref, sym, value, 'DIP14', nets)
# RUN/STOP: STOP sets the flip-flop only in T1 of an instruction fetch (PSYNC and DO5 = M1 status), so the 8080 stops
# with PRDY low in T2 of a fetch. The switch common is PHI2 (through R23): a held contact follows the clock.
nand3('U7', '74LS10 (IC S)', [(('DO5', 'STOP_P', 'PSYNC_B'), '~{SET_STOP}'),
                              (('~{SET_STOP}', 'RUN_Q', '~{POC}'), 'STOP_Q'),       # POC/ stops the machine at power-on
                              (('~{EXN_SW}', '~{F_1Q}', '+5V'), 'EXN_TRIG')])        # EXAMINE NEXT, or the first half of DEPOSIT NEXT
nand2('U11', '74LS00 (IC H)', [(('~{RUN_SW}', 'STOP_Q'), 'RUN_Q'),                   # RUN/STOP flip-flop
                               (('~{SET_SS}', '~{SS_Q}'), 'SS_Q'),                   # SGL STP flip-flop
                               (('~{SET_EXN}', '~{EXN_Q}'), 'EXN_Q'),                # EXM NXT flip-flop
                               (('~{Q1}', '~{Q2}'), 'EXM')])                         # examine counter not at 0
nand3('U9', '74LS10 (new)', [(('~{PSYNC}', 'SS_Q', '~{POC}'), '~{SS_Q}'),            # PSYNC of the next cycle ends a step
                             (('~{PSYNC}', 'EXN_Q', '~{POC}'), '~{EXN_Q}'),          # ... and EXAMINE NEXT's NOP
                             (('SINP', 'SSW_ADDR', 'PDBIN'), '~{SENSE_RD}')])        # IN 377: the sense switches
# examine counter decode (T): count 1 = JMP, 2 = SA0-7, 3 = SA8-15, each while DBIN
nand3('U8', '74LS10 (IC T)', [(('Q1', '~{Q2}', 'PDBIN'), '~{CNT1_RD}'),
                              (('~{Q1}', 'Q2', 'PDBIN'), '~{CNT2_RD}'),
                              (('Q1', 'Q2', 'PDBIN'), '~{CNT3_RD}')])
nand3('U10', '74LS10 (new)', [(('~{CNT2_RD}', '~{G_1Q}', '+5V'), 'E_LO')])         # SA0-7 for count 2 or DEPOSIT's window
nand2('U12', '74LS00 (IC U)', [(('PSYNC_B', 'EXM'), '~{CK_SYNC}'),                  # each PSYNC while examining clocks J
                               (('EXN_Q', 'PDBIN'), '~{NOP_RD}'),
                               (('~{SENSE_RD}', '~{CNT3_RD}'), 'E_HI'),             # SA8-15 for count 3 or IN 377
                               (('~{DEP_SW}', '~{F_2Q}'), 'DEP_TRIG')])             # DEPOSIT, or DEPOSIT NEXT's second half
nand2('U13', '74LS02 (IC R)', [(('~{PWR}', 'SOUT'), 'MEMW'),                        # a memory write (not an OUT)
                               (('MEMW', 'G_2Q'), '~{MWRITE_N}'),                  # ... or DEPOSIT's write pulse
                               (('CK_SYNC', 'EXM_P'), '~{CNT_CK}')], sym='7402')
hex_inv('U14', '7404', '74LS04 (IC V)', [('~{STOP_SW}', 'STOP_P'), ('~{CK_SYNC}', 'CK_SYNC'), ('~{CNT_CK}', 'CNT_CK'),
                                          ('EXM', '~{EXM}'), ('~{MWRITE_N}', 'MWRITE_I'), ('~{CNT1_RD}', 'E_JMP')])
hex_inv('U15', '7404', '74LS04 (IC W)', [('~{NOP_RD}', 'NOP_EN'), ('PRDY_I', '~{PRDY_I}'), ('~{SENSE_RD}', 'SENSE'),
                                          ('~{SSW_A}', 'SSW_ADDR'), ('~{PROT_SW}', 'PROT_P'), ('~{UNP_SW}', 'UNPROT_P')])
hex_inv('U16', '7404', '74LS04 (IC Z)', [('PSYNC', '~{PSYNC}'), ('~{PSYNC}', 'PSYNC_B'), ('~{PS}', 'PS_I')])
part('U17', '7430', '74LS30 (IC Y)', 'DIP14', {**V5, 1: 'A8', 2: 'A9', 3: 'A10', 4: 'A11', 5: 'A12', 6: 'A13', 11: 'A14', 12: 'A15',
     8: '~{SSW_A}', 9: 'NC_Y9', 10: 'NC_Y10', 13: 'NC_Y13'})
# O: PRDY = RUN + SS + EXM + EXM NXT (Theory of Operation)
part('U18', '7430', '7430 (IC O)', 'DIP14', {**V5, 1: 'STOP_Q', 2: '~{SS_Q}', 3: '~{EXM}', 4: '~{EXN_Q}', 5: '+5V', 6: '+5V',
     11: '+5V', 12: '+5V', 8: 'PRDY_I', 9: 'NC_O9', 10: 'NC_O10', 13: 'NC_O13'})
# J (74L73 -> 74LS73): the 2-bit examine counter, falling-edge clocked, J = K = 1. Q1 clocks the second half.
part('U19', '7473', '74LS73 (IC J)', 'DIP14', {4: '+5V', 11: 'GND', 1: 'CNT_CK', 2: '~{POC}', 14: '+5V', 3: '+5V', 12: 'Q1', 13: '~{Q1}',
     5: 'Q1', 6: '~{POC}', 7: '+5V', 10: '+5V', 9: 'Q2', 8: '~{Q2}'})
# the dual one-shots (74123), as on 880-106: first half = debounce or delay, second half fires as the first ends
def oneshot(ref, value, a1, b1, out, r1, c1, r2, c2, at_start=False):
    # second half fires as the first ends (1Q into 2A), or with at_start as the first begins (1Q into 2B, 2A grounded)
    second = {10: f'{ref}_1Q', 9: 'GND'} if at_start else {10: '+5V', 9: f'{ref}_1Q'}
    nets = {16: '+5V', 8: 'GND', 1: a1, 2: b1, 3: '+5V', 11: '+5V', **second, 13: f'{ref}_1Q',
            14: f'{ref}_C1', 15: f'{ref}_RC1', 6: f'{ref}_C2', 7: f'{ref}_RC2', 4: f'NC_{ref}_4', 5: f'NC_{ref}_5', 12: f'NC_{ref}_12'}
    nets.update(out); part(ref, '74123', value, 'DIP16', nets)
    for (rr, rv, cc, cv, n) in ((r1[0], r1[1], c1[0], c1[1], 1), (r2[0], r2[1], c2[0], c2[1], 2)):
        part(rr, 'R', rv, 'R', {1: f'{ref}_RC{n}', 2: '+5V'})
        part(cc, 'C', cv, 'C', {1: f'{ref}_C{n}', 2: f'{ref}_RC{n}'})
oneshot('U20', '74LS123 (IC M) SGL STP SS', '~{SS_SW}', '+5V', {12: '~{SET_SS}'}, ('R3', '47k'), ('C1', '0.1uF'), ('R4', '20k'), ('C2', '20pF'))
oneshot('U21', '74LS123 (IC L) EXM SS', '~{EXM_SW}', '+5V', {5: 'EXM_P'}, ('R5', '47k'), ('C3', '0.1uF'), ('R6', '7.5k'), ('C4', '20pF'))
oneshot('U22', '74LS123 (IC K) EXM NXT SS', 'GND', 'EXN_TRIG', {12: '~{SET_EXN}'}, ('R7', '30k'), ('C5', '0.1uF'), ('R8', '7.5k'), ('C6', '20pF'))
# G: the first half holds SA0-7 on the data lines for 86 us; the second, started with it, is the 8.6 us write pulse,
# so the write ends well inside the data window (the 6116 takes the data as its write ends)
oneshot('U23', '74LS123 (IC G) DEP SS', 'GND', 'DEP_TRIG', {4: '~{G_1Q}', 5: 'G_2Q'}, ('R9', '30k'), ('C7', '10nF'), ('R10', '30k'), ('C8', '1nF'), at_start=True)
oneshot('U24', '74LS123 (IC F) DEP NXT SS', '~{DNX_SW}', '+5V', {4: '~{F_1Q}', 12: '~{F_2Q}'}, ('R11', '47k'), ('C9', '0.1uF'), ('R12', '7.5k'), ('C10', '20pF'))

# ------------------------------------------------------------------ the lamps (880-105), each through a 74LS04 that sinks it
LAMPS = [('INTE', 'PINTE'), ('PROT', 'PS_I'), ('MEMR', 'SMEMR'), ('INP', 'SINP_D'), ('M1', 'SM1'), ('OUT', 'SOUT_D'), ('HLTA', 'SHLTA'),
         ('STACK', 'SSTACK'), ('WO', '~{SWO}'), ('INT', 'SINTA')] + [(f'D{k}', f'DI{k}') for k in range(7, -1, -1)] + \
        [('WAIT', 'PWAIT'), ('HLDA', 'PHLDA')] + [(f'A{k}', f'A{k}') for k in range(15, -1, -1)]
LED_INV = {}
for i, (name, sig) in enumerate(LAMPS):
    u = f'U{25 + i // 6}'; LED_INV.setdefault(u, []).append((sig, f'LK_{name}'))
    part(f'D{i + 1}', 'LED', f'LED {name}', 'LED', {1: f'LK_{name}', 2: f'LA_{name}'})     # 1 = cathode
    part(f'R{30 + i}', 'R', '1k', 'R', {1: f'LA_{name}', 2: '+5V'})
for i, (u, pairs) in enumerate(LED_INV.items()):
    hex_inv(u, '7404', f'74LS04 (lamp driver {i + 1})', pairs)

# ------------------------------------------------------------------ the microcontroller: hex on a VFD, rail monitor
# Five 74LS165s (TTL inputs; 74HCT165 also fits, not 74HC165) snapshot A0-A15, DI0-DI7, the status byte and the panel
# state; the ATmega reads them over SPI (MISO through R70, so the ISP programmer can still drive it).
SR = [('U31', [f'A{k}' for k in range(8)]), ('U32', [f'A{k}' for k in range(8, 16)]), ('U33', [f'DI{k}' for k in range(8)]),
      ('U34', ['SINTA', '~{SWO}', 'SSTACK', 'SHLTA', 'SOUT_D', 'SM1', 'SINP_D', 'SMEMR']),
      ('U35', ['PINTE', '~{PS}', 'PWAIT', 'PHLDA', 'RUN_Q', 'SS_Q', 'EXM', 'EXN_Q'])]
for i, (ref, ins) in enumerate(SR):
    nets = {16: '+5V', 8: 'GND', 1: 'SR_LOAD', 2: 'SCK', 15: 'GND', 7: f'NC_{ref}_7', 9: f'SRQ{i}',
            10: (f'SRQ{i + 1}' if i + 1 < len(SR) else 'GND')}
    for p, s in zip((11, 12, 13, 14, 3, 4, 5, 6), ins): nets[p] = s
    part(ref, '74165', '74LS165 (or 74HCT165)', 'DIP16', nets)
part('R70', 'R', '1k', 'R', {1: 'SRQ0', 2: 'MISO'})
part('U36', 'ATMEGA328', 'ATmega328P-PU', 'DIP28', {1: '~{MRESET}', 2: 'RXD', 3: 'TXD', 4: '~{AUX_UP}', 5: '~{AUX_DN}', 6: 'NC_M6',
     7: '+5V', 8: 'GND', 9: 'XTAL1', 10: 'XTAL2', 11: 'NC_M11', 12: 'VFD_BUSY', 13: 'VFD_EN', 14: 'VFD_RST', 15: 'SR_LOAD',
     16: 'VFD_CS', 17: 'MOSI', 18: 'MISO', 19: 'SCK', 20: '+5V', 21: 'AREF', 22: 'GND', 23: 'ADC_8V', 24: 'ADC_12V', 25: 'ADC_N12V',
     26: 'NC_M26', 27: 'SDA', 28: 'SCL'})
part('Y1', 'XTAL', '16 MHz', 'XTAL', {1: 'XTAL1', 2: 'XTAL2'})
part('C12', 'C', '22pF', 'C', {1: 'XTAL1', 2: 'GND'})
part('C13', 'C', '22pF', 'C', {1: 'XTAL2', 2: 'GND'})
part('C14', 'C', '0.1uF', 'C', {1: 'AREF', 2: 'GND'})
part('R71', 'R', '10k', 'R', {1: '~{MRESET}', 2: '+5V'})
part('C15', 'C', '0.1uF', 'C', {1: 'FTDI_DTR', 2: '~{MRESET}'})
part('J4', 'H2x3', 'ISP (AVR 6-pin)', 'H2x3', {1: 'MISO', 2: '+5V', 3: 'SCK', 4: 'MOSI', 5: '~{MRESET}', 6: 'GND'})
part('J5', 'H1x6', 'Serial (FTDI 5 V cable): GND CTS VCC TX RX DTR', 'H1x6', {1: 'GND', 2: 'GND', 3: 'NC_J5_3', 4: 'RXD', 5: 'TXD', 6: 'FTDI_DTR'})
part('J6', 'H1x8', 'VFD module: GND +5V DIN CLK CS RST EN BUSY', 'H1x8', {1: 'GND', 2: '+5V_VFD', 3: 'MOSI', 4: 'SCK', 5: 'VFD_CS',
     6: 'VFD_RST', 7: 'VFD_EN', 8: 'VFD_BUSY'})
part('R72', 'R', '10k', 'R', {1: 'VFD_CS', 2: '+5V'})
part('R73', 'R', '10k', 'R', {1: '~{AUX_UP}', 2: '+5V'})
part('R74', 'R', '10k', 'R', {1: '~{AUX_DN}', 2: '+5V'})
# rail monitor from the backplane's J11 (same pin order): the backplane puts 10k in each line
part('J7', 'H1x8', 'Rail monitor (backplane J11): GND 8V 16V -16V SDA SCL VCC GND', 'H1x8', {1: 'GND', 2: 'VMON8', 3: 'VMON16',
     4: 'VMONN16', 5: 'SDA', 6: 'SCL', 7: '+5V', 8: 'GND'})
part('R75', 'R', '10k', 'R', {1: 'VMON8', 2: 'GND'})                     # +8 V: 10k + 10k, /2
part('R76', 'R', '10k', 'R', {1: 'VMON8', 2: 'ADC_8V'})
part('R77', 'R', '10k', 'R', {1: 'VMON16', 2: 'ADC_12V'})                 # +12 V: 20k over 10k, /3
part('R78', 'R', '10k', 'R', {1: 'ADC_12V', 2: 'GND'})
part('R79', 'R', '20k', 'R', {1: 'VMONN16', 2: 'ADC_N12V'})               # -12 V: 30k to the rail, 4.7k up to +5 V
part('R80', 'R', '4.7k', 'R', {1: 'ADC_N12V', 2: '+5V'})
for i, n in enumerate(['ADC_8V', 'ADC_12V', 'ADC_N12V']): part(f'C{16 + i}', 'C', '0.1uF', 'C', {1: n, 2: 'GND'})
part('R81', 'R', '4.7k', 'R', {1: 'SDA', 2: '+5V'})
part('R82', 'R', '4.7k', 'R', {1: 'SCL', 2: '+5V'})

# ------------------------------------------------------------------ power: the 7805s (880-104's IC P, and one for the VFD)
# sit on the bus tap card with their heatsinks (no room under the faceplate); +5 V comes over cable B
part('C20', 'C', '10uF ceramic', 'C', {1: '+5V', 2: 'GND'})
part('C21', 'C', '10uF ceramic', 'C', {1: '+5V_VFD', 2: 'GND'})
part('C22', 'C', '10uF ceramic', 'C', {1: '+5V', 2: 'GND'})
ICS = [r for r in PARTS if r.startswith('U')]
DECOUPLE = {}
for i, u in enumerate(sorted(ICS, key=lambda r: int(r[1:]))):
    DECOUPLE[f'C{100 + i + 1}'] = u
    part(f'C{100 + i + 1}', 'C', '0.1uF', 'C', {1: '+5V', 2: 'GND'})
