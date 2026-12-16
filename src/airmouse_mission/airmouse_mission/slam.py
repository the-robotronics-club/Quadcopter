"""2D lidar SLAM for a panel-built maze.

Scan-to-map Gauss-Newton on a distance field, plus a weak prior that panels lie
on the arena's modular 1 m grid.  The prior removes long-term drift and puts the
estimate directly in the organiser's reference frame.  No GPS, no ground truth.
"""
import math

import cv2
import numpy as np


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def rot2(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s], [s, c]])


class LidarSlam:
    RES = 0.025
    ORIGIN = -3.0
    SIZE = 840                      # covers -3 m .. 18 m
    CAP = 0.40                      # distance-field saturation [m]

    def __init__(self, pose):
        self.pose = np.array(pose, float)
        self.reset_map()
        self.quality = 1.0          # fraction of returns explained by the map / grid
        self.updates = 0

    def reset_map(self):
        self.hits = np.zeros((self.SIZE, self.SIZE), np.float32)
        self.field = None
        self.last_key = None

    # -- geometry ---------------------------------------------------------
    @staticmethod
    def level(ranges, angles, roll, pitch, z, mount_z=0.095, z_lo=0.12, z_hi=2.35):
        """Beam ends in the yaw-only body frame, dropping floor and net returns.

        Returns (points, finite_mask_points_for_free_space)."""
        r = np.asarray(ranges, float)
        ok = np.isfinite(r) & (r > 0.25)
        r, a = r[ok], angles[ok]
        x, y, h = r * np.cos(a), r * np.sin(a), np.full(len(r), mount_z)
        cp, sp, cr, sr = math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
        y, h = cr * y - sr * h, sr * y + cr * h
        x, h = cp * x + sp * h, -sp * x + cp * h
        good = (z + h > z_lo) & (z + h < z_hi)
        return np.stack([x[good], y[good]], 1)

    def _index(self, p):
        return (p - self.ORIGIN) / self.RES

    def _field_at(self, p):
        """Distance to the nearest mapped surface and its gradient, bilinear."""
        q = self._index(p) - 0.5
        i = np.clip(np.floor(q).astype(int), 1, self.SIZE - 3)
        f = np.clip(q - i, 0, 1)
        d, x, y = self.field, i[:, 0], i[:, 1]
        a, b, c, e = d[x, y], d[x + 1, y], d[x, y + 1], d[x + 1, y + 1]
        fx, fy = f[:, 0], f[:, 1]
        val = a*(1-fx)*(1-fy) + b*fx*(1-fy) + c*(1-fx)*fy + e*fx*fy
        gx = ((b - a)*(1-fy) + (e - c)*fy) / self.RES
        gy = ((c - a)*(1-fx) + (e - b)*fx) / self.RES
        return val, np.stack([gx, gy], 1)

    @staticmethod
    def normals(pts):
        """Unit normals from neighbouring returns; invalid ones are zero."""
        d = np.roll(pts, -2, 0) - np.roll(pts, 2, 0)
        n = np.hypot(d[:, 0], d[:, 1])
        ok = (n > 0.01) & (n < 0.6)
        out = np.zeros_like(pts)
        out[ok] = np.stack([-d[ok, 1], d[ok, 0]], 1) / n[ok, None]
        return out

    # -- update -----------------------------------------------------------
    def update(self, pts_body, predicted, grid_weight=0.35, learn=True):
        """Match one levelled scan.  predicted = prior pose from PX4's EKF motion."""
        pose = np.array(predicted, float)
        pts = pts_body
        if len(pts) < 40:
            self.quality = 0.0
            self.pose = pose
            return pose
        if len(pts) > 360:
            pts = pts[::2]
        nrm = self.normals(pts)
        explained = 0.0
        for it in range(12):
            R = rot2(pose[2])
            w = pts @ R.T
            p = w + pose[:2]
            dth = np.stack([-w[:, 1], w[:, 0]], 1)       # d p / d theta
            A, g = np.zeros((3, 3)), np.zeros(3)
            ok_any = np.zeros(len(pts), bool)

            if self.field is not None:
                d, grad = self._field_at(p)
                ok = d < self.CAP * 0.95
                s = 0.05 if it > 4 else 0.12
                wt = ok * 1.0 / (1 + (d / s) ** 2) ** 2
                J = np.column_stack([grad, (grad * dth).sum(1)])
                A += (J * wt[:, None]).T @ J
                g += (J * wt[:, None]).T @ d
                ok_any |= d < 0.08

            n = nrm @ R.T
            for ax in (0, 1):
                res = p[:, ax] - np.rint(p[:, ax])
                inside = (p > -0.2).all(1) & (p < 15.2).all(1)
                ok = (np.abs(n[:, ax]) > 0.97) & (np.abs(res) < 0.25) & inside
                wt = ok * grid_weight / (1 + (res / 0.06) ** 2) ** 2
                J = np.zeros((len(p), 3))
                J[:, ax] = 1
                J[:, 2] = dth[:, ax]
                A += (J * wt[:, None]).T @ J
                g += (J * wt[:, None]).T @ res
                ok_any |= ok & (np.abs(res) < 0.06)
            explained = ok_any.mean()

            # weak pull toward the prediction keeps unobservable directions stable
            prior = np.diag([4.0, 4.0, 4.0])
            e = pose - predicted
            e[2] = wrap(e[2])
            step = np.linalg.solve(A + prior + 1e-6 * np.eye(3), g + prior @ e)
            step[:2] = np.clip(step[:2], -0.10, 0.10)
            step[2] = np.clip(step[2], -0.08, 0.08)
            pose = pose - step
            pose[2] = wrap(pose[2])
            if np.abs(step[:2]).max() < 5e-4 and abs(step[2]) < 2e-4:
                break
        self.quality = float(explained)
        self.pose = pose
        if learn and self.quality > 0.35:
            self._learn(pts_body)
        self.updates += 1
        return pose

    def _learn(self, pts_body):
        """Insert a key scan when the drone has moved or turned enough."""
        if self.last_key is not None:
            e = self.pose - self.last_key
            if math.hypot(e[0], e[1]) < 0.10 and abs(wrap(e[2])) < 0.12 and self.updates > 20:
                return
        self.last_key = self.pose.copy()
        near = pts_body[(pts_body ** 2).sum(1) < 8.0 ** 2]
        q = self._index(near @ rot2(self.pose[2]).T + self.pose[:2]).astype(int)
        q = q[((q >= 0) & (q < self.SIZE)).all(1)]
        np.add.at(self.hits, (q[:, 0], q[:, 1]), 1.0)
        occ = (self.hits >= 2).astype(np.uint8)
        if occ.sum() < 30:
            occ = (self.hits >= 1).astype(np.uint8)
        d = cv2.distanceTransform(1 - occ, cv2.DIST_L2, 5) * self.RES
        self.field = np.minimum(d, self.CAP)
