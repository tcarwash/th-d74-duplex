# TH-D74 cross-band full duplex (work in progress)

Goal: keep hearing band A while band B transmits. TH-D74A, firmware V1.11 with OpenD74 custom builds.

**Not working yet.** Band A now survives a band B transmit, but the speaker is still silent during it.

## Where it stands (2026-12-22)

| Step | Result on the radio |
|---|---|
| Stock | Band A loses PLL lock within a few ms of PTT. |
| Hold back the ARM's band A shutdown (`lockpin-logger/`) | Band A stays locked for the whole transmit. The 12/19 conclusion that hardware forces it off was wrong. |
| Skip the whole suspend (`gate/keep.c`, ARM `$CA 0x3fea`) with the bench DSP (`gate/build_nop.py`, `$CA 0xeef7`) | Locked, DSP receive task running, ADC live, band A audio returns by itself after PTT. Silent during PTT. |
| Also hold back the transmit mute (`gate/nomute.c`, ARM `$CA 0x95ff`) | Still silent during PTT. |
| Live capture of DSP state during PTT | The speaker buffer pointer does not change (`0x118290B0`), but the buffer is all zero. |

**Next:** find where the stock DSP writes silence into the speaker buffer while transmitting, and patch it.

**Known limit:** band A's discriminator and the radio's mic share the codec's left ADC. The bench DSP keeps that
input on band A, so **band B transmits band A's audio**. Dummy load only. Real use needs a Bluetooth mic or
DSP-generated transmit audio.

## Failed along the way

- A 384-byte DSP gate (`gate/gate.S`) passed its emulator test, then muted and dropped USB on hardware. Do not flash it.
- Skipping only `C00C54D8` left band A muted until reboot (`gate/README.md`).

## Layout

- `gate/`: current patches, build and emulator test scripts, host logger (`lockpin.py`)
- `lockpin-logger/`: the first instrumented build and its result
- `notes/`: earlier offline research. Parts are superseded; this file is current.

## Building

No Kenwood firmware is included here. The build scripts expect your own base images
(`base-arm-9f7a35fd.bin` next to the script, and the matching DSP image from an
[OpenD74](https://github.com/cspencer49519/OpenD74) build) and use paths from the original workspace.
Flashing uses OpenD74's tools. The bench helpers that set channels and restore settings are not in this snapshot.

## Safety

Flashing can brick a radio. Never write the bootloader region below `0x00200000`. Keep a dummy load on for any
transmit with these builds, and do not bypass the receiver protection.
