# Content Audit: NIDAR AirMouse Progress Review 2 (Phase 1)

Team AeroXMD (N2621827), IIT Mandi. Internal document for the team; not for submission.
Prepared 22 Dec 2026 from the repository state on branch `feature/gps-denied-nav2-mission` (HEAD `afbade4` plus 25 uncommitted files).

## 1. Chosen narrative

**"Every software TBD from Review 1 now has an implementation that runs end to end in simulation. Hardware integration is the bottleneck, and validation is the next phase."**

The deck uses Review 1's open items as the yardstick (slide 3), shows how each was closed (slides 4–13), and is explicit that results are simulation-only. It finishes with challenges, status, the dependency chain and gated next steps. Review 1's honesty convention is kept and refined into six maturity levels (slide 2). Nothing is tagged VALIDATED.

## 2. Slide-by-slide summary (18 presented + 1 internal; Phase 2 adds slide 13 "Ground station, live", see section 4)

| # | Slide | Message |
|---|---|---|
| 1 | Title | Team, ID, institute, mission; "from concept to a complete autonomy stack in simulation" |
| 2 | Mission recap + status vocabulary | Brief constraints, six required capabilities, tag definitions, honest headline |
| 3 | Review 1 baseline | Table of Review 1 proposals and TBDs per stage |
| 4 | Progress since Review 1 | TBDs closed, evidence, still-open items |
| 5 | Hardware | Move from the bench F450 to a custom-made frame (screenshot placeholders); new sensor requirements (range finder, RGB-D); footprint finding (X500 0.75 m → compact 0.41 m sim model); remaining work |
| 6 | Architecture | Data-flow diagram; PX4 as single estimator; one setpoint publisher; VIO hook |
| 7 | Software modules | Package / node table with interfaces and status |
| 8 | Localisation | ICP scan-to-map (with equation), EKF2 external-vision fusion parameters, limitations |
| 9 | Perception and mapping | LiDAR pipeline, slam_toolbox map-only decision (6° bend), camera / depth status table |
| 10 | Navigation and exploration | Why explore_lite was replaced; coverage explorer algorithm; Nav2 MPPI; control-lag finding; offline maze study |
| 11 | Survivor detection | Six-step pipeline with parameters; prone-survivor model; Review 1 vs now (cell-confidence rule NOT built) |
| 12 | Mission manager + GCS | State machine; Brief S5 display checklist with status |
| 13 | Safety and failsafes | Implemented thresholds; layering; limitations (no independent abort path) |
| 14 | Integration and testing | Test ladder status; simulation levels; evidence; Review 1 metrics, none measured |
| 15 | Challenges and solutions | Ten rows: problem → root cause → solution → result → limitation |
| 16 | Current status | Subsystem status table; critical dependency chain |
| 17 | Roadmap | Review 1 milestones M0–M9 status; next gates H1–H7; parallel software work |
| 18 | Conclusion | Achieved / not yet / next; requests to the organisers |
| (19) | INTERNAL | Claims to confirm. Hidden by default (press **I**); remove before submission |

Keys: ←/→, PgUp/PgDn, Space, Home/End; **N** toggles speaker notes; **I** toggles the internal slide. The URL hash keeps the slide number.

## 3. Major progress identified since Review 1

1. **GPS-free localisation implemented:** own point-to-line ICP LiDAR scan-to-map odometry → PX4 EKF2 external vision; range-finder height; no GPS or compass (`quadcopter_localization`, `px4_gps_denied.params`).
2. **Navigation stack chosen and integrated:** Nav2 (NavFn A*, MPPI omnidirectional) and the `nav2_px4_bridge` offboard interface. This closes Review 1's "navigation TBD" and "PX4 interface TBD".
3. **Exploration redesigned:** explore_lite replaced by a camera-coverage explorer, so the search does not end before the camera has seen each room.
4. **Survivor localisation closed:** RGB-D depth + TF → map → grid label; duplicate merging; at most 6 survivors.
5. **Custom detector for prone survivors** (`survivor_pose.pt`, torso keypoint), plus enhancement and tracking from the August detection module.
6. **Mission manager and failsafes** with concrete thresholds; PX4-native fallbacks.
7. **Working GCS** in RViz, which replaces the Review 1 mock-up: map, camera feed, survivor markers, buttons, health panel.
8. **Simulation infrastructure:** PX4 ↔ Ignition Fortress bridge, seeded competition-size maze generator, 3D survivor models, sensor noise.
9. **Hardware:** F450-type frame assembled on the bench (photos), now being replaced by a custom-made frame (team update, 22 Dec 2026; screenshots to follow).
10. **29 unit tests** for the core algorithms.

## 4. Evidence used

| Evidence | Used for |
|---|---|
| `presentations/ppt1.tex` (read in full) | Review 1 baseline, metrics, ladder, milestones, organiser questions |
| `git log` (53 commits, 16 Aug – 20 Dec 2026); `git show --stat afbade4`; `git diff --stat` | Scale and timing of the work; uncommitted tuning |
| `src/quadcopter_bringup/X500_SIMULATION.md` | Run instructions, difficulty levels, failsafe table, the three tuning findings (0.6 s lag, 6° bend, clearance rule), X500 width |
| `src/quadcopter_missions/nidar/MISSION.md` | Brief constraints (transcription) |
| `quadcopter_localization/scan_matcher.py`, `lidar_odometry.py`, `external_odometry_bridge.py` | Localisation slide, equation, parameters |
| `quadcopter_bringup/nav2_px4_bridge.py`, `config/nav2_params.yaml`, `config/px4_gps_denied.params`, launch files, `drones.py`, `maze_world.py`, models | Architecture, navigation, PX4 configuration, hardware dimensions, simulation levels |
| `quadcopter_missions/explorer.py`, `mission_manager.py`, `failsafe.py`, `health*.py`, `mission_display.py` | Exploration, state machine, failsafes, GCS |
| `quadcopter_mapping/grid.py`, `survivor_mapper.py`; `survivor_detection/*.py` | Detection and localisation pipeline |
| `config/x500_nav2.rviz` | GCS display contents |
| `src/*/test/*.py` (test names only) | Test counts and coverage |
| `src/maze_solving/README_Maze_Solver.md`, `src/cv-human-detection/README.md`, `src/quadcopter_perception/scripts/README.md`, `src/worlds/*` | Supporting studies (reported as IN DEVELOPMENT) |
| `README.md`, `hardware/`, `electronics/` | Reference hardware (X500 V2, Pixhawk 6C, Jetson, D435i): treated as reference docs, not competition hardware |
| `website/assets/gallery/IMG_20260824_*.jpeg` (viewed) | F450-type frame assembly |
| User-provided video `https://youtu.be/QCpkPOnU6uw` | Full-mission simulation (not viewed by the author of this audit) |
| SITL run on this machine, 22 Dec 2026 (`x500_px4_gazebo.launch.py difficulty:=hard maze_seed:=3 headless:=true`, workspace rebuilt from the working tree at `afbade4` + uncommitted changes; START sent on `/mission/command`) | First, partial run. Its four RViz captures (`ppt2_assets/img/gcs_sitl_*.png`, status log `gcs_sitl_run_status.log`) and its `rv_*.png` crops were used until the complete (third) run replaced them everywhere; kept as a record, not used in the deck. Stopped by the team at 8:16 of flight while still exploring: 89 % searched, 2 of 6 survivors found (H11, F15), both matching the generator's true cells (F15, N14, L11, H15, H11, K5). No failsafe fired; health panel "All systems OK" in all 26 frames captured (~22 s apart). Battery 50 % is PX4 SITL's `SIM_BAT_MIN_PCT` floor, not a measurement. Not a completed mission |
| Third SITL run on this machine, 22 Dec 2026, same command and build as the first run (`headless:=true`; START sent on `/mission/command`, nothing else) | "Ground station, live" slide: five unretouched RViz window captures in `ppt2_assets/img/gcs_full_*.png` (READY, 1:06, 17:08, 22:08 RETURN, 22:43 DONE), status log `gcs_full_run_status.log` (67 frames, ~22 s apart). Crops `rv3_*.png` of the same frames are used on the localisation (1:06), perception (0:23, 1:06, 9:20, 22:43), exploration (22:43), survivors (camera 17:08, map at DONE), mission (buttons 17:08, event log at DONE) and safety (health panel 17:08) slides. Complete mission: TAKEOFF, EXPLORE, RETURN at 21:52 ("search complete, 98 % seen"), LAND at 22:36, DONE (landed and disarmed at the entry) at 22:43. No failsafe fired; "All systems OK" in all 67 frames. Survivor list (health panel): K5 5:46, L11 7:56, H15 9:20, F15 9:50 (first boxed E15, refined within seconds), H11 10:57; a wrong entry I13 (no survivor there) from 17:19; N14 confirmed between 18:55 and 19:16, when I13 dropped out because the list keeps the 6 best-supported sightings (`max_survivors` = 6), not because it was rejected. Final report: K5, F15, H11, H15, L11, N14 = all 6 true cells. Known GCS issue seen in this run: survivor numbers follow sighting order and can shift, so some event-log lines name the wrong box (e.g. "#6 found in H11" at 17:19 was the I13 entry); the panel list and map markers are correct. Battery 50 % in flight is the `SIM_BAT_MIN_PCT` floor; 100 % after landing is the sim resetting it |
| Second SITL run on this machine, 22 Dec 2026, same command with `headless:=false` (Gazebo window open) | Gazebo screenshots via the GUI `/gui/screenshot` service, straight-down camera: `gz_maze_top.png` (whole maze), `gz_survivor_h11_top.png` (survivor_4 at (9.95, 0) = H11), `gz_drone_entry_top.png`, `gz_drone_corridor_top.png` (drone at about 2 min of flight). Stopped at about 2 min. In this run the health panel flagged one warning (onboard computer CPU 70 %, 86 °C) caused by rendering the Gazebo window on the same laptop, so its RViz frames are not used as health evidence. RViz crops on slides 8–14 (`rv_*.png`) are from the first, headless run |
| Team-provided CAD renders `cad_pic1.jpeg`, `cad_pic2.jpeg` (22 Dec 2026), saved as `ppt2_assets/img/custom_frame_1.jpg` / `custom_frame_2.jpg`; team statement that the frame will be manufactured in carbon fibre | Hardware slide: isometric and top CAD views of the custom frame (central plate, four arms, ring propeller guard with three spokes per rotor, legs under each motor mount). Table: custom frame and guards "In development, CAD done"; carbon fibre named on the slide and on the Airframe card (slide 7). Design images, not photos of a built frame; dimensions, guarded footprint against 0.61 m and mass not stated. Range finder and RGB-D camera re-tagged from "Designed" to "Sim-tested, part not chosen" at the team's request |
| Team statements, 22 Dec 2026: curved frame parts will be made in PLA-CF (nylon); the 2D LiDAR (YDLIDAR G2) has been tested on hardware | Hardware table: new row "Curved parts · PLA-CF (nylon)"; LiDAR "Tested on hardware" (was Proposed + BENCH?). Sense card (slide 7) now In development; Integration rung 2 "Started"; Roadmap M1 "sim + hw"; backup sensors label. No recorded LiDAR test result is in the repo |
| Outdoor hardware flight video, team-provided: youtube.com/watch?v=y1GYuHiDs4U (uploaded 21 Nov 2026, 25 s, titled "Real-Time Autonomous Outdoor Drone Exploration & Mapping \| ROS 2 + Explore Lite") | Team statement: Nav2 goals sent to our drone outdoors. Video shows the drone (with propeller guards) flying at night among trees, beside a live RViz 2D map with Nav2 costmaps. Used on slide 6 and to soften "no hardware flight" claims (slides 7, 9, 16, 20). Unconfirmed: which frame, pose source outdoors (GPS or LiDAR), map sensor, Explore Lite or hand-sent goals, safety pilot. Not evidence of indoor or GPS-free flight |
| `~/.ros/log` on this machine (**not in the repo**) | Possible YDLIDAR and explore_lite trials. Listed only for confirmation, not claimed in the deck |

## 5. Claims that require confirmation

1. **Review 1 date** and whether the August modules (survivor detection 23 Aug, floorplan generator, destruction worlds, CV detector, maze solving up to 3 Sep) came before or after it. Review 1 does not mention them, so the deck calls them "not presented in Review 1" rather than "built since".
2. **Custom frame** (replaces the F450, team update 22 Dec 2026): status (CAD only or fabricated?), dimensions, mass, guards, reason for the switch, whether it follows the compact ducted concept, which F450 parts carry over. Screenshots go in `ppt2_assets/img/custom_frame_1.png` and `custom_frame_2.png`. Did the F450 ever fly?
3. **Reference hardware docs** (X500 V2, Pixhawk 6C, Jetson Orin Nano, RealSense D435i, SiK, TX16S): what does the team actually own for AirMouse?
4. **YDLIDAR bench runs** (local logs 23 Oct and 11 Nov 2026): AirMouse G2 tests? What was the outcome? The logs show a QoS reliability mismatch and intermittent "Failed to get scan".
5. **explore_lite trials** (local logs 21 Nov 2026): the evaluation behind the switch to the custom explorer?
6. **Video:** difficulty, seed, drone, survivors tagged correctly, flight time.
7. **Unit tests:** not re-run for this review; run them and record the result before quoting "tests pass".
8. **`survivor_pose.pt`:** training data, size, author, validation method.
9. **Team-notes measurements** (0.6 s / 0.4 m lag; 6° bend; X500 ~0.75 m): how they were measured. They come from `X500_SIMULATION.md`, not from logs.
10. **"PX4 leaves Offboard" behaviour:** the doc says "stop commanding", but `mission_manager` enters LAND and sends `VEHICLE_CMD_NAV_LAND`, which could fight a safety pilot. Confirm the intended behaviour.

## 6. Missing information that would materially improve the presentation

- Screenshots from the video: RViz GCS mid-mission, final map with survivor markers, Gazebo view of the hard maze. Phase 2 should embed them on slides 12 and 14.
- Quantitative simulation results over several seeds: completion time, coverage, survivors found, correct-cell rate, minimum wall clearance.
- Bench photos or logs of any real sensor (LiDAR, camera) on ROS 2.
- Any flight log (even manual) of the F450.
- Mass of the current assembly; the candidate companion computer and camera.
- Team member names / roles (if the format requires them).
- Organiser answers to Review 1's questions (grid pitch, F450 eligibility, scoring weights).

## 7. Incomplete or unvalidated components

- **Not started / PROPOSED:** guards, mass budget, companion-computer selection, link hardware, independent abort path, room / corridor labelling, cell-confidence tagging, VIO / optical flow, behaviour-changing estimator health response (re-localise / slow down).
- **DESIGNED but not built:** range finder and RGB-D camera integration; hardware launch path (`mission.launch.py` on the drone).
- **IN DEVELOPMENT:** airframe (bench), offline maze-solving study, YOLOv8 webcam detector, semantic segmentation experiment.
- **SIM-TESTED only (unvalidated):** everything in the autonomy stack: odometry, fusion, SLAM, exploration, navigation, bridge, detection, localisation, mission manager, failsafes, GCS.
- **No Review 1 metric has been measured.**

## 8. Consistency check

- The deck, this audit and `ppt2_progress_matrix.md` use the same tags and the same status for each component.
- No performance figure appears in the deck except values read from code or configuration (parameters) and the three team-notes simulation findings, which are marked as simulation.
- Nothing in the deck claims competition compliance; the Brief checklist rows are given as implementation status, not as "met".
