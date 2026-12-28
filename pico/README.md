# Pico program

Runs on the USB-C module in U14, a Waveshare RP2350-Plus-M or a Raspberry Pi Pico 2. It does two jobs:

- **USB MIDI.** The computer sees a MIDI device called "NES MIDI Synth" and needs no driver. Notes go to the synth over the same
  line as the MIDI IN jack, so play from one of the two at a time. Pulling the cable stops all notes.
- **Writing the synth program.** The file for the Pico contains `firmware/nes-midi.bin`. At power-up the Pico compares it with
  the last one it wrote. If it differs, the Pico holds the NES CPU in reset and writes the flash chip, which takes about 0.3 s.

`nes-midi.uf2` is compiled and ready to copy to the module. **It has never run on real hardware.** The logic in `src/core.c` is tested on a
computer, and the finished file is checked for its contents, USB descriptors and MIDI timing. Pin handling and start-up are untested.

## Updating

1. Hold the module's BOOT button while plugging in the USB cable. It shows up as a drive.
2. Drag `nes-midi.uf2` onto it. The module restarts and updates the flash chip.

These system exclusive messages do it without opening the case:

| Message | Effect |
|---|---|
| `F0 7D 4E 45 53 01 F7` | Shows the drive, as the BOOT button does |
| `F0 7D 4E 45 53 02 F7` | Writes the flash chip again, for example after swapping the chip. `write-flash-again.syx` holds this message |

The Pico cannot read the flash chip. The synth program therefore adds itself up at power-up: a steady low buzz
with only the MIDI light on means that it is damaged, and the second message repairs it.

**Trying the module before the board exists** works: plug it in alone and look for "NES MIDI Synth" in a MIDI app. But it cannot
tell that no flash chip is there and notes the program as written. So send the second message once it sits in the
finished board.

## Building

```bash
pico/get_tools.sh     # once: about 1.6 GB in pico/tools, ignored by git. Needs git, uv and an Apple chip
pico/build.sh         # after every change here or to firmware/nes-midi.bin
```

## Files

| Path | Contents |
|---|---|
| `src/core.c` | USB MIDI unpacking, flash writing, queue: everything that can be tested without a Pico |
| `src/main.c` | Pins, USB, start-up |
| `src/midi_out.pio` | The 31250 baud transmitter, inverted for the transistor Q1 |
| `test/check_uf2.py` | Checks the finished file; `build.sh` runs it |
| `test/run.sh` | Writes the program into a model of the flash chip, then plays it on the emulated board. Run `make test` in `firmware/` first |

The USB vendor id (`CAFE`) is a placeholder for testing. A product for sale needs its own.
