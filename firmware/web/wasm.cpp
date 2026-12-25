// WebAssembly interface to the emulated board (../test/board.h).
#define CHIPS_IMPL
#include "board.h"
#define API(name) extern "C" __attribute__((export_name(#name)))

static Board b;
static blip_sample_t out[4][2048];

API(rom_ptr) uint8_t *rom_ptr() { return b.rom; }
API(ram_ptr) uint8_t *ram_ptr() { return b.ram; }
API(regs_ptr) uint8_t *regs_ptr() { return b.regs; }
API(out_ptr) blip_sample_t *out_ptr(int ch) { return out[ch]; }
API(start) int start(int rate) { return b.init(rate); }
API(reset) void reset() { b.reset(); }
API(midi) void midi(int byte) { b.midi(b.now(), byte, false); }
API(buttons) void buttons(int v) { b.buttons = v; }
API(leds) int leds() { return b.leds < 0 ? 0 : b.leds; }
API(now) double now() { return b.now(); }
API(ready) int ready() { return b.ready; }
// Runs the board until n new samples (at most 2048) are in out[0..3]
API(run) int run(int n) {
    for (long k = b.buf[0].count_clocks(n); k > 0; k--) b.cycle();
    b.end_frame();
    for (int i = 0; i < 4; i++) b.buf[i].read_samples(out[i], n);
    return n;
}
