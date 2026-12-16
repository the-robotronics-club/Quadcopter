#!/usr/bin/env python3
"""Records the spectator cameras and the drone camera, paced by simulated time.

Every video has exactly 15 frames per simulated second, so recordings stay in
sync and play at true speed even if the computer ran slower than real time.
"""
import os
import subprocess

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image

FPS = 15
STREAMS = {'overhead': '/referee/overhead', 'chase': '/referee/chase', 'drone_camera': '/airmouse/camera/annotated'}


class Stream:
    def __init__(self, path):
        self.path, self.proc, self.next, self.last = path, None, None, None

    def add(self, m):
        idx = int((m.header.stamp.sec + m.header.stamp.nanosec * 1e-9) * FPS + 0.5)
        data = bytes(m.data)
        if self.proc is None:
            with open(self.path + '.start', 'w') as f:
                f.write(str(idx))
            fmt = 'bgr24' if m.encoding == 'bgr8' else 'rgb24'
            self.proc = subprocess.Popen(
                ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', fmt, '-s', f'{m.width}x{m.height}',
                 '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p',
                 '-movflags', '+frag_keyframe+empty_moov', self.path], stdin=subprocess.PIPE, start_new_session=True)
            self.next, self.last = idx, data
        while self.next < idx:
            self.proc.stdin.write(self.last)
            self.next += 1
        self.last = data

    def close(self):
        if self.proc:
            try:
                self.proc.stdin.write(self.last)
                self.proc.stdin.close()
                self.proc.wait(20)
            except (BrokenPipeError, subprocess.TimeoutExpired):
                pass


class Recorder(Node):
    def __init__(self):
        super().__init__('recorder')
        out = self.declare_parameter('out', '.').value
        os.makedirs(out, exist_ok=True)
        qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
        self.streams = []
        for name, topic in STREAMS.items():
            s = Stream(os.path.join(out, name + '.mp4'))
            self.streams.append(s)
            self.create_subscription(Image, topic, s.add, qos)


def main():
    rclpy.init()
    n = Recorder()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        for s in n.streams:
            s.close()


if __name__ == '__main__':
    main()
