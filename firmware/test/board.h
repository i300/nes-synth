// The nes-midi board in software. The 6502 core (floooh/chips, one step per clock) and the
// 2A03 sound core (Blargg's Nes_Apu) are existing emulators; this file wires them to the
// board's address decoder, a UART model, LEDs, buttons and channel switch.
// Used by the tests (board.cpp) and by the browser version (../web/wasm.cpp).
#pragma once
#include "chips/m6502.h"
#include "Nes_Apu.h"
#include "uart16550.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <deque>

struct Event { double t; int kind; int value; };   // kind 0 byte, 1 damaged byte, 2 switch, 3 buttons
const double MIDI_BAUD = 31250;

struct Board {
    double hz = 21477272.727 / 12;
    uint8_t rom[32768], ram[2048], ram2[2048], regs[0x18] = {};
    bool has_ram2 = true; int bad_ram = -1;
    Uart uart; Nes_Apu apu; Blip_Buffer buf[4];
    m6502_t cpu; uint64_t pins = 0;
    std::deque<Event> events; double line_free = 0;
    int sw = 0, buttons = 0, leds = -1; bool ready = false;
    long c = 0, frame_start = 0; uint8_t bus = 0;
    FILE *log = nullptr;
    long rom_writes = 0, unmapped = 0, ram2_used = 0, dmc = 0, irqs = 0; int ring_max = 0, low_s = 255, head = -1, tail = -1;

    bool init(int rate) {
        for (int i = 0; i < 4; i++) {
            if (buf[i].set_sample_rate(rate, 100)) return false;
            buf[i].clock_rate((uint32_t)lround(hz)); buf[i].bass_freq(0);   // no high-pass: easier to measure
            apu.osc_output(i, &buf[i]);
        }
        apu.osc_output(4, nullptr);
        for (auto &b : ram) b = rand();                       // random contents, like real SRAM
        for (auto &b : ram2) b = rand();
        reset(); return true;
    }
    // Call between frames (right after end_frame)
    void reset() {
        apu.reset(false, 0);
        double clock = uart.clock; bool present = uart.present; uart = Uart(); uart.clock = clock; uart.present = present;
        m6502_desc_t desc; memset(&desc, 0, sizeof desc); desc.bcd_disabled = true;
        pins = m6502_init(&cpu, &desc) | M6502_RES; ready = false;
        events.clear(); line_free = 0;
    }
    double now() const { return c / hz; }
    void midi(double t, int value, bool damaged) {            // bytes follow each other on the cable
        line_free = t = std::max(t, line_free) + 10 / MIDI_BAUD;
        events.push_back({t, damaged, value});
    }
    void cycle() {
        double now = c / hz;
        while (!events.empty() && events.front().t <= now) {
            Event e = events.front(); events.pop_front();
            if (e.kind < 2) uart.line_byte(e.value, e.kind == 1, MIDI_BAUD, e.t);
            else if (e.kind == 2) sw = e.value; else buttons = e.value;
        }
        uart.run(now);
        pins = m6502_tick(&cpu, pins);
        int t = (int)(c - frame_start);
        uint16_t a = M6502_GET_ADDR(pins);
        if (pins & M6502_RW) {
            uint8_t v = bus;                                  // nothing drives the bus: old value stays
            if (a >= 0x8000) v = rom[a & 0x7FFF];
            else if (a < 0x2000) { v = ram[a & 0x7FF]; if ((a & 0x7FF) == bad_ram) v |= 0x10; }
            else if (a < 0x4000) v = uart.read(a & 7, bus);
            else if (a == 0x4015) v = apu.read_status(t ? t : 1);   /* the core needs t >= 1 */
            else if (a == 0x4016) v = (rand() & 0xF0) | sw;   // U6 drives 4 bits, the rest float
            else if (a == 0x4017) v = (rand() & 0xFC) | buttons;
            else if (a >= 0x6000) { ram2_used++; if (has_ram2) v = ram2[a & 0x7FF]; }
            else if (a >= 0x4018) unmapped++;
            M6502_SET_DATA(pins, v); bus = v;
            if (a == 0xFFFE) irqs++;
        } else {
            uint8_t v = M6502_GET_DATA(pins); bus = v;
            if (a >= 0x8000) rom_writes++;
            else if (a < 0x2000) ram[a & 0x7FF] = v;
            else if (a < 0x4000) uart.write(a & 7, v);
            else if (a == 0x4016) {
                if ((v & 3) != leds) { leds = v & 3; if (log) fprintf(log, "%.6f led %d\n", now, leds); }
            } else if (a <= 0x4017) {
                regs[a - 0x4000] = v;
                if ((a >= 0x4011 && a <= 0x4014) || (a == 0x4015 && v & 0x10) || (a == 0x4010 && v)) dmc++;
                else apu.write_register(t, a, v);
                if (a == 0x4017 && v == 0 && !ready) { ready = true; if (log) fprintf(log, "%.6f ready\n", now); }
                if (log) fprintf(log, "%.6f w %04X %02X\n", now, a, v);
            } else if (a >= 0x6000) { ram2_used++; ram2[a & 0x7FF] = v; }
            else unmapped++;
        }
        bool irq = uart.interrupt(now) || apu.earliest_irq(t + 1) <= t;
        pins = irq ? pins | M6502_IRQ : pins & ~M6502_IRQ;
        if (ready) {
            if (cpu.S < low_s) low_s = cpu.S;
            if (head >= 0) ring_max = std::max(ring_max, (ram[head] - ram[tail]) & 255);
        }
        c++;
    }
    // Ends the sound cores' time frame; then samples can be read from buf[0..3]
    void end_frame() {
        int t = (int)(c - frame_start); frame_start = c;
        apu.end_frame(t); for (auto &b : buf) b.end_frame(t);
    }
};
