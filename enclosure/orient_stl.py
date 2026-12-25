"""Turn each printed part the way it should sit on the print bed, then check the mesh.
Reads build/stl/*.stl (assembled position), writes stl/*.stl. Called by build.sh."""
import os, struct, collections, sys
V = '-' + os.environ['VARIANT'] if os.environ.get('VARIANT') else ''
face_up = lambda x, y, z: (x, z, -y)          # front face (-y) up
TURN = {'base': lambda x, y, z: (x, y, z), 'top-shell': lambda x, y, z: (x, -y, -z), 'rear-panel': lambda x, y, z: (x, -z, y),
        'port-plate': face_up, 'front-stripe': lambda x, y, z: (y, z, x), 'rear-stripe': lambda x, y, z: (x, y, z),
        'button-a': face_up, 'button-b': face_up, 'volume-knob': face_up}
if V == '-pico-2': TURN['rear-panel'] = lambda x, y, z: (x, z, -y)   # outside face down, hook and feet up
bad = 0
for part, turn in TURN.items():
    raw = open(os.environ.get('B', 'build') + '/stl/%s.stl' % part, 'rb').read(); n = struct.unpack_from('<I', raw, 80)[0]
    tris = []
    for i in range(n):
        v = struct.unpack_from('<12f', raw, 84 + 50 * i)
        tris.append([turn(*v[k:k + 3]) for k in (3, 6, 9)])
    lo = [min(p[a] for t in tris for p in t) for a in range(3)]
    tris = [[tuple(p[a] - lo[a] for a in range(3)) for p in t] for t in tris]
    hi = [max(p[a] for t in tris for p in t) for a in range(3)]
    edges = collections.Counter(); hang = bed = vol = 0.0; levels = collections.Counter(); out = []
    for a, b, c in tris:
        q = [tuple(round(k * 1e4) for k in p) for p in (a, b, c)]
        for i in range(3):
            if q[i] != q[(i + 1) % 3]: edges[(q[i], q[(i + 1) % 3])] += 1
        u = [b[i] - a[i] for i in range(3)]; w = [c[i] - a[i] for i in range(3)]
        m = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        L = sum(k * k for k in m) ** .5; nz = m[2] / L if L else 0
        vol += sum(a[i] * m[i] for i in range(3)) / 6
        if nz < -0.72:                                   # steeper than about 45 degrees
            z = min(a[2], b[2], c[2])
            if max(a[2], b[2], c[2]) < 0.01: bed += L / 2
            else: hang += L / 2; levels[round(z, 1)] += L / 2
        out.append(struct.pack('<12fH', *([k / L if L else 0 for k in m]), *a, *b, *c, 0))
    open_edges = sum(1 for (p, r), k in edges.items() if edges.get((r, p), 0) != k)
    if V == '-usb-serial' and part != 'rear-panel': continue     # this version differs from the base only here
    D = 'stl/pico-2/' if V == '-pico-2' else 'stl/'; os.makedirs(D, exist_ok=True)
    open('%s%s%s.stl' % (D, part, V if V == '-usb-serial' else ''), 'wb').write(raw[:80] + struct.pack('<I', n) + b''.join(out))
    ok = open_edges == 0 and vol > 0; bad += not ok
    print('%s %s: watertight %s, %.0f x %.0f x %.0f mm, bed contact %.0f mm2, overhang %.0f mm2 %s' % (
        'ok  ' if ok else 'FAIL', part, open_edges == 0, *hi, bed, hang, {k: round(v) for k, v in levels.items() if v > 1}))
sys.exit(bad > 0)
