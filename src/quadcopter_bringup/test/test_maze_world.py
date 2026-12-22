"""Checks on the generated arenas and the sensor noise."""

import math
from pathlib import Path
import xml.etree.ElementTree as ElementTree

import pytest

from quadcopter_bringup.drones import add_noise, CAMERA_NOISE, DRONES, LIDAR_NOISE
from quadcopter_bringup.maze_world import carve_rooms, generate

MODELS = Path(__file__).parents[1] / 'models'


@pytest.mark.parametrize('seed', range(8))
def test_every_cell_can_be_reached(seed):
    """No room or corridor may be sealed off."""
    edges, rooms = carve_rooms(15, 15, seed, 25, 9)
    reached, queue = {(0, 7)}, [(0, 7)]
    while queue:
        cell = queue.pop()
        for edge in edges:
            if cell in edge:
                (other,) = edge - {cell}
                if other not in reached:
                    reached.add(other)
                    queue.append(other)
    assert len(rooms) == 9
    assert len(reached) == 15 * 15


@pytest.mark.parametrize('seed', range(8))
def test_people_lie_in_different_rooms_clear_of_walls(tmp_path, seed):
    """The torso must be well inside a room, or no grid box would be right."""
    path, maze = generate(str(tmp_path), 15, 15, 1.0, seed, 25, 6, rooms=9,
                          poses='people', thickness=0.02)
    people = maze['survivors']
    assert len(people) == 6
    assert min(math.dist(a, b) for a in people for b in people if a is not b) > 1.0
    for x, y in people:
        for x0, y0, x1, y1 in maze['walls']:
            nearest = (min(max(x, x0), x1), min(max(y, y0), y1))
            assert math.dist((x, y), nearest) > 0.4
    ElementTree.parse(path)


def test_rooms_that_cannot_fit_are_refused():
    """Asking for too much must fail, not loop for ever."""
    with pytest.raises(ValueError):
        carve_rooms(5, 5, 1, 0, 4)


@pytest.mark.parametrize('drone', sorted(DRONES))
def test_noise_goes_to_the_right_sensors(tmp_path, drone):
    """Only the lidar and the colour camera get extra noise."""
    camera = tmp_path / 'camera.sdf'
    camera.write_text('<sdf><camera><clip></clip></camera><depth><clip></clip></depth></sdf>')
    source = MODELS / DRONES[drone]['model'] / 'model.sdf'
    path = add_noise(str(source), str(camera), str(tmp_path))
    lidar = [s for s in ElementTree.parse(path).iter('sensor') if s.get('name') == 'nav_lidar']
    assert lidar[0].findtext('ray/noise/stddev') == str(LIDAR_NOISE)
    assert 'OakD-Lite-noisy<' in Path(path).read_text()
    noisy = ElementTree.parse(tmp_path / 'OakD-Lite-noisy' / 'model.sdf')
    assert noisy.findtext('camera/noise/stddev') == str(CAMERA_NOISE)
    assert noisy.find('depth/noise') is None
