#!/usr/bin/env python3
"""Generates the nes-midi schematic, project symbol library and MIDI jack footprint.

CIRCUIT below is the single source of truth for connectivity. After generation,
check_netlist.py compares KiCad's own exported netlist against it.
"""
import json, math, os, re, uuid
HERE = os.path.dirname(os.path.abspath(__file__)); HW = os.path.dirname(HERE)
KISYM = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/'
NS = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')
_n = [0]
def uid(tag=None):
    _n[0] += 1
    return str(uuid.uuid5(NS, 'nes-midi/' + (tag or 'auto%d' % _n[0])))
ROOT = uid('root')

# ---------------------------------------------------------------- custom symbols
def box_symbol(name, ref, desc, fp, ds, left, right, top, bottom, w=25.4):
    """left/right: list of (num, name, type) or None for a gap; pin pitch 2.54."""
    rows = max(len(left), len(right)); h = (rows + 1) * 2.54
    h = math.ceil(h / 5.08) * 5.08; hw = w / 2
    o = ['\t(symbol "%s"\n\t\t(pin_names (offset 1.016))\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)' % name]
    for i, (k, v) in enumerate([('Reference', ref), ('Value', name), ('Footprint', fp), ('Datasheet', ds), ('Description', desc)]):
        hide = '' if i < 2 else ' (hide yes)'
        y = h / 2 + 1.27 if i == 0 else -h / 2 - 1.27
        o.append('\t\t(property "%s" "%s" (at %g %g 0) (effects (font (size 1.27 1.27)) (justify left)%s))' % (k, v, -hw, y, hide))
    o.append('\t\t(symbol "%s_0_1" (rectangle (start %g %g) (end %g %g) (stroke (width 0.254) (type default)) (fill (type background))))' % (name, -hw, h/2, hw, -h/2))
    o.append('\t\t(symbol "%s_1_1"' % name)
    def pin(num, nm, t, x, y, a):
        o.append('\t\t\t(pin %s line (at %g %g %d) (length 2.54) (name "%s" (effects (font (size 1.27 1.27)))) (number "%s" (effects (font (size 1.27 1.27)))))' % (t, x, y, a, nm, num))
    y0 = h / 2 - 2.54
    for i, p in enumerate(left):
        if p: pin(p[0], p[1], p[2], -hw - 2.54, y0 - i * 2.54, 0)
    for i, p in enumerate(right):
        if p: pin(p[0], p[1], p[2], hw + 2.54, y0 - i * 2.54, 180)
    for i, p in enumerate(top): pin(p[0], p[1], p[2], i * 2.54, h / 2 + 2.54, 270)
    for i, p in enumerate(bottom): pin(p[0], p[1], p[2], i * 2.54, -h / 2 - 2.54, 90)
    o.append('\t\t)\n\t)')
    return '\n'.join(o)

I, O, B, T, P, N = 'input', 'output', 'bidirectional', 'tri_state', 'power_in', 'no_connect'
ADDR = [(4 + i, 'A%d' % i, O) for i in range(16)]
CPUD = [(28 - i, 'D%d' % i, B) for i in range(8)]
SRA = [8, 7, 6, 5, 4, 3, 2, 1, 23, 22, 19]
SRD = [9, 10, 11, 13, 14, 15, 16, 17]
CUSTOM = [
 box_symbol('RP2A03', 'U', 'Ricoh NES CPU + APU, DIP-40 (salvaged)', 'Package_DIP:DIP-40_W15.24mm_Socket', 'https://www.nesdev.org/wiki/CPU_pinout',
   [(29,'CLK',I),None,(3,'~{RST}',I),(33,'~{NMI}',I),(32,'~{IRQ}',I),(30,'TST',I),None,(1,'AD1',O),(2,'AD2',O),None,(39,'OUT0',O),(38,'OUT1',O),(37,'OUT2',O),None,(36,'~{OE1}',O),(35,'~{OE2}',O)],
   ADDR + [None] + CPUD + [None, (34,'R/~{W}',O), (31,'M2',O)], [(40,'+5V',P)], [(20,'GND',P)]),
 box_symbol('NES_SRAM_2Kx8', 'U', 'NES 2K x 8 static RAM, 6116 pinout, DIP-24 600 mil (salvaged)', 'Package_DIP:DIP-24_W15.24mm_Socket', '',
   [(SRA[i], 'A%d' % i, I) for i in range(11)] + [None, (18,'~{CE}',I), (20,'~{OE}',I), (21,'~{WE}',I)],
   [(SRD[i], 'D%d' % i, B) for i in range(8)], [(24,'VCC',P)], [(12,'GND',P)], 20.32),
 box_symbol('TL16C550CFN', 'U', 'UART with 16-byte FIFOs, PLCC-44', 'Package_LCC:PLCC-44_THT-Socket', 'https://www.ti.com/lit/ds/symlink/tl16c550c.pdf',
   [(2 + i, 'D%d' % i, B) for i in range(8)] + [None,(31,'A0',I),(30,'A1',I),(29,'A2',I),None,(14,'CS0',I),(15,'CS1',I),(16,'~{CS2}',I),(24,'~{RD1}',I),(25,'RD2',I),(20,'~{WR1}',I),(21,'WR2',I),(28,'~{ADS}',I),(39,'MR',I),(33,'INTRPT',O)],
   [(18,'XIN',I),(19,'XOUT',O),(17,'~{BAUDOUT}',O),(10,'RCLK',I),None,(11,'SIN',I),(13,'SOUT',O),None,(40,'~{CTS}',I),(41,'~{DSR}',I),(42,'~{DCD}',I),(43,'~{RI}',I),(36,'~{RTS}',O),(37,'~{DTR}',O),(38,'~{OUT1}',O),(35,'~{OUT2}',O),(26,'DDIS',O),(27,'~{TXRDY}',O),(32,'~{RXRDY}',O),(1,'NC',N),(12,'NC',N),(23,'NC',N),(34,'NC',N)],
   [(44,'VCC',P)], [(22,'VSS',P)]),
 box_symbol('TPA6111A2D', 'U', '150 mW stereo headphone amplifier, SOIC-8', 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm', 'https://www.ti.com/lit/ds/symlink/tpa6111a2.pdf',
   [(2,'IN1-',I),(6,'IN2-',I),None,(3,'BYPASS','passive'),(5,'SHUTDOWN',I)], [(1,'VO1',O),(7,'VO2',O)], [(8,'VDD',P)], [(4,'GND',P)], 20.32),
]

# ---------------------------------------------------------------- library access
def block(text, start):
    d = 0; q = False; i = start
    while True:
        c = text[i]
        if q:
            if c == '\\': i += 1
            elif c == '"': q = False
        elif c == '"': q = True
        elif c == '(': d += 1
        elif c == ')':
            d -= 1
            if d == 0: return text[start:i + 1]
        i += 1
_libs = {}
def libtext(lib):
    if lib not in _libs:
        _libs[lib] = '\n'.join(CUSTOM) if lib == 'nes-midi' else open(KISYM + lib + '.kicad_sym', encoding='utf8').read()
    return _libs[lib]
def libsym(lib, name):
    t = libtext(lib); m = re.search(r'\(symbol "%s"' % re.escape(name), t)
    if not m: raise SystemExit('no symbol %s:%s' % (lib, name))
    b = block(t, m.start()); e = re.search(r'\(extends "([^"]+)"\)', b)
    if e:
        base = libsym(lib, e.group(1)).replace('(symbol "%s' % e.group(1), '(symbol "%s' % name)
        for k in ('Value', 'Footprint', 'Datasheet', 'Description'):
            v = re.search(r'\(property "%s" "((?:[^"\\]|\\.)*)"' % k, b)
            if v: base = re.sub(r'(\(property "%s" )"(?:[^"\\]|\\.)*"' % k, lambda m, v=v: m.group(1) + '"' + v.group(1) + '"', base, 1)
        return base
    return b
def pins(lib, name):
    b = libsym(lib, name); out = {}
    for m in re.finditer(r'\(symbol "%s_(\d+)_(\d+)"' % re.escape(name), b):
        u, style = int(m.group(1)), int(m.group(2)); s = block(b, m.start())
        if style > 1: continue
        for pm in re.finditer(r'\(pin (\w+) \w+', s):
            pb = block(s, pm.start())
            x, y, a = map(float, re.search(r'\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', pb).groups())
            out[re.search(r'\(number "([^"]*)"', pb).group(1)] = (u, x, y, a, pm.group(1))
    return out

# ---------------------------------------------------------------- the circuit
DIP = 'Package_DIP:DIP-%d_W%smm_Socket'
R_, Cc = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal', 'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm'
C = {}      # ref -> dict
def add(ref, lib, sym, value, fp, nets, units):
    C[ref] = dict(lib=lib, sym=sym, value=value, fp=fp, nets={str(k): v for k, v in nets.items()}, units=units)
def D(pinlist): return {p: 'D%d' % i for i, p in enumerate(pinlist)}
def A(pinlist): return {p: 'A%d' % i for i, p in enumerate(pinlist)}
def R(ref, val, a, b, x, y, rot=0, bare=()): add(ref, 'Device', 'R', val, R_, {1: a, 2: b}, [(1, x, y, rot)]); C[ref]['bare'] = set(bare)
def Cap(ref, val, a, b, x, y, rot=0, bare=(), pol=None): add(ref, 'Device', 'C_Polarized' if pol else 'C', val, pol or Cc, {1: a, 2: b}, [(1, x, y, rot)]); C[ref]['bare'] = set(bare)

# --- CPU
add('U1','nes-midi','RP2A03','RP2A03 (salvaged)',DIP%(40,'15.24'), {**A(range(4,20)), **D([28,27,26,25,24,23,22,21]), 29:'CPU_CLK',3:'nRST',33:'nNMI',32:'nIRQ',30:'GND',1:'AD1',2:'AD2',39:'OUT0',38:'OUT1',37:None,36:'nOE1',35:'nOE2',34:'RW',31:'M2',40:'+5V',20:'GND'}, [(1,76.2,96.52,0)])
# --- ROM / RAM
add('U2','Memory_Flash','SST39SF010','SST39SF010A-70-4C-PHE',DIP%(32,'15.24'), {**A([12,11,10,9,8,7,6,5,27,26,23,25,4,28,29]), 3:'GND',2:'GND',1:None,30:None,31:'nFWE',22:'nROM',24:'nRD',**D([13,14,15,17,18,19,20,21]),32:'+5V',16:'GND'}, [(1,157.48,96.52,0)])
for ref, cs, x in (('U3','nRAM1',218.44),('U4','nRAM2',274.32)):
    add(ref,'nes-midi','NES_SRAM_2Kx8','LH5116 / 2Kx8 SRAM (salvaged)',DIP%(24,'15.24'), {**A(SRA),**D(SRD),18:cs,20:'nRD',21:'nWR',24:'+5V',12:'GND'}, [(1,x,81.28,0)])
# --- decode: A15 picks ROM, A14/A13 pick RAM1, UART, RAM2
add('U5','74xx','74LS139','74LS139 (salvaged)',DIP%(16,'7.62'), {1:'GND',2:'+5V',3:'A15',4:None,5:'nLOW',6:None,7:'nROM',15:'nLOW',14:'A13',13:'A14',12:'nRAM1',11:'nUART',10:None,9:'nRAM2',16:'+5V',8:'GND'}, [(1,226.06,134.62,0),(2,274.32,134.62,0),(3,309.88,127,0)])
add('U9','74xx','74LS00','74HCT00',DIP%(14,'7.62'), {1:'M2',2:'RW',3:'nRD',4:'RW',5:'RW',6:'nRW',9:'M2',10:'nRW',8:'nWR',12:'UART_INT',13:'UART_INT',11:'nIRQ',14:'+5V',7:'GND'}, [(1,226.06,156.21,0),(2,226.06,173.99,0),(3,274.32,156.21,0),(4,274.32,173.99,0),(5,309.88,171.45,0)])
# --- UART and MIDI in
add('U10','nes-midi','TL16C550CFN','TL16C550CFN','Package_LCC:PLCC-44_THT-Socket', {**D(range(2,10)),31:'A0',30:'A1',29:'A2',14:'+5V',15:'+5V',16:'nUART',24:'nRD',25:'GND',20:'nWR',21:'GND',28:'GND',39:'RST',33:'UART_INT',18:'UART_CLK',19:None,17:'RCLK',10:'RCLK',11:'MIDI_RX',13:None,40:'+5V',41:'+5V',42:'+5V',43:'+5V',36:None,37:None,38:None,35:None,26:None,27:None,32:None,1:None,12:None,23:None,34:None,44:'+5V',22:'GND'}, [(1,391.16,93.98,0)])
add('X2','Oscillator','CXO_DIP8','8.000 MHz 5V','Oscillator:Oscillator_DIP-8',{1:None,4:'GND',5:'X2_OUT',8:'+5V'},[(1,353.06,147.32,0)])
R('R7','33','X2_OUT','UART_CLK',388.62,147.32,90)
add('J2','Connector','DIN-5_180degree','MIDI IN (SDS-50J)','nes-midi:CUI_SDS-50J',{1:None,2:None,3:None,4:'MIDI_4',5:'MIDI_5'},[(1,467.36,93.98,0)])
R('R5','220','MIDI_4','MIDI_A',492.76,81.28,90)
add('D1','Device','D','1N4148','Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal',{1:'MIDI_A',2:'MIDI_5'},[(1,508,96.52,90)])
add('U11','Isolator','H11L1','H11L1M',DIP%(6,'7.62'),{1:'MIDI_A',2:'MIDI_5',3:None,4:'MIDI_RX',5:'GND',6:'+5V'},[(1,541.02,93.98,0)])
R('R6','1k','+5V','MIDI_RX',566.42,81.28,0)
# --- clock
add('U8','74xx','74LS04','74HCU04 (salvaged)',DIP%(14,'7.62'), {1:'XTAL_IN',2:'XTAL_DRV',3:'XTAL_DRV',4:'XTAL_CLK',5:'GND',6:None,9:'GND',8:None,11:'GND',10:None,13:'GND',12:None,14:'+5V',7:'GND'}, [(1,76.2,214.63,0),(2,116.84,214.63,0),(3,167.64,214.63,0),(4,167.64,227.33,0),(5,167.64,240.03,0),(6,167.64,252.73,0),(7,200.66,232.41,0)])
R('R8','1M','XTAL_IN','XTAL_DRV',76.2,201.93,90)
R('R9','220','XTAL_DRV','XTAL_OUT',93.98,227.33,90)
add('Y1','Device','Crystal','21.47727 MHz (salvaged)','Crystal:Crystal_HC49-U_Vertical',{1:'XTAL_IN',2:'XTAL_OUT'},[(1,76.2,242.57,0)])
Cap('C20','22p','XTAL_IN','GND',55.88,252.73); Cap('C21','22p','XTAL_OUT','GND',104.14,252.73)
add('X1','Oscillator','CXO_DIP8','ALT CLOCK 20.000 MHz 5V (option)','Oscillator:Oscillator_DIP-8',{1:None,4:'GND',5:'X1_OUT',8:'+5V'},[(1,60.96,283.21,0)])
add('JP1','Connector','Conn_01x03_Pin','CLK SEL 1-2 crystal, 2-3 can','Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',{1:'XTAL_CLK',2:'CLK_SEL',3:'X1_OUT'},[(1,116.84,283.21,0)])
R('R10','33','CLK_SEL','CPU_CLK',160.02,283.21,90)
# --- reset
add('U13','Power_Supervisor','MCP120-xxxDxTO','MCP130-450DI/TO','Package_TO_SOT_THT:TO-92_Inline',{1:'nRST',2:'+5V',3:'GND'},[(1,63.5,327.66,0)])
add('SW4','Switch','SW_Push','RESET','Button_Switch_THT:SW_PUSH_6mm_H5mm',{1:'nRST',2:'GND'},[(1,106.68,327.66,0)])
# --- panel inputs and indicators
add('U6','74xx','74LS368','74HC368 / 74LS368 (salvaged)',DIP%(16,'7.62'), {1:'nOE1',15:'nOE2',2:'CH0',3:'D0',4:'CH1',5:'D1',6:'CH2',7:'D2',10:'CH3',9:'D3',12:'BTN_A',11:'D0',14:'BTN_B',13:'D1',16:'+5V',8:'GND'}, [(1,284.48,223.52,0)])
add('U7','74xx','74LS368','74HC368 / 74LS368 (salvaged)',DIP%(16,'7.62'), {1:'GND',15:'GND',2:'OUT0',3:'LED0',4:'OUT1',5:'LED1',6:'nRST',7:'RST',10:'GND',9:None,12:'GND',11:None,14:'GND',13:None,16:'+5V',8:'GND'}, [(1,284.48,284.48,0)])
add('SW1','Switch','SW_DIP_x04','MIDI CHANNEL','Button_Switch_THT:SW_DIP_SPSTx04_Piano_10.8x11.72mm_W7.62mm_P2.54mm',{1:'CH0',2:'CH1',3:'CH2',4:'CH3',5:'GND',6:'GND',7:'GND',8:'GND'},[(1,345.44,220.98,0)])
FB='Button_Switch_THT:SW_Tactile_SPST_Angled_PTS645Vx83-2LFS'
add('SW2','Switch','SW_Push','BUTTON A',FB,{1:'BTN_A',2:'GND'},[(1,345.44,241.3,0)])
add('SW3','Switch','SW_Push','BUTTON B',FB,{1:'BTN_B',2:'GND'},[(1,345.44,254,0)])
add('RN1','Device','R_Network08','10k x8','Resistor_THT:R_Array_SIP9',{1:'+5V',2:'CH0',3:'CH1',4:'CH2',5:'CH3',6:'BTN_A',7:'BTN_B',8:'nNMI',9:'nFWE'},[(1,360.68,284.48,0)])
add('JP2','Connector','Conn_01x02_Pin','FLASH WRITE ENABLE','Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',{1:'nWR',2:'nFWE'},[(1,345.44,307.34,0)])
LF='LED_THT:LED_D3.0mm_Horizontal_O1.27mm_Z2.0mm'
for i,(ref,rr,k,v) in enumerate((('D2','R11','LED0','MIDI (green)'),('D3','R12','LED1','STATUS (yellow)'),('D4','R13','GND','POWER (red)'))):
    y=330.2+i*12.7
    add(ref,'Device','LED',v,LF,{1:k,2:'LED%d_A'%(i)},[(1,284.48,y,0)])
    R(rr,'1k','LED%d_A'%i,'+5V',314.96,y,90)
for i,(ref,net,rail) in enumerate((('R14','M2','GND'),('R15','OUT0','GND'),('R16','OUT1','GND'),('R17','RW','+5V'),('R18','nOE1','+5V'),('R19','nOE2','+5V'))):
    R(ref,'10k',*((net,rail) if rail=='GND' else (rail,net)),60.96+i*17.78,358.14)
# --- power
add('J1','Connector','USB_C_Receptacle_PowerOnly_6P','USB-C 5V IN','Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal',{'A5':'CC1','B5':'CC2','A9':'VBUS','B9':'VBUS','A12':'GND','B12':'GND','SH':'GND'},[(1,414.02,226.06,0)])
R('R1','5.1k','CC1','GND',439.42,241.3); R('R2','5.1k','CC2','GND',449.58,241.3)
add('F1','Device','Polyfuse','MF-MSMF110-2 1.1A hold','Fuse:Fuse_1812_4532Metric_Pad1.30x3.40mm_HandSolder',{1:'VBUS',2:'+5V'},[(1,467.36,218.44,90)])
add('FB1','Device','FerriteBead','Ferrite bead, axial',R_,{1:'+5V',2:'+5VA'},[(1,546.1,218.44,90)])
E10='Capacitor_THT:CP_Radial_D6.3mm_P2.50mm'; E22='Capacitor_THT:CP_Radial_D8.0mm_P3.50mm'
Cap('C1','47u 16V','+5V','GND',497.84,220.98,0,(),E10)
Cap('C2','100u 16V','+5VA','GND',563.88,226.06,0,(),E10)
for i in range(12): Cap('C%d'%(3+i),'100n','+5V' if i<11 else '+5VA','GND',408.94+i*14.224//1.27*1.27,262.89)
# --- audio
ax, ay = 218.44+186.69, 322.58
ax = round(ax/1.27)*1.27
R('R3','100 1%','AD1','GND',ax+5.08,ay+3.81,0,(1,)); R('R4','100 1%','AD2','GND',ax+5.08,ay+24.13,0,(1,))
R('R20','2k 1%','AD1','MIX',ax+16.51,ay,90,(1,2)); R('R21','1.2k 1%','AD2','MIX',ax+16.51,ay+20.32,90,(1,2))
Cap('C15','10u 16V','MIX','POT_TOP',ax+31.75,ay+10.16,90,(1,2),E10)
add('RV1','Device','R_Potentiometer','10k log','Potentiometer_THT:Potentiometer_Alps_RK09K_Single_Horizontal',{1:'GND',2:'WIPER',3:'POT_TOP'},[(1,ax+40.64,ay+13.97,180)])
Cap('C16','1u','WIPER','INL_C',ax+58.42,ay+7.62,90,(1,2)); Cap('C17','1u','WIPER','INR_C',ax+58.42,ay+22.86,90,(1,2))
R('R22','10k','INL_C','IN1-',ax+71.12,ay+7.62,90,(1,)); R('R23','10k','INR_C','IN2-',ax+71.12,ay+22.86,90,(1,))
add('U12','nes-midi','TPA6111A2D','TPA6111A2DR','Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',{2:'IN1-',6:'IN2-',3:'BYP',5:'RST',1:'AMP_L',7:'AMP_R',8:'+5VA',4:'GND'},[(1,ax+111.76,ay+13.97,0)])
Cap('C18','1u','BYP','GND',ax+90.17,ay+38.1)
R('R24','100k','IN1-','AMP_L',ax+111.76,ay-11.43,90); Cap('C19','100p','IN1-','AMP_L',ax+111.76,ay-19.05,90)
R('R25','100k','IN2-','AMP_R',ax+111.76,ay+39.37,90); Cap('C22','100p','IN2-','AMP_R',ax+111.76,ay+46.99,90)
Cap('C23','220u 10V','AMP_L','OUT_L',ax+148.59,ay,90,(),E22); Cap('C24','220u 10V','AMP_R','OUT_R',ax+148.59,ay+15.24,90,(),E22)
R('R26','1k','OUT_L','GND',ax+139.7,ay+38.1); R('R27','1k','OUT_R','GND',ax+157.48,ay+38.1)
add('J3','Connector_Audio','AudioJack3','AUDIO OUT 3.5mm','Connector_Audio:Jack_3.5mm_CUI_SJ1-3523N_Horizontal',{'S':'GND','T':'OUT_L','R':'OUT_R'},[(1,ax+148.59,ay-20.32,0)])
for i,(n,net) in enumerate((('TP1','GND'),('TP2','M2'),('TP3','CPU_CLK'),('TP4','nRST'))):
    add(n,'Connector','TestPoint',net,'TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm',{1:net},[(1,170.18+i*12.7,327.66,0)])
for i in range(4): add('H%d'%(i+1),'Mechanical','MountingHole','M3','MountingHole:MountingHole_3.2mm_M3',{},[(1,170.18+i*12.7,353.06,0)])
WIRES = [  # explicit audio-chain wires, relative to (ax, ay)
 [(0,0),(12.7,0)],[(0,20.32),(12.7,20.32)],[(20.32,0),(25.4,0),(25.4,20.32),(20.32,20.32)],[(25.4,10.16),(27.94,10.16)],
 [(35.56,10.16),(40.64,10.16)],[(36.83,13.97),(35.56,13.97),(35.56,30.48),(50.8,30.48)],[(50.8,30.48),(50.8,7.62),(54.61,7.62)],[(50.8,22.86),(54.61,22.86)],
 [(62.23,7.62),(67.31,7.62)],[(62.23,22.86),(67.31,22.86)]]
WLABELS = [(0,0,'AD1',180),(0,20.32,'AD2',180),(25.4,1.27,'MIX',0),(35.56,10.16,'POT_TOP',0),(50.8,30.48,'WIPER',0),(64.77,7.62,'INL_C',90),(64.77,22.86,'INR_C',90)]
C['RV1']['bare'] = {2, 3}
BLOCKS = [('CPU + APU (salvaged RP2A03)',35.56,45.72,116.84,152.4),('PROGRAM FLASH, WORK RAM, ADDRESS DECODE',119.38,45.72,332.74,190.5),
 ('MIDI RECEIVER: 8 MHz / 16 / 16 = 31250 baud',335.28,45.72,580.39,170.18),('CPU CLOCK (JP1: 1-2 NES crystal, 2-3 oscillator can)',35.56,196.85,213.36,303.53),
 ('RESET, IDLE LEVELS, TEST POINTS',35.56,309.88,228.6,396.24),('PANEL: CHANNEL SWITCH, BUTTONS, LEDS',236.22,200.66,388.62,396.24),
 ('POWER',393.7,200.66,580.39,284.48),('AUDIO: 2A03 DAC LOADS, MIX, VOLUME, 3.5 mm OUT',393.7,289.56,580.39,374.65)]
NOTES = [(121.92,187.96,'$0000 RAM1 | $2000 UART | $4000 CPU internal (APU, $4016 channel switch, $4017 buttons) | $6000 RAM2 | $8000-$FFFF flash'),
 (396.24,373.38,'R3/R4 load the 2A03 current-mode DACs. R20/R21 set the pulse : triangle/noise/DPCM balance.')]

# ---------------------------------------------------------------- emit
g = lambda v: ('%.4f' % v).rstrip('0').rstrip('.')
def xf(x, y, rot, px, py):
    r = math.radians(rot); c, s = round(math.cos(r)), round(math.sin(r))
    return x + px * c - py * s, y - (px * s + py * c)
PWR = {'GND', '+5V', '+5VA', 'VBUS'}
POWERSYM = {'GND', '+5V', '+5VA', 'VBUS'}
FLAGS = [('GND',474.98,238.76),('+5V',490.22,238.76),('+5VA',505.46,238.76),('VBUS',520.7,238.76)]
def main():
    segs, labels, ncs, pts, body, used = [], [], [], [], [], {}
    pwrn = [0]
    def inst(lib, sym, ref, value, fp, x, y, rot, unit, pinnums, hide_ref=False, fields=None):
        used[(lib, sym)] = 1
        o = ['\t(symbol (lib_id "%s:%s") (at %s %s %d) (unit %d) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp no) (uuid "%s")' % (lib, sym, g(x), g(y), rot, unit, 'no' if ref[0] == '#' or ref[:2] in ('TP',) or ref[0] == 'H' else 'yes', uid('%s.%d' % (ref, unit)))]
        fx = fields or (x + 2.54, y - 1.27, x + 2.54, y + 1.27, 'left')
        prot = rot if rot in (90, 270) else 0
        for k, v, vx, vy, hide in (('Reference', ref, fx[0], fx[1], hide_ref), ('Value', value, fx[2], fx[3], False), ('Footprint', fp, x, y, True)):
            o.append('\t\t(property "%s" "%s" (at %s %s %d) (effects (font (size 1.27 1.27))%s%s))' % (k, v, g(vx), g(vy), prot, '' if fx[4] == 'c' else ' (justify left)', ' (hide yes)' if hide else ''))
        for p in pinnums: o.append('\t\t(pin "%s" (uuid "%s"))' % (p, uid('%s.%d.%s' % (ref, unit, p))))
        o.append('\t\t(instances (project "nes-midi" (path "/%s" (reference "%s") (unit %d))))\n\t)' % (ROOT, ref, unit))
        body.append('\n'.join(o))
    def power(net, x, y, d):
        pwrn[0] += 1
        rot = {'GND': {(0, 1): 0, (-1, 0): 270, (1, 0): 90, (0, -1): 180}}.get(net, {(0, -1): 0, (-1, 0): 90, (1, 0): 270, (0, 1): 180})[d]
        off = 5.08 if d[0] else 3.81
        # values of sideways power symbols are drawn horizontally beyond the glyph
        n = '#PWR%03d' % pwrn[0]
        used[('power', net)] = 1
        tx, ty = x + d[0] * (3.2 + len(net) * 0.5), y + d[1] * off
        j = ''
        body.append('\t(symbol (lib_id "power:%s") (at %s %s %d) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "%s")\n\t\t(property "Reference" "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (hide yes)))\n\t\t(property "Value" "%s" (at %s %s %d) (effects (font (size 1 1))%s))\n\t\t(pin "1" (uuid "%s"))\n\t\t(instances (project "nes-midi" (path "/%s" (reference "%s") (unit 1))))\n\t)' % (net, g(x), g(y), rot, uid(n), n, g(x), g(y), net, g(tx), g(ty), rot if rot in (90, 270) else 0, j if rot not in (90,270) else j, uid(n + 'p'), ROOT, n))
    for ref, c in C.items():
        ps = pins(c['lib'], c['sym'])
        miss = set(ps) - set(c['nets'])
        if c['sym'] != 'MountingHole' and miss: raise SystemExit('%s: pins with no net decision %s' % (ref, miss))
        extra = set(c['nets']) - set(ps)
        if extra: raise SystemExit('%s: unknown pins %s' % (ref, extra))
        for unit, x, y, rot in c['units']:
            x, y = round(x / 1.27) * 1.27, round(y / 1.27) * 1.27
            mine = {n: p for n, p in ps.items() if p[0] in (0, unit)}
            xs = [p[1] for p in mine.values()] or [0]; ys = [p[2] for p in mine.values()] or [0]
            if c['sym'] in ('R', 'C', 'C_Polarized', 'Polyfuse', 'FerriteBead'):
                f = (x + 2.54, y - 1.27, x + 2.54, y + 1.27, 'left') if rot in (0, 180) else (x, y - 4.2, x, y - 2.3, 'c')
                if rot in (90, 270):  # text angle is relative to the symbol: 90 -> horizontal
                    pass
            elif c['sym'] in ('LED', 'SW_Push', 'Crystal'): f = (x, y - 5.6, x, y - 3.7, 'c')
            elif c['sym'] == 'D': f = (x + 6, y - 1.27, x + 6, y + 1.27, 'c')
            elif c['sym'] == 'R_Potentiometer': f = (x + 6.5, y - 1.27, x + 6.5, y + 1.27, 'c')
            elif c['sym'] in ('AudioJack3', 'SW_DIP_x04', 'Conn_01x02_Pin', 'Conn_01x03_Pin'): f = (x, y - 11.5, x, y - 9.5, 'c')
            elif c['sym'] in ('TestPoint', 'MountingHole'): f = (x, y - 7.1, x, y - 5.2, 'c')
            elif c['lib'] == '74xx' and max(ys) < 6 and len(mine) < 5: f = (x, y - 7, x, y - 5.1, 'c')
            else:
                hh = max(max(ys), -min(ys)); f = (x + 2.54, y - hh - 2.6, x + 2.54, y - hh - 0.6, 'left')
            inst(c['lib'], c['sym'], ref, c['value'], c['fp'], x, y, rot, unit, mine, fields=f)
            for num, (u, px, py, a, t) in mine.items():
                X, Y = xf(x, y, rot, px, py); ang = math.radians(a + rot + 180)
                d = (round(math.cos(ang)), -round(math.sin(ang))); net = c['nets'][num]; pts.append((X, Y))
                if net is None:
                    ncs.append((X, Y)); continue
                if int(num) in c.get('bare', ()) if num.isdigit() else False: continue
                L = 10.16 if net in POWERSYM and d[0] and c['lib'] == 'nes-midi' else 2.54
                X2, Y2 = X + d[0] * L, Y + d[1] * L
                if (X, Y, X2, Y2) not in segs: segs.append((X, Y, X2, Y2))
                key = (net, round(X2, 2), round(Y2, 2))
                if key in used: continue
                used[key] = 1
                if net in POWERSYM: power(net, X2, Y2, d)
                else: labels.append((net, X2, Y2, d))
    for w in WIRES:
        for (x1, y1), (x2, y2) in zip(w, w[1:]): segs.append((ax + x1, ay + y1, ax + x2, ay + y2))
    for x, y, n, a in WLABELS: labels.append((n, ax + x, ay + y, {0: (1, 0), 180: (-1, 0), 90: (0, -1)}[a]))
    for i, (net, x, y) in enumerate(FLAGS):
        x, y = round(x/1.27)*1.27, round(y/1.27)*1.27
        inst('power', 'PWR_FLAG', '#FLG%02d' % (i + 1), 'PWR_FLAG', '', x, y, 0, 1, ['1'], True, (x, y - 3.8, x, y - 3.8, 'c'))
        segs.append((x, y, x, y + 2.54)); power(net, x, y + 2.54, (0, 1)) if net == 'GND' else power(net, x, y + 2.54, (0, 1))
        pts.append((x, y))
    k = lambda x, y: (round(x, 2), round(y, 2))
    cnt = {}
    for s in segs:
        for p in (k(*s[:2]), k(*s[2:])): cnt[p] = cnt.get(p, 0) + 1
    for p in pts: cnt[k(*p)] = cnt.get(k(*p), 0) + 1
    for p in list(cnt):
        for s in segs:
            a, b = k(*s[:2]), k(*s[2:])
            if p in (a, b): continue
            if min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]): cnt[p] += 2
    out = ['(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n\t(generator_version "9.0")\n\t(uuid "%s")\n\t(paper "A2")' % ROOT,
      '\t(title_block (title "NES CPU MIDI Synthesizer") (rev "A") (company "nes-midi") (comment 1 "MIDI in, RP2A03 sound, 3.5 mm audio out") (comment 2 "Generated by hardware/scripts/gen_schematic.py"))', '\t(lib_symbols']
    body2 = []
    for key in [k_ for k_ in used if len(k_) == 2]:
        lib, sym = key; b = libsym(lib, sym).replace('(symbol "%s"' % sym, '(symbol "%s:%s"' % (lib, sym), 1); body2.append('\t\t' + b)
    out += body2 + ['\t)']
    for p, n in cnt.items():
        if n >= 3: out.append('\t(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid "%s"))' % (g(p[0]), g(p[1]), uid()))
    for x, y in ncs: out.append('\t(no_connect (at %s %s) (uuid "%s"))' % (g(x), g(y), uid()))
    for s in segs: out.append('\t(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))' % (*map(g, s), uid()))
    for n, x, y, d in labels:
        a, j = {(1, 0): (0, 'left'), (-1, 0): (180, 'right'), (0, -1): (90, 'left'), (0, 1): (270, 'right')}[d]
        out.append('\t(label "%s" (at %s %s %d) (effects (font (size 1.27 1.27)) (justify %s bottom)) (uuid "%s"))' % (n, g(x), g(y), a, j, uid()))
    for t, x1, y1, x2, y2 in BLOCKS:
        out.append('\t(rectangle (start %s %s) (end %s %s) (stroke (width 0.2) (type dash)) (fill (type none)) (uuid "%s"))' % (g(x1), g(y1), g(x2), g(y2), uid()))
        out.append('\t(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size 2.2 2.2) (bold yes)) (justify left bottom)) (uuid "%s"))' % (t, g(x1 + 1), g(y1 - 1), uid()))
    for x, y, t in NOTES: out.append('\t(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size 1.5 1.5)) (justify left bottom)) (uuid "%s"))' % (t, g(x), g(y), uid()))
    out += body + ['\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)']
    open(HW + '/nes-midi.kicad_sch', 'w').write('\n'.join(out) + '\n')
    open(HW + '/lib/nes-midi.kicad_sym', 'w').write('(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "kicad_symbol_editor")\n\t(generator_version "9.0")\n%s\n)\n' % '\n'.join(CUSTOM))
    open(HW + '/sym-lib-table', 'w').write('(sym_lib_table\n  (version 7)\n  (lib (name "nes-midi")(type "KiCad")(uri "${KIPRJMOD}/lib/nes-midi.kicad_sym")(options "")(descr "Project symbols"))\n)\n')
    open(HW + '/fp-lib-table', 'w').write('(fp_lib_table\n  (version 7)\n  (lib (name "nes-midi")(type "KiCad")(uri "${KIPRJMOD}/lib/nes-midi.pretty")(options "")(descr "Project footprints"))\n)\n')
    json.dump({r: {'fp': c['fp'], 'value': c['value'], 'nets': c['nets']} for r, c in C.items()}, open(HW + '/scripts/circuit.json', 'w'), indent=1)
    pro = HW + '/nes-midi.kicad_pro'
    if not os.path.exists(pro):
        json.dump({'meta': {'filename': 'nes-midi.kicad_pro', 'version': 3}, 'board': {'design_settings': {'rules': {'min_clearance': 0.15, 'min_track_width': 0.2, 'min_via_diameter': 0.6, 'min_through_hole_diameter': 0.3, 'min_copper_edge_clearance': 0.3, 'min_resolved_spokes': 1}, 'rule_severities': {'silk_edge_clearance': 'ignore'}}},
          'net_settings': {'meta': {'version': 4}, 'classes': [{'name': 'Default', 'clearance': 0.2, 'track_width': 0.25, 'via_diameter': 0.7, 'via_drill': 0.35, 'priority': 2147483647},
             {'name': 'Power', 'clearance': 0.2, 'track_width': 0.8, 'via_diameter': 0.9, 'via_drill': 0.45, 'priority': 0}],
           'netclass_patterns': [{'netclass': 'Power', 'pattern': n} for n in ('VBUS', '+5V', '+5VA')]}}, open(pro, 'w'), indent=2)
    # MIDI jack footprint, CUI SDS-J datasheet p.3 (top view, panel side towards +y here)
    f = ['(footprint "CUI_SDS-50J" (version 20241229) (generator "nes-midi") (layer "F.Cu")\n  (descr "5-pin DIN 180deg right-angle jack, CUI/Same Sky SDS-50J, from datasheet 10/08/2019 p.3") (attr through_hole)',
      '  (property "Reference" "REF**" (at 0 -14.5 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))','  (property "Value" "CUI_SDS-50J" (at 0 4.5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))']
    for n, x, y in (('1', 7.5, -10), ('2', 0, -10), ('3', -7.5, -10), ('4', 5, -12.5), ('5', -5, -12.5), ('', 2.5, 0), ('', -2.5, 0)):
        f.append('  (pad "%s" thru_hole circle (at %g %g) (size 2 2) (drill 1.3) (layers "*.Cu" "*.Mask"))' % (n, x, y))
    for x in (-7.5, 7.5): f.append('  (pad "" np_thru_hole circle (at %g -5) (size 2.4 2.4) (drill 2.4) (layers "*.Cu" "*.Mask"))' % x)
    for lay, w, (x1, y1, x2, y2) in (('F.Fab', .1, (-10, -13.3, 10, 2.5)), ('F.CrtYd', .05, (-10.25, -14.05, 10.25, 2.75))):
        f.append('  (fp_rect (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (fill no) (layer "%s"))' % (x1, y1, x2, y2, w, lay))
    for a in ((-10.12, -13.8, 10.12, -13.8), (-10.12, -13.8, -10.12, .5), (10.12, -13.8, 10.12, .5)):
        f.append('  (fp_line (start %g %g) (end %g %g) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))' % a)
    open(HW + '/lib/nes-midi.pretty/CUI_SDS-50J.kicad_mod', 'w').write('\n'.join(f) + '\n)\n')
if __name__ == '__main__': main()
