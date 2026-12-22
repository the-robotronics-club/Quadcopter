"""Convert Nav2 planar velocity commands into PX4 NED setpoints."""

import math

import rclpy
from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
from px4_msgs.msg import OffboardControlMode, TrajectorySetpoint, VehicleAttitude
from px4_msgs.msg import VehicleLocalPosition, VehicleOdometry, VehicleStatus
from quadcopter_localization.px4_topics import versioned
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Float32
from tf2_ros import TransformBroadcaster

NAN = float('nan')


class Nav2Px4Bridge(Node):
    """
    Bridge Nav2's body-frame velocity command to PX4's NED interface.

    This node is the only setpoint publisher. It streams setpoints but
    deliberately does not arm or engage Offboard; mission_manager does that.
    Altitude follows /target_altitude (metres above the takeoff point).
    """

    def __init__(self):
        super().__init__('nav2_px4_bridge')
        self.declare_parameter('max_horizontal_speed', 1.0)
        self.declare_parameter('max_yaw_rate', 1.5)
        # With only a speed to follow, PX4 trails it by half a second. Sending the
        # acceleration too removes most of that; limited for jumps in the command.
        self.declare_parameter('max_feedforward', 2.5)
        self.last_velocity = (0.0, 0.0)
        self.feedforward = (0.0, 0.0)
        self.declare_parameter('command_timeout', 0.5)
        self.declare_parameter('climb_rate', 0.5)
        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.attitude = None
        self.local_position = None
        self.yaw_rate = 0.0
        self.status = None
        self.command = Twist()
        self.last_command = self.get_clock().now()
        self.target_altitude = None
        self.ground_z = None
        self.z_setpoint = None
        self.create_subscription(
            VehicleAttitude, versioned('/fmu/out/vehicle_attitude', VehicleAttitude),
            self.on_attitude, qos)
        self.create_subscription(
            VehicleLocalPosition,
            versioned('/fmu/out/vehicle_local_position', VehicleLocalPosition),
            self.on_local_position, qos)
        self.create_subscription(
            VehicleOdometry, versioned('/fmu/out/vehicle_odometry', VehicleOdometry),
            self.on_vehicle_odometry, qos)
        self.create_subscription(
            VehicleStatus, versioned('/fmu/out/vehicle_status', VehicleStatus),
            lambda msg: setattr(self, 'status', msg), qos)
        self.odom_pub = self.create_publisher(Odometry, '/odom', 10)
        self.tf_broadcaster = TransformBroadcaster(self)
        self.create_subscription(Twist, '/cmd_vel', self.on_command, 10)
        self.create_subscription(Float32, '/target_altitude', self.on_target_altitude, 10)
        self.mode_pub = self.create_publisher(
            OffboardControlMode, '/fmu/in/offboard_control_mode', qos)
        self.setpoint_pub = self.create_publisher(
            TrajectorySetpoint, '/fmu/in/trajectory_setpoint', qos)
        self.period = 0.05
        self.create_timer(self.period, self.publish_setpoint)

    def on_attitude(self, msg):
        """Store the NED yaw; PX4's quaternion is [w, x, y, z]."""
        w, x, y, z = msg.q
        self.attitude = math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))

    def on_vehicle_odometry(self, msg):
        """Store the yaw rate; PX4's is clockwise, ROS's counter-clockwise."""
        if math.isfinite(msg.angular_velocity[2]):
            self.yaw_rate = -float(msg.angular_velocity[2])

    def on_local_position(self, msg):
        """Store PX4's fused estimate and republish it for ROS."""
        self.local_position = msg
        self.publish_odometry()

    def publish_odometry(self):
        """Publish the PX4 local NED estimate in ROS map-style ENU axes."""
        if (self.local_position is None or self.attitude is None
                or not self.local_position.xy_valid or not self.local_position.z_valid
                or not self.local_position.v_xy_valid or not self.local_position.v_z_valid):
            return
        pos = self.local_position
        # VehicleLocalPosition uses NED; ROS odom uses ENU.
        east, north, up = float(pos.y), float(pos.x), -float(pos.z)
        yaw_enu = math.pi / 2.0 - self.attitude
        qz, qw = math.sin(yaw_enu / 2.0), math.cos(yaw_enu / 2.0)
        cos_yaw, sin_yaw = math.cos(yaw_enu), math.sin(yaw_enu)
        v_east, v_north = float(pos.vy), float(pos.vx)
        odom = Odometry()
        odom.header.stamp = self.get_clock().now().to_msg()
        odom.header.frame_id = 'odom'
        odom.child_frame_id = 'base_link'
        odom.pose.pose.position.x = east
        odom.pose.pose.position.y = north
        odom.pose.pose.position.z = up
        odom.pose.pose.orientation.z = qz
        odom.pose.pose.orientation.w = qw
        # Odometry twist is expressed in child_frame_id, not in the odom frame.
        odom.twist.twist.linear.x = v_east * cos_yaw + v_north * sin_yaw
        odom.twist.twist.linear.y = -v_east * sin_yaw + v_north * cos_yaw
        odom.twist.twist.linear.z = -float(pos.vz)
        # Nav2's controller limits acceleration relative to this measured rate.
        odom.twist.twist.angular.z = self.yaw_rate
        odom.pose.covariance[0] = odom.pose.covariance[7] = float(pos.eph) ** 2
        odom.pose.covariance[14] = float(pos.epv) ** 2
        odom.pose.covariance[35] = float(pos.heading_var)
        odom.twist.covariance[0] = odom.twist.covariance[7] = float(pos.evh) ** 2
        odom.twist.covariance[14] = float(pos.evv) ** 2
        self.odom_pub.publish(odom)
        transform = TransformStamped()
        transform.header = odom.header
        transform.child_frame_id = 'base_link'
        transform.transform.translation.x = east
        transform.transform.translation.y = north
        transform.transform.translation.z = up
        transform.transform.rotation = odom.pose.pose.orientation
        self.tf_broadcaster.sendTransform(transform)

    def on_command(self, msg):
        """Store the latest Nav2 velocity command."""
        self.command = msg
        self.last_command = self.get_clock().now()

    def on_target_altitude(self, msg):
        """Accept a new altitude; the first one fixes the ground reference."""
        if self.local_position is None or not math.isfinite(msg.data):
            return
        if self.ground_z is None:
            self.ground_z = self.z_setpoint = float(self.local_position.z)
        self.target_altitude = float(msg.data)

    def vertical_setpoint(self):
        """Ramp the NED z setpoint towards the target altitude."""
        goal = self.ground_z - self.target_altitude
        step = float(self.get_parameter('climb_rate').value) * self.period
        self.z_setpoint += max(-step, min(step, goal - self.z_setpoint))
        return self.z_setpoint

    def acceleration(self, north, east):
        """Return the smoothed rate of change of the velocity setpoint."""
        limit = float(self.get_parameter('max_feedforward').value)
        raw = [(new - old) / self.period
               for new, old in zip((north, east), self.last_velocity)]
        scale = min(1.0, limit / max(math.hypot(*raw), 1e-6))
        self.last_velocity = (north, east)
        self.feedforward = tuple(0.5 * old + 0.5 * scale * new
                                 for old, new in zip(self.feedforward, raw))
        return self.feedforward

    def publish_setpoint(self):
        """Stream the offboard heartbeat and setpoint at 20 Hz."""
        now = self.get_clock().now()
        age = (now - self.last_command).nanoseconds / 1e9
        cmd = self.command if age <= self.get_parameter('command_timeout').value else Twist()
        yaw = self.attitude
        # Without attitude, fail stationary rather than guessing the body heading.
        if yaw is None:
            north = east = 0.0
        else:
            # Nav2 base_link is forward/left; PX4 body FRD is forward/right.
            # Rotate body velocity into NED; ROS yaw is CCW, NED yaw is clockwise.
            forward = float(cmd.linear.x)
            right = -float(cmd.linear.y)
            north = forward * math.cos(yaw) - right * math.sin(yaw)
            east = forward * math.sin(yaw) + right * math.cos(yaw)
        limit = float(self.get_parameter('max_horizontal_speed').value)
        speed = math.hypot(north, east)
        if speed > limit:
            north, east = north * limit / speed, east * limit / speed
        acceleration = self.acceleration(north, east)
        hold_altitude = self.target_altitude is not None
        mode = OffboardControlMode()
        mode.timestamp = now.nanoseconds // 1000
        mode.position = hold_altitude
        mode.velocity = True
        sp = TrajectorySetpoint()
        sp.timestamp = mode.timestamp
        if hold_altitude:
            sp.position = [NAN, NAN, self.vertical_setpoint()]
            sp.velocity = [north, east, NAN]
        else:
            sp.position = [NAN] * 3
            sp.velocity = [north, east, 0.0]
        sp.acceleration = [*acceleration, NAN]
        sp.yaw = NAN
        max_yaw_rate = float(self.get_parameter('max_yaw_rate').value)
        sp.yawspeed = max(-max_yaw_rate, min(max_yaw_rate, -float(cmd.angular.z)))
        self.mode_pub.publish(mode)
        # When PX4 is flying one of its own modes, such as Land, our setpoints
        # would mix with its own and can hide the touchdown from it.
        if (self.status is None
                or self.status.arming_state != VehicleStatus.ARMING_STATE_ARMED
                or self.status.nav_state == VehicleStatus.NAVIGATION_STATE_OFFBOARD):
            self.setpoint_pub.publish(sp)


def main(args=None):
    """Run the node."""
    rclpy.init(args=args)
    node = Nav2Px4Bridge()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
