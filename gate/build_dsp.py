#!/usr/bin/env python3
"""Offline: current DSP (b8c1222a) + duplex gate in unused L2. Post-patch, so the core link id and SD modules stay valid."""
import hashlib, json, struct, subprocess, sys
from pathlib import Path
A = Path(__file__).resolve().parent; R = A.parents[2]
BASE = R / 'opend74-unified/open74/out/cand/slot/dsp_unified_db1_tx_slot.bin'
T = str(R / 'opend74-ui-overlay/toolchain/bin/tic6x-elf-')
GATE, FLAG = 0x1183FD00, 0xC01A2BF0
SITES = {0x1180ed08: 'rx0', 0x1180ed68: 'rx0', 0x1180edc0: 'rx0', 0x1180edc4: 'rx0', 0x1180edd8: 'rx0',
         0x11803d04: 'codec', 0x11809494: 'codec'}
def run(*a): return subprocess.run([str(x) for x in a], cwd=A, text=True, capture_output=True, check=True).stdout
def target(w, site):
    assert (w >> 28) == 1 and (w >> 2) & 31 == 4, hex(site)
    d = (w >> 7) & 0x1FFFFF; d -= (d >> 20) << 21
    return (site & ~31) + 4 * d
base = BASE.read_bytes()
assert hashlib.sha256(base).hexdigest().startswith('b8c1222a')
for s, k in SITES.items():
    w = struct.unpack_from('<I', base, s - 0x11800000)[0]
    assert target(w, s) == {'rx0': 0x1181E1E0, 'codec': 0x1181D400}[k], hex(s)
assert not any(base[GATE - 0x11800000:0x40000]), 'gate space is not empty'
run(T + 'as', '-mlittle-endian', '-march=c674x', 'gate.S', '-o', 'gate.o')
run(T + 'ld', '-EL', '-Ttext', hex(GATE), f'--defsym=duplex_flag={FLAG:#x}', '--defsym=stock_rx0_stop=0x1181e1e0',
    '--defsym=stock_codec_mic=0x1181d400', '-e', 'duplex_rx0_gate', '-o', 'gate.elf', 'gate.o')
assert not run(T + 'nm', '-u', 'gate.elf').strip()
args = []
for s, k in SITES.items(): args += ['--callp', f'{s:x}=duplex_{k}_gate']
out = A / 'dsp-duplex-gate-UNFLASHED.bin'
log = subprocess.run([sys.executable, str(R / 'opend74-ui-overlay/tools/dsp_patch.py'), str(BASE), 'gate.elf', str(out), *args],
                     cwd=A, text=True, capture_output=True, check=True, env={'TIC6X_PREFIX': T, 'PATH': '/usr/bin:/bin'}).stdout
print(log)
img = out.read_bytes()
size = int([l for l in run(T + 'size', 'gate.elf').splitlines()][1].split()[0])
allow = {s - 0x11800000 + i for s in SITES for i in range(4)} | set(range(GATE - 0x11800000, GATE - 0x11800000 + size))
assert {i for i, (x, y) in enumerate(zip(base, img)) if x != y} <= allow and GATE + size <= 0x11840000
(A / 'gate.dis').write_text(run(T + 'objdump', '-d', 'gate.elf'))
ca = lambda b: hex(sum(struct.unpack(f'<{len(b) // 2}H', b)) & 0xFFFF)
rep = dict(status='OFFLINE, NOT FLASHED', base=hashlib.sha256(base).hexdigest(), sha256=hashlib.sha256(img).hexdigest(),
           CA=ca(img), base_CA=ca(base), gate=hex(GATE), gate_bytes=size, flag=hex(FLAG))
(A / 'dsp-report.json').write_text(json.dumps(rep, indent=2) + '\n'); print(json.dumps(rep, indent=2))
