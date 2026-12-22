"""
Fly the whole mission in Gazebo Ignition (Fortress) with PX4 SITL.

Without a world argument a maze with survivors is generated; change it with
maze_seed and difficulty. GPS and compass are off unless gps:=true.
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
from quadcopter_bringup.drones import DRONES
from quadcopter_bringup.maze_world import generate

WORK = os.path.expanduser('~/.ros/quadcopter_sim')

# Every entry is also a launch argument, so one factor can be changed at a time.
LEVELS = {
    'easy': {'grid_cell': '2.0', 'size': '5x4', 'rooms': '0', 'loops': '2', 'wall': '0.1',
             'survivors': '4', 'poses': 'photo', 'noise': 'false', 'drone': 'x500'},
    'medium': {'grid_cell': '2.0', 'size': '7x7', 'rooms': '0', 'loops': '6', 'wall': '0.1',
               'survivors': '6', 'poses': 'people', 'noise': 'true', 'drone': 'x500'},
    # The competition arena: 15 x 15 m, 1 m corridors and nine 2 x 2 m rooms.
    'hard': {'grid_cell': '1.0', 'size': '15x15', 'rooms': '9', 'loops': '25',
             'wall': '0.02', 'survivors': '6', 'poses': 'people', 'noise': 'true',
             'drone': 'compact'},
}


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
        given = LaunchConfiguration(name).perform(context)
        return given or LEVELS[LaunchConfiguration('difficulty').perform(context)].get(name, '')

    def flag(name):
        return value(name).lower() == 'true'

    share = get_package_share_directory('quadcopter_bringup')
    px4 = os.path.join(value('px4_dir'), 'build', 'px4_sitl_default')
    if not os.path.exists(os.path.join(px4, 'bin', 'px4')):
        raise RuntimeError(f'No PX4 SITL build in {px4}. Run "make px4_sitl_default" in '
                           'PX4-Autopilot, or pass px4_dir:=/path/to/PX4-Autopilot')
    model = value('model') or 'yolo11s.onnx'
    detector = {}
    if value('poses') == 'people' and not value('model'):
        # General models miss people lying down; this one was trained on them.
        model = os.path.join(get_package_share_directory('survivor_detection'), 'models',
                             'survivor_pose.pt')
        detector = {'confidence': '0.45', 'image_size': '640', 'enhance': 'false'}
    actions = []
    world, arena, cell = value('world'), value('arena'), value('grid_cell')
    if not world:
        # Importing the pip build of OpenCV points Qt at its own plugins, which
        # would crash RViz and the Gazebo window. Undo that before starting them.
        environment = dict(os.environ)
        columns, rows = (int(v) for v in value('size').split('x'))
        world, maze = generate(
            os.path.join(WORK, 'maze'), columns, rows, float(cell), int(value('maze_seed')),
            int(value('loops')), int(value('survivors')), rooms=int(value('rooms')),
            poses=value('poses'), thickness=float(value('wall')))
        os.environ.clear()
        os.environ.update(environment)
        arena = str([float(v) for v in maze['arena']])
        actions.append(LogInfo(msg=f"Generated {world}; survivors at {maze['survivors']}"))
    with open(world) as f:
        world_name = f.read().split('<world name="')[1].split('"')[0]

    drone = DRONES[value('drone')]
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
    params.update(drone['px4'])
    # A private working directory keeps these parameters out of other PX4 sims.
    rootfs = os.path.join(WORK, f"px4_{value('drone')}" + ('_gps' if flag('gps') else ''))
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
            'world': world, 'px4_dir': value('px4_dir'), 'headless': value('headless'),
            'drone': value('drone'), 'noise': value('noise')}),
        Node(package='px4_ignition_bridge', executable='px4_ignition_bridge', output='screen',
             arguments=['--world', world_name, '--model', drone['model'],
                        '--min-speed', str(drone['motor_speed'][0]),
                        '--max-speed', str(drone['motor_speed'][1])]
             + (['--gps'] if flag('gps') else [])),
        ExecuteProcess(cmd=[os.path.join(px4, 'bin', 'px4'), '-d', '-w', rootfs,
                            os.path.join(px4, 'etc')],
                       additional_env=environment, cwd=rootfs, output='screen', name='px4'),
        ExecuteProcess(cmd=['MicroXRCEAgent', 'udp4', '-p', '8888'], output='log',
                       name='xrce_agent', condition=IfCondition(value('agent'))),
        include('mission.launch.py', {
            'use_sim_time': 'true', 'arena': arena, 'grid_cell': cell,
            'odometry': 'none' if flag('gps') else 'lidar', 'model': model,
            'detector': value('detector'), **detector,
            'robot_radius': str(drone['robot_radius']), 'clearance': str(drone['clearance']),
            'camera_min_range': str(drone['camera_min_range']),
            'lidar_x': str(drone['lidar'][0]),
            'lidar_min_range': str(drone['lidar_min_range'])}),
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
        ('difficulty', 'easy', 'easy, medium or hard; sets the arguments left empty below'),
        ('grid_cell', '', 'Grid box size, and cell size of the generated maze, in metres'),
        ('size', '', 'Maze size in cells, e.g. 15x15'),
        ('rooms', '', 'Number of rooms of 2 x 2 cells'),
        ('loops', '', 'Extra openings between corridors'),
        ('wall', '', 'Wall thickness in metres'),
        ('survivors', '', 'Number of survivors, up to 6'),
        ('poses', '', 'photo: standing cut-outs; people: 3D, most sitting or lying down'),
        ('noise', '', 'true adds lidar and camera noise'),
        ('drone', '', 'x500, or compact: 0.41 m wide with propeller guards'),
        ('arena', '[-1.0, 15.0, -15.0, 15.0]', 'Search area when world is given'),
        ('gps', 'false', 'Let PX4 use simulated GPS and compass'),
        ('headless', 'false', 'Run without the Gazebo window'),
        ('rviz', 'true', 'Open the RViz ground station'),
        ('agent', 'true', 'Start the MicroXRCE-DDS agent'),
        ('detector', 'true', 'Run the survivor detector'),
        ('model', '', 'Detector weights; empty picks one that suits the survivors'),
    ]
    return LaunchDescription(
        [DeclareLaunchArgument(n, default_value=d, description=t) for n, d, t in arguments]
        + [OpaqueFunction(function=start)])
