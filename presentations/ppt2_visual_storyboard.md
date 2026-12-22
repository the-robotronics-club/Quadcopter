# Visual Storyboard: NIDAR AirMouse Progress Review 2 (Phase 2A)

Team AeroXMD (N2621827). This plan covers the visual design and motion of `ppt2.html`; Phase 1's content stays as it is.
Design authority: `~/Downloads/HP03_team1960_presentation (1).html` (the "reference"). I read its source: 1.6 MB of markup, CSS and JS once the 96 embedded images and fonts are stripped. I also screenshotted 8 of its slides.
Phase 1 is backed up as `presentations/ppt2_phase1_content.html`.

---

## Part A: What the reference actually does

### A1. Design tokens (copied from its `css/base.css`)

| Token | Value | Role in reference | Role in AeroXMD deck |
|---|---|---|---|
| `--paper` | `#f6f7f2` | stage surface | same |
| `--paper-2` | `#eef1e8` | secondary surface | same |
| `--white` | `#ffffff` | cards, panels | same |
| `--ink` | `#111912` | primary text | same |
| `--ink-2` | `#364038` | body text | same |
| `--ink-3` | `#6b746c` | muted / labels | same |
| `--ink-4` | `#a3aaa2` | faint, separators in counters | same |
| `--line` | `#dde2d6` | hairlines, progress track | same |
| `--line-2` | `#c9d0c3` | stronger borders, idle dots | same |
| `--green` | `#3a8a17` | brand / active / correct | **implemented, working, active data path** |
| `--green-deep` | `#215c0b` | emphasis | headline numbers, "done" nodes |
| `--green-ink` | `#2b6d12` | green text | eyebrows, green labels |
| `--lime` | `#86cf3f` | highlight, current step | current focus, scan rays, live packets |
| `--lime-soft` | `#c4e59c` | tinted borders | SIM-TESTED fills |
| `--tint` / `--tint-2` | `#edf5e3` / `#e2efd2` | green washes | panels for implemented work |
| `--orange` | `#e2622a` | thermal / wrong / declined | **challenge, gap, not done, failsafe** |
| `--orange-soft` / `--orange-tint` | `#f5b089` / `#fcede4` | warn surfaces | challenge cards, TBD fills |
| `--blue` | `#3b78c9` | only where the source data used it | depth / camera-frame axis only |
| `--plum` | `#4a1f2c` | rare | not used |
| `--stage-bg` | `#0c120d` | letterbox around the stage | same |
| `--ease` | `cubic-bezier(.22,.9,.24,1)` | all reveals | same |
| `--ease-io` | `cubic-bezier(.65,0,.35,1)` | stroke draws | same |
| camera ease | `cubic-bezier(.65,0,.25,1)`, 1.25 s | zoom | same |

Colour use in the reference is very lopsided: `#3a8a17` appears about 2,300 times, `#86cf3f` about 1,700, `#e2622a` about 210 and `#3b78c9` 23. The AeroXMD deck keeps that ratio: green carries the structure, orange is rare and always means something, and blue is limited to the depth axis.

**Status tags mapped to colour** (this replaces Phase 1's monochrome tags):

| Status | Treatment |
|---|---|
| VALIDATED | solid `--green-deep` pill, white text (not used anywhere: nothing is validated) |
| SIM-TESTED | `--tint` fill, `--lime-soft` border, `--green-deep` text |
| IMPLEMENTED | white fill, `--green` border |
| IN DEVELOPMENT | white fill, dashed `--green` border |
| DESIGNED | white fill, `--line-2` border, `--ink-2` text |
| PROPOSED | `--paper-2` fill, dashed `--line-2` border, `--ink-3` text |
| CONFIRM (team must check) | `--orange-tint` fill, dashed `--orange` border |

### A2. Typography

| Role | Reference rule | Kept |
|---|---|---|
| Slide title `.title` | Bricolage Grotesque 700, 76 px / 1.04, tracking −0.018em, `opsz` 48 | yes |
| Cover title | Bricolage 800, 84 px, `opsz` 60 | yes (AirMouse at about 150 px) |
| Closing | Bricolage 800, 104–190 px | yes |
| Eyebrow | JetBrains Mono 600, 17 px, tracking 0.22em, uppercase, green-ink, 28 × 2 px lime dash before it | yes |
| Lede | Instrument Sans 400, 34 px / 1.3, ink-2 | yes |
| Body | Instrument Sans 400, 22 px / 1.42 | yes |
| Small | Instrument Sans 18 px, ink-3 | yes |
| Label | JetBrains Mono 600, 15 px, tracking 0.16em, uppercase | yes |
| Numbers | JetBrains Mono, tabular | yes, for every metric and parameter |
| Takeaway caption | Bricolage 500, 37 px, with a 12 px lime square bullet | yes, one per build step |
| SVG text | Instrument Sans 21 / 16.5 / 14.5 px; mono for micro-labels | yes |

The reference embeds the three fonts as woff2 data URIs. All three are SIL OFL fonts. I will extract the same woff2 files into `ppt2_assets/fonts/`, so the deck works offline at the venue with no Google Fonts request.

### A3. Surfaces and furniture
- **Backdrop** shared behind all slides: a 32 px dot grain at 5.5 % ink, masked at top and bottom; faint generated topographic contours in green; lime and green triangular "shards" in the top-left and bottom-right corners. Hidden on the cover and on "bare" slides.
- **Cards** use 14 px radius, a 1 px `--line` border and a long, very soft shadow. Variants are `.tint`, `.hi` (2 px green) and `.warn` (2 px orange). The reference uses cards sparingly; most slides are full-width SVG figures.
- **Pills** are mono, fully rounded, with `g`, `o` and `dark` variants. **Badges** are 38 px black circles with mono numerals, used for numbered stages.
- **Diagram conventions**: panels are `rgba(243,244,240,.92)` with a `#d3d6cf` 1.5 px stroke and 20 px radius. Connectors are 2.2–2.6 px: neutral `#555`, green for the main data path, orange for counterpoints and failure paths. Dashed 7/5 strokes mark offline or optional paths. Arrowheads are small filled triangles. Isometric 3-face blocks in green or orange stand for data tensors.

### A4. Presentation chrome (inside the stage)
- Bottom left: counter `07 / 18` in mono.
- Next to it: build dots, one per step, green when done.
- Centre: a 2 px progress bar with a green → lime fill that eases on every step.
- Bottom right: the section name in mono uppercase with 0.2em tracking.
- Top right: the ideaForge logo. **This will not be carried over.** It is another organisation's brand and has nothing to do with AeroXMD. Its slot gets a typeset `AeroXMD · N2621827` wordmark instead; I won't draw a new logo.
- A hover-revealed control bar outside the stage: ← / pos / → / Overview / Fullscreen / ?. Plus a help overlay, an overview grid of live slide clones, and a toast for mode changes.

### A5. Engine (`js/deck.js`, about 700 lines, no libraries)
- **Fixed 1920 × 1080 stage**, scaled with `translate + scale` to fit the window and letterboxed on `--stage-bg`.
- **Builds are declarative.** `data-step="k"` on any element, and every `.rv`, `.draw`, `.bar-fill`, `.col-fill` and `.count` inherits *k* from its nearest `[data-step]`. `apply(slide, k)` makes every element's state a pure function of *k*: it adds `.in` when `need ≤ k` and removes it otherwise. **That is why reverse navigation restores the exact earlier state, and why rapid key presses cannot corrupt it.** I will keep this mechanism unchanged.
- **Reveal variants**: `rv` (rise 26 px), `fade`, `left`, `right`, `up-lg`, `scale`, `blur`, `wipe`, `wipe-down` and `drop`. They are staggered with `--i` (85 ms each) and `--d` (an explicit delay).
- **SVG draw**: paths with `pathLength="1"` animate `stroke-dashoffset` from 1 to 0 over 1.3 s `--ease-io`. `.dash-flow` gives a looping dashed flow.
- **Takeaways**: one caption line per build (`data-only="k"`), stacked in one grid cell so captions replace each other in place.
- **Camera**: `data-cam=".a | .b | all"` lists zoom stops after the last build, or `k: .sel` for a specific build. The engine works out the box around the targets and sets a `translate/scale` on a `.cam` wrapper (capped at 1.9×, or `@z`). A green corner-bracket viewfinder (`.cam-spot`) frames the region, and everything else is veiled to paper. Siblings that would show half-cut get `.cam-off`. `data-cam-pin` keeps one element on screen, shrunk, as an "overview" while the camera is zoomed. **Z** toggles the zoom tour.
- **Slide transition**: going forward, a canvas-painted farmland map appears. Both slides shrink onto "pads" on that map, a top-view drone SVG flies from the old pad to the new one with banking, a HUD names the next slide, a lime ring pings on landing, and the view dives into the new slide (1.4 s). Going backward, or in reduced motion, it uses a plain slide-and-fade (`translateX ±70px`).
- **Other features**: `?static` shows every slide at its final build with no motion, for QA and PDF. `#n.k` deep-links to a slide and build. You can type a number and press Enter to jump. Click on the left quarter goes back and anywhere else advances. Touch swipe is supported. Under `prefers-reduced-motion`, durations drop to near zero and the flight is skipped.
- **Count-up numbers**: `.count[data-to][data-dec]`, with ease-out-quart over 1.4 s.

### A6. Implementation decisions for AeroXMD (and where I deliberately differ from your brief)

1. **Same engine architecture, ported and extended, with no GSAP.** The reference gets all of its motion from CSS transitions driven by one build index, plus one requestAnimationFrame flight. GSAP would add a dependency without giving us anything we need, and timeline objects are harder to make exactly reversible than state = f(k). I'll add GSAP only if a later slide genuinely needs it.
2. **Classic deferred scripts, not ES modules.** Chrome refuses `<script type="module">` from `file://`, so a module-based deck could not be opened by double-clicking at the venue. The code will still be split into files with one namespace object (`window.AX`), which keeps the modular structure.
3. **View Transitions API: not used.** The flyover gives continuity between slides, and same-slide morphing is done more reliably by keeping persistent SVG elements on one slide across builds (details below).
4. **New engine features beyond the reference:**
   - **N** for speaker notes: a presenter panel outside the stage.
   - **I** for the internal slide.
   - **Persistent figures**: a slide can declare `data-carry="#id"`. The engine then cross-fades a shared SVG layer while the flight lands, so the architecture slide's diagram can reappear in the same place as the status-map skeleton.
   - A pause on looping SVG animations on inactive slides (`.slide:not(.active) * { animation-play-state: paused }`).
   - A reduced-motion path that also stops the dash-flow packets.

---

## Part B: AeroXMD visual language

### B1. Reusable SVG components (`ppt2_assets/js/components/`)

| Component | What it draws | Used on |
|---|---|---|
| `uav(size, opts)` | Top-view quad in the reference drone style (ink arms, lime rotor rings, spinning props, nav lights). Options: guard ducts, LiDAR puck, camera nose | 1, 2, 5, 8, 10, 18, flight |
| `maze(seed)` | Top-view maze **produced by our own `maze_world.py`**: walls, rooms, entry, survivor positions from `nidar_maze.json` / regenerated SVG. Marked "generated test maze, seed n", never presented as the arena | 2, 9, 10, 11, flight map |
| `lidarScan(origin, walls)` | Fan of 2D rays ray-cast against the maze walls; each ray draws with `.draw`; hit points become lime dots | 8, 9 |
| `frustum(pose, fov, near, far)` | Camera field-of-view wedge (1.0 rad, 0.6–3 m) | 10, 11 |
| `depthRay` | Pixel ray from the camera to a survivor point, with a depth tick (the colour + depth pair) | 11 |
| `occGrid(cells)` | 5 cm-style occupancy cells that fill in over steps (unknown = paper, free = tint, occupied = ink) | 9, 10 |
| `frame(axes)` | 2D/3D coordinate triads, FLU green and FRD orange, with a rotation animation for the FLU→FRD conversion | 8 |
| `topicLink(a, b)` | ROS 2 topic edge: a 2.4 px stroke, a mono topic label pill, and optional moving packet dots (`offset-path`, paused when inactive) | 6, 7 |
| `node(name, status)` | ROS node box with status border and package label | 6, 7, 16 |
| `statusTag(level)` | The pill set from A1 | everywhere |
| `stateMachine` | Rounded state boxes plus arrows; the active state glows lime | 12 |
| `ladder` / `gates` | Test ladder and roadmap gate nodes in the reference `tracker` style (dot, line, label) | 14, 17 |

**Real images available in the repo:** 12 F450 assembly photos (`website/assets/gallery/`), which go on slide 5, and the survivor dummy texture `survivor.png`, which can be used on slide 11, labelled as a simulation model. **There are no RViz or Gazebo screenshots in the repository.** See question Q1 at the end.

**Accuracy rules for illustrations:** schematic figures carry an `ILLUSTRATION` micro-label. No detection box is drawn on any real photo. Maze geometry comes from our own generator, not a mock-up. Numbers on slides are only those already in Phase 1.

### B2. The slide transition, adapted: flying the maze
The reference flies over farmland because its project is aerial geo-localisation. AeroXMD's world is a covered indoor maze, so:
- **Map**: a canvas-painted **top view of a large maze** in plan style, made of walls in `--ink-2` at 70 % on `--paper-2`, a faint 1 m grid, and rooms tinted `--tint`. It is generated with the same carving algorithm as `maze_world.py`, seeded once.
- **Pads**: each slide sits in a "room" of the maze. Pad labels take the reference's style but read like grid boxes (`B3 · Perception and mapping`).
- **Drone**: the reference drone silhouette, plus a **rotating 360° LiDAR sweep** (lime, low opacity) around it while it cruises.
- **Route**: drawn as a dotted trail that follows corridors (an L-shaped Manhattan path between rooms instead of a straight line), so it reads as navigation rather than flight over open ground.
- **Landing**: the lime ring ping, styled as a scan return.
- **Backward navigation, appendix and reduced motion**: plain slide-and-fade, as in the reference.

### B3. Motion principles
1. Every animation corresponds to something the system does: rays draw because the LiDAR scans, packets move because topics publish, cells fill because the map grows, and the path draws because the planner plans.
2. One idea per click. Each build has one takeaway caption, and a slide has at most 6 builds before any zoom tour.
3. Text reveals once and does not loop. Only system-activity loops (packets, scan sweep, rotors) run, and only on the active slide.
4. Orange arrives last on a slide, as the counterpoint: the gap or the limitation.
5. Reverse equals rebuild. State is a pure function of the build index; nothing depends on animation end events.

---

## Part C: Slide-by-slide storyboard

Each slide uses the shared backdrop and chrome unless it is marked *bare*. "→" means a click (build step). The section label shown in the chrome is in brackets.

### 01 · Title [cover, bare chrome]
- **Layout**: split. On the left (about 1000 px), a large plan-view maze from our generator drawn in fine ink lines on paper, cropped off the edge, with the UAV component hovering at the entry. The title block sits on the right, as in the reference's cover composition.
- **Type**: eyebrow `NIDAR 2026–27 · PROGRESS REVIEW 2`; **AirMouse** in Bricolage 800 at about 150 px; subtitle in a 54 px green display style ("Autonomous GPS-denied indoor search, mapping and survivor localisation"); meta pills `TEAM AeroXMD` / `ID N2621827` / `IIT MANDI`, styled like `.cv-meta`.
- **On entry (no click)**: walls draw in a staggered sweep (about 1.2 s); the drone fades in with props spinning and a slow hover; its LiDAR sweep starts; the title rises; pills fade in; the line "From concept to a complete autonomy stack in simulation" appears with a lime bar.
- **Transition out**: the first maze flight. The cover's maze becomes the map the drone takes off over.

### 02 · Mission and how to read this deck [Mission]
- **Layout**: on the left, a large SVG of the mission scene, a 15 × 15 m generated maze with dimension call-outs. On the right, a vertical "six capabilities" list that becomes the status legend.
- **Builds**
  - **0**: maze outline, with constraint call-outs drawing on as dimension lines: `15 × 15 m`, `≥ 1 m corridor`, `2 × 2 m rooms`, `8 ft clearance`.
  - **→1**: an entry/exit marker and the 2 ft × 2 ft launch square; the drone appears. Chips show `≤ 30 min`, `≤ 10 kg`, `0 GPS · 0 external network`, and START / ABORT as the only operator inputs.
  - **→2**: six survivor "?" markers fade in, one per room.
  - **→3**: the right column lists the six required capabilities, each with a numbered badge.
  - **→4**: the status ladder PROPOSED → VALIDATED as a horizontal tracker. The final node, VALIDATED, stays hollow, and the orange caption appears: "Honest headline: nothing is VALIDATED yet."
- **Colour**: maze in ink, call-outs in green-ink, survivors in orange "?" circles (unknown).

### 03 · Review 1 baseline [Review 1]
- **Layout**: Review 1's own "one loop" figure redrawn in the new style as five stage blocks, SENSE → ESTIMATE → MAP → DECIDE → ACT, with a survivor branch underneath. Each block shows Review 1's selection, and TBD items are orange dashed outlines.
- **Builds**
  - **0**: the five blocks rise; connecting arrows draw.
  - **→1**: Review 1 selections fade into each block (YDLIDAR G2, slam_toolbox, explore_lite, F450 …).
  - **→2**: the TBDs light up in orange: odometry source, navigation stack, PX4 interface, detector, detection-to-grid, GCS and link.
  - **→3**: an evidence strip below: "M0 baseline: PX4 ↔ ROS 2 docs, teleop, SITL; empty evidence slots".
- **Carry**: this loop figure is the `data-carry` element that slide 04 starts from.

### 04 · Progress since Review 1 [Progress]
- **Layout**: the same five-block loop as slide 03, persisting in place, plus a right-hand evidence column.
- **Builds**
  - **0**: the slide 03 figure, with its orange TBD outlines.
  - **→1 to →5**: one stage per click. Its orange TBD outline morphs into a green SIM-TESTED pill, and the replacing implementation appears beneath it (e.g. ESTIMATE: "LiDAR ICP → EKF2 external vision"). Each click has its own caption line.
  - **→6**: the evidence column: commit `afbade4`, ~4,500 lines (count-up), 6 packages, 29 unit tests (count-up), the video link, and the F450 photos. The "Still open" list follows in orange.
- **Final caption**: "Planning → implementation is complete for software. Implementation → validation is next."

### 05 · Hardware development [Hardware]
> **Update (22 Dec 2026):** the team is moving from the F450 to a custom-made frame. The left image becomes the custom-frame screenshots (placeholders until supplied: `img/custom_frame_1.png`, `custom_frame_2.png`); the F450 photo, if used, is captioned as the superseded bench airframe; the build →4 caption becomes "The custom frame's guarded footprint is still to be measured."
- **Layout**: on the left, a real assembly photo (`IMG_20260824_215505`, the clearest frame view) in a rounded frame with mono caption `F450 bench assembly · 24 Aug 2026`. In the centre, a top-view hardware block diagram: FC, companion computer, LiDAR, range finder, RGB-D camera, link and guards, each node carrying its status pill. On the right, the footprint finding.
- **Builds**
  - **0**: photo plus caption.
  - **→1**: the hardware diagram. Nodes appear around the airframe silhouette, wired with neutral lines; status pills sit on each one, and most are PROPOSED or DESIGNED.
  - **→2**: "New requirements": the range finder and RGB-D nodes pulse once with a lime outline, labelled "added since Review 1".
  - **→3**: footprint figure. Three outlines are drawn to scale inside a 1 m corridor: X500 ~0.75 m (orange, ~0.1 m margin each side), F450 envelope (dashed, Review 1's derived check) and compact 0.41 m (green, labelled SIM model). Corridor walls are drawn, and the margins count up.
  - **→4**: remaining-work checklist, with an orange caption: "The airframe choice is open."
- **Zoom tour**: `.hw-diagram | .hw-footprint | all`.

### 06 · Architecture [Architecture] ★ hero slide
- **Layout**: a full-stage SVG with four vertical zones: SENSING · COMPANION COMPUTER (ROS 2 Humble) · PX4 · GROUND STATION. The node graph matches Phase 1's diagram one for one, with no new nodes. Below it are the takeaway captions.
- **Builds**
  - **0**: zone frames and labels draw.
  - **→1**: sensors appear (LiDAR, range finder, RGB camera, depth).
  - **→2**: the localisation chain: `lidar_odometry` → `external_odometry_bridge` → EKF2. Topic edges draw, and green packets start moving along `/scan → /lidar/odometry → /fmu/in/vehicle_visual_odometry`.
  - **→3**: the mapping/navigation chain: `slam_toolbox` → Nav2 → `/cmd_vel` → `nav2_px4_bridge` → offboard setpoints, plus the `/odom`, TF return edge from PX4.
  - **→4**: the perception chain: `detection_node` → `survivor_mapper` → `mission_manager`, plus `health_monitor`.
  - **→5**: the local link (orange dashed: "hardware TBD") and the ground station: RViz, health panel, buttons.
- **Zoom tour**, after the builds, with an overview mini-map pinned in the corner:
  1. **Onboard sensing + localisation**: zoom on SENSING plus the odometry chain. Caption: "PX4 stays the single state estimator."
  2. **PX4 boundary**: setpoint and command edges. Caption: "One setpoint publisher; only mission_manager arms."
  3. **Ground station**: RViz and the buttons. Caption: "The GCS displays and sends START / RECALL / ABORT / CUT MOTORS."
  4. **all**: pull back.

  **Accuracy note on your brief:** your example zoomed into "laptop-side processing … mapping and navigation". In AeroXMD, SLAM, Nav2 and detection all run **onboard** (`mission.launch.py`); the ground computer only runs RViz and the health panel (`ground_station.launch.py`). The zoom stops above follow the real split. I won't imply that mapping runs on a laptop.
- **Carry**: the zone skeleton persists into slide 07 and later reappears as the background of slide 16.

### 07 · Software modules [Software]
- **Layout**: the slide 06 skeleton dims to 15 %. In front of it, the module table becomes a grid of **node cards** grouped by package, one row per Phase 1 table row. Each card shows the name, its role, an in → out topic mini-graph and a status pill.
- **Builds**
  - **0**: localisation and PX4 bridge cards.
  - **→1**: SLAM / Nav2, detection and survivor mapper cards.
  - **→2**: mission manager and health / GCS cards.
  - **→3**: simulation-tooling cards (`px4_ignition_bridge`, maze generator), shown with IMPLEMENTED pills.
  - **→4**: exploratory studies in dashed IN DEVELOPMENT cards, with an orange micro-label "not in the mission launch".
  - **→5**: a bottom band: "Core algorithms have no ROS dependencies → unit-tested in isolation; nodes are thin wrappers."

### 08 · Localisation and state estimation [Localisation]
- **Layout**: on the left, an animated scan-to-map ICP figure. In the centre, the cost function in large mono/serif. On the right, the EKF2 fusion parameter table and the limitations.
- **Builds**
  - **0**: an accumulated point map of grey dots from a corridor corner, with the drone.
  - **→1**: a new scan in orange, offset and rotated. Its point-to-line residuals appear as short orange ticks along the wall normals.
  - **→2**: ICP iterations. The scan slides and rotates onto the map in about 4 eased hops, which shows what 20 Gauss-Newton iterations do; residual ticks shrink and the scan turns green. The equation reveals term by term: residual, weight `w = 1/max(1,|r|/0.03)`, then the prior term.
  - **→3**: the rejection branch: a mismatched scan with fewer than 50 % inliers turns orange, and an orange "publish nothing → PX4 failsafe lands" path draws.
  - **→4**: FLU → FRD frame triads rotate (green to orange axes), and the `VehicleOdometry` packet travels into an "EKF2" block. The parameter rows (`EKF2_GPS_CTRL 0`, `EKF2_MAG_TYPE 5`, `EKF2_EV_CTRL 9`, `EKF2_HGT_REF 2`, `COM_ARM_WO_GPS 2`) wipe in.
  - **→5**: result and limitations. SIM-TESTED pill; orange items: "drift over 30 min not measured; tilt not characterised; VIO / optical flow: hook only".
- **Zoom tour**: `.loc-icp | .loc-ekf | all`.

### 09 · Perception and mapping [Perception]
- **Layout**: a hero figure across about 60 % of the width: the generated maze corridor with the drone. On the right, the camera / depth status table, shown as a column of status pills.
- **Builds**
  - **0**: the drone in a corridor; walls in faint ink.
  - **→1**: a 720-ray LiDAR fan, drawn as about 90 representative rays, with hit points as lime dots. Label `10 Hz · 0.10–12 m · σ 12 mm (noise on)`.
  - **→2**: the occupancy grid fills in behind the hits: free cells tint, occupied cells darken, unknown stays paper. Label `slam_toolbox · 5 cm`.
  - **→3**: an orange challenge card. Beside it, a mini figure of the map **bent ~6°** with orange dashed walls, which then snaps straight with green walls. Caption gives the root cause (double correction) and the fix (SLAM draws only; loop search ≤ 1 m).
  - **→4**: the camera frustum plus a depth ray (blue axis), labelled RGB-D (OAK-D Lite model, simulated).
  - **→5**: the depth / stereo status column, then orange "not yet done" items.

### 10 · Navigation and exploration [Navigation] ★ animated
- **Layout**: a large maze map on the left, about 1100 px wide, from our generator with seed 3 and rooms. On the right, the six-step algorithm as a numbered list in `tracker` style that lights up in sync.
- **Builds**
  - **0**: the maze with explored LiDAR free space shaded. A dotted "LiDAR frontier done" boundary appears **before** the camera has seen two rooms, and an orange caption explains it: "explore_lite would stop here."
  - **→1**: camera-seen cells (green) accumulate along the flown path; the frustum sweeps. The "6 frames to count as seen" rule shows as a small counter on one cell.
  - **→2**: the reachability field: a clearance-aware distance flood fills outward from the drone as a lime gradient. Label: distance transform + Dijkstra.
  - **→3**: target clusters appear as orange hatched blobs; candidate viewpoints show as dots; the best one gets a ring. Score shown as `travel + clearance penalty − √area`.
  - **→4**: the Nav2 path draws from the drone to the viewpoint. The drone flies it, with a small MPPI rollout fan of faint lime trajectories ahead of it. Panel: `MPPI · omnidirectional · 0.9 / 0.5 m/s · 1.5 rad/s`.
  - **→5**: control lag. A two-line mini plot, command vs. response: orange "velocity only: 0.6 s / 0.4 m behind" and green "+ acceleration feed-forward" (shown schematically as before / after; the deck gives no new numbers).
  - **→6**: the final state: all rooms covered, then RETURN to entry. The status box notes "Coverage-vs-time statistics not yet reported." The offline maze-study chip shows `40/40 seeds · 1.64× mean · 7.29× worst · IN DEVELOPMENT`.
- **Note**: the animated flight on this slide is an **illustration of the algorithm on a generated maze**, micro-labelled as such. It is not a replay of logged data.

### 11 · Survivor detection and localisation [Survivors]
- **Layout**: a horizontal six-stage pipeline in the reference's "From frame to fix" style: numbered panels with an image-first top and text below. Underneath, a split row: the two challenges on the left in orange, and "Review 1 vs now" on the right.
- **Builds**
  - **0**: stages 1–2. A schematic camera frame with a stylised dummy silhouette taken from the simulation survivor texture (`survivor.png`, labelled "simulation dummy"); box and torso point drawn as an *illustration*. Model chips: `yolo11s.onnx 0.25 @480` and `survivor_pose.pt 0.45 @640`. Tracker rule `3 hits / 5 frames`.
  - **→1**: stage 3, range. The box centre carries across into a depth patch (blue); a median depth tick appears; `sync ≤ 0.1 s · ≤ 5 m · +0.1 m`.
  - **→2**: stage 4, place. A back-projection ray from camera_link draws to a point on the top-view maze. The formula `p_map = R·[d, −(u−cx)d/fx, −(v−cy)d/fy]ᵀ + t` reveals.
  - **→3**: stages 5–6, merge and label. Several sighting dots in a 0.9 m circle collapse into one marker; the counter reaches `4 sightings → confirmed`; the grid overlay appears and the marker gets the label `#1 B3`.
  - **→4**: the challenges in orange (prone survivors; enhancement false positives), with the orange risk line "trained on the dummies it is tested on".
  - **→5**: Review 1 vs now. The cell-confidence rule is shown as an orange **"not implemented as proposed"** card containing Review 1's straddling-disc mini figure; metrics are listed as "not yet measured".

### 12 · Mission management and GCS [Mission & GCS]
- **Layout**: on the left, a state-machine SVG of eight states as a serpentine track with the failsafe exits below. On the right, a schematic of the RViz GCS layout (panel outlines only, labelled "layout schematic, not a screenshot") with the Brief S5 checklist mapped onto it.
- **Builds**
  - **0**: WAITING → READY, with the readiness conditions as small chips (PX4 telemetry, pose, map, Nav2, preflight).
  - **→1**: START press (a button pulse) → ARMING → TAKEOFF 1.2 m → EXPLORE. A lime token moves along the track.
  - **→2**: EXPLORE → RETURN (search complete, within 0.35 m) → LAND → DONE. The orange failsafe edges and CUT MOTORS (two clicks within 3 s) draw. The finding chip reads "Hold needs GPS → select Offboard first".
  - **→3**: the GCS schematic. Its regions light up one by one against the S5 checklist; "corridors / rooms identified" stays orange (PROPOSED).
  - **→4**: open items in orange: the link hardware and locking the 2D Goal Pose tool.
- If you provide or allow real RViz frames (Q1), the schematic is replaced by a real screenshot with callouts.

### 13 · Safety and failsafes [Safety]
- **Layout**: a "priority ladder" figure. `failsafe.decide()` is drawn as a vertical decision cascade with LAND conditions on top in orange and RETURN conditions below in amber-green. Every row has a mono threshold. On the right, "layers": mission rules on the companion computer, with PX4-native fallbacks beneath.
- **Builds**
  - **0**: LAND rules (pose 1 s, altitude 2.2 m, fence +1 m, battery 15 %, time 29 min).
  - **→1**: RETURN rules (battery 30 %, time 25 min, link 10 s).
  - **→2**: operator actions (RECALL, ABORT, CUT MOTORS) and the PX4-native fallbacks (`COM_OBL_RC_ACT 4`, `COM_LOW_BAT_ACT 2`) as a second layer.
  - **→3**: the gap. The independent abort path is drawn as a red-orange dashed route that **bypasses the companion computer** and ends in an open "TO DO" node. Caption: "Today ABORT goes through the companion computer."
  - **→4**: limitations (percent thresholds, RViz heartbeat link, no hardware trigger).

### 14 · Integration and testing [Testing]
- **Layout**: on the left, the Review 1 test ladder as a vertical climb. Rung 1 is solid green ("reached"); rungs 2–6 are hollow, and rung 2 carries an orange CONFIRM tag. In the centre, the simulation-levels comparison as three maze thumbnails (easy / medium / hard) generated by our script at true relative scale. On the right, the evidence and metrics.
- **Builds**
  - **0**: the ladder climbs to rung 1 with a green fill.
  - **→1**: the three maze thumbnails draw, with the parameter rows underneath.
  - **→2**: evidence: a video card (thumbnail if Q1 is approved, otherwise a styled link card), `29` tests counting up with the note "not re-run for this deck", and the two simulation measurements.
  - **→3**: Review 1 metrics as a 7-row "gauge" list, all empty in grey; only "manual interventions = 0 by design (SITL)" fills.
  - **→4**: next step: "batch-run seeds × difficulty, report distributions".

### 15 · Challenges and solutions [Challenges]
- **Layout**: ten rows, but not as one dense table. It is a **two-page flip**: five challenge cards per build page, each a horizontal strip `PROBLEM (orange) → ROOT CAUSE → SOLUTION (green) → RESULT → LIMIT`, with a tiny icon-figure per row (bridge, map bend, lag curve, footprint, prone person …).
- **Builds**
  - **0**: rows 1–5 cascade in.
  - **→1**: rows 6–10 replace them in place.
  - **→2**: all ten as compact one-liners for the overview, followed by a zoom tour of three rows if wanted.
- Orange is used only on the "Problem" column. The rest is ink and green.

### 16 · Current system status [Status]
- **Layout**: the slide 06 architecture skeleton returns (carry) as a **status map**. Every node fills according to its status: SIM-TESTED nodes in tint and green, PROPOSED nodes as dashed paper, and hardware nodes mostly hollow. A small table with Phase 1's rows sits to the right as a legend with the main gaps.
- **Builds**
  - **0**: the skeleton.
  - **→1**: software nodes fill green, one after another.
  - **→2**: hardware nodes are shown: most stay hollow or orange-outlined.
  - **→3**: the critical dependency chain draws as a thick orange path across the hardware nodes: airframe → mounting → LiDAR bench → EKF2 loop → tethered flight.
- This slide makes the point visually: the left two-thirds of the system is green and the hardware edge is not.

### 17 · Roadmap [Roadmap]
- **Layout**: two horizontal gate tracks in the reference `tracker` style. The top track is the Review 1 milestones M0–M9, with "sim done" nodes in lime-soft and M9 hollow. The bottom track is the next-phase gates H1–H7, each with a small icon. A slim parallel-software band runs underneath.
- **Builds**
  - **0**: the M0–M9 track fills from left to right.
  - **→1**: the H1–H7 track draws. A drone token sits at H1, and the order of priority H1 → H2 → H4 → H5 is shown with lime numbering.
  - **→2**: the parallel software band.
  - **→3**: "Gates, not dates" note.

### 18 · Conclusion [Closing, bare chrome]
- **Layout**: three large statements (Achieved / Not yet / Next), modelled on the reference closing with display type and lots of air. The organiser asks sit below. Finally a minimal "Questions?" state.
- **Builds**
  - **0**: Achieved (green).
  - **→1**: Not yet (orange).
  - **→2**: Next.
  - **→3**: requests to the organisers.
  - **→4**: everything else clears. "Questions?" appears in Bricolage 800 at 150 px with `Team AeroXMD · N2621827`. Under it is the reference's closing "track" animation, reinterpreted: a drone flies a corridor path, LiDAR nodes light up one by one, and it lands on the entry marker.
- Corner shards draw in as in the reference closing.

### (19) Internal: confirm before presenting
- Plain styled page with an orange dashed frame. Hidden unless **I** is pressed; excluded from the flight and the overview grid.

---

## Part D: Continuity map (elements shared between slides)

| From → to | Shared element | Treatment |
|---|---|---|
| 01 → 02 | maze plan | cover maze becomes the mission maze (flight lands on its entry) |
| 03 → 04 | five-stage loop figure | identical position; slide 04 transforms TBD outlines into green pills |
| 06 → 07 | architecture zone skeleton | dims to 15 % behind the node cards |
| 06 → 16 | architecture skeleton | returns as the status map |
| 09 → 10 | generated maze and occupancy grid | perception's grid becomes the navigation map |
| 10 → 11 | maze + survivor positions | the survivor found on 11 sits in the same room as on 10 |
| 14 → 17 | ladder / tracker component | same visual component, now pointing forward |

---

## Part E: File structure (Phase 2B)

```text
presentations/
├── ppt2.html                       # content: slides, markup, notes
├── ppt2_phase1_content.html        # Phase 1 backup (unchanged)
├── ppt2_visual_storyboard.md       # this file
└── ppt2_assets/
    ├── README.md                   # keys, editing guide, dependencies (none)
    ├── fonts/                      # Bricolage Grotesque, Instrument Sans, JetBrains Mono (woff2, OFL)
    ├── img/                        # F450 photos (copied from website/assets/gallery), survivor texture
    ├── css/ tokens.css  base.css  chrome.css  components.css  slides.css  animations.css
    └── js/  deck.js (stage, builds, nav, chrome)  camera.js  flight.js  overview.js  notes.js
             components/ uav.js  maze.js  lidar.js  grid.js  frames.js  topics.js  status.js
             data/ maze_seed3.js (exported from our maze_world.py)
```
Content stays in `ppt2.html` as declarative markup (`data-step`, `data-cam`, classes). Animation logic lives in the JS files, so editing text never touches the engine.

## Part F: Execution checklist

- [x] 2A: inspect the reference source (tokens, type, chrome, engine, camera, flight)
- [x] 2A: screenshot representative reference slides
- [x] 2A: back up Phase 1 (`ppt2_phase1_content.html`)
- [x] 2A: storyboard (this file) **← approval checkpoint 1**
- [ ] 2B: tokens, fonts, stage scaling, build engine, chrome, camera, flight, notes, overview, help
- [ ] 2B: components uav / maze / lidar / topics / status
- [ ] 2B: slides 01, 02, 03 (plus 06 if time allows) **← review checkpoint 2**
- [ ] 2C: slides 04–18, the internal slide, and the continuity carries
- [ ] 2D: QA in headless Chrome (CDP): every step forward and backward, rapid keys, fullscreen, overview, notes, scaling, reduced motion, console errors, overflow

## Questions for this checkpoint

- **Q1. Real simulation imagery.** The repository has no RViz or Gazebo screenshots. May I download your video `youtu.be/QCpkPOnU6uw` (e.g. with `yt-dlp`) and pull a few still frames for slides 12 and 14 (RViz GCS mid-mission, final map with markers, the Gazebo maze)? Otherwise I can use schematic figures labelled "schematic", or you can drop screenshots into `ppt2_assets/img/`.
- **Q2. Maze flight between slides.** Do you want the reference's signature flight transition adapted to an indoor maze, as in B2? The alternative is the reference's simpler slide-and-fade for every transition.
