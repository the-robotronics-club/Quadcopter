# Progress Matrix: Review 1 → Review 2

Team AeroXMD (N2621827), NIDAR AirMouse. Internal companion to `ppt2.html`.

**Status vocabulary** (same as the deck): PROPOSED → DESIGNED → IN DEVELOPMENT → IMPLEMENTED → SIM-TESTED → VALIDATED.
SIM-TESTED means the component runs inside the end-to-end PX4 SITL + Gazebo Ignition mission. No component is VALIDATED; there is no hardware-flight evidence in the repository.
Review 1 statuses are taken from `presentations/ppt1.tex` (tags BRIEF / PROPOSED / REPO / TBD).

## Hardware

| Component | Status in Review 1 | Current Status | Evidence | Remaining Work |
|---|---|---|---|---|
| Airframe | PROPOSED: F450 frame selected; motors, ESCs, props, guards, battery TBD | IN DEVELOPMENT (CONFIRM): the team is moving from the F450 to a **custom-made frame** (team decision, 22 Dec 2026; screenshots, dimensions and mass to follow). The F450-type frame assembled on the bench (motors, ESCs, propellers, RC) is superseded. Compact 0.41 m ducted airframe exists **only as a simulation model** | `website/assets/gallery/IMG_20260824_*.jpeg` (assembly photos, 24 Aug 2026); `src/quadcopter_bringup/models/compact_nav2/`, `quadcopter_bringup/drones.py` | Finish the custom frame; add its screenshots to slide 5 (`ppt2_assets/img/custom_frame_1.png`, `custom_frame_2.png`); confirm status (CAD or fabricated), which F450 parts carry over, and any organiser constraints on custom frames |
| Propeller guards | PROPOSED, design TBD | PROPOSED: not yet designed for the custom frame; ducts only in the simulated compact model | Photos show no guards; `compact_nav2/model.sdf` duct visuals | Design, fabricate, check LiDAR and camera occlusion |
| Launch footprint (≤ 0.61 m) | TBD; derived check only (~19 mm guard wall for F450 with 10" props) | DESIGNED: X500 found to be ~0.75 m tip-to-tip (sim), so too wide; compact 0.41 m model made | `X500_SIMULATION.md` (Difficulty section) | Measure the guarded custom frame |
| Mass / power / endurance budget | TBD | Not started (compact model mass is a sim parameter) | none | Full budget; endurance test to set battery thresholds |
| Flight controller (PX4) | REPO: Pixhawk 6C + PX4 reference (club docs) | SIM-TESTED: GPS-denied parameter set (no GPS, no mag, EV fusion, range-finder height) applied automatically in SITL | `config/px4_gps_denied.params`; `x500_px4_gazebo.launch.py` | Apply on the real Pixhawk; confirm which FC is on the F450 |
| Companion computer | TBD (reference: Jetson + ROS 2 Humble) | PROPOSED: still not selected for the competition build | `electronics/README.md` (Jetson Orin Nano as reference) | Select; run the full stack onboard; measure CPU / GPU load and detector FPS |
| 2D LiDAR | PROPOSED: YDLIDAR G2 | PROPOSED in repo; the stack needs a 360° 2D LiDAR on `/scan`. Possible bench runs **to be confirmed** | Simulated LiDAR in `models/*/model.sdf`; local (non-repo) `ydlidar_ros2_driver` logs on 23 Oct and 11 Nov 2026 | Confirm bench results; mount; fix QoS (sensor-data QoS); characterise on arena panels |
| Downward range finder | Not specified ("aiding sensors TBD") | DESIGNED: required as the EKF2 height reference | `EKF2_HGT_REF 2`, `EKF2_RNG_*` in params; `range_down` sensor in sim | Select part; mount; set `EKF2_RNG_POS_Z`, `EKF2_MIN_RNG` |
| Camera | PROPOSED: RGB camera, model and mount TBD | DESIGNED: **RGB-D** now required (depth ranges survivors); simulated as an OAK-D Lite model | `x500_nav2.launch.py` bridge topics; `survivor_mapper.py` | Select RGB-D camera; calibrate; publish static TF |
| Local communication link | TBD; selection criteria only | PROPOSED: not selected | none | Select radio; test DDS over it; latency and range through panels |
| Independent abort path | PROPOSED: must not depend on the companion computer | Not implemented: ABORT / CUT MOTORS go through the companion computer | `mission_display.py`, `mission_manager.py` (`kill`) | RC kill switch or a PX4-level GCS command |

## Software

| Component | Status in Review 1 | Current Status | Evidence | Remaining Work |
|---|---|---|---|---|
| PX4 ↔ ROS 2 bridge | REPO: uXRCE-DDS docs + keyboard teleop | SIM-TESTED: used by every mission node; topic versioning handled | `README.md`; `quadcopter_localization/px4_topics.py` | Verify over serial on hardware (TELEM2) |
| Simulation environment | PROPOSED: "Gazebo SITL first" | IMPLEMENTED: PX4 ↔ Ignition Fortress bridge over MAVLink HIL; seeded maze generator (easy / medium / hard = 15 × 15 m, 1 m corridors, nine rooms); 3D survivor dummies; sensor noise; house and garage worlds | `px4_ignition_bridge/`; `quadcopter_bringup/maze_world.py`; `models/survivor_*`; `worlds/` | Headless batch runs for statistics |
| Odometry / localisation | TBD | SIM-TESTED: own point-to-line ICP scan-to-map LiDAR odometry; stops publishing on bad matches | `quadcopter_localization/scan_matcher.py`, `lidar_odometry.py`; `test_scan_matcher.py` | Real-LiDAR test; drift over 30 min; behaviour under tilt |
| State estimation / fusion | Open interface ("odometry ↔ PX4") | SIM-TESTED: LiDAR pose sent to PX4 EKF2 as external vision (FRD, reset counter, covariance); PX4 estimate republished as `/odom` + TF | `external_odometry_bridge.py`; `nav2_px4_bridge.py`; `test_frames.py` | Hardware fusion test; EKF2 tuning |
| Visual / stereo odometry, optical flow | Not proposed (README mentions VIO as a reference only) | PROPOSED: `odometry:=external` input hook only; no VIO or optical-flow node | `mission.launch.py` | Only if LiDAR odometry proves insufficient |
| SLAM / 2D map | PROPOSED: `slam_toolbox` | SIM-TESTED: `slam_toolbox` online async, 5 cm grid; map-only when LiDAR odometry is used (avoids a ~6° bend); loop-closure search ≤ 1 m | `nav2_drone.launch.py`; `config/nav2_params.yaml`; `X500_SIMULATION.md` | Map accuracy vs ground truth |
| Exploration | PROPOSED: `explore_lite` frontier goals | SIM-TESTED: replaced by own camera-coverage explorer | `quadcopter_missions/explorer.py`; `test_explorer.py` (8 tests) | Coverage-vs-time statistics on the hard maze |
| Path planning + avoidance | TBD | SIM-TESTED: Nav2 NavFn A* + MPPI (omnidirectional) + costmaps | `config/nav2_params.yaml` | Hardware tuning; minimum-clearance logging |
| PX4 control interface | TBD | SIM-TESTED: `nav2_px4_bridge` (20 Hz velocity + acceleration feed-forward, altitude hold, command timeout) | `nav2_px4_bridge.py` | Re-measure lag on hardware |
| Offline coverage study | Not in Review 1 | IN DEVELOPMENT: room-graph DFS (40/40 seeds, mean 1.64× optimal); grid-frontier variant has a known bug | `src/maze_solving/README_Maze_Solver.md` | Not integrated in flight code |
| Survivor detection | TBD (README listed YOLOv8 + TensorRT as a direction) | SIM-TESTED: YOLO (`yolo11s.onnx`, or custom `survivor_pose.pt` with a torso keypoint), enhancement, filtering, IoU tracker | `survivor_detection/`; `models/survivor_pose.pt` | Real-people dataset; recall / false-positive metrics; onboard FPS |
| Detection-to-grid transform | TBD (monocular gives bearing only) | SIM-TESTED: depth median + TF at image time → map → entry-frame grid label | `quadcopter_mapping/survivor_mapper.py`, `grid.py`; `test_grid.py` (6 tests) | Correct-cell rate; organisers' grid pitch |
| Duplicate suppression (≤ 6) | PROPOSED | SIM-TESTED: 0.9 m merge, 4-sighting confirmation, torso-weighted, max 6 | `grid.py` `SurvivorList` | Tune on real data |
| Cell-confidence tagging | PROPOSED: tag only when uncertainty fits one cell; else re-observe | **Not implemented** as proposed (a sighting count stands in) | none | Implement the uncertainty-vs-cell check |
| Mission manager | PROPOSED state machine | SIM-TESTED: WAITING → READY → ARMING → TAKEOFF → EXPLORE → RETURN → LAND → DONE | `mission_manager.py` | Hardware run |
| Failsafes (5 required) | PROPOSED, thresholds TBD | SIM-TESTED / unit-tested: pose loss, altitude, geofence, battery, flight time, link loss, recall, abort, E-stop; PX4-native fallbacks | `failsafe.py`; `test_failsafe.py`; `px4_gps_denied.params` | Trigger each on hardware; thresholds from measured endurance |
| Health monitoring | PROPOSED ("estimator health monitor") | SIM-TESTED: per-sensor and per-node diagnostics, health panel. It reports only and does not change behaviour | `health_monitor.py`, `health.py`, `health_panel.py`; `test_health.py` | Review 1 asked for degraded pose to *change behaviour* (slow, hover, re-localise); only "land after 1 s loss" exists |
| GCS | PROPOSED: UI mock-up | SIM-TESTED: RViz with map, scan, path, trail, grid, survivor markers, annotated camera feed, health panel, START / RECALL / ABORT / CUT MOTORS | `config/x500_nav2.rviz`; `mission_display.py`; `ground_station.launch.py` | Room / corridor labels; remove or lock the 2D Goal Pose tool; run over the real link |

## Testing

| Component | Status in Review 1 | Current Status | Evidence | Remaining Work |
|---|---|---|---|---|
| Unit tests | none | 29 functional tests in 8 files, plus lint tests. **Pass status not re-run for this review** | `src/*/test/` | Run and record results |
| End-to-end simulation | PROPOSED (ladder rung 1) | SIM-TESTED: full mission recorded | Video `https://youtu.be/QCpkPOnU6uw` (team-provided) | State the configuration; repeat over seeds; report distributions |
| Bench tests | PROPOSED (rung 2) | Not evidenced in the repository (local LiDAR logs to be confirmed) | — | LiDAR, odometry, link, failsafe triggers |
| Flight tests (rungs 3–6) | PROPOSED | Not started | — | Tethered → single room → partial arena → full arena → rehearsal |
| Review 1 metrics | Defined, targets TBD | None measured, except two simulation diagnostics (0.6 s control lag and 6° map bend, both before their fixes) | `X500_SIMULATION.md` | Measure all seven metric groups |
