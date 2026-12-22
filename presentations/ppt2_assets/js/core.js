/* =====================================================================
   AX: shared namespace for the deck (classic scripts, so the deck also
   opens from file://, where browsers block ES modules).
   Load order: core → data → components → figures → camera → flight →
   panels → deck (deck.js starts everything).
   ===================================================================== */
window.AX = window.AX || {};
(function (AX) {
  "use strict";
  const params = new URLSearchParams(location.search);
  AX.STATIC = params.has("static");
  AX.RM = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Deterministic random numbers (Park–Miller), so generated art is identical on every load.
  AX.rng = (seed) => () => ((seed = (seed * 16807) % 2147483647) / 2147483647);

  AX.esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  AX.n = (v) => (Math.round(v * 10) / 10).toString();

  // Turn a list of points into an SVG path with rounded corners.
  AX.roundPath = function (pts, r = 12) {
    if (pts.length < 3) return "M" + pts.map((p) => AX.n(p[0]) + " " + AX.n(p[1])).join(" L");
    let d = `M${AX.n(pts[0][0])} ${AX.n(pts[0][1])}`;
    for (let i = 1; i < pts.length - 1; i++) {
      const [ax, ay] = pts[i - 1], [bx, by] = pts[i], [cx, cy] = pts[i + 1];
      const l1 = Math.hypot(bx - ax, by - ay), l2 = Math.hypot(cx - bx, cy - by);
      const k = Math.min(r, l1 / 2, l2 / 2);
      const p1 = [bx - ((bx - ax) / l1) * k, by - ((by - ay) / l1) * k];
      const p2 = [bx + ((cx - bx) / l2) * k, by + ((cy - by) / l2) * k];
      d += ` L${AX.n(p1[0])} ${AX.n(p1[1])} Q${AX.n(bx)} ${AX.n(by)} ${AX.n(p2[0])} ${AX.n(p2[1])}`;
    }
    const e = pts[pts.length - 1];
    return d + ` L${AX.n(e[0])} ${AX.n(e[1])}`;
  };

  AX.pathLength = (pts) => pts.reduce((a, p, i) => (i ? a + Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) : 0), 0);

  // Status words → tag class (used for tags written as plain text in content slides).
  AX.statusClass = function (text) {
    const t = text.toUpperCase();
    if (/CONFIRM|BENCH\?/.test(t)) return "conf";
    if (/^TBD/.test(t)) return "tbd";
    if (/SIM/.test(t)) return "sim";
    if (/VALIDATED/.test(t)) return "val";
    if (/IN DEV/.test(t)) return "dev";
    if (/IMPLEMENTED/.test(t)) return "impl";
    if (/DESIGNED/.test(t)) return "des";
    if (/PROPOSED/.test(t)) return "prop";
    return "";
  };
})(window.AX);
