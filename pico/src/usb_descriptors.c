// What the computer sees: a class-compliant USB MIDI device and a small read-only drive. Neither needs a driver.
#include <string.h>
#include "pico/unique_id.h"
#include "tusb.h"

// 0xCAFE is TinyUSB's test vendor id. Fine for your own use; a product for sale needs its own.
static const tusb_desc_device_t device = {
    .bLength = sizeof(tusb_desc_device_t), .bDescriptorType = TUSB_DESC_DEVICE, .bcdUSB = 0x0200,
    .bMaxPacketSize0 = CFG_TUD_ENDPOINT0_SIZE, .idVendor = 0xCAFE, .idProduct = 0x4E45, .bcdDevice = 0x0200,
    .iManufacturer = 1, .iProduct = 2, .iSerialNumber = 3, .bNumConfigurations = 1 };
uint8_t const *tud_descriptor_device_cb(void) { return (uint8_t const *)&device; }

enum { ITF_MIDI, ITF_MIDI_STREAMING, ITF_DRIVE, ITF_COUNT };
static const uint8_t configuration[] = {
    TUD_CONFIG_DESCRIPTOR(1, ITF_COUNT, 0, TUD_CONFIG_DESC_LEN + TUD_MIDI_DESC_LEN + TUD_MSC_DESC_LEN, 0, 500),   // the board may draw 500 mA
    TUD_MIDI_DESCRIPTOR(ITF_MIDI, 0, 0x01, 0x81, 64), TUD_MSC_DESCRIPTOR(ITF_DRIVE, 0, 0x02, 0x82, 64) };
uint8_t const *tud_descriptor_configuration_cb(uint8_t index) { (void)index; return configuration; }

uint16_t const *tud_descriptor_string_cb(uint8_t index, uint16_t langid) {
    static uint16_t d[33]; char serial[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1];
    const char *s; size_t n = 0; (void)langid;
    if (index == 0) { d[1] = 0x0409; n = 1; }
    else {
        if (index == 1) s = "nes-midi";
        else if (index == 2) s = "NES MIDI Synth";
        else if (index == 3) { pico_get_unique_board_id_string(serial, sizeof serial); s = serial; }
        else return NULL;
        for (; s[n] && n < 32; n++) d[1 + n] = s[n];
    }
    d[0] = (uint16_t)(TUSB_DESC_STRING << 8 | (2 * n + 2));
    return d;
}
