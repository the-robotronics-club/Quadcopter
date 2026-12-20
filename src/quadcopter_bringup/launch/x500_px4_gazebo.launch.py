"""
Fly the whole mission in Gazebo Ignition (Fortress) with PX4 SITL.

Without a world argument a maze with survivors is generated; change it with
maze_seed. GPS and compass are off unless gps:=true.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription,
                            LogInfo, OpaqueFunction)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from quadcopter_bringup.maze_world import generate

WORK = os.path.expanduser('~/.ros/quadcopter_sim')


def read_params(path):
    """Parse 'NAME VALUE # comment' lines."""
    params = {}
    with open(path) as f:
        for line in f:
            fields = line.split('#')[0].split()
            if fields:
                params[fields[0]] = fields[1]
    return params


def start(context):
    """Build everything that depends on the argument values."""
    def value(name):
        return LaunchConfiguration(name).perform(context)

    def flag(name):
        return value(name).lower() == 'true'

    share = get_package_share_directory('quadcopter_bringup')
    px4 = os.path.join(value('px4_dir'), 'build', 'px4_sitl_default')
    if not os.path.exists(os.path.join(px4, 'bin', 'px4')):
        raise RuntimeError(f'No PX4 SITL build in {px4}. Run "make px4_sitl_default" in '
                           'PX4-Autopilot, or pass px4_dir:=/path/to/PX4-Autopilot')
    actions = []
    world, arena, cell = value('world'), value('arena'), value('grid_cell')
    if not world:
        # Importing the pip build of OpenCV points Qt at its own plugins, which
        # would crash RViz and the Gazebo window. Undo that before starting them.
        environment = dict(os.environ)
        world, maze = generate(os.path.join(WORK, 'maze'), cell=float(cell),
                               seed=int(value('maze_seed')))
        os.environ.clear()
        os.environ.update(environment)
        arena = str([float(v) for v in maze['arena']])
        actions.append(LogInfo(msg=f"Generated {world}; survivors at {maze['survivors']}"))
    with open(world) as f:
        world_name = f.read().split('<world name="')[1].split('"')[0]

    params = {
        # Outputs go through PX4's MAVLink simulator port, not its gz plugin.
        'SIM_GZ_EN': '0', 'PWM_MAIN_FUNC1': '101', 'PWM_MAIN_FUNC2': '102',
        'PWM_MAIN_FUNC3': '103', 'PWM_MAIN_FUNC4': '104',
        # PX4 already runs on simulation time, as do the ROS nodes.
        'UXRCE_DDS_SYNCT': '0',
        # Keep DDS on this computer. Without it, ROS nodes pinned to the
        # loopback interface never discover the agent.
        'UXRCE_DDS_PTCFG': '1',
        'COM_RC_IN_MODE': '4', 'NAV_DLL_ACT': '0',
    }
    if not flag('gps'):
        params.update(read_params(os.path.join(share, 'config', 'px4_gps_denied.params')))
    # A private working directory keeps these parameters out of other PX4 sims.
    rootfs = os.path.join(WORK, 'px4_gps' if flag('gps') else 'px4')
    os.makedirs(rootfs, exist_ok=True)
    environment = {f'PX4_PARAM_{name}': v for name, v in params.items()}
    environment.update({'PX4_SIMULATOR': 'ignition', 'PX4_SIM_MODEL': 'x500',
                        'PX4_SYS_AUTOSTART': '4001'})

    def include(name, arguments):
        return IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(share, 'launch', name)),
            launch_arguments=arguments.items())

    return actions + [
        include('x500_nav2.launch.py', {
            'world': world, 'px4_dir': value('px4_dir'), 'headless': value('headless')}),
        Node(package='px4_ignition_bridge', executable='px4_ignition_bridge', output='screen',
             arguments=['--world', world_name] + (['--gps'] if flag('gps') else [])),
        ExecuteProcess(cmd=[os.path.join(px4, 'bin', 'px4'), '-d', '-w', rootfs,
                            os.path.join(px4, 'etc')],
                       additional_env=environment, cwd=rootfs, output='screen', name='px4'),
        ExecuteProcess(cmd=['MicroXRCEAgent', 'udp4', '-p', '8888'], output='log',
                       name='xrce_agent', condition=IfCondition(value('agent'))),
        include('mission.launch.py', {
            'use_sim_time': 'true', 'arena': arena, 'grid_cell': cell,
            'odometry': 'none' if flag('gps') else 'lidar', 'model': value('model'),
            'detector': value('detector')}),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(share, 'launch', 'ground_station.launch.py')),
            condition=IfCondition(value('rviz')),
            launch_arguments={'use_sim_time': 'true'}.items()),
    ]


def generate_launch_description():
    """Build the launch description."""
    px4 = os.environ.get('PX4_AUTOPILOT_DIR', os.path.expanduser('~/PX4-Autopilot'))
    arguments = [
        ('px4_dir', px4, 'PX4-Autopilot directory with a px4_sitl_default build'),
        ('world', '', 'World file; empty generates a maze'),
        ('maze_seed', '3', 'Layout of the generated maze'),
        ('grid_cell', '2.0', 'Grid box size, and cell size of the generated maze'),
        ('arena', '[-1.0, 15.0, -15.0, 15.0]', 'Search area when world is given'),
        ('gps', 'false', 'Let PX4 use simulated GPS and compass'),
        ('headless', 'false', 'Run without the Gazebo window'),
        ('rviz', 'true', 'Open the RViz ground station'),
        ('agent', 'true', 'Start the MicroXRCE-DDS agent'),
        ('detector', 'true', 'Run the survivor detector'),
        ('model', 'yolo11s.onnx', 'Detector weights'),
    ]
    return LaunchDescription(
        [DeclareLaunchArgument(n, default_value=d, description=t) for n, d, t in arguments]
        + [OpaqueFunction(function=start)])
