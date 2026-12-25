"""The two USB versions of the board, written as changes to the base design.

VARIANT=pico-2 or usb-serial selects one (see build_variant.sh); without it the scripts build the base board.
Each version has its own KiCad project in hardware/<variant>/ and shares hardware/lib.
"""
import os
VARIANT = os.environ.get('VARIANT', '')
NAME = 'nes-midi' + ('-' + VARIANT if VARIANT else '')
TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(TOP, VARIANT) if VARIANT else TOP
if VARIANT not in ('', 'pico-2', 'usb-serial'): raise SystemExit('unknown VARIANT ' + VARIANT)
if VARIANT: os.makedirs(OUT + '/build', exist_ok=True)

# Adafruit 5335 pins, from the maker's board file: two rows of 8, 12.7 mm apart
CP2102N = {1: 'VBUS', 2: '3V3', 3: 'GND', 4: '~{RST}', 5: 'GPIO3', 6: 'GPIO2', 7: '~{SUSP}', 8: 'SUSP',
           9: 'CTS', 10: 'RTS', 11: 'RXD', 12: 'TXD', 13: 'DSR', 14: 'DTR', 15: 'DCD', 16: 'RI'}
# Pico header pin of each GPIO
GP = {**dict(zip(range(16), (1, 2, 4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 17, 19, 20))),
      **dict(zip(range(16, 23), (21, 22, 24, 25, 26, 27, 29))), 26: 31, 27: 32, 28: 34}

def symbols(box_symbol):
    I, O, B, X = 'input', 'output', 'bidirectional', 'passive'
    pico = box_symbol('Pico_2_Programmer', 'U', 'Raspberry Pi Pico 2 with headers, in two 1x20 sockets', 'nes-midi:RaspberryPi_Pico_Socket',
        'https://datasheets.raspberrypi.com/pico/pico-2-datasheet.pdf',
        [(GP[i], 'GP%d' % i, B) for i in range(15)] + [None, (30, 'RUN', X), (37, '3V3_EN', X), (36, '3V3', X), (35, 'ADC_VREF', X), (39, 'VSYS', X)],
        [(GP[i], 'GP%d' % i, B) for i in range(15, 23)] + [None] + [(GP[i], 'GP%d' % i, B) for i in (26, 27, 28)] + [None, (40, 'VBUS', X)]
        + [(p, 'AGND' if p == 33 else 'GND', X) for p in (3, 8, 13, 18, 23, 28, 33, 38)], [], [], 30.48)
    typ = {'TXD': O, 'RXD': I}
    ser = box_symbol('CP2102N_Friend', 'U', 'Adafruit CP2102N Friend 5335, USB-C to serial, in two 1x8 sockets', 'nes-midi:Adafruit_CP2102N_Friend',
        'https://learn.adafruit.com/adafruit-cp2102n-cp2104-friend-usb-to-serial-converter',
        [(n, CP2102N[n], X) for n in range(1, 9)], [(n, CP2102N[n], typ.get(CP2102N[n], X)) for n in range(9, 17)], [], [], 25.4)
    return [pico, ser]

def circuit(C, add, R, BLOCKS, NOTES):
    """Change the base circuit in place."""
    if not VARIANT: return
    for ref in ('J1', 'R1', 'R2'): del C[ref]            # the module brings its own USB connector
    C['F1'].update(value='MF-RHT070 0.7A hold', fp='Fuse:Fuse_Bourns_MF-RHT070')
    if VARIANT == 'pico-2':
        del C['JP2']                                      # only the Pico writes the flash
        nets = {GP[i]: 'A%d' % i for i in range(15)}
        nets.update({GP[15 + i]: 'D%d' % i for i in range(8)})
        nets.update({GP[26]: 'P_MIDI', GP[27]: 'P_WE', GP[28]: 'P_RST', 40: 'VBUS', 30: None, 37: None, 36: None, 35: None, 39: None})
        nets.update({p: 'GND' for p in (3, 8, 13, 18, 23, 28, 33, 38)})
        add('U14', 'nes-midi', 'Pico_2_Programmer', 'Waveshare RP2350-Plus-M (USB-C, Pico 2 pinout)', 'nes-midi:RaspberryPi_Pico_Socket', nets, [(1, 648.97, 91.44, 0)])
        # GP26-GP28 do not accept 5 V, so each only switches a transistor that pulls its line low
        for i, (q, r, gp, net) in enumerate((('Q1', 'R33', 'P_MIDI', 'MIDI_RX'), ('Q2', 'R34', 'P_WE', 'nFWE'), ('Q3', 'R35', 'P_RST', 'nRST'))):
            x = 609.6 + i * 36.83
            R(r, '4.7k', gp, gp + 'B', x, 160.02, 90)
            add(q, 'Transistor_BJT', 'Q_NPN_EBC', '2N3904', 'Package_TO_SOT_THT:TO-92_Inline', {1: 'GND', 2: gp + 'B', 3: net}, [(1, x + 16.51, 167.64, 0)])
        R('R32', '10k', 'A15', '+5V', 648.97, 184.15, 90)
        # pins 1 and 30 are unused on the 1 Mbit chip and address lines on its bigger versions, so ground lets all three work
        C['U2'].update(sym='SST39SF040', value='SST39SF010A, SF020A or SF040 (70 ns, DIP)'); C['U2']['nets'].update({'1': 'GND', '30': 'GND'})
        C['J3']['fp'] = 'nes-midi:SJ1-3523N_wide_slots'
        R('R38', '1k', 'nFWE', '+5V', 685.8, 184.15, 90)     # RN1 alone (10k) is slow: the write line needs a clean edge
        # line out: one signal, balanced by impedance, so mono (TS) and balanced (TRS) cables both work
        R('R36', '100 1%', 'OUT_L', 'LINE_T', 624.84, 226.06, 90)
        R('R37', '100 1%', 'GND', 'LINE_R', 624.84, 241.3, 90)
        add('J4', 'Connector_Audio', 'AudioJack3_Switch', 'NMJ6HFD2', 'Connector_Audio:Jack_6.35mm_Neutrik_NMJ6HFD2_Horizontal',
            {'T': 'LINE_T', 'R': 'LINE_R', 'S': 'GND', 'TN': None, 'RN': None, 'SN': None}, [(1, 673.1, 231.14, 180)])
        BLOCKS.append(('LINE OUT, 1/4 inch', 594.36, 205.74, 713.74, 264.16))
        NOTES.append((596.9, 261.62, 'Follows the volume knob. R37 matches R36, so balanced inputs cancel hum.'))
        BLOCKS.append(('PICO 2: USB PROGRAMMING, USB MIDI, POWER', 594.36, 45.72, 713.74, 195.58))
        NOTES.append((596.9, 193.04, 'While Q3 holds the CPU in reset its bus floats, R32 selects the flash, and the Pico writes it.'))
    else:
        nets = {n: None for n in range(1, 17)}
        nets.update({1: 'VBUS', 3: 'GND', 11: 'USB_RXD', 12: 'USB_TXD'})
        add('U14', 'nes-midi', 'CP2102N_Friend', 'Adafruit 5335 CP2102N Friend', 'nes-midi:Adafruit_CP2102N_Friend', nets, [(1, 648.97, 83.82, 0)])
        C['U10']['nets']['13'] = 'UART_TX'
        C['R6']['value'] = '2.2k'                         # lighter pull-up, so that D5 can pull the line low enough
        add('D5', 'Device', 'D_Schottky', 'BAT85', 'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal', {1: 'USB_TXD', 2: 'MIDI_RX'}, [(1, 629.92, 134.62, 0)])
        R('R32', '1k', 'UART_TX', 'USB_RXD', 678.18, 134.62, 90)
        BLOCKS.append(('USB SERIAL MODULE: UPDATES, SERIAL MIDI, POWER', 594.36, 45.72, 713.74, 195.58))
        NOTES.append((596.9, 193.04, 'D5 joins the module to the MIDI input. Fit JP2 for updates: the CPU writes its own flash.'))
PAPER = '"User" 726.44 420' if VARIANT else '"A2"'

def board(P, CEN, SILK, REFPOS, W, H):
    """Change the base placement in place."""
    if not VARIANT: return
    for ref in ('R1', 'R2'): del CEN[ref]
    del P['J1']
    SILK[:] = [t for t in SILK if t[0] != 'USB-C 5V' and not t[0].startswith('NES-MIDI')]
    if VARIANT == 'usb-serial': SILK.append(('NES-MIDI  rev C  USB SERIAL', 107, 6, 1.4))
    else:
        SILK[:] = [t for t in SILK if t[0] != 'AUDIO OUT']
        SILK.extend([('NES-MIDI rev D', 88.3, 4.5), ('LINE OUT', 106.68, 4.5), ('PHONES', 143, 18)])
    if VARIANT == 'usb-serial':
        SILK.append(('USB THIS END', 20, 3.5, 0.8))
        P['U14'] = (20 - 6.35, 3.68, 0)                   # module edge 1.4 mm past the board, connector 2.3 mm
        CEN.update({'F1': (37, 4, 0), 'C1': (37, 11, 0), 'C12': (20, 24.0, 0), 'D5': (39, 17, 0), 'R32': (39, 20.5, 0)})
    else:
        del CEN['JP2']
        P['U14'] = (21 - 8.89, 1.4, 0)
        P['U10'] = (89.5, 111, 0)                           # the UART makes room and moves next to the MIDI input
        # every rear connector ends 1.85 mm past the board edge, level with the outside of the rear panel
        P['SW1'] = (76, 1.5, 270)
        P['J3'] = (143, 4.95, 180)
        P['J4'] = (106.68 - 8.115, 24.05, 90)
        P['U2'] = (99.06, 34, 0)                            # the line out jack needs the space behind it
        CEN.update({'C3': (118.8, 74, 90), 'C4': (118.8, 31, 90), 'TP1': (92, 14, 0), 'R36': (122.5, 4, 0), 'R37': (122.5, 7.5, 0)})
        for i, r in enumerate(('R18', 'R15', 'R14', 'R19', 'R16', 'R17')): CEN[r] = (122.5 + 10.6 * (i // 3), 14.5 + 3.5 * (i % 3), 0)
        CEN.update({'F1': (40, 4, 0), 'C1': (40, 11, 0), 'X2': (63, 107.5, 0), 'R7': (49, 107.5, 0), 'C12': (104.5, 104, 90),
                    'Q1': (40, 22, 0), 'R33': (40, 17.5, 0), 'Q2': (40, 32, 0), 'R34': (40, 27.5, 0), 'Q3': (40, 42, 0), 'R35': (40, 37.5, 0), 'R32': (40, 47.5, 0), 'R38': (40, 51, 0)})
        REFPOS.update({'Q1': (-4.5, 0), 'Q2': (-4.5, 0), 'Q3': (-4.5, 0)})
BACK = (30, 108) if VARIANT == 'pico-2' else (80, 112)   # name on the back of the board
REV = 'D' if VARIANT == 'pico-2' else 'C'
WIDE = {'VBUS': 0.8} if VARIANT else {}

def footprints(path):
    """Socket for the Adafruit module. Origin at pin 1, the connector points to -y."""
    f = ['(footprint "Adafruit_CP2102N_Friend" (version 20241229) (generator "nes-midi") (layer "F.Cu")',
         '  (descr "Adafruit 5335 USB serial module on two 1x8 sockets 12.7 mm apart, from the Eagle board file") (attr through_hole)',
         '  (property "Reference" "REF**" (at 6.35 11 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '  (property "Value" "Adafruit_CP2102N_Friend" (at 6.35 13 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))']
    for n in range(1, 17):
        x, y = (0, (n - 1) * 2.54) if n < 9 else (12.7, (16 - n) * 2.54)
        f.append('  (pad "%d" thru_hole %s (at %g %g) (size 1.7 1.7) (drill 1) (layers "*.Cu" "*.Mask"))' % (n, 'rect' if n == 1 else 'circle', x, y))
    x0, x1, y0, y1 = -2.54, 15.24, -5.08, 22.86
    f.append('  (fp_rect (start %g %g) (end %g %g) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))' % (x0, y0, x1, y1))
    f.append('  (fp_rect (start 1.88 -5.97) (end 10.82 1.38) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))')
    for x in (0, 12.7):                                    # only the sockets touch the board, so low parts may sit between them
        for lay, w, m in (('F.SilkS', .12, 1.33), ('F.CrtYd', .05, 1.75)):
            f.append('  (fp_rect (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (fill no) (layer "%s"))' % (x - m, -m, x + m, 17.78 + m, w, lay))
        f.append('  (model "${KICAD10_3DMODEL_DIR}/Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x08_P2.54mm_Vertical.step" (offset (xyz %g 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))' % x)
    # KiCad's own Pico footprint without its antenna keep-out, which only the wireless Pico W needs
    import re
    from gen_schematic import block
    p = open('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Module.pretty/RaspberryPi_Pico_Common_THT.kicad_mod').read()
    while (m := re.search(r'\n\t\(zone\b', p)): p = p[:m.start()] + p[m.start() + 2 + len(block(p, m.start() + 2)):]
    p = p.replace('"RaspberryPi_Pico_Common_THT"', '"RaspberryPi_Pico_Socket"')
    # show it as it will be fitted: sockets on the board, Pico with headers 8.51 mm up
    parts = []
    while (m := re.search(r'\n\t\(model\b', p)): parts.append(block(p, m.start() + 2)); p = p[:m.start()] + p[m.start() + 2 + len(parts[-1]):]
    show = [re.sub(r'\(hide yes\)\s*', '', next(q for q in parts if n in q)) for n in ('Pico_PinSockets', 'Pico_H.step')]
    show[1] = re.sub(r'(-24\.13) 0\b', r'\1 8.51', show[1])
    p = p.rstrip()[:-1].rstrip() + ''.join('\n\t' + q for q in show) + '\n)\n'
    open(path + '/RaspberryPi_Pico_Socket.kicad_mod', 'w').write(p)
    # KiCad's headphone jack has 0.4 mm slots. The drawing asks for 0.8 x 1.5 mm, which every board maker can cut
    j = open('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Connector_Audio.pretty/Jack_3.5mm_CUI_SJ1-3523N_Horizontal.kicad_mod').read()
    for a, b, n in (('(size 1.2 2.2)', '(size 1.6 2.3)', 2), ('(size 2.2 1.2)', '(size 2.3 1.6)', 1), ('(drill oval 0.4 1.4)', '(drill oval 0.8 1.5)', 2),
                    ('(drill oval 1.4 0.4)', '(drill oval 1.5 0.8)', 1), ('"Jack_3.5mm_CUI_SJ1-3523N_Horizontal"', '"SJ1-3523N_wide_slots"', None)):
        assert j.count(a) == n or n is None and a in j, a
        j = j.replace(a, b, 1 if n is None else -1)
    open(path + '/SJ1-3523N_wide_slots.kicad_mod', 'w').write(j)
    open(path + '/Adafruit_CP2102N_Friend.kicad_mod', 'w').write('\n'.join(f) + '\n)\n')
