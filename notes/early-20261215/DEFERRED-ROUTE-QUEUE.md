# Source-route deferral during DSP reload — 2026-12-15
Read-only original ARM image and isolated Unicorn execution.
No device connection, no patch, no RF.

## Queue
DSP-control handler 0xC00C38BC calls 0xC0093D3C with current-message
pointer in 0xC235CB30. Queue at 0xC235D1E8 holds eight pointers and
count at +32. The original code stores a pointer only if count < 8.
Slot 3 leaves the route event ID unchanged. Handler returns 0x7f
even at capacity. The drain at C0093D5A reposts retained messages in
order to task 15, decrementing count to zero. Four synthetic sequences
were executed through original wrapper, enqueue and drain instructions.
Only mailbox post C0093B32 and final callback C0093BE4 were stubbed.
1,0 -> 1,0; four alternating pairs -> same; eight ones then zero ->
eight ones; 0,1,0 -> same. Ninth request is not retained. This is not
a real BT disconnect reproduction, nor proof of a leaked message;
ownership and later callbacks in RTOS are unverified.
The queue is shared with other deferred events, so backlog need not
consist entirely of source-change events.
A future source-status readout must distinguish connection availability,
requested source, active DSP selector, queued state, and valid stream
data; do not assume that a posted route-zero event has completed.

## Producer tracing
The 0x01300302 and 0x01300402 literals are at C006FF4C/C006FF50.
Stock code at C006FC44/C006FC92 creates 0x01300302 notifications from
task 0x13, second specifically to audio task 13 when profile/result
byte r5 equals 1; payload bytes +8/+9 carry result/profile.
The audio handler C014DE32 requires +8=0 and +9=1 to request route 1.
C006FD34 produces 0x01300402 with two status bytes; C014DE4A
requires +0=0 and +1=1 to request route 0. Exact Bluetooth module
event/opcode semantics and physical link state remain to be traced.
No real RTOS, headset or DSP execution in this pass.

Reproduce from project root:
analysis/emulator/.venv/bin/python analysis/live-hw-probe/duplex-audio-offline-20261215/route_queue_audit.py
Evidence route-queue-evidence.json.
