# Stock DSP TX-source routing follow-up — 2026-12-15
Offline only. This supplements codec-followup.md and the other thread's
gate2-audio-root-cause-20261215.md; original candidates are unchanged.

## Source paths
At 11805700, a11 preserves the frame pointer. 11805764 loads frame+16
into the conversion helper (candidate Bluetooth input). The local branch
1180586c loads frame+0; RX0 processing at 11805980 also loads frame+0.
The older dsp_tx_path.md assertion that frame+8 is the primary microphone
is therefore not a sufficient description of the actual TX input path.
The board-level serializer mapping is taken from the preceding schematic
audit, not measured independently here.

The selector byte at 1182670a is read at 11805780 and 1180584c, with the
branch at 11805850 selecting the alternate path 11805934 when nonzero.
Both branches converge on working buffers including 11827370 (16k TX
float audio) and 118272e8. The alternate branch still has processing
and enable conditions: a nonzero selector alone is not proof of usable
Bluetooth audio or of absence of all analog mixing.

The event handler 11804198 calls 1181d6e0 (reads 11820801); the result
is stored at 1182670a at 118041a8. The event bit is 26 of 11826700.
Following the SHM command writer upstream remains open. The local
and alternate input branches need mode-specific runtime correlation.

## Another codec transition
Direct L2 call inventory: 1181d400 is called at 11809494 AND 11803d04.
The latter is in 11803b60's event processing: bit6, parameter from
1181d7e0 (1182083c) equals 5, and 1181bc00 (either of global receiver
request bytes +2/+3 at 11827430 equals 1) is false. This condition is
static, not a confirmed Bluetooth or ordinary PTT event.
R39 writer 1181b880 also has direct calls at 11808f00, 1180d364,
11811350. The additional call 1180d364 is on a codec sequencing path.
Therefore NOP at 11809494 is not a general guarantee of stable mux.
The direct-call inventory does not rule out indirect calls or calls
outside L2. Do not add speculative patches to these sites.

## Qualification model
source_conflict_model.py is a host-only acceptance specification, NOT
firmware and NOT emulation of stock DSP. It insists on independently
verified, fresh, valid, non-left-ADC TX source, no fallback pending,
verified receive route and AFA selection. Unknown/analog always fail.
The differential unfiltered host fixture rejects receive audio appearing
in the intended TX stream, silence and mixed sources. It is not a real
waveform or RF qualification; real filters require a measured tolerance.

Tests: 15 stock byte-checked instruction anchors, 1280 combinations
(5 source enums x 256 flag combinations; only 3 abstract fully qualified
combinations accepted), stale/lost/fallback conditions and fixture.
Four test groups pass. This is not evidence that any real TX mode is
qualified. USB playback endpoint and firmware TX input route remain
unestablished. Synthesized modulation must be checked for any mic or
fallback dependency, including voice modes. Bluetooth audio is strongest
next voice lead, not yet proven. No power escalation or protection changes.

## Next work
Trace ARM->SHM source-selection command and mode/connection fallback,
then qualify a read-only observation of raw input blocks, actual selected
source, codec request/selection and output sample provenance. No live
test harness invoked; no DSP image generated or modified.
Existing Gate2 audio v2 SHA remains
7b4cd10d40844d6c2bac5403425135ffb3c02367aa47b0f96b207c98cc216951.
