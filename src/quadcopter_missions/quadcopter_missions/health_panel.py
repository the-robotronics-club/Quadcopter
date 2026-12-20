"""
Draw the mission and health dashboard shown in RViz.

Run it on the ground station: it then keeps working, and says so, when the link
to the drone is lost.
"""

import json
import math
import time

from diagnostic_msgs.msg import DiagnosticArray
import numpy as np
from PIL import Image as Picture, ImageDraw
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String

from quadcopter_missions import health
from quadcopter_missions.figure import (AXES, BLUE, EDGE, FIGURE, font, GRID, INK, line_plot,
                                        MUTED, ORANGE, shorten)
from quadcopter_missions.health_monitor import HARDWARE_ID

# Fits the RViz dock on a full HD screen pixel for pixel.
WIDTH, HEIGHT, MARGIN = 484, 894, 16
LAMP = {health.OK: (60, 160, 70), health.WARN: (237, 177, 32), health.ERROR: (200, 30, 40)}
TEXT = {health.OK: INK, health.WARN: (150, 95, 0), health.ERROR: (190, 20, 35)}
STATE_LAMP = {'READY': LAMP[health.OK], 'EXPLORE': BLUE, 'RETURN': BLUE, 'TAKEOFF': BLUE,
              'LAND': LAMP[health.WARN], 'DONE': LAMP[health.OK]}
MAX_FLIGHT = 1800.0
PLOT_SPAN = 120.0
TIMEOUT = 3.0
SMALL, NORMAL, BOLD, LARGE = font(13), font(14), font(14, True), font(20, True)


def clock(seconds):
    """Format seconds as minutes and seconds."""
    return f'{int(seconds) // 60}:{int(seconds) % 60:02d}'


def lamp(draw, x, y, level, rgb=None):
    """Draw a status lamp. Its shape differs per level, not only its colour."""
    rgb = rgb or LAMP[level]
    if level == health.OK:
        draw.ellipse((x, y, x + 11, y + 11), fill=rgb, outline=MUTED)
    elif level == health.WARN:
        draw.polygon(((x + 6, y - 1), (x + 13, y + 12), (x - 1, y + 12)), fill=rgb, outline=MUTED)
    else:
        draw.rectangle((x, y, x + 11, y + 11), fill=rgb, outline=MUTED)
        draw.line((x + 3, y + 3, x + 8, y + 8), fill=AXES, width=2)
        draw.line((x + 8, y + 3, x + 3, y + 8), fill=AXES, width=2)


def table(draw, y, title, rows, note='', note_rgb=INK):
    """Draw a titled table of (level or None, name, value, value colour); return its end."""
    right = WIDTH - MARGIN
    draw.text((MARGIN, y), title, font=BOLD, fill=INK)
    draw.text((right, y), note, font=BOLD, fill=note_rgb, anchor='ra')
    y += 20
    for i, (level, name, value, rgb) in enumerate(rows):
        top = y + i * 21
        draw.rectangle((MARGIN, top, right, top + 21), fill=AXES if i % 2 else (247, 248, 250),
                       outline=GRID)
        if level is not None:
            lamp(draw, MARGIN + 8, top + 5, level, MUTED if rgb == MUTED else None)
        draw.text((MARGIN + 30, top + 10), name, font=NORMAL, anchor='lm',
                  fill=MUTED if rgb == MUTED else INK)
        draw.text((right - 8, top + 10), shorten(draw, value, SMALL, 280), font=SMALL, fill=rgb,
                  anchor='rm')
    end = y + len(rows) * 21
    draw.rectangle((MARGIN, y, right, end), outline=EDGE)
    return end


def render(status, survivors, checks, events, history=(), silent=None):
    """
    Return the dashboard as a picture.

    history holds (flight time, altitude, speed). silent is the number of
    seconds without any news from the drone, if it is overdue; old values are
    then greyed out instead of looking current.
    """
    picture = Picture.new('RGB', (WIDTH, HEIGHT), FIGURE)
    draw = ImageDraw.Draw(picture)
    right = WIDTH - MARGIN
    stale = silent is not None
    ink = MUTED if stale else INK

    state = status['state'] if status else 'NO DATA'
    if stale:
        state = 'NO DATA FROM DRONE'
        reason = f'last heard {silent:.0f} s ago'
    else:
        reason = (status or {}).get('reason', '')
    rgb = LAMP[health.ERROR] if stale else STATE_LAMP.get(state, EDGE)
    draw.ellipse((MARGIN, 14, MARGIN + 18, 32), fill=rgb, outline=MUTED)
    draw.text((MARGIN + 28, 23), state, font=LARGE, anchor='lm',
              fill=TEXT[health.ERROR] if stale else INK)
    used = MARGIN + 44 + draw.textlength(state, font=LARGE)
    draw.text((right, 24), shorten(draw, reason, NORMAL, right - used), font=NORMAL, fill=INK,
              anchor='rm')
    draw.line((MARGIN, 42, right, 42), fill=EDGE)

    values = ['-'] * 5
    if status:
        charge = status['battery']
        found = ', '.join(s['grid'] for s in survivors)
        values = [f"{clock(status['flight_time'])} of {clock(MAX_FLIGHT)}",
                  'unknown' if charge is None else f'{charge:.0%}',
                  f"{status['altitude']:.1f} m", f"{status['coverage']:.0%}",
                  f'{len(survivors)}  ({found})' if survivors else 'none yet']
    names = ('Flight time', 'Battery', 'Altitude', 'Area searched', 'Survivors found')
    y = table(draw, 52, 'Mission', [(None, n, v, ink) for n, v in zip(names, values)])

    problems = sum(c.level != health.OK for c in checks)
    level = max((c.level for c in checks), default=health.ERROR)
    note = ('no data' if not checks else 'out of date' if stale else 'All systems OK'
            if not problems else f"{problems} problem{'s' * (problems > 1)}")
    y = table(draw, y + 12, 'System health',
              [(c.level, c.name, c.detail, MUTED if stale else TEXT[c.level]) for c in checks],
              note, MUTED if stale else LAMP[level] if level == health.OK else TEXT[level])

    y += 34
    middle = WIDTH // 2
    for left, end, title, unit, column, floor, rgb in (
            (MARGIN + 26, middle - 8, 'Altitude', 'm', 1, 1.0, BLUE),
            (middle + 34, right, 'Speed', 'm/s', 2, 0.5, ORANGE)):
        line_plot(draw, (left, y, end, y + 120), title, unit,
                  [(h[0], h[column]) for h in history], PLOT_SPAN, floor,
                  MUTED if stale else rgb)
    draw.text((middle, y + 138), 'Flight time (s)', font=SMALL, fill=INK, anchor='ma')

    y += 164
    draw.text((MARGIN, y), 'Event log', font=BOLD, fill=INK)
    y += 20
    draw.rectangle((MARGIN, y, right, HEIGHT - 10), fill=AXES, outline=EDGE)
    y += 5
    for stamp, level, message in list(events)[-max(1, (HEIGHT - 14 - y) // 17):]:
        draw.text((MARGIN + 8, y), stamp, font=SMALL, fill=MUTED)
        draw.text((MARGIN + 52, y), shorten(draw, message, SMALL, right - MARGIN - 60),
                  font=SMALL, fill=TEXT[level])
        y += 17
    return picture


class HealthPanel(Node):
    """Collect mission status and diagnostics and publish the dashboard image."""

    def __init__(self):
        super().__init__('health_panel')
        self.status = None
        self.survivors = []
        self.checks = []
        self.levels = {}         # last settled level of each part
        self.events = []
        self.history = []
        self.heard = None
        self.was_silent = False
        self.publisher = self.create_publisher(Image, '/mission/health_panel', 1)
        self.create_subscription(String, '/mission/status', self.on_status, 10)
        self.create_subscription(String, '/survivors', self.on_survivors, 10)
        self.create_subscription(DiagnosticArray, '/diagnostics', self.on_diagnostics, 10)
        # Wall time, so that the panel also notices a frozen simulator.
        self.create_timer(1.0, self.draw, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def log(self, level, message):
        """Add an event, stamped with the flight time."""
        flown = self.status['flight_time'] if self.status else 0.0
        self.events = self.events[-49:] + [(clock(flown), level, message)]

    def on_status(self, msg):
        """Store mission status and log state changes."""
        before, self.status = self.status, json.loads(msg.data)
        self.heard = time.monotonic()
        self.record(before)
        state, reason = self.status['state'], self.status['reason']
        if before is None or before['state'] != state:
            # WAITING's reason changes as parts start, so it is not worth logging.
            show = reason and state != 'WAITING'
            self.log(health.OK, f'{state}: {reason}' if show else state)

    def record(self, before):
        """Extend the altitude and speed curves while the flight clock runs."""
        status = self.status
        elapsed = status['flight_time'] - before['flight_time'] if before else 0.0
        if elapsed < 0.0:
            self.history = []           # a new flight
        if elapsed <= 0.0 or not status['pose'] or not before['pose']:
            return
        speed = math.dist(status['pose'][:2], before['pose'][:2]) / elapsed
        if self.history:                # smooth out position noise
            speed = 0.5 * speed + 0.5 * self.history[-1][2]
        self.history = self.history[-599:] + [(status['flight_time'], status['altitude'], speed)]

    def on_survivors(self, msg):
        """Store survivors and log new ones."""
        known = {s['id'] for s in self.survivors}
        self.survivors = json.loads(msg.data)
        for survivor in self.survivors:
            if survivor['id'] not in known and self.status:
                self.log(health.OK, f"Survivor #{survivor['id']} found in {survivor['grid']}")

    def on_diagnostics(self, msg):
        """Store the drone's health checks and log what changed."""
        checks = [health.Check(s.name, s.level[0], s.message) for s in msg.status
                  if s.hardware_id == HARDWARE_ID]
        if not checks:
            return          # from another node, such as Nav2
        self.heard = time.monotonic()
        # Only log a change that lasts, not a single odd reading.
        previous = {c.name: c.level for c in self.checks}
        settled = [c for c in checks if previous.get(c.name) == c.level]
        for check in health.changes(self.levels, settled):
            self.log(check.level, f'{check.name}: {check.detail}' if check.level != health.OK
                     else f'{check.name} recovered')
        self.checks = checks
        self.levels.update({c.name: c.level for c in settled
                            if c.level == health.OK or c.name in self.levels})

    def draw(self):
        """Publish the dashboard."""
        age = None if self.heard is None else time.monotonic() - self.heard
        silent = age if age is not None and age > TIMEOUT else None
        if (silent is not None) != self.was_silent:
            self.was_silent = silent is not None
            self.log(health.ERROR if self.was_silent else health.OK,
                     'No data from drone' if self.was_silent else 'Drone is back')
        pixels = np.asarray(render(self.status, self.survivors, self.checks, self.events,
                                   self.history, silent))
        msg = Image(height=HEIGHT, width=WIDTH, encoding='rgb8', step=WIDTH * 3)
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'map'
        msg.data = pixels.tobytes()
        self.publisher.publish(msg)


def main(args=None):
    """Run the node."""
    rclpy.init(args=args)
    node = HealthPanel()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
