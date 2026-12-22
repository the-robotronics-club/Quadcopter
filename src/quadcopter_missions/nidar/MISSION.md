# MISSION.md — NIDAR AirMouse

## Mission
**Track 1 — Drone Innovation**  
**Autonomous GPS-Denied Indoor Search, Mapping & Survivor Localisation Challenge**

Develop a self-built autonomous indoor drone for a simulated earthquake/structural-collapse response. Starting at a designated entry point, it must explore an unknown covered maze, locate up to six survivors, build and continuously display a 2D map, tag each survivor's grid location, and safely exit through the designated point. The entry and exit are the same point.

**Primary objective:** Deliver a usable, live rescue map with survivor locations in the shortest possible time while maintaining safe autonomous flight and mapping/localisation accuracy.

> This document is a structured working transcription of the supplied mission brief, not an additional rulebook. The supplied brief governs where interpretation is needed.

## Mission success criteria
- Operate autonomously without GPS/GNSS.
- Enter, explore and exit the maze safely.
- Identify corridors, turns, junctions, rooms and obstacles.
- Detect up to **6 survivors** (humans or dummies) using onboard sensing and processing.
- Identify the **grid coordinate or grid box** containing each survivor.
- Generate and continuously update a **2D map during flight**, with survivor markers.
- Show live drone camera feed, estimated drone position, mission status and progress on the designated Mission Planner / Ground Control Station (GCS).
- Transfer all mapping, localisation and mission data to the GCS **during flight**; no post-flight completion or corrections.
- Finish within **30 minutes of flying time**, measured from take-off until exit or mission termination.

## Hard constraints

| Category | Requirement |
| --- | --- |
| Airframe | Commercially available complete/ready-to-fly drone airframes prohibited |
| All-up weight | **≤ 10 kg**, including battery, sensors, communications and payload |
| Propellers | Guards/covers fully protecting propeller operating area |
| Arena footprint | **≤ 15 m × 15 m**, modular uniform grid, covered by net |
| Corridor width | Uniform; minimum **1 m clear width** |
| Vertical clearance | Minimum **8 ft** in corridors and rooms |
| Standard room | **2 m × 2 m** |
| Layout | Exact internal layout may be undisclosed before mission |
| Entry/exit | Same designated point |
| Launch zone | **2 ft × 2 ft**; entire drone must fit before mission start |
| Setup | Maximum **5 minutes** |
| Flight time | Maximum **30 minutes** |
| Network | No external network, internet, public Wi-Fi, GSM/LTE/5G or cloud dependency |
| Operator | Only mission start and safety abort/emergency stop permitted |

## Mission sequence
1. **Setup (≤ 5 min):** At most two team members position and prepare the drone, GCS, communications and associated equipment. Drone remains wholly inside the launch area.
2. **Start:** One operator initiates the autonomous mission from the designated entry.
3. **Explore:** Drone navigates the unknown GPS-denied maze, identifies traversable corridors/rooms and obstacles, and continuously estimates its position.
4. **Map:** Generate and stream an incrementally updated 2D map to the GCS throughout flight.
5. **Search and localise:** Detect survivors onboard, assign each to its grid coordinate/box, and automatically place a marker on the live map.
6. **Exit:** Autonomously proceed to and safely exit via the designated entry/exit point.
7. **Completion:** Map, tags and mission data must already be displayed/transferred before flight ends; no post-flight processing window.

## Ground Control Station display
The designated Mission Planner / GCS must show:
- Live mission status and completion progress.
- Live onboard camera feed throughout the mission.
- Continuously generated and updated 2D explored-area map.
- Identified corridors, rooms or sections, wherever technically feasible.
- Survivor markers and their grid coordinates/boxes.
- Current or estimated drone position.

The displayed map should be usable by rescue personnel to understand the approximate layout and reach the tagged room/section.

## Autonomy and intervention policy
- No manual piloting, path correction, waypoint adjustment, survivor tagging, map drawing or operator-assisted corrections during the mission.
- The sole operator may **start** the mission and trigger **safety abort/emergency stop**.
- No FPV goggles or separate piloting, navigation, monitoring or video-viewing device. Authorised supervision and video viewing occur only on the designated GCS.
- At most **two** team members participate in setup; at most **one** supervises the mission.
- No other team member may assist during setup, launch, execution, mapping, detection, exit, landing, troubleshooting or recovery. Others may observe without assisting.

## Communication and processing
All mission operations must work without external network access. Drone–GCS communications must use the team's local communication link or onboard autonomy system. Survivor detection uses onboard sensing and processing. Map generation, localisation, display and mission-data transfer occur during flight.

## Safety and failsafes
- Fully protected propeller operating area.
- Avoid contact with walls, ceilings, arena panels and obstacles.
- Emergency stop / mission abort available to the operator.
- Failsafes for **low battery**, **loss of command-and-control link**, **geofence breach**, **mission abort**, and **emergency recall**.
- Safe operation in confined indoor spaces is mandatory.

## Engineering workstreams (implementation planning, not additional competition rules)
1. **Airframe and propulsion:** Custom protected frame, launch-footprint and clearance verification, weight/power budget.
2. **State estimation and mapping:** GPS-free pose estimation, obstacle representation, live 2D map and grid alignment.
3. **Autonomous navigation:** Unknown-space exploration, obstacle avoidance, route planning and return-to-exit.
4. **Survivor perception:** Onboard detection, grid-box assignment, duplicate suppression and marker publishing.
5. **GCS and communications:** Local link, live video, map/pose/markers/status integration.
6. **Safety and verification:** Abort and failsafe testing, confined-space trials, end-to-end timed rehearsals.

## Acceptance checklist
- [ ] Self-built airframe; all-up mass ≤ 10 kg; complete propeller guards.
- [ ] Entire aircraft fits within the 2 ft × 2 ft launch zone.
- [ ] Autonomous operation without GPS or external networks.
- [ ] Safe navigation through ≥ 1 m corridors and 8 ft clearance.
- [ ] Live camera, status, pose and incremental 2D map on one designated GCS.
- [ ] Autonomous onboard survivor detection and grid-box tagging (up to 6).
- [ ] No operator intervention beyond start and safety abort.
- [ ] All mission data transferred/displayed before flight ends.
- [ ] Autonomous safe exit through designated entry/exit.
- [ ] Setup ≤ 5 minutes; flight ≤ 30 minutes.
- [ ] Required failsafes and emergency stop implemented and tested.

## Source
*Mission Brief — NIDAR AirMouse*, Track 1 — Drone Innovation, supplied four-page PDF. This file preserves the brief's stated requirements; the engineering workstreams and acceptance checklist are organisational aids.