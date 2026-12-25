// Pico 2 / RP2350-Plus program: USB MIDI for the NES synth, and the writer of its program flash.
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
    usb_midi_t midi = {0}; uint32_t light = 0;
    while (true) {
        tud_task();
        bool c = tud_mounted() && !tud_suspended();
        if (connected && !c) ring_all_off(&line);      // cable pulled or computer asleep: no hanging notes
        connected = c;
        // reading only while there is room makes the computer wait, so nothing is lost
        uint8_t packet[4], out[3];
        while (ring_free(&line) >= 3 && tud_midi_packet_read(packet)) {
            int command, n = usb_midi_packet(&midi, packet, out, &command);
            for (int i = 0; i < n; i++) ring_put(&line, out[i]);
            if (n) { gpio_put(PIN_LED, 1); light = time_us_32(); }
            if (command == CMD_UPDATE_MODE) reset_usb_boot(0, 0);
            if (command == CMD_WRITE_AGAIN) { record_set(0, false); watchdog_reboot(0, 0, 10); while (true) tight_loop_contents(); }
        }
        while (!ring_empty(&line) && !pio_sm_is_tx_fifo_full(pio, sm)) pio_sm_put(pio, sm, ring_get(&line));
        if (time_us_32() - light > 30000) gpio_put(PIN_LED, 0);
    }
}
