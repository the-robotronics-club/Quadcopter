"""Start Gazebo Ignition (Fortress), spawn the drone, and bridge its sensors."""

import os
import re

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, OpaqueFunction,
                            SetEnvironmentVariable)
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from quadcopter_bringup.drones import add_noise, DRONES


def start(context):
    """Build the actions that need the resolved world name."""
    def value(name):
        return LaunchConfiguration(name).perform(context)

    share = get_package_share_directory('quadcopter_bringup')
    world = value('world')
    with open(world) as f:
        match = re.search(r'<world\s+name=["\']([^"\']+)', f.read())
    if match is None:
        raise RuntimeError(f'No <world> element in {world}')
    name = match.group(1)
    drone = DRONES[value('drone')]
    model = drone['model']
    noisy = os.path.expanduser('~/.ros/quadcopter_sim/models')
    px4_models = os.path.join(value('px4_dir'), 'Tools', 'simulation', 'gz', 'models')
    resources = [os.path.join(share, 'models'), px4_models, noisy,
                 os.environ.get('IGN_GAZEBO_RESOURCE_PATH', '')]
    sdf = os.path.join(share, 'models', model, 'model.sdf')
    if value('noise').lower() == 'true':
        sdf = add_noise(sdf, os.path.join(px4_models, 'OakD-Lite', 'model.sdf'), noisy)
    lidar = [str(v) for v in drone['lidar']]
    *camera_position, camera_pitch = [str(v) for v in drone['camera']]
    camera = f'/world/{name}/model/{model}/link/camera_link/sensor/IMX214'
    headless = value('headless').lower() == 'true'
    return [
        SetEnvironmentVariable('IGN_GAZEBO_RESOURCE_PATH',
                               os.pathsep.join(r for r in resources if r)),
        # Start the server and the window separately. Started together, the server
        # waits for one message from the window, and hangs if that gets lost.
        ExecuteProcess(
            cmd=['ign', 'gazebo', '-s', '-r', world] + (['--headless-rendering']
                                                        if headless else []),
            output='screen', name='ign_gazebo'),
        *([] if headless else [ExecuteProcess(
            cmd=['ign', 'gazebo', '-g'], output='screen', name='ign_gazebo_gui')]),
        Node(package='ros_gz_sim', executable='create', output='screen',
             arguments=['-world', name, '-name', model, '-file', sdf,
                        '-x', value('x'), '-y', value('y'), '-z', value('z')]),
        Node(package='ros_gz_bridge', executable='parameter_bridge', output='screen',
             arguments=[
                 '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock',
                 '/scan@sensor_msgs/msg/LaserScan[ignition.msgs.LaserScan',
                 '/depth_camera@sensor_msgs/msg/Image[ignition.msgs.Image',
                 '/camera_info@sensor_msgs/msg/CameraInfo[ignition.msgs.CameraInfo',
                 f'{camera}/image@sensor_msgs/msg/Image[ignition.msgs.Image',
                 f'{camera}/camera_info@sensor_msgs/msg/CameraInfo[ignition.msgs.CameraInfo',
             ],
             remappings=[('/camera_info', '/depth_camera/camera_info'),
                         (f'{camera}/image', '/camera/image_raw'),
                         (f'{camera}/camera_info', '/camera/camera_info')]),
        Node(package='tf2_ros', executable='static_transform_publisher',
             name='x500_lidar_tf', output='screen',
             arguments=[*lidar, '0.0', '0.0', '0.0', 'base_link', 'nav_lidar_link']),
        Node(package='tf2_ros', executable='static_transform_publisher',
             name='x500_camera_tf', output='screen',
             arguments=[*camera_position, '0.0', camera_pitch, '0.0',
                        'base_link', 'camera_link']),
    ]


def generate_launch_description():
    """Build the launch description."""
    world = os.path.join(get_package_share_directory('quadcopter_bringup'),
                         'worlds', 'x500_nav2.sdf')
    px4 = os.environ.get('PX4_AUTOPILOT_DIR', os.path.expanduser('~/PX4-Autopilot'))
    return LaunchDescription([
        DeclareLaunchArgument('world', default_value=world),
        DeclareLaunchArgument('px4_dir', default_value=px4,
                              description='PX4-Autopilot directory, for its drone models'),
        DeclareLaunchArgument('headless', default_value='false'),
        DeclareLaunchArgument('drone', default_value='x500', choices=sorted(DRONES)),
        DeclareLaunchArgument('noise', default_value='false',
                              description='Add lidar and camera noise'),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='0.1'),
        OpaqueFunction(function=start),
    ])
