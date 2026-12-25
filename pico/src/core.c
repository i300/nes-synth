#include "core.h"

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
