"""Feed GPS-free odometry (VIO or lidar) to PX4's estimator as external vision."""

import math

import rclpy
from nav_msgs.msg import Odometry
from px4_msgs.msg import VehicleOdometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data


def flu_to_frd_odometry(odom, min_position_std=0.02, min_yaw_std=0.01):
    """
    Convert a ROS (FLU world, FLU body) Odometry into a PX4 VehicleOdometry.

    The result uses POSE_FRAME_FRD: an arbitrary heading, not true north, so it
    needs no magnetometer or GPS.
    """
    p, q = odom.pose.pose.position, odom.pose.pose.orientation
    v, w = odom.twist.twist.linear, odom.twist.twist.angular
    cov = odom.pose.covariance
    msg = VehicleOdometry()
    msg.pose_frame = VehicleOdometry.POSE_FRAME_FRD
    msg.position = [p.x, -p.y, -p.z]
    msg.q = [q.w, q.x, -q.y, -q.z]
    msg.velocity_frame = VehicleOdometry.VELOCITY_FRAME_BODY_FRD
    msg.velocity = [v.x, -v.y, -v.z]
    msg.angular_velocity = [w.x, -w.y, -w.z]
    floor, yaw_floor = min_position_std ** 2, min_yaw_std ** 2
    msg.position_variance = [max(cov[0], floor), max(cov[7], floor), max(cov[14], floor)]
    msg.orientation_variance = [
        max(cov[21], yaw_floor), max(cov[28], yaw_floor), max(cov[35], yaw_floor)]
    tcov = odom.twist.covariance
    msg.velocity_variance = [max(tcov[0], 0.01), max(tcov[7], 0.01), max(tcov[14], 0.01)]
    return msg


class ExternalOdometryBridge(Node):
    """Validate odometry and forward it to /fmu/in/vehicle_visual_odometry."""

    def __init__(self):
        super().__init__('external_odometry_bridge')
        topic = self.declare_parameter('odometry_topic', '/lidar/odometry').value
        self.max_jump = self.declare_parameter('max_jump', 0.5).value
        self.last = None
        self.resets = 0
        self.publisher = self.create_publisher(
            VehicleOdometry, '/fmu/in/vehicle_visual_odometry', qos_profile_sensor_data)
        self.create_subscription(Odometry, topic, self.on_odometry, qos_profile_sensor_data)
        self.get_logger().info(f'Forwarding {topic} to PX4 as external vision')

    def on_odometry(self, odom):
        """Forward one sample."""
        msg = flu_to_frd_odometry(odom)
        if not all(math.isfinite(value) for value in [*msg.position, *msg.q]):
            self.get_logger().warning('Dropping non-finite odometry', throttle_duration_sec=1.0)
            return
        if self.last is not None and math.dist(self.last, msg.position) > self.max_jump:
            # Tell the estimator the source re-initialised rather than letting it
            # read a tracking reset as real motion.
            self.resets = (self.resets + 1) % 256
            self.get_logger().warning('Odometry jumped; signalling a reset to PX4')
        self.last = list(msg.position)
        msg.reset_counter = self.resets
        stamp = odom.header.stamp
        msg.timestamp_sample = stamp.sec * 1000000 + stamp.nanosec // 1000
        msg.timestamp = self.get_clock().now().nanoseconds // 1000
        self.publisher.publish(msg)


def main(args=None):
    """Run the node."""
    rclpy.init(args=args)
    node = ExternalOdometryBridge()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
