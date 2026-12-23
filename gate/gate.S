/* Duplex gate for the DSP: keeps band A's receive audio through a band B transmit.
 * Replaces 7 CALLPs: five to the RX-slot stop helper (0x1181e1e0, a4 = slot byte) and two to the
 * "codec left input to mic" helper (0x1181d400). Stock helper runs unless the ARM published a magic word.
 *   "DPL2": bench mode (the transmitter then hears whatever the left input hears, i.e. band A)
 *   "DPL1": only when the DSP's applied route selector is 1 (Bluetooth mic)
 * Every register is preserved: only B0..B2 are used and they are saved. */
        .text
        .global duplex_rx0_gate
        .global duplex_codec_gate
        .macro  PROLOG
        addk .s2 -16,b15
        stw .d2t2 b0,*+b15(4)
        stw .d2t2 b1,*+b15(8)
        stw .d2t2 b2,*+b15(12)
        .endm
        .macro  DECIDE skip, stock
        mvkl .s2 0x01848300,b1          /* MAR for 0xC0xxxxxx: ARM memory must be uncached */
        mvkh .s2 0x01848300,b1
        ldw .d2t2 *b1,b0
        nop 4
        mvk .s2 9,b1
        and .l2 b0,b1,b0
  [b0]  b .s2 \stock
        nop 5
        mvkl .s2 duplex_flag,b1
        mvkh .s2 duplex_flag,b1
        ldw .d2t2 *b1,b0
        nop 4
        mvkl .s2 0x44504c32,b1
        mvkh .s2 0x44504c32,b1
        cmpeq .l2 b0,b1,b2
  [b2]  b .s2 \skip
        nop 5
        mvkl .s2 0x44504c31,b1
        mvkh .s2 0x44504c31,b1
        cmpeq .l2 b0,b1,b2
  [!b2] b .s2 \stock
        nop 5
        mvkl .s2 0x1182670a,b1
        mvkh .s2 0x1182670a,b1
        ldbu .d2t2 *b1,b0
        nop 4
        cmpeq .l2 1,b0,b0
  [!b0] b .s2 \stock
        nop 5
        .endm
        .macro  EPILOG
        ldw .d2t2 *+b15(4),b0
        ldw .d2t2 *+b15(8),b1
        ldw .d2t2 *+b15(12),b2
        addk .s2 16,b15
        .endm

duplex_rx0_gate:
        PROLOG
        mvkl .s2 0x11827438,b1          /* only band A's slot; other slots stop as usual */
        mvkh .s2 0x11827438,b1
        mv .l2x a4,b0
        cmpeq .l2 b0,b1,b0
  [!b0] b .s2 rx0_stock
        nop 5
        DECIDE skip, rx0_stock
skip:   EPILOG
        b .s2 b3
        nop 5
rx0_stock:
        EPILOG
        b .s2 stock_rx0_stop
        nop 5

duplex_codec_gate:
        PROLOG
        DECIDE cskip, codec_stock
cskip:  EPILOG
        b .s2 b3
        nop 5
codec_stock:
        EPILOG
        b .s2 stock_codec_mic
        nop 5
