// The USB drive "NES SYNTH", read-only. Its contents come from make_drive.py; the rest of the drive reads as zeros.
#include <string.h>
#include "tusb.h"
#include "drive_image.h"
extern const uint8_t drive_image[DRIVE_USED];
static bool ejected;

void tud_mount_cb(void) { ejected = false; }
void tud_msc_inquiry_cb(uint8_t lun, uint8_t vendor[8], uint8_t product[16], uint8_t rev[4]) {
    (void)lun; memcpy(vendor, "NES MIDI", 8); memcpy(product, "Synth web page  ", 16); memcpy(rev, "2.0 ", 4);
}
bool tud_msc_test_unit_ready_cb(uint8_t lun) {
    if (ejected) tud_msc_set_sense(lun, SCSI_SENSE_NOT_READY, 0x3A, 0x00);   // no medium
    return !ejected;
}
void tud_msc_capacity_cb(uint8_t lun, uint32_t *count, uint16_t *size) { (void)lun; *count = DRIVE_SECTORS; *size = 512; }
bool tud_msc_start_stop_cb(uint8_t lun, uint8_t power, bool start, bool load_eject) { (void)lun; (void)power; if (load_eject) ejected = !start; return true; }
bool tud_msc_is_writable_cb(uint8_t lun) { (void)lun; return false; }
int32_t tud_msc_read10_cb(uint8_t lun, uint32_t lba, uint32_t offset, void *buffer, uint32_t size) {
    (void)lun; if (lba >= DRIVE_SECTORS) return -1;
    uint32_t at = lba * 512 + offset, n = at >= DRIVE_USED ? 0 : size < DRIVE_USED - at ? size : DRIVE_USED - at;
    memcpy(buffer, drive_image + (n ? at : 0), n); memset((uint8_t *)buffer + n, 0, size - n);
    return (int32_t)size;
}
int32_t tud_msc_write10_cb(uint8_t lun, uint32_t lba, uint32_t offset, uint8_t *buffer, uint32_t size) {
    (void)lba; (void)offset; (void)buffer; (void)size; tud_msc_set_sense(lun, SCSI_SENSE_DATA_PROTECT, 0x27, 0x00); return -1;
}
int32_t tud_msc_scsi_cb(uint8_t lun, uint8_t const command[16], void *buffer, uint16_t size) {
    (void)command; (void)buffer; (void)size; tud_msc_set_sense(lun, SCSI_SENSE_ILLEGAL_REQUEST, 0x20, 0x00); return -1;
}
