# Flying the mission in Gazebo Ignition

PX4 SITL flies an X500 through a generated maze in Gazebo Ignition (Fortress)
with no GPS and no compass. RViz is the ground station.

## Run it

```bash
cd src
source /opt/ros/humble/setup.bash
colcon build
source install/setup.bash
ros2 launch quadcopter_bringup x500_px4_gazebo.launch.py model:=/path/to/yolo11s.onnx
```

It needs a PX4 SITL build (`make px4_sitl_default`) in `~/PX4-Autopilot`;
otherwise set `PX4_AUTOPILOT_DIR` or pass `px4_dir:=`. Any YOLO person model
works for `model`.

Wait until RViz shows READY, then click **START**
(with the Interact tool selected).

| Argument | Default | Meaning |
| --- | --- | --- |
| `maze_seed` | `3` | Layout of the generated maze and its survivors |
| `world`, `arena` | generated maze | Your own world and its search area |
| `grid_cell` | `2.0` | Grid box size in metres |
| `gps` | `false` | Let PX4 use simulated GPS and compass |
| `headless` | `false` | No Gazebo window |
| `rviz`, `detector`, `agent` | `true` | Start that component |

`arena` is `[back, front, right, left]` in metres from the start pose, with the
drone facing into the maze. The drone never searches outside it, and leaving it
by more than 1 m triggers a landing.

## RViz ground station

| Button | Effect |
| --- | --- |
| START | Begin; only works in READY |
| RECALL | Fly back to the entry and land |
| ABORT | Land immediately where it is |
| CUT MOTORS | Emergency stop, the drone falls; needs two clicks within 3 s |

The **Health** panel on the right shows the mission figures, a check of every
sensor and node, altitude and speed plots, and an event log. A green dot is
fine, an amber triangle needs attention and a red square has failed. If the
drone goes silent, the panel says so and greys out the old values. The checks
come from `health_monitor` and are also standard ROS `/diagnostics`. They only
inform: they neither block START nor end the mission.

Do not use *2D Goal Pose* during a mission: it redirects the drone, and the
rules forbid it.

## How it fits together

```
Ignition --scan--> lidar_odometry --> external_odometry_bridge --> PX4 EKF2
   ^                                                                  |
   | motors, IMU, baro, range                                  /odom  v
px4_ignition_bridge <--MAVLink--> PX4 <--setpoints-- nav2_px4_bridge <--> SLAM, Nav2
                                                                        ^
camera --> detection_node --> survivor_mapper --> mission_manager ------+
                                                     ^      |
                                            buttons  |      v  status
                                                 mission_display <--> RViz
```

PX4's own Gazebo plugin requires Gazebo Harmonic or newer. `px4_ignition_bridge`
uses PX4's MAVLink simulator port instead, so PX4 itself needs no changes.

## On the real drone

1. Set the parameters in `config/px4_gps_denied.params` in QGroundControl.
2. Publish `/scan`, `/camera/image_raw`, `/depth_camera` and their
   `camera_info` topics, plus static transforms from `base_link` to
   `nav_lidar_link` and `camera_link` (x forward, y left, z up).
3. On the drone run
   `ros2 launch quadcopter_bringup mission.launch.py arena:='[...]'`, and on the
   ground computer `ros2 launch quadcopter_bringup ground_station.launch.py`.

The stack needs a 360-degree 2D lidar and a downward range finder. To use VIO
instead of lidar odometry, start your VIO node and pass
`odometry:=external odometry_topic:=/your/vio/odometry`. Nav2 and SLAM still
need `/scan`.

## Failsafes

| Condition | Action |
| --- | --- |
| Position estimate lost for 1 s, geofence or altitude limit breached | Land |
| Battery below 30 % / 15 % | Return / land |
| 25 min / 29 min of flight | Return / land |
| RViz not connected for 10 s (once it has been) | Return |
| PX4 leaves Offboard (for example a safety pilot takes over) | Stop commanding |
| Onboard computer stops sending setpoints | PX4 lands |

Thresholds are `failsafe.*` parameters of `mission_manager`.
