"""GPS-free planar odometry from a 2D lidar."""

import math

import numpy as np
import rclpy
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

from quadcopter_localization.scan_matcher import ScanMatcher


class LidarOdometry(Node):
    """
    Publish base_link pose, starting at the origin and facing +x.

    When matching fails nothing is published, so PX4's estimator notices the
    loss and its failsafes can act instead of flying on an invented pose.
    """

    def __init__(self):
        super().__init__('lidar_odometry')
        self.offset = np.array([
            self.declare_parameter('lidar_x', 0.10).value,
            self.declare_parameter('lidar_y', 0.0).value])
        self.lidar_yaw = self.declare_parameter('lidar_yaw', 0.0).value
        self.max_range = self.declare_parameter('max_range', 12.0).value
        self.min_range = self.declare_parameter('min_range', 0.35).value
        self.matcher = ScanMatcher()
        self.last_stamp = None
        self.failures = 0
        self.publisher = self.create_publisher(Odometry, '/lidar/odometry', 10)
        self.create_subscription(LaserScan, '/scan', self.on_scan, qos_profile_sensor_data)

    def on_scan(self, scan):
        """Match one scan and publish the pose."""
        ranges = np.asarray(scan.ranges)
        angles = scan.angle_min + np.arange(len(ranges)) * scan.angle_increment
        angles = angles + self.lidar_yaw
        ok = np.isfinite(ranges) & (ranges > self.min_range) & (ranges < self.max_range)
        points = np.column_stack([ranges[ok] * np.cos(angles[ok]),
                                  ranges[ok] * np.sin(angles[ok])]) + self.offset
        stamp = scan.header.stamp.sec + scan.header.stamp.nanosec * 1e-9
        dt = 0.1 if self.last_stamp is None else stamp - self.last_stamp
        if dt <= 0.0:
            return
        self.last_stamp = stamp
        if not self.matcher.update(points, dt):
            self.failures += 1
            if self.failures % 10 == 1:
                self.get_logger().warning(f'Scan match failed ({self.failures} in a row)')
            return
        self.failures = 0
        x, y, yaw = self.matcher.pose
        vx, vy, wz = self.matcher.velocity
        c, s = math.cos(yaw), math.sin(yaw)
        odom = Odometry()
        odom.header.stamp = scan.header.stamp
        odom.header.frame_id = 'lidar_odom'
        odom.child_frame_id = 'base_link'
        odom.pose.pose.position.x = float(x)
        odom.pose.pose.position.y = float(y)
        odom.pose.pose.orientation.z = math.sin(yaw / 2)
        odom.pose.pose.orientation.w = math.cos(yaw / 2)
        odom.twist.twist.linear.x = float(c * vx + s * vy)
        odom.twist.twist.linear.y = float(-s * vx + c * vy)
        odom.twist.twist.angular.z = float(wz)
        covariance = self.matcher.covariance
        odom.pose.covariance[0] = float(covariance[0, 0])
        odom.pose.covariance[7] = float(covariance[1, 1])
        odom.pose.covariance[14] = 1e3       # a 2D lidar knows nothing about height
        odom.pose.covariance[35] = float(covariance[2, 2])
        self.publisher.publish(odom)


def main(args=None):
    """Run the node."""
    rclpy.init(args=args)
    node = LidarOdometry()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
