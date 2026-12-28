// Pico 2 / RP2350-Plus program: USB MIDI for the NES synth, the memory for its sound settings, the USB drive with the
// web page (drive.c), and the writer of its program flash.
//
// GP0-GP14 = A0-A14, GP15-GP22 = D0-D7. GP26 = MIDI line, GP27 = flash write enable, GP28 = reset, each through a
// transistor that pulls the line low when the pin is high. Until this program sets them, the Pico's own
// pull-downs keep the transistors off, so the synth runs even while the Pico is in its update mode.
#include <string.h>
#include "hardware/clocks.h"
#include "hardware/flash.h"
#include "hardware/pio.h"
#include "hardware/sync.h"
#include "hardware/watchdog.h"
#include "pico/bootrom.h"
#include "pico/stdlib.h"
#include "tusb.h"
#include "core.h"
#include "midi_out.pio.h"

enum { PIN_DATA = 15, PIN_LED = 25, PIN_MIDI = 26, PIN_WRITE = 27, PIN_RESET = 28 };
#define BUS_MASK 0x7FFFFFu
extern const uint8_t synth_image[SYNTH_SIZE];

// ---- the bus
static void set_reset(bool low) { gpio_put(PIN_RESET, low); }
static void set_write(bool low) { gpio_put(PIN_WRITE, low); }
static void put(uint16_t a, uint8_t d) { gpio_put_masked(BUS_MASK, a | (uint32_t)d << PIN_DATA); }
static void drive(bool on) { gpio_set_dir_masked(BUS_MASK, on ? BUS_MASK : 0); }
static void wait(uint32_t us) { busy_wait_us(us); }
static const bus_t bus = {set_reset, set_write, drive, put, wait};

static void pins_init(void) {
    for (int i = PIN_WRITE; i <= PIN_RESET; i++) { gpio_init(i); gpio_put(i, 0); gpio_set_dir(i, GPIO_OUT); }
    for (int i = 0; i < 23; i++) {       // disconnected from the running bus: no pulls, input stage off
        gpio_init(i); gpio_disable_pulls(i); gpio_set_input_enabled(i, false);
    }
    gpio_init(PIN_LED); gpio_set_dir(PIN_LED, GPIO_OUT);
}

// ---- which synth program the flash chip holds. Kept in the Pico's own flash, one sector before the last
typedef struct { uint32_t magic, crc; } record_t;
#define RECORD_AT (PICO_FLASH_SIZE_BYTES - 2 * FLASH_SECTOR_SIZE)
#define MAGIC 0x4E455331u
static void record_set(uint32_t crc, bool valid) {
    static uint8_t page[FLASH_PAGE_SIZE]; memset(page, 0xFF, sizeof page);
    record_t r = {MAGIC, crc}; memcpy(page, &r, sizeof r);
    uint32_t s = save_and_disable_interrupts();
    flash_range_erase(RECORD_AT, FLASH_SECTOR_SIZE);
    if (valid) flash_range_program(RECORD_AT, page, FLASH_PAGE_SIZE);
    restore_interrupts(s);
}
static void update_synth(void) {
    const record_t *r = (const record_t *)(XIP_BASE + RECORD_AT); uint32_t crc = crc32(synth_image, SYNTH_SIZE);
    if (r->magic == MAGIC && r->crc == crc) return;
    gpio_put(PIN_LED, 1);
    record_set(0, false);                // if the power fails now, the next start writes again
    flash_write(&bus, synth_image);
    record_set(crc, true);
    gpio_put(PIN_LED, 0);
}

// ---- sound settings, in two more sectors of the Pico's flash
#define SETTINGS_AT (PICO_FLASH_SIZE_BYTES - 4 * FLASH_SECTOR_SIZE)
static settings_t settings; static rpn_t rpn; static int slot; static uint32_t number;
static void settings_load(void) { settings_clear(&settings, &rpn); slot = slot_newest((const uint8_t *)(XIP_BASE + SETTINGS_AT), &settings, &number); }
static void settings_save(void) {
    static uint8_t data[SLOT_SIZE]; slot = slot_next((const uint8_t *)(XIP_BASE + SETTINGS_AT), slot); slot_fill(data, &settings, ++number);
    uint32_t at = SETTINGS_AT + slot * SLOT_SIZE, s = save_and_disable_interrupts();
    if (slot % SLOTS_PER_SECTOR == 0) flash_range_erase(at, FLASH_SECTOR_SIZE);
    flash_range_program(at, data, SLOT_SIZE);
    restore_interrupts(s);
}

// ---- USB MIDI
static ring_t line; static PIO pio; static uint sm; static bool connected;
static void midi_out_init(void) {
    uint offset; hard_assert(pio_claim_free_sm_and_add_program(&midi_out_program, &pio, &sm, &offset));
    pio_sm_config c = midi_out_program_get_default_config(offset);
    sm_config_set_out_pins(&c, PIN_MIDI, 1); sm_config_set_sideset_pins(&c, PIN_MIDI);
    sm_config_set_out_shift(&c, true, false, 32); sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_NONE);
    sm_config_set_clkdiv(&c, (float)clock_get_hz(clk_sys) / (8 * 31250));
    pio_sm_set_pins_with_mask(pio, sm, 1u << PIN_MIDI, 1u << PIN_MIDI);
    pio_sm_set_pindirs_with_mask(pio, sm, 1u << PIN_MIDI, 1u << PIN_MIDI);
    pio_gpio_init(pio, PIN_MIDI); gpio_set_outover(PIN_MIDI, GPIO_OVERRIDE_INVERT);
    pio_sm_init(pio, sm, offset, &c); pio_sm_set_enabled(pio, sm, true);
}

int main(void) {
    pins_init();
    sleep_ms(300);                       // let the 5 V supply settle before writing anything
    update_synth();
    midi_out_init();
    tusb_init();
    settings_load();
    usb_midi_t midi = {0}; uint32_t light = 0, heard = 0, changed = 0, first = 0; bool unsaved = false;
    int restore = 0, answer = -1;        // next setting to send to the synth, and to the web page; -1 = not sending
    uint32_t start = time_us_32();       // the synth tests itself first, about 0.1 s
    while (true) {
        tud_task();
        bool c = tud_mounted() && !tud_suspended();
        if (connected && !c) ring_all_off(&line);      // cable pulled or computer asleep: no hanging notes
        connected = c;
        if (restore >= 0 && time_us_32() - start > 1000000) {
            uint8_t m[3]; int n = 1;
            while (ring_free(&line) >= 3 && (n = settings_message(&settings, &restore, m)) > 0) for (int i = 0; i < n; i++) ring_put(&line, m[i]);
            if (!n) restore = -1;
        }
        if (!connected) answer = -1;
        while (answer >= 0) {
            uint8_t m[3] = {0}; int next = answer, n = settings_message(&settings, &next, m);
            uint8_t p[4] = {m[0] >> 4, m[0], m[1], m[2]}, end[4] = {0x0B, 0xBF, ASK_CONTROL, ANSWER_END};
            if (!tud_midi_packet_write(n ? p : end)) break;      // full: go on in the next round
            answer = n ? next : -1;
        }
        // reading only while there is room makes the computer wait, so nothing is lost
        uint8_t packet[4], out[3];
        while (restore < 0 && answer < 0 && ring_free(&line) >= 3 && tud_midi_packet_read(packet)) {
            int command, n = usb_midi_packet(&midi, packet, out, &command);
            if (n == 3 && out[0] == 0xBF && out[1] == ASK_CONTROL) { if (out[2] == ASK_VALUE) answer = 0; continue; }
            for (int i = 0; i < n; i++) ring_put(&line, out[i]);
            if (n) heard = time_us_32();
            if (settings_watch(&settings, &rpn, out, n)) { changed = heard; if (!unsaved) unsaved = true, first = heard; }
            if (n) { gpio_put(PIN_LED, 1); light = time_us_32(); }
            if (command == CMD_UPDATE_MODE) reset_usb_boot(0, 0);
            if (command == CMD_WRITE_AGAIN) { record_set(0, false); watchdog_reboot(0, 0, 10); while (true) tight_loop_contents(); }
        }
        while (!ring_empty(&line) && !pio_sm_is_tx_fifo_full(pio, sm)) pio_sm_put(pio, sm, ring_get(&line));
        // saving stops everything for a moment, so wait for a pause, but not for ever
        uint32_t t = time_us_32();
        if (unsaved && t - changed > 1000000 && (t - heard > 1000000 || t - first > 20000000)) { settings_save(); unsaved = false; }
        if (time_us_32() - light > 30000) gpio_put(PIN_LED, 0);
    }
}
