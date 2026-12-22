"""Test the figure drawing helpers."""

from quadcopter_missions import figure, health
from quadcopter_missions.health_panel import HEIGHT, render, WIDTH


def test_ticks_are_round_and_inside():
    """Use round steps that stay within the axis."""
    assert figure.ticks(-1.0, 9.0, 11) == list(range(-1, 10))
    assert figure.ticks(0.0, 30.0, 9) == [0, 5, 10, 15, 20, 25, 30]


def test_panel_renders_in_every_situation():
    """Draw before any data, with problems, and after losing the drone."""
    status = {'state': 'EXPLORE', 'reason': 'a very long reason ' * 9, 'flight_time': 100.0,
              'battery': None, 'coverage': 0.5, 'altitude': 1.2}
    checks = [health.Check('Lidar', level, 'x' * 200) for level in (0, 1, 2)]
    events = [('0:00', 2, 'y' * 200)] * 50
    for picture in (render(None, [], [], []),
                    render(status, [{'grid': 'D4'}] * 6, checks, events, [(1.0, 1.0, 0.1)]),
                    render(status, [], checks, events, [], 12.0)):
        assert picture.size == (WIDTH, HEIGHT)
