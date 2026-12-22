/* =====================================================================
   DIAGRAM: zones, nodes and edges for architecture-style figures.
   Every piece is an SVG <g data-step="k">, so it follows the build
   system: nodes rise in, edges draw on (pathLength = 1), arrowheads and
   labels fade in after the stroke, and packets (SMIL animateMotion)
   travel the edge once it is drawn. Packets pause on hidden slides and
   are not shown with reduced motion.
   ===================================================================== */
(function (AX) {
  "use strict";
  const n = AX.n, esc = AX.esc;
  const st = (k) => (k == null ? "" : ` data-step="${k}"`);
  const sty = (o) => {
    const v = [];
    if (o.i != null) v.push(`--i:${o.i}`);
    if (o.d != null) v.push(`--d:${o.d}ms`);
    return v.length ? ` style="${v.join(";")}"` : "";
  };

  function zone(o) {
    return `<g class="zone ${o.cls || ""}"${st(o.step)}>
      <rect class="rv fade"${sty(o)} x="${o.x}" y="${o.y}" width="${o.w}" height="${o.h}" rx="20"/>
      ${o.label ? `<text class="zl rv fade"${sty({ d: (o.d || 0) + 150 })} x="${o.x + (o.lx || 20)}" y="${o.y + (o.ly || 31)}">${esc(o.label)}</text>` : ""}
      ${o.right ? `<text class="zr rv fade"${sty({ d: (o.d || 0) + 250 })} x="${o.x + o.w - 20}" y="${o.y + (o.ly || 31)}" text-anchor="end">${esc(o.right)}</text>` : ""}
    </g>`;
  }

  // Node: a rounded box with a title (mono) and one or more sub-lines.
  function node(o) {
    const subs = o.s == null ? [] : Array.isArray(o.s) ? o.s : [o.s];
    const h = o.h || 66, ty = o.ty || (subs.length ? 28 : h / 2 + 6);
    const anchor = o.center ? "middle" : "start", tx = o.center ? o.x + o.w / 2 : o.x + 16;
    return `<g class="node ${o.cls || ""}"${o.id ? ` id="${o.id}"` : ""}${st(o.step)}>
      <g class="rv ${o.rv || "scale"}"${sty(o)}>
      <rect x="${o.x}" y="${o.y}" width="${o.w}" height="${h}" rx="${o.rx || 12}"/>
      <text class="nt" x="${tx}" y="${o.y + ty}" text-anchor="${anchor}">${o.raw ? o.t : esc(o.t)}</text>
      ${subs.map((s, j) => `<text class="ns" x="${tx}" y="${o.y + ty + (o.sg || 21) + j * (o.sl || 18)}" text-anchor="${anchor}">${o.raw ? s : esc(s)}</text>`).join("")}
      ${o.extra || ""}</g></g>`;
  }

  // Edge through points; arrowhead at the last point.
  function edge(o) {
    const pts = o.pts.map((p) => p.slice());
    const a = pts[pts.length - 2], b = pts[pts.length - 1];
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
    const tip = b.slice();
    if (!o.noHead) pts[pts.length - 1] = [b[0] - ux * 9, b[1] - uy * 9];   // line stops under the arrowhead
    const d = AX.roundPath(pts, o.r == null ? 12 : o.r);
    const d0 = o.d || 0, len = AX.pathLength(pts);
    const head = o.noHead ? "" : `<path class="hd-a rv fade" style="--d:${d0 + 950}ms" d="M${n(tip[0])} ${n(tip[1])} L${n(tip[0] - ux * 14 - uy * 7)} ${n(tip[1] - uy * 14 + ux * 7)} L${n(tip[0] - ux * 14 + uy * 7)} ${n(tip[1] - uy * 14 - ux * 7)} Z"/>`;
    const label = o.label ? `<text class="el rv fade" style="--d:${d0 + 700}ms" x="${o.lx}" y="${o.ly}" text-anchor="${o.anchor || "middle"}">${o.raw ? o.label : esc(o.label)}</text>` : "";
    let packets = "";
    const count = o.packets || 0;
    if (count) {
      const dur = Math.max(1.2, len / (o.speed || 260));
      for (let i = 0; i < count; i++) {
        packets += `<circle class="pk" r="${o.pr || 6}"><animateMotion dur="${dur.toFixed(2)}s" begin="${(-(dur * i) / count).toFixed(2)}s" repeatCount="indefinite" path="${d}"/></circle>`;
      }
    }
    // dashed edges cannot use the stroke-dash draw-on, so they fade in instead
    const dashed = /(^|\s)o(\s|$)/.test(o.cls || "") || o.dashed;
    return `<g class="edge ${o.cls || ""}"${o.id ? ` id="${o.id}"` : ""}${st(o.step)}>
      <path class="ln ${dashed ? "rv fade" : "draw"}"${dashed ? "" : ' pathLength="1"'} style="--d:${d0}ms" d="${d}"/>${head}${label}${packets}</g>`;
  }

  // Small rounded label box (e.g. "local link · hardware TBD").
  function tagbox(o) {
    const w = o.w || o.text.length * 8.6 + 28;
    return `<g class="tagbox ${o.cls || ""}"${st(o.step)}><g class="rv ${o.rv || "scale"}"${sty(o)}>
      <rect x="${n(o.x - w / 2)}" y="${o.y - 15}" width="${n(w)}" height="30" rx="15"/>
      <text x="${o.x}" y="${o.y + 5}" text-anchor="middle">${esc(o.text)}</text></g></g>`;
  }

  AX.dg = { zone, node, edge, tagbox };
})(window.AX);
