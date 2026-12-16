#!/usr/bin/env python3
"""Fast 2D trials of the mapping / exploration code (no Gazebo, no PX4).

Runs the same GridMap, CostMap, Follower and Explorer classes as the real drone
against generated arenas with an ideal lidar, and reports time and correctness.
    python3 offline_trials.py --seeds 1-20 [--plot out.png]
"""
import argparse
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', 'airmouse_gazebo', 'scripts')]
from airmouse_mission.explorer import Explorer                   # noqa: E402
from airmouse_mission.gridmap import N, OPEN, WALL, GridMap      # noqa: E402
from airmouse_mission.planner import CostMap, Follower           # noqa: E402
from airmouse_mission.slam import wrap                           # noqa: E402
import generate_arena as ga                                      # noqa: E402


def raycast(V, H, columns, p, beams=360, far=12.0):
    """Ideal scan against the true wall grid."""
    a = np.linspace(-math.pi, math.pi, beams, endpoint=False) + 0.003
    d = np.stack([np.cos(a), np.sin(a)], 1)
    best = np.full(beams, far)
    for axis, W in ((0, V), (1, H)):
        for k in range(N + 1):
            t = (k - p[axis]) / d[:, axis]
            c = p[1 - axis] + t * d[:, 1 - axis]
            ok = (t > 1e-6) & (c >= 0) & (c < N)
            ci = np.clip(c.astype(int), 0, N - 1)
            w = W[k, ci] if axis == 0 else W[ci, k]
            best = np.where(ok & w & (t < best), t, best)
    for x, y, r in columns:
        m = np.array([x, y]) - p
        b = d @ m
        disc = b * b - (m @ m - r * r)
        t = np.where(disc > 0, b - np.sqrt(np.maximum(disc, 0)), far)
        best = np.where((t > 0) & (t < best), t, best)
    hit = best < far
    return p + d[hit] * best[hit, None]


def trial(seed, vmax=1.2, verbose=False):
    a = ga.Arena(seed)
    V, H = np.array(a.V), np.array(a.H)
    cols = a.columns + [(s['x'], s['y'], 0.2) for s in a.survivors if 'standing' in s['model']]
    g = GridMap()
    g.lh[a.entry[0], 0] = -GridMap.LIMIT
    cm = CostMap(a.entry[0])
    ex = Explorer(g, tuple(a.entry))
    pos = np.array([a.entry[0] + .5, -.6])
    fol = Follower(pos)
    dt, t, n, trail, worst, dist = 1/20, 0.0, 0, [pos.copy()], 9.0, 0.0
    state, next_plan, frames = 'enter', 0.0, []
    fol.set_path(np.array([pos, [pos[0], .5]]))
    home = np.array([a.entry[0] + .5, .5])
    cpu = 0.0
    while t < 1800:
        if n % 2 == 0:
            pts = raycast(V, H, cols, pos)
            g.integrate(pos, pts)
            cm.add_obstacles(pos, pts)
            frames.append((t, pos.copy(), ex.yaw))
            if len(frames) > 2:                      # detector latency
                _, p0, y0 = frames.pop(0)
                ex.cover(p0[0], p0[1], y0)
        todo, reach = ex.todo()
        if state == 'enter' and fol.remaining < 0.1:
            state = 'explore'
        if state == 'explore' and t >= next_plan:
            c0 = time.perf_counter()
            cm.rebuild(g)
            routes = cm.solve(fol.pos)
            hm = cm.solve(home)
            hc = hm.cost_to(g.centres).reshape(N, N)
            goal = ex.choose(routes, np.where(np.isfinite(hc), hc, 0), reach, todo) if todo.any() else None
            if goal is None:
                state = 'return'
                fol.set_path(routes.path_to(home))
            else:
                gp = np.array(goal) + .5
                if np.hypot(*(gp - fol.pos)) > .08:
                    fol.set_path(routes.path_to(gp))
            ex.waiting(t, goal is not None and np.hypot(*(np.array(goal) + .5 - pos)) < .15, todo)
            next_plan = t + .5
            cpu += time.perf_counter() - c0
        if state == 'return' and fol.remaining < .05:
            break
        ahead = fol.ahead(.5) - pos
        py = math.atan2(ahead[1], ahead[0]) if np.hypot(*ahead) > .15 else None
        yaw, pending = ex.look(pos, py, todo, dt)
        lim = vmax if pending == 0 else 0.55
        new, _ = fol.step(dt, lim, pos)
        dist += np.hypot(*(new - pos))
        pos = new.copy()
        # true clearance to any wall segment
        for axis, W in ((0, V), (1, H)):
            k = int(round(pos[axis]))
            c = int(np.clip(pos[1 - axis], 0, N - 1))
            if pos[1] > 0 and 0 <= k <= N and (W[k, c] if axis == 0 else W[c, k]):
                worst = min(worst, abs(pos[axis] - k))
        trail.append(pos.copy())
        t += dt
        n += 1
    ev = (np.where(V, WALL, OPEN) == g.V)
    eh = (np.where(H, WALL, OPEN) == g.H)
    cells = ev[:-1] & ev[1:] & eh[:, :-1] & eh[:, 1:]
    seen = [g.seen[tuple(s['cell'])] >= 2 for s in a.survivors]
    print(f'seed {seed:3d}: {t:5.0f} s  {dist:5.0f} m  cells {cells.sum()}/225  survivor cells seen {sum(seen)}/6'
          f'  given up {ex.given_up.sum()}  min wall dist {worst:.2f}  plan {cpu:.1f} s', flush=True)
    return t, cells.sum(), sum(seen), worst, a, np.array(trail), g


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--seeds', default='1-8')
    p.add_argument('--vmax', type=float, default=1.2)
    p.add_argument('--plot')
    o = p.parse_args()
    lo, _, hi = o.seeds.partition('-')
    res = [trial(s, o.vmax) for s in range(int(lo), int(hi or lo) + 1)]
    t = np.array([r[0] for r in res])
    print(f'mean {t.mean():.0f} s  max {t.max():.0f} s  all cells mapped: {sum(r[1] == 225 for r in res)}/{len(res)}'
          f'  all survivors seen: {sum(r[2] == 6 for r in res)}/{len(res)}')
    if o.plot:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        *_, a, tr, g = res[-1]
        for i in range(N + 1):
            for j in range(N):
                if a.V[i][j]:
                    plt.plot([i, i], [j, j + 1], 'k')
                if a.H[j][i]:
                    plt.plot([j, j + 1], [i, i], 'k')
        plt.scatter(tr[:, 0], tr[:, 1], c=np.arange(len(tr)), s=2, cmap='turbo')
        for s in a.survivors:
            plt.plot(s['x'], s['y'], 'r*')
        plt.axis('equal')
        plt.savefig(o.plot, dpi=110)


if __name__ == '__main__':
    main()
