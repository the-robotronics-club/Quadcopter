"""2D lidar scan-to-map matching (point-to-line ICP). No ROS dependencies."""

import math

import numpy as np
from scipy.spatial import cKDTree


def transform(points, pose):
    """Move Nx2 points from the body frame into the map frame."""
    c, s = math.cos(pose[2]), math.sin(pose[2])
    return points @ np.array([[c, s], [-s, c]]) + pose[:2]


def wrap(angle):
    """Wrap an angle to [-pi, pi)."""
    return (angle + math.pi) % (2 * math.pi) - math.pi


def scan_normals(points, span=3, max_gap=0.25):
    """Estimate a surface normal per beam; return (normals, valid mask)."""
    n = len(points)
    if n < 2 * span + 1:
        return np.zeros((n, 2)), np.zeros(n, bool)
    before, after = np.roll(points, span, axis=0), np.roll(points, -span, axis=0)
    tangent = after - before
    length = np.linalg.norm(tangent, axis=1)
    bend = np.linalg.norm((after + before) / 2 - points, axis=1)
    valid = (length > 1e-3) & (length < 2 * span * max_gap) & (bend < 0.04)
    tangent = tangent / np.maximum(length, 1e-6)[:, None]
    return np.stack([-tangent[:, 1], tangent[:, 0]], axis=1), valid


class ScanMatcher:
    """
    Track a planar pose by matching each scan to an accumulated point map.

    Matching against the whole map rather than the previous scan keeps drift
    bounded whenever the drone can see somewhere it has already been.
    """

    def __init__(self, keyframe_distance=0.3, keyframe_angle=0.25, spacing=0.04,
                 max_points=40000, min_inliers=0.5):
        self.keyframe_distance = keyframe_distance
        self.keyframe_angle = keyframe_angle
        self.spacing = spacing
        self.max_points = max_points
        self.min_inliers = min_inliers
        self.pose = np.zeros(3)
        self.velocity = np.zeros(3)      # map frame, per second
        self.covariance = np.diag([1e-4, 1e-4, 1e-4])
        self.keyframe = None
        self.points = np.empty((0, 2))
        self.normals = np.empty((0, 2))
        self.tree = None

    def update(self, points, dt):
        """Process one body-frame scan. Return False if the match is not trustworthy."""
        normals, valid = scan_normals(points)
        points, normals = points[valid], normals[valid]
        if len(points) < 30:
            return False
        if self.tree is None:
            self._insert(points, normals)
            return True
        dt = min(max(dt, 1e-3), 0.5)
        predicted = self.pose + self.velocity * dt
        result = self._match(points, normals, predicted)
        if result is None:
            self.velocity *= 0.5
            return False
        pose, self.covariance = result
        step = pose - self.pose
        step[2] = wrap(step[2])
        self.velocity = 0.5 * self.velocity + 0.5 * step / dt
        self.pose = np.array([pose[0], pose[1], wrap(pose[2])])
        moved = self.pose - self.keyframe
        if (math.hypot(moved[0], moved[1]) > self.keyframe_distance
                or abs(wrap(moved[2])) > self.keyframe_angle):
            self._insert(points, normals)
        return True

    def _match(self, points, normals, pose):
        pose = pose.copy()
        prior = pose.copy()
        # A weak motion prior only matters where geometry gives no constraint,
        # such as along a long featureless corridor.
        prior_information = np.diag([5.0, 5.0, 5.0])
        information = prior_information
        residual = np.zeros(1)
        inliers = 0.0
        for iteration in range(20):
            reach = max(0.08, 0.5 * 0.7 ** iteration)
            c, s = math.cos(pose[2]), math.sin(pose[2])
            world = transform(points, pose)
            world_normals = normals @ np.array([[c, s], [-s, c]])
            distance, index = self.tree.query(world, distance_upper_bound=reach)
            ok = np.isfinite(distance)
            ok[ok] &= np.abs(np.sum(
                world_normals[ok] * self.normals[index[ok]], axis=1)) > 0.8
            inliers = ok.mean()
            if ok.sum() < 30:
                return None
            n = self.normals[index[ok]]
            residual = np.sum((world[ok] - self.points[index[ok]]) * n, axis=1)
            arm = world[ok] - pose[:2]
            jacobian = np.column_stack(
                [n[:, 0], n[:, 1], n[:, 1] * arm[:, 0] - n[:, 0] * arm[:, 1]])
            weight = 1.0 / np.maximum(1.0, np.abs(residual) / 0.03)
            weighted = jacobian * weight[:, None]
            information = weighted.T @ jacobian + prior_information
            offset = pose - prior
            gradient = weighted.T @ residual + prior_information @ offset
            step = -np.linalg.solve(information, gradient)
            pose += step
            if iteration > 5 and np.abs(step).max() < 1e-4:
                break
        if inliers < self.min_inliers:
            return None
        variance = max(float(np.mean(residual ** 2)), 1e-4)
        # Neighbouring beams are correlated, so do not trust them all equally.
        return pose, np.linalg.inv(information) * variance * 20.0

    def _insert(self, points, normals):
        c, s = math.cos(self.pose[2]), math.sin(self.pose[2])
        world = transform(points, self.pose)
        world_normals = normals @ np.array([[c, s], [-s, c]])
        # Thin the scan, then keep only points the map does not have yet.
        _, first = np.unique(np.round(world / self.spacing).astype(int), axis=0,
                             return_index=True)
        world, world_normals = world[first], world_normals[first]
        if self.tree is not None:
            distance, index = self.tree.query(world, distance_upper_bound=self.spacing * 2)
            new = ~np.isfinite(distance)
            known = ~new
            # Both faces of a thin wall are close together but face apart.
            new[known] = np.abs(np.sum(
                world_normals[known] * self.normals[index[known]], axis=1)) < 0.7
            world, world_normals = world[new], world_normals[new]
        self.points = np.vstack([self.points, world])[-self.max_points:]
        self.normals = np.vstack([self.normals, world_normals])[-self.max_points:]
        self.tree = cKDTree(self.points)
        self.keyframe = self.pose.copy()
