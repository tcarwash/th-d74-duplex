# TH-D74 full-duplex outlook and staged qualification

2026-12-15: Updated after independent recheck of archived hardware
Gate1/2, Gate2 audio WAV, Bluetooth RX-only mic injection, and stock
PTT busy/codec telemetry. Distinguish confirmed evidence from hypotheses.

| Condition | Status | Evidence |
|---|---|---|
| ARM can retain PLL A while Band B TX | **Demonstrated at 50 mW** | Gate1/2 archived 2026-12-13 raw JSON, patched ARM |
| UHF D74 TX + VHF input detectable on A | **Demonstrated RF signal response** | Gate2: SMA 8 before, 102 K6 only, 129 both TX; both PLLs locked |
| RF isolation and usable sensitivity | **Not qualified** | Active ATT protection and possible desense; RSSI alone isn't demod |
| RX digital processing during stock TX | **Stopped** | Diagnostic-v3 PTT shows RX0/RX1=0 |
| RX audio during prior Gate2 TX | **Failed** | Gate2 audio WAV went silent on TX |
| Codec mux R39 requested path | **Known writer and predicted conflict** | Stock C674x full-write helper and AFA/MIC physical mapping |
| Codec actual R39 during TX | **Unknown** | Diagnostic v3 r39_observed=false, no bus capture |
| Bluetooth HSP mic -> DSP +16 in RX | **Demonstrated** | 500/1000 Hz exact recovered at 48kHz DSP, 25–30ms host-to-DSP |
| Bluetooth HSP mic -> DSP +16 while TX | **Unknown** | No combined BT/PTT target test |
| TX digital source independent of receive ADC | **Not qualified** | DSP path static trace only during RX; fallback may occur |
| Stable duplex at rated power | **Unknown** | Only bounded low-power conditions tested |

## Assessment

The **Tier A Bluetooth/digital-source** route is the plausible first
working duplex mode. We have two separately verified components:
(a) RF front-end carrier response and locked PLLs while 50mW UHF TX
is active; (b) a truly independent BT microphone PCM path into
the DSP during RX. These have *not yet been verified together*
during RF PTT. Audio output and receiver DSP services still shut
off in the stock TX state.

The shared WM8946 left ADC mux is a concrete reason that **local analog
mic + Band-A analog receive** is a worse first target. When the TX
codec route uses IN2L for mic, it cannot simultaneously digitize IN1L
for receive audio on that same left ADC. BT/digital TX can avoid
that contention if firmware safely retains the AFA selection and
keeps both receiver DSP tasks processing. This is a hypothesis
consistent with our source and wiring evidence, NOT yet a solution.

## What closes the experiment fastest

**Offline before flashing**:
1. Capture/characterize *requested* R39 SPI writes during PTT:
   `codec-spi-lab/` has tested passive parser and uninstalled
   DSP telemetry ring. Validate physical pin map and timings;
   serial write != register readback.
2. Prepare mode-gated audio policy: if full-duplex requested,
   use fresh BT/digital mic only; never fall back to analog
   left ADC silently. Preserve cancellation and normal
   half-duplex return on loss of BT or stale samples.
3. Keep RF analog ATT/interlocks and sub-MPU logic intact;
   do not apply an unconditional codec NOP across all
   analog and data modes.

**Later bounded hardware tests, only after reconfirming dummy load**:
4. In receive-only state with Bluetooth connected, exercise
   route/codec control and verify recorded +16 samples.
5. With separately approved low-power dummy-load TX and
   independent VHF signal source, capture ordered codec
   requests, selected audio source, RX0/RX1 state and
   received VHF audio; stop immediately if any inconsistent
   state occurs. Confirm TX waveform is not leaking
   received audio. This would be the first convincing
   simultaneous RF + RX demod + BT TX demonstration.
6. Subsequently quantify attenuator-induced desense,
   sensitivity, transmit harmonic effects and power /
   thermal behavior. Don't infer rated-power safety
   from the 50mW bench experiment.

## Practical probability

No numerical probability or hardware-power guarantee is justified yet.
Confidence is **high** that the first RF front-end and independent
microphone sub-problems are individually solvable.
Confidence is **moderate** that low-power Tier A duplex will
be possible with targeted firmware routing and DSP state
changes, because a key shared-ADC conflict is avoided.
Confidence remains **low/unknown** for usable receiver
sensitivity at normal TX power until isolation is measured.
Tier B local-mic full duplex likely requires a more elaborate
analog or right-channel routing solution, with unclear
hardware feasibility.
