"""Decide when the mission must be cut short. No ROS dependencies."""

from dataclasses import dataclass
from typing import Optional

from quadcopter_mapping.grid import to_start_frame


@dataclass
class Limits:
    """Failsafe thresholds."""

    battery_return: float = 0.30
    battery_land: float = 0.15
    max_flight_time: float = 1500.0     # leaves 5 of the 30 minutes to get home
    hard_flight_time: float = 1740.0
    link_timeout: float = 10.0
    pose_timeout: float = 1.0
    max_altitude: float = 2.2
    fence_margin: float = 1.0


@dataclass
class Status:
    """Snapshot of everything the failsafes look at."""

    flight_time: float = 0.0
    battery: Optional[float] = None         # 0..1, None if unknown
    link_age: Optional[float] = None        # None if no GCS was ever connected
    pose_age: float = 0.0
    position: Optional[tuple] = None        # map x, y
    altitude: float = 0.0                   # above takeoff


def decide(status, limits, home, arena):
    """
    Return (action, reason); action is None, 'return' or 'land'.

    'land' is for when flying home is itself unsafe.
    """
    if status.pose_age > limits.pose_timeout:
        return 'land', 'position estimate lost'
    if status.altitude > limits.max_altitude:
        return 'land', 'altitude limit breached'
    if status.position is not None and home is not None:
        forward, left = to_start_frame(*status.position, home)
        m = limits.fence_margin
        if not (arena[0] - m <= forward <= arena[1] + m
                and arena[2] - m <= left <= arena[3] + m):
            return 'land', 'geofence breached'
    if status.battery is not None and status.battery < limits.battery_land:
        return 'land', 'battery critical'
    if status.flight_time > limits.hard_flight_time:
        return 'land', 'flight time exhausted'
    if status.battery is not None and status.battery < limits.battery_return:
        return 'return', 'battery low'
    if status.flight_time > limits.max_flight_time:
        return 'return', 'flight time limit'
    if status.link_age is not None and status.link_age > limits.link_timeout:
        return 'return', 'GCS link lost'
    return None, ''
