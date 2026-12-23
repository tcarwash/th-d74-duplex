# Cross-band full duplex: PARKED 2026-12-19

Why: during Band B TX the Band A PLL lock-detect (LDA = GP0[15]) drops for the
whole transmission and the Band A ADC input is dead flat (+-1 LSB). The ARM sends
no Band A command at TX start; the cut comes from the RF sub-MCU IC661 (no
firmware available) or RF-board hardware. Details:
- ../schem-tx-mute-20261219/README.md (schematic + GPIO evidence)
- guarded-dsp-20261215/duplex-first-test-20261216/step5-v9/ (pulse receipts on ThinkPad)
Ruled out: ARM AF calls (ZW7), ARM GPIO (ZW9), DSP mix (ZW8), codec mic switch (tone pulse).
To reopen: meter 33RA during a stock EL dummy-load TX (0 V = sub-MCU power-off;
3.3 V = PLL unlocked with power on, then try re-sending Band A PLL setup mid-TX).

Radio restored 2026-12-19 06:24/06:29 UTC to OpenD74 v19 pair from 12/14
(ARM bf8855b1 $CA 0x4464, DSP 367a2cd7 $CA 0x131e), staged in ThinkPad
~/open74-v19-restore-20261219 with flash logs.

## Correction 2026-12-22
"The ARM sends no Band A command at TX start" is wrong: stock C00C54D8(0) sends J0000 and F40 to the RF board just before
TX, and ZW9 (the only LDA measurement) ran it. The sub-MCU/hardware conclusion is therefore unproven. See
../duplex-lockpin-logger-20261222/README.md for the emulator evidence and a logger build (not flashed).
