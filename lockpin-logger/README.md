# Band A lock-pin logger (2026-12-22, offline build, NOT FLASHED)

Question: which step of a Band B key-up makes Band A lose its PLL lock (LDA = GP0[15])?

## New finding: the 12/19 "ARM sends no Band A command" conclusion was wrong
Running the stock code from the radio's current image in an emulator (`test_emu.py`) shows that before a TX the ARM
itself sends `J0000` and `F40` (F = 0x04) to the RF board: handler C00C3D8C -> C00C54D8(0) -> C0063230. That is Band A's own
PLL/enable register pair. The ZW6 trace had already recorded this call before every pulse.

- ZW4 skipped it, but still ran the Band A audio reset (C009216C(0)), and LDA was not measured on ZW4.
- ZW5 to ZW9 ran it again (the stuck-mute fix). The only LDA measurement (ZW9) was therefore taken with Band A
  switched off by the ARM, so it says nothing about the sub-MCU or the hardware.
- No pulse so far has left Band A completely alone. Mode K below does.
- In TX step 7 the ARM also writes zero to DAC channels 0 and (depending on the band) 5 for Band A (C00C5680 ->
  C00C599E(0,0)); probably front-end tuning, not checked on the schematic.

Not proven: that Band A stays locked when those commands are left out. That is what the test is for.

## Build
`python3 build.py` -> `arm-lockpin-logger-UNFLASHED.bin`, sha256 346d1d3b..., $CA 0x833e. It is the ARM image now on the radio
(9f7a35fd, $CA 0xf4c1) plus 1,456 bytes in free space at C01A2400, eight redirected calls and one CAT command (`ZV`).
DSP unchanged. Off by default; one TX per arm; refuses unless receiving and both bands are at EL.

Checks: `uv run --no-project --with unicorn==2.1.4 python3 test_emu.py` and `python3 lockpin.py --self-test`, both PASS. With the
logger off or in mode L, all serial commands, DAC writes and stock calls equal the current firmware's. In mode K the
transmit steps are the same; only the Band A commands are missing.
Not covered: real timing, interrupts, the RF board's answers, and what Band A does after a mode K pulse.

## Bench (each flash and each key-up needs the operator's go-ahead)
1. Copy this folder's `arm-lockpin-logger-UNFLASHED.bin` and `lockpin.py` to the ThinkPad. Flash the ARM image as usual
   (thd74flash.py flashstock, --checkbytes 15bc); the radio must then report $CA 0x833e.
2. Dummy load on. Band A 162.550 FM, Band B 446.000 FM, Band B active for PTT, both EL, VOX off.
3. `lockpin.py status`, then `lockpin.py run L` and press PTT for about 1 s. Expected: LDA drops at "Band A shutdown".
4. `lockpin.py run K`, same PTT. This is the deciding pulse.
5. Listen for NOAA on Band A after each pulse. If it stays silent, power-cycle.
6. Flash 9f7a35fd back (rollback: ThinkPad ~/open74-ui-overlay-20261221), check $CA 0xf4c1.

| Mode K result | Meaning |
|---|---|
| Locked in every sample | The cut was the ARM's own command. Duplex is worth reopening; next is the audio path |
| Lost at step 6 | The Band B PLL set-up, or the sub-MCU reacting to it, takes Band A down |
| Lost at step 8 or later | The PA switch ('D'), power control or our own RF. 'D' bits are the next thing to vary |

Commands are queued on a serial line and steps are about 10 ms apart, so a drop seen in the gap after a step may be
that step's delayed effect. The script never keys the radio. It also saves live LDA and Band A ADC samples during TX.
