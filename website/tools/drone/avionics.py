"""Pixhawk 6C + Jetson Orin Nano as separate, named parts for the exploded view.

Usage: python3 avionics.py out.glb   (metres, z up; simplified shapes, real outer dimensions)
"""
import sys

import numpy as np
import trimesh
from trimesh.transformations import rotation_matrix, translation_matrix

import sensors
from sensors import Part, rr

sensors.MATS.update({'Chip': ((.02, .021, .024), .3, .35), 'Case': ((.09, .095, .1), .55, .42),
                     'Jst': ((.8, .78, .7), 0, .6), 'Foam': ((.05, .05, .055), 0, .95), 'Mark': ((1, .36, .03), 0, .5)})


def only(part, picks):
    p = Part()
    for mat, idx in picks.items():
        p.m[mat] = part.m[mat] if idx is None else [part.m[mat][i] for i in idx]
    return p


def jetson():
    j = sensors.jetson()
    last = len(j.m['PortDark']) - 1
    carrier = only(j, {'PCB': [0], 'Port': None, 'Gold': None, 'PortDark': range(last)})
    module = only(j, {'PCB': [1], 'PortDark': [last]})
    x, y, z = -.036, 0, sensors.DECK + .002 + .0066 + .0062
    module.box('Chip', x - .011, x + .011, y - .010, y + .011, z, z + .0016)
    for dx in (-.024, .024):
        module.box('Chip', x + dx - .006, x + dx + .006, y - .007, y + .007, z, z + .0009)
    parts = {'jetson_carrier': carrier, 'jetson_module': module, 'jetson_heatsink': only(j, {'Heatsink': None}),
             'jetson_fan': only(j, {'Fan': None})}
    return parts, translation_matrix([.036, 0, -(sensors.DECK + .002)])


def pixhawk():
    """84.8 x 44 x 12.4 mm."""
    L, W = .0424, .022
    out = {}
    tray = rr(-L, L, -W, W, .003)
    p = out['pixhawk_case_bottom'] = Part()
    p.ext('Case', tray, 0, .0012)
    p.ext('Case', tray.difference(tray.buffer(-.0012)), .0012, .0045)
    p = out['pixhawk_base'] = Part()
    p.ext('PCB', rr(-L + .0015, L - .0015, -W + .0015, W - .0015, .002), .0030, .0044)
    for i in range(16):
        for k in range(3):
            x, z = -.0205 + i * .00273, .0058 + k * .0021
            p.box('Gold', x - .0003, x + .0003, W - .0035, W + .0012, z - .0003, z + .0003)
    p.box('PortDark', -.0225, .0225, W - .0055, W - .0035, .0044, .0118)
    # name: (edge, centre, width); JST-GH sockets on the two short edges
    for name, side, y, w in (('telem1', -1, -.0135, .0105), ('telem2', -1, 0, .0105), ('gps1', -1, .0135, .0125),
                             ('power', 1, -.0135, .0105), ('usb', 1, -.0015, .0092), ('i2c', 1, .0080, .0070),
                             ('rc', 1, .0160, .0070)):
        c = out['port_' + name] = Part()
        x0, x1 = sorted((side * (L - .0060), side * (L + .0004)))
        c.box('Port' if name == 'usb' else 'Jst', x0, x1, y - w / 2, y + w / 2, .0044, .0086 if name != 'usb' else .0076)
        f = side * (L + .0005)
        c.box('PortDark', min(f, f - side * .001), max(f, f - side * .001), y - w / 2 + .0009, y + w / 2 - .0009, .0052, .0078 if name != 'usb' else .0068)
    p = out['pixhawk_fmu'] = Part()
    p.ext('PCB', rr(-.030, .030, -.0165, .0155, .0015), .0070, .0080)
    p.box('Chip', -.0105, .0035, -.0075, .0065, .0080, .0091)
    p.box('Chip', .0110, .0180, -.0040, .0030, .0080, .0089)
    p.box('Port', -.0260, -.0150, -.0090, .0030, .0080, .0094)
    p = out['pixhawk_imu'] = Part()
    for x in (-.0075, .0075):
        p.box('Foam', x - .0025, x + .0025, -.0065, .0065, .0093, .0100)
    p.ext('PCB', rr(-.0115, .0115, -.0085, .0085, .001), .0100, .0107)
    for x, y in ((-.0055, 0), (.0015, .0035), (.0015, -.0035), (.0070, 0)):
        p.box('Chip', x - .0015, x + .0015, y - .0015, y + .0015, .0107, .0116)
    p = out['pixhawk_case_top'] = Part()
    p.ext('Case', rr(-L, L, -W, W - .0060, .003), .0112, .0124)
    p.ext('Mark', trimesh.path.polygons.Polygon([(.030, 0), (.022, .005), (.024, 0), (.022, -.005)]), .0124, .0126)
    return out, np.eye(4)


if __name__ == '__main__':
    scene = trimesh.Scene()
    g = scene.graph
    g.update('avionics', g.base_frame, matrix=rotation_matrix(-np.pi / 2, [1, 0, 0]))
    for parts, M in (jetson(), pixhawk()):
        for name, part in parts.items():
            g.update(name, 'avionics', matrix=np.eye(4))
            for mat, me in part.meshes():
                me.apply_transform(M)
                key = f'{name}__{mat}'
                scene.geometry[key] = me
                g.update(key, name, matrix=np.eye(4), geometry=key)
    open(sys.argv[1], 'wb').write(trimesh.exchange.gltf.export_glb(scene, include_normals=True))
