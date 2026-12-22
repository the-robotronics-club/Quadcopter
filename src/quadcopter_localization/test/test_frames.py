"""Check the ROS to PX4 frame conversion."""

import math

from nav_msgs.msg import Odometry
from px4_msgs.msg import VehicleOdometry
import pytest

from quadcopter_localization.external_odometry_bridge import flu_to_frd_odometry


def test_left_and_up_become_right_and_down():
    """Flip y and z, and reverse the sense of yaw."""
    odom = Odometry()
    odom.pose.pose.position.x, odom.pose.pose.position.y = 1.0, 2.0
    odom.pose.pose.position.z = 3.0
    odom.pose.pose.orientation.z = math.sin(0.25)
    odom.pose.pose.orientation.w = math.cos(0.25)
    odom.twist.twist.linear.y = 0.5
    msg = flu_to_frd_odometry(odom)
    assert msg.pose_frame == VehicleOdometry.POSE_FRAME_FRD
    assert list(msg.position) == pytest.approx([1.0, -2.0, -3.0])
    w, _, _, z = msg.q
    assert 2 * math.atan2(z, w) == pytest.approx(-0.5, abs=1e-6)
    assert list(msg.velocity) == pytest.approx([0.0, -0.5, 0.0])
    assert min(msg.position_variance) > 0
