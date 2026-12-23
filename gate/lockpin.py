#!/usr/bin/env python3
"""Host side of the lock-pin logger. NEVER keys the radio: a person (or a separately approved script) presses PTT.

  uv run --no-project --with pyserial python3 lockpin.py status
  uv run --no-project --with pyserial python3 lockpin.py run L     (stock behaviour, logged)
  uv run --no-project --with pyserial python3 lockpin.py run K     (logged, Band A left alone)
  python3 lockpin.py --self-test
"""
import json, sys, time
PORT = '/dev/serial/by-id/usb-JVC_KENWOOD_TH-D74-if00'
TAG = {2: 'Band A shutdown (J, F)', 4: 'Band A audio reset 1', 6: 'Band A audio reset 2', 8: 'TX prepare (G, K)',
       0xA: 'TX step', 0xC: 'DAC ch 0/5 to zero', 0xE: 'TX end'}
STEP = {6: 'PLL set-up (G N E G B)', 8: "PA switch ('D')", 9: 'power control start', 10: 'DSP TX start'}

def decode(ent, hz=None):
    rows = []; prev = None
    for i, (t, w) in enumerate(ent):
        tag, sub = w >> 24, w >> 16 & 255
        after = tag & 1
        step = prev[1] if after and prev else sub           # the step number is the one before the call
        name = TAG.get(tag & 0x7E, hex(tag)) + (f' {step}: {STEP.get(step, "?")}' if tag & 0x7E == 0xA else '')
        d = (t - ent[0][0]) & 0xFFFFFFFF
        rows.append(dict(ms=round(d / hz * 1000, 2) if hz else None, ticks=d, when='after' if after else 'before', what=name,
                         skipped=bool(tag & 0x80), LDA=w >> 15 & 1, LDB=w >> 13 & 1, ptt_down=not w >> 7 & 1))
        prev = (tag, sub)
    return rows

def verdict(rows):
    if not rows: return 'no log: the TX hooks did not run'
    if not rows[0]['LDA']: return 'Band A was not locked at the start: check that Band A is on and receiving'
    for i, r in enumerate(rows):
        if not r['LDA']:
            if r['what'].startswith('TX end'): return 'Band A lock lost between the last TX step and TX end'
            return (f"Band A lock lost during: {r['what']}" if r['when'] == 'after' else
                    f"Band A lock lost between '{rows[i - 1]['what']}' and '{r['what']}'")
    return 'Band A stayed locked in every sample'

def show(rows):
    for r in rows:
        print(f"{r['ms'] if r['ms'] is not None else r['ticks']:>10}  {r['when']:6} {r['what']}{' [SKIPPED]' if r['skipped'] else ''}"
              f"  LDA={r['LDA']} LDB={r['LDB']} PTT={'down' if r['ptt_down'] else 'up'}")
    print('=>', verdict(rows))

def cmd(ser, q, need=True):
    ser.reset_input_buffer(); ser.write(q.encode() + b'\r'); end = time.time() + 2; buf = b''
    while time.time() < end:
        buf += ser.read(256)
        while b'\r' in buf:
            ln, buf = buf.split(b'\r', 1); ln = ln.strip().decode(errors='replace')
            if ln.startswith('ZV '): return ln[3:].split(',')
            if ln in ('?', 'N'):
                if need: raise SystemExit(f'radio refused {q!r}: needs this firmware, RX state and both bands at EL')
                return None
    if need: raise SystemExit(f'no reply to {q!r}')

def status(ser):
    f = cmd(ser, 'ZV'); return dict(mode=int(f[0]), n=int(f[1], 16), t=int(f[2], 16), gpio=int(f[3], 16), txsub=int(f[4], 16))

def adc(ser):
    """Best effort: 32 bytes of the Band A sample buffer the DSP is filling (stock pointer pair at 0x118273F0)."""
    f = cmd(ser, 'ZV P118273E0', need=False)
    if not f: return None
    p = int(f[2 + 4], 16) & ~31
    return (hex(p), cmd(ser, f'ZV P{p:08X}', need=False)[2:]) if 0x11800000 <= p < 0x11840000 else None

def spk(ser):
    """32 bytes of the DSP's left speaker output buffer (pointer at 0x11827408)."""
    f = cmd(ser, 'ZV P11827400', need=False)
    if not f: return None
    p = int(f[2 + 2], 16) & ~31
    return cmd(ser, f'ZV P{p:08X}', need=False)[2:] if 0x11800000 <= p < 0x11840000 else None

def tab(ser):
    """DSP frame pointer table and the words around it (read only)."""
    return [cmd(ser, f'ZV P{a:08X}', need=False) for a in (0x118273E0, 0x11827400)]

def run(mode):
    import serial
    ser = serial.Serial(PORT, 9600, timeout=.02); rec = dict(mode=mode, live=[])
    try:
        cmd(ser, 'ZV 0')
        a = status(ser); h = time.time(); time.sleep(1); b = status(ser); hz = ((b['t'] - a['t']) & 0xFFFFFFFF) / (time.time() - h)
        rec.update(timer_hz=round(hz), before=b, adc_before=adc(ser), tab_before=tab(ser))
        if not b['gpio'] >> 15 & 1: raise SystemExit('Band A lock pin is already low: put Band A on a frequency first')
        limit = min(12, 2 ** 30 / hz - 1); cmd(ser, 'ZV ' + mode)
        print(f'ARMED ({mode}). Press PTT for about 1 s on Band B when ready (waits 30 min).', flush=True)
        end = time.time() + 1800; rearm = time.time() + limit; s = None
        while time.time() < end:
            s = status(ser); on = s['txsub'] >= 10 and not s['gpio'] >> 7 & 1
            if s['mode'] != 'LKDB'.index(mode) + 1: break
            if on: rec['live'].append(dict(s, adc=adc(ser), spk=spk(ser), tab=tab(ser)))
            if s['n'] == 0 and time.time() > rearm and s['gpio'] >> 7 & 1:      # nothing keyed yet: renew the arm
                cmd(ser, 'ZV ' + mode); rearm = time.time() + limit
            time.sleep(.01)
        ent = []
        for i in range(0, status(ser)['n'], 4):
            f = cmd(ser, f'ZV R{i:02X}')[2:]; ent += [(int(f[j], 16), int(f[j + 1], 16)) for j in range(0, len(f), 2)]
        ent = [e for e in ent if e[1]]
        rec.update(entries=ent, after=s, adc_after=adc(ser))
    finally:
        try: cmd(ser, 'ZV 0', need=False)
        finally: ser.close()
    rows = decode(ent, hz); show(rows); rec.update(rows=rows, verdict=verdict(rows))
    live = [x['gpio'] >> 15 & 1 for x in rec['live']]; print(f'live samples while transmitting: {len(live)}, Band A locked in {sum(live)}')
    n = f"lockpin-{mode}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"; open(n, 'w').write(json.dumps(rec, indent=1)); print('saved', n)

def self_test():
    H, L = 0xA081, 0x2001
    def ent(drop):
        seq = [(2, 0), (3, 0), (8, 0), (9, 6), (10, 6), (11, 7), (12, 7), (13, 7), (10, 8), (11, 9), (10, 9), (11, 10), (14, 10), (15, 12)]
        return [(1000 + 24000 * i, t << 24 | s << 16 | (L if drop is not None and i >= drop else H)) for i, (t, s) in enumerate(seq)]
    for d, w in ((None, 'stayed locked'), (1, 'Band A shutdown'), (5, 'TX step 6: PLL'), (9, "TX step 8: PA switch"), (10, "between"), (0, 'not locked at the start')):
        v = verdict(decode(ent(d), 24e6)); assert w in v, (d, v)
    assert decode(ent(None), 24e6)[1]['ms'] == 1.0; show(decode(ent(9), 24e6)); print('SELF-TEST PASS')

if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['--self-test']: self_test()
    elif a == ['status']:
        import serial
        with serial.Serial(PORT, 9600, timeout=.02) as s: print(status(s))
    elif len(a) == 2 and a[0] == 'run' and a[1] in 'LKDB': run(a[1])
    else: raise SystemExit(__doc__)
