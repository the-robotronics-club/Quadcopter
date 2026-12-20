"""Arena grid labelling. No ROS dependencies."""

import math


def to_start_frame(x, y, home):
    """Convert a map point into the start frame (x forward, y left of the entry)."""
    dx, dy = x - home[0], y - home[1]
    c, s = math.cos(home[2]), math.sin(home[2])
    return c * dx + s * dy, -s * dx + c * dy


def column_name(index):
    """Return spreadsheet-style letters: 0 -> A, 25 -> Z, 26 -> AA."""
    name = ''
    index += 1
    while index > 0:
        index, remainder = divmod(index - 1, 26)
        name = chr(ord('A') + remainder) + name
    return name


def grid_label(x, y, home, arena, cell):
    """
    Name the grid box of a map point, e.g. 'B3', or None outside the arena.

    Seen from the entry looking in, columns run A, B, C... left to right and
    rows run 1, 2, 3... away from the entry. arena is (x_min, x_max, y_min,
    y_max) in the start frame.
    """
    forward, left = to_start_frame(x, y, home)
    x_min, x_max, y_min, y_max = arena
    if not (x_min <= forward <= x_max and y_min <= left <= y_max):
        return None
    column = min(int((y_max - left) / cell), math.ceil((y_max - y_min) / cell) - 1)
    row = min(int((forward - x_min) / cell), math.ceil((x_max - x_min) / cell) - 1)
    return f'{column_name(column)}{row + 1}'


class SurvivorList:
    """Merge repeated sightings into distinct survivors."""

    def __init__(self, merge_distance=0.9, confirm=4, limit=6):
        self.merge_distance = merge_distance
        self.confirm = confirm
        self.limit = limit
        self.tracks = []

    def add(self, x, y):
        """Add one sighting; return its track."""
        nearest = min(self.tracks, default=None,
                      key=lambda t: math.hypot(t['x'] - x, t['y'] - y))
        if (nearest is None
                or math.hypot(nearest['x'] - x, nearest['y'] - y) > self.merge_distance):
            nearest = {'x': x, 'y': y, 'hits': 0}
            self.tracks.append(nearest)
        nearest['hits'] += 1
        gain = 1.0 / min(nearest['hits'], 30)
        nearest['x'] += gain * (x - nearest['x'])
        nearest['y'] += gain * (y - nearest['y'])
        return nearest

    def confirmed(self):
        """Return the best-supported survivors, at most `limit`, in order found."""
        ready = [t for t in self.tracks if t['hits'] >= self.confirm]
        best = sorted(ready, key=lambda t: -t['hits'])[:self.limit]
        return [t for t in ready if any(t is b for b in best)]
