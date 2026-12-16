# NIDAR AirMouse: full mission in simulation

Autonomous search of an unknown 15 m x 15 m indoor maze (Problem Statement 2,
rulebook v2.2) in **Ignition Gazebo Fortress** with **PX4 SITL** and an **RViz
ground control station**. The drone takes off from a 2 ft pad, enters through the
designated opening, maps every 1 m grid cell, finds and tags the survivors, flies
back out through the same opening and lands on the pad, without GPS and without
any pilot input.

| Package | Contents |
| --- | --- |
| `airmouse_gazebo` | Arena generator, ducted airframe, PX4 lockstep plugin, survivor models |
| `airmouse_mission` | SLAM, exploration, planning, survivor detection, failsafes, referee, recorder |
| `airmouse_gcs` | RViz mission-control panel and display layout |

## Setup

Ubuntu 22.04, ROS 2 Humble, an NVIDIA GPU (the detector also runs on a CPU, slower).

```bash
sudo apt install ignition-fortress ros-humble-ros-gz ros-humble-vision-msgs ros-humble-mavlink ffmpeg
pip install ultralytics pymavlink scikit-image scipy

git clone --recursive https://github.com/PX4/PX4-Autopilot.git ~/PX4-Autopilot   # or set PX4_AUTOPILOT_DIR
cd ~/PX4-Autopilot && make px4_sitl_default

cd quadcopter/src
source /opt/ros/humble/setup.bash
colcon build --packages-select airmouse_gazebo airmouse_mission airmouse_gcs
source install/setup.bash
```

PX4 is used unmodified; the airframe file is added to a private copy of its
start-up scripts at run time.

## Fly

```bash
ros2 launch airmouse_mission mission.launch.py seed:=1
```

RViz opens with the map, the live camera and the mission-control panel. Wait for
**READY** and press **START MISSION**. The score sheet is printed after landing.

| Operator control | Effect |
| --- | --- |
| START MISSION | Arm, take off and run the whole mission |
| RECALL TO EXIT | Stop searching, fly back along the mapped route, land on the pad |
| STOP / LAND NOW | Abort and land on the spot |
| EMERGENCY STOP | Cut the motors; press twice within 2 s |

| Launch argument | Default | Meaning |
| --- | --- | --- |
| `seed` | 1 | Arena layout, every seed is a different maze |
| `rooms`, `survivors`, `light` | 9, 6, 0.75 | Arena contents and light level |
| `gui` | false | Also open the Ignition Gazebo window |
| `autostart` | false | Press START automatically |
| `rviz` | true | `false` runs without the ground station window |
| `record` | false | Record videos into `out` |
| `gcs_display` | | X display for RViz, e.g. `:77` for a virtual screen |
| `event` | | Headless failsafe test: `recall@60`, `abort@40`, `estop@30`, `linkloss@60` |
| `battery_s`, `geofence_north` | 1080, 15 | Lower them to trigger those failsafes |
| `out` | `~/airmouse_runs/seed_<seed>` | Output folder |

### Record a video

```bash
Xvfb :77 -screen 0 1440x1000x24 +extension GLX &
ros2 launch airmouse_mission mission.launch.py seed:=1 autostart:=true record:=true gcs_display:=:77
ros2 run airmouse_mission compose_video ~/airmouse_runs/seed_1 --speed 4
```

The ground-station recording is a screen grab. On your normal display it would
also capture notifications and overlapping windows, hence the virtual screen.

## How it works

1. **Localisation** (`slam.py`): the 360 degree lidar is matched against the map
   built so far and the known 1 m wall lattice. The pose goes to PX4 as external
   vision; PX4 fuses it with the IMU. GPS and compass are disabled.
2. **Height** (`height.py`): a Kalman filter on the down rangefinder and the raw
   accelerometer. It also estimates the height of whatever is below, so rubble and
   people are not taken for the drone climbing or sinking.
3. **Mapping** (`gridmap.py`): each of the 480 possible wall panels collects hit
   and pass-through evidence and becomes wall, open or unknown. Hits have to be
   spread along the panel, so a person's arm across a grid line is not a wall.
4. **Exploration** (`explorer.py`): flies to the cheapest cell from which
   unfinished cells can be resolved, and turns the camera to unsearched cells on
   the way. A cell is done when its four edges are known and the detector has
   looked at its floor. Somebody only partly in the picture reopens the cell and
   is put in the middle of the picture.
5. **Planning** (`planner.py`): minimum-cost paths that prefer the corridor
   centre, with speed and acceleration limits and feed-forward to PX4 offboard.
6. **Survivors** (`detector_node.py`, `survivors.py`): YOLOv8n-pose finds people
   and their torso, the depth camera gives the position, repeated views are
   merged into one tag per person.
7. **Failsafes** (`autonomy_node.py`): low battery, lost ground-station link,
   northern fence and time limit recall the drone along the mapped route. Leaving
   the arena or losing localisation lands at once.

`referee_node.py` scores the flight from simulator ground truth, which the
autonomy never sees, and writes `result.json`.

## Airframe

The X500 V2 with 10 inch propellers is about 0.61 m wide before any guards, so it
does not fit the 2 ft pad and leaves no margin in 1 m corridors. The simulated
airframe is a 0.41 m wide, 1.6 kg ducted quad (`scripts/build_airframe.py`). The
real vehicle for this mission needs to be of that class.

## Results

One flight on each of ten different mazes, all with the same build, started with
a single START command. The scores come from this package's own referee, which
applies the rulebook's score sheet to simulator ground truth. They are not
official scores.

| Seed | Score | Survivors | Cells correct | Contacts | Time | Distance | Landing offset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 600 / 600 | 6/6 | 225/225 | 0 | 7 min 28 s | 248 m | 1.2 cm |
| 2 | 600 / 600 | 6/6 | 225/225 | 0 | 6 min 38 s | 236 m | 2.2 cm |
| 3 | 600 / 600 | 6/6 | 225/225 | 0 | 7 min 09 s | 248 m | 1.1 cm |
| 4 | 600 / 600 | 6/6 | 225/225 | 0 | 6 min 28 s | 224 m | 2.8 cm |
| 5 | 600 / 600 | 6/6 | 225/225 | 0 | 8 min 00 s | 284 m | 2.3 cm |
| 6 | 600 / 600 | 6/6 | 225/225 | 0 | 6 min 46 s | 255 m | 2.4 cm |
| 7 | 600 / 600 | 6/6 | 225/225 | 0 | 7 min 26 s | 284 m | 1.3 cm |
| 8 | 600 / 600 | 6/6 | 225/225 | 0 | 7 min 22 s | 276 m | 2.4 cm |
| 9 | 600 / 600 | 6/6 | 225/225 | 0 | 6 min 59 s | 245 m | 2.8 cm |
| 10 | 600 / 600 | 6/6 | 225/225 | 0 | 5 min 53 s | 187 m | 1.9 cm |

Largest height error on any of them 5.2 cm, horizontal localisation RMSE
1.6 to 2.0 cm, smallest distance from the drone's centre to a wall 0.31 m (the
drone is 0.41 m wide).

Failsafes and operator commands:

| Trigger | Setting | Outcome |
| --- | --- | --- |
| RECALL button in RViz | seed 4, START and RECALL clicked in the panel | Flew back out and landed on the pad |
| Recall command | seed 1, at 60 s | Flew back out and landed on the pad |
| Ground-station link lost | seed 1, at 60 s | Flew back out and landed on the pad |
| Low battery | seed 1, 160 s battery | Flew back out and landed on the pad, 3 survivors tagged |
| Northern fence | seed 1, fence at 8 m | Flew back out and landed on the pad |
| STOP / LAND NOW | seed 1, at 40 s | Landed on the spot, no contact |
| Emergency stop | seed 1, at 30 s | Motors cut, dropped to the floor as intended |

### Videos

| Video | Contents |
| --- | --- |
| [mission_seed1.mp4](../../media/airmouse/mission_seed1.mp4) | Full mission, seed 1, 4x speed |
| [mission_seed3.mp4](../../media/airmouse/mission_seed3.mp4) | Full mission, seed 3, 4x speed |
| [recall_demo.mp4](../../media/airmouse/recall_demo.mp4) | Started and recalled from the RViz panel, 2x speed |

### Limits

- Everything here was validated in simulation only.
- The height filter needs raw accelerometer data at about 100 Hz (`HIGHRES_IMU`).
- RViz occasionally crashes while starting, also without this panel. The launch
  file reopens it. The panel also sends the ground-station heartbeat, so if RViz
  closes during a flight and is not back within 4 s, the drone returns to the pad.

## Tests

```bash
cd airmouse_mission
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q test     # no simulator needed
```

The variable avoids a clash between the Humble `launch_testing` plugin and newer
pytest versions.

Two faster-than-real-time tools cover many more arenas than can be flown:

```bash
python3 training/offline_trials.py --seeds 1-30    # mapping and exploration
python3 training/height_trials.py --seeds 1-50     # height over rubble and people
```

## Retrain the detector

```bash
python3 training/make_dataset.py --help
python3 training/train_detector.py --help
```

Images are rendered in arenas with seeds 9000 and up, which are never flown.
The weights know these survivor models only. Real footage is needed before the
detector can be trusted on the real vehicle.
