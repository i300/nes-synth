// firmware/nes-midi.bin, carried inside the Pico program
.section .rodata
.global synth_image
.balign 4
synth_image: .incbin SYNTH_BIN
// the USB drive with the web page, made by make_drive.py
.global drive_image
.balign 4
drive_image: .incbin DRIVE_BIN
