#!/usr/bin/env python3
"""Independent referee: the only node that reads ground truth.

It watches the true drone pose and contacts, compares what the ground station
displayed with the real arena and fills in the rulebook score sheet.  Nothing
it knows is published to the drone.
"""
import json
import math
import time

import numpy as np
import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from ros_gz_interfaces.msg import Contacts
from sensor_msgs.msg import Image
from std_msgs.msg import String

from .gridmap import N
from .scoring import correct_cells, score

HALF = 0.203           # half width of the drone including guards


class Referee(Node):
    def __init__(self):
        super().__init__('referee')
        truth = self.declare_parameter('truth', '').value
        self.out = self.declare_parameter('result', 'result.json').value
        self.linger = self.declare_parameter('linger', 6.0).value
        with open(truth) as f:
            self.truth = json.load(f)
        self.gt = []
        self.gt_log = open(self.out.replace('.json', '') + '_truth.csv', 'w', buffering=1)
        self.report, self.status = None, None
        self.phases, self.errors = [], []
        self.contacts, self.contact_log, self.last_contact = 0, [], -9.0
        self.breaches, self.outside = 0, False
        self.entered = self.exited = False
        self.map_rx = self.status_rx = self.video_rx = 0
        self.commands = []
        self.done_wall = None
        self.finished = False
        be = QoSProfile(depth=5, reliability=ReliabilityPolicy.BEST_EFFORT)
        latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                             durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(Odometry, '/referee/ground_truth', self.on_gt, be)
        self.create_subscription(Contacts, '/airmouse/contacts', self.on_contact, be)
        self.create_subscription(String, '/airmouse/map_report', self.on_report, latched)
        self.create_subscription(String, '/airmouse/status', self.on_status, 10)
        self.create_subscription(Image, '/airmouse/camera/annotated', self.on_video, 3)       # reliable: frames are large
        self.create_subscription(String, '/gcs/command', lambda m: self.commands.append(m.data), 10)
        self.create_timer(0.5, self.check)

    def flying(self):
        return self.status and self.status['phase'] in ('TAKEOFF', 'ENTER', 'EXPLORE', 'RETURN', 'EXIT', 'LAND', 'ABORT')

    def on_gt(self, m):
        p, q = m.pose.pose.position, m.pose.pose.orientation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y ** 2 + q.z ** 2))
        up = 1 - 2 * (q.x ** 2 + q.y ** 2)
        t = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        self.gt.append((t, p.x, p.y, p.z, yaw, up))
        self.gt_log.write(f'{t:.3f},{p.x:.4f},{p.y:.4f},{p.z:.4f},{yaw:.4f}\n')
        if not self.flying():
            return
        xe = self.truth['entry'][0] + 0.5
        inside = 0 <= p.x <= N and 0 <= p.y <= N
        apron = abs(p.x - xe) < 0.9 and -1.5 < p.y <= 0
        if not (inside or apron) or p.z > 2.5:
            if not self.outside:
                self.breaches += 1
            self.outside = True
        else:
            self.outside = False
        if p.y > 0.3:
            self.entered, self.exited = True, False
        elif p.y < -HALF and self.entered:
            self.exited = True

    def on_contact(self, m):
        if not self.flying():
            return
        for c in m.contacts:
            names = (c.collision1.name, c.collision2.name)
            other = next((n for n in names if not n.startswith('airmouse')), '')
            if not other.startswith('floor'):
                t = self.gt[-1][0] if self.gt else 0.0
                if t - self.last_contact > 1.0:
                    self.contacts += 1
                    self.contact_log.append((round(t, 1), other))
                    self.get_logger().warn(f'contact with {other}')
                self.last_contact = t

    def on_report(self, m):
        self.report = json.loads(m.data)
        self.map_rx += self.flying() or 0

    def on_video(self, _):
        self.video_rx += self.flying() or 0

    def on_status(self, m):
        self.status = s = json.loads(m.data)
        if not self.phases or self.phases[-1][1] != s['phase']:
            self.phases.append((s['time'], s['phase'], s['reason']))
        if self.flying():
            self.status_rx += 1
            if len(self.gt) > 3 and s['pose'][2] > 0.5:
                t = np.array([g[0] for g in self.gt[-60:]])
                k = int(np.argmin(np.abs(t - s['sim_time'])))
                if abs(t[k] - s['sim_time']) < 0.05:
                    g = self.gt[-60:][k]
                    e = math.hypot(g[1] - s['pose'][0], g[2] - s['pose'][1])
                    dy = abs((g[4] - s['pose'][3] + math.pi) % (2 * math.pi) - math.pi)
                    self.errors.append((e, abs(g[3] - s['pose'][2]), dy))

    def check(self):
        if self.status and self.status['phase'] in ('COMPLETE', 'ABORTED', 'ESTOP') and self.done_wall is None:
            self.done_wall = time.monotonic()
        if self.done_wall and time.monotonic() - self.done_wall > self.linger and not self.finished:
            self.finished = True
            self.finish()
            raise SystemExit(0)

    def finish(self):
        s, rep, g = self.status, self.report, self.gt[-1]
        secs = s['time']
        home = s['phase'] == 'COMPLETE'
        completed = home and any(p[1] == 'RETURN' and p[2] == 'search complete' for p in self.phases)
        pad = self.truth['pad']
        off = (g[1] - pad[0], g[2] - pad[1])
        half = pad[2] / 2
        in_zone = max(abs(off[0]), abs(off[1])) + HALF <= half + 0.005
        crashed = g[5] < 0.7 or s['phase'] == 'ESTOP'      # motors cut in the air: uncontrolled impact
        gcs_ok = self.map_rx > 0.5 * secs and self.status_rx > 1.5 * secs and self.video_rx > 2 * secs
        res = score(self.truth, rep, gcs_ok, self.exited and home, secs, self.contacts, in_zone, self.breaches,
                    crashed, completed)
        e = np.array(self.errors) if self.errors else np.zeros((1, 3))
        ok = correct_cells(self.truth, rep)
        res.update({
            'seed': self.truth['seed'], 'phase': s['phase'], 'reason': s['reason'], 'time_s': secs,
            'distance_m': s['distance'], 'battery_left': s['battery'],
            'localisation_rmse_m': round(float(np.sqrt((e[:, 0] ** 2).mean())), 3),
            'localisation_max_m': round(float(e[:, 0].max()), 3),
            'height_rmse_m': round(float(np.sqrt((e[:, 1] ** 2).mean())), 3),
            'heading_rmse_deg': round(math.degrees(float(np.sqrt((e[:, 2] ** 2).mean()))), 2),
            'landing_offset_m': [round(v, 3) for v in off], 'landed_inside_zone': in_zone,
            'contacts': self.contact_log, 'breaches': self.breaches, 'operator_commands': self.commands,
            'wrong_cells': [[i, j] for i in range(N) for j in range(N) if not ok[i][j]],
            'tags': rep['survivors'], 'actual_survivors': [x['cell'] for x in self.truth['survivors']],
            'phases': self.phases, 'rates_hz': {
                'map': round(self.map_rx / max(secs, 1), 1), 'status': round(self.status_rx / max(secs, 1), 1),
                'video': round(self.video_rx / max(secs, 1), 1)}})
        self.gt_log.close()
        with open(self.out, 'w') as f:
            json.dump(res, f, indent=1)
        lines = ['', '=' * 78, f'  NIDAR AirMouse - Final Mission score sheet   (arena seed {res["seed"]})', '=' * 78]
        for k, (a, b, note) in res['items'].items():
            lines.append(f'  {k:<42}{a:>6g} /{b:>4}   {note}')
        for k, v in res['penalties']:
            lines.append(f'  PENALTY {k:<34}{v:>6}')
        lines += ['-' * 78, f'  {"TOTAL":<42}{res["total"]:>6g} /{res["maximum"]:>4}   {res["phase"]}: {res["reason"]}', '=' * 78,
                  f'  flight {secs:.0f} s, {res["distance_m"]} m, battery left {res["battery_left"]*100:.0f} %',
                  f'  localisation RMSE {res["localisation_rmse_m"]*100:.1f} cm (max {res["localisation_max_m"]*100:.1f} cm), '
                  f'heading {res["heading_rmse_deg"]} deg, height {res["height_rmse_m"]*100:.1f} cm',
                  f'  landing offset {off[0]*100:+.1f}, {off[1]*100:+.1f} cm; inside 2 ft zone: {in_zone}', '']
        print('\n'.join(lines), flush=True)


def main():
    rclpy.init()
    n = Referee()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException, SystemExit):
        pass


if __name__ == '__main__':
    main()
