"""Check grid labels and duplicate suppression."""

import math

from quadcopter_mapping.grid import column_name, grid_label, SurvivorList

ARENA = (-1.0, 9.0, -5.0, 3.0)


def test_labels_run_left_to_right_and_away_from_entry():
    """Start cell is column B, row 1 in a 4 x 5 arena of 2 m boxes."""
    home = (0.0, 0.0, 0.0)
    assert grid_label(0, 0, home, ARENA, 2.0) == 'B1'
    assert grid_label(0, 2, home, ARENA, 2.0) == 'A1'
    assert grid_label(8, -4, home, ARENA, 2.0) == 'D5'
    assert grid_label(9, -5, home, ARENA, 2.0) == 'D5'      # edges stay inside
    assert grid_label(-2, 0, home, ARENA, 2.0) is None


def test_labels_do_not_depend_on_map_heading():
    """Give the same box when the map frame is rotated and shifted."""
    home = (3.0, 4.0, math.pi / 2)
    assert grid_label(3.0, 12.0, home, ARENA, 2.0) == 'B5'      # 8 m forward
    assert grid_label(7.0, 4.0, home, ARENA, 2.0) == 'D1'       # 4 m to the right


def test_column_names():
    """Continue past Z."""
    assert [column_name(i) for i in (0, 25, 26)] == ['A', 'Z', 'AA']


def test_repeated_sightings_are_one_survivor():
    """Merge nearby sightings and ignore one-off false positives."""
    survivors = SurvivorList(merge_distance=0.9, confirm=3)
    for i in range(6):
        survivors.add(2.0 + 0.05 * (-1) ** i, 1.0)
        survivors.add(6.0, -4.0)
    survivors.add(8.0, 2.0)
    found = survivors.confirmed()
    assert len(found) == 2
    assert abs(found[0]['x'] - 2.0) < 0.06


def test_tracks_that_drift_together_become_one_survivor():
    """Head and feet seen first must not stay two people."""
    survivors = SurvivorList(merge_distance=0.9, confirm=2)
    for x in (0.0, 0.0, 1.0, 1.0, 0.6, 0.6, 0.6):
        survivors.add(x, 0.0)
    (person,) = survivors.confirmed()
    assert person['hits'] == 7
    assert 0.0 < person['x'] < 1.0


def test_torso_outweighs_a_visible_limb():
    """A leg in view must not drag the tag away from the torso."""
    survivors = SurvivorList(merge_distance=0.9, confirm=2)
    for x, precise in ((0.6, False), (0.6, False), (0.0, True), (0.1, True), (0.7, False)):
        survivors.add(x, 0.0, precise)
    (person,) = survivors.confirmed()
    assert person['hits'] == 5
    assert abs(person['x'] - 0.05) < 1e-6
