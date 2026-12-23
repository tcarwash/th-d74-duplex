#!/usr/bin/env python3
"""Offline: execute the built gate (from the patched DSP image's disassembly) in a small C674x model that covers only
the instructions it uses, with the real delay slots: loads land after 4 more cycles, branches after 5."""
import re, struct, subprocess
from pathlib import Path
A = Path(__file__).resolve().parent; R = A.parents[2]
T = str(R / 'opend74-ui-overlay/toolchain/bin/tic6x-elf-')
img = (A / 'dsp-duplex-gate-UNFLASHED.bin').read_bytes()
txt = subprocess.check_output([T + 'objdump', '-D', '-b', 'binary', '-m', 'tic6x', '-EL', '--adjust-vma=0x11800000',
    '--start-address=0x1183fd00', '--stop-address=0x1183fe80', str(A / 'dsp-duplex-gate-UNFLASHED.bin')], text=True)
code = {}
for l in txt.splitlines():
    m = re.match(r'([0-9a-f]{8}):\s+[0-9a-f]{8}\s+(.*)', l)
    if m:
        assert '||' not in m[2], l
        code[int(m[1], 16)] = m[2].strip()
STOP, MIC, RET = 0x1181E1E0, 0x1181D400, 0x11809498
def run(entry, a4, mem, seed):
    r = {f'{s}{i}': (seed * 2654435761 + i * 97 + ord(s) * 131) & 0xFFFFFFFF for s in 'ab' for i in range(32)}
    r.update(a4=a4, b3=RET, b15=0x11826000); before = dict(r); m = dict(mem); pc = entry; pend = []; br = None; reads = []
    def rd(a, n): reads.append(a); return sum(m[a + i] << 8 * i for i in range(n))
    for _ in range(400):
        if pc in (STOP, MIC, RET): break
        ins = code[pc]; pred = re.match(r'\[(!?)(\w+)\]\s*(.*)', ins); on = True
        if pred: on = (r[pred[2]] != 0) != (pred[1] == '!'); ins = pred[3]
        op, _, args = ins.partition(' '); args = args.strip(); args = re.sub(r'^\.\w+\s+', '', args); a = args.split(',')
        nxt = []; cycles = 1
        num = lambda s: r[s] if s in r else int(s, 0) & 0xFFFFFFFF
        if op == 'nop': cycles = int(args or 1)
        elif on and op == 'addk': nxt.append((a[1], (r[a[1]] + int(a[0])) & 0xFFFFFFFF, 1))
        elif on and op in ('stw', 'ldw', 'ldbu'):
            x, y = (a[0], a[1]) if op == 'stw' else (a[1], a[0])
            g = re.match(r'\*\+?(\w+)(?:\((\d+)\))?$', y); ea = (r[g[1]] + int(g[2] or 0)) & 0xFFFFFFFF
            if op == 'stw':
                for i in range(4): m[ea + i] = r[x] >> 8 * i & 255
            else: nxt.append((x, rd(ea, 4 if op == 'ldw' else 1), 5))
        elif on and op == 'mvk': nxt.append((a[1], int(a[0]) & 0xFFFFFFFF, 1))
        elif on and op == 'mvkh': nxt.append((a[1], r[a[1]] & 0xFFFF | int(a[0]) & 0xFFFF0000, 1))
        elif on and op == 'or': nxt.append((a[2], num(a[0]) | num(a[1]), 1))
        elif on and op == 'and': nxt.append((a[2], num(a[0]) & num(a[1]), 1))
        elif on and op == 'cmpeq': nxt.append((a[2], int(num(a[0]) == num(a[1])), 1))
        elif on and op == 'b': assert br is None; br = [r[a[0]] if a[0] in r else int(a[0], 16), 6]
        else: assert not on, ins
        pend += [[n, v, d] for n, v, d in nxt]
        for _ in range(cycles):
            for p in pend: p[2] -= 1
            for p in [p for p in pend if p[2] <= 0]: r[p[0]] = p[1]; pend.remove(p)
            if br: br[1] -= 1
        pc += 4
        if br and br[1] <= 0: pc, br = br[0], None
    assert not pend and br is None, (pend, br)
    assert {k: v for k, v in r.items()} == before, {k: (before[k], v) for k, v in r.items() if before[k] != v}
    return pc, reads
RX0 = 0x11827438
def memory(flag, sel, mar):
    m = {}
    for a, v, n in ((0x01848300, mar, 4), (0xC01A2BF0, flag, 4), (0x1182670A, sel, 1)):
        for i in range(n): m[a + i] = v >> 8 * i & 255
    return m
DPL2, DPL1 = 0x44504C32, 0x44504C31
n = 0
for flag in (0, DPL2, DPL1, 0xFFFFFFFF, 0x44504C33):
    for sel in (0, 1, 2):
        for mar in (0, 1, 8, 6):
            want = not mar & 9 and (flag == DPL2 or (flag == DPL1 and sel == 1))
            for slot in (RX0, RX0 - 4, RX0 + 4):
                for seed in (1, 7):
                    pc, _ = run(0x1183FD00, slot, memory(flag, sel, mar), seed)
                    assert pc == (RET if want and slot == RX0 else STOP), (hex(flag), sel, mar, hex(slot), hex(pc)); n += 1
            for seed in (1, 7):
                pc, _ = run(0x1183FDCC, 0x1234, memory(flag, sel, mar), seed); assert pc == (RET if want else MIC); n += 1
print(f'PASS {n} cases: stock helper unless the ARM word (and BT route for DPL1) allows it; every register preserved')
# the call sites in the patched image land on the gate
for s, t in ((0x1180ed08, 0x1183FD00), (0x1180ed68, 0x1183FD00), (0x1180edc0, 0x1183FD00), (0x1180edc4, 0x1183FD00),
             (0x1180edd8, 0x1183FD00), (0x11803d04, 0x1183FDCC), (0x11809494, 0x1183FDCC)):
    w = struct.unpack_from('<I', img, s - 0x11800000)[0]; d = w >> 7 & 0x1FFFFF; d -= (d >> 20) << 21
    assert (s & ~31) + 4 * d == t, hex(s)
print('PASS 7 call sites reach the gate')
