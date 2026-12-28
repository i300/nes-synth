# Design notes

## How it works

```
MIDI IN -> H11L1 optocoupler -> TL16C550 UART --.
                                                 | CPU bus
SST39SF010A flash, 2 x 2K SRAM ------------- RP2A03 -> mixer -> volume -> TLV4112 -> 3.5 mm and 1/4 inch jacks
```

The CPU has its sound channels on the same die, and only its own program can write to them. So the
CPU runs a small program of ours, and MIDI arrives as bytes in a UART at `$2000`, where the PPU used to be.

**MIDI in.** The input follows the MIDI current loop: 220 ohm, reverse protection diode, optocoupler.
8 MHz divided by 16 (UART divisor) and by 16 (UART oversampling) is exactly 31250 baud.

**Clock.** A 21.47727 MHz crystal and the 74HCU04 make the clock, which the CPU divides by 12 to 1.789773 MHz.
Pitch depends on this. X1 is a spare position for a 5 V oscillator can.

**Audio.** The 2A03 has two current outputs: pin 1 (both pulse channels) and pin 2 (triangle, noise, samples).
Each has a 100 ohm load, then 2k and 1.2k resistors mix them. The volume knob feeds an amplifier with a gain
of 10. The output is mono on both sides of the jack and drives headphones or a line input. R28, R29 and
C18 raise its half-supply bias over about half a second, to keep the power-on thump small. R30 and R31 limit the
current when a plug shorts the output on its way in.

**Line out (Pico 2 board).** A 1/4 inch jack carries the left headphone signal through R36 (100 ohm). Its ring goes to
ground through an equal resistor, R37. Mono (TS) and balanced (TRS) cables both work, and a balanced input cancels hum
picked up by the cable. It is one mono signal, and the volume knob sets its level. The 5 V amplifier can give at most
about 1.7 V RMS, against 1.23 V for the +4 dBu professional level. The real level is not measured yet. Use a line input, not a
microphone input with phantom power.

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
| JP1 | 1-2: crystal Y1 (normal). 2-3: oscillator can in X1 |
| JP2 | Fitted: the program can rewrite the flash. Open: flash is protected |
| TP1-TP4 | Ground, M2, CPU clock, reset |

## First power-up

Follow [the test plan](test-plan.md). It fits the chips in stages, with the NES chips last and the expected reading at each step.

## How notes reach the CPU

```
MIDI IN jack -> optocoupler ----------.
                                       >- MIDI_RX line -> UART ($2000) -> CPU interrupt -> sound channels
USB-C -> Pico 2 board -> transistor --'
```

- The CPU has no USB or MIDI hardware. It only sees the UART, a chip that turns the serial MIDI line into bytes.
- MIDI is serial data at 31250 bits per second. A byte takes 0.32 ms, and a note message (3 bytes) about 1 ms.
- The UART raises the CPU's interrupt. The program copies the bytes into a 256-byte queue in RAM, and the main
  loop turns them into writes to the sound registers at `$4000-$4015`.
- For USB MIDI, the Pico is the USB device. It unpacks each USB message and sends the same serial bytes through Q1.
  The synth program cannot tell the two sources apart.
- Both sources can only pull the line low, so neither damages the other. Bytes sent at the same moment would garble.
- The Pico also shows the computer a read-only drive with the web page that controls the synth. It saves the sound settings
  that arrive over USB and sends them to the synth one second after power-up. It can't see changes made with the buttons or
  through the MIDI IN jack, so those are not saved. Pressing RESET restarts the synth but not the Pico, so the default sound stays until the next power-up.
- To update the program, the Pico holds the CPU in reset. The CPU then lets go of the address and data lines, and the
  Pico drives them to erase and write the flash. When it releases reset, the CPU starts the new program.

## Two USB versions

**The Pico 2 version was chosen.** The serial version stays for reference.

`hardware/` holds the base board, with USB-C for power only. Two complete versions add programming over USB. Each has
its own KiCad project and case file. Both are designed and checked, but only the Pico version has [software](../pico/README.md), which has not run on hardware yet.

![Both versions from the rear](images/usb-versions.png)

| | USB serial module | Pico 2 |
|---|---|---|
| Project | `hardware/usb-serial/` | `hardware/pico-2/` |
| Module | [Adafruit 5335](https://www.adafruit.com/product/5335), CP2102N, USB-C | [Waveshare RP2350-Plus-M](https://www.waveshare.com/rp2350-plus.htm), a Pico 2 compatible board with USB-C |
| Blank flash chip | needs a separate programmer once | programmed over USB |
| Who writes the flash | the NES CPU, with a loader in the flash | the Pico, while the CPU is held in reset |
| A bad update | safe while the loader is intact; if not, the chip needs a programmer | can always be redone |
| MIDI from a computer | needs a bridge program, because the computer sees a serial port | appears as a normal USB MIDI device |
| Other added parts | 1 diode, 1 resistor, 2 sockets | 3 transistors, 5 resistors, 2 sockets |
| Parts removed | J1, R1, R2 | J1, R1, R2, JP2 |
| Software | not written: loader in the synth program, update script | [written](../pico/README.md): USB MIDI, control page, saved settings, flash writing. Tested in emulation, not yet run on hardware |

In both, the module brings power in through its own connector, sits in sockets, and shares the MIDI input line. So use
USB or the MIDI port for notes, not both at once. The serial version prints the same parts as the base except for the rear panel. The Pico version has its own set in `enclosure/stl/pico-2/`.

**Serial version.** The module's transmit pin pulls the MIDI line low through D5, and R6 becomes 2.2k to suit. The UART's
unused transmit pin answers through R32. An 8 MHz UART clock gives 38400 baud within 0.2 %. JP2 must be fitted. The CPU cannot
read the flash while writing it, so the loader has to run from RAM. The module's
[guide](https://learn.adafruit.com/adafruit-cp2102n-cp2104-friend-usb-to-serial-converter) says its 5 V pins supply about 100 mA
peak. The board will probably need more. The maker's board file shows the 5 V pin wired straight to the USB connector with
0.2 mm tracks, which should carry it, but **measure the current before relying on it**.

**USB-C on the Pico version.** Raspberry Pi's own Pico 2 has Micro-USB. The Waveshare RP2350-Plus has the same size, chip and
pin order, with USB-C. Its [schematic](https://files.waveshare.com/wiki/RP2350-Plus/RP2350_Plus.pdf) shows 5.1k resistors on both CC
pins, so USB-C chargers and computers will power it, and pin 40 wired to the USB 5 V. A plain Pico 2 also fits the same
sockets. The ready-made panel cable, [Adafruit 4056](https://www.adafruit.com/product/4056), was rejected: it lacks those resistors, and
Adafruit warns about Apple chargers and laptops. The 3D view shows the Raspberry Pi board, which has the same outline.

**Pico version.** All 26 Pico pins are used, with no extra logic chips:

- GP0-GP14 are A0-A14 and GP15-GP22 are D0-D7. These pins accept 5 V while the Pico is powered, which it always is here.
  They must stay inputs while the CPU runs. The 3.3 V outputs are enough for the flash.
- GP26-GP28 do not accept 5 V. Each switches a transistor: Q1 pulls the MIDI line low, Q2 flash write enable, Q3 reset.
  The Pico program must therefore invert these three signals.
- R32 pulls A15 high, which selects the flash while the CPU is in reset.
- The Pico cannot read the flash back. The synth program checks itself at start-up instead.
- R38 (1k) pulls the flash write line up quickly after Q2 lets go. The 10k in RN1 alone gives a slow edge.
- The UART moved to the front, to make room.

**Rear panel of the Pico version.** Every connector ends 1.85 mm past the board edge, level with the outside of the
panel, and fills its own opening. The panel is level with the back of the case, which became 4 mm shorter. The 1/4 inch jack is a
Neutrik NMJ6HFD2 ([drawing](https://www.neutrik.com/en/product/nmj6hfd2)), used without its nut. Two feet in the floor and a hook under the
shell hold the panel, so no screws show. The USB-C position comes from Waveshare's size drawing, and its overhang was scaled
from that picture: measure it on the real board before printing.

## Not confirmed yet

- **Crystal.** The original was lost. Y1 is now an [ECS-214.7-S-4](https://www.digikey.com/en/products/detail/ecs-inc/ECS-214-7-S-4/110145):
  fundamental mode, 30 ohm at most, 0.5 mW drive at most ([datasheet](https://www.ecsxtal.com/store/pdf/hc_49us.pdf)). R9 went from 220 to 1k and C20 and C21
  from 22p to 10p. A simple calculation put the old values at about 1.5 to 4 mW in the crystal, and the new ones at 0.2 to 0.3 mW for a typical crystal and up to
  1 mW for a worst-case one. The part is cut for series resonance, so it should run about 0.05 % fast, or 1 cent sharp. None of this is measured. If it will
  not start, try a lower R9 or use a can in X1. A 20.000 MHz can works but shifts the tuning, which the firmware's note table must then match.
- **Bus hold time.** The UART needs its address held for 10 ns after a write and 20 ns after a read. There is no official figure
  for the 2A03, but [one owner measured](https://nesdev.nes.science/f9/t13993.xhtml) about 66 ns on one chip. Less U9's delay
  of up to about 25 ns, that leaves some 20 ns to spare. Check it with an oscilloscope on the first board.
- **Mix and level.** The pulse to triangle/noise balance (R20, R21) and the gain (R24, R25) are calculated, not
  measured. These resistors are easy to change. The strength of the CPU's sound outputs is the unknown: see the simulation below.
- **Current draw** has not been measured. My estimate is 300 to 450 mA. USB is asked for 500 mA, and the fuse holds at 0.7 A (1 A on the
  base board). The reset chip trips between 4.25 and 4.5 V, so a long thin USB cable could keep the board in reset.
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
| KiCad netlist against the intended circuit | Pico version: 97 nets, 495 pins, 0 differences (base: 91 and 449) |
| Board design rules, unrouted nets, match with schematic | 0 / 0 / 0 |
| Case against board, overlap | none |
| Sliding the board into the base, 8 positions | clear |
| Thinnest sampled case wall | 0.88 mm, at the edge of the glued rear stripe. The base and shell are 1.0 mm or more |

`nes-midi.kicad_dru` allows 0.15 mm between the USB connector's own pads. Two more rules are relaxed in `project_settings.py`. One spoke is enough on a ground pad, because the
inner ground plane also connects it. Silkscreen may cross the board edge, because the connectors overhang it.

### Second look at the Pico version, 2026-12-25

| Check | Result |
|---|---|
| Every chip pin read again from the netlist, apart from the scripts | no errors |
| MIDI jack, headphone jack and reset chip against their drawings | contacts right. The headphone jack's slots were too narrow: fixed |
| Pico writing the flash: who drives the bus, 3.3 V signal levels | fits the data sheets. [All CPU pins but one sound output float in reset](https://www.nesdev.org/wiki/CPU_pinout) |
| Sound path simulated with KiCad's ngspice | -1 dB at 30 Hz, -1.6 dB at 10 kHz into a line input; power-on thump up to 0.6 V |
| Line level at full volume, for sound outputs of 1 to 5 V | one voice -10 to +4 dBu, three voices -7 to +6 dBu. Above about 3 V, three voices distort unless the volume is turned down |
| Order files against the board | all 712 holes, and every pad on all 4 copper layers |
| Print files cut into 0.2 mm layers (`enclosure/check_print.cpp`) | nothing starts in the air. Widest bridge 33 mm, in the shell |

**Slots.** KiCad's footprint for J3 has slots 0.4 mm wide. The [maker's drawing](https://www.sameskydevices.com/product/resource/sj1-352xn.pdf) says 0.8 x 1.5 mm, and
[PCBWay](https://www.pcbway.com/capabilities.html) asks for at least 0.5 mm. The Pico version now has the wider slots. The base and serial versions do not.

**Parts going out of production.** Buy these before ordering the board, because the board is no use without them:

- U2, the flash in a DIP package. One distributor lists [last shipments on 2027-01-01](https://www.futureelectronics.com/p/memory--flash--norflash/sst39sf010a-70-4c-phe-microchip-4864252). On the Pico version pins 1 and 30 are grounded, so
  SST39SF010A, SST39SF020A and SST39SF040 (all "-70-4C-PHE") fit.
- U10, the UART. TL16C550CFN is [obsolete](https://www.digikey.com/en/products/detail/texas-instruments/TL16C550CFN/380684). TL16C550CIFN and PC16550DV have the same pins, and
  [leftover stock](https://octopart.com/tl16c550cifn-texas+instruments-519344) is listed in the thousands.

## Layout

Rev B moved the connectors to match the NES front. Rev C replaced the surface-mount amplifier, fuse and USB connector
with through-hole parts. The memory map is the same in all revisions.

- Front, left to right: POWER light, button A (cap reads MODE), button B (cap reads SOUND), volume, then MIDI IN
  with the MIDI light on its left and the STATUS light on its right.
- Rear: USB-C power, MIDI channel switch, audio out.

NES proportions were taken from the [dimensions.com drawing](https://www.dimensions.com/element/nintendo-entertainment-system-nes)
and [this photo](https://commons.wikimedia.org/wiki/File:NES-Console-Set.jpg).

## Part notes

- U1 and U3 to U8, from a photo on 2026-12-27: RP2A03G (US), two Sharp LH5116-15 (2K x 8, wide package judged from the photo), HD74LS139P, two MN74HC368, 74HCU04AP. All match the schematic.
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
