#!/usr/bin/env python3
"""Builds nes-midi.kicad_pcb: placement, routing (router.cpp), planes, silkscreen.

Run with KiCad's bundled python (see build_board.sh). `place` as argument stops before routing.
"""
import hashlib, json, math, os, re, subprocess, sys, xml.etree.ElementTree as ET
import pcbnew
from pcbnew import VECTOR2I, FromMM, ToMM
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import variants
HW, LIB, NAME = variants.OUT, variants.TOP + '/lib', variants.NAME
FPS = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'
W, H, OX, OY = 160.02, 135.89, 50.8, 50.8      # board size and origin on the page
JX = 143  # audio jack, rear edge; its footprint carries the notched part of the board edge
# ref: (x, y, rot) of pad 1 / footprint origin in board coordinates; 'c' = centre of courtyard
P = {
 # rear edge (y = 0): USB, channel switch, audio jack
 'J1': (22.914, 6.1, 180), 'SW1': (76, 2.4, 270), 'J3': (JX, 4.5, 180),
 # front edge (y = H), laid out like an NES: power LED, two buttons and volume on the left, MIDI port on the right.
 # The buttons sit back from the edge to leave room for the printed caps.
 'D4': (10.23, H - 4.0, 0), 'SW2': (25.75, H - 7.2, 180), 'SW3': (45.75, H - 7.2, 180), 'RV1': (63.5, H - 3.9, 90),
 'D2': (119.23, H - 4.0, 0), 'J2': (133.5, H - 2.0, 0), 'D3': (145.23, H - 4.0, 0),
 # bus chips
 'U10': (28, 32, 0), 'U4': (50.8, 28, 0), 'U3': (74.93, 28, 0), 'U2': (99.06, 28, 0), 'U1': (138.43, 74, 180),
 # logic
 'U6': (7, 80, 0), 'U7': (22, 80, 0), 'U5': (37, 80, 0), 'U9': (52, 80, 0), 'U8': (67, 80, 0),
}
CEN = {
 'X2': (20, 63, 0), 'R7': (32, 60, 0), 'RN1': (22, 72.5, 0), 'U13': (43, 61, 0), 'SW4': (40, 69.5, 0),
 'F1': (33, 4, 0), 'R1': (9.9, 8, 90), 'R2': (13.0, 8, 90), 'C1': (33, 11, 0),
 'R5': (119, 112.5, 0), 'D1': (119, 108.5, 0), 'U11': (133, 110.5, 90), 'R6': (146, 112.5, 0),
 'Y1': (85, 88, 90), 'R8': (85, 80, 0), 'C20': (90.5, 85.5, 90), 'C21': (90.5, 92.8, 90), 'R9': (81.5, 96, 0), 'X1': (98.5, 85, 0), 'JP1': (98, 95.5, 90), 'R10': (108, 81, 90),
 'JP2': (106, 72, 0),
 'R11': (113, 124, 90), 'R12': (154.5, 118, 90), 'R13': (11.5, 121, 0),
 'R14': (118, 18, 0), 'R17': (130, 18, 0), 'R15': (118, 14.5, 0), 'R16': (130, 14.5, 0), 'R18': (118, 11, 0), 'R19': (130, 11, 0),
 # decoupling, next to supply pins
 'C3': (117, 74, 90), 'C4': (110, 24, 0), 'C5': (86, 24, 0), 'C6': (62, 24, 0), 'C7': (46, 76, 0), 'C8': (16, 76, 0), 'C9': (31, 76, 0),
 'C10': (76, 76, 0), 'C11': (61, 76, 0), 'C12': (28, 24.3, 0), 'C13': (146, 108, 0),
 # audio
 'R3': (145, 69.5, 90), 'R4': (149, 69.5, 90), 'R20': (128, 79.3, 0), 'R21': (128, 82.6, 0), 'C15': (116.6, 82.5, 0),
 'C16': (111, 90.5, 90), 'C17': (115, 90.5, 90), 'R22': (122.5, 89.6, 0), 'R23': (122.5, 93, 0), 'U12': (136, 92.5, 90),
 'R24': (125, 86.1, 0), 'C19': (146, 87.3, 0), 'R25': (122.5, 96.4, 0), 'C22': (147, 91, 0), 'C18': (125, 102.3, 0),
 'R28': (134.8, 100, 0), 'R29': (134.8, 103.2, 0), 'R30': (146.2, 100.4, 0), 'R31': (146.2, 103.6, 0),
 'FB1': (152, 58, 90), 'C2': (152, 48, 0), 'C14': (147, 95, 0),
 'C23': (143, 80.5, 0), 'C24': (153, 80.5, 0), 'R26': (153, 95, 90), 'R27': (156.5, 95, 90),
 'TP1': (100, 14, 0), 'TP2': (146, 30, 0), 'TP3': (112, 98.5, 0), 'TP4': (46.5, 70, 0),
 'H1': (4.5, 4.5, 0), 'H2': (W - 4.5, 4.5, 0), 'H3': (4.5, H - 4.5, 0), 'H4': (W - 4.5, H - 4.5, 0),
}
REFPOS = {  # reference text offset from the courtyard centre, where the centre is occupied
 'C1': (5, 0), 'C2': (0, -4.4), 'C15': (-5, 0), 'C18': (-5, 0), 'C23': (-5.6, 3), 'C24': (0, 5.2), 'JP1': (0, 2.8), 'JP2': (-3.2, 0), 'RN1': (-13.6, 0), 'U13': (0, 3.6),
 'TP1': (0, 2.4), 'TP2': (0, 2.4), 'TP3': (0, 2.4), 'TP4': (0, 2.4), 'J3': (0, 2.2), 'RV1': (0, -5.6), 'SW2': (0, -5.6), 'SW3': (0, -5.6)}
WIDE = {'VBUS': 0.5, '+5VA': 0.5, **variants.WIDE}
PLANE = {'GND': 0.4, '+5V': 0.4}
mm = lambda x, y: VECTOR2I(FromMM(x + OX), FromMM(y + OY))
snap = lambda v: round(v / 0.254) * 0.254

def main():
    path = HW + '/' + NAME + '.kicad_pcb'
    if os.path.exists(path): os.remove(path)
    b = pcbnew.NewBoard(path); b.SetCopperLayerCount(4)
    b.SetLayerName(pcbnew.In1_Cu, 'GND.Cu'); b.SetLayerName(pcbnew.In2_Cu, 'PWR.Cu')
    b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER); b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    ds = b.GetDesignSettings(); ds.SetBoardThickness(FromMM(1.6)); ds.m_TrackMinWidth = FromMM(0.2); ds.m_MinClearance = FromMM(0.15)
    ds.SetAuxOrigin(mm(0, H)); tb = b.GetTitleBlock(); tb.SetTitle('NES CPU MIDI Synthesizer'); tb.SetRevision(variants.REV)
    root = ET.parse(HW + '/build/net.xml').getroot(); nets, padnet = {}, {}
    for n in root.find('nets'):
        ni = pcbnew.NETINFO_ITEM(b, n.get('name')); b.Add(ni); nets[n.get('name')] = ni
        for x in n: padnet[(x.get('ref'), x.get('pin'))] = ni
    comps = {c.get('ref'): c for c in root.find('components')}
    fps = {}
    for ref, c in comps.items():
        lib, name = c.find('footprint').text.split(':')
        f = pcbnew.FootprintLoad(LIB + '/nes-midi.pretty' if lib == 'nes-midi' else FPS + lib + '.pretty', name)
        if f is None: raise SystemExit('footprint missing: %s %s:%s' % (ref, lib, name))
        f.SetFPID(pcbnew.LIB_ID(lib, name)); f.SetReference(ref); f.SetExcludedFromBOM(ref[0] == 'H' or ref[:2] == 'TP'); f.SetValue(c.find('value').text)
        f.SetPath(pcbnew.KIID_PATH('/' + c.find('tstamps').text.split()[0])); b.Add(f)
        for p in f.Pads():
            if (ref, p.GetNumber()) in padnet: p.SetNet(padnet[(ref, p.GetNumber())])
        if ref in P:
            x, y, r = P[ref]; f.SetPosition(mm(x, y)); f.SetOrientationDegrees(r)
        else:
            x, y, r = CEN[ref]; f.SetPosition(mm(0, 0)); f.SetOrientationDegrees(r)
            bb = f.GetCourtyard(pcbnew.F_CrtYd).BBox(); cc = bb.GetCenter()
            f.SetPosition(mm(snap(x - (ToMM(cc.x) - OX)), snap(y - (ToMM(cc.y) - OY))))
        f.Value().SetVisible(False); t = f.Reference(); cb = f.GetCourtyard(pcbnew.F_CrtYd).BBox(); t.SetPosition(cb.GetCenter()); t.SetTextAngleDegrees(90 if cb.GetHeight() > cb.GetWidth() * 1.2 else 0); t.SetTextSize(VECTOR2I(FromMM(0.9), FromMM(0.9))); t.SetTextThickness(FromMM(0.15)); fps[ref] = f
        if ref[0] == 'H': t.SetVisible(False)
        if ref in REFPOS:
            c0 = cb.GetCenter(); t.SetTextAngleDegrees(0); t.SetPosition(VECTOR2I(c0.x + FromMM(REFPOS[ref][0]), c0.y + FromMM(REFPOS[ref][1])))
    missing = set(comps) ^ (set(P) | set(CEN))
    if missing: raise SystemExit('placement mismatch %s' % missing)
    # outline with 3 mm corners
    R = 3; JY = P['J3'][1] - 4.5                          # the jack's own notch starts this far inside the edge
    def edge(s):
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1)); b.Add(s)
    for x1, y1, x2, y2 in ((R, 0, JX - 6.5, 0), (JX + 6.5, 0, W - R, 0), *(((JX - 6.5, 0, JX - 6.5, JY), (JX + 6.5, 0, JX + 6.5, JY)) if JY > 1e-6 else ()), (W, R, W, H - R), (W - R, H, R, H), (0, H - R, 0, R)):
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT); s.SetStart(mm(x1, y1)); s.SetEnd(mm(x2, y2)); edge(s)
    q = R * (1 - math.sqrt(.5))
    for a, m, e in (((0, R), (q, q), (R, 0)), ((W - R, 0), (W - q, q), (W, R)), ((W, H - R), (W - q, H - q), (W - R, H)), ((R, H), (q, H - q), (0, H - R))):
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_ARC); s.SetArcGeometry(mm(*a), mm(*m), mm(*e)); edge(s)
    def text(t, x, y, size=1.0, rot=0, layer=pcbnew.F_SilkS):
        o = pcbnew.PCB_TEXT(b); o.SetText(t); o.SetPosition(mm(x, y)); o.SetLayer(layer); o.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
        o.SetTextThickness(FromMM(max(0.15, size * .15))); o.SetTextAngleDegrees(rot); b.Add(o)
        if layer == pcbnew.B_SilkS: o.SetMirrored(True)
    for a in SILK: text(*a)
    text('NES-MIDI rev ' + variants.REV, *variants.BACK, 2, 0, pcbnew.B_SilkS)
    b.BuildListOfNets()
    if 'place' not in sys.argv: route(b, nets)
    for layer, net in ((pcbnew.In1_Cu, 'GND'), (pcbnew.In2_Cu, '+5V'), (pcbnew.F_Cu, 'GND'), (pcbnew.B_Cu, 'GND')):
        z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(nets[net]); o = z.Outline(); o.NewOutline()
        for x, y in ((.5, .5), (W - .5, .5), (W - .5, H - .5), (.5, H - .5)): o.Append(mm(x, y))
        z.SetLocalClearance(FromMM(0.25)); z.SetMinThickness(FromMM(0.25)); z.SetThermalReliefGap(FromMM(0.3)); z.SetThermalReliefSpokeWidth(FromMM(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); b.Add(z)
    pcbnew.SaveBoard(path, b); print('saved', path)

def route(b, nets):
    names = [n for n in nets if not n.startswith('unconnected-')]; idx = {n: i + 1 for i, n in enumerate(names)}; rows = []
    for f in b.GetFootprints():
        for p in f.Pads():
            q = p.GetPosition(); s = p.GetSize(); x, y = ToMM(q.x) - OX, ToMM(q.y) - OY; hole = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            lay = 3 if hole or p.GetDrillSize().x else (1 if p.IsOnLayer(pcbnew.F_Cu) else 2)
            hx, hy = ToMM(s.x) / 2, ToMM(s.y) / 2; sh = p.GetShape()
            r = min(hx, hy) if sh in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL) else 0
            if hole: hx, hy, r = hx + .1, hy + .1, r + .1
            rows.append('%d %d %.4f %.4f %.4f %.4f %.6f %.4f %d' % (idx.get(p.GetNetname(), 0), lay, x, y, hx, hy, math.radians(p.GetOrientationDegrees()), r, hole))
    inp, out, exe = (HW + '/build/' + n for n in ('route.in', 'route.out', 'router'))
    with open(inp, 'w') as f:
        f.write('%f %f %d %d\n' % (W, H, len(names), len(rows)))
        for n in names: f.write('%s %f %d\n' % (n, WIDE.get(n, PLANE.get(n, 0.25)), n in PLANE))
        f.write('\n'.join(rows) + '\n')
    # routing takes about a minute, so reuse the last result when neither input nor router changed
    key = hashlib.sha256(open(inp, 'rb').read() + open(HERE + '/router.cpp', 'rb').read()).hexdigest()
    keyfile = out + '.key'
    if not (os.path.exists(out) and os.path.exists(keyfile) and open(keyfile).read() == key):
        subprocess.check_call(['clang++', '-O2', '-std=c++20', HERE + '/router.cpp', '-o', exe])
        rc = subprocess.call([exe, inp, out])
        if rc: raise SystemExit('router left conflicts or unrouted nets')
        open(keyfile, 'w').write(key)
    layer = {0: pcbnew.F_Cu, 1: pcbnew.B_Cu}
    rows = [line.split() for line in open(out)]
    # split tracks where another track of the same net joins midway, so that every joint is at a track end
    ends = {(r[1], r[2], float(r[k]), float(r[k + 1])) for r in rows if r[0] == 'S' for k in (3, 5)}
    def split(r):
        if r[0] != 'S': return [r]
        x1, y1, x2, y2 = map(float, r[3:7]); L = math.hypot(x2 - x1, y2 - y1)
        cuts = sorted((math.hypot(x - x1, y - y1), x, y) for n, l, x, y in ends if n == r[1] and l == r[2]
                      and abs(math.hypot(x - x1, y - y1) + math.hypot(x - x2, y - y2) - L) < 1e-6)
        return [r[:3] + [a[1], a[2], c[1], c[2], r[7]] for a, c in zip(cuts, cuts[1:]) if c[0] - a[0] > 1e-3]
    rows = [q for r in rows for q in split(r)]
    for a in rows:
        if a[0] == 'S':
            x1, y1, x2, y2, w = map(float, a[3:]); t = pcbnew.PCB_TRACK(b); t.SetStart(mm(x1, y1)); t.SetEnd(mm(x2, y2)); t.SetWidth(FromMM(w)); t.SetLayer(layer[int(a[2])])
        else:
            t = pcbnew.PCB_VIA(b); t.SetPosition(mm(float(a[2]), float(a[3]))); t.SetWidth(FromMM(0.7)); t.SetDrill(FromMM(0.35))
        t.SetNet(nets[a[1]]); b.Add(t)

SILK = [('USB-C 5V', 20, 12), ('MIDI CH', 72, 17), ('AUDIO OUT', 143, 17.5), ('POWER', 11.5, 125), ('BUTTON A', 23.5, 116), ('BUTTON B', 43.5, 116),
        ('VOLUME', 66, 118), ('MIDI IN', 133.5, 118), ('MIDI', 120.5, 126), ('STATUS', 146.5, 125), ('NES-MIDI  rev C', 107, 6, 1.8)]
variants.board(P, CEN, SILK, REFPOS, W, H)
if __name__ == '__main__': main()
