# Independent review of Gate 2 Audio v2 — 2026-12-15

Reviewed gate2-audio-root-cause-20261215.md, stock C674x disassembly,
and the newly generated Tap0/v2 binaries. No radio access or changes.

## Confirmed
- v2 SHA256 7b4cd10d40844d6c2bac5403425135ffb3c02367aa47b0f96b207c98cc216951;
  size 1048576; byte-sum 0x0085. Direct binary comparison with Tap0 shows
  exactly four different bytes, offsets 9494..9497.
- C674x 11809494 calls 1181d400 when record selector byte +3 == 2.
  This helper writes 1 to 11820db8 and 11820dc6; 1181d420 writes
  1 to 11820db8 and 0 to 11820dc6.
- Codec manager 11808da0 passes requested left/right selections to
  1181b880 at 11808f00. Static decode of 1181b880 constructs
  (39 << 16) | (a4 == 0 ? 1 : 0) | (b4 == 0 ? 4 : 0).
  This is a full R39 write, not a single-bit read-modify-write.
  Boot call 11811350 has a4=1, b4=0 and therefore writes 0x0004,
  not 0x0001 as the other audit states. Normal later RX settings
  are not established by the boot call alone.
- WM8946 datasheet Rev 4.5, input control table: R39[1:0] 00=IN2L,
  01=IN1L, 10=AUX1; R39[3:2] independently selects IN2R, IN1R,
  or AUX2. Both are per-side input PGA muxes.
- Datasheet R49[6] BYPL_TO_OUTL routes the LEFT PGA output to left
  output mixer. It is downstream of the shared input selector, not a
  dedicated IN1L bypass. R50[6] is analogous for right PGA.
  No direct left analog input to right ADC routing established.
  If board wiring and chip ID are as documented, this rules out the
  proposed simple analog bypass for simultaneous local mic and AFA.
  Datasheet: https://d3uzseaevmutz1.cloudfront.net/pubs/proDatasheet/WM8946_v4.5.pdf
  Relevant pages 23–25, 54–56, 132–133. Text verified; web screenshot
  retrieval failed. Exact part marking and physical net mapping not
  independently checked in this pass.

## Qualification blockers
The new four-byte difference establishes intended binary mutation, not
safe mode-specific behavior. The extra NOP is unconditional across TX
sources. If a local analog mic TX path still reads left ADC, receive
audio could enter the transmitter instead of microphone audio. USB,
Bluetooth and digital TX source independence needs mode-specific
verification, including transition and abort recovery. Do not deploy
the unconditional candidate as general-purpose firmware.
Gate 1/2 evidence is cached PLL and RF-response data, not direct
measurements of every rail, or sensitivity, or safe higher-power operation.
Historical audio recording lacks a confirmed flashed-image SHA.
Preserve ATT and all RF protection; no power escalation recommendation.
Prioritize offline TX audio-source tracing and non-mutating synchronized
raw ADC/codec selection telemetry. No changes to the shared candidate.
