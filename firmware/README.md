# Firmware

The 6502 program that runs on the NES CPU, reads MIDI from the UART and plays it on the CPU's sound channels.

`nes-midi.bin` is ready to program: 32 KB, at address 0 of the SST39SF010A (U2). It is tuned for the US CPU with its
original crystal. It has been **tested in emulation only**, not on real hardware yet.

## Playing it

| Control | What it does |
|---|---|
| Channel switch | Sets the base MIDI channel. All open = channel 1 |
| Button A | Switches between POLY and MULTI, and stops all notes |
| Button B | Next sound on both pulse channels |
| Button A held at power-up | Plain 440 Hz tone. Needs no RAM or UART |
| MIDI light | Flashes on notes and controls meant for this synth |
| STATUS light | Steady: POLY. Slow blink: MULTI. Fast flicker: a MIDI byte arrived damaged |

**POLY** (at power-up) is for one keyboard: three notes at once on the base channel, using pulse 1, pulse 2,
then the triangle. A fourth note replaces the oldest. MIDI channel 10 plays drums on the noise channel.

**MULTI** is for a sequencer: base channel = pulse 1, +1 = pulse 2, +2 = triangle, +3 = drums. One note each; the
newest key wins, and an older key that is still down comes back.

| MIDI message | Effect |
|---|---|
| Velocity, CC 7, CC 11 | Volume in 15 steps (not on the triangle, which has none) |
| Pitch bend | 2 semitones, or up to 24 with RPN 0 |
| CC 1 | Vibrato |
| CC 64 | Sustain pedal |
| Program 0-15 | Waveform (50, 25, 12.5, 75 % pulse) + 4 x envelope (organ, piano, pluck, pad) |
| CC 120, 121, 123-127, system reset | Sound off, controllers reset, notes off, everything off |

If the MIDI cable is pulled, notes stop after 1/3 second when the sender uses active sensing.

Range: note 33 (A1) up on the pulses, note 21 (A0) up on the triangle; lower notes are moved up by octaves. The chip
only has whole-number periods, so high notes are slightly off: up to 14 cents by C7 and 19 cents by C8.

## If it does not start

| Sign | Meaning |
|---|---|
| Steady low buzz, both lights on | RAM 1 (U3) failed its test |
| Two alternating tones, lights alternate | The UART (U10) does not answer or has no clock (X2) |
| Silent, STATUS steady | Self-test passed, waiting for MIDI |

RAM 2 (U4) is not used, so the synth also runs without it.

## Building and testing

```bash
brew install cc65
make
make test
python3 test/demo.py demo.wav
```

`make CPU_HZ=1666666.667` retunes it for a 20 MHz can in X1; `A4_HZ=` changes the reference pitch. After trying
another clock, run plain `make` again to restore the normal `nes-midi.bin`.

`make test` runs the real `nes-midi.bin` on an emulated board and checks notes, pitch, controllers, damaged input,
nonstop traffic and the self-tests. `test/demo.py` turns a tune, or any `.mid` file, into sound.

| Part | Emulated by |
|---|---|
| 6502 core | [floooh/chips](https://github.com/floooh/chips), one step per clock, including the extra bus reads |
| Sound channels | Blargg's Nes_Apu from [game-music-emu](https://github.com/libgme/game-music-emu) |
| UART | `test/uart16550.h`, written here, simplified |
| Decoder, lights, buttons, switch | `test/board.h`, from the memory map in `docs/design.md` |

The test script downloads the two emulators at fixed versions; they are not part of this repository.

## Playing it in a browser

Open `web/nes-midi.html`: a piano, controls and scopes for each sound channel, drum pads, buttons A, B and Reset, a
demo and a MIDI file player. It runs `nes-midi.bin` on the same emulated board as the tests, compiled to WebAssembly.
A real MIDI keyboard also works where the browser supports Web MIDI (Chrome and Edge do).

After changing the program, run `make test` and then `web/build.sh`, which rebuilds the page and compares its sound with
the native emulator. It needs [uv](https://docs.astral.sh/uv/), which fetches the zig compiler. Edit `web/page.html` and
`web/machine.js`, not `web/nes-midi.html`.

## Limits of the emulation

What this cannot show: bus timing (the UART hold time in `docs/design.md`), whether the crystal starts, the analog
mix and level, and any difference between the UART model and the real chip.
