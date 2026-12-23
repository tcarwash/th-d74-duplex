# Hardware result, 2026-12-22 20:13-20:20 PT (operator approved; dummy load; operator pressed PTT)
Logger ARM flashed ($CA 0x833e verified), two Band B key-ups at 446.000 EL with Band A on 162.550, then 9f7a35fd flashed
back ($CA 0xf4c1 verified). DSP b8c1222a unchanged.

| Run | Band A lock pin |
|---|---|
| L (stock) | locked through TX prepare (0.36 ms), unlocked by 3.4 ms, before the Band B PLL commands; 0 of 7 TX samples locked |
| K (Band A left alone) | locked in every log entry and all 57 live samples of a ~4.1 s TX |

So the RF board and sub-MCU keep Band A's PLL locked during Band B TX; the 12/19 loss of lock was the ARM's own J/F shutdown.

Audio: the operator heard NOAA go silent. In both runs the Band A ADC samples during TX are a flat, slowly decaying DC level, so
the audio is still cut after the PLL: likely the DSP's codec switching the left input to the mic (no duplex gate in this
DSP), not proven. Not checked: whether Band A really receives (RSSI/S-meter), desense.

Raw: ThinkPad ~/open74-lockpin-20261222/ (session.log, lockpin-{L,K}-*.json, flash-logger.log, flash-restore.log).
