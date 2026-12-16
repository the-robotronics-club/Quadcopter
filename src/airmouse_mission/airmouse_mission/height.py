"""Height above the arena floor from the down rangefinder and the accelerometer.

The rangefinder sees rubble and people as well as the floor, and over a sloping
body its reading changes just as if the drone were sinking.  Only the
accelerometer can tell the two apart.  So this is a small Kalman filter with the
state [height, climb rate, accelerometer bias, height of the surface below]:
range changes that the accelerometer did not feel belong to the surface.

It never reads the autopilot's height.  That is fed from here, so the two would
confirm each other while the drone sinks.

Which mistake is worse decides the rest.  Taking rubble for the floor makes the
drone rise by the height of the rubble; believing in an object that is not there
makes it sink.  Hence no surface is believed for long, small ones least.

The result is always a number: PX4 drops a vision sample entirely, horizontal
position included, if its height is not finite.
"""
import numpy as np

RANGE = np.array([1.0, 0.0, 0.0, -1.0])     # range = height - surface


class HeightFilter:
    NOISE = 0.008                   # m, rangefinder
    ACCEL, BIAS = 0.06, 0.002       # m/s^2 and its drift
    SURFACE = 0.015                 # m per reading, how much a surface varies
    GATE, MIN_GATE = 4.0, 0.02      # sigma and m: beyond this the surface has changed
    SMALL, PATIENCE_SMALL, RELEASE_SMALL = 0.16, 1.0, 0.04      # m, s, m/s
    PATIENCE, RELEASE = 4.0, 0.05                               # s, m/s
    SLEW = 0.3                      # m/s, PX4 would take a jump for vertical speed

    def __init__(self, h=0.11):
        self.x = np.zeros(4)
        self.restart(h)

    def restart(self, h):
        self.x[:] = h, 0.0, self.x[2], 0.0
        self.P = np.diag([1e-4, 1e-4, 4e-4, 0.0])
        self.h = h                          # the result
        self.t = None
        self.since = self.small_since = None
        self.sigma = 0.02                   # standard deviation to report with it [m]

    def predict(self, accel, dt):
        """accel: measured vertical acceleration, upward, without gravity."""
        F = np.eye(4)
        F[0, 1], F[0, 2], F[1, 2] = dt, -0.5 * dt * dt, -dt
        self.x = F @ self.x
        self.x[0] += 0.5 * accel * dt * dt
        self.x[1] += accel * dt
        self.P = F @ self.P @ F.T + np.diag([1e-9, self.ACCEL ** 2 * dt / 30, self.BIAS ** 2 * dt, 0.0])
        self.h += self.x[1] * dt

    def update(self, t, measured, on_ground=False):
        """measured: tilt-corrected range + sensor offset."""
        if self.t is None or abs(measured - self.x[0]) > 0.3 and on_ground:
            self.restart(measured)
        dt = 0.0 if self.t is None else min(max(t - self.t, 0.0), 0.5)
        self.t = t
        if self.since is not None:
            self.P[3, 3] += self.SURFACE ** 2
        below = self.x[0] - measured                        # height of the surface if nothing else changed
        gate = lambda var: max(self.GATE * (var + self.NOISE ** 2) ** 0.5, self.MIN_GATE)
        floor_gate = gate(self.P[0, 0])
        if on_ground or below < min(floor_gate, 0.06):
            # A range as long as the height is the floor.  If it is longer, the height was wrong.
            self._floor()
            if below < -floor_gate:
                self.P[0, 0] += below * below
                self.P[1, 1] += 1e-3
        elif abs(below - self.x[3]) > gate(RANGE @ self.P @ RANGE):
            if self.since is None:
                self.since = t
            self.x[3] = below
            self.P[3] = self.P[0]
            self.P[:, 3] = self.P[:, 0]
            self.P[3, 3] = self.P[0, 0] + self.NOISE ** 2
        k = self.P @ RANGE / (RANGE @ self.P @ RANGE + self.NOISE ** 2)
        self.x = self.x + k * (measured - RANGE @ self.x)
        self.P = self.P - np.outer(k, RANGE @ self.P)
        self._lose_patience(t, dt)
        lag = self.x[0] - self.h
        self.h += min(max(lag, -self.SLEW * dt), self.SLEW * dt)
        self.sigma = 0.02 if abs(lag) < 0.03 else 0.1
        return self.h

    def _floor(self):
        self.x[3] = 0.0
        self.P[3] = self.P[:, 3] = 0.0
        self.since = self.small_since = None

    def _lose_patience(self, t, dt):
        if self.since is None:
            return
        small = self.x[3] < self.SMALL
        if not small:
            self.small_since = None
        elif self.small_since is None:
            self.small_since = t
        if t - self.since > self.PATIENCE or small and t - self.small_since > self.PATIENCE_SMALL:
            d = min(self.x[3], (self.RELEASE_SMALL if small else self.RELEASE) * dt)
            self.x[3] -= d
            self.x[0] -= d
            if self.x[3] < 0.03:
                self._floor()
