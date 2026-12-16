"""Closed-loop trials of the height filter, without the simulator.

The drone holds 1.25 m while rubble and the real survivor models pass below it
at changing speed, without a break.  In the loop: rangefinder and accelerometer ->
HeightFilter -> a model of PX4's estimator -> height controller -> true height.
The loop matters: the filter's output decides how the drone moves.
    python3 height_trials.py --seeds 1-50
"""
import argparse
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from airmouse_mission.height import HeightFilter                 # noqa: E402

MODELS = os.path.join(HERE, '..', '..', 'airmouse_gazebo', 'models')
BODIES = ('survivor_sitting', 'survivor_prone_male', 'survivor_prone_female')
HALF, RES, DT, ALT = 1.3, 0.01, 1 / 30, 1.25


def heightmap(name, samples=400000):
    """Top surface of a survivor model on a 1 cm raster."""
    v, f = [], []
    with open(os.path.join(MODELS, name, 'meshes', name + '.obj')) as obj:
        for line in obj:
            if line.startswith('v '):
                v.append([float(q) for q in line.split()[1:4]])
            elif line.startswith('f '):
                q = [int(w.split('/')[0]) - 1 for w in line.split()[1:]]
                f += [[q[0], q[i], q[i + 1]] for i in range(1, len(q) - 1)]
    a, b, c = np.array(v)[np.array(f)].transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    rng = np.random.default_rng(0)
    k = rng.choice(len(f), samples, p=area / area.sum())
    s, t = rng.random((2, samples))
    s, t = np.where(s + t > 1, (1 - s, 1 - t), (s, t))
    p = a[k] + s[:, None] * (b - a)[k] + t[:, None] * (c - a)[k]
    n = int(2 * HALF / RES)
    out, ij = np.zeros((n, n)), ((p[:, :2] + HALF) / RES).astype(int)
    ok = ((ij >= 0) & (ij < n)).all(1)
    np.maximum.at(out, (ij[ok, 0], ij[ok, 1]), p[ok, 2])
    return out


def course(seed, maps, seconds=90):
    """Height of what is below the drone, per rangefinder reading."""
    rng, n = np.random.default_rng(seed), int(seconds / DT)
    g = [0.0] * int(8 / DT)
    while len(g) < n:
        g += [0.0] * int(rng.uniform(0.3, 3) / DT)
        if rng.random() < 0.45:
            g += [rng.choice([.03, .04, .05, .064, .08, .1, .15, .22])] * int(rng.uniform(0.05, 2.5) / DT)
            continue
        m, a = maps[rng.integers(len(maps))], rng.uniform(0, 2 * math.pi)
        d = np.array([math.cos(a), math.sin(a)])
        side = rng.uniform(-.25, .25) * np.array([-d[1], d[0]])
        speed, s = rng.uniform(0.3, 1.2), -1.25
        stop, hold = (rng.uniform(-.4, .4), rng.uniform(0.3, 3)) if rng.random() < 0.4 else (9, 0)
        while s < 1.25:
            v = speed
            if s >= stop and hold > 0:
                hold, v = hold - DT, 0.0
            elif abs(s - stop) < 0.3:
                v = max(0.15, speed * abs(s - stop) / 0.3)
            s += v * DT
            i, j = ((side + d * s + HALF) / RES).astype(int)
            w = m[max(i - 2, 0):i + 3, max(j - 2, 0):j + 3]
            g.append(float(np.median(w)) if w.size else 0.0)
    return np.array(g[:n])


def fly(ground, seed=0, accel_bias=0.1, make=HeightFilter):
    """Returns the true and the estimated height."""
    rng, f = np.random.default_rng(seed), make()
    f.restart(ALT)
    bias, baro = rng.uniform(-accel_bias, accel_bias), rng.uniform(-.05, .05)
    z, v, a, last, out = ALT, 0.0, 0.0, 0.0, []
    x, P = np.array([ALT, 0.0, 0.0]), np.diag([4e-4, 1e-3, 1e-2])          # PX4: height, climb rate, bias
    F = np.array([[1, DT, 0], [0, 1, -DT], [0, 0, 1]])
    Q = np.diag([1e-8, (0.35 * DT) ** 2 * 0.1, (0.003 * DT) ** 2 * 30])
    for k, g in enumerate(ground):
        t = (k + 1) * DT
        want = 4 * (np.clip(0.95 * (ALT - x[0]), -0.6, 0.8) - x[1])
        a += (np.clip(want, -4, 4) - a) * DT / 0.1
        v += a * DT
        z += v * DT
        if z < 0.11:
            z, v = 0.11, max(v, 0.0)
        x = F @ x + [0, (a + bias + rng.normal(0, .05)) * DT, 0]
        P = F @ P @ F.T + Q
        f.predict(a + bias + rng.normal(0, .05), DT)
        h = f.update(t, max(z - g, 0.02) + rng.normal(0, .006))
        for value, sigma, vision in ((h, max(f.sigma, 0.03), True), (z + baro + rng.normal(0, .1), 3.5, False)):
            S, e = P[0, 0] + sigma ** 2, value - x[0]
            if vision and e * e > 25 * S and t - last < 5:
                continue                                                   # PX4's innovation gate
            last = t if vision else last
            K = P[:, 0] / S
            x, P = x + K * e, P - np.outer(K, P[0])
        out.append((z, h))
    return np.array(out).T


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--seeds', default='1-20')
    lo, hi = (int(q) for q in ap.parse_args().seeds.split('-'))
    maps, rows = [heightmap(n) for n in BODIES], []
    for seed in range(lo, hi + 1):
        g = course(seed, maps)
        z, h = fly(g, seed)
        rows.append((z.min(), z.max(), np.sqrt(((z - ALT) ** 2).mean()), (z - g)[g > 0.3].min(initial=9)))
        print('seed %3d   height %.2f .. %.2f m   rms %.3f m   least gap above a body %.2f m' % (seed, *rows[-1]))
    r = np.array(rows)
    print('all        height %.2f .. %.2f m   rms %.3f m   least gap above a body %.2f m'
          % (r[:, 0].min(), r[:, 1].max(), r[:, 2].mean(), r[:, 3].min()))
