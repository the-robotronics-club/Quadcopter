"""Fuses survivor detections from many frames into map tags."""
import math

import numpy as np

from .gridmap import N, cell_name

MERGE = 0.95          # detections closer than this, without a wall between, are the same person
MIN_HITS = 4
MIN_WEIGHT = 4.0
MAX_SURVIVORS = 6     # rulebook upper bound


class Track:
    def __init__(self, p, w, t):
        self.sum = np.zeros(2)
        self.w = 0.0
        self.hits = 0
        self.best = 0.0
        self.first = t
        self.add(p, w, 0)

    def add(self, p, w, conf):
        self.sum = self.sum * 0.98 + np.asarray(p) * w
        self.w = self.w * 0.98 + w
        self.hits += 1
        self.best = max(self.best, conf)

    @property
    def pos(self):
        return self.sum / self.w

    @property
    def solid(self):
        """Enough evidence for a tag."""
        return self.hits >= MIN_HITS and self.w >= MIN_WEIGHT * 0.05 and self.best > 0.5

    @property
    def cell(self):
        c = np.clip(np.floor(self.pos).astype(int), 0, N - 1)
        return int(c[0]), int(c[1])


class SurvivorMap:
    def __init__(self):
        self.tracks = []
        self.partial = []           # (x, y, confidence) of people whose torso was out of view

    def add(self, grid, cam_xy, p, z, conf, t):
        """One detection: torso position p (2,), height z, camera position cam_xy."""
        p = np.asarray(p, float)
        if not (0.05 < p[0] < N - 0.05 and 0.05 < p[1] < N - 0.05 and -0.15 < z < 1.75):
            return None
        rng = math.dist(cam_xy, p)
        if rng > 5.5 or not grid.visible(cam_xy, [p], margin=0.0)[0]:
            return None
        w = conf / (0.15 + 0.12 * rng) ** 2 * 0.05      # close views dominate
        best, bd = None, MERGE
        for k in self.tracks:
            d = math.dist(k.pos, p)
            if d < bd and (d < 0.25 or grid.visible(k.pos, [p], margin=0.0)[0]):
                best, bd = k, d
        if best is None:
            best = Track(p, w, t)
            best.best = conf
            self.tracks.append(best)
        else:
            best.add(p, w, conf)
        self._merge(grid)
        return best

    def _merge(self, grid):
        for i, a in enumerate(self.tracks):
            for b in self.tracks[i + 1:]:
                if math.dist(a.pos, b.pos) < MERGE * 0.8 and grid.visible(a.pos, [b.pos], margin=0.0)[0]:
                    a.sum, a.w = a.sum + b.sum, a.w + b.w
                    a.hits, a.best, a.first = a.hits + b.hits, max(a.best, b.best), min(a.first, b.first)
                    self.tracks.remove(b)
                    return

    def known(self, p, radius=1.0):
        return any(k.solid and math.dist(k.pos, p) < radius for k in self.tracks)

    def settle(self, grid, t):
        """End of the search: anyone seen clearly but never with the torso in view is
        tagged at the middle of what was visible, which beats not reporting them."""
        left = [q for q in self.partial if q[2] > 0.6 and not self.known(q[:2])]
        added = 0
        while left and len(self.confirmed()) < MAX_SURVIVORS:
            pts = np.array([q[:2] for q in left])
            near = np.hypot(*(pts[:, None] - pts[None]).transpose(2, 0, 1)) < 0.6
            k = int(near.sum(1).argmax())
            if near[k].sum() < 8:
                break
            p = np.median(pts[near[k]], axis=0)
            track = Track(p, MIN_WEIGHT, t)
            track.hits, track.best = int(near[k].sum()), float(np.mean([left[i][2] for i in np.flatnonzero(near[k])]))
            self.tracks.append(track)
            added += 1
            left = [q for q in left if math.dist(q[:2], p) > 1.0]
        return added

    def confirmed(self):
        """Tags shown on the map, oldest first (stable numbering)."""
        ok = [k for k in self.tracks if k.solid]
        ok = sorted(ok, key=lambda k: -k.hits)[:MAX_SURVIVORS]
        return sorted(ok, key=lambda k: k.first)

    def report(self):
        return [{'id': i + 1, 'cell': list(k.cell), 'grid': cell_name(*k.cell),
                 'x': round(float(k.pos[0]), 2), 'y': round(float(k.pos[1]), 2),
                 'confidence': round(float(k.best), 2), 'views': k.hits}
                for i, k in enumerate(self.confirmed())]
