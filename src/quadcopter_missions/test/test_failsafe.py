"""Check which failsafe wins in each situation."""

import pytest

from quadcopter_missions.failsafe import decide, Limits, Status

HOME = (0.0, 0.0, 0.0)
ARENA = (-1.0, 9.0, -5.0, 3.0)


@pytest.mark.parametrize('changes, expected', [
    ({}, None),
    ({'battery': 0.25}, 'return'),
    ({'battery': 0.10}, 'land'),
    ({'flight_time': 1600.0}, 'return'),
    ({'flight_time': 1750.0}, 'land'),
    ({'link_age': 11.0}, 'return'),
    ({'link_age': 2.0}, None),
    ({'pose_age': 1.5}, 'land'),
    ({'position': (10.5, 0.0)}, 'land'),
    ({'position': (9.5, 0.0)}, None),
    ({'altitude': 2.4}, 'land'),
    ({'battery': 0.25, 'pose_age': 5.0}, 'land'),     # cannot navigate home blind
])
def test_action(changes, expected):
    """Return the most conservative applicable action."""
    status = Status(**{'position': (2.0, 1.0), 'altitude': 1.2, **changes})
    action, reason = decide(status, Limits(), HOME, ARENA)
    assert action == expected
    assert bool(reason) == (expected is not None)
