#!/usr/bin/env python3
"""Offline build: radio's current ARM (9f7a35fd) + lock-pin logger. No radio I/O, no flashing."""
import hashlib, json, struct, subprocess
from pathlib import Path
A = Path(__file__).resolve().parent
PIN = '9f7a35fd68f19147e1d0d914194ee593ba9a88d16222f46d3eceb2e02595a79b'
BASE, CAVE, LEN, TABLE, NCMD = 0xC0000000, 0xC01A2400, 0x800, 0xC01A0C00, 61
SITES = {0xC00C3D92: (0xC00C54D8, 'h_down'), 0xC00C3D98: (0xC009216C, 'h_af1'), 0xC00C33F6: (0xC009216C, 'h_af2'),
         0xC00C3406: (0xC00C55DE, 'h_prep'), 0xC00C399C: (0xC00C56C8, 'h_step'), 0xC00C39D8: (0xC00C56C8, 'h_step'),
         0xC00C5686: (0xC00C599E, 'h_dac'), 0xC00C57EE: (0xC00C5836, 'h_end'), 0xC00C3DA0: (0xC00C2A1A, 'h_state'), 0xC00C55E4: (0xC0063398, 'h_mute')}
def run(*a): return subprocess.run([str(x) for x in a], cwd=A, text=True, capture_output=True, check=True).stdout
def bl(s, d):
    r = d - (s + 4); assert -(1 << 22) <= r < (1 << 22) and not r & 1
    return struct.pack('<HH', 0xF000 | (r >> 12 & 0x7FF), 0xF800 | (r >> 1 & 0x7FF))
raw = (A / 'base-arm-9f7a35fd.bin').read_bytes()
assert hashlib.sha256(raw).hexdigest() == PIN and len(raw) == 0x280000
(A / 'nomute.ld').write_text(f'MEMORY {{ P (rwx): ORIGIN = {CAVE:#x}, LENGTH = {LEN:#x} }}\nSECTIONS {{ .all : {{ *(.text .text.*) '
    '*(.rodata .rodata.*) . = ALIGN(32); *(.state) } > P\n /DISCARD/ : { *(.comment) *(.ARM.*) *(.note*) } }\n')
run('clang', '--target=armv5te-none-eabi', '-mcpu=arm926ej-s', '-mthumb', '-Oz', '-ffreestanding', '-fno-builtin', '-fno-jump-tables',
    '-fno-stack-protector', '-Wall', '-Wextra', '-Werror', '-c', 'nomute.c', '-o', 'nomute.o')
run('ld.lld', '-T', 'nomute.ld', '-e', 'zv_cat', '-o', 'nomute.elf', 'nomute.o')
assert not run('llvm-nm', '--undefined-only', 'nomute.elf').strip()
run('llvm-objcopy', '-O', 'binary', 'nomute.elf', 'nomute.bin')
blob = (A / 'nomute.bin').read_bytes()
sy = {p[2]: int(p[0], 16) for l in run('llvm-nm', 'nomute.elf').splitlines() if len(p := l.split()) == 3}
img = bytearray(raw); done = []
def edit(addr, new, old):
    o = addr - BASE
    assert len(new) == len(old) and bytes(img[o:o + len(old)]) == old, hex(addr)
    img[o:o + len(new)] = new; done.append((o, len(new)))
assert len(blob) <= 0x7F0      # the DSP flag word lives at cave + 0x7F0
edit(CAVE, blob.ljust(LEN, b'\xff'), b'\xff' * LEN)
t = raw[TABLE - BASE:TABLE - BASE + 8 * NCMD]; names = [t[i + 4:i + 6] for i in range(0, len(t), 8)]
assert names[-1] == b'ZY' and b'ZV' not in names
assert struct.unpack_from('<I', raw, 0x2A82C)[0] == TABLE
edit(TABLE + 8 * NCMD, struct.pack('<I2sH', sy['zv_cat'] | 1, b'ZV', 0), b'\xff' * 8)
edit(0xC002A71A, bytes([NCMD + 1, 0x2D]), bytes([NCMD, 0x2D])); edit(0xC002A7D6, bytes([NCMD + 1, 0x2C]), bytes([NCMD, 0x2C]))
for s, (o, n) in SITES.items(): edit(s, bl(s, sy[n]), bl(s, o))
assert all(any(o <= i < o + n for o, n in done) for i, (x, y) in enumerate(zip(raw, img)) if x != y)
out = A / 'arm-duplex-nomute-UNFLASHED.bin'; out.write_bytes(img)
rep = dict(status='OFFLINE, NOT FLASHED', base=PIN, sha256=hashlib.sha256(img).hexdigest(),
           CA=hex(sum(struct.unpack(f'<{len(img) // 2}H', img)) & 0xFFFF),
           base_CA=hex(sum(struct.unpack(f'<{len(raw) // 2}H', raw)) & 0xFFFF),
           code_and_log_bytes=len(blob), state=hex(sy['g']), sites={hex(k): v[1] for k, v in SITES.items()})
(A / 'nomute-report.json').write_text(json.dumps(rep, indent=2) + '\n'); print(json.dumps(rep, indent=2))
