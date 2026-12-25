"""Store the check sum that the program compares at power-up. usage: add_sum.py nes-midi.bin
Same arithmetic as main.s: over the used 256-byte pages, without the two bytes that hold the sum."""
import sys
rom = bytearray(open(sys.argv[1], 'rb').read()); assert len(rom) == 32768
pages = -(-len(rom[:-6].rstrip(b'\xff')) // 256); a = b = 0
for v in rom[2:pages * 256]:
    a += v; carry, a = a >> 8, a & 255
    b = (b + a + carry) & 255
rom[:2] = bytes((a, b)); open(sys.argv[1], 'wb').write(rom)
print('%d pages used, sum %02X %02X' % (pages, a, b))
