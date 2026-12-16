"""Clearance-aware path planning and smooth trajectory generation."""
import math

import cv2
import numpy as np
from skimage.graph import MCP_Geometric

from .gridmap import N, OPEN


class CostMap:
    """5 cm raster of the arena built from known-open edges and lidar obstacles."""
    RES = 0.05
    X0, Y0 = -0.5, -1.5             # raster origin; y < 0 is the launch apron
    W, HGT = 320, 340
    R_HARD = 0.29                   # ducted drone radius 0.25 m + margin
    R_WISH = 0.37                   # preferred clearance of smoothed paths (tracking errors reach 0.1 m)

    def __init__(self, entry_col):
        self.entry = entry_col
        self.obstacles = np.zeros((self.W, self.HGT), np.float32)
        self.keepout = []           # (x, y) of survivors: avoid overflying
        self.cost = None
        self.clear = None

    def index(self, p):
        p = np.asarray(p, float)
        return np.stack([np.clip((p[..., 0] - self.X0) / self.RES, 0, self.W - 1),
                         np.clip((p[..., 1] - self.Y0) / self.RES, 0, self.HGT - 1)], -1).astype(int)

    def world(self, ij):
        return (np.asarray(ij, float) + 0.5) * self.RES + [self.X0, self.Y0]

    def add_obstacles(self, origin, pts):
        """Accumulate returns that are not explained by a panel on the grid."""
        off = np.abs(pts - np.rint(pts)).min(1)
        inside = ((pts > 0.05) & (pts < N - 0.05)).all(1)
        near = np.hypot(*(pts - origin).T) < 5
        self.obstacles *= 0.995
        q = self.index(pts[(off > 0.13) & inside & near])
        if len(q):
            np.add.at(self.obstacles, (q[:, 0], q[:, 1]), 1.0)

    def rebuild(self, grid):
        """Recompute clearance and traversal cost from the current map."""
        blocked = np.zeros((self.W, self.HGT), np.uint8)
        c = lambda v, o: int(round((v - o) / self.RES))
        V, H = grid.V, grid.H
        for i in range(N + 1):
            for j in range(N):
                x = c(i, self.X0)
                y0, y1 = c(j, self.Y0), c(j + 1, self.Y0)
                if V[i, j] != OPEN:
                    blocked[max(0, x - 1):x + 1, y0:y1 + 1] = 1
                x0, x1 = c(j, self.X0), c(j + 1, self.X0)
                y = c(i, self.Y0)
                if H[j, i] != OPEN and not (i == 0 and j == self.entry):
                    blocked[x0:x1 + 1, max(0, y - 1):y + 1] = 1
        # outside the arena only the strip in front of the entry is allowed
        outside = np.zeros_like(blocked)
        outside[:, :c(0, self.Y0)] = 1
        outside[c(self.entry, self.X0):c(self.entry + 1, self.X0), c(-1.2, self.Y0):c(0, self.Y0) + 1] = 0
        outside[:c(0, self.X0)] = 1
        outside[c(N, self.X0):] = 1
        outside[:, c(N, self.Y0):] = 1
        blocked |= outside
        blocked[self.obstacles >= 3.0] = 1
        self.clear = cv2.distanceTransform(1 - blocked, cv2.DIST_L2, 5) * self.RES
        cost = 1.0 + 8.0 * np.clip((0.48 - self.clear) / 0.19, 0, 1) ** 2
        if self.keepout:
            ii, jj = np.meshgrid(np.arange(self.W), np.arange(self.HGT), indexing='ij')
            w = self.world(np.stack([ii, jj], -1))
            for x, y in self.keepout:
                d = np.hypot(w[..., 0] - x, w[..., 1] - y)
                cost += 6.0 * np.clip((0.65 - d) / 0.4, 0, 1)
        cost[self.clear < self.R_HARD] = -1
        self.cost = cost

    def _nearest_free(self, ij):
        """Closest traversable raster cell, for starts that graze an inflated wall."""
        if self.cost[ij[0], ij[1]] > 0:
            return tuple(ij)
        r = 10
        i0, j0 = max(0, ij[0] - r), max(0, ij[1] - r)
        win = self.cost[i0:ij[0] + r + 1, j0:ij[1] + r + 1] > 0
        if not win.any():
            return None
        c = np.argwhere(win) + [i0, j0]
        return tuple(c[np.argmin(((c - ij) ** 2).sum(1))])

    def solve(self, start):
        """Travel cost from `start` to everywhere.  Returns a Routes object or None."""
        s = self._nearest_free(self.index(start))
        if s is None:
            return None
        mcp = MCP_Geometric(np.where(self.cost > 0, self.cost, -1), fully_connected=True)
        costs, _ = mcp.find_costs([s])
        return Routes(self, mcp, costs * self.RES, np.asarray(start, float))


class Routes:
    def __init__(self, cmap, mcp, costs, start):
        self.cmap, self.mcp, self.costs, self.start = cmap, mcp, costs, start

    def cost_to(self, pts):
        q = self.cmap.index(pts)
        return self.costs[q[..., 0], q[..., 1]]

    def path_to(self, goal):
        """Smoothed polyline from start to goal, spaced about 5 cm; None if unreachable."""
        g = self.cmap._nearest_free(self.cmap.index(goal))
        if g is None or not np.isfinite(self.costs[g]):
            return None
        raw = self.cmap.world(np.array(self.mcp.traceback(g)))
        raw = np.vstack([self.start, raw[1:-1] if len(raw) > 2 else raw[1:], goal])
        tries = []
        for sigma in (7, 4, 2):
            p = smooth(raw, sigma)
            q = self.cmap.index(p[2:-2]) if len(p) > 6 else self.cmap.index(p)
            low = float(self.cmap.clear[q[:, 0], q[:, 1]].min())
            if low >= self.cmap.R_WISH:             # the smoothest one with a comfortable margin
                return p
            tries.append((low, p))
        low, p = max(tries, key=lambda k: k[0])     # otherwise the one that stays furthest away
        return p if low > self.cmap.R_HARD - 0.02 else resample(raw, 0.05)


def resample(p, step):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    keep = np.r_[True, np.diff(d) > 1e-9]
    p, d = p[keep], d[keep]
    if d[-1] < 1e-6:
        return np.repeat(p[:1], 2, 0)
    s = np.linspace(0, d[-1], max(2, int(d[-1] / step) + 1))
    return np.column_stack([np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])])


def smooth(raw, sigma):
    """Gaussian smoothing with fixed end points."""
    p = resample(raw, 0.05)
    n = len(p)
    if n < 5:
        return p
    k = min(3 * sigma, n - 1)
    w = np.exp(-0.5 * (np.arange(-k, k + 1) / sigma) ** 2)
    w /= w.sum()
    ext = np.vstack([2 * p[0] - p[k:0:-1], p, 2 * p[-1] - p[-2:-k - 2:-1]])   # point reflection
    out = np.column_stack([np.convolve(ext[:, c], w, 'valid') for c in (0, 1)])
    out[0], out[-1] = p[0], p[-1]
    return resample(out, 0.05)


class Follower:
    """Moves a set-point along a path with bounded speed, acceleration and cornering."""
    A_LON, A_LAT = 0.8, 0.8

    def __init__(self, pos):
        self.pos = np.array(pos, float)
        self.vel = np.zeros(2)
        self.acc = np.zeros(2)      # feed-forward for the position controller
        self.path = None
        self.s = 0.0
        self.v = 0.0

    def reverses(self, path):
        """True if switching to `path` now would demand an abrupt change of direction."""
        if path is None or self.v < 0.2 or len(path) < 2:
            return False
        d = path[min(6, len(path) - 1)] - path[0]
        n = np.hypot(*d) * np.hypot(*self.vel)
        return n > 1e-6 and float(d @ self.vel) / n < 0.6

    def set_path(self, path):
        """Replace the path; speed along the new first leg is preserved."""
        if path is None or len(path) < 2:
            self.stop()
            return
        path = resample(np.asarray(path, float), 0.05)
        d = np.diff(path, axis=0)
        seg = np.hypot(*d.T)
        self.path, self.arc = path, np.r_[0, np.cumsum(seg)]
        t = d / np.maximum(seg, 1e-9)[:, None]
        head = np.unwrap(np.arctan2(t[:, 1], t[:, 0]))
        k = np.abs(np.gradient(head)) / 0.05 if len(head) > 2 else np.zeros(len(head))
        if len(k) >= 5:
            k = np.convolve(k, np.ones(5) / 5, 'same')
        self.vmax = np.sqrt(self.A_LAT / np.maximum(k, 1e-3))
        self.tan = t
        self.s = 0.0
        self.v = max(0.0, float(self.vel @ t[0]))

    def stop(self):
        self.path = None

    @property
    def remaining(self):
        return 0.0 if self.path is None else float(self.arc[-1] - self.s)

    def ahead(self, dist):
        """Point `dist` metres further along the path."""
        if self.path is None:
            return self.pos
        s = min(self.s + dist, self.arc[-1])
        return np.array([np.interp(s, self.arc, self.path[:, c]) for c in (0, 1)])

    def step(self, dt, limit, actual):
        """Advance by dt.  `limit` caps speed; progress waits if the drone lags behind."""
        before = self.vel.copy()
        out = self._step(dt, limit, actual)
        if dt > 1e-3:
            a = np.clip((self.vel - before) / dt, -1.6, 1.6)
            self.acc += (a - self.acc) * min(1.0, dt / 0.08)
        return out

    def _step(self, dt, limit, actual):
        if self.path is None:
            speed = np.hypot(*self.vel)
            if speed > 1e-3:
                new = max(0.0, speed - self.A_LON * 1.5 * dt)
                self.vel *= new / speed
                self.pos = self.pos + self.vel * dt
            else:
                self.vel[:] = 0
            return self.pos, self.vel
        i = min(np.searchsorted(self.arc, self.s, 'right') - 1, len(self.tan) - 1)
        look = np.arange(i, min(i + 30, len(self.vmax)))
        dist = np.maximum(self.arc[look] - self.s, 0)
        v = np.sqrt(np.minimum(self.vmax[look], limit) ** 2 + 2 * self.A_LON * dist).min()
        v = min(v, limit, math.sqrt(2 * self.A_LON * max(self.remaining, 0)) + 0.02)
        lag = math.hypot(*(self.pos - actual))
        v *= float(np.clip((0.60 - lag) / 0.25, 0, 1))
        self.v += float(np.clip(v - self.v, -1.5 * self.A_LON * dt, self.A_LON * dt))
        self.s = min(self.s + self.v * dt, self.arc[-1])
        self.pos = np.array([np.interp(self.s, self.arc, self.path[:, c]) for c in (0, 1)])
        self.vel = self.tan[i] * self.v
        if self.remaining < 1e-3:
            self.vel = np.zeros(2)
            self.v = 0.0
        return self.pos, self.vel
