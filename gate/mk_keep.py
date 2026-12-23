import re
from pathlib import Path
def sub(s, old, new, n=1):
    assert s.count(old) == n, (old, s.count(old)); return s.replace(old, new)
c = Path('fix.c').read_text()
a = c.index('    quiet = keep ? 1u : 0u;'); b = c.index('    if (m) put(T_DOWN | 1u', a)
c = c[:a] + '    r = keep ? a : ((fn2)0xc00c54d9u)(a, b);\n' + c[b:]
a = c.index('uint32_t h_q1('); b = c.index('uint32_t h_af1(', a)
c = c[:a] + '''/* C00C3DA0: the suspend handler marks the band suspended (state 7). Hold that back too. */
uint32_t h_state(uint32_t a, uint32_t b)
{
    if (live() >= 2u && a == 0u && b == 7u && el_both()) return a;
    return ((fn2)0xc00c2a1bu)(a, b);
}
''' + c[b:]
c = sub(c, 'static volatile uint32_t quiet;    /* set only while the TX-time band A suspend runs */\n', '')
c = '/* keep.c: as fix.c, but K holds back the WHOLE band A suspend (C00C54D8, audio reset, state 7). */\n' + c
Path('keep.c').write_text(c)
p = Path('build_fix.py').read_text()
p = re.sub(r",\s*0xC00C54E4: \(0xC00C5972, 'h_q1'\), 0xC00C54EC: \(0xC00C599E, 'h_q2'\), 0xC00C54F6: \(0xC0063230, 'h_q3'\)\}", ", 0xC00C3DA0: (0xC00C2A1A, 'h_state')}", p)
for x, y in (('fix.ld', 'keep.ld'), ('fix.c', 'keep.c'), ('fix.o', 'keep.o'), ('fix.elf', 'keep.elf'), ('fix.bin', 'keep.bin'), ('arm-duplex-fix-', 'arm-duplex-keep-'), ('fix-report', 'keep-report')):
    p = p.replace(x, y)
assert 'h_state' in p
Path('build_keep.py').write_text(p)
t = Path('test_fix.py').read_text()
t = t.replace('fix.elf', 'keep.elf').replace('arm-duplex-fix-', 'arm-duplex-keep-')
a = t.index("log, mem = down(NEW, 'K')"); b = t.index("b = Radio(BASE); full", a)
t = t[:a] + '''log, mem = down(NEW, 'K')
assert not log, log
r = Radio(NEW); r.cat('ZV K'); idle = bytes(r.u.mem_read(0xC2300000, 0x100000))
assert mem == idle
print('PASS K: band A suspend does nothing (no commands, DAC, events, state change or RAM change)')
''' + t[b:]
a = t.index("n = len(r.log); r.call(0xC00C54D8, 0)"); b = t.index("r = Radio(NEW); r.cat('ZV K'); r.u.mem_write(0xC235EF01", a)
t = t[:a] + "print('PASS K: TX steps and end of TX identical to stock')\n" + t[b:]
t = t.replace("r.cat('ZV K'); r.u.mem_write(0xC235EF01, b'\\\\0'); n = len(r.log); r.call(0xC00C3D8C); assert sers(r.log[n:]) == sers(ref)", "r.cat('ZV K'); r.u.mem_write(0xC235EF01, b'\\\\0'); n = len(r.log); r.call(0xC00C3D8C); assert r.log[n:] == ref")
Path('test_keep.py').write_text(t)
