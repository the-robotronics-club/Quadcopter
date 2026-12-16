#!/usr/bin/env python3
"""Stand-in for the RViz ground station in batch tests.

Sends the GCS heartbeat and presses START once.  It can also inject the safety
events the failsafes must handle:
    recall@T  abort@T  estop@T  linkloss@T     (T = mission seconds)
"""
import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import Empty, String


class Headless(Node):
    def __init__(self):
        super().__init__('gcs_headless')
        ev = self.declare_parameter('event', '').value
        name, _, t = ev.partition('@')
        self.event, self.at = name, float(t or 0)
        self.started, self.silent = False, False
        self.cmd = self.create_publisher(String, '/gcs/command', 10)
        self.hb = self.create_publisher(Empty, '/gcs/heartbeat', 10)
        self.create_subscription(String, '/airmouse/status', self.on_status, 10)
        self.create_timer(0.5, lambda: None if self.silent else self.hb.publish(Empty()))

    def on_status(self, m):
        s = json.loads(m.data)
        if s['phase'] == 'READY' and not self.started:
            self.started = True
            self.cmd.publish(String(data='START'))
        if self.event and s['time'] >= self.at > 0:
            self.get_logger().info(f'injecting {self.event}')
            if self.event == 'linkloss':
                self.silent = True
            else:
                self.cmd.publish(String(data=self.event.upper()))
            self.event = ''


def main():
    rclpy.init()
    try:
        rclpy.spin(Headless())
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
