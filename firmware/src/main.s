; NES CPU MIDI synth. Runs on the RP2A03 of the board in ../../hardware.
; Memory map and wiring: docs/design.md. What the player does: firmware/README.md.
;
; Interrupt: moves UART bytes to a 256-byte ring and counts 60 Hz ticks from the
; sound chip's frame counter. Everything else happens in the main loop.
;
; Never enable sample playback (DMC): it repeats bus reads and would lose MIDI bytes.
; Only use plain absolute addressing on the UART: indexed modes can add a stray read.

.setcpu "6502"
.include "tables.inc"

; ---- hardware
UART_DATA = $2000       ; receive / transmit, divisor low while DLAB = 1
UART_IER  = $2001       ; interrupt enable, divisor high while DLAB = 1
UART_FCR  = $2002
UART_LCR  = $2003
UART_MCR  = $2004
UART_LSR  = $2005
UART_SCR  = $2007
UART_DIVISOR = 16       ; 8 MHz / 16 / 16 = 31250 baud
SND_EN    = $4015
PORT_CH   = $4016       ; write: LEDs, read: channel switch
PORT_BTN  = $4017       ; read: buttons, write: frame counter
LED_MIDI  = 1
LED_STAT  = 2

; ---- voices: 0 pulse 1, 1 pulse 2, 2 triangle, 3 noise
OFF = 0
HELD = 1
PEDAL = 2               ; key is up, sustain pedal keeps it
RELEASE = 3
STACK_MAX = 8           ; held keys remembered per part in MULTI mode

.zeropage
rx_head:  .res 1        ; written by the interrupt
rx_tail:  .res 1
rx_err:   .res 1        ; set by the interrupt
ticks:    .res 1        ; written by the interrupt
ticks_done: .res 1
ml:       .res 1        ; multiply: low byte of result
mb:       .res 1        ; multiply: second factor
t0:       .res 1
t1:       .res 1
t2:       .res 1
status:   .res 1        ; MIDI running status, 0 = ignore data
have:     .res 1        ; 1 = first data byte is waiting
d1:       .res 1
d2:       .res 1
part:     .res 1
mode:     .res 1        ; 0 = POLY, 1 = MULTI
route:    .res 1        ; MULTI: parts that the base channel plays, one bit each, 0 = just part 0
r1:       .res 1        ; the message while it goes to several parts
r2:       .res 1
base:     .res 1        ; channel switch, 0-15
snd_on:   .res 1        ; shadow of SND_EN
led_time: .res 1
err_time: .res 1
frame:    .res 1
sense_on: .res 1        ; active sensing seen
sense_t:  .res 1
btn_last: .res 1
btn_now:  .res 1
sw_last:  .res 1
dr_per:   .res 1
dr_dec:   .res 1
dr_tune:  .res 1        ; CC 74 on the drum part, 64 = as in the table
dr_mode:  .res 1        ; CC 71 on the drum part
per_l:    .res 1
per_h:    .res 1
vol:      .res 1
v_note:   .res 4        ; MIDI note
v_key:    .res 4        ; index into the period table
v_vel:    .res 4
v_state:  .res 4
v_stage:  .res 4        ; 0 attack, 1 decay and sustain
v_env:    .res 4
v_envl:   .res 4        ; low byte of the envelope, for slow rates
v_age:    .res 4
v_part:   .res 4
v_hi:     .res 4        ; last period high byte written, $FF = write again
; parts: POLY uses part 0 for keys and part 3 for drums
pt_vol:   .res 4
pt_expr:  .res 4
pt_wind:  .res 4        ; CC 2 (breath) replaces the velocity, $FF = none seen
pt_gain:  .res 4
pt_mod:   .res 4
pt_prog:  .res 4
pt_duty:  .res 4
pt_atk:   .res 4        ; envelope as MIDI values: times index the rate table,
pt_dec:   .res 4
pt_slev:  .res 4        ; the level is half of v_env
pt_rel:   .res 4
pt_depth: .res 4        ; CC 77, added to the mod wheel
pt_speed: .res 4        ; vibrato phase step per tick
pt_phase: .res 4
pt_sus:   .res 4
pt_range: .res 4        ; pitch bend range, semitones
pt_rpnl:  .res 4
pt_rpnh:  .res 4
pt_bendl: .res 4        ; bend in 1/256 semitone, signed 16 bit
pt_bendh: .res 4
pt_tunl:  .res 4        ; fine tuning, same unit
pt_tunh:  .res 4
pt_offl:  .res 4        ; bend + tuning + vibrato
pt_offh:  .res 4
st_cnt:   .res 4

rom_ptr:  .res 2         ; start-up check only

.bss
rxbuf:    .res 256
st_note:  .res 4 * STACK_MAX
st_vel:   .res 4 * STACK_MAX

.segment "SUM"
rom_sum:  .res 2         ; filled in by src/add_sum.py
.import __RODATA_LOAD__, __RODATA_SIZE__
ROM_PAGES = >(__RODATA_LOAD__ + __RODATA_SIZE__ - 1) - $80 + 1

.code
; ================================================================ power-up
reset:
  sei
  cld
  ldx #$FF
  txs
  inx
  stx PORT_CH           ; LEDs off
  stx $4010             ; no DMC, no DMC interrupt
  lda #$40
  sta PORT_BTN          ; frame interrupt off until everything is ready
  lda #$0F
  sta SND_EN
  lda #$08              ; sweep "negate": without it the low notes are muted
  sta $4001
  sta $4005
  lda #$30              ; all volumes 0
  sta $4000
  sta $4004
  sta $400C
  lda #$FF
  sta $4008
  lda #$08
  sta $4003
  sta $4007
  sta $400F

  ; Button A held at power-up: plain 440 Hz tone. Uses no RAM and no UART.
  lda PORT_BTN
  and #1
  beq ram_test
  lda #LED_STAT
  sta PORT_CH
  lda #<PER_A4
  sta $4002
  lda #>PER_A4 | $08
  sta $4003
  lda #$BF
  sta $4000
@tone: jmp @tone

; Every byte gets a value made from its address, then the inverse. No stack, no variables.
.macro ram_pass inv
  .local fill, check, bad, done
  ldx #0
fill:
  .repeat 8, p
  txa
  eor #(p * $21) ^ inv
  sta p * $100, x
  .endrepeat
  inx
  bne fill
check:
  .repeat 8, p
  txa
  eor #(p * $21) ^ inv
  cmp p * $100, x
  bne bad
  .endrepeat
  inx
  bne check
  beq done
bad:
  jmp ram_bad
done:
.endmacro

ram_test:
  ram_pass $00
  ram_pass $FF
  jmp ram_ok

rom_bad:                ; steady low buzz, MIDI LED on
  lda #LED_MIDI
  bne buzz
ram_bad:                ; steady low buzz, both LEDs on
  lda #LED_MIDI | LED_STAT
buzz:
  sta PORT_CH
  lda #<PER_A2
  sta $4002
  lda #>PER_A2 | $08
  sta $4003
  lda #$3F
  sta $4000
@stop: jmp @stop

ram_ok:
  lda #0
  tax
@clear:
  .repeat 8, p
  sta p * $100, x
  .endrepeat
  inx
  bne @clear

; ---- program flash: the Pico cannot read back what it wrote, so the program adds itself up (about 0.1 s)
  ldy #2                ; skip the stored sum. t0 = sum of bytes, t1 = sum of sums
  lda #$80
  sta rom_ptr + 1
  ldx #<ROM_PAGES
@byte:
  lda (rom_ptr), y
  clc
  adc t0
  sta t0
  adc t1                ; the carry goes along too
  sta t1
  iny
  bne @byte
  inc rom_ptr + 1
  dex
  bne @byte
  lda t0
  cmp rom_sum
  bne rom_bad
  lda t1
  cmp rom_sum + 1
  bne rom_bad
  stx t0
  stx t1
  stx rom_ptr + 1

; ---- UART: set up, then send two bytes to itself (this also proves its clock runs)
  lda #$83
  sta UART_LCR
  lda #UART_DIVISOR
  sta UART_DATA
  lda #0
  sta UART_IER
  lda #$03              ; 8 bits, no parity, 1 stop
  sta UART_LCR
  lda #0
  sta UART_IER
  lda #$01
  sta UART_FCR
  lda #$07              ; FIFO on and cleared, interrupt at 1 byte
  sta UART_FCR
  lda #$10              ; loopback
  sta UART_MCR
  lda UART_LSR          ; clear old error flags
  lda #$A5
  sta UART_SCR
  jsr loop_byte
  bne uart_bad
  lda #$5A
  jsr loop_byte
  bne uart_bad
  lda UART_SCR          ; scratch register must still hold $A5
  cmp #$A5
  beq uart_ok

uart_bad:               ; two alternating tones, LEDs alternate
  lda #$BF
  sta $4000
  lda #LED_MIDI
  sta t0
@next:
  lda t0
  eor #LED_MIDI | LED_STAT
  sta t0
  sta PORT_CH
  lsr
  lda #<PER_A4
  bcc :+
  lda #<(PER_A4 * 2)
: sta $4002
  lda #>PER_A4 | $08
  bcc :+
  lda #>(PER_A4 * 2) | $08
: sta $4003
  ldy #0
  lda #2
  sta t1
@wait:
  inx
  bne @wait
  iny
  bne @wait
  dec t1
  bne @wait
  jmp @next

; Sends A through the loopback. Z set = it came back unchanged within 40 ms.
loop_byte:
  sta t0
  sta UART_DATA
  ldx #0
  ldy #20
@wait:
  lda UART_LSR
  lsr
  bcs @got
  inx
  bne @wait
  dey
  bne @wait
  lda #1
  rts
@got:
  and #$0F              ; overrun, parity, framing, break
  bne @done
  lda UART_DATA
  cmp t0
@done:
  rts

uart_ok:
  lda #$00
  sta UART_MCR
  lda #$07
  sta UART_FCR

  ldx #3
@part:
  jsr part_defaults
  lda #127
  sta pt_vol, x
  lda #2
  sta pt_range, x
  lda #26               ; vibrato at 6.1 Hz
  sta pt_speed, x
  lda #0
  sta pt_tunl, x
  sta pt_tunh, x
  sta pt_depth, x
  sta route
  jsr set_program
  lda #$FF
  sta v_hi, x
  dex
  bpl @part
  lda #64
  sta dr_tune
  lda #$0B              ; triangle off: its length counter gates it
  sta snd_on
  sta SND_EN
  lda PORT_CH
  and #$0F
  sta base
  sta sw_last
  lda #$01
  sta UART_IER          ; interrupt on received data
  lda #$00
  sta PORT_BTN          ; frame counter: 60 Hz interrupt
  cli

; ================================================================ main loop
main:
  ldx rx_tail
  cpx rx_head
  beq @tick
  lda rxbuf, x
  inc rx_tail
  jsr midi_byte
@tick:
  lda ticks
  cmp ticks_done
  beq main
  inc ticks_done
  jsr tick
  jmp main

; ================================================================ interrupt
irq:
  pha
  txa
  pha
  lda SND_EN            ; reading clears the frame interrupt
  and #$40
  beq @rx
  inc ticks
@rx:
  lda UART_LSR
  lsr                   ; carry = byte waiting
  bcc @done
  and #$0F
  bne @bad
  lda UART_DATA
@store:
  ldx rx_head
  sta rxbuf, x
  inx
  cpx rx_tail
  beq @full
  stx rx_head
  jmp @rx
@bad:                   ; overrun or damaged: a byte is lost, so end running status
  sta rx_err
  lda UART_DATA
  lda #$F7
  bne @store
@full:                  ; same when the ring is full: replace its newest byte
  dex
  dex
  lda #$F7
  sta rxbuf, x
  sta rx_err
  bne @rx
@done:
  pla
  tax
  pla
nmi:
  rti

; ================================================================ MIDI parser
midi_byte:
  ldx #0
  stx sense_t
  cmp #$F8
  bcs @realtime
  cmp #$80
  bcs @status
  ldx status
  beq @ret              ; SysEx contents, or data we have no status for
  ldy have
  bne @second
  sta d1
  txa
  and #$E0
  cmp #$C0              ; Cn and Dn carry one data byte
  beq dispatch
  inc have
@ret:
  rts
@second:
  sta d2
  lda #0
  sta have
  jmp dispatch
@status:
  ldx #0
  stx have
  cmp #$F0
  bcc :+
  txa                   ; system messages end running status
: sta status
  rts
@realtime:
  cmp #$FE
  bne :+
  sta sense_on
  rts
: cmp #$FF
  bne @ret
  jmp panic

dispatch:
  lda status
  and #$0F
  ldx mode
  bne @multi
  ldx #0
  cmp base
  beq @ours
  ldx #3
  cmp #9                ; MIDI channel 10 = drums
  beq @ours
  rts
@multi:
  sec
  sbc base
  and #$0F
  cmp #4
  bcc :+
  rts
: tax
  bne @ours
  lda route
  beq @ours
  lda status            ; playing goes to all the parts in route, sound settings only to part 0
  and #$F0
  cmp #$B0
  bne :++
  lda d1
  ldy #playing_end - playing - 1
: cmp playing, y
  beq @all
  dey
  bpl :-
  bmi @ours
: cmp #$C0
  beq @ours
@all:
  lda d1
  sta r1
  lda d2
  sta r2
  ldx #3
@next:
  stx part
  lda bits, x
  and route
  beq :+
  lda r1                ; note off changes d1 and d2
  sta d1
  lda r2
  sta d2
  jsr @ours
: ldx part
  dex
  bpl @next
  rts
@ours:
  stx part
  lda #4
  sta led_time
  lda status
  and #$F0
  cmp #$90
  beq note_on
  cmp #$80
  bne :+
  jmp note_off
: cmp #$B0
  bne :+
  jmp control
: cmp #$C0
  bne :+
  lda d1
  jmp set_program
: cmp #$E0
  bne :+
  jmp bend
: rts

; ================================================================ notes (X = part)
note_on:
  lda d2
  bne :+
  jmp note_off
: cpx #3
  beq drum_on
  lda mode
  beq poly_on

; ---- MULTI: one voice per part, newest key wins, older keys come back
mono_on:
  jsr stack_remove
  ldx part
  lda st_cnt, x
  cmp #STACK_MAX
  bcc @push
  txa                   ; full: forget the oldest key
  asl
  asl
  asl
  tay
  lda st_note, y
  jsr stack_remove_a
@push:
  ldx part
  txa
  asl
  asl
  asl
  clc
  adc st_cnt, x
  tay
  lda d1
  sta st_note, y
  lda d2
  sta st_vel, y
  inc st_cnt, x
  jmp start_voice       ; voice number = part number

drum_on:
  ldy d1
  sty v_note + 3
  lda drum_per, y
  sta dr_per
  lda drum_dec, y
  sta dr_dec
  lda d2
  sta v_vel + 3
  lda #3
  sta v_part + 3
  lda #HELD
  sta v_state + 3
  lda #$FF
  sta v_env + 3
  jmp update_noise

; ---- POLY: three voices, pulses first
poly_on:
  ldx #2                ; same key again: reuse its voice
@same:
  lda v_state, x
  beq :+
  lda v_note, x
  cmp d1
  beq @take
: dex
  bpl @same
  ldx #2
  lda d1
  cmp #LOW_NOTE         ; only the triangle reaches the lowest notes
  bcc @take
  ldx #0
  lda v_state
  beq @take
  inx
  lda v_state + 1
  beq @take
  ; A releasing pulse before the triangle, so a fast melody keeps its sound
  lda v_state
  cmp #RELEASE
  bne @p2
  lda v_state + 1
  cmp #RELEASE
  bne @p1
  lda v_age
  cmp v_age + 1
  bcc @take             ; X = 1: pulse 2 has been going longer
@p1:
  ldx #0
  beq @take
@p2:
  lda v_state + 1
  cmp #RELEASE
  beq @take             ; X = 1
  inx
  lda v_state + 2
  beq @take
  cmp #RELEASE
  beq @take
  ldx #0                ; all busy: take the oldest
  lda v_age
  cmp v_age + 1
  bcs :+
  ldx #1
  lda v_age + 1
: cmp v_age + 2
  bcs @take
  ldx #2
@take:
  ldy #2
@age:
  lda v_age, y
  cmp #$FF
  beq :+
  adc #1                ; carry is clear after the compare
  sta v_age, y
: dey
  bpl @age
  lda #0
  sta v_age, x
  ; falls through

; X = voice. Plays d1 / d2 for the current part.
start_voice:
  jsr set_key
  lda part
  sta v_part, x
  lda #HELD
  sta v_state, x
  lda #0
  sta v_stage, x
  sta v_env, x
  sta v_envl, x
  jsr env_step          ; first envelope step now, not at the next tick
  jmp update_voice

; X = voice: takes note and velocity from d1 / d2, folds the note into the voice's range
set_key:
  lda d2
  sta v_vel, x
  lda d1
  sta v_note, x
  cpx #2
  bne @fold
  clc                   ; the triangle divides by 32 instead of 16
  adc #12
@fold:
  cmp #LOW_NOTE
  bcs @ok
  adc #12               ; carry is clear
  jmp @fold
@ok:
  sta v_key, x
  rts

note_off:
  ldx part
  cpx #3
  beq @ret              ; drums ring out
  lda mode
  bne @mono
  ldx #2
@find:
  lda v_state, x
  cmp #HELD
  bne :+
  lda v_note, x
  cmp d1
  bne :+
  jsr let_go
: dex
  bpl @find
@ret:
  rts
@mono:
  jsr stack_remove
  ldx part
  lda v_state, x
  cmp #HELD
  bne @ret
  lda v_note, x
  cmp d1
  bne @ret
  lda st_cnt, x
  beq let_go
  txa                   ; back to the previous key, without a new attack
  asl
  asl
  asl
  clc
  adc st_cnt, x
  tay
  lda st_note - 1, y
  sta d1
  lda st_vel - 1, y
  sta d2
  jsr set_key
  jmp update_voice

; X = voice: key released
let_go:
  ldy v_part, x
  lda pt_sus, y
  beq :+
  lda #PEDAL
  bne @set
: lda #RELEASE
@set:
  sta v_state, x
  cpx #2                ; the triangle has no volume, so it stops at once
  bne :+
  txa
  pha
  jsr update_voice
  pla
  tax
: rts

; Removes note d1 (or A) from the held keys of the current part
stack_remove:
  lda d1
stack_remove_a:
  sta t0
  ldx part
  lda st_cnt, x
  beq @ret
  sta t1
  txa
  asl
  asl
  asl
  tay
@find:
  lda st_note, y
  cmp t0
  beq @shift
  iny
  dec t1
  bne @find
@ret:
  rts
@shift:
  dec st_cnt, x
@move:
  dec t1
  beq @ret
  lda st_note + 1, y
  sta st_note, y
  lda st_vel + 1, y
  sta st_vel, y
  iny
  bne @move

bits:    .byte 1, 2, 4, 8
playing: .byte 1, 2, 11, 64, 120, 121, 123, 124, 125
playing_end:

; ================================================================ controllers (X = part)
control:
  lda d1
  ldy d2
  cmp #1
  bne :+
  sty pt_mod, x
  rts
: cmp #2
  bne :+
  sty pt_wind, x
  rts
: cmp #7
  bne :+
  sty pt_vol, x
  jmp set_gain
: cmp #11
  bne :+
  sty pt_expr, x
  jmp set_gain
: cmp #64
  beq @pedal
  cmp #6
  beq @data
  cmp #38
  beq @data_low
  cmp #70
  bcc @ret
  cmp #80
  bcs :+
  jmp sound_control
: bne :+
  jmp set_route
: cmp #98
  bcc @ret
  cmp #102
  bcc :+
  jmp control_modes
: ; 98-101
  cmp #100
  beq @rpnl
  bcs @rpnh
  lda #$7F              ; NRPN selected: data entry is not for us
  sta pt_rpnl, x
@ret:
  rts
@rpnl:
  sty pt_rpnl, x
  rts
@rpnh:
  sty pt_rpnh, x
  rts
@data_low:              ; RPN 1, low part: steps of 1/256 semitone
  lda pt_rpnl, x
  eor #1
  ora pt_rpnh, x
  bne @ret
  tya
  lsr
  lsr
  lsr
  lsr
  lsr
  sta t0
  lda pt_tunl, x
  and #$FC
  ora t0
  sta pt_tunl, x
  rts
@tune:                  ; RPN 1 = fine tuning: 0-127 is -1 to +1 semitone, so value * 4 - 256
  tya
  asl
  asl
  sta pt_tunl, x
  lda #0
  cpy #64
  bcs :+
  lda #$FF
: sta pt_tunh, x
  rts
@data:                  ; RPN 0 = pitch bend range
  lda pt_rpnh, x
  bne @ret
  lda pt_rpnl, x
  cmp #1
  beq @tune
  cmp #0
  bne @ret
  cpy #25
  bcc :+
  ldy #24
: sty pt_range, x
  rts
@pedal:
  lda #0
  cpy #64
  bcc :+
  lda #1
: sta pt_sus, x
  cmp #0
  bne @ret
pedal_up:
  ldy #2                ; let go of everything the pedal was holding for this part
@next:
  lda v_state, y
  cmp #PEDAL
  bne :+
  lda v_part, y
  cmp part
  bne :+
  lda #RELEASE
  sta v_state, y
: dey
  bpl @next
  rts
; CC 80 on the base channel: which parts it plays in MULTI
set_route:
  cpx #0
  bne :+
  tya
  and #$0F
  cmp route
  beq :+
  sta route
  jmp panic             ; key-up messages would not reach the old parts
: rts

; Sound controllers 70-79. They stay through a controller reset; a program change loads 70, 72, 73, 75, 79.
sound_control:
  cmp #73
  bne :+
  sty pt_atk, x
: cmp #75
  bne :+
  sty pt_dec, x
: cmp #79
  bne :+
  sty pt_slev, x
: cmp #72
  bne :+
  sty pt_rel, x
: cmp #70
  bne :+
  tya                   ; pulse width: 12.5, 25, 50, 75 %
  asl
  and #$C0
  sta pt_duty, x
  rts
: cmp #77
  bne :+
  sty pt_depth, x
: cmp #76
  bne :++
  lda #104              ; vibrato speed: 64 = 26 a tick = 6.1 Hz
  sta mb
  tya
  jsr mul
  cmp #0                ; mul leaves the flags of the low byte
  bne :+
  lda #1
: sta pt_speed, x
@ret:
  rts
: cpx #3
  bne @ret
  cmp #74
  bne :+
  sty dr_tune
: cmp #71
  bne @ret
  sty dr_mode
  rts

control_modes:
  cmp #121
  bne :+
  jsr part_defaults
  jsr set_gain
  jsr set_offset
  jmp pedal_up
: cmp #120
  beq @silence
  cmp #123
  bcc @ret2
  cmp #126              ; on the base channel: 126 = MULTI, 127 = POLY
  bcc :+
  cpx #0
  bne :+
  eor #$7F              ; 126 -> 1, 127 -> 0
  cmp mode
  beq :+
  sta mode
  jmp panic
:
  lda #RELEASE          ; 123-127: all notes off
  bne @all
@silence:
  lda #OFF
@all:
  sta t0
  lda #0
  sta st_cnt, x
  ldx #3
@voice:
  lda v_state, x
  beq :+
  lda v_part, x
  cmp part
  bne :+
  cpx #3
  beq @drum
  lda t0
  sta v_state, x
: dex
  bpl @voice
  jmp update_all
@drum:
  lda t0                ; drums end by themselves unless silenced
  bne :-
  sta v_state + 3
  beq :-
@ret2:
  rts

; X = part. Values a controller reset restores (volume stays, as MIDI asks)
part_defaults:
  lda #0
  sta pt_mod, x
  sta pt_sus, x
  sta pt_bendl, x
  sta pt_bendh, x
  sta pt_offl, x
  sta pt_offh, x
  lda #127
  sta pt_expr, x
  sta pt_rpnl, x
  sta pt_rpnh, x
  lda #$FF
  sta pt_wind, x
  rts

; X = part, A = program: bits 0-1 waveform, bits 2-3 envelope. Loads the preset's values, which controllers can change.
set_program:
  and #$0F
  sta pt_prog, x
  tay
  and #3
  tay
  lda duties, y
  sta pt_duty, x
  lda pt_prog, x
  lsr
  lsr
  tay
  lda env_atk, y
  sta pt_atk, x
  lda env_dec, y
  sta pt_dec, x
  lda env_sus, y
  sta pt_slev, x
  lda env_rel, y
  sta pt_rel, x
set_gain:
  lda pt_vol, x
  asl
  sta mb
  lda pt_expr, x
  asl
  jsr mul
  lsr
  sta pt_gain, x
  rts

; Pitch bend: (value - 8192) * range / 32 = 1/256 semitones
bend:
  lda d1                ; 14-bit value -> t1:t0
  asl
  sta t0
  lda d2
  lsr
  sta t1
  ror t0
  sec
  lda t1
  sbc #$20
  sta t1
  php                   ; carry clear = downwards
  bcs :+
  lda #0                ; negate (carry is clear, so set it first)
  sec
  sbc t0
  sta t0
  lda #0
  sbc t1
  sta t1
: lda pt_range, x
  sta mb
  lda t0
  jsr mul
  sta t2                ; middle byte
  lda ml
  sta t0
  lda t1
  jsr mul               ; 6 bits * 5 bits
  sta t1
  lda ml
  clc
  adc t2
  sta t2
  bcc :+
  inc t1
: ldy #5                ; t1:t2:t0 >> 5
@shift:
  lsr t1
  ror t2
  ror t0
  dey
  bne @shift
  plp
  bcs @store
  sec
  lda #0
  sbc t0
  sta t0
  lda #0
  sbc t2
  sta t2
@store:
  lda t0
  sta pt_bendl, x
  lda t2
  sta pt_bendh, x
  jsr set_offset
  jmp update_all

; X = part: offset = bend + tuning + vibrato (up to 1/2 semitone each way)
set_offset:
  clc
  lda pt_bendl, x
  adc pt_tunl, x
  sta pt_offl, x
  lda pt_bendh, x
  adc pt_tunh, x
  sta pt_offh, x
  lda pt_mod, x
  clc
  adc pt_depth, x
  beq @ret
  bpl :+
  lda #127
: sta mb
  lda pt_phase, x
  lsr
  lsr
  tay
  lda sine, y
  bmi @down
  asl
  jsr mul
  clc
  adc pt_offl, x
  sta pt_offl, x
  bcc @ret
  inc pt_offh, x
@ret:
  rts
@down:
  eor #$FF
  clc
  adc #1
  asl
  jsr mul
  sta t0
  sec
  lda pt_offl, x
  sbc t0
  sta pt_offl, x
  bcs @ret
  dec pt_offh, x
  rts

; A * mb -> A (high), ml (low). Keeps X and Y.
mul:
  lsr
  sta ml
  lda #0
  .repeat 8
  bcc :+
  clc
  adc mb
: ror
  ror ml
  .endrepeat
  rts

; ================================================================ envelope (X = voice 0-2)
env_step:
  ldy v_part, x
  lda v_state, x
  beq @ret
  cmp #RELEASE
  beq @release
  lda v_stage, x
  bne @decay
  lda pt_atk, y
  tay
  lda v_envl, x
  clc
  adc rate_lo, y
  sta v_envl, x
  lda v_env, x
  adc rate_hi, y
  bcs :+
  sta v_env, x
  rts
: lda #$FF
  sta v_env, x
  inc v_stage, x
@ret:
  rts
@decay:
  lda pt_slev, y
  cmp #127              ; carry: 127 becomes 255, the rest doubles
  rol
  sta t0
  lda pt_dec, y
  jsr @fall
  bcc @floor
  cmp t0
  bcs @store
@floor:
  lda #0
  sta v_envl, x
  lda t0
@store:
  sta v_env, x
  cmp #0                ; the flags may still be from the compare above
  bne @ret
  sta v_state, x        ; faded out
  rts
@release:
  lda pt_rel, y
  jsr @fall
  bcs @store
  lda #0
  beq @store
; A = time: takes one step off. Returns the new level in A, carry clear = went below 0.
@fall:
  tay
  lda v_envl, x
  sec
  sbc rate_lo, y
  sta v_envl, x
  lda v_env, x
  sbc rate_hi, y
  rts

; ================================================================ sound registers
update_all:
  ldx #2
: jsr update_voice
  dex
  bpl :-
update_noise:
  lda #0
  ldx #3
  ldy v_state + 3
  beq :+
  jsr volume
: ora #$30
  sta $400C
  lda dr_tune           ; period + 16 - tune / 4, kept within 0-15
  lsr
  lsr
  sta t0
  lda dr_per
  and #$0F
  ora #$10
  sec
  sbc t0
  bcs :+
  lda #0
: cmp #$10
  bcc :+
  lda #$0F
: ldy dr_mode           ; below 43 each drum's own mode, then always hiss, from 85 always metallic
  cpy #43
  bcs :+
  sta t0
  lda dr_per
  and #$80
  ora t0
: cpy #85
  bcc :+
  ora #$80
: sta $400E
  rts

; X = voice -> A = 0-15 from velocity or breath, part volume and envelope
volume:
  ldy v_part, x
  lda pt_gain, y
  beq @ret
  asl
  sta mb
  lda pt_wind, y
  beq @ret              ; no breath: silent
  bpl :+
  lda v_vel, x
: asl
  jsr mul
  sta mb
  lda v_env, x
  beq @ret
  jsr mul
  clc
  adc #8
  bcs @max
  lsr
  lsr
  lsr
  lsr
  bne @ret
  lda #1                ; quiet, but not gone
@ret:
  rts
@max:
  lda #15
  rts

; X = voice 0-2. Keeps X.
update_voice:
  lda v_state, x
  beq @volume_done      ; A = 0
  jsr volume
@volume_done:
  sta vol
  bne :+
  jmp @write            ; silent: the pitch does not matter
: ; pitch = key + offset, in 1/256 semitone
  ldy v_part, x
  lda pt_offl, y
  sta mb                ; fraction
  lda v_key, x
  clc
  adc pt_offh, y
  cmp #TOP_NOTE
  bcc :+
  ldy #0                ; past an end of the table
  sty mb
  cmp #200
  lda #TOP_NOTE
  bcc :+
  tya                   ; went below 0
: tay
  cpy #LOW_NOTE - 1
  bcs :+
  lda #$FF              ; below the channel's range: stay at its lowest pitch
  sta per_l
  lda #$07
  sta per_h
  bne @write
: lda per_lo, y         ; between two notes: subtract part of the difference
  sec
  sbc per_lo + 1, y
  jsr mul
  sta t0
  lda #$7F
  cmp ml                ; carry clear = round up, takes one more off
  lda per_lo, y
  sbc t0
  sta per_l
  lda per_hi, y
  sbc #0
  sta per_h
  cmp #8
  bcc @write
  lda #$FF
  sta per_l
  lda #$07
  sta per_h
@write:
  cpx #2
  beq @triangle
  ldy v_part, x
  lda pt_duty, y
  ora #$30
  ora vol
  pha
  txa
  asl
  asl
  tay
  pla
  sta $4000, y
  lda vol
  beq @ret
  lda per_l
  sta $4002, y
  lda per_h             ; writing this restarts the wave, so only when it changes
  cmp v_hi, x
  beq @ret
  sta v_hi, x
  ora #$08
  sta $4003, y
@ret:
  rts
@triangle:
  lda vol
  beq @tri_off
  lda v_state, x
  cmp #RELEASE
  beq @tri_off
  lda snd_on
  and #4
  bne @tri_pitch
  lda snd_on
  ora #4
  sta snd_on
  sta SND_EN
  lda #$FF
  sta v_hi, x
@tri_pitch:
  lda per_l
  sta $400A
  lda per_h
  cmp v_hi, x
  beq @ret
  sta v_hi, x
  ora #$08
  sta $400B
  rts
@tri_off:
  lda snd_on
  and #<~4
  sta snd_on
  sta SND_EN
  rts

; ================================================================ 60 times a second
tick:
  inc frame
  jsr inputs

  ldx #2
: lda pt_phase, x
  clc
  adc pt_speed, x
  sta pt_phase, x
  jsr set_offset
  dex
  bpl :-
  ldx #2
: jsr env_step
  dex
  bpl :-
  lda v_state + 3
  beq @noise_done
  lda v_env + 3
  sec
  sbc dr_dec
  bcs :+
  lda #0
  sta v_state + 3
: sta v_env + 3
@noise_done:
  jsr update_all

  ; Active sensing: a sender that used it and then went quiet was unplugged
  lda sense_on
  beq @leds
  inc sense_t
  lda sense_t
  cmp #20               ; 1/3 second
  bcc @leds
  jsr panic

@leds:
  lda rx_err
  beq :+
  lda #0
  sta rx_err
  lda #60
  sta err_time
: ldy #0
  lda led_time
  beq :+
  dec led_time
  ldy #LED_MIDI
: sty t0
  lda err_time
  beq @normal
  dec err_time
  lda frame             ; fast flicker: receive error in the last second
  and #4
  jmp @stat
@normal:
  lda mode
  eor #1                ; POLY: steady
  bne @stat
  lda frame             ; MULTI: slow blink
  and #32
@stat:
  beq :+
  lda #LED_STAT
: ora t0
  sta PORT_CH
  rts

; Buttons and channel switch. Both must read the same twice (1/60 s apart).
inputs:
  lda PORT_BTN
  and #3
  tay
  cmp btn_last
  sty btn_last
  bne @switch
  eor btn_now           ; changed bits
  and btn_last          ; that are now pressed
  sty btn_now
  lsr
  bcc :+
  pha
  lda mode              ; A: POLY / MULTI
  eor #1
  sta mode
  jsr panic
  pla
: lsr
  bcc @switch
  ldx pt_prog           ; B: next sound on both pulse parts
  inx
  txa
  ldx #1
  jsr set_program
  lda pt_prog, x
  dex
  jsr set_program
@switch:
  lda PORT_CH
  and #$0F
  cmp sw_last
  sta sw_last
  bne @ret
  cmp base
  beq @ret
  sta base
  jmp panic             ; key-up messages of the old channel will not arrive
@ret:
  rts

; Everything silent, controllers back to normal
panic:
  ldx #3
: lda #0
  sta v_state, x
  sta st_cnt, x
  jsr part_defaults
  jsr set_gain
  dex
  bpl :-
  lda #0
  sta sense_on
  sta sense_t
  jmp update_all

; ================================================================ tables
.rodata
duties:  .byte $80, $40, $00, $C0      ; 50, 25, 12.5, 75 %
;              organ piano pluck pad   (times: 0 = 1/60 s, 48 = 0.18 s, 99 = 2.2 s, 127 = 8.5 s)
env_atk: .byte 0,    0,    0,    76
env_dec: .byte 64,   99,   59,   64
env_sus: .byte 127,  0,    28,   127
env_rel: .byte 14,   48,   38,   71

.segment "VECTORS"
  .word nmi, reset, irq
