"""Launch SLAM, Nav2, and the PX4 setpoint bridge for a planar drone."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node, SetParameter
from launch_ros.substitutions import FindPackageShare
from nav2_common.launch import RewrittenYaml


def generate_launch_description():
    """Build the launch description."""
    params = RewrittenYaml(
        source_file=PathJoinSubstitution([
            FindPackageShare('quadcopter_bringup'), 'config', 'nav2_params.yaml']),
        param_rewrites={'robot_radius': LaunchConfiguration('robot_radius'),
                        'use_scan_matching': LaunchConfiguration('slam_corrections'),
                        'do_loop_closing': LaunchConfiguration('slam_corrections')},
        convert_types=True)
    nav2 = PathJoinSubstitution([
        FindPackageShare('nav2_bringup'), 'launch', 'navigation_launch.py'
    ])
    slam = PathJoinSubstitution([
        FindPackageShare('slam_toolbox'), 'launch', 'online_async_launch.py'
    ])
    use_sim_time = LaunchConfiguration('use_sim_time')
    depth_topic = LaunchConfiguration('depth_topic')
    camera_info_topic = LaunchConfiguration('camera_info_topic')
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument('start_slam', default_value='true'),
        DeclareLaunchArgument('slam_corrections', default_value='true',
                              description='Let SLAM correct /odom; needed if it drifts'),
        DeclareLaunchArgument('robot_radius', default_value='0.38',
                              description='Centre to furthest propeller tip or guard (m)'),
        DeclareLaunchArgument('use_depth_scan', default_value='false'),
        DeclareLaunchArgument('depth_topic', default_value='/depth_camera'),
        DeclareLaunchArgument('camera_info_topic', default_value='/depth_camera/camera_info'),
        GroupAction([
            # Nav2's own launch file only overrides use_sim_time where the YAML
            # already lists it, so set it for every node here.
            SetParameter('use_sim_time', use_sim_time),
            Node(package='quadcopter_bringup', executable='nav2_px4_bridge',
                 name='nav2_px4_bridge', output='screen'),
            Node(package='depthimage_to_laserscan', executable='depthimage_to_laserscan_node',
                 name='depth_to_scan', output='screen',
                 condition=IfCondition(LaunchConfiguration('use_depth_scan')),
                 parameters=[{'output_frame': 'base_link', 'range_min': 0.25,
                              'range_max': 5.0, 'scan_height': 20}],
                 remappings=[('depth', depth_topic), ('depth_camera_info', camera_info_topic),
                             ('scan', '/scan')]),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(slam),
                condition=IfCondition(LaunchConfiguration('start_slam')),
                launch_arguments={'use_sim_time': use_sim_time,
                                  'slam_params_file': params}.items()),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(nav2),
                launch_arguments={'use_sim_time': use_sim_time,
                                  'params_file': params,
                                  'autostart': 'true'}.items()),
        ]),
    ])
