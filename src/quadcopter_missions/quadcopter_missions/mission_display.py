"""Draw the grid, trail and mission buttons on the RViz map."""

import json
import math

from geometry_msgs.msg import Point
from interactive_markers.interactive_marker_server import InteractiveMarkerServer
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import ColorRGBA, Empty, String
from visualization_msgs.msg import (InteractiveMarker, InteractiveMarkerControl,
                                    InteractiveMarkerFeedback, Marker, MarkerArray)

from quadcopter_mapping.grid import column_name

# name: (label, colour, states in which it can be pressed)
BUTTONS = {
    'start': ('START', (0.17, 0.60, 0.30), ('READY',)),
    'recall': ('RECALL', (0.85, 0.60, 0.10), ('TAKEOFF', 'EXPLORE')),
    'abort': ('ABORT', (0.80, 0.20, 0.15), ('ARMING', 'TAKEOFF', 'EXPLORE', 'RETURN')),
    'kill': ('CUT MOTORS', (0.45, 0.05, 0.05),
             ('ARMING', 'TAKEOFF', 'EXPLORE', 'RETURN', 'LAND')),
}
GREY = (0.35, 0.37, 0.40)


def color(rgb, alpha=1.0):
    """Build a colour message."""
    return ColorRGBA(r=float(rgb[0]), g=float(rgb[1]), b=float(rgb[2]), a=float(alpha))


def status_text(status):
    """Return the headline; the health panel shows the rest."""
    return status['state'] + (f"  ({status['reason']})" if status['reason'] else '')


class MissionDisplay(Node):
    """Publish RViz markers and relay button clicks to /mission/command."""

    def __init__(self):
        super().__init__('mission_display')
        self.arena = list(self.declare_parameter('arena', [-1.0, 15.0, -15.0, 15.0]).value)
        self.cell = self.declare_parameter('grid_cell', 2.0).value
        self.status = None
        self.trail = []
        self.drawn = None
        self.kill_armed_until = 0.0
        self.command_pub = self.create_publisher(String, '/mission/command', 10)
        self.heartbeat_pub = self.create_publisher(Empty, '/gcs/heartbeat', 10)
        self.markers = self.create_publisher(MarkerArray, '/mission/display', 10)
        self.server = InteractiveMarkerServer(self, 'mission_controls')
        self.create_subscription(String, '/mission/status', self.on_status, 10)
        self.create_timer(0.5, self.draw)
        self.create_timer(1.0, self.heartbeat)

    def heartbeat(self):
        """
        Report a live GCS only while an RViz window is showing this display.

        DDS drops the subscriber when the link to the RViz computer is lost.
        """
        if self.count_subscribers('/mission/display') > 0:
            self.heartbeat_pub.publish(Empty())

    def on_status(self, msg):
        """Store mission status and extend the flight trail."""
        self.status = json.loads(msg.data)
        pose = self.status['pose']
        if pose and (not self.trail or math.dist(self.trail[-1], pose[:2]) > 0.1):
            self.trail.append(pose[:2])

    def place(self, forward, left, z=0.05):
        """Convert start-frame coordinates to a map point."""
        x, y, yaw = self.status['home'] or self.status['pose']
        c, s = math.cos(yaw), math.sin(yaw)
        return Point(x=x + c * forward - s * left, y=y + s * forward + c * left, z=z)

    def marker(self, ns, index, kind, scale, rgb, alpha=1.0):
        """Create a marker in the map frame."""
        m = Marker()
        m.header.frame_id = 'map'
        m.ns, m.id, m.type = ns, index, kind
        m.pose.orientation.w = 1.0
        m.scale.x, m.scale.y, m.scale.z = (float(v) for v in scale)
        m.color = color(rgb, alpha)
        return m

    def text(self, ns, index, position, size, rgb, text):
        """Create a text marker."""
        m = self.marker(ns, index, Marker.TEXT_VIEW_FACING, (0, 0, size), rgb)
        m.pose.position, m.text = position, text
        return m

    def draw(self):
        """Refresh everything."""
        if self.status is None or self.status['pose'] is None:
            return
        back, front, right, left = self.arena
        out = []
        grid = self.marker('grid', 0, Marker.LINE_LIST, (0.02, 0, 0), (0.3, 0.55, 0.85), 0.6)
        columns = math.ceil((left - right) / self.cell - 1e-6)
        rows = math.ceil((front - back) / self.cell - 1e-6)
        for i in range(columns + 1):
            edge = max(right, left - i * self.cell)
            grid.points += [self.place(back, edge), self.place(front, edge)]
            if i < columns:
                out.append(self.text('column', i, self.place(back - 0.35, edge - self.cell / 2),
                                     0.45, (0.55, 0.75, 1.0), column_name(i)))
        for i in range(rows + 1):
            edge = min(front, back + i * self.cell)
            grid.points += [self.place(edge, right), self.place(edge, left)]
            if i < rows:
                out.append(self.text('row', i, self.place(edge + self.cell / 2, left + 0.35),
                                     0.45, (0.55, 0.75, 1.0), str(i + 1)))
        out.append(grid)
        if len(self.trail) > 1:
            trail = self.marker('trail', 0, Marker.LINE_STRIP, (0.05, 0, 0), (0.1, 0.45, 1.0))
            trail.points = [Point(x=p[0], y=p[1], z=0.1) for p in self.trail]
            out.append(trail)
        x, y, yaw = self.status['pose']
        drone = self.marker('drone', 0, Marker.ARROW, (0.7, 0.25, 0.1), (0.1, 0.35, 1.0))
        drone.pose.position = Point(x=x, y=y, z=2.0)
        drone.pose.orientation.z, drone.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        out.append(drone)
        out.append(self.text('status', 0, self.place(front + 1.2, (left + right) / 2, 2.0),
                             0.5, (1, 1, 1), status_text(self.status)))
        self.markers.publish(MarkerArray(markers=out))
        self.draw_buttons()

    def draw_buttons(self):
        """Place the buttons under the map; grey out those that do nothing now."""
        state = self.status['state']
        confirming = self.now() < self.kill_armed_until
        anchor = self.status['home'] or [round(v, 1) for v in self.status['pose']]
        key = (state, confirming, tuple(anchor))
        if key == self.drawn:
            return
        self.drawn = key
        back, _, right, left = self.arena
        width = max(1.9, min(3.0, (left - right) / len(BUTTONS)))
        for i, (name, (label, rgb, states)) in enumerate(BUTTONS.items()):
            active = state in states
            if name == 'kill' and confirming:
                label = 'CLICK AGAIN'
            button = InteractiveMarker()
            button.header.frame_id = 'map'
            button.name = name
            middle = (left + right) / 2 + width * ((len(BUTTONS) - 1) / 2 - i)
            button.pose.position = self.place(back - 1.4, middle, 0.0)
            yaw = anchor[2]
            button.pose.orientation.z = math.sin(yaw / 2)
            button.pose.orientation.w = math.cos(yaw / 2)
            button.scale = 1.0
            control = InteractiveMarkerControl()
            control.name = 'press'
            control.interaction_mode = InteractiveMarkerControl.BUTTON
            control.always_visible = True
            box = Marker(type=Marker.CUBE, color=color(rgb if active else GREY))
            box.pose.orientation.w = 1.0
            box.scale.x, box.scale.y, box.scale.z = 0.8, width - 0.15, 0.1
            text = Marker(type=Marker.TEXT_VIEW_FACING, text=label,
                          color=color((1, 1, 1), 1.0 if active else 0.5))
            text.pose.orientation.w = 1.0
            text.pose.position.z = 0.3
            text.scale.z = 0.24
            control.markers = [box, text]
            button.controls = [control]
            self.server.insert(button, feedback_callback=self.on_click)
        self.server.applyChanges()

    def now(self):
        """Return the node clock in seconds."""
        return self.get_clock().now().nanoseconds * 1e-9

    def on_click(self, feedback):
        """Send the command behind a button; cutting motors takes two clicks."""
        if feedback.event_type != InteractiveMarkerFeedback.BUTTON_CLICK or self.status is None:
            return
        name = feedback.marker_name
        if self.status['state'] not in BUTTONS[name][2]:
            return
        if name == 'kill' and self.now() > self.kill_armed_until:
            self.kill_armed_until = self.now() + 3.0
            return
        self.get_logger().info(f'Button pressed: {name}')
        self.command_pub.publish(String(data=name))


def main(args=None):
    """Run the node."""
    rclpy.init(args=args)
    node = MissionDisplay()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
