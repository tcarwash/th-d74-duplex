#!/usr/bin/env python3
"""Offline: run the stock Band A shutdown handler, TX-start handler, TX step dispatcher and end-of-TX call from the
real image in Unicorn, and record every RF-board serial command, DAC write and stock event. Compares the radio's
current image with the logger image in each mode.  uv run --no-project --with unicorn==2.1.4 python3 test_emu.py"""
import struct, subprocess
from pathlib import Path
from unicorn import *
from unicorn.arm_const import *
A = Path(__file__).resolve().parent
BASE = (A / 'base-arm-9f7a35fd.bin').read_bytes(); NEW = (A / 'arm-duplex-fix-UNFLASHED.bin').read_bytes()
SY = {p[2]: int(p[0], 16) & ~1 for l in subprocess.check_output(['llvm-nm', str(A / 'fix.elf')], text=True).splitlines() if len(p := l.split()) == 3}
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
dacs = lambda l: [x for x in l if x[0] == 'DAC']
def down(img, mode):
    r = Radio(img)
    if mode: assert r.cat('ZV ' + mode).startswith('ZV ')
    n = len(r.log); r.call(0xC00C3D8C)
    return r.log[n:], bytes(r.u.mem_read(0xC2300000, 0x100000))
ref, mref = down(BASE, None)
for mode in (None, 'L'):
    log, mem = down(NEW, mode); assert log == ref and mem == mref, mode
print('PASS stock and L: band A suspend identical (commands, DAC, RAM)')
log, mem = down(NEW, 'K')
print('stock suspend :', sers(ref), [hex(x[1]) for x in dacs(ref)])
print('K suspend     :', sers(log), [hex(x[1]) for x in dacs(log)])
assert not sers(log) and not dacs(log)
diff = [0xC2300000 + i for i, (x, y) in enumerate(zip(mref, mem)) if x != y]
print('RAM that differs from a stock suspend:', [hex(a) for a in diff])
b = Radio(BASE); full = b.tx(); r = Radio(NEW); r.cat('ZV K'); x = r.tx()
for p in ('sub6 PLL', 'sub8 D', 'sub9 APC', 'sub10 DSP', 'tx end'): assert x[p] == full[p], p
assert not sers(x['bandA down'])
n = len(r.log); r.call(0xC00C54D8, 0); assert sers(r.log[n:]) == sers(ref) or sers(r.log[n:]) == [], sers(r.log[n:])
print('after TX, a direct band A shutdown sends', sers(r.log[n:]), '(hooks inactive)')
r = Radio(NEW); r.cat('ZV K'); r.u.mem_write(0xC235EF01, b'\\0'); n = len(r.log); r.call(0xC00C3D8C); assert sers(r.log[n:]) == sers(ref)
print('PASS without EL the suspend is stock')
