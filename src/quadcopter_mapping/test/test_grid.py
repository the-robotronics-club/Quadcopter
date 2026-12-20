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
