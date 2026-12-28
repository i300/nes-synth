# Test plan for the first boards

Test in this order, so that a fault shows up while only cheap parts are at risk. The NES chips go in late and the CPU goes in last, because there is only one set. If a stage fails, stop there and fix it before going on.

Expected values come from the schematic, the two programs and simulation. This board has never been powered, so treat a surprise as a reason to look closer, not as proof of a bad part.

## Before you start

**You need:** a multimeter, a USB-C cable, a computer with a MIDI app, headphones you don't mind risking, a MIDI keyboard with a 5-pin cable, and a tuner app.

**Helpful:** a bench supply with a current limit, a USB-C power meter, and an oscilloscope of 100 MHz or more.

**Every time:**

- Unplug USB before fitting or removing a chip.
- Touch grounded metal before handling the NES chips.
- Line up pin 1 of each chip with the pad on the board that has a different shape. Don't trust the socket's notch, because a socket can be soldered in backwards.
- Unplug at once if anything gets too hot to touch, smells, or draws more than 600 mA.
- Use TP1 as ground for all voltage readings.

## Stage 1: Look and measure, no power

All sockets empty, no USB module.

- [ ] No solder bridges or missed joints, front and back.
- [ ] The long leg (+) of C1, C2, C15, C18, C23 and **C24** is in the pad with the different shape. Check C24 first: it was backwards in an order preview.
- [ ] U13 reads MCP130, and Q1, Q2 and Q3 read 2N3904. They look the same, and a 2N3904 in U13's place nearly shorts the supply.
- [ ] D1's stripe matches the board drawing.
- [ ] The bevelled corner of the U10 socket matches the board drawing. That socket decides which way the chip goes in.
- [ ] Every ground pin in the table below beeps to TP1.
- [ ] Every 5 V pin in the table beeps to U9 pin 14. U12 may read a fraction of an ohm more, through FB1.
- [ ] 5 V to ground does not beep. The reading may climb as capacitors charge. A steady value under 100 ohm means a fault.
- [ ] U14 pin 40 to U9 pin 14 reads a few ohms at most, through the fuse F1.
- [ ] TP4 beeps to ground only while RESET (SW4) is pressed.

| Socket | 5 V pin | Ground pin |
| --- | --- | --- |
| U1 CPU | 40 | 20 |
| U2 flash | 32 | 16 |
| U3, U4 RAM | 24 | 12 |
| U5, U6, U7 | 16 | 8 |
| U8, U9 | 14 | 7 |
| U10 UART | 44 | 22 |
| U11 optocoupler | 6 | 5 |
| U12 amplifier | 8 | 4 |

## Stage 2: First power, no chips

The board gets its 5 V only through the USB module's socket, U14.

- [ ] Before using the module in the board, load `nes-midi.uf2` onto it: hold BOOT while plugging it in, then drag the file onto the drive. The computer should then show a small drive, NES SYNTH, and list "NES MIDI Synth".
- [ ] Power the board. With a bench supply, leave the module out and feed 5.0 V, limited to 200 mA, into U14 pin 40 with ground on pin 38. Otherwise fit the module and plug in USB. Never use both.
- [ ] The red POWER light is on.
- [ ] Every 5 V pin in the Stage 1 table reads 4.75 to 5.25 V.
- [ ] TP4 reads about 5 V within a second, and 0 V while RESET is pressed.
- [ ] With a scope: U10 pin 18 shows 8 MHz.

**If the supply hits its limit or the light stays off:** unplug and recheck U13, the capacitors and the solder joints.

## Stage 3: New chips and the amplifier

Fit U9, U11 and U12. Volume at minimum, nothing in the audio jacks.

- [ ] U12 pin 3 settles near 2.5 V after about 3 seconds.
- [ ] U12 pins 1 and 7 also read near 2.5 V.
- [ ] The tip contacts of both audio jacks read close to 0 V. Don't connect headphones or a mixer until they do.
- [ ] U11 pin 4 reads about 5 V with no MIDI cable connected.

## Stage 4: The clock

- [ ] Before fitting U8, check that its legs 1-2, 3-4 and 6-7 don't beep. Solder was bridging them.
- [ ] Fit U8 and set JP1 to 1-2, the crystal.
- [ ] With a scope: TP3 shows 21.477 MHz.

A multimeter can't confirm the clock. Without a scope, go on: the 440 Hz tone in Stage 7 proves it.

**If it doesn't run:** recheck Y1, R8, R9, C20 and C21, then try 470 ohm for R9. The fallback is an oscillator can in X1 with JP1 on 2-3. A 20 MHz can also needs a retuned program.

## Stage 5: Logic, RAM and UART

Fit U5, U6 and U7, and check the readings below. Then unplug, fit U3, U4 and U10, and check the 5 V supply again.

- [ ] U2 pin 22 reads near 0 V, so the flash is selected.
- [ ] U3 pin 18, U4 pin 18 and U10 pin 16 read high, above about 2.5 V.
- [ ] U7 pin 7 reads near 0 V, and goes high while RESET is pressed.
- [ ] The MIDI and STATUS lights are off.
- [ ] With U3, U4 and U10 fitted, 5 V stays above 4.75 V and no chip gets hot.

## Stage 6: Write the flash

Fit U2 and the USB module. Leave the CPU out.

- [ ] Send the message `F0 7D 4E 45 53 02 F7` to "NES MIDI Synth". The file `pico/write-flash-again.syx` holds it, and [SysEx Librarian](https://snoize.com/SysExLibrarian/docs) on a Mac can send it.
- [ ] The module's light comes on briefly and "NES MIDI Synth" reappears.

**Don't skip the message.** The module can't tell whether a flash chip is fitted, so after Stage 2 it believes the job is done. It also can't read the chip back. The CPU checks the flash in Stage 8. This flash chip is used and untested, so a spare is worth having.

## Stage 7: The CPU and the first sound

Fit U1. Volume low, headphones plugged in but **not on your ears**.

- [ ] Plug in USB. 5 V at U1 pin 40 stays above 4.75 V.
- [ ] Hold button A and tap RESET. A steady tone plays and the STATUS light is on.
- [ ] The tuner app shows A4, 440 Hz, within about 5 cents.
- [ ] With a scope: TP2 shows about 1.79 MHz.

The tone needs only the clock, CPU, flash, decoder, button chip and amplifier. It uses no RAM and no UART, so it separates those faults.

**If it's silent:** check TP4 is at 5 V, send the flash message again, then reseat U1, U2, U5, U6 and U9. **If the pitch is wrong:** the crystal is running at the wrong frequency.

## Stage 8: The self-test

Tap RESET without holding a button.

| What happens | Meaning | What to do |
| --- | --- | --- |
| Silent, STATUS steady | Passed, waiting for MIDI | Go on |
| Low buzz, both lights on | RAM U3 failed | Swap U3 and U4. U4 is a spare for now |
| Low buzz, only the MIDI light on | Flash contents damaged | Send the flash message again, then try another chip |
| Two alternating tones | UART doesn't answer or has no clock | Check U10's seating, X2 and R7 |

## Stage 9: Play it

Test USB first, then the MIDI IN jack. Don't send notes to both at once, because they share one line.

- [ ] USB: notes on channel 1 play and the MIDI light flashes.
- [ ] Three keys held give three notes. A fourth replaces the oldest.
- [ ] Channel 10 plays drums.
- [ ] Button B changes the sound. Button A makes STATUS blink slowly (MULTI), and again returns it to steady (POLY).
- [ ] Each of the four channel switches changes the channel it listens to. It takes effect at once.
- [ ] Sending "all notes off" (CC 123) silences a held note.
- [ ] Control page: set the channel switch to 1, open the page on the NES SYNTH drive in Chrome, Edge, Firefox or Dia, and press Connect MIDI. Changing the sound on the page changes what you hear.
- [ ] Saved settings: pick a clearly different sound on the page, stop playing for 5 seconds, then unplug USB and plug it back in. Wait 2 seconds and play: the sound is still there. Sounds picked with button B are not saved, and RESET brings back the default sound until the next power-up.
- [ ] MIDI IN jack: the same notes play from a keyboard while USB only supplies power.
- [ ] Ten minutes of a busy MIDI file: no stuck notes, and STATUS never flickers fast, which would mean damaged bytes.

## Stage 10: Sound level and noise

Hold button A and tap RESET for the test tone. Set the meter to AC volts.

- [ ] Line out, tip to sleeve, full volume: about 0.2 to 1.2 V. The range is wide because the real CPU's output level isn't known.
- [ ] Both sides of the headphones play.
- [ ] The volume knob works smoothly and reaches silence.
- [ ] Three notes at full volume: note where distortion starts. Some is expected near the top.
- [ ] Line out into a line input, not a microphone input: no loud hum.

**If it's too loud or too quiet:** R24 and R25 set the gain. Half the value gives half the level.

## Stage 11: Timing, heat and endurance

- [ ] Run for one hour with music playing. No crashes, and no chip too hot to touch. The CPU will be warm.
- [ ] Record the current while playing. I estimate 300 to 450 mA.
- [ ] 5 V at U1 pin 40 stays above 4.75 V with the cable you plan to use. The reset chip can trip at 4.5 V.
- [ ] Power up 20 times in a row. It starts every time, which also tests the crystal.
- [ ] With a scope: after U9 pin 8 rises, the address on U10 pin 31 holds for at least 10 ns. After U9 pin 3 rises, it holds for at least 20 ns.

The last check covers the weakest assumption in the design. If you have no scope, the busy MIDI file in Stage 9 is the practical test.

## Stage 12: The case

- [ ] Measure the USB-C connector's position on the fitted module before printing the rear panel. It was taken from a drawing.
- [ ] Print one button cap, the rear panel and the base first, and try the board in them.
- [ ] All plugs go fully in, both buttons click and return, and the knob turns freely.
- [ ] Repeat Stage 8 after closing the case.

## Results to write down

These are the values the design could only estimate. With them I can correct the gain, the notes and the next board version.

| Measurement | Expected | Measured |
| --- | --- | --- |
| 5 V at U1 pin 40, playing | above 4.75 V |  |
| Current, no chips fitted | not estimated |  |
| Current, playing | 300 to 450 mA |  |
| Pitch of the test tone | 440 Hz, within 5 cents |  |
| Line out, test tone, full volume | 0.2 to 1.2 V AC |  |
| Knob position where three notes distort | near the top, if at all |  |
| Address hold after a write | at least 10 ns |  |
| Address hold after a read | at least 20 ns |  |
