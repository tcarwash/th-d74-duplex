from pathlib import Path
def sub(s, old, new):
    assert s.count(old) == 1, (old, s.count(old)); return s.replace(old, new)
c = Path('keep.c').read_text()
c = sub(c, 'uint32_t h_af1(', '''/* C00C55E4: TX prepare mutes band B (index 1); C00AB664 mutes ALL audio if any band is muted. */
uint32_t h_mute(uint32_t a, uint32_t b)
{
    if (live() >= 2u && a == 1u && b == 1u && el_both()) return a;
    return ((fn2)0xc0063399u)(a, b);
}
uint32_t h_af1(''')
Path('nomute.c').write_text(c)
p = Path('build_keep.py').read_text()
p = sub(p, "0xC00C3DA0: (0xC00C2A1A, 'h_state')}", "0xC00C3DA0: (0xC00C2A1A, 'h_state'), 0xC00C55E4: (0xC0063398, 'h_mute')}")
for x, y in (('keep.ld', 'nomute.ld'), ('keep.c', 'nomute.c'), ('keep.o', 'nomute.o'), ('keep.elf', 'nomute.elf'), ('keep.bin', 'nomute.bin'), ('arm-duplex-keep-', 'arm-duplex-nomute-'), ('keep-report', 'nomute-report')):
    p = p.replace(x, y)
Path('build_nomute.py').write_text(p)
t = Path('test_keep.py').read_text().replace('keep.elf', 'nomute.elf').replace('arm-duplex-keep-', 'arm-duplex-nomute-')
t = sub(t, "print('PASS K: TX steps and end of TX identical to stock')", """print('PASS K: TX steps and end of TX identical to stock')
mutes = lambda l: [e for e in l if e[0] == 'CALL' and e[1] == '0xc00b2128']
print('TX start audio mute calls: stock', len(mutes(full['tx start'])), ' K', len(mutes(x['tx start'])))
assert mutes(full['tx start']) and not mutes(x['tx start'])
assert sers(x['tx start']) == sers(full['tx start']) and dacs(x['tx start']) == [d for d in dacs(full['tx start']) if d in dacs(x['tx start'])]
for p in full: assert p == 'bandA down' or sers(x[p]) == sers(full[p]), p
l = Radio(NEW); l.cat('ZV L'); y = l.tx(); assert y['tx start'] == full['tx start'], 'L must be stock'
print('PASS K: only the mute is missing from the TX commands; L is stock')""")
Path('test_nomute.py').write_text(t)
