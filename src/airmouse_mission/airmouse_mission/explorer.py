"""Decides where to fly and where to look.

Goal: every reachable cell has (a) its four edges decided by lidar and (b) its
floor covered by the survivor camera, in the shortest time, then go home.  The
layout is unknown; only cells proven reachable are ever flown through.
"""
import math

import numpy as np

from .gridmap import N
from .slam import wrap

HALF_FOV = math.radians(33)        # usable half angle (camera: 43.5 deg)
CENTRED = math.radians(15)         # somebody half seen must be put in the middle of the picture
NEAR, FAR = 0.80, 4.6              # floor of a cell is inside the image between these distances
LOOKS = 3                          # detector frames needed before a cell counts as searched


class Explorer:
    def __init__(self, grid, entry):
        self.grid = grid
        self.entry = entry
        self.given_up = np.zeros((N, N), bool)
        self.failed = {}            # (viewpoint, cell index) pairs that did not work
        self.arrived = None         # time the current viewpoint was reached
        self.goal = None
        self.yaw = math.pi / 2
        self.target = grid.centres.copy()      # where to point the camera for each cell
        self.half_fov = np.full(N * N, HALF_FOV)
        self.hints = {}                        # cell -> (times reopened, last time)

    def hint(self, p, now):
        """Somebody is partly visible near p but cannot be located yet: reopen that
        cell and aim at p.  Bounded, so a false alarm costs a few looks at most."""
        i, j = (int(np.clip(np.floor(q), 0, N - 1)) for q in p)
        count, last = self.hints.get((i, j), (0, -1e9))
        if count >= 4 or now - last < 3.0:
            return False
        self.hints[i, j] = (count + 1, now)
        self.target[i * N + j] = p
        self.half_fov[i * N + j] = CENTRED
        self.grid.seen[i, j] = 0
        self.given_up[i, j] = False
        self.failed = {k: v for k, v in self.failed.items() if k[1] != i * N + j}
        return True

    # -- coverage ---------------------------------------------------------
    def cover(self, x, y, yaw):
        """Credit the cells inside one processed detector frame."""
        d = self.target - [x, y]
        r = np.hypot(*d.T)
        b = np.abs(wrap(np.arctan2(d[:, 1], d[:, 0]) - yaw))
        m = (r > NEAR) & (r < FAR) & (b < self.half_fov)
        if m.any():
            idx = np.flatnonzero(m)
            vis = self.grid.visible((x, y), self.target[idx])
            self.grid.seen.ravel()[idx[vis]] += 1

    def todo(self):
        """Cells in the known-reachable area that still need to be searched or mapped."""
        reach = self.grid.reachable(self.entry)
        need = (self.grid.seen < LOOKS) | (self.grid.unknown_edges() > 0)
        return reach & need & ~self.given_up, reach

    def progress(self):
        """Completed fraction, counting the whole arena as the denominator until proven smaller."""
        done = (self.grid.seen >= LOOKS) & (self.grid.unknown_edges() == 0)
        return float((done | self.given_up).sum()) / (N * N)

    # -- target selection ---------------------------------------------------
    def choose(self, routes, home_cost, reach, todo):
        """Best viewpoint cell: cheap to reach, sees much, and leaves no stragglers behind."""
        cells = np.argwhere(reach)
        c = self.grid.centres[cells[:, 0] * N + cells[:, 1]]
        cost = routes.cost_to(c)
        ok = np.isfinite(cost) & (cost < 1e6)
        cells, c, cost = cells[ok], c[ok], cost[ok]
        if not len(cells):
            return None
        order = np.argsort(cost)
        look = np.flatnonzero((todo & (self.grid.seen < LOOKS)).ravel())
        probe = np.flatnonzero((todo & (self.grid.unknown_edges() > 0)).ravel())
        best, best_u, best_cost = None, -1e9, 0.0
        for k in order:
            if best is not None and cost[k] > best_cost + 9.0:
                break
            here = tuple(int(q) for q in cells[k])
            gain = len(self.gains(here, look, probe))
            if gain == 0:
                continue
            u = -cost[k] + 0.35 * min(gain, 6) + 0.10 * home_cost[here]
            if here == self.goal:
                u += 0.8                      # hysteresis
            if u > best_u:
                best, best_u, best_cost = here, u, cost[k]
        self.goal = best
        return best

    def gains(self, here, look, probe):
        """Indices of the unfinished cells that hovering at cell `here` would resolve."""
        p = np.array(here) + 0.5
        out = []
        for idx, near, far in ((look, NEAR, FAR), (probe, -1.0, 1.3)):
            if not len(idx):
                continue
            c = (self.target if near > 0 else self.grid.centres)[idx]
            r = np.hypot(*(c - p).T)
            m = (r > near) & (r < far)
            if m.any():
                m[m] = self.grid.visible(p, c[m])
            out += [int(q) for q in idx[m] if (here, int(q)) not in self.failed]
        return out

    def waiting(self, now, at_goal, todo, patience=4.0):
        """Bookkeeping at a viewpoint: after `patience` seconds without success, mark the
        view as useless so another is tried; abandon a cell after three failed views."""
        if not at_goal or self.goal is None:
            self.arrived = None
            return
        if self.arrived is None:
            self.arrived = now
        elif now - self.arrived > patience:
            look = np.flatnonzero((todo & (self.grid.seen < LOOKS)).ravel())
            probe = np.flatnonzero((todo & (self.grid.unknown_edges() > 0)).ravel())
            for q in set(self.gains(self.goal, look, probe)):
                self.failed[(self.goal, q)] = now
                if sum(1 for (_, c) in self.failed if c == q) >= 3:
                    self.given_up.ravel()[q] = True
            self.arrived = None
            self.goal = None

    # -- gaze -------------------------------------------------------------
    def look(self, p, path_yaw, todo, dt, rate=math.radians(110)):
        """Yaw set-point that sweeps unsearched cells into view while flying.

        Returns (yaw, pending) with pending = unsearched cells visible from here."""
        idx = np.flatnonzero((todo & (self.grid.seen < LOOKS)).ravel())
        want, pending = path_yaw, 0
        if len(idx):
            d = self.target[idx] - p
            r = np.hypot(*d.T)
            m = (r > NEAR * 0.97) & (r < FAR)
            if m.any():
                m[m] = self.grid.visible(p, self.target[idx][m])
            if m.any():
                brg = np.arctan2(d[m, 1], d[m, 0])
                half = self.half_fov[idx][m]
                w = np.where(half < HALF_FOV, 4.0, 1.0) / (0.6 + r[m])
                cand = np.r_[brg, path_yaw if path_yaw is not None else self.yaw, self.yaw]
                off = np.abs(wrap(cand[:, None] - brg[None]))
                score = (w * (off < half * 0.8)).sum(1)
                # Turning costs time in flight.  At a viewpoint it must only break ties, or a
                # cell behind the drone is never looked at (its weight can be as low as 0.19).
                turn = 0.20 if path_yaw is not None else 0.04
                score = score - turn * np.abs(wrap(cand - self.yaw))
                if path_yaw is not None:
                    score = score - 0.10 * np.abs(wrap(cand - path_yaw))
                want = float(cand[np.argmax(score)])
                pending = int((r[m] < 2.6).sum())
        if want is not None:
            e = wrap(want - self.yaw)
            self.yaw = wrap(self.yaw + float(np.clip(e, -rate * dt, rate * dt)))
        return self.yaw, pending
