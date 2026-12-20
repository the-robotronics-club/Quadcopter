"""Watch every sensor and node on the drone and publish /diagnostics."""

import time

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import OccupancyGrid, Odometry
import psutil
from px4_msgs.msg import BatteryStatus, VehicleLocalPosition, VehicleStatus
import rclpy
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, LaserScan
from std_msgs.msg import Empty, String

from quadcopter_localization.px4_topics import versioned
from quadcopter_missions import health
from quadcopter_missions.failsafe import Limits

HARDWARE_ID = 'quadcopter'
PREFIX = 'NAVIGATION_STATE_'
MODES = {getattr(VehicleStatus, name): name[len(PREFIX):].replace('AUTO_', '').replace(
             '_', ' ').capitalize()
         for name in dir(type(VehicleStatus)) if name.startswith(PREFIX)}


def temperature():
    """Return the hottest sensor in Celsius, or None where there is none."""
    sensors = getattr(psutil, 'sensors_temperatures', dict)()
    # Other sensors, such as SSDs and Wi-Fi, run hot without it mattering.
    chips = [t.current for name, group in sensors.items() for t in group
             if any(word in name.lower() for word in ('cpu', 'core', 'soc', 'k10', 'thermal'))]
    return max(chips, default=None)


class HealthMonitor(Node):
    """Publish one diagnostic status per part of the drone, once a second."""

    def __init__(self):
        super().__init__('health_monitor')
        odometry = self.declare_parameter('odometry_topic', '/lidar/odometry').value
        detector = self.declare_parameter('detector', True).value
        limits = Limits()
        self.low = self.declare_parameter('battery_low', limits.battery_return).value
        self.critical = self.declare_parameter('battery_critical', limits.battery_land).value
        self.topics = []
        self.last = {}
        self.stamps = {}
        self.load = None

        self.watch('Lidar', LaserScan, '/scan', 5.0)
        if odometry:
            self.watch('Odometry', Odometry, odometry, 5.0)
        # Every frame comes with a camera_info, which is far cheaper to receive.
        self.watch('Camera', CameraInfo, '/camera/camera_info', 5.0)
        self.watch('Depth camera', CameraInfo, '/depth_camera/camera_info', 5.0)
        if detector:
            self.watch('Survivor detector', String, '/survivor_detection/detections', 2.0)
        # SLAM redraws the map only every few seconds.
        self.watch('Map', OccupancyGrid, '/map', 0.1)

        self.keep('status', VehicleStatus, versioned('/fmu/out/vehicle_status', VehicleStatus))
        self.keep('position', VehicleLocalPosition,
                  versioned('/fmu/out/vehicle_local_position', VehicleLocalPosition))
        self.keep('battery', BatteryStatus,
                  versioned('/fmu/out/battery_status', BatteryStatus))
        self.keep('link', Empty, '/gcs/heartbeat')
        self.navigator = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.publisher = self.create_publisher(DiagnosticArray, '/diagnostics', 10)
        self.create_timer(1.0, self.publish)

    def now(self):
        """Return wall time, which keeps running when a simulator freezes."""
        return time.monotonic()

    def watch(self, name, kind, topic, minimum):
        """Measure a topic's rate, without unpacking the messages."""
        stream = health.Stream(window=3.0 if minimum >= 1.0 else 3.0 / minimum)
        self.topics.append((name, stream, minimum))
        self.create_subscription(kind, topic, lambda _: stream.add(self.now()),
                                 qos_profile_sensor_data, raw=True)

    def keep(self, key, kind, topic):
        """Remember the latest message of a topic."""
        def store(msg):
            self.last[key], self.stamps[key] = msg, self.now()
        self.create_subscription(kind, topic, store, qos_profile_sensor_data)

    def age(self, key):
        """Return seconds since a kept message, or None."""
        return self.now() - self.stamps[key] if key in self.stamps else None

    def computer_load(self):
        """Return CPU %, memory % and temperature, averaged over about 10 s."""
        new = (psutil.cpu_percent(), psutil.virtual_memory().percent, temperature())
        if self.load is None:
            self.load = new
        self.load = tuple(b if a is None or b is None else a + 0.1 * (b - a)
                          for a, b in zip(self.load, new))
        return self.load

    def checks(self):
        """Evaluate every part."""
        status = self.last.get('status', VehicleStatus())
        local = self.last.get('position', VehicleLocalPosition())
        charge = self.last.get('battery', BatteryStatus())
        known = charge.connected and charge.remaining >= 0.0
        out = [
            health.flight_controller(
                'Flight controller', self.age('status'), status.pre_flight_checks_pass,
                status.arming_state == VehicleStatus.ARMING_STATE_ARMED, status.failsafe,
                MODES.get(status.nav_state, f'mode {status.nav_state}')),
            health.battery('Battery', self.age('battery'),
                           charge.remaining if known else None, charge.voltage_v,
                           self.low, self.critical),
            health.position('Position', self.age('position'), local.xy_valid and local.z_valid,
                            max(local.eph, local.epv), local.dead_reckoning),
            health.Check('Range finder', health.OK, f'{local.dist_bottom:.2f} m')
            if local.dist_bottom_valid
            else health.Check('Range finder', health.ERROR, 'no valid range'),
        ]
        out += [health.stream_check(name, stream, self.now(), minimum)
                for name, stream, minimum in self.topics]
        ready = self.navigator.server_is_ready()
        out.append(health.Check('Navigation', health.OK if ready else health.ERROR,
                                'ready' if ready else 'Nav2 not running'))
        link = self.age('link')
        out.append(
            health.Check('Ground link', health.WARN, 'RViz never connected') if link is None
            else health.Check('Ground link', health.ERROR, f'lost for {link:.0f} s') if link > 3.0
            else health.Check('Ground link', health.OK, 'connected'))
        out.append(health.computer('Onboard computer', *self.computer_load()))
        return out

    def publish(self):
        """Publish all checks as standard diagnostics."""
        msg = DiagnosticArray()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.status = [DiagnosticStatus(level=bytes([c.level]), name=c.name, message=c.detail,
                                       hardware_id=HARDWARE_ID) for c in self.checks()]
        self.publisher.publish(msg)


def main(args=None):
    """Run the node."""
    rclpy.init(args=args)
    node = HealthMonitor()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
