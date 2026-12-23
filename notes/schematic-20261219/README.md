# Band A TX-time mute: schematic pass + GPIO re-read (2026-12-19, offline)

## Verdict
Band A's PLL lock-detect line drops for the whole Band B transmission, so the
Band A receiver (synthesizer, and with it the IF/AFA path) stops working at TX.
The ARM sends no Band A command at TX start, so this is done by the RF sub-MCU
IC661 (STM32F051, firmware not in the updater) or by RF-board hardware.
Not fixable from ARM/DSP firmware as far as we can see.

## Evidence
- Service manual (th-d74e_service.pdf) p51: LDA (Band A lock detect, CN501 pin 18
  from TXRX board) -> OMAP ball A1 ACLKR = GP0[15]; LDB -> AFSR = GP0[13];
  PTT -> AXR15 = GP0[7] (matches live PTT finding).
- ZW9 pulse 05:26 UTC (step5-v9-execute-20261219T052643Z.json), GPIO IN_DATA01
  (0x01E26020): pre 0x..f481 (GP0[15]=1), every TX snapshot 305-759 ms
  0x..2401/3401/6401/7401 (GP0[15]=0, GP0[13]=1), post 0x..b4d1 (GP0[15]=1).
  => Band A PLL unlocked (or unpowered) during TX; Band B PLL locked.
- Tone pulse 06:08 UTC: Band A ADC flat +-1 LSB, no mic tone => AFA line is dead,
  not a codec switch.
- p53/Fig.8 (p11): IC281 (Band A IF) on 33RA; 33RA = IC579, enable 33RAS from IC661
  (also Q582 -> 47RA). IC662 gates IC281 serial bus with 33RAS. Q14 makes ATT
  from 144TS/430TS (receiver attenuator on any TX), separate from 33RA.
- 12/13 "PLL A locked during TX" came from cached sub-MCU/CAT status; the direct
  LDA pin contradicts it.

## What would separate the two remaining causes
- Meter/scope on 33RA (or 33RAS) during one stock EL dummy-load TX:
  0 V => IC661 powers Band A off; 3.3 V => PLL unlocked/retuned with power on.
- Only firmware lever left: re-send Band A PLL setup (C00C54D8-style) mid-TX.
  Useless if 33RA is off; untested sub-MCU behaviour in TX state.
