"""Unit tests for the ROS-free mission logic.  Run: python3 -m pytest test"""
import math
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', 'training'),
                os.path.join(HERE, '..', '..', 'airmouse_gazebo', 'scripts')]
from airmouse_mission.explorer import LOOKS, Explorer                # noqa: E402
from airmouse_mission.gridmap import N, OPEN, GridMap, cell_name         # noqa: E402
from airmouse_mission.height import HeightFilter                      # noqa: E402
from airmouse_mission.planner import CostMap, Follower                    # noqa: E402
from airmouse_mission.scoring import correct_cells, score                 # noqa: E402
from airmouse_mission.slam import LidarSlam, wrap                         # noqa: E402
from airmouse_mission.survivors import SurvivorMap                        # noqa: E402
from offline_trials import raycast, trial                                 # noqa: E402
import height_trials                                                      # noqa: E402
import generate_arena as ga                                               # noqa: E402


def perfect_map(a):
    g = GridMap()
    g.lv[:] = np.where(np.array(a.V), 5, -5)
    g.lh[:] = np.where(np.array(a.H), 5, -5)
    return g


@pytest.mark.parametrize('seed', range(1, 13))
def test_arena_obeys_rulebook(seed):
    a = ga.Arena(seed)
    assert N * 1.0 <= 15
    g = perfect_map(a)
    assert g.reachable(a.entry).all(), 'every cell must be reachable'
    # one opening in the outer boundary, and it is the entry
    V, H = np.array(a.V), np.array(a.H)
    assert V[0].all() and V[N].all() and H[:, N].all()
    assert [i for i in range(N) if not H[i, 0]] == [a.entry[0]]
    # rooms are 2 x 2 and survivors are in different rooms, torso clear of grid lines
    assert len({s['room'] for s in a.survivors}) == len(a.survivors) == 6
    for s in a.survivors:
        assert min(abs(s['x'] - round(s['x'])), abs(s['y'] - round(s['y']))) > 0.15
        assert a.room_of[tuple(s['cell'])] == s['room']


def test_cell_names():
    assert cell_name(0, 0) == 'A1' and cell_name(14, 14) == 'O15'


def test_mapping_from_scans():
    a = ga.Arena(5)
    g = GridMap()
    g.lh[a.entry[0], 0] = -5               # the entry is given
    for _ in range(6):
        for i in range(N):
            for j in range(N):
                p = np.array([i + .5, j + .5])
                g.integrate(p, raycast(np.array(a.V), np.array(a.H), [], p))
    rep = {'V': g.V.tolist(), 'H': g.H.tolist()}
    assert sum(map(sum, correct_cells(a.truth(), rep))) == N * N


def test_visibility_is_blocked_by_walls():
    g = GridMap()
    g.lv[:], g.lh[:] = -5, -5
    assert g.visible((0.5, 0.5), [[3.5, 0.5]])[0]
    g.lv[2, 0] = 5
    assert not g.visible((0.5, 0.5), [[3.5, 0.5]])[0]
    g.lv[2, 0] = 0                        # unknown must block as well
    assert not g.visible((0.5, 0.5), [[3.5, 0.5]])[0]


def test_slam_tracks_and_self_aligns():
    a = ga.Arena(3)
    V, H = np.array(a.V), np.array(a.H)
    true = np.array([a.entry[0] + .5, .5, math.pi / 2])
    slam = LidarSlam(true + [0.04, -0.03, 0.05])           # misplaced by the crew
    rng = np.random.default_rng(0)
    err = []
    for k in range(60):                   # still on the pad, then turning on the spot
        if k > 15:
            true[2] = wrap(true[2] + 0.03)
        hits = raycast(V, H, [], true[:2], beams=720)
        hits = hits + rng.normal(0, .012, hits.shape)
        c, s = math.cos(true[2]), math.sin(true[2])
        body = (hits - true[:2]) @ np.array([[c, -s], [s, c]])
        est = slam.update(body, slam.pose, learn=k > 12)
        err.append(np.hypot(*(est - true)[:2]))
    assert max(err[10:]) < 0.015 and abs(wrap(est[2] - true[2])) < 0.02


def test_paths_keep_clear_of_walls():
    a = ga.Arena(2)
    cm = CostMap(a.entry[0])
    cm.rebuild(perfect_map(a))
    r = cm.solve((a.entry[0] + .5, -.6))
    for goal in ((0.5, 0.5), (14.5, 14.5), (0.5, 14.5), (14.5, .5)):
        p = r.path_to(np.array(goal))
        assert p is not None and np.allclose(p[-1], goal)
        q = cm.index(p)
        assert cm.clear[q[:, 0], q[:, 1]].min() >= cm.R_HARD - 0.03


def test_follower_respects_limits():
    f = Follower((0, 0))
    f.set_path(np.array([[0, 0], [3, 0], [3, 3.0]]))
    prev = f.vel.copy()
    for _ in range(600):
        f.step(0.033, 1.0, f.pos)
        assert np.hypot(*f.vel) <= 1.001
        prev = f.vel.copy()
    assert np.allclose(f.pos, [3, 3], atol=0.02) and np.hypot(*prev) < 0.05


def test_survivor_fusion():
    g = GridMap()
    g.lv[:], g.lh[:] = -5, -5
    g.lv[5, 5] = 5                                     # wall between two people 0.8 m apart
    s = SurvivorMap()
    rng = np.random.default_rng(1)
    for k in range(12):
        s.add(g, (3.5, 5.5), np.array([4.6, 5.5]) + rng.normal(0, .05, 2), .4, .9, k)
        s.add(g, (7.5, 5.5), np.array([5.4, 5.5]) + rng.normal(0, .05, 2), .4, .9, k)
    s.add(g, (1.5, 1.5), (2.5, 1.5), .4, .9, 20)       # single glitch is never tagged
    assert [t['grid'] for t in s.report()] == ['E6', 'F6']


def test_score_sheet_maximum():
    a = ga.Arena(1)
    t = a.truth()
    g = perfect_map(a)
    rep = {'V': g.V.tolist(), 'H': g.H.tolist(), 'survivors': [{'cell': s['cell']} for s in a.survivors]}
    r = score(t, rep, True, True, 400, 0, True, 0, False, True)
    assert r['total'] == r['maximum'] == 600
    r = score(t, rep, True, True, 1000, 1, False, 2, False, True, interventions=1)
    assert r['total'] == 600 - 25 - 15 - 10 - 60 - 50
    r = score(t, rep, True, True, 100, 0, True, 0, False, False)          # recalled early
    assert r['total'] == 600 - 25 - 15
    r = score(t, rep, True, False, 100, 0, False, 0, True, False)         # emergency stop in the air
    assert r['total'] == 600 - 50 - 25 - 15 - 10 - 50


@pytest.mark.parametrize('seed', [1, 6])
def test_whole_search_offline(seed):
    t, cells, seen, clearance, *_ = trial(seed)
    assert cells == N * N and seen == 6 and t < 600 and clearance > 0.3


def steps(seconds, *spans):
    """Ground height per reading from (start, end, height) spans."""
    t = np.arange(int(seconds * 30)) / 30
    return sum(((t >= a) & (t < b)) * h for a, b, h in spans) + 0.0 * t


def test_height_ignores_rubble_and_people_below():
    z, h = height_trials.fly(steps(20, (8, 10, .30), (14, 15, .09)))
    assert abs(z - 1.25).max() < 0.08 and abs(h - z).max() < 0.08


@pytest.mark.parametrize('seed', range(8))
def test_height_over_bodies_and_rubble(seed, bodies):
    # regressions: a 6 cm block made the drone sink to the floor unnoticed; the slope of
    # a seated person was taken for sinking and answered with a climb to 1.9 m
    g = height_trials.course(seed, bodies, 60)
    z, h = height_trials.fly(g, seed)
    assert z.min() > 1.0 and z.max() < 1.7
    assert (z - g)[g > 0.3].min(initial=9) > 0.4


@pytest.fixture(scope='module')
def bodies():
    return [height_trials.heightmap(n) for n in height_trials.BODIES]


def test_height_long_hover_over_an_object():
    # taken for the floor after a while: the drone rises by its height plus some overshoot, and comes back
    z, h = height_trials.fly(steps(40, (8, 28, .2)))
    assert z.min() > 1.10 and z.max() < 1.55 and abs(z[-60:] - 1.25).max() < 0.04


def test_height_recovers_from_a_wrong_estimate():
    for wrong in (-0.3, 0.3):
        f, t = HeightFilter(), 0.0
        f.restart(1.25 + wrong)
        for _ in range(600):
            t += 1 / 30
            f.predict(0.0, 1 / 30)
            h = f.update(t, 1.25)
            assert np.isfinite(h)
        assert abs(h - 1.25) < 0.04


def test_partly_visible_person_reopens_the_cell():
    g = GridMap()
    g.lv[:], g.lh[:] = -5, -5
    e = Explorer(g, (5, 0))
    g.seen[:] = 9
    assert not e.todo()[0].any()
    assert e.hint(np.array([7.2, 7.4]), 10.0)
    assert [tuple(c) for c in np.argwhere(e.todo()[0])] == [(7, 7)]
    assert not e.hint(np.array([7.2, 7.4]), 10.5)          # not on every frame
    for _ in range(LOOKS):
        e.cover(7.2, 5.4, math.pi / 2)                     # aimed at the person, not the cell centre
    assert not e.todo()[0].any()
    assert sum(e.hint(np.array([7.2, 7.4]), 20.0 + 5 * k) for k in range(20)) == 3   # bounded


def test_person_never_fully_seen_is_still_reported():
    g = GridMap()
    g.lv[:], g.lh[:] = -5, -5
    s = SurvivorMap()
    rng = np.random.default_rng(2)
    s.partial = [(*(np.array([14.25, 2.45]) + rng.normal(0, .05, 2)), .8) for _ in range(12)]
    s.partial += [(3.5, 3.5, .9)] * 3                      # too few to be believed
    assert s.settle(g, 100.0) == 1 and s.settle(g, 101.0) == 0
    assert [t['grid'] for t in s.report()] == ['O3']


@pytest.mark.parametrize('dist', [1.0, 2.0, 3.0, 4.0])
def test_hovering_drone_turns_to_the_cell_behind_it(dist):
    # regression: the cost of turning outweighed far cells, which were then given up
    g = GridMap()
    g.lv[:], g.lh[:] = -5, -5
    e = Explorer(g, (5, 0))
    g.seen[:] = 9
    g.seen[7, 7 - int(dist)] = 0
    e.yaw = math.pi / 2                                     # looking exactly the other way
    p = np.array([7.5, 7.5])
    for _ in range(60):
        e.cover(*p, e.look(p, None, e.todo()[0], 0.05)[0])
    assert not e.todo()[0].any()


def blob(x, y, r, o, a):
    """Distance from o to a person-sized disc along the bearings a."""
    d = np.array([x, y]) - o
    along = d[0] * np.cos(a) + d[1] * np.sin(a)
    off = np.abs(d[0] * np.sin(a) - d[1] * np.cos(a))
    return np.where((along > 0) & (off < r), along - np.sqrt(np.maximum(r * r - off * off, 0)), np.inf)


@pytest.mark.parametrize('way', ['past', 'back'])
def test_person_next_to_a_grid_line_is_not_a_wall(way):
    # regression: an arm stretched across the line x = 4 was mapped as a panel,
    # above all in views along the edge
    V, H = np.zeros((16, 15), bool), np.zeros((15, 16), bool)
    V[0] = V[3] = V[15] = True
    H[:, 0] = H[:, 5] = H[:, 15] = True
    body = [(x, 5.43, 0.165) for x in np.arange(4.08, 4.75, 0.11)]
    leg = np.column_stack([np.full(60, 4.47), np.linspace(8.4, 6.5, 60)])
    g, rng = GridMap(), np.random.default_rng(1)
    for o in (leg if way == 'past' else np.vstack([leg, leg[::-1]])):
        hits = raycast(V, H, [], o, beams=720)
        a, far = np.arctan2(*(hits - o).T[::-1]), np.hypot(*(hits - o).T)
        r = np.minimum(far, np.min([blob(*b, o, a) for b in body], 0))
        hits = o + np.column_stack([np.cos(a), np.sin(a)]) * r[:, None]
        g.integrate(o, hits + rng.normal(0, .012, hits.shape))
    assert g.V[4, 5] == OPEN


def test_panels_stay_walls_with_pose_errors():
    a = ga.Arena(4)
    V, H = np.array(a.V), np.array(a.H)
    for dx, dy, turn in ((.05, .03, .012), (-.05, .05, -.012), (.04, -.06, .01)):
        g, rng = GridMap(), np.random.default_rng(1)
        c, s = math.cos(turn), math.sin(turn)
        for i in range(15):
            for j in range(15):
                o = np.array([i + .5, j + .5])
                d = raycast(V, H, [], o, beams=720) - o
                g.integrate(o + [dx, dy], o + [dx, dy] + d @ np.array([[c, s], [-s, c]]) + rng.normal(0, .01, d.shape))
        assert not ((g.V == OPEN) & V).any() and not ((g.H == OPEN) & H).any()
