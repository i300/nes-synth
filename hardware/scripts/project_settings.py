#!/usr/bin/env python3
"""Write the design rules into nes-midi.kicad_pro (pcbnew resets them when it creates the board).

Two deliberate relaxations, both cosmetic or covered elsewhere:
- min_resolved_spokes 1: the outer GND pours are secondary; every through-hole GND pad also has
  a full thermal connection to the inner GND plane.
- silk_edge_clearance ignored: the edge connectors overhang the board, so their outlines do too.
"""
import json, os
p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'nes-midi.kicad_pro')
d = json.load(open(p)) if os.path.exists(p) else {'meta': {'filename': 'nes-midi.kicad_pro', 'version': 3}}
ds = d.setdefault('board', {}).setdefault('design_settings', {})
ds.setdefault('rules', {}).update(min_clearance=0.15, min_track_width=0.2, min_via_diameter=0.6, min_through_hole_diameter=0.3,
    min_copper_edge_clearance=0.3, min_hole_clearance=0.25, min_hole_to_hole=0.25, min_resolved_spokes=1)
ds.setdefault('rule_severities', {})['silk_edge_clearance'] = 'ignore'
json.dump(d, open(p, 'w'), indent=2)
