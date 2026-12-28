# NES CPU MIDI synth

MIDI in, NES sound out. The RP2A03 pulled from an NES runs its own 6502 program, reads MIDI from a
UART on its bus, plays the notes on its built-in sound hardware, and drives a headphone jack and a 1/4 inch line out.

The case follows the front-loading NES (NES-001) at 72 % size: two buttons and the volume where POWER and RESET
were, and MIDI IN in the black band where the controllers plugged in.

![Case, front](docs/images/case-front.png)

![Case, back](docs/images/case-back-panel.png)

| | |
|---|---|
| Status | Design complete on paper, **not yet built or tested**. The [firmware](firmware/README.md) is written and passes its tests in emulation. |
| Board | 160 x 136 mm, 4 layers, all through-hole, no surface-mount parts. KiCad 10: `hardware/pico-2/nes-midi-pico-2.kicad_pro` |
| Case | 184 x 145 x 64 mm, 9 printed parts in `enclosure/stl/pico-2/`. SolidCraft: `enclosure/nes-style-case-pico-2.sc` |
| Power | 5 V from USB-C, which will also carry MIDI and program updates |

**Before ordering anything**, compare your chips with the table below and read
[the open questions](docs/design.md#not-confirmed-yet).

## Chips reused from the NES

| Board ref | Chip | Job here |
|---|---|---|
| U1 | RP2A03 CPU | Runs the program and makes the sound |
| U3, U4 | The two 2K x 8 SRAMs (LH5116 / 6116 type) | Work RAM. The current firmware only uses U3, so U4 may stay empty |
| U5 | 74LS139 | Address decoding |
| U6, U7 | The two 74HC368 / 74LS368 | Channel switch and buttons in, LEDs out |
| U8 | 74HCU04 | Crystal oscillator |

Not used: the PPU (RP2C02, it only makes video), the CIC lockout chip, and the 74LS373 (it only serves the PPU).
Every salvaged chip sits in a socket. The original crystal was lost, so Y1 is a new ECS-214.7-S-4 (21.47727 MHz, HC-49/US), soldered in. New parts are in [the BOM](hardware/pico-2/fab/nes-midi-pico-2-bom.csv).

## What is where

| Path | Contents |
|---|---|
| `docs/design.md` | How the circuit works, memory map, jumpers, bring-up, open questions, sources |
| `docs/test-plan.md` | What to check when the boards arrive, in order |
| `docs/schematic.pdf` | Schematic |
| `firmware/` | The program for the CPU, ready to flash (`nes-midi.bin`), its tests and manual |
| `pico/` | The program for the USB module: USB MIDI, a drive with the control page, saved sound settings and writing the flash |
| `hardware/fab/` | Gerbers and drill files (zip), BOM, placement file |
| `hardware/scripts/` | The generators: `gen_schematic.py` defines every connection, `gen_board.py` the placement |
| `enclosure/stl/` | Print files |
| `enclosure/enclosure.js` | Every case dimension |
| `enclosure/nes-midi-enclosure.sc` | The first, plain case. It fits only the rev A board (commit `03825c2`) |

The schematic, board and case are generated. An edit made by hand in KiCad or SolidCraft is lost
the next time the scripts run, so either change the scripts or stop using them from that point on.

```bash
hardware/scripts/check_sch.sh     # schematic, ERC, netlist check
hardware/scripts/build_board.sh   # placement, routing, DRC
hardware/scripts/export_fab.sh    # gerbers, BOM, PDF, renders
enclosure/build.sh                # case, fit checks against the board, STL
enclosure/check_assembly.sh       # can the board be slid into the base?
enclosure/render.sh               # case pictures
```

They expect macOS with KiCad 10 and SolidCraft in `/Applications`.

## USB versions

The chosen board is `hardware/pico-2`: a Pico 2 compatible module with USB-C loads the program, carries USB MIDI,
shows a read-only drive with a web page that controls the synth, and remembers the sound settings. A second version
uses a USB serial module. The [Pico program](pico/README.md) is compiled and tested in emulation, but it has **not run on real hardware**.
[The comparison](docs/design.md#two-usb-versions) explains the difference. Build them with `VARIANT=usb-serial` or
`VARIANT=pico-2` in front of any script in `hardware/scripts` or `enclosure`. Their case files are `enclosure/nes-style-case-*.sc`, and
the Pico version prints from `stl/pico-2/`, the others from `stl/`.

## Case

| Part | Colour on the NES | Notes |
|---|---|---|
| `base`, `rear-panel`, `button-a`, `button-b`, `volume-knob` | Dark gray | |
| `top-shell` | Light gray | The largest part: 184 x 145 mm, 54 mm tall |
| `port-plate`, `front-stripe`, `rear-stripe` | Black | Glued in. `front-stripe` stands on its side, so use a brim |

The STL files are already turned the way they should sit on the bed. No supports are needed: the widest bridge is
33 mm, in the recesses the black stripes cover. Letters are engraved 0.5 to 0.6 mm deep for red paint. The
SolidCraft file also has them as separate "Red ..." bodies for a multi-colour printer.

Hardware: four M3 x 12 socket screws, four M3 heat-set inserts (for a 4.0 mm hole, up to 5.7 mm long) and four
10 mm rubber feet. The volume pot needs the 20 mm shaft.

1. Melt the inserts into the four posts of the top shell. Glue the port plate into the base and the stripes into the shell.
2. Put the two button caps into the base from inside, flange inward.
3. Lower the board into the base about 13 mm toward the open rear, then slide it forward until the volume shaft
   comes through and the holes line up.
4. Set the two feet of the rear panel into the floor and swing its top forward over the connectors. Put on the shell, and fasten everything from below with the four screws.
5. Push on the knob.

Print a button cap, the rear panel and the base first. The caps have 0.3 mm of play per side and the panel
0.15 mm, which is tight for some printers. The knob hole is 6.1 mm and may need sanding or glue.
