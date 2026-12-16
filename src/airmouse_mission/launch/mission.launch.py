"""Full NIDAR AirMouse mission: Ignition Gazebo + PX4 SITL + autonomy + RViz GCS.

    ros2 launch airmouse_mission mission.launch.py seed:=1
    ros2 launch airmouse_mission mission.launch.py seed:=2 autostart:=true record:=true

Without autostart the drone waits on the pad until START MISSION is pressed in
the RViz mission-control panel.
"""
import json
import os
import subprocess

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, EmitEvent, ExecuteProcess, LogInfo, OpaqueFunction,
                            RegisterEventHandler, SetEnvironmentVariable, TimerAction)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

ARGS = {
    'seed': ('1', 'arena layout; every seed is a different maze'),
    'rooms': ('9', 'number of 2 m x 2 m rooms'),
    'survivors': ('6', 'number of survivors (0-6)'),
    'light': ('0.75', 'interior light level, 0.2 (dim) to 1.0'),
    'rviz': ('true', 'open the RViz ground control station'),
    'gui': ('false', 'also open the Ignition Gazebo window'),
    'autostart': ('false', 'press START automatically when the drone is ready'),
    'record': ('false', 'record videos into <out>'),
    'gcs_display': ('', 'X display for RViz, e.g. :77 to record on a virtual screen (default: yours)'),
    'event': ('', 'headless failsafe test, e.g. recall@60, abort@40, estop@30, linkloss@60'),
    'geofence_north': ('15.0', 'failsafe test: northern limit of the permitted area [m]'),
    'battery_s': ('1080', 'battery endurance [s]; lower it to test the low-battery recall'),
    'max_speed': ('1.2', 'cruise speed [m/s]'),
    'exit_when_done': ('true', 'shut everything down after scoring'),
    'out': ('', 'output folder (default ~/airmouse_runs/seed_<seed>)'),
}


def setup(ctx):
    a = {k: LaunchConfiguration(k).perform(ctx) for k in ARGS}
    on = lambda k: a[k].lower() in ('1', 'true', 'yes')
    gz_share = get_package_share_directory('airmouse_gazebo')
    gz_lib = os.path.join(get_package_prefix('airmouse_gazebo'), 'lib', 'airmouse_gazebo')
    out = os.path.abspath(os.path.expanduser(a['out'] or f'~/airmouse_runs/seed_{a["seed"]}'))
    os.makedirs(out, exist_ok=True)
    world = os.path.join(out, 'arena')
    subprocess.run(['python3', os.path.join(gz_lib, 'generate_arena.py'), '--seed', a['seed'], '--rooms', a['rooms'],
                    '--survivors', a['survivors'], '--light', a['light'], '--out', world]
                   + ([] if on('record') else ['--no-spectators']), check=True)
    with open(world + '.truth.json') as f:
        entry = json.load(f)['entry'][0]       # the crew can see which opening the pad is in front of

    result = os.path.join(out, 'result.json')
    referee = Node(package='airmouse_mission', executable='referee', output='screen',
                   parameters=[{'truth': world + '.truth.json', 'result': result}])
    env = {'IGN_GAZEBO_RESOURCE_PATH': os.path.join(gz_share, 'models') + ':' + os.environ.get('IGN_GAZEBO_RESOURCE_PATH', ''),
           'IGN_GAZEBO_SYSTEM_PLUGIN_PATH': gz_lib + ':' + os.environ.get('IGN_GAZEBO_SYSTEM_PLUGIN_PATH', ''),
           'IGN_IP': '127.0.0.1', 'IGN_PARTITION': os.environ.get('IGN_PARTITION', 'airmouse')}
    things = [SetEnvironmentVariable(k, v) for k, v in env.items()]
    things += [
        ExecuteProcess(cmd=['ign', 'gazebo', '-s', '-r', '--headless-rendering', '--force-version', '6', '-v', '2', world + '.sdf'],
                       name='ignition', output='log', on_exit=EmitEvent(event=Shutdown(reason='Ignition Gazebo stopped'))),
        TimerAction(period=4.0, actions=[
            Node(package='ros_gz_bridge', executable='parameter_bridge', output='log',
                 parameters=[{'config_file': os.path.join(gz_share, 'config', 'bridge.yaml')}]),
            ExecuteProcess(cmd=[os.path.join(gz_lib, 'start_px4.sh'), os.path.join(out, 'px4')], name='px4', output='log',
                           additional_env={'PX4_PARAM_SIM_BAT_DRAIN': a['battery_s']})]),
        Node(package='airmouse_mission', executable='detector', output='screen'),
        Node(package='airmouse_mission', executable='autonomy', output='screen',
             parameters=[{'entry_column': entry, 'max_speed': float(a['max_speed']),
                          'geofence_north': float(a['geofence_north']), 'black_box': os.path.join(out, 'black_box.csv')}]),
        referee]
    if on('rviz'):
        e = {'AIRMOUSE_AUTOSTART': '1' if on('autostart') else '0'}
        if on('record'):
            e['AIRMOUSE_RVIZ_RECORD'] = os.path.join(out, 'rviz_gcs.mp4')
        if a['gcs_display']:
            e['DISPLAY'] = a['gcs_display']
        config = os.path.join(get_package_share_directory('airmouse_gcs'), 'rviz', 'airmouse_gcs.rviz')

        def station():
            return Node(package='rviz2', executable='rviz2', name='rviz_gcs', output='log', additional_env=e,
                        arguments=['-d', config], on_exit=reopen)

        def reopen(event, context):
            """RViz sometimes crashes while starting.  Closing the window (code 0) is respected."""
            if event.returncode != 0 and not context.is_shutdown:
                return [LogInfo(msg='Ground station crashed, starting it again'), station()]

        things.append(station())
    else:
        things.append(Node(package='airmouse_mission', executable='gcs_headless', output='screen',
                           parameters=[{'event': a['event']}]))
    if on('gui'):
        things.append(TimerAction(period=5.0, actions=[ExecuteProcess(cmd=['ign', 'gazebo', '-g', '--force-version', '6'], output='log')]))
    if on('record'):
        things.append(Node(package='airmouse_mission', executable='recorder', output='screen', parameters=[{'out': out}]))
    if on('exit_when_done'):
        things.append(RegisterEventHandler(OnProcessExit(target_action=referee, on_exit=[
            LogInfo(msg=f'Mission over. Results in {out}'), EmitEvent(event=Shutdown(reason='mission finished'))])))
    return things


def generate_launch_description():
    return LaunchDescription([DeclareLaunchArgument(k, default_value=d, description=h) for k, (d, h) in ARGS.items()]
                             + [OpaqueFunction(function=setup)])
