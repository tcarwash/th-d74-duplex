"""Which call inside C00C54D8(0) sends what (Unicorn, offline)."""
exec(open('test_emu.py').read().split('\nsers = lambda')[0])
r = Radio(BASE); u = r.u
for a in (0xC00C54DE,0xC00C54E4,0xC00C54EC,0xC00C54F6,0xC00C551C,0xC00C5522,0xC00C5526,0xC00C552C,0xC00C5532,0xC00C5536):
    u.hook_add(UC_HOOK_CODE, lambda u, a_, s, d: r.log.append(('AT', hex(a_))), begin=a, end=a)
r.tx(); r2 = Radio(BASE)
n = len(r.log); r.u.mem_write(0xC235D580, b'\1'); r.log.clear(); r.call(0xC00C54D8, 0)
for x in r.log: print(x)
