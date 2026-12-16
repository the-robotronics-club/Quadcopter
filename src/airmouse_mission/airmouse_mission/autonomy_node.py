#!/usr/bin/env python3
"""AirMouse onboard autonomy: the whole mission from take-off to landing.

Inputs : lidar scan, down rangefinder, survivor detections, PX4 state (MAVLink)
Outputs: vision pose + set-points to PX4; map, tags, pose and status to the GCS
Operator inputs accepted, per the rulebook: START, RECALL, ABORT, ESTOP.
"""
import json
import math
import threading
import time
from collections import deque

import numpy as np
import rclpy
from geometry_msgs.msg import Point, PoseStamped, TransformStamped
from nav_msgs.msg import OccupancyGrid, Path
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import LaserScan
from std_msgs.msg import ColorRGBA, Empty, String
from tf2_ros import TransformBroadcaster
from vision_msgs.msg import Detection3DArray
from visualization_msgs.msg import Marker, MarkerArray

from .explorer import LOOKS, Explorer
from .gridmap import N, WALL, GridMap, cell_name
from .planner import CostMap, Follower
from .height import HeightFilter
from .px4_link import NAN, Px4Link
from .slam import LidarSlam, wrap
from .survivors import SurvivorMap

ALT = 1.25                 # cruise height: mid-way between rubble and the net
MISSION_LIMIT = 30 * 60.0  # rulebook flying-time limit
CAM_POS, CAM_TILT = (0.150, -0.045), math.radians(20)
PAD_Y = -0.60
RESPONSE = 0.20            # s, attitude + velocity loop delay compensated by the feed-forward
LINK_TIMEOUT = 4.0         # s without a GCS heartbeat before autonomous recall
PHASES = ['PREFLIGHT', 'READY', 'TAKEOFF', 'ENTER', 'EXPLORE', 'RETURN', 'EXIT', 'LAND', 'COMPLETE',
          'ABORT', 'ABORTED', 'ESTOP']


def stamp(m):
    return m.header.stamp.sec + m.header.stamp.nanosec * 1e-9


class Autonomy(Node):
    def __init__(self):
        super().__init__('airmouse_autonomy')
        P = lambda n, d: self.declare_parameter(n, d).value
        self.entry = int(P('entry_column', 7))          # which grid column the pad is placed at
        self.vmax = P('max_speed', 1.2)
        self.bat_recall = P('battery_recall', 0.25)
        # Test hook: pretend the permitted area ends at this y, to exercise the geofence failsafe.
        self.fence_north = P('geofence_north', float(N))
        self.url = P('px4_url', 'udpin:127.0.0.1:14540')
        box = P('black_box', '')
        self.box = open(box, 'w', buffering=1 << 14) if box else None
        if self.box:
            self.det_log = open(box.replace('.csv', '') + '_detections.csv', 'w', buffering=1)
            self.det_log.write('t,kind,conf,x,y,yaw,px,py,pz,unsure\n')
            self.box.write('t,phase,x,y,z,yaw,vx,vy,roll,pitch,sp_x,sp_y,sp_z,sp_yaw,sp_v,slam_x,slam_y,slam_yaw,'
                           'quality,goal_x,goal_y,remaining,limit,plan_busy,height,surface\n')

        self.pad = np.array([self.entry + 0.5, PAD_Y])
        self.home = np.array([self.entry + 0.5, 0.5])
        self.slam = LidarSlam((*self.pad, math.pi / 2))
        self.grid = GridMap()
        self.grid.lh[self.entry, 0] = -GridMap.LIMIT    # the designated entry is known to be open
        self.cmap = CostMap(self.entry)
        self.explorer = Explorer(self.grid, (self.entry, 0))
        self.survivors = SurvivorMap()
        self.follower = None

        self.phase, self.phase_t = 'PREFLIGHT', 0.0
        self.reason = ''
        self.events = deque(maxlen=60)
        self.t_takeoff = self.t_end = None
        self.scan_prev = None
        self.scan_t = -1.0
        self.good_scans, self.bad_since = 0, None
        self.range_h, self.range_t = None, -1.0
        self.height = HeightFilter()
        self.accel_t = 0.0
        self.trail = [self.pad.copy()]
        self.dist = 0.0
        self.z_sp = 0.0
        self.arm_try = -9.0
        self.home_cost, self.home_cost_t = np.zeros((N, N)), -99.0
        self.plan_req = threading.Event()
        self.plan_lock = threading.Lock()
        self.plan_result, self.plan_busy = None, False
        self.next_plan = 0.0
        self.goal_xy = None
        self.route_fail = None
        self.gcs_wall = None
        self.vmask = 1.0
        self.ctrl_t = None
        self.announced = set()
        self.fence_hit = False
        self.braking = False
        self.det_times = deque(maxlen=40)
        self.det_warned = False
        self.sp_hist = deque(maxlen=60)
        self.battery = 1.0

        self.px4 = Px4Link(self.url, on_text=lambda s: self.log('PX4: ' + s))
        be = QoSProfile(depth=3, reliability=ReliabilityPolicy.BEST_EFFORT)
        latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                             durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(LaserScan, '/airmouse/scan', self.on_scan, be)
        self.create_subscription(LaserScan, '/airmouse/range_down', self.on_range, be)
        self.create_subscription(Detection3DArray, '/airmouse/detections', self.on_detections, 10)
        self.create_subscription(String, '/gcs/command', self.on_command, 10)
        self.create_subscription(Empty, '/gcs/heartbeat', self.on_heartbeat, 10)
        self.pub_map = self.create_publisher(OccupancyGrid, '/airmouse/map', latched)
        self.pub_mark = self.create_publisher(MarkerArray, '/airmouse/markers', latched)
        self.pub_status = self.create_publisher(String, '/airmouse/status', 10)
        self.pub_report = self.create_publisher(String, '/airmouse/map_report', latched)
        self.pub_pose = self.create_publisher(PoseStamped, '/airmouse/pose', 10)
        self.pub_path = self.create_publisher(Path, '/airmouse/trail', 10)
        self.pub_plan = self.create_publisher(Path, '/airmouse/plan', 10)
        self.pub_lidar = self.create_publisher(Marker, '/airmouse/lidar_points', be)
        self.tf = TransformBroadcaster(self)
        self.create_timer(1 / 30, self.control)
        self.create_timer(0.5, self.publish_map)
        self.create_timer(0.2, self.publish_status)
        threading.Thread(target=self.planner_loop, daemon=True).start()
        self.log('Onboard computer started, waiting for sensors and PX4')

    # ---------------------------------------------------------------- utils
    def log(self, text):
        t = self.px4.now if hasattr(self, 'px4') else 0.0
        self.events.append((round(t - self.t_takeoff, 1) if self.t_takeoff else 0.0, text))
        self.get_logger().info(text)

    def set_phase(self, phase, reason=''):
        if phase == self.phase:
            return
        if self.phase == 'EXPLORE':
            self.survivors.settle(self.grid, self.px4.now)
        self.phase, self.phase_t = phase, self.px4.now
        if reason:
            self.reason = reason
        self.log(f'{phase}' + (f': {reason}' if reason else ''))

    @property
    def flying(self):
        return self.phase in ('TAKEOFF', 'ENTER', 'EXPLORE', 'RETURN', 'EXIT', 'LAND', 'ABORT')

    # ------------------------------------------------------------- operator
    def on_heartbeat(self, _):
        self.gcs_wall = time.monotonic()

    def link_ok(self):
        return self.gcs_wall is not None and time.monotonic() - self.gcs_wall < LINK_TIMEOUT

    def on_command(self, m):
        c = m.data.strip().upper()
        self.log(f'Operator command received: {c}')
        if c == 'START':
            if self.phase == 'READY':
                self.follower = Follower(self.slam.pose[:2])
                self.explorer.yaw = float(self.slam.pose[2])
                self.set_phase('TAKEOFF')
            else:
                self.log(f'START ignored in {self.phase}')
        elif c == 'RECALL':
            self.recall('operator emergency recall')
        elif c == 'ABORT' and self.flying:
            self.abort('operator abort')
        elif c == 'ESTOP':
            self.px4.kill()
            self.set_phase('ESTOP', 'operator emergency stop, motors off')
            self.t_end = self.px4.now

    def recall(self, why):
        """Fly back to the exit along the mapped route and land on the pad."""
        if self.phase in ('ENTER', 'EXPLORE'):
            self.goal_xy = None
            self.next_plan = 0.0
            self.set_phase('RETURN', why)
        elif self.phase == 'TAKEOFF':
            self.set_phase('LAND', why)

    def abort(self, why):
        """Land on the spot."""
        self.px4.mode_land()
        self.set_phase('ABORT', why)

    # -------------------------------------------------------------- sensors
    def on_range(self, m):
        r = np.asarray(m.ranges)
        r = r[np.isfinite(r)]
        s = self.px4.state()
        if not len(r) or s is None:
            return
        # sensor sits 0.05 m below and 0.09 m behind the body origin
        h = float(np.median(r)) * math.cos(s.roll) * math.cos(s.pitch) + 0.05 - 0.09 * math.sin(s.pitch)
        t = stamp(m)
        while self.px4.accel and self.px4.accel[0][0] <= t:
            ta, a = self.px4.accel.popleft()
            self.height.predict(a, min(max(ta - self.accel_t, 0.0), 0.1))
            self.accel_t = max(ta, self.accel_t)
        on_ground = not (self.flying and self.px4.armed)
        self.range_h, self.range_t = self.height.update(t, h, on_ground), t

    def on_scan(self, m):
        t = stamp(m)
        s = self.px4.state(t)
        if s is None or not self.px4.connected:
            return
        ang = m.angle_min + np.arange(len(m.ranges)) * m.angle_increment
        z = s.z if self.flying else (self.range_h or 0.11)
        pts = self.slam.level(m.ranges, ang, s.roll, s.pitch, z)
        pred = self.slam.pose.copy()
        if self.scan_prev is not None and self.px4.armed:
            p = self.scan_prev
            off = wrap(pred[2] - p.yaw)
            c, sn = math.cos(off), math.sin(off)
            dx, dy = s.x - p.x, s.y - p.y
            if math.hypot(dx, dy) < 0.6:
                pred += [c * dx - sn * dy, sn * dx + c * dy, wrap(s.yaw - p.yaw)]
        # On the pad and while climbing only align to the grid; map once level at altitude.
        learn = self.flying and s.z > 0.9
        if learn:
            self.announced.add('map')
        self.slam.update(pts, pred, learn=learn)
        self.scan_prev = s
        self.scan_t = t

        if int(t * 10) % 2 == 0:
            self.publish_lidar(pts)

        if self.slam.quality > 0.45:
            self.good_scans += 1
            self.bad_since = None
        else:
            self.bad_since = self.bad_since or t

        # propagate from scan time to now with the EKF, so PX4 sees no delay
        n = self.px4.state()
        x = self.slam.pose[0] + (n.x - s.x if self.px4.armed else 0)
        y = self.slam.pose[1] + (n.y - s.y if self.px4.armed else 0)
        yaw = wrap(self.slam.pose[2] + (wrap(n.yaw - s.yaw) if self.px4.armed else 0))
        h = self.range_h if self.range_h is not None and t - self.range_t < 0.3 else n.z
        if self.slam.quality > 0.3 and np.isfinite([x, y, h, yaw]).all():
            self.px4.send_pose(n.t, x, y, h, n.roll, n.pitch, yaw, sigma_z=self.height.sigma)

        if self.flying and s.z > 0.9 and self.slam.quality > 0.45 and abs(s.roll) < 0.3 and abs(s.pitch) < 0.3:
            yaw0 = self.slam.pose[2]
            c, sn = math.cos(yaw0), math.sin(yaw0)
            w = pts @ np.array([[c, sn], [-sn, c]]) + self.slam.pose[:2]
            with self.plan_lock:
                self.grid.integrate(self.slam.pose[:2], w)
                self.cmap.add_obstacles(self.slam.pose[:2], w)

    def on_detections(self, m):
        s = self.px4.state(stamp(m))
        self.det_times.append(stamp(m))
        if s is None or not self.flying or s.z < 0.8:
            return
        cy, sy = math.cos(s.yaw), math.sin(s.yaw)
        cam = np.array([s.x + cy * CAM_POS[0], s.y + sy * CAM_POS[0]])
        with self.plan_lock:
            self.explorer.cover(s.x, s.y, s.yaw)
            for d in m.detections:
                q, conf = d.results[0].pose.pose.position, d.results[0].hypothesis.score
                tilt = CAM_TILT + s.pitch
                fwd = q.x * math.cos(tilt) + q.z * math.sin(tilt)
                up = -q.x * math.sin(tilt) + q.z * math.cos(tilt)
                left = q.y * math.cos(s.roll) - up * math.sin(s.roll)
                p = [cam[0] + cy * fwd - sy * left, cam[1] + sy * fwd + cy * left]
                z = s.z + CAM_POS[1] + up
                if d.results[0].hypothesis.class_id == 'survivor':
                    track = self.survivors.add(self.grid, cam, p, z, conf, s.t)
                    unsure = track is not None and not track.solid
                else:
                    unsure = math.dist(cam, p) < 4.5 and bool(self.grid.visible(cam, [p], margin=0.0)[0])
                    if unsure:
                        self.survivors.partial.append((*p, conf))
                if unsure and 0 < p[0] < N and 0 < p[1] < N and not self.survivors.known(p):
                    self.explorer.hint(np.array(p), s.t)
                if self.box:
                    self.det_log.write(f'{s.t:.2f},{d.results[0].hypothesis.class_id},{conf:.2f},{s.x:.2f},{s.y:.2f},'
                                       f'{s.yaw:.2f},{p[0]:.2f},{p[1]:.2f},{z:.2f},{int(unsure)}\n')
            tags = self.survivors.report()
            self.cmap.keepout = [(k['x'], k['y']) for k in tags]
        for k in tags:
            key = ('tag', k['id'], k['grid'])
            if key not in self.announced:
                self.announced.add(key)
                self.log(f'Survivor {k["id"]} tagged at grid {k["grid"]}')

    # ------------------------------------------------------------- planning
    def planner_loop(self):
        """Route planning runs in its own thread so set-points never stall."""
        while rclpy.ok():
            self.plan_req.wait()
            self.plan_req.clear()
            try:
                self.plan_result = self.make_plan()
            except Exception as e:                      # keep flying on the old path
                self.get_logger().error(f'planner: {e!r}')
                self.plan_result = None
            self.plan_busy = False

    def make_plan(self):
        with self.plan_lock:
            g = GridMap()
            g.lv, g.lh, g.seen = self.grid.lv.copy(), self.grid.lh.copy(), self.grid.seen.copy()
            obstacles, keepout = self.cmap.obstacles.copy(), list(self.cmap.keepout)
        cm = CostMap(self.entry)
        cm.obstacles, cm.keepout = obstacles, keepout
        cm.rebuild(g)
        start = self.follower.pos.copy()
        routes = cm.solve(start)
        if routes is None:
            return {'phase': self.phase, 'goal': None, 'path': None, 'start': start, 'blocked': True}
        if self.phase in ('RETURN', 'EXIT'):
            path = routes.path_to(self.pad)
            return {'phase': self.phase, 'goal': self.pad, 'path': path, 'start': start, 'blocked': path is None}
        todo, reach = self.explorer.todo()
        now = self.px4.now
        if now - self.home_cost_t > 4.0:
            hm = cm.solve(self.home)
            if hm is not None:
                hc = hm.cost_to(g.centres).reshape(N, N)
                self.home_cost = np.where(np.isfinite(hc), hc, 0.0)
                self.home_cost_t = now
        goal = None
        if todo.any():
            goal = self.explorer.choose(routes, self.home_cost, reach, todo)
        if goal is None:
            return {'phase': self.phase, 'goal': None, 'path': None, 'start': start, 'blocked': False, 'done': True}
        gp = np.array(goal) + 0.5
        path = routes.path_to(gp) if np.hypot(*(gp - start)) > 0.08 else None
        return {'phase': self.phase, 'goal': gp, 'path': path, 'start': start, 'blocked': False}

    def apply_plan(self):
        r, self.plan_result = self.plan_result, None
        if r is None or r['phase'] != self.phase:
            return
        if r.get('done'):
            if self.phase == 'EXPLORE':
                self.set_phase('RETURN', 'search complete')
                self.next_plan = 0.0
            return
        if r['blocked']:
            self.route_fail = self.route_fail or self.px4.now
            return
        self.route_fail = None
        self.goal_xy = r['goal']
        if r['path'] is None:
            return
        # the set-point moved on while we were planning: join the new path ahead of it
        p, cur = r['path'], self.follower.pos
        self.braking = self.follower.reverses(p)
        if self.braking:                     # stop first, then plan again from there
            self.next_plan = 0.0
            return
        k = int(np.argmin(np.hypot(*(p[:30] - cur).T)))
        tail = p[k + 1:] if k + 1 < len(p) else p[-1:]
        self.follower.set_path(np.vstack([cur, tail]))

    # -------------------------------------------------------------- control
    def failsafes(self, s):
        if self.phase in ('ENTER', 'EXPLORE', 'TAKEOFF'):
            if not self.link_ok():
                self.recall('GCS link lost')
            elif self.px4.battery < self.bat_recall:
                self.recall(f'low battery ({self.px4.battery*100:.0f} %)')
            elif self.t_takeoff and s.t - self.t_takeoff > MISSION_LIMIT - 180:
                self.recall('flying-time limit approaching')
        if self.phase in ('ENTER', 'EXPLORE', 'RETURN', 'EXIT'):
            inside = (0 <= s.x <= N and 0 <= s.y <= N) or (abs(s.x - self.pad[0]) < 0.75 and -1.4 < s.y <= 0.1)
            if not inside or s.z > 2.15:
                self.abort('geofence breach: outside the arena')
            elif s.y > self.fence_north and not self.fence_hit:
                self.fence_hit = True
                self.follower.stop()
                self.recall('geofence breach')
            if self.bad_since and s.t - self.bad_since > 3.0:
                self.abort('localisation lost')
            if self.px4.mode != 6 and s.t - self.phase_t > 3.0:
                self.set_phase('ABORT', 'PX4 left offboard mode')

    def control(self):
        s = self.px4.state()
        if s is None:
            return
        dt = 0.0 if self.ctrl_t is None else min(max(s.t - self.ctrl_t, 0.0), 0.2)
        if dt < 0.015 and self.ctrl_t is not None:
            return
        self.ctrl_t = s.t
        if self.px4.armed or not self.flying and self.t_end is None:
            self.battery = self.px4.battery          # keep the landing value for the report
        pos = np.array([s.x, s.y])
        if self.flying and np.hypot(*(pos - self.trail[-1])) > 0.05:
            self.dist += float(np.hypot(*(pos - self.trail[-1])))
            self.trail.append(pos)

        if self.phase == 'PREFLIGHT':
            fresh = s.t - self.scan_t < 1.0 and s.t - self.range_t < 1.0
            e = math.hypot(s.x - self.slam.pose[0], s.y - self.slam.pose[1])
            if (self.good_scans > 30 and fresh and e < 0.08 and abs(wrap(s.yaw - self.slam.pose[2])) < 0.06
                    and self.link_ok() and self.count_publishers('/airmouse/detections')):
                x, y, yaw = self.slam.pose
                self.log(f'Self-aligned to grid: pad offset {100*(x-self.pad[0]):+.0f}, {100*(y-self.pad[1]):+.0f} cm, '
                         f'heading error {math.degrees(wrap(yaw-math.pi/2)):+.1f} deg')
                self.set_phase('READY', 'press START')
            return
        if self.phase in ('READY', 'COMPLETE', 'ABORTED', 'ESTOP'):
            return

        self.failsafes(s)
        f = self.follower
        if self.phase == 'TAKEOFF':
            if self.t_takeoff is None:
                self.z_sp = s.z
                self.px4.setpoint(*f.pos, s.z, 0, 0, 0, self.explorer.yaw)
                if s.t - self.phase_t > 0.7 and s.t - self.arm_try > 1.0:
                    self.arm_try = s.t
                    if not self.px4.offboard:
                        self.px4.mode_offboard()
                    elif not self.px4.armed:
                        self.px4.arm()
                if self.px4.armed and self.px4.offboard:
                    self.t_takeoff = s.t
                    self.log('Armed, mission clock started')
                elif s.t - self.phase_t > 20:
                    self.set_phase('PREFLIGHT', 'arming refused')
                return
            climb = self.z_sp < ALT
            self.z_sp = min(ALT, self.z_sp + 0.55 * dt)
            f.step(dt, 0.3, pos)
            self.explorer.yaw = wrap(self.explorer.yaw + np.clip(wrap(math.pi/2 - self.explorer.yaw), -dt, dt))
            self.px4.setpoint(*f.pos, self.z_sp, 0, 0, 0.5 if climb else 0.0, self.explorer.yaw)
            if not climb and abs(s.z - ALT) < 0.12 and 'map' in self.announced and s.t - self.t_takeoff > 4:
                f.set_path(np.array([f.pos, [self.pad[0], 0.0], self.home]))
                self.set_phase('ENTER', 'entering through the designated opening')
            return

        if self.phase == 'ENTER':
            if f.remaining < 0.15:
                self.set_phase('EXPLORE', 'autonomous search')
                self.next_plan = 0.0
        if self.phase in ('EXPLORE', 'RETURN', 'EXIT'):
            if self.plan_result is not None:
                self.apply_plan()
            if s.t >= self.next_plan and not self.plan_busy:
                self.next_plan = s.t + (0.5 if self.phase == 'EXPLORE' else 1.5)
                self.plan_busy = True
                self.plan_req.set()
            if self.route_fail and s.t - self.route_fail > 15:
                self.abort('no safe route')
            low = self.detector_rate(s.t) < 2.0
            if low != self.det_warned:
                self.det_warned = low
                self.log('Survivor camera stalled, holding' if low else 'Survivor camera running')
        if self.phase == 'EXPLORE':
            with self.plan_lock:
                todo, _ = self.explorer.todo()
                at = self.goal_xy is not None and np.hypot(*(self.goal_xy - pos)) < 0.15
                self.explorer.waiting(s.t, at and not self.det_warned, todo)
                a = f.ahead(0.5) - pos
                py = math.atan2(a[1], a[0]) if np.hypot(*a) > 0.15 else None
                yaw, pending = self.explorer.look(pos, py, todo, dt)
            limit = self.vmax if pending == 0 else 0.55
        else:
            a = f.ahead(0.5) - pos
            if np.hypot(*a) > 0.15 and self.phase != 'LAND':
                e = wrap(math.atan2(a[1], a[0]) - self.explorer.yaw)
                self.explorer.yaw = wrap(self.explorer.yaw + float(np.clip(e, -2 * dt, 2 * dt)))
            yaw, limit = self.explorer.yaw, self.vmax
        if self.phase == 'EXPLORE' and self.det_warned:
            limit = 0.0                                    # never search blind
        if self.braking or (self.bad_since and s.t - self.bad_since > 0.4):
            limit = 0.0                                    # hold still until SLAM recovers
        if s.y < 0.6 and self.phase in ('ENTER', 'EXIT'):
            limit = min(limit, 0.5)

        if self.phase == 'RETURN' and s.y < 0.9 and abs(s.x - self.pad[0]) < 0.5:
            self.set_phase('EXIT', 'leaving through the designated exit')
        if self.phase == 'EXIT' and np.hypot(*(pos - self.pad)) < 0.10 and np.hypot(s.vx, s.vy) < 0.15:
            f.stop()
            f.pos = self.pad.copy()
            self.set_phase('LAND')
        if self.phase == 'LAND':
            f.vel[:] = 0
            on_pad = np.hypot(*(pos - f.pos)) < 0.12
            if self.z_sp > 0.22:
                self.z_sp -= (0.40 if self.z_sp > 0.6 else 0.22) * dt if on_pad else 0.0
                self.px4.setpoint(*f.pos, self.z_sp, 0, 0, 0, yaw)
            elif self.px4.offboard:
                self.px4.setpoint(*f.pos, self.z_sp, 0, 0, 0, yaw)
                if s.t - self.arm_try > 0.5:
                    self.arm_try = s.t
                    self.px4.mode_land()
            self.finish(s, 'COMPLETE')
            return
        if self.phase == 'ABORT':
            if self.px4.offboard and s.t - self.arm_try > 0.5:
                self.arm_try = s.t
                self.px4.mode_land()
            self.finish(s, 'ABORTED')
            return
        # Velocity and acceleration lead the position set-point by the vehicle's
        # response time; otherwise the position loop adds speed and overshoots.
        p, v = f.step(dt, limit, pos)
        self.sp_hist.append((s.t, p.copy()))
        p = self.delayed_sp(s.t)
        self.px4.setpoint(p[0], p[1], ALT, v[0], v[1], 0, yaw, *f.acc)
        if self.box:
            g = self.goal_xy if self.goal_xy is not None else (NAN, NAN)
            self.box.write(','.join(str(round(q, 3)) if not isinstance(q, str) else q for q in (
                s.t, self.phase, s.x, s.y, s.z, s.yaw, s.vx, s.vy, s.roll, s.pitch, p[0], p[1], ALT, yaw, f.v,
                *self.slam.pose, self.slam.quality, *g, f.remaining, limit, float(self.plan_busy),
                self.height.h, self.height.x[3])) + '\n')

    def delayed_sp(self, t):
        """Set-point position RESPONSE seconds ago."""
        best = self.follower.pos
        for tk, p in reversed(self.sp_hist):
            best = p
            if tk <= t - RESPONSE:
                break
        return best

    def finish(self, s, phase):
        if not self.px4.armed:
            self.t_end = s.t
            n = len(self.survivors.report())
            if phase == 'COMPLETE':
                self.set_phase(phase, f'landed on pad, {n} survivors tagged')
            else:
                self.set_phase(phase, self.reason)
            self.publish_map()

    def detector_rate(self, now):
        """Processed camera frames per second over the last 3 s."""
        return sum(now - 3.2 < t <= now for t in list(self.det_times)) / 3.0

    # -------------------------------------------------------------- outputs
    def publish_lidar(self, pts):
        q = Marker()
        q.header.frame_id, q.header.stamp = 'map', self.get_clock().now().to_msg()
        q.ns, q.type = 'lidar', Marker.POINTS
        q.scale.x = q.scale.y = 0.05
        q.color = ColorRGBA(r=1.0, g=0.35, b=0.65, a=0.9)
        c, sn = math.cos(self.slam.pose[2]), math.sin(self.slam.pose[2])
        w = pts[::3] @ np.array([[c, sn], [-sn, c]]) + self.slam.pose[:2]
        q.points = [Point(x=float(a), y=float(b), z=0.1) for a, b in w]
        self.pub_lidar.publish(q)

    def publish_status(self):
        s = self.px4.state()
        if s is None:
            return
        now = self.get_clock().now().to_msg()
        if self.flying or self.phase == 'READY':
            x, y, z, yaw = (s.x, s.y, s.z, s.yaw)
        else:
            (x, y, yaw), z = self.slam.pose, (self.range_h or 0.11)
        ps = PoseStamped()
        ps.header.frame_id, ps.header.stamp = 'map', now
        ps.pose.position.x, ps.pose.position.y, ps.pose.position.z = float(x), float(y), float(z)
        ps.pose.orientation.z, ps.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        self.pub_pose.publish(ps)
        tf = TransformStamped()
        tf.header, tf.child_frame_id = ps.header, 'base_link'
        tf.transform.translation.x, tf.transform.translation.y = float(x), float(y)
        tf.transform.translation.z = float(z)
        tf.transform.rotation = ps.pose.orientation
        self.tf.sendTransform(tf)

        reach = self.grid.reachable((self.entry, 0))
        mapped = (self.grid.unknown_edges() == 0)
        searched = self.grid.seen >= LOOKS
        end = self.t_end or s.t
        c = (int(np.clip(x, 0, N - 1)), int(math.floor(y)))
        self.pub_status.publish(String(data=json.dumps({
            'phase': self.phase, 'reason': self.reason, 'time': round(end - self.t_takeoff, 1) if self.t_takeoff else 0.0,
            'limit': MISSION_LIMIT, 'detector_hz': round(self.detector_rate(s.t), 1), 'sim_time': round(s.t, 2), 'battery': round(self.battery, 3),
            'voltage': round(self.px4.voltage, 2), 'armed': self.px4.armed, 'offboard': self.px4.offboard,
            'link': self.link_ok(), 'slam_quality': round(self.slam.quality, 2),
            'pose': [round(float(x), 3), round(float(y), 3), round(float(z), 3), round(float(yaw), 3)],
            'cell': cell_name(*c) if c[1] >= 0 else 'PAD',
            'speed': round(math.hypot(s.vx, s.vy), 2) if self.flying else 0.0, 'distance': round(self.dist, 1),
            'mapped': int((mapped & reach).sum()), 'searched': int((searched & reach).sum()),
            'progress': round(self.explorer.progress(), 3),
            'survivors': self.survivors.report(), 'events': list(self.events)[-12:]})))

    def publish_map(self):
        now = self.get_clock().now().to_msg()
        with self.plan_lock:
            V, H = self.grid.V, self.grid.H
            reach = self.grid.reachable((self.entry, 0))
            rooms = self.grid.label_cells()
            searched = self.grid.seen >= LOOKS
            unknown = self.grid.unknown_edges()
            obst = self.cmap.obstacles >= 3.0
            tags = self.survivors.report()
        # occupancy image, 5 cm
        res, m = 0.05, 1.0
        n = int((N + 2 * m) / res)
        occ = np.full((n, n), -1, np.int8)
        k = lambda v: int(round((v + m) / res))
        for i in range(N):
            for j in range(N):
                if reach[i, j] or unknown[i, j] == 0:
                    occ[k(j):k(j + 1), k(i):k(i + 1)] = 0
        for i, j in np.argwhere(V == WALL):
            occ[k(j):k(j + 1) + 1, max(0, k(i) - 1):k(i) + 1] = 100
        for i, j in np.argwhere(H == WALL):
            occ[max(0, k(j) - 1):k(j) + 1, k(i):k(i + 1) + 1] = 100
        for a, b in np.argwhere(obst):
            x, y = self.cmap.world((a, b))
            occ[min(n - 1, k(y)), min(n - 1, k(x))] = 80
        g = OccupancyGrid()
        g.header.frame_id, g.header.stamp = 'map', now
        g.info.resolution, g.info.width, g.info.height = res, n, n
        g.info.origin.position.x = g.info.origin.position.y = -m
        g.info.origin.orientation.w = 1.0
        g.data = occ.ravel().tolist()
        self.pub_map.publish(g)

        ma, marks = MarkerArray(), []

        def mk(ns, mid, kind, scale, rgba, pos=None, text=''):
            q = Marker()
            q.header = g.header
            q.ns, q.id, q.type, q.action = ns, mid, kind, Marker.ADD
            q.scale.x, q.scale.y, q.scale.z = (float(v) for v in scale)
            q.color = ColorRGBA(r=float(rgba[0]), g=float(rgba[1]), b=float(rgba[2]), a=float(rgba[3]))
            q.pose.orientation.w = 1.0
            if pos is not None:
                q.pose.position.x, q.pose.position.y, q.pose.position.z = (float(v) for v in pos)
            q.text = text
            marks.append(q)
            return q

        pt = lambda x, y, z=0.0: Point(x=float(x), y=float(y), z=float(z))
        wipe = Marker()
        wipe.action = Marker.DELETEALL
        marks.append(wipe)
        lines = mk('grid', 0, Marker.LINE_LIST, (0.015, 0, 0), (0.35, 0.45, 0.6, 0.5))
        for i in range(N + 1):
            lines.points += [pt(i, 0, .01), pt(i, N, .01), pt(0, i, .01), pt(N, i, .01)]
        for i in range(N):
            mk('axis', i, Marker.TEXT_VIEW_FACING, (0, 0, 0.42), (0.75, 0.82, 0.9, 1), (i + .5, N + .35, .1), chr(65 + i))
            mk('axis', 100 + i, Marker.TEXT_VIEW_FACING, (0, 0, 0.42), (0.75, 0.82, 0.9, 1), (-.4, i + .5, .1), str(i + 1))
        for name, mask, rgba in (('searched', searched & reach & ~rooms, (0.10, 0.45, 0.75, 0.30)),
                                 ('rooms', searched & reach & rooms, (0.10, 0.65, 0.45, 0.35))):
            q = mk(name, 0, Marker.CUBE_LIST, (0.96, 0.96, 0.01), rgba)
            q.points = [pt(i + .5, j + .5, .005) for i, j in np.argwhere(mask)]
            if not q.points:
                marks.pop()
        w = mk('walls', 0, Marker.LINE_LIST, (0.09, 0, 0), (0.95, 0.96, 0.98, 1))
        for i, j in np.argwhere(V == WALL):
            w.points += [pt(i, j, .05), pt(i, j + 1, .05)]
        for i, j in np.argwhere(H == WALL):
            w.points += [pt(i, j, .05), pt(i + 1, j, .05)]
        if not w.points:
            marks.pop()
        e = self.entry
        q = mk('entry', 0, Marker.LINE_STRIP, (0.05, 0, 0), (1, .8, .1, 1))
        r = 0.305
        px, py = self.pad
        q.points = [pt(px-r, py-r, .05), pt(px+r, py-r, .05), pt(px+r, py+r, .05), pt(px-r, py+r, .05), pt(px-r, py-r, .05)]
        mk('entry', 1, Marker.TEXT_VIEW_FACING, (0, 0, 0.30), (1, .8, .1, 1), (e + (2.6 if e < N - 5 else -1.6), -.6, .1), 'ENTRY/EXIT')
        for k2 in tags:
            i, j = k2['cell']
            mk('survivor_cell', k2['id'], Marker.CUBE, (0.94, 0.94, 0.02), (1, .15, .1, .55), (i + .5, j + .5, .06))
            mk('survivor', k2['id'], Marker.SPHERE, (0.30, 0.30, 0.30), (1, .1, .05, 1), (k2['x'], k2['y'], .2))
            mk('survivor_tag', k2['id'], Marker.TEXT_VIEW_FACING, (0, 0, 0.44), (1, 1, 1, 1),
               (i + .5, j + .5, .6), f'S{k2["id"]} {k2["grid"]}')
        ma.markers = marks
        self.pub_mark.publish(ma)

        for pub, pts in ((self.pub_path, self.trail[::2]),
                         (self.pub_plan, self.follower.path if self.follower is not None
                          and self.follower.path is not None and self.flying else [])):
            path = Path()
            path.header = g.header
            for xy in pts:
                ps = PoseStamped()
                ps.header = g.header
                ps.pose.position = pt(xy[0], xy[1], .12)
                path.poses.append(ps)
            pub.publish(path)
        self.pub_report.publish(String(data=json.dumps({
            'V': V.tolist(), 'H': H.tolist(), 'survivors': tags, 'phase': self.phase,
            'rooms': rooms.astype(int).tolist(), 'searched': (searched & reach).astype(int).tolist()})))


def main():
    rclpy.init()
    n = Autonomy()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        n.px4.run = False
        if n.box:
            n.box.close()
            n.det_log.close()


if __name__ == '__main__':
    main()
