"""
Choose where to fly next so that the camera sees every reachable place.

The lidar maps rooms the camera has never looked into, so classic frontier
exploration would finish early and miss survivors. Here a target is any free
space the camera has not seen, or any frontier with the unknown. No ROS
dependencies.
"""

import math

import cv2
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

UNKNOWN, FREE, OCCUPIED = 0, 1, 2


class Explorer:
    """Coverage planner on a fixed grid centred on the takeoff point."""

    def __init__(self, home, arena, resolution=0.05, robot_radius=0.4,
                 camera_fov=1.0, camera_range=3.0, camera_min_range=0.6, looks=6):
        self.home = home
        self.resolution = resolution
        self.robot_radius = robot_radius
        self.camera_fov = camera_fov
        self.camera_range = camera_range
        self.camera_min_range = camera_min_range
        self.looks = looks
        reach = math.hypot(max(abs(arena[0]), abs(arena[1])),
                           max(abs(arena[2]), abs(arena[3]))) + 0.5
        self.size = int(2 * reach / resolution)
        self.origin = (home[0] - reach, home[1] - reach)
        shape = (self.size, self.size)
        self.state = np.zeros(shape, np.uint8)      # indexed [ix, iy]
        self.look_count = np.zeros(shape, np.uint8)
        self.blocked = np.zeros(shape, bool)        # targets given up on
        centres = (np.arange(self.size) + 0.5) * resolution
        dx = centres[:, None] + self.origin[0] - home[0]
        dy = centres[None, :] + self.origin[1] - home[1]
        c, s = math.cos(home[2]), math.sin(home[2])
        forward, left = c * dx + s * dy, -s * dx + c * dy
        self.arena = ((forward > arena[0]) & (forward < arena[1])
                      & (left > arena[2]) & (left < arena[3]))
        self.target = None
        self.seen_at_retry = 0

    def cell(self, x, y):
        """Return the grid index of a map point."""
        return (int(math.floor((x - self.origin[0]) / self.resolution)),
                int(math.floor((y - self.origin[1]) / self.resolution)))

    def point(self, cell):
        """Return the map point at a cell's centre."""
        return (self.origin[0] + (cell[0] + 0.5) * self.resolution,
                self.origin[1] + (cell[1] + 0.5) * self.resolution)

    def update_map(self, data, width, height, resolution, origin_x, origin_y):
        """Resample a ROS occupancy grid, whose size and origin may change."""
        grid = np.asarray(data, np.int16).reshape(height, width)
        rows, columns = np.nonzero(grid >= 0)
        values = grid[rows, columns]
        ix = np.floor((columns + 0.5) * resolution / self.resolution
                      + (origin_x - self.origin[0]) / self.resolution).astype(int)
        iy = np.floor((rows + 0.5) * resolution / self.resolution
                      + (origin_y - self.origin[1]) / self.resolution).astype(int)
        ok = (ix >= 0) & (ix < self.size) & (iy >= 0) & (iy < self.size)
        ix, iy, values = ix[ok], iy[ok], values[ok]
        self.state[:] = UNKNOWN
        free = values < 50
        self.state[ix[free], iy[free]] = FREE
        self.state[ix[~free], iy[~free]] = OCCUPIED
        # Distant lidar beams leave gaps between them. Fill unknown cells that
        # are mostly surrounded by free ones, or they block every line of sight.
        for _ in range(3):
            count = cv2.boxFilter((self.state == FREE).astype(np.float32), -1, (3, 3),
                                  normalize=False)
            self.state[(self.state == UNKNOWN) & (count >= 4.5)] = FREE

    def _visible(self, x, y, yaw, fov, near, far, beams):
        """Return the free cells in view as index arrays; walls block."""
        angles = yaw + np.linspace(-fov / 2, fov / 2, beams)
        ranges = np.arange(0.0, far, self.resolution)
        ix = np.floor((x - self.origin[0] + np.cos(angles)[:, None] * ranges)
                      / self.resolution).astype(int)
        iy = np.floor((y - self.origin[1] + np.sin(angles)[:, None] * ranges)
                      / self.resolution).astype(int)
        inside = (ix >= 0) & (ix < self.size) & (iy >= 0) & (iy < self.size)
        ix, iy = np.clip(ix, 0, self.size - 1), np.clip(iy, 0, self.size - 1)
        clear = np.logical_and.accumulate(inside & (self.state[ix, iy] == FREE), axis=1)
        clear &= ranges >= near
        return ix[clear], iy[clear]

    def mark_seen(self, x, y, yaw):
        """
        Record one camera frame taken from this pose.

        A place only counts as seen after several frames: a glimpse while
        turning is too short for the detector to confirm a survivor.
        """
        ix, iy = self._visible(x, y, yaw, self.camera_fov, self.camera_min_range,
                               self.camera_range, 150)
        glimpsed = np.zeros_like(self.blocked)
        glimpsed[ix, iy] = True         # one count per cell, however many rays hit it
        self.look_count[glimpsed & (self.look_count < 255)] += 1

    @property
    def seen(self):
        """Return the mask of cells that have had a proper look."""
        return self.look_count >= self.looks

    def _targets(self):
        free = (self.state == FREE) & self.arena
        unknown = (self.state == UNKNOWN) & self.arena
        beside = np.zeros_like(unknown)
        beside[1:] |= unknown[:-1]
        beside[:-1] |= unknown[1:]
        beside[:, 1:] |= unknown[:, :-1]
        beside[:, :-1] |= unknown[:, 1:]
        return ((free & ~self.seen) | (free & beside)) & ~self.blocked, free & beside

    def _distances(self, start):
        """Flood fill travel distance (cells) through space the drone fits in."""
        occupied = (self.state == OCCUPIED).astype(np.uint8)
        clearance = cv2.distanceTransform(1 - occupied, cv2.DIST_L2, 5) * self.resolution
        passable = (self.state == FREE) & (clearance >= self.robot_radius)
        distance = np.full(self.state.shape, -1, np.int32)
        if not passable[start]:
            # Start from the nearest passable cell if hovering close to a wall.
            near = np.argwhere(passable)
            if len(near) == 0:
                return distance, clearance
            gaps = np.hypot(*(near - start).T)
            if gaps.min() * self.resolution > 0.6:
                return distance, clearance
            start = tuple(near[gaps.argmin()])
        index = np.cumsum(passable).reshape(passable.shape) - 1
        ahead, beside = passable[1:] & passable[:-1], passable[:, 1:] & passable[:, :-1]
        a = np.concatenate([index[:-1][ahead], index[:, :-1][beside]])
        b = np.concatenate([index[1:][ahead], index[:, 1:][beside]])
        count = int(passable.sum())
        graph = csr_matrix((np.ones(len(a), np.float32), (a, b)), shape=(count, count))
        steps = dijkstra(graph, directed=False, indices=index[start], unweighted=True)
        distance[passable] = np.where(np.isfinite(steps), steps, -1)
        return distance, clearance

    def _viewpoints(self, cells, reachable, distance):
        """
        Return (aim point, ix, iy) of reachable cells that can see a cluster.

        The middle member is the most informative aim, but nothing may be able
        to see it, so fall back to members spread over the cluster.
        """
        middle = cells.mean(axis=0)
        order = np.argsort(np.hypot(*(cells - middle).T))
        for i in order[np.linspace(0, len(order) - 1, min(12, len(order))).astype(int)]:
            aim = self.point(cells[i])
            ix, iy = self._visible(*aim, 0.0, 2 * math.pi, self.camera_min_range,
                                   min(distance, self.camera_range), 180)
            ok = reachable[ix, iy]
            if ok.any():
                return aim, ix[ok], iy[ok]
        return None

    def retry_blocked(self):
        """
        Give abandoned targets another chance; return False if that is pointless.

        It is pointless when nothing new was seen since the previous time.
        """
        seen = int((self.seen & (self.state == FREE)).sum())
        if (seen - self.seen_at_retry) * self.resolution ** 2 < 0.5 or not self.blocked.any():
            return False
        self.seen_at_retry = seen
        self.blocked[:] = False
        return True

    def next_goal(self, x, y, min_cells=100, min_frontier=10):
        """Return (x, y, yaw) of the next viewpoint, or None when finished."""
        start = self.cell(x, y)
        targets, frontier = self._targets()
        count, labels, stats, _ = cv2.connectedComponentsWithStats(
            targets.astype(np.uint8), connectivity=8)
        distance, clearance = self._distances(start)
        reachable = distance >= 0
        self.target = None
        best = None
        edge = np.bincount(labels[frontier], minlength=count)
        for label in range(1, count):
            # Small leftovers of unseen floor are noise. Small frontiers are
            # not: a sparse map breaks the way onwards into short pieces.
            large = stats[label, cv2.CC_STAT_AREA] >= min_cells
            if not large and edge[label] < min_frontier:
                continue
            cells = np.argwhere(labels == label)
            # Go right up to a frontier; looking from afar does not map it.
            view = self._viewpoints(cells, reachable, 2.5 if large else 1.2)
            if view is None:
                continue
            (ax, ay), ix, iy = view
            # Prefer near viewpoints with some room around them.
            cost = (distance[ix, iy] * self.resolution
                    + 6.0 * np.maximum(0.0, 0.7 - clearance[ix, iy]))
            i = int(cost.argmin())
            area = len(cells) * self.resolution ** 2
            score = cost[i] - 0.2 * math.sqrt(area)
            if best is None or score < best[0]:
                best = (score, (ix[i], iy[i]), (ax, ay), cells)
        if best is None:
            return None
        _, view, (ax, ay), cells = best
        gx, gy = self.point(view)
        # Only the patch being aimed at is the target. The cluster can be the
        # whole map, and giving up on it must not end the search.
        offsets = (cells - np.array(self.cell(ax, ay))) * self.resolution
        self.target = cells[np.hypot(*offsets.T) < 0.8]
        return gx, gy, math.atan2(ay - gy, ax - gx)

    def target_done(self):
        """Return True once most of the current target has been seen."""
        if self.target is None:
            return True
        remaining = self._targets()[0][self.target[:, 0], self.target[:, 1]]
        return remaining.mean() < 0.25

    def give_up_on_target(self):
        """Stop proposing the current target (unreachable or never resolves)."""
        if self.target is not None:
            self.blocked[self.target[:, 0], self.target[:, 1]] = True
            self.target = None

    def coverage(self):
        """Return the fraction of known free arena space the camera has seen."""
        free = (self.state == FREE) & self.arena
        total = int(free.sum())
        return float((free & self.seen).sum()) / total if total else 0.0
