# Satellite Duplex — stock source-control trace (2026-12-15)

User-approved design direction: explicit satellite mode, UHF uplink and
VHF downlink, independent TX audio source. This is an offline design
scope, not a statement that either RF or audio operation is qualified.
The stock half-duplex policy remains the default. No device contact.

## Newly verified stock path
The stock ARM wrapper at C00C5F98 calls C0061100, which calls C00A702A
to copy one byte to shared memory 80000139, then C00A7088 to send
class 0 / command 0x11 with zero inline payload.
Unicorn executes the original ARM instructions through all three
wrappers with only the copy, message-header and send functions stubbed.
Inputs 0, 1, 2, 255 each yield the exact expected copy and command.
The wrapper passes the byte unchanged; that does not validate it as
a supported user-level selector value.

The embedded stock SHM image is byte-identical to the extracted image.
Its class-0 command-0x11 table entry is 80002620. That handler compares
the seven parameter bytes beginning 80000134 with 118207FC, sets change
flags, copies the eight-byte block and schedules 80002B40. For offset
5 (80000139 -> 11820801), the change bit is 5. The callback at 80002BA4
calls the 80006C90 trampoline, which resolves to 1181DA60 and sets bit
26 of the event word 11826700. The DSP event handler calls 1181D6E0 to
read 11820801 and copies the byte to active selector 1182670A. Its
nonzero branch in 11805850 goes to the alternate audio path 11805934.
This chain is static on the C674x side, not executed in a DSP emulator.

19 instruction anchors are checked against pinned original image bytes.
Evidence: satellite-source-trace.json; reproduce with
analysis/emulator/.venv/bin/python analysis/live-hw-probe/duplex-audio-offline-20261215/satellite_source_trace.py

## Remaining work
Locate callers of the RF/audio facade C00C5F98 (one direct BL to C0061100
found there; no aligned Thumb pointer matches). Identify the actual
headset-selection and disconnect events and check whether alternative
sources can fall back to local microphone. Distinguish a requested source
from active source, availability and data validity. USB TX source is
still unverified. Keep any future source qualification separate from
hardware isolation and power protection qualification. No additional
patches to the existing Gate 2 candidate. Do not infer that a nonzero
selector guarantees safe or functional satellite operation.
