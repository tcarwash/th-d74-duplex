# Cross-band full-duplex: offline audio isolation, 2026-12-15

Scope: read-only analysis of pinned V1.11 images and historical captures. No
radio I/O, new firmware image, transmitter activation, or protection changes.
Reproduce from repository root:
    analysis/emulator/.venv/bin/python analysis/live-hw-probe/duplex-audio-offline-20261215/audit.py

## New evidence
- Three Unicorn runs of original ARM C008F83E and C009007C dispatcher (downstream
  handlers stubbed) return successfully and call the same four handlers with 1,
  regardless of input registers. Selector table C013FCB8: 28->C009035C,
  31->C00903AC, 3A->C0090404, 01->C00902E0.
  Some paths lead via C00A2EE0 to table C00A30DC and C00C6DB4 queue builder,
  others to DSP parameter handlers. The target peripheral semantics remain
  unresolved; these are not proven mute writes.
- GPIO selector 0x32 resolves to firmware mapping bank 7 pin 13. The board net
  identity and function are not proven. Do not alter it on this evidence.
- DSP global command 0x12 requests TX state and schedules TX start plus separate
  RX0 and RX1 stop events. Previous experimental builders zero only EDC0
  (RX0); EDC4 (RX1) remains. The two selectors are not yet physically mapped.
  See d74-ptt-policy-audit-20261213.md and stock DSP excerpts.
- USB feeder 11815420 has an independent buffer/control state: byte +8 selects
  a transition path; byte +7 == 1 selects sample copying in normal path.
  This does not prove a PTT-induced USB mute. Existing DMR_TAP_BAND override
  operates inside feeder hooks, so a missing feeder call can conceal valid raw
  ADC samples. Raw discriminator pointer array is 118273F0 (two input slots).
- WAV median 1 kHz amplitude 1044.485 -> 1.628 counts, 56.145 dB suppression.
  The positive DC offset during 1.4–2.0 s fits a zero-asymptote exponential
  with 0.880 s time constant. This is consistent with a switched analog path
  or downstream signal conditioning; it does not locate the cause.
- Historical Gate2 audio script configures IO2; the WAV has no image SHA,
  synchronized state trace or indication of the optional ZGR flag. The
  candidate report says offline/unflashed. Do not infer which DSP binary
  produced the capture or treat the separately recorded RF ADC snapshots
  as simultaneous with it.

## Proposed next diagnostic, not built or deployed
Instrument the unmodified protection/control behavior. Correlate these four
observations on a single clock:
1. physical receive signal/SMA/SQA and PLL status;
2. raw DSP input slots before mode-specific gating, block counts and tone/DC
   statistics (both inputs, with explicit physical A/B mapping in RX first);
3. RX0/RX1/TX record states and event bits, before and after stock transitions;
4. USB feeder call counts, source buffer tone/DC, and feeder flags +7/+8.
Only then decide where to change audio routing, keeping the existing TX
protection, PA sequencing and receiver isolation checks. Use passive RX-only
qualification first; any future RF overlap test needs a verified isolated
bench setup and operator approval. Do not defeat the global TX state, bypass
both receiver stops or manipulate unknown GPIO nets. This is a diagnostic
plan, not a qualified full-duplex implementation.

Evidence.json includes full per-window statistics, hashes and emulation
traces. ARM and DSP excerpts accompany it. No C674x CPU execution claimed.

## New Bluetooth microphone timing evidence (2026-12-15)

See `BLUETOOTH-VOICE-SOURCE-GATE.md` for live RX-only source qualification
and latency findings. A deterministic Linux headset reliably feeds 500Hz
and 1kHz tones to DSP input +16 and measured ~25–30ms host-to-DSP
software latency in two trials. This does **not** qualify TX+RX duplex.
A conservative evidence-gated abstract model is in
`bluetooth_duplex_gate.py` with `test_bluetooth_duplex_gate.py`.

## Stock route busy/deferred behavior (offline, 2026-12-15)

`BT-PTT-ROUTE-BUSY-AUDIT-20261215.md` traces audio-manager
busy-bit8 events, requested vs applied Bluetooth source, and the
stock deferred-route byte. Original V1.11 ARM functions were
executed through an eight-stage enable/busy/disable/retry sequence
with controlled stubs. This preserves the existing RF PTT policy;
bit8 must not be equated with PTT without additional evidence.

## Physical PTT busy-gate correlation and codec request (2026-12-15)

`PTT-BT-CODEC-CORRELATION-20261215.md` reconciles two archived
live RX->PTT->RX recordings with original stock ARM route semantics
and pinned stock DSP R39 writer instructions. PTT correlates with
the *same* bit8 (`C235DE7C & 0x100`) used to defer BT
source activation; the actual BT route was 0 during both
old tests. The codec request becomes 1 during PTT, but actual
WM8946 R39 remains unobserved. Two read-only auditors and
fault-injection tests are included.

## Codec request observation and updated duplex outlook

`codec-spi-lab/README.md` documents a tested passive GPIO SPI
decoder and a pure-data, bounded R39 event recorder prototype.
These operate **offline**, so no actual R39 write timeline has
been acquired yet. `DUPLEX-OUTLOOK-20261215.md` reconciles
the raw Gate2 50mW front-end result, failed Gate2 receive
audio, and independently proven HSP microphone route.
`duplex_evidence_review.py` rechecks raw Gate2 JSON with
pinned hashes and rejects incomplete RF evidence.

## New 50 mW duplex bench preparation and live RX coexistence

`duplex-lab/BENCH-STATUS-20261215.md` contains the new controlled
no-PTT rehearsal and test readiness. The D74 simultaneously
received NOAA USB audio and a known 1k/500Hz Bluetooth mic source
on DSP +16. The notebook preserves both streams and the
read-only cross-host readiness receipt. These do **not** claim
full duplex or RF transmission. Physical dummy-load
reconfirmation and a guarded TX firmware/procedure remain required.

## Live Bluetooth->UHF RF modulation, receiver still stops (2026-12-15)

`duplex-lab/BT-PTT-LIVE-RESULTS-20261215.md`: five bounded
~0.575s nominal 50mW UHF PTT trials with a user-confirmed D74
dummy load and a second loaded K6 left idle. The D74 maintained
DSP selector=1 and input+16 1kHz BT PCM while TX. Independent
16s continuous RTL capture decoded the same 1kHz on UHF FM RF,
with zero RF IQ clipping at fixed 38.6dB gain. A full concurrent
8-pair DSP trace showed RX0=RX1=0 and codec request=1 with
Bluetooth selected, but R39 physical readback unknown.
This is **not yet full duplex**. The original radio state was
restored after each pulse. Avoid unguarded Gate2 Audio v2 flash.

## Guarded duplex paired image prototype (offline, 2026-12-15)

`guarded-dsp-20261215/GUARDED-DUPLEX-CANDIDATE-20261215.md`
describes source-built ARM/DSP paired firmware derived from the
already field-proven Diagnostic-v3 base. The new ARM image preserves
`ZJ` while adding source- and EL-power-gated `ZG2`/`ZG0` CAT.
The DSP image preserves original diagnostic capture hooks and
rewrites only the original RX0 stop and codec TX input-switch
CALLP sites to source/power/MAR-guarded wrappers that otherwise
call stock routines. Actual ARM hook machine code runs through
25 Unicorn cases; the C674x shim is statically compiled and
validated but **has not yet executed under a real/emulated C674x**.

The `*OFFLINE_NOT_FLASHABLE.bin` outputs are NOT installed,
have NO radio-side Bluetooth-disconnect auto-dekey interlock,
NO physical R39 verification, and NO demonstrated simultaneous
received voice during RF transmit. Do not flash these experimental
candidates. The existing live D74 Diagnostic-v3 firmware remains
the operational baseline.

## Independent gate review and new full-register shims (same day)

Read `guarded-dsp-20261215/FLASH-READINESS-20261215.md` for
current status. An independent adversarial review found a serious
C674x ABI caller-register clobber bug in the initial C wrapper; those
images were never flashed. A corrected dual-CPU build now preserves
52 volatile DSP registers via assembly veneers, verifies both
`PC 0` and `PC 1` equal nominal EL (3), publishes ARM opt-in
through a CP15 cache line clean, and clears ZG2 on receiver
restoration. 34 Unicorn ARM hook cases, 7 image/assembly cases,
and the ZJ/ZG CAT checks pass.

The real D74's latest read-only power settings were **PC 0,3;
PC 1,0**: not eligible to arm. The radio-side BT-loss de-key
interlock and native C674x execution validation are still missing.
`guarded-dsp-20261215/flash_readiness.py` intentionally exits
nonzero, reporting `BLOCKED_NOT_FLASH_READY`. No new radio
flash, RF TX or configuration writes occurred in this pass.

## Live C674x code emulator and abort-policy modeling (later 2026-12-15 pass)

`guarded-dsp-20261215/C674X-EMULATOR-LAB-20261215.md`:
built the open Ghidra C6000 extension in an isolated home,
loaded/executed our actual patched DSP firmware under Ghidra
p-code, and discovered a **failing register B20 full-wrapper
restore test** even though an isolated LDW decoded/executed
correctly. The cause is not yet isolated, so the paired
duplex firmware is **not flash-ready**. A separate pure
offline one-shot HSP watchdog model now passes 9 tests,
but has no radio-side de-key actuator/timer.
