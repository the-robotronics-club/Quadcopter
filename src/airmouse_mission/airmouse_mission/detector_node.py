#!/usr/bin/env python3
"""Onboard survivor detector: RGB-D frame in, torso positions in the camera frame out.

Publishes one Detection3DArray per processed frame (empty when nothing is seen,
which is how the explorer knows the area was searched) and an annotated image
for the ground station.
"""
import os

import cv2
import numpy as np
import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image
from vision_msgs.msg import Detection3D, Detection3DArray, ObjectHypothesisWithPose

FOV = 1.518


class Detector(Node):
    def __init__(self):
        super().__init__('survivor_detector')
        default = os.path.join(get_package_share_directory('airmouse_mission'), 'models', 'survivor_pose.pt')
        path = self.declare_parameter('model', default).value
        self.conf = self.declare_parameter('confidence', 0.45).value
        import torch
        from ultralytics import YOLO
        self.dev = 0 if torch.cuda.is_available() else 'cpu'
        self.model = YOLO(path, task='pose')
        self.model.predict(np.zeros((480, 640, 3), np.uint8), device=self.dev, verbose=False)
        # megabyte-sized frames get fragmented: best effort would lose many of them
        rel = QoSProfile(depth=3, reliability=ReliabilityPolicy.RELIABLE)
        self.rgb, self.depth = {}, {}       # recent frames by time stamp, paired when both are in
        self.pub = self.create_publisher(Detection3DArray, '/airmouse/detections', 10)
        self.img = self.create_publisher(Image, '/airmouse/camera/annotated', rel)
        self.create_subscription(Image, '/airmouse/camera/depth_image', lambda m: self.on_frame(self.depth, m), rel)
        self.create_subscription(Image, '/airmouse/camera/image', lambda m: self.on_frame(self.rgb, m), rel)
        self.get_logger().info(f'survivor detector ready on {self.dev}')

    @staticmethod
    def key(m):
        return m.header.stamp.sec * 1000 + m.header.stamp.nanosec // 1000000

    def on_frame(self, store, m):
        store[self.key(m)] = m
        common = set(self.rgb) & set(self.depth)
        if common:
            k = max(common)
            self.process(self.rgb[k], self.depth[k])
            for d in (self.rgb, self.depth):            # older frames are of no use any more
                for q in [q for q in d if q <= k]:
                    del d[q]
        elif len(store) > 12:
            del store[min(store)]

    @staticmethod
    def append(out, kind, score, x, y, z):
        """Add a detection in the camera frame: x forward, y left, z up."""
        d, hyp = Detection3D(), ObjectHypothesisWithPose()
        hyp.hypothesis.class_id, hyp.hypothesis.score = kind, float(score)
        q = hyp.pose.pose.position
        q.x, q.y, q.z = float(x), float(y), float(z)
        d.results.append(hyp)
        out.detections.append(d)

    def process(self, m, dm):
        h, w = m.height, m.width
        f = w / 2 / np.tan(FOV / 2)
        img = np.frombuffer(m.data, np.uint8).reshape(h, w, 3)[..., ::-1].copy()
        dep = np.frombuffer(dm.data, np.float32).reshape(h, w)
        r = self.model.predict(img, device=self.dev, conf=self.conf, iou=0.5, imgsz=640, verbose=False)[0]
        out = Detection3DArray()
        out.header = m.header
        out.header.frame_id = 'camera'
        if r.keypoints is not None and len(r.boxes):
            box, conf = r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()
            kp = r.keypoints.data.cpu().numpy()
            for b, c, k in zip(box, conf, kp):
                u, v = k[0, 0], k[0, 1]
                vis = k[0, 2] if kp.shape[-1] > 2 else 1.0
                cv2.rectangle(img, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), (40, 220, 60), 2)
                label = f'SURVIVOR {c:.2f}'
                located = False
                if vis > 0.3 and 2 <= u < w - 2 and 2 <= v < h - 2:
                    patch = dep[max(0, int(v) - 4):int(v) + 5, max(0, int(u) - 4):int(u) + 5]
                    patch = patch[np.isfinite(patch)]
                    if len(patch):
                        z = float(np.median(patch)) + 0.10         # skin to torso centre
                        self.append(out, 'survivor', c * vis, z, -(u - w / 2) * z / f, -(v - h / 2) * z / f)
                        located = True
                        cv2.circle(img, (int(u), int(v)), 6, (30, 30, 240), -1)
                        label += f'  {z:.1f} m'
                if not located:            # torso outside the picture: only say where to look
                    x0, y0, x1, y1 = (int(q) for q in b)
                    patch = dep[max(0, y0):y1 + 1, max(0, x0):x1 + 1]
                    patch = patch[np.isfinite(patch)]
                    if len(patch):
                        z = float(np.percentile(patch, 30)) + 0.10
                        self.append(out, 'partial', c, z, -((b[0] + b[2]) / 2 - w / 2) * z / f,
                                    -((b[1] + b[3]) / 2 - h / 2) * z / f)
                    label = f'PERSON {c:.2f}, partly visible'
                y0 = max(int(b[1]), 18)
                cv2.rectangle(img, (int(b[0]), y0 - 18), (int(b[0]) + 9 * len(label), y0), (40, 220, 60), -1)
                cv2.putText(img, label, (int(b[0]) + 3, y0 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (0, 0, 0), 1, cv2.LINE_AA)
        self.pub.publish(out)
        a = Image()
        a.header = m.header
        a.height, a.width, a.encoding, a.step = h, w, 'bgr8', w * 3
        a.data = img.tobytes()
        self.img.publish(a)


def main():
    rclpy.init()
    n = Detector()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
