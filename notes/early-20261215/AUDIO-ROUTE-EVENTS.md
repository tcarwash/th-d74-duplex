# ARM audio-route events — 2026-12-15
Stock V1.11. Offline only. No radio access and no firmware patches.

Audio manager state 1 handles 0x01300302 (index 17, C014DE32) and
0x01300402 (index 18, C014DE4A), previously identified in beep.md
as route enable/disable. The stock route function C00945D0 was executed
in Unicorn with message allocation/post, amp/timer calls stubbed.
Mask at C235DE7C bit 8 and route byte C235DB8C determine behavior.
Four cases verified:
- request 0, bit8 clear/set: route=0, post F32801 byte 0 to DSP task
  and D25601 byte 0 to App.
- request 1, bit8 clear: route=1, post F32801 byte 1 and D25601 byte 1.
- request 1, bit8 set: route=2, no messages allocated/posted.
This is a deferred request, not confirmation of actual source activation.
DSP dispatcher F32801 state 17 defers via C00C38BC (index85); state20
handles via C00C4250 (index247) -> C00C5F98 -> earlier traced SHM path.
Therefore there are two distinct deferral boundaries. A disconnect/
disable request posts byte zero regardless of busy bit; actual delivery
and DSP fallback timing are not established here.
The physical headset events and connection state still need corroboration.
Do not use the route byte alone to qualify independent TX audio.
No bypass of stock RF or codec protections, no image modification.
Reproduce with analysis/emulator/.venv/bin/python
analysis/live-hw-probe/duplex-audio-offline-20261215/audio_route_event_trace.py
Evidence: audio-route-event-trace.json.
