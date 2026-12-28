#include "core.h"
#include <string.h>

int usb_midi_packet(usb_midi_t *m, const uint8_t p[4], uint8_t out[3], int *command) {
    //                          0  1  2  3  4  5  6  7  8  9  A  B  C  D  E  F
    static const uint8_t size[] = {0, 0, 2, 3, 3, 1, 2, 3, 3, 3, 3, 3, 2, 2, 3, 1};
    static const uint8_t ours[] = {0xF0, 0x7D, 'N', 'E', 'S'};
    int kind = p[0] & 15, n = size[kind];
    *command = CMD_NONE;
    // kind 5 is the end of a system exclusive message, or a single byte such as tune request (F6)
    if (kind == 4 || kind == 6 || kind == 7 || (kind == 5 && p[1] == 0xF7)) {
        for (int i = 1; i <= n; i++) {
            if (p[i] == 0xF0) m->len = 0;
            if (m->len < sizeof m->sysex) m->sysex[m->len++] = p[i];     // too long: stays full, so it cannot match
        }
        if (kind != 4 && m->len == 7 && m->sysex[6] == 0xF7) {
            bool same = true;
            for (int i = 0; i < 5; i++) same = same && m->sysex[i] == ours[i];
            if (same && (m->sysex[5] == CMD_UPDATE_MODE || m->sysex[5] == CMD_WRITE_AGAIN)) *command = m->sysex[5];
        }
        if (kind != 4) m->len = 0;
        return 0;
    }
    if (n && !(p[1] & 0x80)) return 0;                                   // not a message
    for (int i = 0; i < n && i < 3; i++) out[i] = p[1 + i];
    return n;
}

void ring_all_off(ring_t *r) {
    r->tail = r->head;
    // the line may have stopped in the middle of a message; a new status byte makes the synth forget it
    for (int c = 0; c < 16; c++) { ring_put(r, 0xB0 | c); ring_put(r, 64); ring_put(r, 0); ring_put(r, 0xB0 | c); ring_put(r, 123); ring_put(r, 0); }
}

// The Pico cannot see when the chip is done, so each step waits longer than the data sheet's maximum:
// 20 us for a byte, 100 ms to erase the chip.
static void cycle(const bus_t *b, uint16_t a, uint8_t d) {
    b->put(a, d); b->wait_us(1);
    b->write(true); b->wait_us(2);       // the chip takes the address now ...
    b->write(false); b->wait_us(3);      // ... and the data now. The line rises through a resistor, so allow time
}
static void command(const bus_t *b, uint8_t c) { cycle(b, 0x5555, 0xAA); cycle(b, 0x2AAA, 0x55); cycle(b, 0x5555, c); }

void flash_write(const bus_t *b, const uint8_t *image) {
    b->write(false); b->reset(true); b->wait_us(2000);
    b->put(0, 0xFF); b->drive(true); b->wait_us(10);
    command(b, 0x80); command(b, 0x10); b->wait_us(120000);
    for (uint32_t a = 0; a < SYNTH_SIZE; a++) {
        if (image[a] == 0xFF) continue;  // already so after erasing
        command(b, 0xA0); cycle(b, a, image[a]); b->wait_us(25);
    }
    b->drive(false); b->wait_us(1000); b->reset(false);
}

uint32_t crc32(const uint8_t *p, uint32_t n) {
    uint32_t c = 0xFFFFFFFF;
    while (n--) { c ^= *p++; for (int i = 0; i < 8; i++) c = c >> 1 ^ (c & 1 ? 0xEDB88320 : 0); }
    return ~c;
}

// ---- settings
static const uint8_t controls[S_COUNT - S_CONTROLS] = {7, 70, 71, 72, 73, 74, 75, 76, 77, 79, 80};

void settings_clear(settings_t *s, rpn_t *r) { memset(s, 0xFF, sizeof *s); memset(r, 127, sizeof *r); }

static bool set(uint8_t *at, uint8_t v) { bool changed = *at != v; *at = v; return changed; }
bool settings_watch(settings_t *s, rpn_t *r, const uint8_t *m, int n) {
    int ch = m[0] & 15; uint8_t *v = s->v[ch]; bool changed = false;
    if (n == 2 && m[0] >> 4 == 0xC) {
        changed = set(&v[S_PROGRAM], m[1]);
        for (int i = S_CONTROLS; i < S_COUNT; i++) {     // a program loads its own values for these
            uint8_t c = controls[i - S_CONTROLS]; if (c == 70 || c == 72 || c == 73 || c == 75 || c == 79) changed |= set(&v[i], 0xFF);
        }
        return changed;
    }
    if (n != 3 || m[0] >> 4 != 0xB) return false;
    uint8_t c = m[1], x = m[2];
    if (c == 126 || c == 127) { for (int i = 0; i < 16; i++) changed |= set(&s->v[i][S_MODE], i == ch ? c : 0xFF); return changed; }
    if (c == 98 || c == 99) r->low[ch] = 127;
    if (c == 100) r->low[ch] = x;
    if (c == 101) r->high[ch] = x;
    if (c == 121) r->low[ch] = r->high[ch] = 127;
    if (c == 6 && !r->high[ch] && r->low[ch] == 0) return set(&v[S_BEND_RANGE], x);
    if (c == 6 && !r->high[ch] && r->low[ch] == 1) { changed = set(&v[S_TUNE], x); return set(&v[S_TUNE_LOW], 0) || changed; }
    if (c == 38 && !r->high[ch] && r->low[ch] == 1) return set(&v[S_TUNE_LOW], x);
    for (int i = S_CONTROLS; i < S_COUNT; i++) if (c == controls[i - S_CONTROLS]) return set(&v[i], x);
    return false;
}

int settings_message(const settings_t *s, int *pos, uint8_t out[3]) {
    // what a channel can need, in order: control number, and the setting that supplies the value (or a fixed value)
    enum { FIXED = 0x80, PROGRAM = 0x100 };
    static const struct { uint16_t control; uint8_t value, needs; } step[] = {
        {0, S_MODE, S_MODE}, {PROGRAM, S_PROGRAM, S_PROGRAM},
        {101, FIXED | 0, S_BEND_RANGE}, {100, FIXED | 0, S_BEND_RANGE}, {6, S_BEND_RANGE, S_BEND_RANGE},
        {101, FIXED | 0, S_TUNE}, {100, FIXED | 1, S_TUNE}, {6, S_TUNE, S_TUNE}, {38, S_TUNE_LOW, S_TUNE_LOW},
        {101, FIXED | 127, S_BEND_RANGE}, {100, FIXED | 127, S_BEND_RANGE}, {101, FIXED | 127, S_TUNE}, {100, FIXED | 127, S_TUNE}};
    enum { STEPS = sizeof step / sizeof *step, ALL = STEPS + S_COUNT - S_CONTROLS };
    while (*pos < 16 * ALL) {
        int ch = *pos / ALL, i = *pos % ALL; const uint8_t *v = s->v[ch]; ++*pos;
        if (i >= STEPS) {
            uint8_t x = v[S_CONTROLS + i - STEPS]; if (x > 127) continue;
            out[0] = 0xB0 | ch; out[1] = controls[i - STEPS]; out[2] = x; return 3;
        }
        if (v[step[i].needs] > 127) continue;
        uint8_t x = step[i].value & FIXED ? step[i].value & 127 : v[step[i].value];
        if (step[i].control == PROGRAM) { out[0] = 0xC0 | ch; out[1] = x; return 2; }
        out[0] = 0xB0 | ch; out[1] = i ? step[i].control : x; out[2] = i ? x : 0; return 3;     // the mode is a control number
    }
    return 0;
}

typedef struct { uint32_t magic, number, crc; settings_t s; } slot_t;
_Static_assert(sizeof(slot_t) <= SLOT_SIZE, "a slot holds the settings");
#define SLOT_MAGIC 0x4E455332u
int slot_newest(const uint8_t *area, settings_t *s, uint32_t *number) {
    int best = -1; *number = 0;
    for (int i = 0; i < SLOTS; i++) {
        slot_t t; memcpy(&t, area + i * SLOT_SIZE, sizeof t);
        if (t.magic != SLOT_MAGIC || t.crc != crc32((const uint8_t *)&t.s, sizeof t.s) || (best >= 0 && t.number <= *number)) continue;
        best = i; *number = t.number; *s = t.s;
    }
    return best;
}
int slot_next(const uint8_t *area, int newest) {
    int i = (newest + 1) % SLOTS;
    for (; i % SLOTS_PER_SECTOR; i = (i + 1) % SLOTS) {          // skip one that a power cut left half written
        bool blank = true;
        for (int k = 0; k < SLOT_SIZE; k++) blank &= area[i * SLOT_SIZE + k] == 0xFF;
        if (blank) break;
    }
    return i;
}
void slot_fill(uint8_t slot[SLOT_SIZE], const settings_t *s, uint32_t number) {
    slot_t t = {SLOT_MAGIC, number, crc32((const uint8_t *)s, sizeof *s), *s};
    memset(slot, 0xFF, SLOT_SIZE); memcpy(slot, &t, sizeof t);
}
