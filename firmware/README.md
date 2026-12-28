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
| CC 2 (breath) | Loudness while a note plays, for wind controllers. From its first message it replaces the velocity, until CC 121, button A or a reset |
| Pitch bend | 2 semitones, or up to 24 with RPN 0 |
| RPN 1 (CC 101 = 0, CC 100 = 1, then CC 6 and 38) | Tuning of the channel, 1 semitone each way: A = 415 to 466 Hz. 8192 = 440 Hz |
| CC 1, CC 77 | Vibrato depth: mod wheel, and a setting that stays. They add up |
| CC 76 | Vibrato speed, up to 12 Hz (64 = 6.1 Hz) |
| CC 73, 75, 72 | Attack, decay and release time |
| CC 79 | Sustain level |
| CC 70 | Pulse width: 0-31 = 12.5 %, 32-63 = 25 %, 64-95 = 50 %, 96-127 = 75 % |
| CC 74, on the drum channel | Drum pitch, 64 = normal, higher = brighter |
| CC 71, on the drum channel | 0-42 = each drum's own noise, 43-84 = always hiss, 85-127 = always metallic |
| CC 64 | Sustain pedal |
| Program 0-15 | Waveform (50, 25, 12.5, 75 % pulse) + 4 x envelope (organ, piano, pluck, pad) |
| CC 120, 121, 123-125, system reset | Sound off, controllers reset, notes off, everything off |
| CC 126, 127, on the base channel | MULTI, POLY: like button A, but to a known mode |
| CC 80, on the base channel | Layering in MULTI: the voices that the base channel plays. Add 1 for pulse 1, 2 for pulse 2, 4 for the triangle, 8 for drums. 0 = only pulse 1 |

Layering copies what you play (notes, bend, breath, CC 1, 11 and 64). Sound settings always go to one channel. Changing
the mode or the layering silences everything.

Times run from 1/60 s at 0 to 8.5 s at 127: 32 = 0.08 s, 64 = 0.4 s, 96 = 1.9 s. They are for a full swing, so a
decay that stops halfway takes half as long. A program change loads its preset into CC 70, 72, 73, 75 and 79, which you
can then change; edits are lost at power-off. The presets are the four `env_` lines at the end of `src/main.s`.
Many MIDI files mean "no change" by a 64 in CC 70-79. Here it is a real value, so remove those if a file sounds odd.
The triangle has no volume, so its envelope only decides when a note ends, and it always stops at key-up.

If the MIDI cable is pulled, notes stop after 1/3 second when the sender uses active sensing.

Range: note 33 (A1) up on the pulses, note 21 (A0) up on the triangle; lower notes are moved up by octaves. The chip
only has whole-number periods, so high notes are slightly off: up to 14 cents by C7 and 19 cents by C8.

## If it does not start

| Sign | Meaning |
|---|---|
| Steady low buzz, both lights on | RAM 1 (U3) failed its test |
| Steady low buzz, only the MIDI light on | The program in the flash (U2) is damaged. Write it again |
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

Open `web/nes-midi.html`: the four voices with their scopes, an editor for the voice you pick, a piano, drum pads, buttons A, B
and Reset, a demo and a MIDI file player. Under "Keys play", choose Chords (POLY) or any mix of voices to layer (MULTI). It runs `nes-midi.bin` on the same emulated board as the tests, compiled to WebAssembly.
Connect MIDI works where the browser supports Web MIDI (Chrome, Edge, Firefox and Dia do, Safari does not). It listens to MIDI
keyboards, and if the real board is plugged in over USB, it loads the board's saved settings and then controls the board. The page's
own sound is off while a board is connected; Page sound turns it on. The [Pico](../pico/README.md) carries a copy of this page.

After changing the program, run `make test` and then `web/build.sh` and `../pico/build.sh`. The first rebuilds the page and compares its sound with
the native emulator. It needs [uv](https://docs.astral.sh/uv/), which fetches the zig compiler. It also needs
[Node](https://nodejs.org), which fetches React and [Materia UI](https://www.materia-ui.com/). Do not edit `web/nes-midi.html`; edit these:

| File in `web/` | Contents |
|---|---|
| `app.jsx`, `app.css` | The looks, made of Materia UI components |
| `engine.js` | What the controls do: MIDI, songs, the link to the real board |
| `machine.js` | The emulated board in the audio thread |

The page is one file and loads nothing from the internet. Materia UI's hand pointer, slider thumb and menu sounds come from
Final Fantasy VII, so `bundle.mjs` leaves them out and `app.css` has our own drawings instead. Its font, Reactor7, is licensed for
**non-commercial use only** (CC BY-NC-SA 3.0): replace `--mako-font` before selling anything that contains the page.

**Online:** `.github/workflows/pages.yml` puts the page on GitHub Pages whenever a changed `web/nes-midi.html` reaches `main`. Turn it on
once in the repository's Settings, Pages, Source: GitHub Actions. The workflow does not build the page, so commit the built file.

## Limits of the emulation

What this cannot show: bus timing (the UART hold time in `docs/design.md`), whether the crystal starts, the analog
mix and level, and any difference between the UART model and the real chip.
