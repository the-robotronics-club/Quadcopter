"""Run the whole search: take off, explore, return to the entry and land."""

import json
import math

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import OccupancyGrid, Odometry
from px4_msgs.msg import BatteryStatus, VehicleCommand, VehicleStatus
from quadcopter_localization.px4_topics import versioned
import rclpy
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (DurabilityPolicy, qos_profile_sensor_data, QoSProfile,
                       ReliabilityPolicy)
from rclpy.time import Time
from std_msgs.msg import Empty, Float32, String
from tf2_ros import Buffer, TransformException, TransformListener

from quadcopter_missions.explorer import Explorer
from quadcopter_missions.failsafe import decide, Limits, Status

FLYING = ('TAKEOFF', 'EXPLORE', 'RETURN')


class MissionManager(Node):
    """
    State machine: WAITING, READY, ARMING, TAKEOFF, EXPLORE, RETURN, LAND, DONE.

    Operator input is limited to /mission/command: 'start', 'recall', 'abort'
    (land here, now) and 'kill' (cut the motors).
    """

    def __init__(self):
        super().__init__('mission_manager')
        self.altitude = self.declare_parameter('altitude', 1.2).value
        self.arena = list(self.declare_parameter('arena', [-1.0, 15.0, -15.0, 15.0]).value)
        self.robot_radius = self.declare_parameter('robot_radius', 0.45).value
        self.camera_fov = self.declare_parameter('camera_fov', 1.0).value
        self.camera_range = self.declare_parameter('camera_range', 3.0).value
        self.camera_min_range = self.declare_parameter('camera_min_range', 0.6).value
        self.look_time = self.declare_parameter('look_time', 2.0).value
        self.goal_timeout = self.declare_parameter('goal_timeout', 60.0).value
        self.home_tolerance = self.declare_parameter('home_tolerance', 0.35).value
        self.limits = Limits(**{
            name: self.declare_parameter(f'failsafe.{name}', default).value
            for name, default in vars(Limits()).items()})

        self.state = 'WAITING'
        self.reason = ''
        self.state_since = self.now()
        self.home = None
        self.ground_z = 0.0
        self.z = 0.0
        self.explorer = None
        self.map = None
        self.vehicle = None
        self.battery = None
        self.last_heartbeat = None
        self.last_odom = None
        self.takeoff_time = None
        self.flight_time = 0.0
        self.survivors = []
        self.goal_handle = None
        self.goal_id = 0
        self.goal_active = False
        self.goal_since = 0.0
        self.goal_ended = 0.0
        self.goal_result = None
        self.failures = 0
        self.last_command = -1e9
        self.idle_since = None

        px4 = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT,
                         durability=DurabilityPolicy.TRANSIENT_LOCAL)
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.tf = Buffer()
        self.tf_listener = TransformListener(self.tf, self)
        self.navigator = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.command_pub = self.create_publisher(VehicleCommand, '/fmu/in/vehicle_command', px4)
        self.altitude_pub = self.create_publisher(Float32, '/target_altitude', 10)
        self.home_pub = self.create_publisher(PoseStamped, '/mission/home', latched)
        self.status_pub = self.create_publisher(String, '/mission/status', 10)
        self.create_subscription(
            VehicleStatus, versioned('/fmu/out/vehicle_status', VehicleStatus),
            lambda m: setattr(self, 'vehicle', m), qos_profile_sensor_data)
        self.create_subscription(
            BatteryStatus, versioned('/fmu/out/battery_status', BatteryStatus),
            self.on_battery, qos_profile_sensor_data)
        self.create_subscription(OccupancyGrid, '/map',
                                 lambda m: setattr(self, 'map', m), latched)
        self.create_subscription(Odometry, '/odom', self.on_odom, 10)
        self.create_subscription(String, '/mission/command', self.on_command, 10)
        self.create_subscription(Empty, '/gcs/heartbeat', self.on_heartbeat, 10)
        self.create_subscription(
            String, '/survivors',
            lambda m: setattr(self, 'survivors', json.loads(m.data)), latched)
        self.create_timer(0.1, self.step)
        self.create_timer(0.5, self.publish_status)

    # -- inputs ---------------------------------------------------------------

    def now(self):
        """Return the node clock in seconds."""
        return self.get_clock().now().nanoseconds * 1e-9

    def on_battery(self, msg):
        """Keep the remaining charge, when PX4 knows it."""
        if msg.connected and msg.remaining >= 0.0:
            self.battery = float(msg.remaining)

    def on_odom(self, msg):
        """Track altitude and the freshness of the position estimate."""
        self.last_odom = self.now()
        self.z = msg.pose.pose.position.z

    def on_heartbeat(self, _):
        """Note that the GCS is alive."""
        self.last_heartbeat = self.now()

    def on_command(self, msg):
        """Handle the operator's few permitted inputs."""
        command = msg.data.strip().lower()
        self.get_logger().info(f'Operator command: {command}')
        if command == 'start' and self.state == 'READY':
            self.begin()
        elif command == 'recall' and self.state in ('TAKEOFF', 'EXPLORE'):
            self.enter('RETURN', 'operator recall')
        elif command == 'abort' and self.state in ('ARMING',) + FLYING:
            self.enter('LAND', 'operator abort')
        elif command == 'kill':
            self.cancel_goal()
            # 21196 is PX4's magic number for disarming in flight.
            self.send(VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM, 0.0, 21196.0)
            self.enter('DONE', 'emergency stop')

    def pose(self):
        """Return (x, y, yaw) of the drone on the map, or None."""
        try:
            t = self.tf.lookup_transform('map', 'base_link', Time()).transform
        except TransformException:
            return None
        q = t.rotation
        return (t.translation.x, t.translation.y, 2 * math.atan2(q.z, q.w))

    # -- outputs --------------------------------------------------------------

    def send(self, command, param1=0.0, param2=0.0):
        """Send one PX4 vehicle command."""
        msg = VehicleCommand()
        msg.timestamp = self.get_clock().now().nanoseconds // 1000
        msg.command = command
        msg.param1, msg.param2 = float(param1), float(param2)
        msg.param4 = msg.param5 = msg.param6 = msg.param7 = float('nan')
        msg.target_system = msg.target_component = 1
        msg.source_system = msg.source_component = 1
        msg.from_external = True
        self.command_pub.publish(msg)

    def send_paced(self, *args):
        """Send a command at most once a second; used while retrying."""
        if self.now() - self.last_command >= 1.0:
            self.last_command = self.now()
            self.send(*args)

    def enter(self, state, reason=''):
        """Change state."""
        if state == self.state:
            return
        self.get_logger().info(f'{self.state} -> {state}' + (f' ({reason})' if reason else ''))
        if state in ('RETURN', 'LAND', 'DONE'):
            self.cancel_goal()
        self.state, self.state_since = state, self.now()
        self.failures = 0
        self.last_command = -1e9
        if reason:
            self.reason = reason

    def go_to(self, x, y, yaw):
        """Send a Nav2 goal, replacing any current one."""
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x, goal.pose.pose.position.y = float(x), float(y)
        goal.pose.pose.orientation.z = math.sin(yaw / 2)
        goal.pose.pose.orientation.w = math.cos(yaw / 2)
        self.goal_id += 1
        self.goal_active, self.goal_result = True, None
        self.goal_since = self.now()
        goal_id = self.goal_id
        self.navigator.send_goal_async(goal).add_done_callback(
            lambda future: self.on_goal_response(goal_id, future))

    def on_goal_response(self, goal_id, future):
        """Follow an accepted goal; cancel it if it is already out of date."""
        handle = future.result()
        if goal_id != self.goal_id or not self.goal_active:
            if handle.accepted:
                handle.cancel_goal_async()
            return
        if not handle.accepted:
            self.goal_active, self.goal_result = False, False
            return
        self.goal_handle = handle
        handle.get_result_async().add_done_callback(
            lambda result: self.on_goal_result(goal_id, result))

    def on_goal_result(self, goal_id, future):
        """Record the outcome of the current goal."""
        if goal_id == self.goal_id and self.goal_active:
            self.goal_active = False
            self.goal_handle = None
            self.goal_ended = self.now()
            self.goal_result = future.result().status == GoalStatus.STATUS_SUCCEEDED

    def cancel_goal(self):
        """Stop navigating."""
        if self.goal_handle is not None:
            self.goal_handle.cancel_goal_async()
        self.goal_handle = None
        self.goal_active, self.goal_result = False, None

    # -- state machine --------------------------------------------------------

    def begin(self):
        """Fix the start pose and begin arming."""
        pose = self.pose()
        if pose is None:
            self.get_logger().error('Cannot start without a pose')
            return
        self.home = pose
        self.ground_z = self.z
        self.explorer = Explorer(
            pose, self.arena, robot_radius=self.robot_radius, camera_fov=self.camera_fov,
            camera_range=self.camera_range, camera_min_range=self.camera_min_range)
        msg = PoseStamped()
        msg.header.frame_id = 'map'
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.pose.position.x, msg.pose.position.y = pose[0], pose[1]
        msg.pose.orientation.z = math.sin(pose[2] / 2)
        msg.pose.orientation.w = math.cos(pose[2] / 2)
        self.home_pub.publish(msg)
        self.reason = ''
        self.enter('ARMING')

    def ready(self):
        """Return what is still missing before flight, or an empty string."""
        if self.vehicle is None:
            return 'no PX4 telemetry'
        if self.last_odom is None or self.now() - self.last_odom > 1.0:
            return 'no position estimate'
        if self.map is None:
            return 'no map'
        if self.pose() is None:
            return 'no map pose'
        if not self.navigator.server_is_ready():
            return 'Nav2 not active'
        if not self.vehicle.pre_flight_checks_pass:
            # PX4 checks the selected mode, and its default, Hold, needs GPS.
            # Select the mode the mission flies in; motors stay disarmed.
            if (self.vehicle.arming_state != VehicleStatus.ARMING_STATE_ARMED
                    and self.vehicle.nav_state != VehicleStatus.NAVIGATION_STATE_OFFBOARD):
                self.send_paced(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 6.0)
            return 'PX4 preflight checks failing'
        return ''

    def step(self):
        """Advance the mission; runs at 10 Hz."""
        armed = (self.vehicle is not None
                 and self.vehicle.arming_state == VehicleStatus.ARMING_STATE_ARMED)
        offboard = (self.vehicle is not None
                    and self.vehicle.nav_state == VehicleStatus.NAVIGATION_STATE_OFFBOARD)
        elapsed = self.now() - self.state_since
        if self.takeoff_time is not None and self.state != 'DONE':
            self.flight_time = self.now() - self.takeoff_time

        if self.state in ('WAITING', 'READY'):
            missing = self.ready()
            self.reason = missing
            if (self.state == 'WAITING') == (not missing):
                self.enter('WAITING' if missing else 'READY')
            return

        if self.state in FLYING:
            if not armed and elapsed > 1.0:
                self.enter('DONE', 'disarmed in flight')
                return
            if not offboard and elapsed > 1.0:
                # PX4 or the safety pilot took over; do not fight for control.
                self.enter('LAND', 'PX4 left offboard mode')
                return
            action, reason = self.check_failsafes()
            if action == 'land':
                self.enter('LAND', reason)
            elif action == 'return' and self.state != 'RETURN':
                self.enter('RETURN', reason)

        getattr(self, f'step_{self.state.lower()}')(armed, offboard, elapsed)

    def check_failsafes(self):
        """Evaluate the failsafe rules against the current situation."""
        pose = self.pose()
        now = self.now()
        return decide(Status(
            flight_time=self.flight_time,
            battery=self.battery,
            link_age=None if self.last_heartbeat is None else now - self.last_heartbeat,
            pose_age=1e9 if self.last_odom is None else now - self.last_odom,
            position=None if pose is None else pose[:2],
            altitude=self.z - self.ground_z), self.limits, self.home, self.arena)

    def step_arming(self, armed, offboard, elapsed):
        """Enter Offboard, then arm."""
        if elapsed > 15.0:
            self.enter('LAND' if armed else 'DONE', 'could not arm in offboard mode')
        elif not offboard:
            self.send_paced(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 6.0)
        elif not armed:
            self.send_paced(VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM, 1.0)
        else:
            self.takeoff_time = self.now()
            self.enter('TAKEOFF')

    def step_takeoff(self, armed, offboard, elapsed):
        """Climb to the search altitude."""
        self.altitude_pub.publish(Float32(data=float(self.altitude)))
        if abs(self.z - self.ground_z - self.altitude) < 0.15:
            self.enter('EXPLORE')
        elif elapsed > 20.0:
            self.enter('LAND', 'did not reach altitude')

    def step_explore(self, armed, offboard, elapsed):
        """Keep sending the camera somewhere new until nothing is left."""
        pose = self.pose()
        if pose is None:
            return
        # SLAM revises the map, so always work from the latest one.
        info = self.map.info
        self.explorer.update_map(self.map.data, info.width, info.height, info.resolution,
                                 info.origin.position.x, info.origin.position.y)
        self.explorer.mark_seen(*pose)
        if self.goal_active:
            if self.explorer.target_done():
                self.next_goal(pose)
            elif self.now() - self.goal_since > self.goal_timeout:
                self.get_logger().warning('Goal timed out')
                self.explorer.give_up_on_target()
                self.next_goal(pose)
            return
        if self.goal_result is not None:
            if not self.explorer.target_done():
                # Let the camera look and the map, which lags, catch up.
                if self.goal_result and self.now() - self.goal_ended < self.look_time:
                    return
                # Still not resolved: another visit would not help.
                self.explorer.give_up_on_target()
            self.goal_result = None
        self.next_goal(pose)

    def next_goal(self, pose):
        """Fly to the next viewpoint, or head home when there is none."""
        goal = self.explorer.next_goal(pose[0], pose[1])
        if goal is not None:
            self.idle_since = None
            self.go_to(*goal)
            return
        # Never give up on one map: SLAM may be about to fill it in, and a
        # target that failed earlier may be reachable by now.
        if self.goal_active:
            self.cancel_goal()
        if self.idle_since is None:
            self.idle_since = self.now()
        if self.now() - self.idle_since < 3.0:
            return
        if self.explorer.retry_blocked():
            self.idle_since = None
        else:
            self.enter('RETURN', f'search complete, {self.explorer.coverage():.0%} seen')

    def step_return(self, armed, offboard, elapsed):
        """Fly back to the entry."""
        pose = self.pose()
        if pose is None:
            return
        if not self.goal_active and math.dist(pose[:2], self.home[:2]) < self.home_tolerance:
            self.enter('LAND')
        elif self.goal_active and self.now() - self.goal_since > 3 * self.goal_timeout:
            self.cancel_goal()
            self.goal_result = False
        elif not self.goal_active and self.now() - self.goal_since > 1.0:
            if self.goal_result is False:
                self.failures += 1
            if self.failures > 5:
                self.enter('LAND', 'could not reach the entry')
            else:
                self.go_to(*self.home)

    def step_land(self, armed, offboard, elapsed):
        """Let PX4 land and disarm."""
        if not armed:
            self.enter('DONE')
        elif self.vehicle.nav_state not in (VehicleStatus.NAVIGATION_STATE_AUTO_LAND,
                                            VehicleStatus.NAVIGATION_STATE_DESCEND):
            self.send_paced(VehicleCommand.VEHICLE_CMD_NAV_LAND)

    def step_done(self, armed, offboard, elapsed):
        """Stay finished."""

    def publish_status(self):
        """Report progress for the GCS."""
        pose = self.pose()
        self.status_pub.publish(String(data=json.dumps({
            'state': self.state,
            'reason': self.reason,
            'flight_time': round(self.flight_time, 1),
            'coverage': round(self.explorer.coverage(), 3) if self.explorer else 0.0,
            'battery': self.battery,
            'altitude': round(self.z - self.ground_z, 2),
            'pose': None if pose is None else [round(v, 3) for v in pose],
            'home': self.home,
            'survivors': len(self.survivors),
        })))


def main(args=None):
    """Run the node."""
    rclpy.init(args=args)
    node = MissionManager()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
