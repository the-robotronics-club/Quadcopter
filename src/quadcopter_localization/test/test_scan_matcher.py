"""Check scan matching against a synthetic maze with known motion."""

import math

import numpy as np

from quadcopter_localization.scan_matcher import ScanMatcher, wrap

WALLS = [((-1, -5), (9, -5)), ((9, -5), (9, 3)), ((9, 3), (-1, 3)), ((-1, 3), (-1, -5)),
         ((1, -3), (1, 1)), ((3, -5), (3, -1)), ((5, -1), (5, 3)), ((5, -3), (9, -3))]


def scan(pose, rng, beams=720, noise=0.01):
    """Ray cast a noisy lidar scan; return body-frame points."""
    angles = np.linspace(-math.pi, math.pi, beams, endpoint=False)
    heading = angles + pose[2]
    d = np.stack([np.cos(heading), np.sin(heading)], axis=1)
    best = np.full(beams, np.inf)
    for a, b in WALLS:
        a, e = np.array(a, float), np.subtract(b, a).astype(float)
        denominator = d[:, 0] * e[1] - d[:, 1] * e[0]
        with np.errstate(divide='ignore', invalid='ignore'):
            t = ((a[0] - pose[0]) * e[1] - (a[1] - pose[1]) * e[0]) / denominator
            u = ((a[0] - pose[0]) * d[:, 1] - (a[1] - pose[1]) * d[:, 0]) / denominator
        hit = (t > 0) & (u >= 0) & (u <= 1)
        best[hit] = np.minimum(best[hit], t[hit])
    ok = best < 12
    r = best[ok] + rng.normal(0, noise, ok.sum())
    return np.stack([r * np.cos(angles[ok]), r * np.sin(angles[ok])], axis=1)


def test_tracks_a_flight_through_the_maze():
    """Fly 10 m with turns and end within a few centimetres."""
    rng = np.random.default_rng(0)
    matcher, pose = ScanMatcher(), np.zeros(3)
    assert matcher.update(scan(pose, rng), 0.1)
    # (forward speed, yaw rate, steps): north, then east, then south
    legs = [(0, 0.7, 22), (0.8, 0, 25), (0, -0.7, 22), (0.8, 0, 47),
            (0, -0.7, 22), (0.8, 0, 45)]
    worst = 0.0
    for speed, yaw_rate, steps in legs:
        for _ in range(steps):
            pose[2] = wrap(pose[2] + yaw_rate * 0.1)
            pose[0] += speed * 0.1 * math.cos(pose[2])
            pose[1] += speed * 0.1 * math.sin(pose[2])
            assert matcher.update(scan(pose, rng), 0.1)
            worst = max(worst, float(np.hypot(*(matcher.pose - pose)[:2])))
            assert abs(wrap(matcher.pose[2] - pose[2])) < 0.03
    assert worst < 0.08


def test_rejects_an_unrelated_scan():
    """Report failure instead of inventing a pose."""
    rng = np.random.default_rng(1)
    matcher = ScanMatcher()
    matcher.update(scan(np.zeros(3), rng), 0.1)
    angle = np.linspace(0, 2 * math.pi, 400)
    circle = np.stack([0.6 * np.cos(angle) + 0.1, 0.6 * np.sin(angle)], axis=1)
    before = matcher.pose.copy()
    assert not matcher.update(circle, 0.1)
    assert np.allclose(before, matcher.pose)
