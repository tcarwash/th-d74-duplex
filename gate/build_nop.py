#!/usr/bin/env python3
"""Offline, bench only: current DSP b8c1222a with just the two audio-cut calls removed (the words the 12/13 and 12/15
work identified). No new code. Unconditional: every transmit keeps the left input on band A, so dummy load only."""
import hashlib, struct
from pathlib import Path
A = Path(__file__).resolve().parent
base = (A.parents[2] / 'opend74-unified/open74/out/cand/slot/dsp_unified_db1_tx_slot.bin').read_bytes()
assert hashlib.sha256(base).hexdigest().startswith('b8c1222a')
img = bytearray(base)
for site, old in ((0x1180EDC0, 0x101E8412), (0x11809494, 0x1027F012)):
    o = site - 0x11800000
    assert struct.unpack_from('<I', img, o)[0] == old
    # keep the parallel bit so the execute packet is unchanged; a CALLP also implies NOP 5
    struct.pack_into('<I', img, o, 0x00008000 | (old & 1))
(A / 'dsp-nop-bench-UNFLASHED.bin').write_bytes(img)
print(hashlib.sha256(img).hexdigest(), hex(sum(struct.unpack(f'<{len(img) // 2}H', img)) & 0xFFFF))
