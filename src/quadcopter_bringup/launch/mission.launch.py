"""
Launch the autonomy stack: GPS-free pose, SLAM, Nav2, detection, mission.

Runs the same way in simulation and on the drone. With real VIO, use
odometry:=external and odometry_topic:=<your VIO nav_msgs/Odometry topic>.
Run ground_station.launch.py on the ground computer.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition, LaunchConfigurationEquals
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (LaunchConfiguration, PathJoinSubstitution,
                                  PythonExpression)
from launch_ros.actions import Node, SetParameter
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Build the launch description."""
    def arg(name, default, description):
        return DeclareLaunchArgument(name, default_value=default, description=description)

    def number_list(name):
        return ParameterValue(LaunchConfiguration(name), value_type=None)

    use_sim_time = LaunchConfiguration('use_sim_time')
    arena = number_list('arena')

    def number(name):
        return ParameterValue(LaunchConfiguration(name), value_type=float)

    cell = number('grid_cell')
    return LaunchDescription([
        arg('use_sim_time', 'false', 'Use the simulation clock'),
        arg('odometry', 'lidar', 'lidar: run lidar_odometry; external: VIO supplies it; '
                                 'none: PX4 already has its own position (e.g. GPS)'),
        arg('odometry_topic', '/lidar/odometry', 'nav_msgs/Odometry topic sent to PX4'),
        arg('arena', '[-1.0, 15.0, -15.0, 15.0]',
            'Search area from the start pose: [back, front, right, left] in metres'),
        arg('grid_cell', '2.0', 'Arena grid box size in metres'),
        arg('altitude', '1.2', 'Search altitude in metres'),
        arg('robot_radius', '0.38', 'Centre to furthest propeller tip or guard in metres'),
        arg('clearance', '0.07', 'Extra space to walls the search asks for, in metres'),
        arg('camera_min_range', '0.6', 'Nearest floor the camera can see, in metres'),
        arg('lidar_x', '0.10', 'Lidar position ahead of the drone centre, in metres'),
        arg('lidar_min_range', '0.35', 'Ignore lidar returns nearer than this, in metres'),
        arg('detector', 'true', 'Run the survivor detector'),
        arg('model', 'yolo11s.onnx', 'Detector weights'),
        arg('confidence', '0.25', 'Detector confidence threshold'),
        arg('image_size', '480', 'Detector input size in pixels'),
        arg('enhance', 'true', 'Brighten and dehaze images before detection'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('quadcopter_bringup'), 'launch', 'nav2_drone.launch.py'])),
            launch_arguments={'use_sim_time': use_sim_time,
                              'robot_radius': LaunchConfiguration('robot_radius'),
                              'slam_corrections': PythonExpression([
                                  "'false' if '", LaunchConfiguration('odometry'),
                                  "' == 'lidar' else 'true'"])}.items()),
        GroupAction([
            SetParameter('use_sim_time', use_sim_time),
            Node(package='quadcopter_localization', executable='lidar_odometry',
                 output='screen', condition=LaunchConfigurationEquals('odometry', 'lidar'),
                 parameters=[{'lidar_x': number('lidar_x'),
                              'min_range': number('lidar_min_range')}]),
            Node(package='quadcopter_localization', executable='external_odometry_bridge',
                 output='screen',
                 parameters=[{'odometry_topic': LaunchConfiguration('odometry_topic')}]),
            Node(package='survivor_detection', executable='detection_node', output='screen',
                 condition=IfCondition(LaunchConfiguration('detector')),
                 parameters=[{'camera_topic': '/camera/image_raw', 'show_debug_window': False,
                              'model': LaunchConfiguration('model'),
                              'confidence': number('confidence'),
                              'image_size': ParameterValue(
                                  LaunchConfiguration('image_size'), value_type=int),
                              'enhance': ParameterValue(
                                  LaunchConfiguration('enhance'), value_type=bool)}]),
            Node(package='quadcopter_mapping', executable='survivor_mapper', output='screen',
                 parameters=[{'arena': arena, 'grid_cell': cell}]),
            Node(package='quadcopter_missions', executable='mission_manager', output='screen',
                 parameters=[{'arena': arena, 'altitude': number('altitude'),
                              'robot_radius': ParameterValue(PythonExpression([
                                  LaunchConfiguration('robot_radius'), ' + ',
                                  LaunchConfiguration('clearance')]), value_type=float),
                              'camera_min_range': number('camera_min_range')}]),
            Node(package='quadcopter_missions', executable='health_monitor', output='screen',
                 parameters=[{
                     'use_sim_time': False,      # it measures real time
                     'detector': ParameterValue(LaunchConfiguration('detector'), value_type=bool),
                     'odometry_topic': PythonExpression([
                         "'' if '", LaunchConfiguration('odometry'), "' == 'none' else '",
                         LaunchConfiguration('odometry_topic'), "'"])}]),
            Node(package='quadcopter_missions', executable='mission_display', output='screen',
                 parameters=[{'arena': arena, 'grid_cell': cell}]),
        ]),
    ])
