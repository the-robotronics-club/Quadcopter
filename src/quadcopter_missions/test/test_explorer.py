"""Simulate exploring a small maze with limited sensing."""

import math

import numpy as np

from quadcopter_missions.explorer import Explorer, FREE, OCCUPIED, UNKNOWN

RES = 0.05


def maze():
    """Build a 6 x 4 m maze with two inner walls; return truth [iy, ix]."""
    truth = np.zeros((80, 120), int)
    truth[:2], truth[-2:], truth[:, :2], truth[:, -2:] = 100, 100, 100, 100
    truth[:54, 40:42] = 100
    truth[26:, 80:82] = 100
    return truth


def lidar(truth, known, x, y):
    """Reveal everything in line of sight."""
    for angle in np.linspace(0, 2 * math.pi, 900):
        for r in np.arange(0, 12, RES / 2):
            ix, iy = int((x + r * math.cos(angle)) / RES), int((y + r * math.sin(angle)) / RES)
            if not (0 <= ix < truth.shape[1] and 0 <= iy < truth.shape[0]):
                break
            known[iy, ix] = truth[iy, ix]
            if truth[iy, ix]:
                break


def explore(home_yaw=0.0):
    """Teleport from goal to goal until the explorer reports it is finished."""
    truth = maze()
    known = np.full(truth.shape, -1)
    explorer = Explorer((1.0, 1.0, home_yaw), (-1.0, 5.0, -1.0, 3.0), looks=1)
    pose = (1.0, 1.0, home_yaw)
    for step in range(60):
        lidar(truth, known, pose[0], pose[1])
        explorer.update_map(known.ravel(), truth.shape[1], truth.shape[0], RES, 0.0, 0.0)
        explorer.mark_seen(*pose)
        goal = explorer.next_goal(pose[0], pose[1])
        if goal is None:
            return explorer, step
        ix, iy = int(goal[0] / RES), int(goal[1] / RES)
        assert truth[iy, ix] == 0
        assert (truth[max(0, iy - 7):iy + 8, max(0, ix - 7):ix + 8] == 0).all()
        if math.dist(goal, pose) < 0.05:
            explorer.give_up_on_target()
        pose = goal
    raise AssertionError('never finished')


def test_camera_covers_every_room():
    """Finish with nearly all free space seen, in a sensible number of hops."""
    explorer, steps = explore()
    assert explorer.coverage() > 0.88
    assert steps < 30


def test_a_glimpse_does_not_count_as_seen():
    """Require repeated frames before ticking a place off."""
    explorer = Explorer((0.0, 0.0, 0.0), (-2.0, 2.0, -2.0, 2.0), looks=3)
    data = np.zeros((80, 80), int)
    explorer.update_map(data.ravel(), 80, 80, RES, -2.0, -2.0)
    cell = explorer.cell(1.0, 0.0)
    for expected in (False, False, True):
        explorer.mark_seen(0.0, 0.0, 0.0)
        assert explorer.seen[cell] == expected


def test_resampling_keeps_walls_free_and_unknown_apart():
    """Place cells correctly when the map origin is offset."""
    explorer = Explorer((0.0, 0.0, 0.0), (-2.0, 2.0, -2.0, 2.0))
    data = np.full((4, 4), -1)
    data[0, 1], data[2, 3] = 0, 100
    explorer.update_map(data.ravel(), 4, 4, RES, -0.5, 0.5)
    assert explorer.state[explorer.cell(-0.5 + 1.5 * RES, 0.5 + 0.5 * RES)] == FREE
    assert explorer.state[explorer.cell(-0.5 + 3.5 * RES, 0.5 + 2.5 * RES)] == OCCUPIED
    assert (explorer.state != UNKNOWN).sum() == 2


def test_giving_up_on_one_target_does_not_end_the_search():
    """Abandon only the patch aimed at, even when all unseen space is connected."""
    explorer = Explorer((1.0, 1.0, 0.0), (-1.0, 9.0, -1.0, 1.0), looks=1)
    data = np.zeros((44, 204), int)
    data[:2], data[-2:], data[:, :2], data[:, -2:] = 100, 100, 100, 100
    explorer.update_map(data.ravel(), 204, 44, RES, 0.0, 0.0)
    assert explorer.next_goal(1.0, 1.0) is not None
    explorer.give_up_on_target()
    assert explorer.next_goal(1.0, 1.0) is not None


def test_small_frontier_is_still_explored():
    """Follow a short opening into unknown space once all known floor is seen."""
    data = np.zeros((44, 84), int)
    data[:2], data[-2:], data[:, :2], data[:, -2:] = 100, 100, 100, 100
    data[12:32, -2:] = -1       # a 1 m opening in the far wall
    explorer = Explorer((1.0, 1.0, 0.0), (-1.0, 9.0, -1.0, 1.0), looks=1)
    explorer.update_map(data.ravel(), 84, 44, RES, 0.0, 0.0)
    explorer.look_count[:] = 1
    goal = explorer.next_goal(1.0, 1.0)
    assert goal is not None
    assert goal[0] > 2.5


def test_never_plans_outside_the_arena():
    """Ignore open space beyond the entry."""
    explorer = Explorer((0.0, 0.0, 0.0), (0.0, 2.0, -1.0, 1.0), looks=1)
    data = np.zeros((120, 120), int)
    explorer.update_map(data.ravel(), 120, 120, RES, -3.0, -3.0)
    for _ in range(60):
        goal = explorer.next_goal(1.0, 0.0)
        if goal is None:
            break
        assert -1.0 <= explorer.point(explorer.target[0])[0] <= 2.05
        explorer.mark_seen(*goal)
        explorer.give_up_on_target()
    assert goal is None


def test_distances_match_a_plain_flood_fill():
    """The compiled search must agree with the obvious slow one."""
    explorer = Explorer((0.0, 0.0, 0.0), (-1.0, 3.0, -2.0, 2.0), robot_radius=0.15)
    random = np.random.default_rng(1)
    explorer.state[:] = np.where(random.random(explorer.state.shape) < 0.02, 2, 1)
    start = explorer.cell(0.0, 0.0)
    explorer.state[start[0] - 4:start[0] + 5, start[1] - 4:start[1] + 5] = 1
    distance, clearance = explorer._distances(start)
    passable = (explorer.state == 1) & (clearance >= 0.15)
    expected, edge, steps = np.full(distance.shape, -1), {start}, 0
    while edge:
        for cell in edge:
            expected[cell] = steps
        steps += 1
        edge = {(x + dx, y + dy) for x, y in edge
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if 0 <= x + dx < explorer.size and 0 <= y + dy < explorer.size
                and passable[x + dx, y + dy] and expected[x + dx, y + dy] < 0}
    assert steps > 20
    assert np.array_equal(distance, expected)


def test_abandoned_targets_are_retried_only_after_progress():
    """Retrying must continue while it helps, and must not go on for ever."""
    explorer = Explorer((0.0, 0.0, 0.0), (-1.0, 5.0, -2.0, 2.0))
    explorer.state[:] = FREE
    assert not explorer.retry_blocked()             # nothing was abandoned
    for yaw, worthwhile in ((0.0, True), (0.0, False), (2.0, True), (2.0, False)):
        for _ in range(explorer.looks):
            explorer.mark_seen(0.0, 0.0, yaw)
        explorer.blocked[:3] = True
        assert explorer.retry_blocked() == worthwhile
        assert explorer.blocked.any() != worthwhile
