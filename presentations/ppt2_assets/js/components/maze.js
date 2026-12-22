/* =====================================================================
   MAZE: draws the test mazes exported from our own generator
   (src/quadcopter_bringup/quadcopter_bringup/maze_world.py, seed 3; see
   tools/export_mazes.py). World frame: x forward from the entry, y left,
   metres. On screen x runs right and y runs up.
   ===================================================================== */
(function (AX) {
  "use strict";
  const data = () => (window.AX_DATA && window.AX_DATA.mazes) || {};

  function frame(level, s, ox, oy) {
    const m = data()[level], [ax0, , , ay1] = m.arena;
    const X = (x) => ox + (x - ax0) * s, Y = (y) => oy + (ay1 - y) * s;
    return { m, s, X, Y, w: (m.arena[1] - m.arena[0]) * s, h: (m.arena[3] - m.arena[2]) * s };
  }

  // Wall centre lines as <line>s. delay(wall) → ms lets callers stagger a draw-on.
  function walls(f, o = {}) {
    const cls = o.cls || "wall";
    return f.m.walls.map((w, i) => {
      const d = o.delay ? o.delay(w, i) : null;
      return `<line class="${cls}${o.draw ? " draw" : ""}" pathLength="1" x1="${AX.n(f.X(w[0]))}" y1="${AX.n(f.Y(w[1]))}" x2="${AX.n(f.X(w[2]))}" y2="${AX.n(f.Y(w[3]))}"${d != null ? ` style="--d:${Math.round(d)}ms"` : ""}/>`;
    }).join("");
  }

  function rooms(f, cls = "room") {
    return f.m.rooms.map((r) => `<rect class="${cls}" x="${AX.n(f.X(r[0]))}" y="${AX.n(f.Y(r[3]))}" width="${AX.n((r[2] - r[0]) * f.s)}" height="${AX.n((r[3] - r[1]) * f.s)}"/>`).join("");
  }

  // 2D ray cast against the wall centre lines (a LiDAR scan from x, y).
  function raycast(level, x, y, n, maxR, clip) {
    const m = data()[level], out = [];
    const [ax0, ax1, ay0, ay1] = m.arena;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2, dx = Math.cos(a), dy = Math.sin(a);
      let best = maxR, hit = false;
      for (const [x0, y0, x1, y1] of m.walls) {
        const ex = x1 - x0, ey = y1 - y0, den = dx * ey - dy * ex;
        if (Math.abs(den) < 1e-9) continue;
        const t = ((x0 - x) * ey - (y0 - y) * ex) / den, u = ((x0 - x) * dy - (y0 - y) * dx) / den;
        if (t > 1e-6 && u >= -1e-6 && u <= 1 + 1e-6 && t < best) { best = t; hit = true; }
      }
      if (clip && !hit) {           // a ray leaving through the entry stops at the arena edge
        const tx = dx > 0 ? (ax1 - x) / dx : dx < 0 ? (ax0 - x) / dx : Infinity;
        const ty = dy > 0 ? (ay1 - y) / dy : dy < 0 ? (ay0 - y) / dy : Infinity;
        best = Math.min(best, tx, ty);
      }
      out.push({ a, r: best, hit, hx: x + dx * best, hy: y + dy * best });
    }
    return out;
  }

  // Is there a wall between grid cells? (cells are cell-sized squares centred on the entry grid)
  function wallSet(level) {
    const m = data()[level], key = (v) => Math.round(v * 1000) / 1000, set = new Set();
    m.walls.forEach(([x0, y0, x1, y1]) => set.add([key(x0), key(y0), key(x1), key(y1)].join(",")));
    return (x0, y0, x1, y1) => set.has([key(x0), key(y0), key(x1), key(y1)].join(",")) || set.has([key(x1), key(y1), key(x0), key(y0)].join(","));
  }

  AX.maze = { data, frame, walls, rooms, raycast, wallSet };
})(window.AX);
