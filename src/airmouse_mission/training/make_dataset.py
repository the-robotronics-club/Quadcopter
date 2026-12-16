#!/usr/bin/env python3
"""Render and auto-label survivor images in Ignition Gazebo.

A free-flying copy of the drone's RGB-D camera is teleported around training
arenas (seeds >= 9000, never used for missions).  Labels are exact: the dummy
meshes are projected into the image and tested for visibility against the depth
image.  Output is a YOLO-pose dataset with one keypoint, the torso centre.

Needs the airmouse_gazebo package built and sourced.
    python3 make_dataset.py --out ~/airmouse_data --arenas 10 --shots 300
"""
import argparse
import math
import os
import random
import signal
import subprocess
import sys
import time

import cv2
import numpy as np
import rclpy
from ament_index_python.packages import get_package_prefix, get_package_share_directory
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image

PREFIX = os.path.join(get_package_prefix('airmouse_gazebo'), 'lib', 'airmouse_gazebo')
MODELS = os.path.join(get_package_share_directory('airmouse_gazebo'), 'models')
sys.path.insert(0, PREFIX)
import generate_arena as ga  # noqa: E402

W, H, FOV = 640, 480, 1.518
F = W / 2 / math.tan(FOV / 2)
TORSO_Z = {'survivor_standing': 1.25, 'survivor_sitting': 0.40,
           'survivor_prone_male': 0.12, 'survivor_prone_female': 0.12}
PERIOD = 25            # physics steps per shot = one 10 Hz camera frame


def rot(r, p, y):
    cr, sr, cp, sp, cy, sy = (math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y))
    return np.array([[cy*cp, cy*sp*sr-sy*cr, cy*sp*cr+sy*sr],
                     [sy*cp, sy*sp*sr+cy*cr, sy*sp*cr-cy*sr], [-sp, cp*sr, cp*cr]])


def load_vertices(model):
    path = os.path.join(MODELS, model, 'meshes', model + '.obj')
    with open(path) as f:
        return np.array([[float(q) for q in ln.split()[1:4]] for ln in f if ln.startswith('v ')])


class Capture(Node):
    def __init__(self):
        super().__init__('dataset_capture')
        self.rgb, self.depth = {}, {}
        for topic, store in (('/rig/image', self.rgb), ('/rig/depth_image', self.depth)):
            self.create_subscription(Image, topic, lambda m, s=store: self.keep(m, s), qos_profile_sensor_data)

    @staticmethod
    def keep(m, store):
        store[round((m.header.stamp.sec + m.header.stamp.nanosec * 1e-9) * 1000)] = m


def training_arena(seed, shots, rng):
    """Arena with a dummy in every room and extra ones in corridors, plus shots."""
    a = ga.Arena(seed, rooms=9, survivors=0)
    cells = [c for c in a.room_of] + [(i, j) for i in range(ga.N) for j in range(ga.N) if (i, j) not in a.room_of]
    people = []
    for k, (x0, y0) in enumerate(a.rooms):
        model = list(TORSO_Z)[k % 4]
        yaw = rng.uniform(0, 2 * math.pi)
        if 'prone' in model:
            yaw = rng.randrange(4) * math.pi / 2 + rng.uniform(-.1, .1)
            x, y = x0 + 1 + .25 * math.cos(yaw) + rng.uniform(-.3, .3) * math.sin(yaw), \
                y0 + 1 + .25 * math.sin(yaw) + rng.uniform(-.3, .3) * math.cos(yaw)
        else:
            x, y = x0 + 1 + rng.uniform(-.5, .5), y0 + 1 + rng.uniform(-.5, .5)
        people.append({'model': model, 'x': x, 'y': y, 'yaw': yaw})
    for c in rng.sample([c for c in cells if c not in a.room_of], 8):
        people.append({'model': 'survivor_sitting', 'x': c[0] + .5 + rng.uniform(-.15, .15),
                       'y': c[1] + .5 + rng.uniform(-.15, .15), 'yaw': rng.randrange(4) * math.pi / 2})
    a.survivors = people

    def clear(p, q):
        """Line of sight on the wall grid."""
        n = max(2, int(math.dist(p, q) / .05))
        prev = (int(p[0]), int(p[1]))
        for i in range(1, n + 1):
            x, y = p[0] + (q[0]-p[0]) * i / n, p[1] + (q[1]-p[1]) * i / n
            c = (int(x), int(y))
            if c != prev:
                if abs(c[0]-prev[0]) + abs(c[1]-prev[1]) != 1 or a.wall(prev, c):
                    return False
                prev = c
        return True

    poses = []
    while len(poses) < shots:
        c = rng.choice(cells)
        x, y = c[0] + rng.uniform(.3, .7), c[1] + rng.uniform(.3, .7)
        z, yaw = rng.uniform(1.0, 1.45), rng.uniform(-math.pi, math.pi)
        if rng.random() < 0.85:
            near = [s for s in people if .7 < math.dist((x, y), (s['x'], s['y'])) < 5.5
                    and clear((x, y), (s['x'], s['y']))]
            if not near:
                continue
            s = rng.choice(near)
            yaw = math.atan2(s['y'] - y, s['x'] - x) + rng.uniform(-.65, .65)
        poses.append((x, y, z, rng.gauss(0, .04), math.radians(20) + rng.gauss(0, .06), yaw))
    return a, poses


def label(people, verts, pose, depth):
    """YOLO-pose label rows; None if the image is ambiguous."""
    rows = []
    r = rot(*pose[3:])
    for s in people:
        c, sn = math.cos(s['yaw']), math.sin(s['yaw'])
        pts = verts[s['model']] @ np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1]]).T + [s['x'], s['y'], 0]
        pts = np.vstack([pts, [s['x'], s['y'], TORSO_Z[s['model']]]])
        q = (pts - np.array(pose[:3])) @ r            # camera frame: x fwd, y left, z up
        if q[-1, 0] < -1.5 or np.linalg.norm(q[-1]) > 8:
            continue
        ok = q[:, 0] > .1
        u = np.where(ok, W/2 - F * q[:, 1] / np.where(ok, q[:, 0], 1), -1)
        v = np.where(ok, H/2 - F * q[:, 2] / np.where(ok, q[:, 0], 1), -1)
        inside = ok & (u >= 0) & (u < W - 1) & (v >= 0) & (v < H - 1)
        d = np.full(len(u), -9.0)
        d[inside] = depth[v[inside].astype(int), u[inside].astype(int)]
        vis = inside & (np.abs(d - q[:, 0]) < .06)
        torso = bool(inside[-1]) and -.35 < d[-1] - q[-1, 0] < .12
        vis = vis[:-1]
        if vis.sum() == 0:
            continue
        x0, x1, y0, y1 = u[:-1][vis].min(), u[:-1][vis].max(), v[:-1][vis].min(), v[:-1][vis].max()
        w, h = x1 - x0, y1 - y0
        if vis.mean() < .04 or w < 10 or h < 10:
            if vis.mean() > .01:
                return None
            continue
        rows.append([0, (x0+x1)/2/W, (y0+y1)/2/H, w/W, h/H,
                     min(max(u[-1]/W, 0), 1) if torso else 0, min(max(v[-1]/H, 0), 1) if torso else 0, 2 if torso else 0])
    return rows


def run_arena(node, seed, shots, out, verts):
    rng = random.Random(seed)
    a, poses = training_arena(seed, shots, rng)
    work = os.path.join(out, 'worlds')
    os.makedirs(work, exist_ok=True)
    script = os.path.join(work, f'{seed}.csv')
    first = 1112            # teleport half-way between two camera frames
    with open(script, 'w') as f:
        for k, p in enumerate(poses):
            f.write(f'{first + k*PERIOD},rig,' + ','.join(f'{q:.5f}' for q in p) + '\n')
    if not os.path.exists(os.path.join(work, 'textures', 'floor.jpg')):
        ga.textures(os.path.join(work, 'textures'))
    sdf = ga.world_sdf(a, os.path.join(work, 'textures'), drone=False, spectators=False, light=rng.uniform(.35, 1.0))
    rig = ('<model name="rig"><pose>7 -3 1 0 0 0</pose><link name="link"><gravity>false</gravity><inertial><mass>1</mass></inertial>'
           '<sensor name="rgbd" type="rgbd_camera"><topic>/rig</topic><update_rate>10</update_rate><camera>'
           f'<horizontal_fov>{FOV}</horizontal_fov><image><width>{W}</width><height>{H}</height><format>R8G8B8</format></image>'
           '<clip><near>0.05</near><far>12</far></clip><noise><type>gaussian</type><mean>0</mean><stddev>0.007</stddev></noise>'
           '</camera></sensor></link></model>'
           f'<plugin filename="libSceneDirector.so" name="airmouse::SceneDirector"><script>{script}</script></plugin>')
    world = os.path.join(work, f'{seed}.sdf')
    with open(world, 'w') as f:
        f.write(sdf.replace('</world>', rig + '</world>'))
    node.rgb.clear()
    node.depth.clear()
    sim = subprocess.Popen(['ign', 'gazebo', '-s', '-r', '--headless-rendering', '--force-version', '6', '-v', '1', world],
                           start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    bridge = subprocess.Popen(
        ['ros2', 'run', 'ros_gz_bridge', 'parameter_bridge', '/rig/image@sensor_msgs/msg/Image[ignition.msgs.Image',
         '/rig/depth_image@sensor_msgs/msg/Image[ignition.msgs.Image'],
        start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    saved = positives = 0
    done = set()
    t_end = (first + shots * PERIOD) * 4
    t0 = time.time()
    while time.time() - t0 < 240 and sim.poll() is None:
        rclpy.spin_once(node, timeout_sec=.1)
        for t in sorted(set(node.rgb) & set(node.depth)):
            rgb, dep = node.rgb.pop(t), node.depth.pop(t)
            k = (t // 4 - first) // PERIOD
            if not 0 <= k < shots or k in done:
                continue
            done.add(k)
            d = np.frombuffer(dep.data, np.float32).reshape(H, W)
            rows = label(a.survivors, verts, poses[k], d)
            if rows is None:
                continue
            split = 'val' if seed % 5 == 4 else 'train'
            img = np.frombuffer(rgb.data, np.uint8).reshape(H, W, 3)[..., ::-1]
            cv2.imwrite(f'{out}/images/{split}/{seed}_{k:04d}.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 92])
            with open(f'{out}/labels/{split}/{seed}_{k:04d}.txt', 'w') as f:
                for q in rows:
                    f.write(' '.join(f'{v:.5f}' if i and i != 7 else str(int(v)) for i, v in enumerate(q)) + '\n')
            saved += 1
            positives += bool(rows)
        if node.rgb and max(node.rgb) > t_end:
            break
    for p in (sim, bridge):
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    print(f'seed {seed}: {saved} images, {positives} with survivors', flush=True)


def main():
    os.environ.setdefault('IGN_IP', '127.0.0.1')
    p = argparse.ArgumentParser()
    p.add_argument('--out', required=True)
    p.add_argument('--arenas', type=int, default=10)
    p.add_argument('--shots', type=int, default=300)
    p.add_argument('--first-seed', type=int, default=9000)
    o = p.parse_args()
    out = os.path.abspath(os.path.expanduser(o.out))
    for s in ('train', 'val'):
        os.makedirs(f'{out}/images/{s}', exist_ok=True)
        os.makedirs(f'{out}/labels/{s}', exist_ok=True)
    with open(f'{out}/data.yaml', 'w') as f:
        f.write(f'path: {out}\ntrain: images/train\nval: images/val\nkpt_shape: [1, 3]\nflip_idx: [0]\nnames:\n  0: survivor\n')
    rclpy.init()
    node = Capture()
    verts = {m: load_vertices(m) for m in TORSO_Z}
    for k in range(o.arenas):
        run_arena(node, o.first_seed + k, o.shots, out, verts)


if __name__ == '__main__':
    main()
