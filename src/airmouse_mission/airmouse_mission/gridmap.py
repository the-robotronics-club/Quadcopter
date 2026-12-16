"""Wall map of the arena on the rulebook's 1 m x 1 m reference grid.

V[i, j]: edge on line x = i between y = j and j + 1   (i 0..N, j 0..N-1)
H[i, j]: edge on line y = j between x = i and i + 1   (i 0..N-1, j 0..N)

Each edge carries a log-odds belief: lidar returns lying on the edge vote
"wall", beams that pass through it vote "open".  Somebody standing next to the
line, or an arm across it, also returns hits on the edge.  Two things tell a
panel apart: its hits are spread along the edge, and it lets nothing through.
"""
import numpy as np

N = 15
UNKNOWN, OPEN, WALL = 0, 1, 2


def cell_name(i, j):
    """Grid reference shown to the rescue team: column letter (west to east), row number (south to north)."""
    return f'{chr(ord("A") + i)}{j + 1}'


class GridMap:
    STEP, LIMIT, DECIDE = 0.7, 7.0, 2.0
    SPREAD = 0.45              # m of an edge that hits must span; a person is about 0.36 m deep

    def __init__(self):
        self.lv = np.zeros((N + 1, N))
        self.lh = np.zeros((N, N + 1))
        self.seen = np.zeros((N, N), int)      # detector frames that covered each cell
        cx, cy = np.meshgrid(np.arange(N) + 0.5, np.arange(N) + 0.5, indexing='ij')
        self.centres = np.stack([cx.ravel(), cy.ravel()], 1)

    # -- edge beliefs -----------------------------------------------------
    @staticmethod
    def _state(logodds):
        s = np.zeros(logodds.shape, np.uint8)
        s[logodds >= GridMap.DECIDE] = WALL
        s[logodds <= -GridMap.DECIDE] = OPEN
        return s

    @property
    def V(self):
        return self._state(self.lv)

    @property
    def H(self):
        return self._state(self.lh)

    def integrate(self, origin, pts, max_range=9.0):
        """Fuse one scan.  origin (2,), pts (n, 2) beam end points in arena frame."""
        for axis, belief in ((0, self.lv), (1, self.lh)):
            o, p = np.asarray(origin, float), pts
            d = p - o
            rng = np.hypot(d[:, 0], d[:, 1])
            a, b = axis, 1 - axis                     # a: normal axis, b: along the wall
            wall, gap, clean = (np.zeros(belief.shape) for _ in range(3))
            lo, hi = np.ones(belief.shape), np.zeros(belief.shape)

            # returns that lie on a grid line and hit it at a useful angle
            line = np.rint(p[:, a])
            incidence = np.abs(d[:, a]) / np.maximum(rng, 1e-6)
            along = p[:, b]
            frac = along - np.floor(along)
            on = ((np.abs(p[:, a] - line) < 0.09) & (line >= 0) & (line <= N) & (along >= 0) & (along < N)
                  & (frac > 0.12) & (frac < 0.88) & (rng < max_range) & (incidence > 0.12))
            li, al = line[on].astype(int), along[on].astype(int)
            e = (li, al) if axis == 0 else (al, li)
            np.add.at(wall, e, 1)
            np.minimum.at(lo, e, frac[on])
            np.maximum.at(hi, e, frac[on])

            # beams that cross a grid line well before they end
            for k in range(N + 1):
                da = np.where(np.abs(d[:, a]) < 1e-9, 1e-9, d[:, a])
                t = (k - o[a]) / da
                ok = (t > 0) & (np.abs(p[:, a] - k) > 0.12) & (t < 1) & (t * rng < max_range)
                if not ok.any():
                    continue
                c = o[b] + t[ok] * d[ok, b]
                f = c - np.floor(c)
                use = (c >= 0) & (c < N) & (f > 0.12) & (f < 0.88)
                far = use & (np.abs(p[ok, a] - k) > 0.3) & (incidence[ok] > 0.12)
                for count, m in ((gap, use), (clean, far)):
                    q = c[m].astype(int)
                    np.add.at(count, (np.full(len(q), k), q) if axis == 0 else (q, np.full(len(q), k)), 1)

            through = clean >= np.maximum(3, 0.2 * wall)
            vote = np.where((wall >= 2) & (wall > gap) & (hi - lo > self.SPREAD) & ~through, 1.0,
                            np.where((gap >= 2) & ((gap > wall) | through), -1.0, 0.0))
            np.clip(belief + self.STEP * vote, -self.LIMIT, self.LIMIT, out=belief)

    # -- queries ----------------------------------------------------------
    def edge(self, i, j, d):
        """State of the edge of cell (i, j) toward direction d (0 E, 1 N, 2 W, 3 S)."""
        b = (self.lv[i + 1, j], self.lh[i, j + 1], self.lv[i, j], self.lh[i, j])[d]
        return WALL if b >= self.DECIDE else OPEN if b <= -self.DECIDE else UNKNOWN

    def unknown_edges(self):
        """(N, N) count of undecided edges around each cell."""
        v, h = (self.V == UNKNOWN).astype(int), (self.H == UNKNOWN).astype(int)
        return v[:-1] + v[1:] + h[:, :-1] + h[:, 1:]

    def visible(self, p, targets=None, margin=0.04):
        """Boolean mask: targets with line of sight from p through edges known to be open."""
        t = self.centres if targets is None else np.atleast_2d(targets).astype(float)
        p = np.asarray(p, float)
        free = np.ones(len(t), bool)
        d = t - p
        for axis, st in ((0, self.V), (1, self.H)):
            a, b = axis, 1 - axis
            lo, hi = np.minimum(t[:, a], p[a]), np.maximum(t[:, a], p[a])
            for k in range(N + 1):
                cross = (lo < k) & (hi > k)
                if not cross.any():
                    continue
                c = p[b] + (k - p[a]) / d[cross, a] * d[cross, b]
                ci = np.clip(np.floor(c).astype(int), 0, N - 1)
                f = c - np.floor(c)
                state = st[k, ci] if axis == 0 else st[ci, k]
                ok = (state == OPEN) & (f > margin) & (f < 1 - margin)
                # crossing exactly at a post is fine when the neighbours are open as well
                for side, near in ((-1, f <= margin), (1, f >= 1 - margin)):
                    if near.any():
                        cj = ci + side
                        good = (cj >= 0) & (cj < N)
                        cj = np.clip(cj, 0, N - 1)
                        s2 = st[k, cj] if axis == 0 else st[cj, k]
                        ok |= near & (state == OPEN) & good & (s2 == OPEN)
                free[cross] &= ok
        return free

    def reachable(self, start):
        """Cells connected to `start` through edges known to be open."""
        out = np.zeros((N, N), bool)
        if not (0 <= start[0] < N and 0 <= start[1] < N):
            return out
        stack = [tuple(start)]
        out[stack[0]] = True
        while stack:
            i, j = stack.pop()
            for d, (u, v) in enumerate(((i + 1, j), (i, j + 1), (i - 1, j), (i, j - 1))):
                if 0 <= u < N and 0 <= v < N and not out[u, v] and self.edge(i, j, d) == OPEN:
                    out[u, v] = True
                    stack.append((u, v))
        return out

    def label_cells(self):
        """'room' for cells inside a fully open 2 x 2 block, otherwise 'corridor' (known cells only)."""
        V, H = self.V, self.H
        room = np.zeros((N, N), bool)
        for i in range(N - 1):
            for j in range(N - 1):
                if (V[i + 1, j] == OPEN and V[i + 1, j + 1] == OPEN
                        and H[i, j + 1] == OPEN and H[i + 1, j + 1] == OPEN):
                    room[i:i + 2, j:j + 2] = True
        return room
