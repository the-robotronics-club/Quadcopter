"""Place camera detections on the map and tag them with their grid box."""

from collections import deque
import json
import math

from cv_bridge import CvBridge
from geometry_msgs.msg import PoseStamped
import numpy as np
import rclpy
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.time import Time
from sensor_msgs.msg import CameraInfo, Image
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker, MarkerArray

from quadcopter_mapping.grid import grid_label, SurvivorList, to_start_frame


def yaw_of(q):
    """Return the yaw of a quaternion message."""
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def rotate(q, v):
    """Rotate vector v by quaternion message q."""
    u = np.array([q.x, q.y, q.z])
    return v + 2 * np.cross(u, np.cross(u, v) + q.w * v)


def box_depth(depth, box, color_info, depth_info, whole=False):
    """
    Return (u, v, depth) of a detection box centre in the depth image.

    The two cameras share a viewpoint but not a field of view, so the box is
    carried across through its viewing angles. whole uses all of the box
    instead of its middle.
    """
    def carry(u, v):
        return ((u - color_info.k[2]) / color_info.k[0] * depth_info.k[0] + depth_info.k[2],
                (v - color_info.k[5]) / color_info.k[4] * depth_info.k[4] + depth_info.k[5])

    x1, y1, x2, y2 = box
    # The middle of the box is mostly person; its edges are mostly background.
    across, down = (0.0, 0.0) if whole else (0.35, 0.3)
    left, top = carry(x1 + across * (x2 - x1), y1 + down * (y2 - y1))
    right, bottom = carry(x2 - across * (x2 - x1), y2 - down * (y2 - y1))
    height, width = depth.shape[:2]
    columns = slice(max(0, int(left)), min(width, int(right) + 1))
    rows = slice(max(0, int(top)), min(height, int(bottom) + 1))
    patch = depth[rows, columns]
    patch = patch[np.isfinite(patch) & (patch > 0.1)]
    if patch.size < 10:
        return None
    return (left + right) / 2, (top + bottom) / 2, float(np.median(patch))


class SurvivorMapper(Node):
    """Fuse detections, depth and pose into a list of survivors."""

    def __init__(self):
        super().__init__('survivor_mapper')
        self.camera_frame = self.declare_parameter('camera_frame', 'camera_link').value
        self.max_range = self.declare_parameter('max_range', 5.0).value
        self.cell = self.declare_parameter('grid_cell', 2.0).value
        self.arena = list(self.declare_parameter('arena', [-1.0, 15.0, -15.0, 15.0]).value)
        self.survivors = SurvivorList(
            self.declare_parameter('merge_distance', 0.9).value,
            self.declare_parameter('confirm_sightings', 4).value,
            self.declare_parameter('max_survivors', 6).value)
        self.home = None
        self.color_info = None
        self.depth_info = None
        self.depths = deque(maxlen=60)
        self.cv = CvBridge()
        self.tf = Buffer()
        self.tf_listener = TransformListener(self.tf, self)
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.markers = self.create_publisher(MarkerArray, '/survivors/markers', latched)
        self.json = self.create_publisher(String, '/survivors', latched)
        self.create_subscription(PoseStamped, '/mission/home', self.on_home, latched)
        self.create_subscription(CameraInfo, '/camera/camera_info',
                                 lambda m: setattr(self, 'color_info', m), 10)
        self.create_subscription(CameraInfo, '/depth_camera/camera_info',
                                 lambda m: setattr(self, 'depth_info', m), 10)
        # Reliable on purpose: best-effort images lose fragments and vanish.
        self.create_subscription(Image, '/depth_camera', self.depths.append, 5)
        self.create_subscription(String, '/survivor_detection/detections',
                                 self.on_detections, 10)

    def on_home(self, msg):
        """Store the takeoff pose that anchors the arena grid."""
        p = msg.pose.position
        self.home = (p.x, p.y, yaw_of(msg.pose.orientation))

    def on_detections(self, msg):
        """Locate every box that was detected in this very frame."""
        data = json.loads(msg.data)
        # A bare list is the detector's old format, which carries no timestamp.
        if not isinstance(data, dict) or None in (self.home, self.color_info, self.depth_info):
            return
        stamp = data['stamp']
        boxes = [(d['box_xyxy'], d.get('torso_xy')) for d in data['detections']
                 if d['age_frames'] == 0]
        if not boxes or not self.depths:
            return
        image = min(self.depths, key=lambda m: abs(
            m.header.stamp.sec + m.header.stamp.nanosec * 1e-9 - stamp))
        image_stamp = Time.from_msg(image.header.stamp)
        if abs(image_stamp.nanoseconds * 1e-9 - stamp) > 0.1:
            return
        try:
            transform = self.tf.lookup_transform(
                'map', self.camera_frame, image_stamp, Duration(seconds=0.0)).transform
        except TransformException as error:
            self.get_logger().warning(f'No camera pose: {error}', throttle_duration_sec=5.0)
            return
        depth = self.cv.imgmsg_to_cv2(image, desired_encoding='32FC1')
        changed = False
        for box, torso in boxes:
            if torso:
                box = (torso[0] - 4, torso[1] - 4, torso[0] + 4, torso[1] + 4)
            found = box_depth(depth, box, self.color_info, self.depth_info, bool(torso))
            if found is None or found[2] > self.max_range:
                continue
            u, v, distance = found
            if torso:
                distance += 0.1         # from the skin to the middle of the body
            k = self.depth_info.k
            # camera_link is x forward, y left, z up.
            point = np.array([distance, -(u - k[2]) / k[0] * distance,
                              -(v - k[5]) / k[4] * distance])
            world = rotate(transform.rotation, point)
            x = float(world[0] + transform.translation.x)
            y = float(world[1] + transform.translation.y)
            if grid_label(x, y, self.home, self.arena, self.cell) is None:
                continue
            self.survivors.add(x, y, torso is not None)
            changed = True
        if changed:
            self.publish()

    def publish(self):
        """Publish confirmed survivors as JSON and RViz markers."""
        found = []
        markers = MarkerArray()
        for index, track in enumerate(self.survivors.confirmed(), start=1):
            label = grid_label(track['x'], track['y'], self.home, self.arena, self.cell)
            forward, left = to_start_frame(track['x'], track['y'], self.home)
            found.append({'id': index, 'grid': label, 'x': round(track['x'], 2),
                          'y': round(track['y'], 2), 'forward': round(forward, 2),
                          'left': round(left, 2), 'sightings': track['hits']})
            for kind, height in ((Marker.CYLINDER, 0.5), (Marker.TEXT_VIEW_FACING, 1.4)):
                marker = Marker()
                marker.header.frame_id = 'map'
                marker.header.stamp = self.get_clock().now().to_msg()
                marker.ns = 'survivor' if kind == Marker.CYLINDER else 'label'
                marker.id = index
                marker.type = kind
                marker.pose.position.x = track['x']
                marker.pose.position.y = track['y']
                marker.pose.position.z = height
                marker.pose.orientation.w = 1.0
                marker.scale.x = marker.scale.y = 0.4
                marker.scale.z = 1.0 if kind == Marker.CYLINDER else 0.4
                marker.color.r, marker.color.a = 1.0, 0.9
                marker.text = f'#{index} {label}'
                markers.markers.append(marker)
        self.json.publish(String(data=json.dumps(found)))
        self.markers.publish(markers)


def main(args=None):
    """Run the node."""
    rclpy.init(args=args)
    node = SurvivorMapper()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
