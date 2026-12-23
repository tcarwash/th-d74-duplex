p='lockpin.py';s=open(p).read()
def r(a,b):
    global s; assert s.count(a)==1,a; s=s.replace(a,b)
r("print(f'ARMED ({mode}), {limit:.0f} s. Press PTT for about 1 s on Band B now.', flush=True)\n        end = time.time() + limit; s = None\n",
  "print(f'ARMED ({mode}). Press PTT for about 1 s on Band B when ready (waits 30 min).', flush=True)\n        end = time.time() + 1800; rearm = time.time() + limit; s = None\n")
r("            if on: rec['live'].append(dict(s, adc=adc(ser)))\n",
  "            if on: rec['live'].append(dict(s, adc=adc(ser)))\n            if s['n'] == 0 and time.time() > rearm and s['gpio'] >> 7 & 1:      # nothing keyed yet: renew the arm\n                cmd(ser, 'ZV ' + mode); rearm = time.time() + limit\n")
open(p,'w').write(s)
