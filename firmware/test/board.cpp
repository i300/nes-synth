// The nes-midi board in software. The 6502 core (floooh/chips, one step per clock) and the
// 2A03 sound core (Blargg's Nes_Apu) are existing emulators; this file wires them to the
// board's address decoder, a UART model, LEDs, buttons and channel switch.
//
// usage: board ROM.bin SCRIPT OUT_PREFIX [option=value ...]
//   script lines:  <ms> midi 90 3C 64 | <ms> damaged 40 | <ms> switch 0-15 | <ms> buttons 0-3
//   options:       hz= seconds= uart=0 uart_hz= ram2=0 bad_ram=ADDR seed=
// writes OUT_PREFIX.log (sound and LED writes), .pcm (4 channels, 16 bit, 48 kHz), .wav (mix)
#define CHIPS_IMPL
#include "chips/m6502.h"
#include "Nes_Apu.h"
#include "uart16550.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

struct Event { double t; int kind; int value; };   // kind 0 byte, 1 damaged byte, 2 switch, 3 buttons
const double MIDI_BAUD = 31250;
const int RATE = 48000;

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "usage: board ROM SCRIPT OUT [option=value]\n"); return 2; }
    std::map<std::string, double> opt = {{"hz", 21477272.727 / 12}, {"seconds", 1}, {"uart", 1},
        {"uart_hz", 8e6}, {"ram2", 1}, {"bad_ram", -1}, {"seed", 1}, {"head", -1}, {"tail", -1}};
    for (int i = 4; i < argc; i++) {
        std::string a = argv[i]; size_t e = a.find('=');
        if (e == a.npos || !opt.count(a.substr(0, e))) { fprintf(stderr, "bad option %s\n", argv[i]); return 2; }
        opt[a.substr(0, e)] = strtod(a.c_str() + e + 1, nullptr);
    }
    const double hz = opt["hz"];
    std::vector<uint8_t> rom(32768);
    { std::ifstream f(argv[1], std::ios::binary); f.read((char *)rom.data(), 32768);
      if (f.gcount() != 32768 || f.peek() != EOF) { fprintf(stderr, "ROM must be 32768 bytes\n"); return 2; } }

    std::vector<Event> ev;
    { std::ifstream f(argv[2]); std::string line; double line_free = 0;
      while (std::getline(f, line)) {
        std::istringstream s(line); double ms; std::string k, x;
        if (!(s >> ms >> k)) continue;
        double t = ms / 1000;
        while (s >> x) {
            if (k == "midi" || k == "damaged") {             // bytes follow each other on the cable
                t = std::max(t, line_free) + 10 / MIDI_BAUD; line_free = t;
                ev.push_back({t, k == "damaged", (int)strtol(x.c_str(), 0, 16)});
            } else ev.push_back({t, k == "switch" ? 2 : 3, atoi(x.c_str())});
        } }
      std::stable_sort(ev.begin(), ev.end(), [](const Event &a, const Event &b) { return a.t < b.t; }); }

    srand((int)opt["seed"]);
    uint8_t ram[2048], ram2[2048];                            // random contents, like real SRAM
    for (auto &b : ram) b = rand(); for (auto &b : ram2) b = rand();
    int bad = (int)opt["bad_ram"];
    Uart uart; uart.present = opt["uart"]; uart.clock = opt["uart_hz"];

    Blip_Buffer buf[4]; Nes_Apu apu;
    for (int i = 0; i < 4; i++) {
        if (buf[i].set_sample_rate(RATE, 100)) return 2;
        buf[i].clock_rate((uint32_t)lround(hz)); buf[i].bass_freq(0);   // no high-pass: easier to measure
        apu.osc_output(i, &buf[i]);
    }
    apu.osc_output(4, nullptr);
    apu.reset(false, 0);

    m6502_desc_t desc; memset(&desc, 0, sizeof desc); desc.bcd_disabled = true;
    m6502_t cpu; uint64_t pins = m6502_init(&cpu, &desc);
    pins |= M6502_RES;

    std::string out = argv[3];
    FILE *log = fopen((out + ".log").c_str(), "w"), *pcm = fopen((out + ".pcm").c_str(), "wb");
    if (!log || !pcm) { fprintf(stderr, "cannot write %s\n", out.c_str()); return 2; }
    std::vector<int16_t> mix; double hp = 0;
    long rom_writes = 0, unmapped = 0, ram2_used = 0, dmc = 0, irqs = 0; int ring_max = 0, low_s = 255;
    int sw = 0, buttons = 0, leds = -1; size_t next = 0; bool ready = false;
    uint8_t bus = 0; long frame_start = 0;
    const long total = (long)(opt["seconds"] * hz);
    const int FRAME = 20000;

    for (long c = 0; c < total; c++) {
        double now = c / hz;
        while (next < ev.size() && ev[next].t <= now) {
            Event &e = ev[next++];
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
            else if (a < 0x2000) { v = ram[a & 0x7FF]; if ((a & 0x7FF) == bad) v |= 0x10; }
            else if (a < 0x4000) v = uart.read(a & 7, bus);
            else if (a == 0x4015) v = apu.read_status(t ? t : 1)   /* the core needs t >= 1 */;
            else if (a == 0x4016) v = (rand() & 0xF0) | sw;   // U6 drives 4 bits, the rest float
            else if (a == 0x4017) v = (rand() & 0xFC) | buttons;
            else if (a >= 0x6000) { ram2_used++; if (opt["ram2"]) v = ram2[a & 0x7FF]; }
            else if (a >= 0x4018) unmapped++;
            M6502_SET_DATA(pins, v); bus = v;
            if (a == 0xFFFE && pins & M6502_RW) irqs++;
        } else {
            uint8_t v = M6502_GET_DATA(pins); bus = v;
            if (a >= 0x8000) rom_writes++;
            else if (a < 0x2000) ram[a & 0x7FF] = v;
            else if (a < 0x4000) uart.write(a & 7, v);
            else if (a == 0x4016) {
                if ((v & 3) != leds) { leds = v & 3; fprintf(log, "%.6f led %d\n", now, leds); }
            } else if (a <= 0x4017) {
                if ((a >= 0x4011 && a <= 0x4014) || (a == 0x4015 && v & 0x10) || (a == 0x4010 && v)) dmc++;
                else apu.write_register(t, a, v);
                if (a == 0x4017 && v == 0 && !ready) { ready = true; fprintf(log, "%.6f ready\n", now); }
                fprintf(log, "%.6f w %04X %02X\n", now, a, v);
            } else if (a >= 0x6000) { ram2_used++; ram2[a & 0x7FF] = v; }
            else unmapped++;
        }
        bool irq = uart.interrupt(now) || apu.earliest_irq(t + 1) <= t;
        pins = irq ? pins | M6502_IRQ : pins & ~M6502_IRQ;
        if (ready) {
            if (cpu.S < low_s) low_s = cpu.S;
            if (opt["head"] >= 0) ring_max = std::max(ring_max, (ram[(int)opt["head"]] - ram[(int)opt["tail"]]) & 255);
        }
        if (t + 1 == FRAME || c + 1 == total) {
            apu.end_frame(t + 1); frame_start = c + 1;
            std::vector<blip_sample_t> s[4]; long n = 0;
            for (int i = 0; i < 4; i++) {
                buf[i].end_frame(t + 1); s[i].resize(8192); n = buf[i].read_samples(s[i].data(), 8192);
            }
            for (long k = 0; k < n; k++) {
                int sum = 0;
                for (int i = 0; i < 4; i++) { sum += s[i][k]; fwrite(&s[i][k], 2, 1, pcm); }
                hp += (sum - hp) * 0.0007;                    // the board's coupling capacitors, about 5 Hz
                mix.push_back((int16_t)std::max(-32768.0, std::min(32767.0, sum - hp)));
            }
        }
    }
    fclose(pcm);
    auto stat = [&](const char *n, long v) { fprintf(log, "stat %s %ld\n", n, v); };
    stat("rom_writes", rom_writes); stat("unmapped", unmapped); stat("ram2_used", ram2_used); stat("dmc", dmc);
    stat("overruns", uart.overruns); stat("empty_reads", uart.empty_reads); stat("bad_frames", uart.bad_frames);
    stat("fifo_max", uart.deepest); stat("ring_max", ring_max); stat("stack_used", 255 - low_s); stat("irqs", irqs);
    stat("ready", ready); stat("baud", lround(uart.baud())); stat("pc", cpu.PC);
    fclose(log);

    FILE *w = fopen((out + ".wav").c_str(), "wb");
    uint32_t bytes = mix.size() * 2, u; uint16_t h;
    auto p32 = [&](uint32_t v) { u = v; fwrite(&u, 4, 1, w); }; auto p16 = [&](uint16_t v) { h = v; fwrite(&h, 2, 1, w); };
    fwrite("RIFF", 4, 1, w); p32(36 + bytes); fwrite("WAVEfmt ", 8, 1, w); p32(16); p16(1); p16(1);
    p32(RATE); p32(RATE * 2); p16(2); p16(16); fwrite("data", 4, 1, w); p32(bytes);
    fwrite(mix.data(), 2, mix.size(), w); fclose(w);
    return 0;
}
