// Tests core.c on a computer. The flash chip is modelled from the SST39SF010A data sheet, with its slowest times.
// Then the program that arrived in it runs on the emulated board of firmware/test, played through USB MIDI packets.
#define CHIPS_IMPL
#include "../../firmware/test/board.h"
#include "../src/core.h"
#include <set>
#include <string>
#include <vector>
static int failed, count;
static void check(const char *name, bool ok, const std::string &info = "") { count++; failed += !ok; printf("%s  %s%s%s\n", ok ? "ok  " : "FAIL", name, info.empty() ? "" : ": ", info.c_str()); }

// ---- flash chip and board lines
struct Chip {
    uint8_t mem[131072]; double t = 0, busy = 0, reset_at = -1; int step = 0; bool rst = false, we = false, on = false;
    uint16_t a = 0, latched = 0; uint8_t d = 0; std::string error; long programmed = 0, erased = 0; double cut = 1e18;
    void bad(const char *s) { if (error.empty()) error = s; }
    void rise() {
        if (t > cut) return;                                                 // power failed
        if (t < busy) return bad("command while the chip is busy");
        bool u1 = latched == 0x5555 && d == 0xAA, u2 = latched == 0x2AAA && d == 0x55;
        switch (step) {
            case 0: case 3: step = u1 ? step + 1 : 0; if (!u1) bad("wrong unlock"); break;
            case 1: case 4: step = u2 ? step + 1 : 0; if (!u2) bad("wrong unlock"); break;
            case 2: step = d == 0x80 ? 3 : d == 0xA0 ? 6 : 0; if (!step || latched != 0x5555) bad("wrong command"); break;
            case 5: if (d != 0x10 || latched != 0x5555) bad("wrong erase"); memset(mem, 0xFF, sizeof mem); erased++; busy = t + 100000; step = 0; break;
            case 6: mem[latched] &= d; programmed++; busy = t + 20; step = 0; break;
        }
    }
} chip;
static void c_reset(bool low) { chip.rst = low; if (low) chip.reset_at = chip.t; else if (chip.on) chip.bad("CPU released while the Pico drives the bus"); }
static void c_write(bool low) {
    if (low && !chip.we) { if (!chip.on || !chip.rst) chip.bad("write without owning the bus"); chip.latched = chip.a; }
    if (!low && chip.we) chip.rise();
    chip.we = low;
}
static void c_drive(bool on) { if (on && (!chip.rst || chip.t - chip.reset_at < 1000)) chip.bad("bus driven before the CPU let go"); chip.on = on; }
static void c_put(uint16_t a, uint8_t d) { if (chip.we) chip.bad("bus changed during a write"); chip.a = a; chip.d = d; }
static void c_wait(uint32_t us) { chip.t += us; }
static const bus_t bus = {c_reset, c_write, c_drive, c_put, c_wait};

static usb_midi_t um; static int cmd;
static std::vector<uint8_t> feed(std::initializer_list<int> v) { uint8_t p[4], o[3]; int i = 0; for (int x : v) p[i++] = x; int n = usb_midi_packet(&um, p, o, &cmd); return {o, o + n}; }
typedef std::vector<uint8_t> B;

int main(int argc, char **argv) {
    static uint8_t image[SYNTH_SIZE]; FILE *f = fopen(argc > 1 ? argv[1] : "", "rb");
    if (!f || fread(image, 1, SYNTH_SIZE, f) != SYNTH_SIZE) { puts("usage: test nes-midi.bin"); return 2; }

    // messages
    check("note, program change, clock", feed({0x09, 0x90, 60, 100}) == B{0x90, 60, 100} && feed({0x0C, 0xC3, 5, 0}) == B{0xC3, 5} && feed({0x0F, 0xF8, 0, 0}) == B{0xF8});
    check("song position, tune request", feed({0x03, 0xF2, 1, 2}) == B{0xF2, 1, 2} && feed({0x05, 0xF6, 0, 0}) == B{0xF6});
    check("empty and broken packets are dropped", feed({0, 0, 0, 0}).empty() && feed({0x01, 1, 2, 3}).empty() && feed({0x09, 12, 60, 100}).empty());
    auto ours = [](int c, int who = 0x7D) { bool quiet = feed({4, 0xF0, who, 'N'}).empty(); quiet &= cmd == 0 && feed({4, 'E', 'S', c}).empty() && cmd == 0; return feed({5, 0xF7, 0, 0}).empty() && quiet ? cmd : -1; };
    check("update command", ours(1) == CMD_UPDATE_MODE); check("write-again command", ours(2) == CMD_WRITE_AGAIN);
    check("other exclusive messages do nothing", ours(3) == 0 && ours(1, 0x7E) == 0);
    feed({4, 0xF0, 0x7D, 'N'}); feed({4, 'E', 'S', 1}); feed({4, 1, 1, 1}); feed({4, 1, 1, 1}); feed({5, 0xF7, 0, 0}); check("  also when too long", cmd == 0 && ours(1) == 1);
    feed({4, 0xF0, 0x7D, 'N'}); auto mid = feed({0x0F, 0xF8, 0, 0}); feed({4, 'E', 'S', 1}); feed({5, 0xF7, 0, 0}); check("  clock in the middle passes", mid == B{0xF8} && cmd == 1);
    ring_t r = {}; ring_put(&r, 1); ring_all_off(&r); int n = 255 - ring_free(&r); check("unplugging silences 16 channels", n == 96 && ring_get(&r) == 0xB0);
    r = {}; r.head = r.tail = 250; for (int i = 0; i < 255; i++) ring_put(&r, i); bool good = ring_free(&r) == 0; for (int i = 0; i < 255; i++) good &= ring_get(&r) == i; check("queue holds 255 bytes across its end", good && ring_empty(&r));
    check("CRC-32 matches the standard", crc32((const uint8_t *)"123456789", 9) == 0xCBF43926);

    // flash
    for (auto &b : chip.mem) b = rand();
    flash_write(&bus, image); char s[99]; snprintf(s, sizeof s, "%ld bytes written, %.2f s, %s", chip.programmed, chip.t / 1e6, chip.error.empty() ? "no rule broken" : chip.error.c_str());
    check("program written, by the data sheet's rules", chip.error.empty() && !memcmp(chip.mem, image, SYNTH_SIZE) && chip.erased == 1, s);
    check("bus and CPU released afterwards", !chip.on && !chip.rst && !chip.we);
    chip.t = chip.busy = 0; chip.cut = 200000; flash_write(&bus, image); bool partial = memcmp(chip.mem, image, SYNTH_SIZE);
    chip.cut = 1e18; chip.step = 0; chip.t = chip.busy = 0; flash_write(&bus, image); check("power lost halfway: a second run repairs it", partial && chip.error.empty() && !memcmp(chip.mem, image, SYNTH_SIZE));

    // the written program, played over USB
    static Board b; memcpy(b.rom, chip.mem, 32768); if (!b.init(48000)) return 2;
    auto run = [&](double sec) { long end = b.c + (long)(sec * b.hz); while (b.c < end) { for (int i = 0; i < 20000 && b.c < end; i++) b.cycle(); b.end_frame(); static blip_sample_t t[8192]; for (auto &x : b.buf) while (x.read_samples(t, 8192)) {} } };
    auto play = [&](std::initializer_list<int> p) { for (uint8_t v : feed(p)) b.midi(b.now(), v, false); };
    run(.3); check("synth starts, its own flash check passes", b.ready);
    play({0x09, 0x90, 69, 127}); run(.05);
    int period = b.regs[2] | (b.regs[3] & 7) << 8; double hz = b.hz / 16 / (period + 1); snprintf(s, sizeof s, "%.1f Hz", hz);
    check("USB note A4 sounds", (b.regs[0] & 15) > 0 && fabs(hz - 440) < 2, s);
    ring_t q = {}; ring_all_off(&q); while (!ring_empty(&q)) b.midi(b.now(), ring_get(&q), false);
    run(1); check("silent after unplugging", (b.regs[0] & 15) == 0);
    printf("\n%d of %d checks passed\n", count - failed, count); return failed != 0;
}
