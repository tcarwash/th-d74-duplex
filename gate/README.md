# Duplex gate: keep band A's audio through a band B transmit (12/22/2026). OFFLINE, NOT FLASHED.

ARM (arm-duplex-gate-UNFLASHED.bin, $CA 0xfe37; base 9f7a35fd) = lock-pin logger plus modes D and B:
skips the stock band A shutdown and publishes a word at 0xC01A2BF0 ("DPL2" or "DPL1") for that one TX.
DSP (dsp-duplex-gate-UNFLASHED.bin, $CA 0xd562; base b8c1222a $CA 0x8360) = post-patch: 384 B gate at
L2 0x1183FD00, 7 CALLPs (RX0 stop x5, codec-to-mic x2). Core link id unchanged, SD modules stay valid.
Gate runs the stock helper unless the word is "DPL2", or "DPL1" with the Bluetooth route selected.

Limit: band A's discriminator and the radio's mic share the codec's left ADC. In mode D the transmitter
takes that input, so band B sends band A's audio: dummy load only. Normal use needs the Bluetooth mic
(mode B) or a DSP-generated source. Not tested: Bluetooth path, desense, local mic.

Build/test: python3 build.py; python3 build_dsp.py; uv run --no-project --with unicorn==2.1.4 python3 test_emu.py;
python3 test_gate_emu.py (small model of only the gate's instructions, not cycle-accurate silicon).

Bench plan (needs the operator's OK): dummy load, both bands EL, band A on NOAA. Flash DSP then ARM in separate
program-mode sessions, power-cycle. `lockpin.py run D`, the operator presses PTT about 2 s on band B.
Pass: NOAA stays audible and the band A ADC samples keep changing during TX.
Flash back DSP b8c1222a and ARM 9f7a35fd afterwards, power-cycle, restore settings.

## Result, 12/22 bench (FLASHED, FAILED, rolled back)
ARM 0xfe37 + DSP 0xd562: band A still muted on PTT; USB dropped and re-enumerated at both presses (20:57:38 with the
duplex mode not armed, 21:02:02 armed). Control press on ARM 9f7a35fd + DSP b8c1222a: no drop. Radio not seen to
reboot. Cause not found; the DSP gate is the main suspect (one press each). The emulator test passed, so do not rely
on it for hardware behaviour.

## Next candidate (NOT flashed): dsp-nop-bench-UNFLASHED.bin, $CA 0xeef7 (build_nop.py)
No new code: CALLPs at 0x1180EDC0 and 0x11809494 become NOP 5. Unconditional, so bench use into a dummy load only.
Pair with arm-duplex-gate (ZV D) or the lock-pin logger (ZV K) for the band A skip.
Entering programming mode for a DSP flash: hold PTT+1 at power-on. Never `zy.py fwprog` before a DSP-only flash.

## Bench 2, 12/22 21:54 (DSP nop build + lock-pin logger mode K)
Band A ADC stayed live through TX, no USB drop. Speaker stayed muted during and after TX until reboot (SM 0, BY 0,
LDA locked, DSP RX0=3, speaker buffer zero). Cause (inferred): the logger skipped all of C00C54D8(0), which also does
the ARM's bookkeeping (C00C5594 clears the band struct), so the post-TX restore did not rebuild band A.

## Fix (arm-duplex-fix-UNFLASHED.bin, $CA 0x9ecd; fix.c, build_fix.py, test_fix.py). NOT flashed.
Mode K now runs the stock suspend and holds back only its three hardware writes: DAC C00C5972 (@C00C54E4),
DAC C00C599E (@C00C54EC), RF board J/F C0063230 (@C00C54F6). The audio reset skips are unchanged.
test_fix.py PASS: no J0000/F40/DAC; TX steps identical; RAM differs from stock in 7 bytes (audio state and, I infer,
RF shadows).
