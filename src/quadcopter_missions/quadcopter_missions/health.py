"""Judge whether each part of the drone is healthy. No ROS dependencies."""

from collections import deque, namedtuple
import math

OK, WARN, ERROR = 0, 1, 2

Check = namedtuple('Check', 'name level detail')


class Stream:
    """Measure how regularly messages arrive."""

    def __init__(self, window=3.0):
        self.window = window
        self.times = deque()
        self.first = None

    def add(self, now):
        """Note one message."""
        if self.first is None:
            self.first = now
        self.times.append(now)
        while len(self.times) > 1 and now - self.times[0] > self.window:
            self.times.popleft()

    def age(self, now):
        """Return seconds since the last message, or None if there was none."""
        return now - self.times[-1] if self.times else None

    def rate(self, now):
        """Return messages per second over the window."""
        span = min(self.window, max(now - self.first, 0.5)) if self.times else self.window
        return sum(now - t <= self.window for t in self.times) / span


def stream_check(name, stream, now, minimum):
    """Check a topic that should arrive at a steady rate of at least minimum Hz."""
    age = stream.age(now)
    if age is None:
        return Check(name, ERROR, 'no data')
    if age > max(1.0, 3.0 / minimum):
        return Check(name, ERROR, f'silent for {age:.0f} s')
    rate = stream.rate(now)
    if rate < minimum:
        return Check(name, WARN, f'slow: {rate:.1f} Hz, needs {minimum:g}')
    return Check(name, OK, f'{rate:.0f} Hz')


def flight_controller(name, age, passed, armed, failsafe, mode):
    """Check PX4 itself."""
    if age is None:
        return Check(name, ERROR, 'no data')
    if age > 2.0:
        return Check(name, ERROR, f'silent for {age:.0f} s')
    if failsafe:
        return Check(name, ERROR, f'failsafe active, {mode}')
    if not armed and not passed:
        return Check(name, WARN, 'pre-flight checks failing')
    return Check(name, OK, f"{'armed' if armed else 'disarmed'}, {mode}")


def position(name, age, valid, error, dead_reckoning):
    """Check PX4's own position estimate."""
    if age is None:
        return Check(name, ERROR, 'no data')
    if age > 1.0:
        return Check(name, ERROR, f'silent for {age:.0f} s')
    if not valid:
        return Check(name, ERROR, 'not valid')
    if dead_reckoning:
        return Check(name, WARN, 'dead reckoning')
    if not math.isfinite(error) or error > 0.5:
        return Check(name, WARN, f'uncertain, {error:.1f} m')
    return Check(name, OK, f'within {error:.2f} m')


def battery(name, age, remaining, voltage, low, critical):
    """Check the charge against the failsafe thresholds."""
    if age is None or remaining is None:
        return Check(name, WARN, 'not measured')
    if age > 5.0:
        return Check(name, ERROR, f'silent for {age:.0f} s')
    level = ERROR if remaining < critical else WARN if remaining < low else OK
    return Check(name, level, f'{remaining:.0%}, {voltage:.1f} V')


def computer(name, cpu, memory, temperature):
    """Check the load (percent) and temperature (Celsius) of the onboard computer."""
    hot = -1.0 if temperature is None else temperature
    level = (ERROR if hot >= 95 or memory >= 97
             else WARN if hot >= 85 or memory >= 90 or cpu >= 92 else OK)
    detail = f'CPU {cpu:.0f}%, RAM {memory:.0f}%'
    if temperature is not None:
        detail += f', {temperature:.0f}\N{DEGREE SIGN}C'
    return Check(name, level, detail)


def changes(before, after):
    """
    Return the checks worth logging: those that got worse or recovered.

    Parts that have not worked yet are still starting up, so they are skipped.
    """
    return [c for c in after if c.name in before and before[c.name] != c.level]
