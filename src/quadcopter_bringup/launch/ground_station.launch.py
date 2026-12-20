"""Launch the ground station: RViz and the health dashboard."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    """Build the launch description."""
    config = os.path.join(get_package_share_directory('quadcopter_bringup'),
                          'config', 'x500_nav2.rviz')
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='false',
                              description='Use the simulation clock'),
        Node(package='quadcopter_missions', executable='health_panel', output='screen'),
        Node(package='rviz2', executable='rviz2', output='screen',
             arguments=['-d', config],
             parameters=[{'use_sim_time': LaunchConfiguration('use_sim_time')}]),
    ])
