# Full-duplex source gate: newly confirmed Bluetooth mic path

Updated after physically instrumented receive-only HSP experiments
2026-12-15. This supplements `TX-SOURCE-ROUTING.md`,
`SATELLITE-DUPLEX-SOURCE-CONTROL.md`, `codec-followup.md`, and the
unchanged Gate2 evidence. It does not authorize firmware modification.

## What is newly proven

- A Linux HSP headset can connect automatically to the stock TH-D74
  HSP Audio Gateway, using the expected `AT+CKPD=200` headset button.
- 8kHz mono SCO PCM test tones, selected on the ThinkPad, are present
  in the DSP's pre-frame **+16** input buffer at the same known
  1kHz and 500Hz frequencies and become zero when the source is silent.
- DSP source selector **1** activates when Bluetooth audio connects;
  it returns to 0 after headset disconnect.
- The stock receiver remains operating in the tested **RX-only** mode.
- Software-timestamped test puts host SCO send -> DSP +16 timing around
  **25–30ms** in two independent pseudorandom tests (150 and 170
  snapshots), without invoking PTT or firmware changes.

These findings are direct runtime support for the earlier static DSP
analysis in `TX-SOURCE-ROUTING.md`: `frame+16` is a real Bluetooth
microphone input, and selector 1 is meaningful. They DO NOT show
that +16 is used by the TX processing chain under active RF PTT.

## Fail-closed gate mapping

`bluetooth_duplex_gate.py` loads pinned positive evidence and the
existing abstract `source_conflict_model.py`. It reports:

- RX Bluetooth microphone to DSP +16: **qualified**.
- Nonzero selector 1 during RX: **qualified**.
- Bluetooth mic valid in active TX/when PTT asserted: **unknown**.
- Codec actual WM8946 R39 mux during TX: **unknown**.
- Source does not fall back to left ADC or mix receive audio: **unknown**.
- Band-A PLL / both receiver tasks retained during TX: **not qualified**;
  prior stock Gate2 trace instead showed receiver stops and Band-A PLL off.
- Separate RF TX/RX isolation and PA power: **not qualified**.
- Audio compatibility for simultaneous satellite TX/RX: **REJECT**.

Do not set a gate simply because a parameter or source selector is
nonzero. Require mode-specific waveforms and both controller and RF
observations. Host model flags are conservative placeholders rather than
physical measurements of the unknown states.

Reproduce:

```bash
cd <workspace>/analysis/live-hw-probe/duplex-audio-offline-20261215
python3 -m unittest test_source_conflict_model test_bluetooth_duplex_gate
python3 bluetooth_duplex_gate.py
```

Output `bt-duplex-gate-20261215.json`. This leaves actual
transmission authorization unchanged.

## Next safe engineering tasks

1. Trace upstream callers of the ARM SHM class-0/command-0x11
   audio-source setter `C00C5F98`, differentiating BT-connect and
   PTT events, fallback and codec route request. Class-0 handler
   `80002620` and DSP event bit26/`1182670A` are known from static
   stock trace.
2. Instrument actual WM8946 codec R39 readback, source validity
   and per-mode audio provenance **without disabling any receiver/PA
   protection**.
3. Build an emulator mode-state fixture for headset selected ->
   PTT requested -> receiver preservation -> disconnect/abort,
   with every unknown path returning to stock half duplex.
4. Only after the newly moved radio's dummy load and attenuated
   RF isolation setup are explicitly reconfirmed, consider
   a bounded stock low-power TX check. Simultaneous on-air duplex
   remains blocked pending radio-side hardware qualification.

Overall: the audio-source choice is now considerably better grounded;
the most important open blockers are still the RF and codec policy gates.

## Stock audio-manager busy gate traced offline (2026-12-15)

See `BT-PTT-ROUTE-BUSY-AUDIT-20261215.md`. The D74
handles BT profile enable/disable messages separately from generic
audio busy flag bit 8 at C235DE7C. Enabling while that bit is set
makes the route pending (value 2) without DSP notification; disabling
while busy issues an immediate route-zero request and cancels the pending
enable. This behavior was executed using pinned original ARM Thumb
instructions in a stubbed Unicorn environment. The event producer of
bit8 has many callers and **is not yet identified as PTT**.
Neither asynchronous RTOS retry timing nor live RF PTT is qualified.
