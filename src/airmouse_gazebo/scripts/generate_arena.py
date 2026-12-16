#!/usr/bin/env python3
"""Generate a random, rulebook-conforming NIDAR AirMouse arena for Ignition Gazebo.

Conventions (also used by the organiser's reference grid):
  * x east, y north, origin at the south-west corner, cells are 1 m x 1 m.
  * V[i][j] = wall on the line x = i between y = j and y = j + 1
  * H[i][j] = wall on the line y = j between x = i and x = i + 1
  * Single entry / exit opening in the south wall; launch pad just outside it.

Rules covered: footprint <= 15 m x 15 m, 1 m corridors, 2 m x 2 m rooms, 8 ft
walls, net on top, same entry and exit, up to 6 survivors in different rooms.

Two files are written: <out>.sdf for Gazebo and <out>.truth.json, which is read
only by the referee.  The autonomy never receives the layout.
"""
import argparse
import json
import math
import os
import random

N = 15
WALL_H = 2.44          # 8 ft
THICK = 0.02
PAD = 0.6096           # 2 ft
PAD_Y = -0.60          # pad centre, south of the entry
POSES = ['survivor_sitting', 'survivor_standing', 'survivor_prone_male',
         'survivor_sitting', 'survivor_prone_female', 'survivor_sitting']
DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]


class Arena:
    """Grid maze: 2 x 2 rooms joined by 1 m corridors."""

    def __init__(self, seed, rooms=9, survivors=6, braid=0.75, doors2=0.35):
        self.rng = random.Random(seed)
        self.seed = seed
        for _ in range(2000):
            if self._layout(rooms, braid, doors2):
                break
        else:
            raise RuntimeError('no valid layout found')
        self._survivors(survivors)
        self._obstacles()

    # -- layout -----------------------------------------------------------
    def wall(self, a, b, value=None):
        """Get / set the wall between two adjacent cells."""
        (x, y), (u, v) = a, b
        arr, i, j = (self.V, max(x, u), y) if y == v else (self.H, x, max(y, v))
        if value is not None:
            arr[i][j] = value
        return arr[i][j]

    def _layout(self, rooms, braid, doors2):
        r = self.rng
        self.V = [[True] * N for _ in range(N + 1)]
        self.H = [[True] * (N + 1) for _ in range(N)]
        self.room_of, self.rooms = {}, []
        for _ in range(4000):
            if len(self.rooms) == rooms:
                break
            x, y = r.randrange(N - 1), r.randrange(1, N - 1)
            halo = [(i, j) for i in range(x - 1, x + 3) for j in range(y - 1, y + 3)]
            if any(c in self.room_of for c in halo):
                continue
            for c in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)):
                self.room_of[c] = len(self.rooms)
            self.rooms.append((x, y))
        if len(self.rooms) < rooms:
            return False
        for x, y in self.rooms:
            self.wall((x, y), (x + 1, y), False)
            self.wall((x, y + 1), (x + 1, y + 1), False)
            self.wall((x, y), (x, y + 1), False)
            self.wall((x + 1, y), (x + 1, y + 1), False)
        free = [(i, j) for i in range(N) for j in range(N) if (i, j) not in self.room_of]
        starts = [c for c in free if c[1] == 0]
        if not starts:
            return False
        self.entry = r.choice(starts)

        # Corridors: randomised depth-first carve that prefers to go straight.
        seen, stack = {self.entry}, [(self.entry, (0, 1))]
        while stack:
            c, d = stack[-1]
            opts = [(e, (c[0] + e[0], c[1] + e[1])) for e in DIRS]
            opts = [(e, q) for e, q in opts if 0 <= q[0] < N and 0 <= q[1] < N
                    and q not in self.room_of and q not in seen]
            if not opts:
                stack.pop()
                continue
            ahead = [o for o in opts if o[0] == d]
            e, q = ahead[0] if ahead and r.random() < 0.72 else r.choice(opts)
            self.wall(c, q, False)
            seen.add(q)
            stack.append((q, e))
        if len(seen) != len(free):
            return False

        # Each room gets one or two one-metre doorways onto a corridor.
        for x, y in self.rooms:
            cand = []
            for c in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)):
                for e in DIRS:
                    q = (c[0] + e[0], c[1] + e[1])
                    if 0 <= q[0] < N and 0 <= q[1] < N and q not in self.room_of:
                        cand.append((c, q))
            r.shuffle(cand)
            self.wall(*cand[0], False)
            if r.random() < doors2:
                far = [k for k in cand[1:] if abs(k[0][0] - cand[0][0][0]) + abs(k[0][1] - cand[0][0][1]) == 2]
                if far:
                    self.wall(*far[0], False)

        # Remove most dead ends so the corridors form loops, like a building.
        for c in free:
            if self.degree(c) == 1 and c != self.entry and r.random() < braid:
                opts = [(c[0] + e[0], c[1] + e[1]) for e in DIRS]
                opts = [q for q in opts if 0 <= q[0] < N and 0 <= q[1] < N
                        and q not in self.room_of and self.wall(c, q)]
                r.shuffle(opts)
                for q in opts:
                    self.wall(c, q, False)
                    if not self._open_square(c):
                        break
                    self.wall(c, q, True)
        self.H[self.entry[0]][0] = False
        return True

    def degree(self, c):
        n = 0
        for e in DIRS:
            q = (c[0] + e[0], c[1] + e[1])
            if 0 <= q[0] < N and 0 <= q[1] < N and not self.wall(c, q):
                n += 1
        return n

    def _open_square(self, c):
        """True if c is part of an accidental 2 x 2 opening."""
        for x in (c[0] - 1, c[0]):
            for y in (c[1] - 1, c[1]):
                if 0 <= x < N - 1 and 0 <= y < N - 1 and not (
                        self.wall((x, y), (x + 1, y)) or self.wall((x, y + 1), (x + 1, y + 1))
                        or self.wall((x, y), (x, y + 1)) or self.wall((x + 1, y), (x + 1, y + 1))):
                    return True
        return False

    # -- contents ---------------------------------------------------------
    def _survivors(self, count):
        """Place dummies in different rooms, torso well inside one cell."""
        r = self.rng
        order = list(range(len(self.rooms)))
        r.shuffle(order)
        poses = POSES[:count]
        r.shuffle(poses)
        self.survivors = []
        for k, model in zip(order, poses):
            x0, y0 = self.rooms[k]
            yaw = r.randrange(4) * math.pi / 2
            if 'prone' in model:            # 1.8 m long: head end in one cell, legs in the next
                fwd = r.uniform(0.24, 0.27)
                side = r.choice((-1, 1)) * r.uniform(0.47, 0.53)
                yaw += r.uniform(-0.04, 0.04)
            elif 'standing' in model:
                fwd, side = (r.choice((-1, 1)) * r.uniform(0.45, 0.6) for _ in range(2))
                side = math.copysign(max(0.30, abs(side) - 0.2), side)
                yaw = r.choice((0, math.pi))
                fwd, side = side, fwd
            else:
                fwd, side = r.uniform(0.35, 0.55), r.choice((-1, 1)) * r.uniform(0.40, 0.55)
            c, s = math.cos(yaw), math.sin(yaw)
            # The sitting dummy faces -y in its own frame: its back is toward +y.
            if 'sitting' in model:
                dx, dy = side * c - fwd * s, side * s + fwd * c
            else:
                dx, dy = fwd * c - side * s, fwd * s + side * c
            x, y = x0 + 1 + dx, y0 + 1 + dy
            self.survivors.append({'model': model, 'x': x, 'y': y, 'yaw': yaw,
                                   'cell': [int(x), int(y)], 'room': k})

    def _obstacles(self):
        """Full-height props in empty rooms, low rubble along corridor walls."""
        r = self.rng
        used = {s['room'] for s in self.survivors}
        self.columns, self.rubble = [], []
        doorcells = set()
        for c, k in self.room_of.items():
            for e in DIRS:
                q = (c[0] + e[0], c[1] + e[1])
                if 0 <= q[0] < N and 0 <= q[1] < N and self.room_of.get(q) != k and not self.wall(c, q):
                    doorcells.add(c)
        for k, (x, y) in enumerate(self.rooms):
            cells = [c for c, q in self.room_of.items() if q == k and c not in doorcells]
            if k not in used and cells:
                c = r.choice(cells)
                self.columns.append((c[0] + 0.5 + r.uniform(-.1, .1), c[1] + 0.5 + r.uniform(-.1, .1),
                                     r.uniform(0.06, 0.10)))
        free = [(i, j) for i in range(N) for j in range(N) if (i, j) not in self.room_of]
        for c in r.sample(free, 16):
            for _ in range(r.randint(2, 4)):
                self.rubble.append((c[0] + r.uniform(.2, .8), c[1] + r.uniform(.2, .8),
                                    r.uniform(.08, .28), r.uniform(.08, .22), r.uniform(.05, .22),
                                    r.uniform(0, 3.14)))

    def truth(self):
        return {'seed': self.seed, 'size': N, 'V': self.V, 'H': self.H,
                'entry': list(self.entry), 'pad': [self.entry[0] + 0.5, PAD_Y, PAD],
                'rooms': self.rooms, 'survivors': self.survivors, 'columns': self.columns}


# -- SDF ------------------------------------------------------------------
def textures(folder):
    """Procedural plaster / plywood / concrete so the camera sees real texture."""
    import cv2
    import numpy as np
    os.makedirs(folder, exist_ok=True)
    g = np.random.default_rng(3)

    def noise(h, w, octaves, persistence=0.55):
        out = np.zeros((h, w), np.float32)
        amp = 1.0
        for o in octaves:
            out += amp * cv2.resize(g.standard_normal((max(2, h // o), max(2, w // o))).astype(np.float32),
                                    (w, h), interpolation=cv2.INTER_CUBIC)
            amp *= persistence
        return (out - out.mean()) / out.std()

    def save(name, base, amp, cracks=0, size=(1024, 512), grain=False):
        h, w = size
        n = noise(h, w, (256, 64, 16, 4))
        if grain:
            n = 0.5 * n + cv2.resize(noise(h // 8, w, (32, 8, 2)), (w, h)) * 0.8
        img = np.clip(np.array(base)[None, None] + amp * n[..., None], 0, 255).astype(np.uint8)
        for _ in range(cracks):
            p = np.array([g.uniform(0, w), g.uniform(0, h)])
            a = g.uniform(0, 6.28)
            for _ in range(60):
                a += g.normal(0, 0.45)
                q = p + 14 * np.array([math.cos(a), math.sin(a)])
                cv2.line(img, tuple(int(v) for v in p), tuple(int(v) for v in q),
                         (70, 72, 75), int(g.integers(1, 3)), cv2.LINE_AA)
                p = q
        cv2.imwrite(os.path.join(folder, name), img, [cv2.IMWRITE_JPEG_QUALITY, 88])

    save('wall_a.jpg', (178, 186, 190), 8, cracks=3)
    save('wall_b.jpg', (150, 168, 184), 10, cracks=2)
    save('wall_c.jpg', (128, 160, 192), 9, grain=True)
    save('floor.jpg', (112, 116, 118), 10, cracks=5, size=(1024, 1024))


def solid(name, pose, geom, material, collide=True):
    col = f'<collision name="{name}"><pose>{pose}</pose><geometry>{geom}</geometry></collision>' if collide else ''
    return (f'{col}<visual name="{name}"><pose>{pose}</pose><geometry>{geom}</geometry>{material}'
            f'<cast_shadows>false</cast_shadows></visual>')


def tex(path):
    return ('<material><diffuse>1 1 1 1</diffuse><specular>.05 .05 .05 1</specular><pbr><metal>'
            f'<albedo_map>{path}</albedo_map><roughness>.95</roughness><metalness>0</metalness>'
            '</metal></pbr></material>')


def colour(r, g, b):
    return (f'<material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse>'
            '<specular>.05 .05 .05 1</specular></material>')


def box(x, y, z):
    return f'<box><size>{x:.4f} {y:.4f} {z:.4f}</size></box>'


def world_sdf(a, texdir, drone=True, spectators=True, light=0.75):
    """Build the world.  Panels get a small placement error, as a real arena would."""
    r = random.Random(a.seed + 1000)
    walls = []
    mats = [tex(os.path.join(texdir, f'wall_{c}.jpg')) for c in 'abc']

    def panel(x, y, yaw, name):
        x, y = x + r.gauss(0, .005), y + r.gauss(0, .005)
        yaw += r.gauss(0, .004)
        walls.append(solid(name, f'{x:.4f} {y:.4f} {WALL_H/2} 0 0 {yaw:.4f}', box(1.0, THICK, WALL_H),
                           r.choices(mats, (5, 3, 2))[0]))

    for i in range(N + 1):
        for j in range(N):
            if a.V[i][j]:
                panel(i, j + .5, math.pi / 2, f'v_{i}_{j}')
            if a.H[j][i]:
                panel(j + .5, i, 0, f'h_{j}_{i}')
    net = []
    for k in range(31):
        net.append(solid(f'nx_{k}', f'{k*.5} {N/2} {WALL_H+.03} 0 0 0', box(.008, N, .008), colour(.1, .25, .12), False))
        net.append(solid(f'ny_{k}', f'{N/2} {k*.5} {WALL_H+.03} 0 0 0', box(N, .008, .008), colour(.1, .25, .12), False))
    net.append(f'<collision name="net"><pose>{N/2} {N/2} {WALL_H+.06} 0 0 0</pose>'
               f'<geometry>{box(N, N, .05)}</geometry></collision>')
    floor = [f'<collision name="floor"><pose>{N/2} {N/2} -0.05 0 0 0</pose><geometry>{box(40, 40, .1)}</geometry></collision>']
    for i in range(-1, 4):
        for j in range(-1, 4):
            floor.append(solid(f'tile_{i+1}_{j+1}', f'{i*5+2.5} {j*5+2.5} -0.05 0 0 0', box(5, 5, .1),
                               tex(os.path.join(texdir, 'floor.jpg')), False))
    px, py = a.entry[0] + .5, PAD_Y
    floor.append(solid('pad', f'{px} {py} 0.001 0 0 0', box(PAD, PAD, .004), colour(.95, .75, .05), False))
    floor.append(solid('pad_in', f'{px} {py} 0.002 0 0 0', box(PAD - .06, PAD - .06, .004), colour(.12, .12, .14), False))
    props = []
    for k, (x, y, rad) in enumerate(a.columns):
        props.append(solid(f'column_{k}', f'{x:.3f} {y:.3f} {WALL_H/2} 0 0 0',
                           f'<cylinder><radius>{rad:.3f}</radius><length>{WALL_H}</length></cylinder>', colour(.45, .3, .2)))
    for k, (x, y, lx, ly, lz, w) in enumerate(a.rubble):
        s = r.uniform(.3, .55)
        props.append(solid(f'rubble_{k}', f'{x:.3f} {y:.3f} {lz/2:.3f} 0 0 {w:.2f}', box(lx, ly, lz), colour(s, s * .95, s * .9)))

    def static(name, body):
        return f'<model name="{name}"><static>true</static><link name="link">{body}</link></model>'

    people = ''.join(
        f'<include><uri>model://{s["model"]}</uri><name>survivor_{k+1}</name>'
        f'<pose>{s["x"]:.3f} {s["y"]:.3f} 0 0 0 {s["yaw"]:.4f}</pose></include>' for k, s in enumerate(a.survivors))
    vehicle = cams = director = ''
    if drone:
        # Crew places the drone by hand: a few centimetres and degrees off.
        dx, dy, dw = r.uniform(-.03, .03), r.uniform(-.03, .03), r.uniform(-.05, .05)
        vehicle = (f'<include><uri>model://airmouse</uri><name>airmouse</name>'
                   f'<pose>{px+dx:.3f} {py+dy:.3f} 0.112 0 0 {math.pi/2+dw:.4f}</pose></include>')
    if spectators:
        def cam(name, topic, w, h, fov):
            return (f'<sensor name="{name}" type="camera"><topic>{topic}</topic><update_rate>15</update_rate>'
                    f'<camera><horizontal_fov>{fov}</horizontal_fov><image><width>{w}</width><height>{h}</height>'
                    '<format>R8G8B8</format></image><clip><near>.3</near><far>80</far></clip></camera></sensor>')
        cams = (f'<model name="overhead_cam"><static>true</static><pose>{N/2} {N/2-.55} 30 0 1.5707963 1.5707963</pose>'
                f'<link name="link">{cam("cam", "/referee/overhead", 800, 800, 0.60)}</link></model>'
                f'<model name="chase_cam"><pose>{px} {py-1} 3.6 0 1.2 1.5708</pose><link name="link"><gravity>false</gravity>'
                '<inertial><mass>.01</mass><inertia><ixx>1e-4</ixx><iyy>1e-4</iyy><izz>1e-4</izz></inertia></inertial>'
                f'{cam("cam", "/referee/chase", 960, 540, 1.05)}</link></model>')
        director = ('<plugin filename="libSceneDirector.so" name="airmouse::SceneDirector"><camera>chase_cam</camera>'
                    '<target>airmouse</target><offset>-1.15 0 4.0</offset></plugin>')
    plugins = ''.join(f'<plugin filename="ignition-gazebo-{f}-system" name="ignition::gazebo::systems::{n}">{b}</plugin>'
                      for f, n, b in (('physics', 'Physics', ''), ('user-commands', 'UserCommands', ''),
                                      ('scene-broadcaster', 'SceneBroadcaster', ''), ('contact', 'Contact', ''),
                                      ('sensors', 'Sensors', '<render_engine>ogre2</render_engine>')))
    amb = .55 * light + .1
    return f'''<?xml version="1.0"?>
<sdf version="1.9">
  <world name="nidar_airmouse">
    <physics name="px4_lockstep" type="ode"><max_step_size>0.004</max_step_size><real_time_factor>1.0</real_time_factor></physics>
    <gravity>0 0 -9.8</gravity>
    {plugins}{director}
    <scene><ambient>{amb} {amb} {amb} 1</ambient><background>.16 .18 .2 1</background><shadows>false</shadows><grid>false</grid></scene>
    <light type="directional" name="sun"><cast_shadows>false</cast_shadows><pose>0 0 10 0 0 0</pose>
      <diffuse>{light} {light} {light*.97:.3f} 1</diffuse><specular>.1 .1 .1 1</specular><direction>-.45 .28 -.85</direction></light>
    {static('floor', ''.join(floor))}
    {static('walls', ''.join(walls))}
    {static('net', ''.join(net))}
    {static('props', ''.join(props))}
    {people}
    {vehicle}
    {cams}
  </world>
</sdf>
'''


def ascii_map(a):
    rows = []
    for y in range(N - 1, -1, -1):
        rows.append('+' + '+'.join('--' if a.H[x][y + 1] else '  ' for x in range(N)) + '+')
        line = ''
        for x in range(N):
            s = next((k + 1 for k, q in enumerate(a.survivors) if q['cell'] == [x, y]), None)
            line += ('|' if a.V[x][y] else ' ') + (f'S{s}' if s else '  ' if (x, y) not in a.room_of else '..')
        rows.append(line + ('|' if a.V[N][y] else ' '))
    rows.append('+' + '+'.join('--' if a.H[x][0] else '  ' for x in range(N)) + '+')
    return '\n'.join(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--seed', type=int, default=1)
    p.add_argument('--rooms', type=int, default=9)
    p.add_argument('--survivors', type=int, default=6, choices=range(0, 7))
    p.add_argument('--light', type=float, default=0.75, help='0.2 = dim interior, 1 = bright')
    p.add_argument('--out', default='arena', help='output path without extension')
    p.add_argument('--no-spectators', action='store_true', help='omit the video cameras')
    o = p.parse_args()
    a = Arena(o.seed, o.rooms, o.survivors)
    out = os.path.abspath(o.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    texdir = os.path.join(os.path.dirname(out), 'textures')
    if not os.path.exists(os.path.join(texdir, 'floor.jpg')):
        textures(texdir)
    with open(out + '.sdf', 'w') as f:
        f.write(world_sdf(a, texdir, spectators=not o.no_spectators, light=o.light))
    with open(out + '.truth.json', 'w') as f:
        json.dump(a.truth(), f)
    print(ascii_map(a))
    print(f'seed {o.seed}: {len(a.rooms)} rooms, {len(a.survivors)} survivors -> {out}.sdf')


if __name__ == '__main__':
    main()
