# Open74: stock Bluetooth route deferral and PTT interaction (offline)

2026-12-15 local / Dec 16 UTC. Scope: pinned stock TH-D74 V1.11
ARM firmware and previous live receive-only Bluetooth captures.
No radio I/O, no firmware writes, no GPIO operations, no PTT or RF.
We execute stock ARM functions in Unicorn with RTOS, allocation,
timers and hardware callbacks stubbed, and inspect the existing
Ghidra project in read-only mode.

## Source selection: three distinct layers

* **Profile producer**: notification event `0x01300302` from the BT
  manager `C006FC00` enables the audio route. `0x01300402` from
  `C006FD34` requests disable. In audio-manager **state 1**,
  handler `C014DE32` routes enable to `C00945D0(1)` after
  status-byte checks, and `C014DE4A` routes disable to
  `C00945D0(0)` after its own checks. Their exact on-air trigger
  timing is not established by static dispatch alone.
* **Audio manager busy gate**: `0x00D10401` dispatches to
  `C014DE82` which calls `C0094264(message, 8)`: generic
  bit-index-8 setup stores `mask |= 0x100` at **C235DE7C**.
  `0x00D10601` dispatches to `C014DE8C` which calls
  `C00942C0(8,0)` clearing bit 8. Producer
  `C00CE5F4` calls `C00CE682` (D104) for nonzero
  param2 values other than 2, or `C00CE69A` (D106) for param2=2,
  when the state change reaches it through `C00CE4E2`.
  There are many upstream callers of C00CE4E2; this flag is
  **not proven to be a PTT indicator**. Do not label it TX busy.
* **DSP applied source**: `C00945D0` posts `0x00F32801`
  to DSP task 15 and `0x00D25601` to application task 16
  with byte 1 or 0. The DSP event eventually flows through
  `C00C5F98`, class0/cmd0x11, SHM `80000139`,
  DSP `11820801`, and applied selector `1182670A`.
  When headset SCO is active, hardware has shown selector 1 and
  recovered input in frame +16 at 48kHz. The stock **requested-route byte C235DB8C** is at
  `C235DB80+0x0C` and is exposed by diagnostic-v3 `ZJ`
  byte p[5]; it is **not** the DSP applied selector byte.

These are separately observable states; none is a substitute
for proof of a valid TX source during RF PTT.

## Stock route deferral and cancellation

`C00945D0(1)` when `(C235DE7C >> 8)&1` is set
stores route byte **2** and *returns without allocating or
posting* those two source notifications.

`C00945D0(0)` does not take that early return. It stores
route byte **0** and issues two source-disable notifications
even while busy.

`C009454E` checks route==2 and attempts `C00945D0(1)`
again, but this helper is reached from multiple call sites
(`C0063832`, `C00492DA`, `C00493C8`, and stock
route activation). The D106 clear-bit handler dispatches
separate table callbacks for index8:
`C00944BE` and `C0094502`. These do not directly call
`C009454E`. Therefore an *immediate or guaranteed automatic*
retry after every busy-clear is **not proven** here.
The isolated emulator explicitly calls retry to test
the original stock retry routine; do not interpret it as a
complete RTOS scheduling trace.

## Eight-step original Thumb execution

`bt_route_ptt_sequence.py` executes the literal stock
instructions of `C00945D0` and `C009454E`, with synthetic
bit8 changes in emulated RAM and external function stubs.
The sequence verifies:

| Scenario | Route byte | New DSP/App posts |
|---|---:|---|
| idle, enable | 1 | enable=1 twice (DSP/App) |
| busy, enable | 2 | none |
| busy, retry | 2 | none |
| busy cleared, explicit retry | 1 | enable=1 twice |
| busy, disable | 0 | disable=0 twice |
| busy, enable again | 2 | none |
| busy, disconnect/disable during pending | 0 | disable=0 twice |
| busy cleared, explicit retry after disconnect | 0 | none |

Crucially, a disconnected route in this isolated stock
routine cannot be resurrected just by calling the retry
helper. This is a strong **offline instruction-level invariant**,
not a proven physical headset disconnect/RTOS race result.

## Validation

`bt_busy_gate_audit.py` pins stock image SHA256
`6f742b8e6d5fb12235bb3d17febfa065fd14edb3a5c941c92befc5f1e9375a8a`
and validates handler mapping, event IDs, bit8 literals,
callback table pointers, route/deferred states, and the
executed eight-step scenario. It explicitly refuses
mutated firmware bytes. Four tests pass.

Additional Ghidra read-only source:
`BT-PTT-STOCK-FUNCTIONS.c`,
`BT-BUSY-MASK-WRITERS.c`,
`BT-BUSY-PRODUCERS.c`,
`BT-AG-STATE-PRODUCER.c`,
and xref inventories.
Decompiled C is an analysis aid, not a substitute for
the checked binary instructions and runtime state.
All Ghidra runs specify `-readOnly -noanalysis`;
no changes were saved into the stock project.

Run from reversing root:

```sh
analysis/emulator/.venv/bin/python analysis/live-hw-probe/duplex-audio-offline-20261215/bt_busy_gate_audit.py
cd analysis/live-hw-probe/duplex-audio-offline-20261215
../../emulator/.venv/bin/python -m unittest -v test_bt_busy_gate
```

Evidence:
`bt-busy-gate-20261215.json`,
`bt-route-ptt-sequence-20261215.json`.
No D74 USB/CAT access required.

## Implications for planned satellite duplex

Treat the following as separate gate conditions:
1. Headset HSP link paired vs active SCO, and fresh PCM.
2. BT source requested vs deferred route==2 vs applied DSP
   selector 1; a route request can be delayed.
3. When busy state changes, a pending route requires
   a confirmed retry/ack; don't infer a successful transition.
4. Disconnect/cancellation must invalidate any queued
   microphone source; never reuse stale PCM across sessions.
5. Stock DSP class0 cmd0x12 still explicitly stops RX0/RX1
   on TX entry; proving BT source independence in RX does
   not affect that RF/demod/PLL policy.
6. WM8946 R39 actual codec routing and ADC fallback under
   PTT, raw TX audio provenance, and RF isolation remain unmeasured.

Current preferred next phase is a **strictly offline**
transition observer specification that uses the existing
Diagnostic v3 selector and source-ring buffers, and marks
unknown states unqualified. Only after a newly verified
dummy load and isolation setup should a bounded stock
low-power PTT run be considered. No patches that override
physical RF interlocks are proposed.
