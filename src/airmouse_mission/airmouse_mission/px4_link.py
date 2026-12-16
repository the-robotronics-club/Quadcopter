"""MAVLink connection between the companion computer and PX4.

Arena frame: x east, y north, z up, yaw counter-clockwise from east.
PX4 frame:   NED.  The EKF is fed the arena pose, so PX4's local frame *is* the
arena frame apart from the axis swap done here.
"""
import math
import os
import threading
import time
from bisect import bisect_left
from collections import deque

os.environ.setdefault('MAVLINK20', '1')
from pymavlink import mavutil  # noqa: E402

from .slam import wrap  # noqa: E402

MAV = mavutil.mavlink
NAN = float('nan')
G = 9.80665


class State:
    __slots__ = ('t', 'x', 'y', 'z', 'vx', 'vy', 'vz', 'roll', 'pitch', 'yaw')

    def __init__(self, t, x, y, z, vx, vy, vz, roll, pitch, yaw):
        self.t, self.x, self.y, self.z = t, x, y, z
        self.vx, self.vy, self.vz = vx, vy, vz
        self.roll, self.pitch, self.yaw = roll, pitch, yaw


class Px4Link:
    def __init__(self, url='udpin:127.0.0.1:14540', on_text=None):
        self.m = mavutil.mavlink_connection(url, source_system=1,
                                            source_component=MAV.MAV_COMP_ID_ONBOARD_COMPUTER)
        self.lock = threading.Lock()
        self.att, self.pos = deque(maxlen=400), deque(maxlen=200)
        self.accel = deque(maxlen=400)      # (t, upward acceleration without gravity)
        self.armed, self.offboard, self.landed = False, False, True
        self.mode = 0
        self.battery, self.voltage = 1.0, 0.0
        self.last_rx = 0.0
        self.connected = False
        self.on_text = on_text or (lambda s: None)
        self.acks = deque(maxlen=20)
        self.run = True
        self.thread = threading.Thread(target=self._rx, daemon=True)
        self.thread.start()

    # -- receive ----------------------------------------------------------
    def _rx(self):
        last_hb = 0.0
        asked = False
        while self.run:
            try:
                msg = self.m.recv_match(blocking=True, timeout=0.2)
            except OSError:
                continue
            now = time.monotonic()
            if now - last_hb > 0.5 and self.connected:
                last_hb = now
                with self.lock:
                    self.m.mav.heartbeat_send(MAV.MAV_TYPE_ONBOARD_CONTROLLER, MAV.MAV_AUTOPILOT_INVALID, 0, 0,
                                              MAV.MAV_STATE_ACTIVE)
            if msg is None:
                continue
            t = msg.get_type()
            if t == 'BAD_DATA':
                continue
            self.last_rx = now
            if t == 'ATTITUDE':
                self.att.append((msg.time_boot_ms * 1e-3, msg.roll, -msg.pitch, wrap(math.pi / 2 - msg.yaw)))
            elif t == 'HIGHRES_IMU' and self.att:
                _, roll, pitch, _ = self.att[-1]
                down = (math.sin(pitch) * msg.xacc
                        + math.cos(pitch) * (math.sin(roll) * msg.yacc + math.cos(roll) * msg.zacc))
                self.accel.append((msg.time_usec * 1e-6, -down - G))
            elif t == 'LOCAL_POSITION_NED':
                self.pos.append((msg.time_boot_ms * 1e-3, msg.y, msg.x, -msg.z, msg.vy, msg.vx, -msg.vz))
            elif t == 'HEARTBEAT' and msg.get_srcComponent() == MAV.MAV_COMP_ID_AUTOPILOT1:
                self.armed = bool(msg.base_mode & MAV.MAV_MODE_FLAG_SAFETY_ARMED)
                self.mode = (msg.custom_mode >> 16) & 0xFF
                self.offboard = self.mode == 6
                if not self.connected:
                    self.connected = True
                if not asked:
                    asked = True
                    for mid, hz in ((MAV.MAVLINK_MSG_ID_ATTITUDE, 100), (MAV.MAVLINK_MSG_ID_LOCAL_POSITION_NED, 50),
                                    (MAV.MAVLINK_MSG_ID_BATTERY_STATUS, 2), (MAV.MAVLINK_MSG_ID_EXTENDED_SYS_STATE, 5),
                                    (MAV.MAVLINK_MSG_ID_HIGHRES_IMU, 100), (MAV.MAVLINK_MSG_ID_ATTITUDE_QUATERNION, -1),
                                    (MAV.MAVLINK_MSG_ID_ODOMETRY, -1), (MAV.MAVLINK_MSG_ID_ATTITUDE_TARGET, -1),
                                    (MAV.MAVLINK_MSG_ID_POSITION_TARGET_LOCAL_NED, -1)):
                        self.command(MAV.MAV_CMD_SET_MESSAGE_INTERVAL, mid, 1e6 / hz if hz > 0 else -1)
            elif t == 'BATTERY_STATUS':
                if msg.battery_remaining >= 0:
                    self.battery = msg.battery_remaining / 100.0
                self.voltage = sum(v for v in msg.voltages if v != 65535) / 1000.0
            elif t == 'EXTENDED_SYS_STATE':
                self.landed = msg.landed_state == MAV.MAV_LANDED_STATE_ON_GROUND
            elif t == 'STATUSTEXT':
                self.on_text(msg.text)
            elif t == 'COMMAND_ACK':
                self.acks.append((msg.command, msg.result))
            elif t == 'TIMESYNC' and msg.tc1 == 0 and self.att:
                with self.lock:
                    self.m.mav.timesync_send(int(self.att[-1][0] * 1e9), msg.ts1)

    @property
    def now(self):
        """PX4 clock [s]; identical to simulated time in SITL."""
        return self.att[-1][0] if self.att else 0.0

    def state(self, t=None):
        """Vehicle state, interpolated at time t (latest if None)."""
        att, pos = list(self.att), list(self.pos)
        if not att:
            return None
        if not pos:
            pos = [(att[-1][0], 0, 0, 0, 0, 0, 0)]
        if t is None:
            a, p = att[-1], pos[-1]
            dt = min(max(a[0] - p[0], 0.0), 0.1)
            return State(a[0], p[1] + p[4]*dt, p[2] + p[5]*dt, p[3] + p[6]*dt, p[4], p[5], p[6], a[1], a[2], a[3])
        a = self._interp(att, t, (3,))
        p = self._interp(pos, t, ())
        return State(t, *p, *a)

    @staticmethod
    def _interp(buf, t, angles):
        k = bisect_left(buf, (t,))
        if k <= 0:
            return buf[0][1:]
        if k >= len(buf):
            return buf[-1][1:]
        a, b = buf[k - 1], buf[k]
        f = (t - a[0]) / max(b[0] - a[0], 1e-6)
        return tuple(wrap(u + f * wrap(v - u)) if i + 1 in angles else u + f * (v - u)
                     for i, (u, v) in enumerate(zip(a[1:], b[1:])))

    # -- transmit ---------------------------------------------------------
    def command(self, cmd, *p):
        p = list(p) + [0.0] * (7 - len(p))
        with self.lock:
            self.m.mav.command_long_send(1, 1, cmd, 0, *[float(v) for v in p])

    def send_pose(self, t, x, y, z, roll, pitch, yaw, sigma_xy=0.02, sigma_yaw=0.015, sigma_z=0.02):
        """External-vision pose.  Every value must be finite or PX4 drops the sample."""
        cov = [0.0] * 21
        cov[0] = cov[6] = sigma_xy ** 2
        cov[11] = sigma_z ** 2
        cov[15] = cov[18] = 0.02 ** 2
        cov[20] = sigma_yaw ** 2
        with self.lock:
            self.m.mav.vision_position_estimate_send(int(t * 1e6), y, x, -z, roll, -pitch,
                                                     wrap(math.pi / 2 - yaw), cov)

    def setpoint(self, x, y, z, vx, vy, vz, yaw, ax=0.0, ay=0.0):
        """Position set-point with velocity and acceleration feed-forward."""
        with self.lock:
            self.m.mav.set_position_target_local_ned_send(
                int(self.now * 1000), 1, 1, MAV.MAV_FRAME_LOCAL_NED, 0x800,
                y, x, -z, vy, vx, -vz, ay, ax, 0, wrap(math.pi / 2 - yaw), 0)

    def arm(self):
        self.command(MAV.MAV_CMD_COMPONENT_ARM_DISARM, 1)

    def kill(self):
        """Emergency stop: motors off immediately, in any state."""
        self.command(MAV.MAV_CMD_COMPONENT_ARM_DISARM, 0, 21196)

    def mode_offboard(self):
        self.command(MAV.MAV_CMD_DO_SET_MODE, 1, 6)

    def mode_land(self):
        self.command(MAV.MAV_CMD_DO_SET_MODE, 1, 4, 6)
