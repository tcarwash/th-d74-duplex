"""dis.py callers ADDR... | dis.py dis START END : Thumb view of the ARM image (offline)."""
import struct, sys
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
B = 0xC0000000; d = open('base-arm-9f7a35fd.bin', 'rb').read(); md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
def bl(a):
    h, l = struct.unpack_from('<HH', d, a - B)
    if h >> 11 != 0x1E or l >> 11 not in (0x1F, 0x1D): return None
    o = (h & 0x7FF) << 12 | (l & 0x7FF) << 1
    if o & 0x400000: o -= 0x800000
    t = a + 4 + o
    return t & ~3 if l >> 11 == 0x1D else t
def func_start(a):
    for x in range(a, a - 0x800, -2):
        if d[x - B + 1] == 0xB5: return x
    return None
if sys.argv[1] == 'callers':
    want = [int(x, 16) for x in sys.argv[2:]]
    ptr = {w: [hex(B + i) for i in range(0, len(d) - 3, 4) if struct.unpack_from('<I', d, i)[0] in (w, w | 1)] for w in want}
    hits = {w: [] for w in want}
    for i in range(0, 0x200000, 2):
        t = bl(B + i)
        if t in hits: hits[t].append(B + i)
    for w in want: print(hex(w), 'called from', [f'{x:#x}(fn {func_start(x):#x})' for x in hits[w]], 'pointers at', ptr[w])
else:
    a, e = int(sys.argv[2], 16), int(sys.argv[3], 16)
    while a < e:
        i = next(md.disasm(d[a - B:a - B + 4], a), None)
        t = bl(a)
        if t is not None: print(f'{a:x}: bl {t:#x}'); a += 4; continue
        if i is None: print(f'{a:x}: .hword'); a += 2; continue
        x = f'{a:x}: {i.mnemonic} {i.op_str}'
        if i.mnemonic == 'ldr' and '[pc' in i.op_str:
            off = int(i.op_str.split('#')[1].rstrip(']'), 0) if '#' in i.op_str else 0
            x += f'   ; ={struct.unpack_from("<I", d, ((a + 4) & ~3) + off - B)[0]:#x}'
        print(x); a += i.size
