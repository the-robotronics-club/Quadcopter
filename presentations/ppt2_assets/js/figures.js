/* =====================================================================
   FIGURES: builds the generated SVG figures into their placeholders
   before deck.js collects build steps. One function per slide.
   Geometry rules: mazes come from our generator (AX_DATA.mazes); the
   architecture shows exactly the nodes and topics of Phase 1's diagram.
   ===================================================================== */
(function (AX) {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const n = AX.n;

  function grid(f, cls = "grid") {
    const [x0, x1, y0, y1] = f.m.arena;
    let out = "";
    for (let x = Math.ceil(x0); x <= x1; x++) out += `<line x1="${n(f.X(x))}" y1="${n(f.Y(y1))}" x2="${n(f.X(x))}" y2="${n(f.Y(y0))}"/>`;
    for (let y = Math.ceil(y0); y <= y1; y++) out += `<line x1="${n(f.X(x0))}" y1="${n(f.Y(y))}" x2="${n(f.X(x1))}" y2="${n(f.Y(y))}"/>`;
    return `<g class="${cls}">${out}</g>`;
  }
  const pill = (x, y, text, o = {}) => {
    const w = o.w || text.length * 8.9 + 26;
    const x0 = o.anchor === "start" ? x : o.anchor === "end" ? x - w : x - w / 2;
    return `<g class="mz-pill ${o.cls || ""}"><rect x="${n(x0)}" y="${y - 16}" width="${n(w)}" height="32" rx="16"/>
      <text x="${n(x0 + w / 2)}" y="${y + 5}" text-anchor="middle">${AX.esc(text)}</text></g>`;
  };

  /* === 01 · COVER: the competition-size test maze, drone at the entry, LiDAR scan === */
  // Shortest corridor route between two cell centres (breadth-first over open cell edges).
  function route(level, from, to) {
    const m = AX.maze.data()[level], wall = AX.maze.wallSet(level), c = m.cell;
    const [x0, x1, y0, y1] = m.arena, key = (p) => p[0] + "," + p[1];
    const prev = new Map([[key(from), null]]), queue = [from];
    while (queue.length) {
      const p = queue.shift();
      if (p[0] === to[0] && p[1] === to[1]) break;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const q = [p[0] + dx * c, p[1] + dy * c];
        if (q[0] < x0 || q[0] > x1 || q[1] < y0 || q[1] > y1 || prev.has(key(q))) continue;
        const blocked = dx ? wall(p[0] + dx * c / 2, p[1] - c / 2, p[0] + dx * c / 2, p[1] + c / 2)
                           : wall(p[0] - c / 2, p[1] + dy * c / 2, p[0] + c / 2, p[1] + dy * c / 2);
        if (!blocked) { prev.set(key(q), p); queue.push(q); }
      }
    }
    const path = [];
    for (let p = to; p; p = prev.get(key(p))) path.unshift(p);
    return path[0] && path[0][0] === from[0] && path[0][1] === from[1] ? path : [from];
  }

  function cover() {
    const svg = $("#cv-maze");
    if (!svg) return;
    const f = AX.maze.frame("hard", 62, 960, 70);
    // put the drone where its LiDAR sees furthest (cell centres 4–8 m in), reached from the entry
    let best = null;
    for (let x = 4; x <= 8; x++) for (let y = -5; y <= 5; y++) {
      const reach = AX.maze.raycast("hard", x, y, 90, 12, true).reduce((a, r) => a + r.r, 0);
      if (!best || reach > best.reach) best = { x, y, reach };
    }
    const P = { x: f.X(best.x), y: f.Y(best.y) };
    const trail = route("hard", [0, 0], [best.x, best.y]).map(([x, y]) => [f.X(x), f.Y(y)]);
    const rays = AX.maze.raycast("hard", best.x, best.y, 360, 12, true);
    const poly = rays.map((r) => `${n(f.X(r.hx))},${n(f.Y(r.hy))}`).join(" ");
    const rayLines = rays.filter((_, i) => i % 3 === 0).map((r, i) => `<line class="ray draw" pathLength="1" style="--d:${1700 + (i % 40) * 8}ms" x1="${n(P.x)}" y1="${n(P.y)}" x2="${n(f.X(r.hx))}" y2="${n(f.Y(r.hy))}"/>`).join("");
    const hits = rays.filter((r) => r.hit).map((r) => `<circle class="hit" r="2.6" cx="${n(f.X(r.hx))}" cy="${n(f.Y(r.hy))}"/>`).join("");
    const dist = (w) => Math.hypot((w[0] + w[2]) / 2 - best.x, (w[1] + w[3]) / 2 - best.y);
    svg.innerHTML = `<g class="mz">
      <rect class="floor rv fade" style="--d:100ms" x="${f.X(-0.5)}" y="${f.Y(7.5)}" width="${f.w}" height="${f.h}"/>
      <g class="rv fade" style="--d:300ms">${grid(f)}</g>
      <g class="rv fade" style="--d:900ms">${AX.maze.rooms(f, "room")}</g>
      <polygon class="vis rv fade" style="--d:1600ms" points="${poly}"/>
      <path class="trail draw" pathLength="1" style="--d:1100ms" d="${AX.roundPath(trail, 10)}"/>
      <rect class="launch rv scale" style="--d:1000ms" x="${n(f.X(0) - 0.305 * f.s)}" y="${n(f.Y(0) - 0.305 * f.s)}" width="${n(0.61 * f.s)}" height="${n(0.61 * f.s)}"/>
      <g>${rayLines}</g>
      <g class="rv fade" style="--d:2300ms">${hits}</g>
      <g>${AX.maze.walls(f, { draw: true, delay: (w) => 150 + dist(w) * 50 })}</g>
    </g>`;
    const drone = $(".cv-drone");
    if (drone) {
      drone.style.left = P.x - 85 + "px"; drone.style.top = P.y - 85 + "px";
      drone.querySelector(".cv-hover").innerHTML = AX.uavSvg({ ducts: true });
    }
    const scan = $(".cv-scan");
    if (scan) {
      scan.style.cssText = `left:${f.X(-0.5)}px;top:${f.Y(7.5)}px;width:${f.w}px;height:${f.h}px`;
      scan.querySelector("i").style.cssText = `left:${P.x - f.X(-0.5) - 420}px;top:${P.y - f.Y(7.5) - 420}px`;
    }
  }

  /* === 02 · MISSION: the Brief's arena, as modelled by our generator === */
  function mission() {
    const svg = $("#ms-maze");
    if (!svg) return;
    const s = 40, ox = 160, oy = 262;
    const f = AX.maze.frame("hard", s, ox, oy);
    const [ax0, ax1, ay0, ay1] = f.m.arena;
    const L = f.X(ax0), R = f.X(ax1), T = f.Y(ay1), B = f.Y(ay0);
    const dist = (w) => Math.hypot((w[0] + w[2]) / 2, (w[1] + w[3]) / 2);
    const wall = AX.maze.wallSet("hard");
    // a straight 1 m corridor near the entry for the width call-out
    let cor = null;
    for (let y = -6; y <= -4 && !cor; y++) for (let x = 1; x <= 4 && !cor; x++) {
      if (wall(x - 0.5, y + 0.5, x + 0.5, y + 0.5) && wall(x - 0.5, y - 0.5, x + 0.5, y - 0.5)) cor = { x, y };
    }
    const room = f.m.rooms[0];                         // 2 × 2 m room nearest the entry
    const rx = f.X(room[0]), ry = f.Y(room[3]), rw = (room[2] - room[0]) * s;
    const surv = f.m.survivors.map(([x, y], i) => `<g class="surv rv pop" style="--i:${i}"><circle cx="${n(f.X(x))}" cy="${n(f.Y(y))}" r="13"/><text x="${n(f.X(x))}" y="${n(f.Y(y) + 6)}">?</text></g>`).join("");
    const launch = 0.61 * s;                           // 2 ft square
    svg.innerHTML = `<g class="mz">
      <g data-step="0">
        <rect class="floor rv fade" x="${L}" y="${T}" width="${f.w}" height="${f.h}"/>
        <g class="rv fade" style="--d:200ms">${grid(f)}</g>
        <g class="rv fade" style="--d:700ms">${AX.maze.rooms(f, "room")}</g>
        <g>${AX.maze.walls(f, { draw: true, cls: "wall thin", delay: (w) => 100 + dist(w) * 45 })}</g>
        <g class="dim rv fade" style="--d:900ms">
          <line x1="${L}" y1="${T - 22}" x2="${R}" y2="${T - 22}"/><line x1="${L}" y1="${T - 30}" x2="${L}" y2="${T - 14}"/><line x1="${R}" y1="${T - 30}" x2="${R}" y2="${T - 14}"/>
          <rect x="${(L + R) / 2 - 38}" y="${T - 34}" width="76" height="24" fill="var(--paper)"/>
          <text x="${(L + R) / 2}" y="${T - 17}" text-anchor="middle">15 m</text>
          <line x1="${R + 22}" y1="${T}" x2="${R + 22}" y2="${B}"/><line x1="${R + 14}" y1="${T}" x2="${R + 30}" y2="${T}"/><line x1="${R + 14}" y1="${B}" x2="${R + 30}" y2="${B}"/>
          <rect x="${R + 10}" y="${(T + B) / 2 - 30}" width="24" height="60" fill="var(--paper)"/>
          <text transform="translate(${R + 28} ${(T + B) / 2}) rotate(-90)" text-anchor="middle">15 m</text>
        </g>
      </g>
      <g data-step="1">
        <rect class="call rv scale" x="${n(rx + 2)}" y="${n(ry + 2)}" width="${n(rw - 4)}" height="${n(rw - 4)}" rx="4"/>
        <g class="rv" style="--d:250ms">${pill(rx + rw / 2, ry - 22, "2 × 2 m room", { cls: "g" })}</g>
        ${cor ? `<g class="rv" style="--d:400ms"><g class="dim">
          <line x1="${n(f.X(cor.x))}" y1="${n(f.Y(cor.y + 0.5) + 4)}" x2="${n(f.X(cor.x))}" y2="${n(f.Y(cor.y - 0.5) - 4)}" stroke="var(--green)" style="stroke:var(--green);stroke-width:3"/>
          <circle cx="${n(f.X(cor.x))}" cy="${n(f.Y(cor.y + 0.5) + 4)}" r="3.5" fill="var(--green)"/><circle cx="${n(f.X(cor.x))}" cy="${n(f.Y(cor.y - 0.5) - 4)}" r="3.5" fill="var(--green)"/></g>
          ${pill(f.X(cor.x) + 16, f.Y(cor.y), "≥ 1 m corridors", { cls: "g", anchor: "start" })}</g>` : ""}
      </g>
      <g data-step="2">
        <rect class="launch rv scale" x="${n(f.X(0) - launch / 2)}" y="${n(f.Y(0) - launch / 2)}" width="${n(launch)}" height="${n(launch)}"/>
        <g transform="translate(${n(f.X(0))} ${n(f.Y(0))}) scale(.16)"><g class="rv pop" style="--d:200ms">${AX.uav({ ducts: true })}</g></g>
        <g class="rv left" style="--d:350ms"><path d="M${L - 52} ${f.Y(0) - 7} H${L - 12} M${L - 20} ${f.Y(0) - 14} L${L - 12} ${f.Y(0) - 7} L${L - 20} ${f.Y(0)} M${L - 12} ${f.Y(0) + 7} H${L - 52} M${L - 44} ${f.Y(0)} L${L - 52} ${f.Y(0) + 7} L${L - 44} ${f.Y(0) + 14}" fill="none" stroke="var(--green-deep)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></g>
        <g class="rv" style="--d:450ms">${pill(L - 40, f.Y(0) + 44, "entry = exit · 2 ft launch", { cls: "dark", anchor: "start" })}</g>
      </g>
      <g data-step="3">${surv}</g>
    </g>`;
  }

  /* === 03 · BASELINE: arrows of Review 1's loop === */
  function baseline() {
    const svg = $("#bl-arrows");
    if (!svg) return;
    const xs = [120, 464, 808, 1152, 1496], W = 300, top = 248, h = 280, y = top + h / 2, bot = top + h;
    let out = "";
    for (let i = 0; i < 4; i++) out += AX.dg.edge({ pts: [[xs[i] + W + 6, y], [xs[i + 1] - 4, y]], cls: "k", step: 0, d: 500 + i * 120, r: 0 });
    out += AX.dg.edge({ pts: [[xs[4] + W / 2, bot], [xs[4] + W / 2, bot + 30], [xs[0] + W / 2, bot + 30], [xs[0] + W / 2, bot + 4]], cls: "k", step: 0, d: 1000,
      label: "one onboard loop · nothing integrated or flown", lx: 958, ly: bot + 64 });
    svg.innerHTML = `<g class="dg">${out}</g>`;
  }

  /* === 06 · ARCHITECTURE: every Review 1 TBD as a concrete node === */
  function architecture() {
    const svg = $("#arch");
    if (!svg) return;
    const D = AX.dg;
    const A = 294, B = 404, C = 514, Dr = 624;              // row tops (h 66)
    const c1 = 450, c2 = 810, c3 = 1160, px = 1530;           // column lefts
    const parts = [];
    // zones
    parts.push(D.zone({ x: 100, y: 244, w: 290, h: 496, label: "Sensing · onboard", step: 0 }));
    parts.push(D.zone({ x: 420, y: 244, w: 1060, h: 496, label: "Companion computer · ROS 2 Humble", right: "mission.launch.py", step: 0, d: 80 }));
    parts.push(D.zone({ x: 1510, y: 244, w: 310, h: 496, label: "PX4 flight controller", step: 0, d: 160 }));
    // 1 · sensing
    parts.push(D.node({ x: 120, y: A, w: 250, t: "Range finder", s: "downward · height", cls: "hw", step: 1, i: 0 }));
    parts.push(D.node({ x: 120, y: B, w: 250, t: "2D LiDAR", s: "/scan · 360°", cls: "hw", step: 1, i: 1 }));
    parts.push(D.node({ x: 120, y: C, w: 250, t: "RGB camera", s: "/camera/image_raw", cls: "hw", step: 1, i: 2 }));
    parts.push(D.node({ x: 120, y: Dr, w: 250, t: "Depth camera", s: "/depth_camera", cls: "hw", step: 1, i: 3 }));
    parts.push(D.node({ x: 120, y: 702, w: 250, h: 28, t: "VIO input · hook only, no node", cls: "hook sm", rx: 14, step: 1, i: 4, center: true }));
    // 2 · localisation
    parts.push(D.node({ x: c1, y: A, w: 240, t: "lidar_odometry", s: "ICP scan-to-map", cls: "key", step: 2 }));
    parts.push(D.node({ x: c2, y: A, w: 280, t: "external_odometry_bridge", s: "validate jumps · signal resets", step: 2, d: 150 }));
    parts.push(D.node({ x: px, y: A, w: 270, h: 96, t: "EKF2", s: ["EV position + yaw", "range-finder height", "no GPS · no mag"], cls: "px4 key", step: 2, d: 300 }));
    parts.push(D.edge({ pts: [[370, 425], [410, 425], [410, 327], [c1, 327]], cls: "g", step: 2, d: 200, label: "/scan", lx: 418, ly: 384, anchor: "start" }));
    parts.push(D.edge({ pts: [[690, 327], [c2, 327]], cls: "g", step: 2, d: 450, label: "/lidar/odometry", lx: 750, ly: 316 }));
    parts.push(D.edge({ pts: [[1090, 327], [px, 327]], cls: "g", step: 2, d: 650, label: "/fmu/in/vehicle_visual_odometry", lx: 1310, ly: 316 }));
    parts.push(D.edge({ pts: [[352, A], [352, 232], [1785, 232], [1785, A]], cls: "g", step: 2, d: 800, label: "range-finder height → EKF2", lx: 1772, ly: 224, anchor: "end", speed: 520 }));
    // 3 · map, plan, control
    parts.push(D.node({ x: c1, y: B, w: 240, t: "slam_toolbox", s: "/map · 5 cm grid", step: 3 }));
    parts.push(D.node({ x: c2, y: B, w: 280, t: "Nav2", s: "A* planner · MPPI controller", step: 3, d: 150 }));
    parts.push(D.node({ x: c3, y: B, w: 290, t: "nav2_px4_bridge", s: "/odom + TF · setpoints 20 Hz", cls: "key", step: 3, d: 300 }));
    parts.push(D.node({ x: px, y: B, w: 270, t: "Offboard control", s: "velocity + accel setpoints", cls: "px4", step: 3, d: 450 }));
    parts.push(D.edge({ pts: [[370, 449], [c1, 449]], cls: "g", step: 3, d: 200 }));
    parts.push(D.edge({ pts: [[690, 437], [c2, 437]], cls: "g", step: 3, d: 400, label: "/map", lx: 750, ly: 428 }));
    parts.push(D.edge({ pts: [[1090, 437], [c3, 437]], cls: "g", step: 3, d: 600, label: "/cmd_vel", lx: 1125, ly: 428 }));
    parts.push(D.edge({ pts: [[1450, 437], [px, 437]], cls: "g", step: 3, d: 800, label: "20 Hz", lx: 1490, ly: 428 }));
    parts.push(D.edge({ pts: [[px, 376], [1410, 376], [1410, B]], cls: "k", step: 3, d: 1000, label: "/odom, TF", lx: 1398, ly: 392, anchor: "end" }));
    // 4 · survivors and mission
    parts.push(D.node({ x: c1, y: C, w: 240, t: "detection_node", s: "YOLO · tracker", step: 4 }));
    parts.push(D.node({ x: c2, y: C, w: 280, t: "survivor_mapper", s: "depth + TF → map → grid “B3”", step: 4, d: 150 }));
    parts.push(D.node({ x: c1, y: Dr, w: 240, t: "health_monitor", s: "/diagnostics", step: 4, d: 300 }));
    parts.push(D.node({ x: c2, y: Dr, w: 330, t: "mission_manager", s: "state machine · explorer · failsafes", cls: "key", step: 4, d: 300 }));
    parts.push(D.node({ x: px, y: Dr, w: 270, t: "Commander", s: "arm · mode · land", cls: "px4", step: 4, d: 450 }));
    parts.push(D.edge({ pts: [[370, 547], [c1, 547]], cls: "g", step: 4, d: 200, label: "image", lx: 410, ly: 538 }));
    parts.push(D.edge({ pts: [[690, 547], [c2, 547]], cls: "g", step: 4, d: 400, label: "detections", lx: 750, ly: 538 }));
    parts.push(D.edge({ pts: [[370, 668], [400, 668], [400, 602], [880, 602], [880, 580]], cls: "g", step: 4, d: 300, label: "/depth_camera", lx: 560, ly: 596 }));
    parts.push(D.edge({ pts: [[1000, 580], [1000, Dr]], cls: "g", step: 4, d: 700, label: "/survivors", lx: 1010, ly: 607, anchor: "start" }));
    parts.push(D.edge({ pts: [[1140, 657], [px, 657]], cls: "g", step: 4, d: 900, label: "VehicleCommand · arm / mode / land", lx: 1335, ly: 648 }));
    parts.push(D.edge({ pts: [[1110, Dr], [1110, 496], [1040, 496], [1040, 470]], cls: "k", step: 4, d: 1000, label: "goals", lx: 1118, ly: 560, anchor: "start" }));
    // 5 · link and ground station
    parts.push(D.edge({ pts: [[100, 752], [1820, 752]], cls: "o", step: 5, noHead: true, r: 0 }));
    parts.push(D.zone({ x: 100, y: 772, w: 1720, h: 106, label: "Ground station", step: 5, d: 100, ly: 40 }));
    parts.push(`<g data-step="5"><text class="rv fade" style="--d:250ms;font:500 13px var(--f-mono);fill:var(--ink-3)" x="120" y="836">ground_station</text><text class="rv fade" style="--d:250ms;font:500 13px var(--f-mono);fill:var(--ink-3)" x="120" y="854">.launch.py</text></g>`);
    parts.push(D.node({ x: 290, y: 798, w: 200, h: 62, t: "health_panel", s: "checks · plots · log", step: 5, d: 300 }));
    parts.push(D.node({ x: 520, y: 798, w: 560, h: 62, t: "RViz", s: "map · scan · path · trail · grid · survivor markers · camera feed", step: 5, d: 400 }));
    const chips = ["START", "RECALL", "ABORT", "CUT MOTORS"].map((t, i) => {
      const w = t.length * 10 + 26, x = [1300, 1384, 1478, 1562][i];
      return `<rect x="${x}" y="812" width="${w}" height="34" rx="9" fill="${i > 1 ? "var(--orange-tint)" : "var(--tint)"}" stroke="${i > 1 ? "var(--orange)" : "var(--green)"}" stroke-width="1.5" style="filter:none"/>
        <text x="${x + w / 2}" y="834" text-anchor="middle" style="font:700 13px var(--f-mono);letter-spacing:.06em;fill:${i > 1 ? "var(--orange-ink)" : "var(--green-deep)"}">${t}</text>`;
    }).join("");
    parts.push(D.node({ x: 1110, y: 798, w: 690, h: 62, t: "Buttons", s: "operator", step: 5, d: 500, extra: chips }));
    parts.push(D.edge({ pts: [[470, 690], [470, 798]], cls: "g", step: 5, d: 600, label: "/diagnostics", lx: 480, ly: 732, anchor: "start" }));
    parts.push(D.edge({ pts: [[870, 690], [870, 798]], cls: "g", step: 5, d: 700 }));
    parts.push(`<g class="edge g" data-step="5"><text class="el rv fade" style="--d:1300ms" x="860" y="722" text-anchor="end">/mission/status · /survivors</text><text class="el rv fade" style="--d:1300ms" x="860" y="740" text-anchor="end">markers · annotated video</text></g>`);
    parts.push(D.edge({ pts: [[1125, 798], [1125, 690]], cls: "g", step: 5, d: 800, label: "commands", lx: 1135, ly: 732, anchor: "start" }));
    parts.push(D.tagbox({ x: 1600, y: 752, text: "local link · hardware TBD", step: 5, d: 200 }));
    // 6 · simulation stand-ins
    parts.push(`<g class="simnote" data-only="6"><g>
      <rect x="110" y="282" width="270" height="452" rx="16"/>
      <text class="sl" x="245" y="330" text-anchor="middle">In simulation</text>
      <text class="sb" x="245" y="370" text-anchor="middle">Gazebo Fortress</text>
      <text class="ss" x="245" y="394" text-anchor="middle">simulates LiDAR, cameras</text>
      <text class="ss" x="245" y="414" text-anchor="middle">and depth</text>
      <text class="sm" x="245" y="462" text-anchor="middle">px4_ignition_bridge</text>
      <text class="ss" x="245" y="486" text-anchor="middle">IMU · baro · range ↔</text>
      <text class="ss" x="245" y="506" text-anchor="middle">actuator outputs</text>
      <text class="ss" x="245" y="526" text-anchor="middle">(MAVLink HIL)</text>
      <line x1="140" y1="560" x2="350" y2="560"/>
      <text class="sl o" x="245" y="596" text-anchor="middle">On hardware</text>
      <text class="ss" x="245" y="622" text-anchor="middle">needs /scan, /camera/image_raw,</text>
      <text class="ss" x="245" y="642" text-anchor="middle">/depth_camera + static TFs</text>
      <text class="ss o" x="245" y="676" text-anchor="middle">LiDAR tested on hardware</text>
    </g></g>`);
    parts.push(D.tagbox({ x: 1665, y: 716, text: "PX4 SITL · unmodified", step: 6, cls: "g", d: 200 }));
    svg.innerHTML = `<g class="dg">${parts.join("")}</g>`;
  }

  /* === 07 · ARCHITECTURE, part A: slide 3's loop arrows, under the flipping cards === */
  function archLoop() {
    const svg = $("#a2-loop");
    if (!svg) return;
    const xs = [120, 464, 808, 1152, 1496], W = 300, top = 248, h = 280, y = top + h / 2, bot = top + h;
    let out = "";
    for (let i = 0; i < 4; i++) out += AX.dg.edge({ pts: [[xs[i] + W + 6, y], [xs[i + 1] - 4, y]], cls: "k", step: 0, d: 500 + i * 120, r: 0 });
    out += AX.dg.edge({ pts: [[xs[4] + W / 2, bot], [xs[4] + W / 2, bot + 30], [xs[0] + W / 2, bot + 30], [xs[0] + W / 2, bot + 4]], cls: "k", step: 0, d: 1000 });
    out += `<text class="lp rv fade" data-until="2" x="958" y="${bot + 64}" text-anchor="middle">one onboard loop · nothing integrated or flown</text>`;
    out += `<g data-step="2"><text class="lp g rv fade" style="--d:600ms" x="958" y="${bot + 64}" text-anchor="middle">one onboard loop · runs end to end in simulation</text></g>`;
    svg.innerHTML = `<g class="dg">${out}</g>`;
  }

  /* === 07 · ARCHITECTURE, part B: three flows (position, commands, survivors), three rules === */
  function architecture2() {
    const svg = $("#arch2");
    if (!svg) return;
    const D = AX.dg, S = 4;
    const R1 = 290, R2 = 430, R3 = 570, H = 88, m = H / 2;   // row tops, node height, mid-line
    const c1 = 450, c2 = 790, c3 = 1140, px = 1505;          // column lefts
    const w1 = 280, w2 = 290, w3 = 300, wp = 290;
    const N = (o) => D.node(Object.assign({ h: H, ty: 37, sg: 25, sl: 21, step: S }, o));
    const E = (o) => D.edge(Object.assign({ step: S }, o));
    const T = (o) => D.tagbox(Object.assign({ w: o.text.length * 10.4 + 34, step: S }, o));
    const p = [];
    // legend
    const lg = [["g", "position + map"], ["cmd", "flight commands"], ["sv", "survivors"]];
    p.push(`<g class="legend2" data-step="${S}"><g class="rv fade" style="--d:200ms">${lg.map(([c, t], i) => {
      const x = 1196 + i * 212;
      return `<g class="edge ${c}"><path class="ln" d="M${x} 212 H${x + 34}"/></g><text x="${x + 44}" y="219">${t}</text>`;
    }).join("")}</g></g>`);
    // zones
    p.push(D.zone({ x: 100, y: 244, w: 290, h: 466, label: "Sensors", step: S }));
    p.push(D.zone({ x: 420, y: 244, w: 1042, h: 466, label: "Onboard computer · ROS 2", step: S, d: 60 }));
    p.push(D.zone({ x: 1484, y: 244, w: 336, h: 466, label: "PX4 flight controller", step: S, d: 120 }));
    // sensors
    const ly = (R1 + R2) / 2 + m;                             // LiDAR mid-line, between rows 1 and 2
    p.push(N({ x: 120, y: ly - m, w: 250, t: "2D LiDAR", s: "360° scans, 10 Hz", cls: "hw", d: 150 }));
    p.push(N({ x: 120, y: R3, w: 250, t: "RGB-D camera", s: "colour + depth", cls: "hw", d: 200 }));
    p.push(T({ x: 245, y: 686, text: "simulated in Gazebo", cls: "g", d: 900 }));
    // row 1 · position
    p.push(N({ x: c1, y: R1, w: w1, t: "Where am I?", s: "lidar_odometry", cls: "pose", d: 300 }));
    p.push(N({ x: px, y: R1, w: wp, h: 108, t: "EKF2 estimator", s: ["our position + IMU", "+ range-finder height"], cls: "px4 r1k", d: 450 }));
    p.push(E({ pts: [[370, ly], [405, ly], [405, R1 + m], [c1, R1 + m]], cls: "g", d: 250 }));
    p.push(E({ pts: [[c1 + w1, R1 + m], [px, R1 + m]], cls: "g", d: 450, label: "position (external vision)", lx: 1118, ly: R1 + m - 11 }));
    // row 2 · map, plan, fly
    p.push(N({ x: c1, y: R2, w: w1, t: "Live map", s: "slam_toolbox", d: 400 }));
    p.push(N({ x: c2, y: R2, w: w2, t: "Path to the goal", s: "Nav2 · A* + MPPI", d: 550 }));
    p.push(N({ x: c3, y: R2, w: w3, t: "Setpoints, 20 Hz", s: "nav2_px4_bridge", cls: "r2k", d: 700 }));
    p.push(N({ x: px, y: R2, w: wp, t: "Flight control", s: "PX4 offboard mode", cls: "px4", d: 850 }));
    p.push(E({ pts: [[370, ly], [405, ly], [405, R2 + m], [c1, R2 + m]], cls: "g", d: 350 }));
    p.push(E({ pts: [[c1 + w1, R2 + m], [c2, R2 + m]], cls: "g", d: 550 }));
    p.push(E({ pts: [[c2 + w2, R2 + m], [c3, R2 + m]], cls: "cmd", d: 700 }));
    p.push(E({ pts: [[c3 + w3, R2 + m], [px, R2 + m]], cls: "cmd", d: 850 }));
    p.push(E({ pts: [[1560, R1 + 108], [1560, R2 - 16], [1290, R2 - 16], [1290, R2]], cls: "g", d: 1000, label: "PX4’s estimate", lx: 1300, ly: R2 - 21, anchor: "start" }));
    // row 3 · survivors and mission
    p.push(N({ x: c1, y: R3, w: w1, t: "Is it a person?", s: "detection_node · YOLO", cls: "sv", d: 600 }));
    p.push(N({ x: c2, y: R3, w: w2, t: "Which grid box?", s: "survivor_mapper · depth", cls: "sv", d: 750 }));
    p.push(N({ x: c3, y: R3, w: w3, t: "Mission manager", s: "search · failsafes", cls: "r3k", d: 900 }));
    p.push(N({ x: px, y: R3, w: wp, t: "Arm · mode · land", s: "PX4 commander", cls: "px4", d: 1050 }));
    p.push(E({ pts: [[370, R3 + m], [c1, R3 + m]], cls: "sv", d: 600 }));
    p.push(E({ pts: [[c1 + w1, R3 + m], [c2, R3 + m]], cls: "sv", d: 750 }));
    p.push(E({ pts: [[c2 + w2, R3 + m], [c3, R3 + m]], cls: "sv", d: 900 }));
    p.push(E({ pts: [[c3 + w3, R3 + m], [px, R3 + m]], cls: "cmd", d: 1050 }));
    p.push(E({ pts: [[1180, R3], [1180, R3 - 26], [935, R3 - 26], [935, R2 + H]], cls: "cmd", d: 1150, label: "next viewpoint", lx: 1058, ly: R3 - 33 }));
    p.push(T({ x: 1652, y: 690, text: "PX4 SITL · unmodified", cls: "g", d: 1100 }));
    // ground station over the local link
    p.push(E({ pts: [[100, 732], [1820, 732]], cls: "o", noHead: true, r: 0, d: 1150 }));
    p.push(T({ x: 1640, y: 732, text: "local radio link · hardware TBD", d: 1250 }));
    p.push(D.zone({ x: 100, y: 752, w: 1720, h: 122, label: "Ground station", step: S, d: 1200, ly: 68 }));
    p.push(N({ x: 340, y: 768, w: 700, t: "RViz ground station", s: "map · camera · survivor grid boxes · health", d: 1300 }));
    let cx = 1270;
    const chips = ["START", "RECALL", "ABORT", "CUT MOTORS"].map((t, i) => {
      const w = t.length * 11.2 + 34, x = cx;
      cx += w + 12;
      return `<rect x="${x}" y="791" width="${w}" height="42" rx="11" fill="${i > 1 ? "var(--orange-tint)" : "var(--tint)"}" stroke="${i > 1 ? "var(--orange)" : "var(--green)"}" stroke-width="1.5" style="filter:none"/>
        <text x="${x + w / 2}" y="818" text-anchor="middle" style="font:700 17px var(--f-mono);letter-spacing:.06em;fill:${i > 1 ? "var(--orange-ink)" : "var(--green-deep)"}">${t}</text>`;
    }).join("");
    p.push(N({ x: 1080, y: 768, w: 720, t: "Operator", s: "four buttons", d: 1350, extra: chips }));
    p.push(E({ pts: [[1170, R3 + H], [1170, 702], [690, 702], [690, 768]], cls: "k", d: 1400, label: "status · map · camera · survivors", lx: 930, ly: 695 }));
    p.push(E({ pts: [[1400, 768], [1400, R3 + H]], cls: "cmd", d: 1450, label: "commands", lx: 1390, ly: 725, anchor: "end" }));
    // click 5 · the three rules
    const rule = (x, y, k, d) => `<g class="rule" data-step="${S + 1}"><g class="rv pop" style="--d:${d}ms"><circle cx="${x}" cy="${y}" r="21"/><text x="${x}" y="${y + 8}" text-anchor="middle">${k}</text></g></g>`;
    p.push(rule(px + wp - 4, R1 + 4, 1, 0), rule(c3 + w3 - 4, R2 + 4, 2, 200), rule(c3 + w3 - 4, R3 + 4, 3, 400));
    const rl = ["the only estimator", "the only setpoint sender", "the only one that arms or lands"];
    p.push(`<g class="rulenote" data-step="${S + 1}">${rl.map((t, i) => {
      const x = [120, 392, 726][i];
      return `<g class="rv fade" style="--d:${500 + i * 150}ms"><circle cx="${x + 17}" cy="208" r="17"/><text class="rn" x="${x + 17}" y="214.5" text-anchor="middle">${i + 1}</text><text class="rt" x="${x + 44}" y="216">${t}</text></g>`;
    }).join("")}</g>`);
    svg.innerHTML = `<g class="dg">${p.join("")}</g>`;
  }

  /* === content slides: scale a long block down to fit its box === */
  function fitBlocks() {
    document.querySelectorAll(".legacy").forEach((box) => {
      const inner = box.querySelector(".legacy-in");
      if (!inner) return;
      inner.style.transform = ""; inner.style.width = "";
      const H = box.clientHeight, h = inner.scrollHeight;
      if (h > H) {
        const k = Math.max(0.6, H / h);
        inner.style.transform = `scale(${k.toFixed(4)})`;
        inner.style.width = `${(100 / k).toFixed(3)}%`;
      }
    });
  }

  cover(); mission(); baseline(); archLoop(); architecture2(); architecture();
  AX.fitBlocks = fitBlocks;
  (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(fitBlocks);
})(window.AX);
