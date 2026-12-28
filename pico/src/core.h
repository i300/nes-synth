// The logic of the Pico program without any Pico hardware, so that it can be tested on a computer (../test).
#pragma once
#include <stdbool.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

// ---- USB MIDI to the serial line
enum { CMD_NONE = 0, CMD_UPDATE_MODE = 1, CMD_WRITE_AGAIN = 2 };
typedef struct { uint8_t sysex[8]; uint8_t len; } usb_midi_t;
// Takes one 4-byte USB MIDI packet. Puts 0 to 3 serial bytes in out and returns how many. System exclusive messages are
// not passed on, since the synth ignores them, but ours (F0 7D 4E 45 53 command F7) sets *command.
int usb_midi_packet(usb_midi_t *m, const uint8_t packet[4], uint8_t out[3], int *command);

// Bytes waiting for the 31250 baud line
typedef struct { uint8_t buf[256]; uint8_t head, tail; } ring_t;
static inline int ring_free(const ring_t *r) { return 255 - (uint8_t)(r->head - r->tail); }
static inline bool ring_empty(const ring_t *r) { return r->head == r->tail; }
static inline void ring_put(ring_t *r, uint8_t v) { r->buf[r->head++] = v; }
static inline uint8_t ring_get(ring_t *r) { return r->buf[r->tail++]; }
void ring_all_off(ring_t *r);     // drops what is waiting, then silences all 16 channels

// ---- the sound settings that came over USB, kept so that they are back at the next power-up
// One row per MIDI channel, 0xFF = never set. The order is that of the table in core.c.
enum { S_PROGRAM, S_MODE, S_BEND_RANGE, S_TUNE, S_TUNE_LOW, S_CONTROLS, S_COUNT = 16 };
typedef struct { uint8_t v[16][S_COUNT]; } settings_t;
typedef struct { uint8_t low[16], high[16]; } rpn_t;            // parameter number each channel has selected
void settings_clear(settings_t *s, rpn_t *r);
bool settings_watch(settings_t *s, rpn_t *r, const uint8_t *message, int n);     // true = a setting changed
// Gives the settings back as MIDI messages, one per call. Start with *pos = 0. Returns the length, 0 = all done.
int settings_message(const settings_t *s, int *pos, uint8_t out[3]);

// They are saved in turn in 16 slots over two flash sectors, so a power cut while saving leaves the older copy
#define SLOT_SIZE 512
#define SLOTS 16
#define SLOTS_PER_SECTOR 8
int slot_newest(const uint8_t *area, settings_t *s, uint32_t *number);           // -1 = none
int slot_next(const uint8_t *area, int newest);                                  // first in its sector: erase that first
void slot_fill(uint8_t slot[SLOT_SIZE], const settings_t *s, uint32_t number);

// The web page asks for the settings with BF 77 7F. The answer is the messages above, then BF 77 01.
#define ASK_CONTROL 119
#define ASK_VALUE 127
#define ANSWER_END 1

// ---- writing the SST39SF010A
typedef struct {
    void (*reset)(bool low);      // Q3: hold the NES CPU in reset, which makes it let go of the bus
    void (*write)(bool low);      // Q2: write enable of the flash
    void (*drive)(bool on);       // address and data pins: outputs, or disconnected
    void (*put)(uint16_t address, uint8_t data);
    void (*wait_us)(uint32_t us);
} bus_t;
#define SYNTH_SIZE 32768
void flash_write(const bus_t *bus, const uint8_t *image);

uint32_t crc32(const uint8_t *p, uint32_t n);
#ifdef __cplusplus
}
#endif
