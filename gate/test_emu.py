#!/usr/bin/env python3
"""Offline: run the stock Band A shutdown handler, TX-start handler, TX step dispatcher and end-of-TX call from the
real image in Unicorn, and record every RF-board serial command, DAC write and stock event. Compares the radio's
current image with the logger image in each mode.  uv run --no-project --with unicorn==2.1.4 python3 test_emu.py"""
import struct, subprocess
from pathlib import Path
from unicorn import *
from unicorn.arm_const import *
A = Path(__file__).resolve().parent
BASE = (A / 'base-arm-9f7a35fd.bin').read_bytes(); NEW = (A / 'arm-duplex-gate-UNFLASHED.bin').read_bytes()
SY = {p[2]: int(p[0], 16) & ~1 for l in subprocess.check_output(['llvm-nm', str(A / 'lockpin.elf')], text=True).splitlines() if len(p := l.split()) == 3}
STK, RET, MSG, LINE = 0xD2008000, 0xD2010000, 0xD2001000, 0xD2002000
S = 0xC235D940
class Radio:
    def __init__(s, img):
        u = s.u = Uc(UC_ARCH_ARM, UC_MODE_ARM); u.ctl_set_cpu_model(UC_CPU_ARM_926)
        u.mem_map(0xC0000000, 0x4000000); u.mem_write(0xC0000000, img); u.mem_map(0xD2000000, 0x20000)
        for a, n in ((0x01C00000, 0x400000), (0x11800000, 0x40000), (0x80000000, 0x20000)): u.mem_map(a, n)
        s.log = []; s.t = 0; s.out = []; s.lda = 1; s.drop_on = None
        w = lambda a, b: u.mem_write(a, b)
        w(0xC235DBDC, struct.pack('<2I', 0xC235EF00, 0xC235EF01)); w(0xC235EF00, b'\3\3'); w(0xC235D580, b'\1')
        w(S, struct.pack('<I', 446000000)); w(S + 5, b'\3\3')       # TX freq, power
        def stub(a, f):
            def h(u, addr, size, d):
                r = f(u.reg_read(UC_ARM_REG_R0), u.reg_read(UC_ARM_REG_R1), u.reg_read(UC_ARM_REG_R2), u.reg_read(UC_ARM_REG_R3))
                u.reg_write(UC_ARM_REG_R0, (r or 0) & 0xFFFFFFFF)
                lr = u.reg_read(UC_ARM_REG_LR); u.reg_write(UC_ARM_REG_PC, lr)
            u.hook_add(UC_HOOK_CODE, h, begin=a, end=a)
        def ser(name):
            def f(a, p, n, r3):
                b = bytes(u.mem_read(p, n)); assert b[-1] == 13; s.log.append(('SER', b[:-1])); s.pins(b)
            return f
        stub(0xC00B22C0, ser('q')); stub(0xC00B2328, ser('i'))
        stub(0xC00C6DB4, lambda a, p, n, r3: s.log.append(('DAC', struct.unpack('<H', u.mem_read(p, 2))[0], r3)))
        stub(0xC00417D2, lambda a, *_: s.log.append(('EVT', a)))
        stub(0xC0093AF4, lambda a, *_: u.mem_write(a, struct.pack('<I', MSG)))
        for a in (0xC00C58BE, 0xC00C2A1A, 0xC00C47DC, 0xC00C47A8, 0xC00C58F4, 0xC00C3A50, 0xC00C46DC, 0xC00C4770, 0xC00C5380,
                  0xC00610E8, 0xC0067A60, 0xC0060C7A, 0xC00C4796, 0xC008F83E, 0xC0060F16, 0xC004DD28, 0xC004DD30, 0xC00C4F1C,
                  0xC0092ED8, 0xC009348E, 0xC0092F54, 0xC0092EC8, 0xC00B2128, 0xC00B21D8, 0xC00679A0, 0xC002BF69 - 1):
            stub(a, lambda *x, a=a: s.log.append(('CALL', hex(a), x[:1] if a in (0xC00C4796, 0xC004DD28) else x[:2])))  # those two take one argument
        stub(0xC00C3A7E, lambda a, *_: 1)
        stub(0xC0063514, lambda *_: 0)
        stub(0xC002BF1E, lambda port, p, n, _: s.out.append(bytes(u.mem_read(p, n))))
        def rd(u, t, a, sz, v, d):
            if a == 0x01F0D010: s.t += 100; u.mem_write(a, struct.pack('<I', s.t & 0xFFFFFFFF))
            if a == 0x01E26020: u.mem_write(a, struct.pack('<I', 0x2401 | s.lda << 15))
        u.hook_add(UC_HOOK_MEM_READ, rd, begin=0x01C00000, end=0x01FFFFFF)
        u.hook_add(UC_HOOK_MEM_INVALID, lambda u, t, a, sz, v, d: print('BAD ACCESS', hex(a), hex(u.reg_read(UC_ARM_REG_PC))) and False)
    def pins(s, b):
        if s.drop_on and s.drop_on(b): s.lda = 0
    def call(s, f, *a):
        u = s.u; u.reg_write(UC_ARM_REG_CPSR, 0x1F)
        keep = {r: 0x1000 + r for r in (UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7)}
        for r, v in keep.items(): u.reg_write(r, v)
        for r, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2), a): u.reg_write(r, v)
        u.reg_write(UC_ARM_REG_SP, STK); u.reg_write(UC_ARM_REG_LR, RET | 1); u.emu_start(f | 1, RET, count=2000000)
        assert u.reg_read(UC_ARM_REG_PC) == RET and u.reg_read(UC_ARM_REG_SP) == STK
        assert all(u.reg_read(r) == v for r, v in keep.items()), 'callee-saved registers'
        return u.reg_read(UC_ARM_REG_R0)
    def cat(s, q):
        s.out = []; n = len(s.log); s.u.mem_write(LINE, q.encode() + b'\r\0'); s.call(SY['zv_cat'], LINE, len(q) + 1, LINE + 64)
        del s.log[n:]
        return s.out[0].decode().strip() if s.out else '?'
    def tx(s):
        u = s.u; ph = {}
        def step(name, f):
            n = len(s.log); s.call(f); ph[name] = s.log[n:]
        u.mem_write(S + 0x15, b'\0'); step('bandA down', 0xC00C3D8C)
        step('tx start', 0xC00C33C8); u.mem_write(0xC235D580, b'\2'); u.mem_write(MSG, b'\0\6')
        step('sub6 PLL', 0xC00C39C8); u.mem_write(MSG, b'\x22\x30'); step('PLL reply', 0xC00C3C6A); u.mem_write(MSG, b'\0\6')
        step('sub8 D', 0xC00C39C8); step('sub9 APC', 0xC00C39C8); step('sub10 DSP', 0xC00C39C8)
        step('tx end', 0xC00C57E0); u.mem_write(0xC235D580, b'\1'); return ph
sers = lambda l: [x[1].decode('latin1') for x in l if x[0] == 'SER']
def entries(r):
    n = int(r.cat('ZV').split(',')[1], 16); e = []
    for i in range(0, n, 4):
        f = r.cat(f'ZV R{i:02X}').split(',')[2:]
        e += [(int(f[j], 16), int(f[j + 1], 16)) for j in range(0, len(f), 2)]
    return e[:n]
b = Radio(BASE); ref = b.tx(); ref2 = b.tx()      # ref2: a second TX, with the shadows the first one left
print('RF-board serial commands and DAC writes in the radio\'s current firmware:')
for k, v in ref.items(): print(f'  {k:11}', sers(v), ['DAC %#x' % x[1] for x in v if x[0] == 'DAC'])
for mode, cmd in (('off', None), ('log', 'ZV L')):
    r = Radio(NEW); assert r.cat('ZV').startswith('ZV 0,00,')
    if cmd: assert r.cat(cmd).startswith('ZV ' + '1')
    x = r.tx()
    for p in ref: assert x[p] == ref[p], (mode, p, [(a, b) for a, b in zip(x[p], ref[p]) if a != b], len(x[p]), len(ref[p]))
    print('PASS mode', mode, ': every serial command, DAC write and stock call identical')
    assert len(entries(r)) == (0 if mode == 'off' else 20), len(entries(r))
    if cmd: assert r.cat('ZV').startswith('ZV 9,14')
r = Radio(NEW); assert r.cat('ZV K').startswith('ZV 2'); k = r.tx()
assert not sers(k['bandA down']) and not any(x[0] == 'DAC' for x in k['bandA down'])
assert all(sers(k[p]) == sers(ref[p]) for p in ref if p != 'bandA down')
for p in ('sub6 PLL', 'sub8 D', 'sub9 APC', 'sub10 DSP', 'tx end'): assert k[p] == ref[p], p
miss = [x for x in ref['PLL reply'] if x not in k['PLL reply']]; print('PASS mode keep: no Band A command sent; TX steps identical; DAC writes left out:', miss)
x = r.tx(); assert all(sers(x[p]) == sers(ref2[p]) for p in x) and len([y for v in x.values() for y in v if y[0] == 'DAC']) == 5; print('PASS one-shot: the next TX is stock again')
flag = lambda r: struct.unpack('<I', r.u.mem_read(0xC01A2BF0, 4))[0]
for c_, n_, want in (('ZV D', 3, 0x44504C32), ('ZV B', 4, 0x44504C31), ('ZV K', 2, 0), ('ZV L', 1, 0)):
    r = Radio(NEW); r.u.mem_write(0xC01A2BF0, b'\xff' * 4); assert r.cat(c_).startswith(f'ZV {n_}') and flag(r) == 0
    seen = []
    r.u.hook_add(UC_HOOK_CODE, lambda u, a, s, d: seen.append(flag(r)), begin=0xC00C33C8, end=0xC00C33C8)
    x = r.tx(); assert seen == [want] and flag(r) == 0, (c_, seen, flag(r))
    if n_ >= 2: assert not sers(x['bandA down'])
    print('PASS', c_, ': DSP word at TX start is', hex(want), 'and 0 after TX end')
r = Radio(NEW); r.cat('ZV D'); r.u.mem_write(0xC235EF01, b'\0'); r.tx(); assert flag(r) == 0
r = Radio(NEW); r.cat('ZV D'); r.call(0xC00C3D8C); assert flag(r) == 0x44504C32; r.cat('ZV 0'); assert flag(r) == 0
print('PASS flag stays clear without EL, and disarm clears it')
# pin attribution with a model that drops LDA on a chosen command
for name, f, want in (('F/J', lambda b: b[:1] == b'J', 'down'), ('PLL', lambda b: b[:1] == b'N', 'step6'), ('PA', lambda b: b[:1] == b'D', 'step8')):
    r = Radio(NEW); r.drop_on = f; r.cat('ZV L'); r.tx(); e = entries(r)
    i = next(i for i, x in enumerate(e) if not x[1] >> 15 & 1); tag, sub = e[i][1] >> 24, e[i - 1][1] >> 16 & 255
    got = {2: 'down', 10: f'step{sub}'}[tag & 0x7E]; assert tag & 1 and got == want, (name, got, hex(tag)); print('PASS drop on', name, 'is attributed to', got)
# guards
r = Radio(NEW); r.u.mem_write(0xC235EF01, b'\0'); assert r.cat('ZV K') == '?' == r.cat('ZV L')
r = Radio(NEW); r.u.mem_write(0xC235D580, b'\2'); assert r.cat('ZV K') == '?'
r = Radio(NEW); r.cat('ZV K'); r.t += 0x40000001; assert r.tx() == ref and r.cat('ZV').startswith('ZV 0'); r.cat('ZV K'); assert r.cat('ZV 0').startswith('ZV 0,00') and r.tx() == ref2
r = Radio(NEW); r.cat('ZV K'); r.u.mem_write(0xC235EF01, b'\0'); x = r.tx(); assert sers(x['bandA down']) == sers(ref['bandA down'])
r.u.mem_write(0x11827000, struct.pack('<8I', *range(8))); assert r.cat('ZV P11827000') == 'ZV P,11827000,' + ','.join(f'{i:08X}' for i in range(8))
for q in ('ZV P11840000', 'ZV P11827004', 'ZV R28', 'ZV X', 'ZVK', 'ZV P01E26000', 'ZV RFF'): assert r.cat(q) == '?', q
r = Radio(NEW); r.cat('ZV L'); r.u.mem_write(MSG, b'\0\6'); [r.call(0xC00C39C8) for _ in range(60)]; assert int(r.cat('ZV').split(',')[1], 16) == 40
print('PASS guards: EL and RX required, time limit, disarm, peek range, log full')
secs = subprocess.run(['llvm-readelf', '-SW', str(A / '../../../opend74-ui-overlay/open74/out/cand/slot/arm-slot-v25.elf')], capture_output=True, text=True).stdout
hit = [l for l in secs.splitlines() if (p := l.replace('[ ', '[').split()) and len(p) > 5 and p[0].startswith('[') and p[2] in ('PROGBITS', 'NOBITS') and int(p[3], 16) < 0xC01A2C00 and int(p[3], 16) + int(p[5], 16) > 0xC01A2400]
assert not hit, hit; print('PASS logger space is not used by the current build')
