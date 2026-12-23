# TH-D74: archived stock-behavior PTT vs Bluetooth busy gate and codec request

Date: 2026-12-15 PDT/PST local (December 16 UTC). Offline
correlation of two PREVIOUSLY authorized nominal 50mW FM TX
experiments (on dummy load before the radio's move to the ThinkPad)
with pinned stock V1.11 ARM instruction execution and C674x
disassembly. **No new PTT, CAT TX, firmware flashing or RF test** in
this study.

## Key connection: PTT sets the bit used by stock BT route deferral

The original ARM `C00945D0(1)` route-enable path checks bit 8
(mask `0x100`) of a 32-bit word at **C235DE7C**.
If set, the routine stores requested route value **2** and returns
without posting DSP enable. This behavior was verified by executing
the original stock ARM instructions with controlled stub services
(`bt_route_ptt_sequence.py`).

Diagnostic-v3's `ZJ` command reads the same **C235DE7C**
word into `p[6:10]` and exposes it in parsed receipts under the
historical key `source_mask`. Despite that key's name, the word
is the audio-manager flags/status word; it is not a unique
TX-source indicator.

Two separate archived, **stock-behavior** PTT tests agree:

| Capture | Prior RX | During PTT | After RX |
|---|---|---|---|
| stock-ptt-20261216T014333Z epoch 9 | 0x0010; RF 1 | 0x0100; RF 2 | 0x0010; RF 1 |
| codec-ptt-20261216T014510Z epoch 12 | 0x0010; RF 1 | 0x0100; RF 2 | 0x0010; RF 1 |

Thus real FM PTT **correlates directly** with the same bit
that the stock Bluetooth route-enabling code tests.
This is far stronger than an isolated generic synthetic busy
condition. It does **not** prove PTT is the only condition
that can set bit8, nor what the status word's other bits mean.

No Bluetooth connection or route-enable request happened during
these two archived PTT recordings: the actual requested route
was 0 and DSP applied selector was 0 throughout.

## Address correction: requested ARM route vs applied DSP selector

Exact original Thumb source:

- `C0094670` is a **ROM literal pool location** containing
  pointer `0xC235DB80`, not itself the route RAM location.
- `C00945D0` reads/writes `*(C235DB80 + 0x0C)`
  = **C235DB8C**, storing requested route 0, 1, or 2.
- Diagnostic-v3 ARM `ZJ` response p[5] reads
  `BYTE(0xC235DB8C)`. This **does observe requested route**.
- The stock DSP applied source selector is independent:
  **1182670A** (captured separately in the DSP record).
  The audio-route enable must traverse DSP message
  `0x00F32801` and class0/cmd0x11 before the applied selector
  is guaranteed to match. The original ARM deferral routine
  posts nothing in route=2 state.

This corrects a misleading address offset in the initial
busy-gate research note. The live `ZJ` byte and the
DSP selector are distinct but the ARM requested-route address
**is exactly C235DB8C**, not C235DB8C+12.

## Receiver and codec status in the two archived PTT transitions

During PTT the DSP snapshot shows both receiver tasks
`RX0=0, RX1=0`, consistent with the earlier class0/cmd0x12
static stop-event policy. Neither capture had Bluetooth active
(selector 0), so neither establishes that +16 survives PTT.

DSP codec-request byte at **11820DC6**:

- In epoch 9: first PRE record has request 0; first POST
  record has request 1, and the remaining records stay at 1.
- In epoch 12: all recorded PRE/POST records have request 1.

So we have direct evidence of a changing **DSP codec request** across
one PRE/POST boundary during stock PTT. The precise physical
I2C register-write completion and its absolute timing are not known.

The diagnostic-v3 DSP logger explicitly writes
`m.r39_value=0; m.r39_observed=0`; therefore **zero of 32**
combined PTT PRE/POST records contains real WM8946 R39 readback.
A requested value 1 at 11820DC6 is NOT equivalent to R39=1.
No statement about electrical input mux is justified by this data.

## Pinned stock C674x R39 writer

`1181B880` constructs a **full register write** with
`R39<<16` plus these low-bit mux choices (mode flags passed
as arguments, not directly observed analog routing):

| left_flag (A4) | right_flag (B4) | requested R39 low nibble |
|---:|---:|---:|
| 0 | 0 | 0x5 |
| 0 | 1 | 0x1 |
| 1 | 0 | 0x4 |
| 1 | 1 | 0x0 |

The request is passed to `11813000` at `1181B898`.
The three direct call sites within the captured stock L2
disassembly are `11808F00`, `1180D364`, `11811350`.
The initial boot call uses a4=1, b4=0 and requests 0x4.
It does not prove the later PTT request is 0x4.

Codec-request helper `1181D400` is called at both
`11803D04` and `11809494` (not just the latter).
These paths may alter the **requested** codec state, but do
not constitute physical R39 readback. Future read-only
instrumentation should capture the command to `11813000`
with register ID and value, completion/ack if available,
the current DSP selector, PTT mode and source validity.
Without an actual register read or bus observation, label
this *last requested R39*, not *observed hardware R39*.

## Combined qualification and next pass

What is now established:
1. RF PTT in two archived live tests sets busy word bit8
   while the receiver tasks stop; both return on PTT release.
2. Original ARM enables Bluetooth in route=2/deferred
   state if that same bit is set.
3. Original ARM cancels a deferred enable if disable occurs,
   preventing a later explicit retry from reactivating
   a disconnected route in the isolated instruction test.
4. Codec request is generated during TX (value 1 observed).
5. No physical codec register, PTT+BT microphone signal,
   or simultaneous RF receiver operation has yet been qualified.

Do not equate generic event D104 (set bit8) with the sole
physical PTT origin. The event producer C00CE5F4 has many
callers and may serve other audio tasks. The original stock
route retry can be reached indirectly from other events;
the experiment explicitly calls it, not the full RTOS.

Future offline tasks: match DSP codec request to actual
`11813000` register write event without changing stock
control flow, preserve source/fallback provenance, and
add an emulator transition fixture that fails closed when
the source becomes stale, route=2 or R39 unknown.
Live PTT+BT remains blocked pending dummy-load reconfirmation
and independent RF isolation; don't disable stock
receiver/PA interlocks.

## Reproducibility and evidence

Run from `<workspace>`:

```sh
V=analysis/emulator/.venv/bin/python
D=analysis/live-hw-probe/duplex-audio-offline-20261215
$V "$D/ptt_busy_audio_bridge.py"
$V "$D/codec_r39_provenance.py"
(cd "$D" && ../../emulator/.venv/bin/python -m unittest -v \
  test_ptt_busy_audio_bridge test_codec_r39_provenance)
```

Pinned evidence checksums are embedded in the scripts.
Outputs (precomputed, with no device access):

- `ptt-busy-correlation-20261215.json`
- `codec-r39-provenance-20261215.json`
- `ptt-busy-correlation-tests.log`
- `codec-r39-provenance-tests.log`

The stock source disassembly is pinned by SHA256.
Related source notes:
`BT-PTT-ROUTE-BUSY-AUDIT-20261215.md`,
`TX-SOURCE-ROUTING.md`,
`codec-followup.md`.
