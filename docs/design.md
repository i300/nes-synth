# Design notes

## How it works

```
MIDI IN -> H11L1 optocoupler -> TL16C550 UART --.
                                                 | CPU bus
SST39SF010A flash, 2 x 2K SRAM ------------- RP2A03 -> mixer -> volume -> TLV4112 -> 3.5 mm jack
```

The CPU has its sound channels on the same die, and only its own program can write to them. So the
CPU runs a small program of ours, and MIDI arrives as bytes in a UART at `$2000`, where the PPU used to be.

**MIDI in.** The input follows the MIDI current loop: 220 ohm, reverse protection diode, optocoupler.
8 MHz divided by 16 (UART divisor) and by 16 (UART oversampling) is exactly 31250 baud.

**Clock.** The NES crystal and 74HCU04 make 21.47727 MHz, which the CPU divides by 12 to 1.789773 MHz.
Pitch depends on this. X1 is a spare position for a 5 V oscillator can.

**Audio.** The 2A03 has two current outputs: pin 1 (both pulse channels) and pin 2 (triangle, noise, samples).
Each has a 100 ohm load, then 2k and 1.2k resistors mix them. The volume knob feeds an amplifier with a gain
of 10. The output is mono on both sides of the jack and drives headphones or a line input. R28, R29 and
C18 raise its half-supply bias over about half a second, to keep the power-on thump small. R30 and R31 limit the
current when a plug shorts the output on its way in.

**Reset.** An MCP130 holds the CPU in reset until 5 V is up. The CPU's pins float during reset, so R14 to R19
hold them at safe levels.

## Memory map

| Address | Device |
|---|---|
| `$0000-$1FFF` | RAM 1, 2 KB repeated (zero page and stack) |
| `$2000-$3FFF` | UART, 8 registers repeated |
| `$4000-$4017` | CPU internal sound registers |
| `$4016` write | bit 0: MIDI LED, bit 1: STATUS LED (1 = lit) |
| `$4016` read | bits 0-3: MIDI channel switch (1 = switch closed) |
| `$4017` read | bit 0: button A, bit 1: button B (1 = pressed) |
| `$6000-$7FFF` | RAM 2, 2 KB repeated |
| `$8000-$FFFF` | Flash, 32 KB |

The UART interrupt drives the CPU IRQ. Mask the unused upper bits when reading `$4016` and `$4017`.

## Jumpers and test points

| | |
|---|---|
| JP1 | 1-2: NES crystal (normal). 2-3: oscillator can in X1 |
| JP2 | Fitted: the program can rewrite the flash. Open: flash is protected |
| TP1-TP4 | Ground, M2, CPU clock, reset |

## First power-up

1. Leave every socket empty. Power from USB-C and check 5 V on the supply pins of each socket.
2. Fit U8 and Y1, set JP1 to 1-2, and look for 21.477 MHz on TP3.
3. Fit the logic, RAM, UART, programmed flash and finally the CPU. TP2 should show about 1.79 MHz.
4. Hold button A while powering up. The firmware then plays only a 440 Hz tone, which tests the CPU, flash and
   audio before trying MIDI. Its other start-up signals are in [the firmware manual](../firmware/README.md).

The flash must be programmed in an external programmer the first time. See the next section.

## Loading the program over USB (proposal, not on the board yet)

| Option | Blank chip | Updates | Added to the board |
|---|---|---|---|
| Socketed flash and a bench programmer (today) | yes | pull the chip each time | nothing |
| Program receives updates as MIDI SysEx through a USB-MIDI cable | no | yes, if the old program still works | nothing, only firmware |
| USB-serial module on the UART, with a bootloader | no | yes, if the bootloader is intact | module, input selection |
| **Raspberry Pi Pico 2 in a socket (recommended)** | yes | yes | Pico, 1 transistor, 2 diodes, a few resistors. Replaces J1, R1 and R2 |

The Pico holds the CPU in reset, which makes the CPU let go of the bus, then writes the flash itself. It uses all 26
of its pins, with no extra logic chips:

- GP0-GP22: A0-A14 and D0-D7. These pins accept 5 V while the Pico is powered, which it always is here. They stay
  inputs while the CPU runs. Its 3.3 V outputs are enough for the flash.
- GP26-GP28 do not accept 5 V, so they only drive outward: M2 through a diode (to read back), flash write enable
  through a diode, and reset through the transistor.
- A pull-up on A15 selects the flash while the CPU is in reset.

Power would come in through the Pico's own USB connector, which is Micro-USB. The rear of the board has to be
rearranged for the 51 x 21 mm module, and the case needs a new opening. The Pico needs a small program of its own, and
the computer a script to send the file. Without the Pico, a flash chip programmed elsewhere still works, but the
board then needs 5 V on the Pico's VBUS pin.


## Not confirmed yet

- **RAM chips.** The CPU is a US (NTSC) one and the 21.47727 MHz crystal was kept, as the design assumes. The
  markings on the two RAM chips are still unchecked: they must be 2K x 8 parts with the 6116 pinout in the wide
  (15.24 mm) 24-pin package.
- **Crystal mode.** It is not known whether the salvaged crystal is a fundamental or overtone type. If it will
  not start with this circuit, use a can in X1. A 20.000 MHz can works but shifts the tuning, which the
  firmware's note table must then match.
- **Bus hold time.** The UART needs its address held for 10 ns after a write and 20 ns after a read. I found no
  published hold figure for the 2A03. Check this with an oscilloscope on the first board.
- **Mix and level.** The pulse to triangle/noise balance (R20, R21) and the gain (R24, R25) are calculated, not
  measured. These resistors are easy to change.
- **Current draw** has not been measured. The fuse holds at 1 A.
- **Case fit** was checked against KiCad's part models. The DIN jack, volume pot and UART
  socket have no model, so simple blocks stand in: the first two from datasheet dimensions, the socket estimated.
  Seated DIP chips are not modelled, but there is over 35 mm of room above the sockets.
- **Volume wiring.** The volume control sits at the front left and the amplifier at the right, so its audio traces run
  about 60 mm past the clock circuit, over a ground plane. Listen for whine at low volume on the first board.

## For the firmware

- Sample playback (DPCM) makes the CPU repeat reads that are in progress. On the UART data register that loses
  a MIDI byte, so avoid samples or work around it.
- UART divisor is 16 with an 8 MHz clock, format 8N1, FIFO on.

## Checks run on this revision

| Check | Result |
|---|---|
| Schematic electrical rules | 0 violations |
| KiCad netlist against the intended circuit | 91 nets, 449 pins, 0 differences |
| Board design rules, unrouted nets, match with schematic | 0 / 0 / 0 |
| Case against board, overlap | none |
| Sliding the board into the base, 8 positions | clear |
| Thinnest sampled case wall | 0.88 mm, at the edge of the glued rear stripe. The base and shell are 1.0 mm or more |

`nes-midi.kicad_dru` allows 0.15 mm between the USB connector's own pads. Two more rules are relaxed in `project_settings.py`. One spoke is enough on a ground pad, because the
inner ground plane also connects it. Silkscreen may cross the board edge, because the connectors overhang it.

## Layout

Rev B moved the connectors to match the NES front. Rev C replaced the surface-mount amplifier, fuse and USB connector
with through-hole parts. The memory map is the same in all revisions.

- Front, left to right: POWER light, button A (cap reads MODE), button B (cap reads SOUND), volume, then MIDI IN
  with the MIDI light on its left and the STATUS light on its right.
- Rear: USB-C power, MIDI channel switch, audio out.

NES proportions were taken from the [dimensions.com drawing](https://www.dimensions.com/element/nintendo-entertainment-system-nes)
and [this photo](https://commons.wikimedia.org/wiki/File:NES-Console-Set.jpg).

## Part notes

- RV1: Alps RK09K, horizontal, 6.5 mm shaft height, 10k. Buy the 20 mm shaft: the 15 mm one
  is too short for the knob. Audio (log) taper feels most even; linear also works.
- U10 needs a through-hole PLCC-44 socket. Everything else is through-hole too.
- J1 (GCT USB4085) has the finest joints on the board: 16 pins, 0.85 mm apart. Solder it first, with flux.
- U12 is a TLV4112IP. The "IP" ending is the DIP-8 version.
- FB1 is an axial ferrite bead in a resistor footprint.

## Sources

- NESdev wiki: [CPU pinout](https://www.nesdev.org/wiki/CPU_pinout), [CPU variants](https://www.nesdev.org/wiki/CPU_variants),
  [memory map](https://www.nesdev.org/wiki/CPU_memory_map), [APU mixer](https://www.nesdev.org/wiki/APU_Mixer),
  [DMC](https://www.nesdev.org/wiki/APU_DMC), [DMA](https://www.nesdev.org/wiki/DMA)
- [2A03 technical reference](https://www.nesdev.org/2A03%20technical%20reference.txt)
- [NES-001 chip list](https://wiki.console5.com/wiki/Nintendo_NES-001), Console5
- [NESizer2](https://github.com/beau-seidon/NESizer2), an earlier synth built around a 2A03
- Datasheets: TI TL16C550C (SLLS177I) and TLV4112 (SLOS289E), Microchip SST39SF010A, onsemi H11L1M,
  CUI SDS-J, [Alps RK09K](https://tech.alpsalpine.com/e/products/detail/RK09K1110A0J/)
- MIDI Association CA-033, 5 V and 3.3 V MIDI circuits
- USB loading: [Pico 2 datasheet](https://pip-assets.raspberrypi.com/categories/1005-raspberry-pi-pico-2/documents/RP-008299-DS-3-pico-2-datasheet.pdf),
  [Raspberry Pi on 5 V tolerance](https://www.raspberrypi.com/news/rp2350-a4-rp2354-and-a-new-hacking-challenge/)
