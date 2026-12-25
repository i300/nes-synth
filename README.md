# NES CPU MIDI synth

MIDI in, NES sound out. The RP2A03 pulled from an NES runs its own 6502 program, reads MIDI from a
UART on its bus, plays the notes on its built-in sound hardware, and drives a 3.5 mm jack.

![Case, front](docs/images/case-front.png)

| | |
|---|---|
| Status | Design complete on paper, **not yet built or tested**. The [firmware](firmware/README.md) is written and passes its tests in emulation. |
| Board | 160 x 116 mm, 4 layers, nearly all through-hole. KiCad 10: `hardware/nes-midi.kicad_pro` |
| Case | 167 x 125 x 35 mm, 4 printed parts. SolidCraft: `enclosure/nes-midi-enclosure.sc` |
| Power | 5 V from USB-C (power only, no data) |

**Before ordering anything**, compare your chips with the table below and read
[the open questions](docs/design.md#not-confirmed-yet).

## Chips reused from the NES

| Board ref | Chip | Job here |
|---|---|---|
| U1 | RP2A03 CPU | Runs the program and makes the sound |
| U3, U4 | The two 2K x 8 SRAMs (LH5116 / 6116 type) | Work RAM |
| U5 | 74LS139 | Address decoding |
| U6, U7 | The two 74HC368 / 74LS368 | Channel switch and buttons in, LEDs out |
| U8 | 74HCU04 | Crystal oscillator |
| Y1 | 21.47727 MHz crystal | CPU clock, sets the tuning |

Not used: the PPU (RP2C02, it only makes video), the CIC lockout chip, and the 74LS373 (it only serves the PPU).
Every salvaged chip sits in a socket; the crystal is soldered. New parts are in [the BOM](hardware/fab/nes-midi-bom.csv).

## What is where

| Path | Contents |
|---|---|
| `docs/design.md` | How the circuit works, memory map, jumpers, bring-up, open questions, sources |
| `docs/schematic.pdf` | Schematic |
| `firmware/` | The program for the CPU, ready to flash (`nes-midi.bin`), its tests and manual |
| `hardware/fab/` | Gerbers and drill files (zip), BOM, placement file |
| `hardware/scripts/` | The generators: `gen_schematic.py` defines every connection, `gen_board.py` the placement |
| `enclosure/stl/` | Print files |
| `enclosure/enclosure.js` | Every case dimension |

The schematic, board and case are generated. An edit made by hand in KiCad or SolidCraft is lost
the next time the scripts run, so either change the scripts or stop using them from that point on.

```bash
hardware/scripts/check_sch.sh     # schematic, ERC, netlist check
hardware/scripts/build_board.sh   # placement, routing, DRC
hardware/scripts/export_fab.sh    # gerbers, BOM, PDF, renders
enclosure/build.sh                # case, fit checks against the board, STL
enclosure/render.sh               # case pictures
```

They expect macOS with KiCad 10 and SolidCraft in `/Applications`.

## Case assembly

Hardware: four M3 x 12 socket screws, four M3 heat-set inserts (for a 4.0 mm hole, up to 5.7 mm long),
four 10 mm rubber feet, and a knob for a 6 mm shaft.

1. Melt the inserts into the four lid posts.
2. Slide the front panel onto the board from the front, over the LEDs, buttons, shaft and jack.
3. Hold the rear panel against the back edge and lower board and panels together into the base.
4. Put on the lid and fasten it from below. The same screws hold the base, board and lid.

The STL files are already turned the way they should sit on the bed: base floor down, lid upside down,
panels flat with the lettering up. No supports are needed. Print one panel first and try it in the base,
because the grooves leave only 0.15 mm of play on each side.
