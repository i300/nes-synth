// Command line version of the emulated board (board.h), used by test_synth.py and demo.py.
//
// usage: board ROM.bin SCRIPT OUT_PREFIX [option=value ...]
//   script lines:  <ms> midi 90 3C 64 | <ms> damaged 40 | <ms> switch 0-15 | <ms> buttons 0-3
//   options:       hz= seconds= uart=0 uart_hz= ram2=0 bad_ram=ADDR seed=
// writes OUT_PREFIX.log (sound and LED writes), .pcm (4 channels, 16 bit, 48 kHz), .wav (mix)
#define CHIPS_IMPL
#include "board.h"
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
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
    static Board b;
    { std::ifstream f(argv[1], std::ios::binary); f.read((char *)b.rom, 32768);
      if (f.gcount() != 32768 || f.peek() != EOF) { fprintf(stderr, "ROM must be 32768 bytes\n"); return 2; } }
    srand((int)opt["seed"]);
    b.hz = opt["hz"]; b.uart.present = opt["uart"]; b.uart.clock = opt["uart_hz"];
    b.has_ram2 = opt["ram2"]; b.bad_ram = (int)opt["bad_ram"]; b.head = (int)opt["head"]; b.tail = (int)opt["tail"];
    if (!b.init(RATE)) return 2;

    { std::ifstream f(argv[2]); std::string line;
      while (std::getline(f, line)) {
        std::istringstream s(line); double ms; std::string k, x;
        if (!(s >> ms >> k)) continue;
        while (s >> x)
            if (k == "midi" || k == "damaged") b.midi(ms / 1000, (int)strtol(x.c_str(), 0, 16), k == "damaged");
            else b.events.push_back({ms / 1000, k == "switch" ? 2 : 3, atoi(x.c_str())});
      }
      std::stable_sort(b.events.begin(), b.events.end(), [](const Event &a, const Event &c) { return a.t < c.t; }); }

    std::string out = argv[3];
    FILE *log = b.log = fopen((out + ".log").c_str(), "w"), *pcm = fopen((out + ".pcm").c_str(), "wb");
    if (!log || !pcm) { fprintf(stderr, "cannot write %s\n", out.c_str()); return 2; }
    std::vector<int16_t> mix; double hp = 0;
    const long total = (long)(opt["seconds"] * b.hz);
    while (b.c < total) {
        for (int i = 0; i < 20000 && b.c < total; i++) b.cycle();
        b.end_frame();
        static blip_sample_t s[4][8192]; long n = 0;
        for (int i = 0; i < 4; i++) n = b.buf[i].read_samples(s[i], 8192);
        for (long k = 0; k < n; k++) {
            int sum = 0;
            for (int i = 0; i < 4; i++) { sum += s[i][k]; fwrite(&s[i][k], 2, 1, pcm); }
            hp += (sum - hp) * 0.0007;                        // the board's coupling capacitors, about 5 Hz
            mix.push_back((int16_t)std::max(-32768.0, std::min(32767.0, sum - hp)));
        }
    }
    fclose(pcm);
    auto stat = [&](const char *n, long v) { fprintf(log, "stat %s %ld\n", n, v); };
    stat("rom_writes", b.rom_writes); stat("unmapped", b.unmapped); stat("ram2_used", b.ram2_used); stat("dmc", b.dmc);
    stat("overruns", b.uart.overruns); stat("empty_reads", b.uart.empty_reads); stat("bad_frames", b.uart.bad_frames);
    stat("fifo_max", b.uart.deepest); stat("ring_max", b.ring_max); stat("stack_used", 255 - b.low_s); stat("irqs", b.irqs);
    stat("ready", b.ready); stat("baud", lround(b.uart.baud())); stat("pc", b.cpu.PC);
    fclose(log);

    FILE *w = fopen((out + ".wav").c_str(), "wb");
    uint32_t bytes = mix.size() * 2, u; uint16_t h;
    auto p32 = [&](uint32_t v) { u = v; fwrite(&u, 4, 1, w); }; auto p16 = [&](uint16_t v) { h = v; fwrite(&h, 2, 1, w); };
    fwrite("RIFF", 4, 1, w); p32(36 + bytes); fwrite("WAVEfmt ", 8, 1, w); p32(16); p16(1); p16(1);
    p32(RATE); p32(RATE * 2); p16(2); p16(16); fwrite("data", 4, 1, w); p32(bytes);
    fwrite(mix.data(), 2, mix.size(), w); fclose(w);
    return 0;
}
