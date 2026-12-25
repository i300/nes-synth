#!/usr/bin/env python3
"""Compare KiCad's exported netlist (kicadxml) with circuit.json, pin by pin."""
import json, sys, xml.etree.ElementTree as ET, os
want = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'circuit.json')))
got = {}
for net in ET.parse(sys.argv[1]).getroot().find('nets'):
    for n in net: got[(n.get('ref'), n.get('pin'))] = net.get('name').replace('{slash}', '/')
bad = 0; byname = {}
for ref, c in want.items():
    for pin, net in c['nets'].items():
        g = got.get((ref, pin))
        if net is None:
            if g and not g.startswith('unconnected-'): print('NC pin connected', ref, pin, g); bad += 1
            continue
        if g is None: print('missing', ref, pin, net); bad += 1; continue
        byname.setdefault(net, set()).add(g)
for net, names in byname.items():
    if len(names) != 1: print('split net', net, names); bad += 1
if len({next(iter(v)) for v in byname.values()}) != len(byname): print('two intended nets are shorted'); bad += 1
print('%d nets, %d pins checked, %d problems' % (len(byname), sum(len(c['nets']) for c in want.values()), bad)); sys.exit(bool(bad))
