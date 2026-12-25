"""Judge the measurements build.sh collected: collisions, gaps, wall thickness."""
import json, os
B = os.environ.get('B', 'build')
L = lambda f: json.load(open('%s/%s.json' % (B, f))); bad = []
def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what); ok or bad.append(what)
i, c, t, m = L('interference'), L('clearance'), L('thickness'), L('measure')
hits = [x for x in i['interferences'] if not (x['a'] + x['b']).count('Red ')]
for x in hits: print('     overlap', x['a'], '/', x['b'], round(x['volume_mm3'], 2), x.get('bbox'))
check(not hits and not i['unchecked'] and not i['pairs_not_checked'], 'no overlap between case parts, board and stand-ins (%d pairs)' % i['pairs_candidate'])
check(not c['overlaps'], 'printed parts do not overlap each other')
for n in c['near']: print('     gap %.2f  %s / %s' % (n['distance_mm'], n['a'], n['b']))
printed = [b for b in m['bodies'] if not b['name'].startswith(('standin', 'Red '))]
check(len(printed) == 9 and all(b['closed'] for b in printed), 'nine closed printed bodies')
for b in t['bodies']:
    if not b['body'].startswith(('standin', 'Red ')):
        check(not b['below_min'], '%s: thinnest sampled wall %.2f mm' % (b['body'], b['thinnest']['thickness']))
        for p in b.get('thin_places', []): print('     thin', round(p['thickness'], 2), [round(v, 1) for v in p['point']])
box = [b['bbox'] for b in printed if b['name'] in ('Base', 'Top shell', 'Rear panel')]
print('outside size', ' x '.join('%.1f' % (max(b['max'][k] for b in box) - min(b['min'][k] for b in box)) for k in range(3)), 'mm without the knob and buttons')
raise SystemExit(bool(bad))
