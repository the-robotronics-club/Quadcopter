"""Test the health rules."""

from quadcopter_missions import health
from quadcopter_missions.health import ERROR, OK, Stream, WARN


def feed(rate, seconds):
    """Return a stream that received messages at a fixed rate, ending at seconds."""
    stream = Stream()
    for i in range(int(rate * seconds) + 1):
        stream.add(i / rate)
    return stream


def test_stream_levels():
    """Tell apart missing, healthy, slow and silent topics."""
    assert health.stream_check('x', Stream(), 0.0, 5).level == ERROR
    assert health.stream_check('x', feed(10, 10), 10.0, 5).level == OK
    assert health.stream_check('x', feed(3, 10), 10.0, 5).level == WARN
    silent = health.stream_check('x', feed(10, 10), 14.0, 5)
    assert silent.level == ERROR and '4 s' in silent.detail


def test_flight_controller_levels():
    """Report failsafes, and failed pre-flight checks only on the ground."""
    def level(age=0.1, passed=True, armed=False, failsafe=False):
        return health.flight_controller('x', age, passed, armed, failsafe, 'Offboard').level
    assert level() == OK
    assert level(passed=False) == WARN
    assert level(passed=False, armed=True) == OK
    assert level(armed=True, failsafe=True) == ERROR
    assert level(age=None) == ERROR and level(age=3.0) == ERROR


def test_position_levels():
    """Distrust invalid, uncertain and dead-reckoned positions."""
    assert health.position('x', 0.1, True, 0.05, False).level == OK
    assert health.position('x', 0.1, True, 0.05, True).level == WARN
    assert health.position('x', 0.1, True, float('nan'), False).level == WARN
    assert health.position('x', 0.1, False, 0.05, False).level == ERROR


def test_battery_and_computer_levels():
    """Match the failsafe thresholds and cope with missing sensors."""
    def level(remaining):
        return health.battery('x', 0.1, remaining, 15.0, 0.30, 0.15).level
    assert [level(v) for v in (0.8, 0.25, 0.1, None)] == [OK, WARN, ERROR, WARN]
    assert health.computer('x', 30, 40, None).level == OK
    assert health.computer('x', 30, 40, 88).level == WARN
    assert health.computer('x', 30, 98, 50).level == ERROR


def test_changes_ignore_parts_that_never_worked():
    """Log failures and recoveries, but not the start-up."""
    now = [health.Check('a', ERROR, ''), health.Check('b', ERROR, ''), health.Check('c', OK, '')]
    assert [c.name for c in health.changes({'a': OK, 'c': OK}, now)] == ['a']
