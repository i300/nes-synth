// firmware/nes-midi.bin, carried inside the Pico program
.section .rodata
.global synth_image
.balign 4
synth_image: .incbin SYNTH_BIN
