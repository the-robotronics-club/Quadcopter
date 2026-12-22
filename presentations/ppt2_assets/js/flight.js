/* =====================================================================
   FLIGHT: the slide transition. Every slide owns a room on a large maze
   plan. Moving forward, the view pulls up off the current slide, the
   drone flies the corridors (an L-shaped route) to the next slide's
   room with its LiDAR sweeping, a scan ring pings on landing, and the
   view dives into the new slide. Forward only, inside the main deck,
   never with ?static or reduced motion.
   ===================================================================== */
(function (AX) {
  "use strict";
  const SPACE = 2700;
  const spot = (i) => ({ x: i * SPACE, y: Math.round(820 * Math.sin(i * 1.15)) });
  const legs = (A, B) => { const mx = (A.x + B.x) / 2; return [[A.x, A.y], [mx, A.y], [mx, B.y], [B.x, B.y]]; };
  const TILE = 2048;
  let ctx, flyer, fMap, fWorld, fTop, fDrone, fScan, fRing, fHud, fPads, flight = null;

  function setup(c) {
    ctx = c;
    const { stage, slides, lab } = c;
    const pads = slides.map((s, i) => {
      if (s.classList.contains("internal")) return "";
      const P = spot(i), t = s.dataset.title || "";
      return `<div class="fw-pad" data-i="${i}" style="left:${P.x - 960}px;top:${P.y - 540}px">
        <span class="fw-lbl"><b>${lab(i)}</b>${AX.esc(t)}</span></div>`;
    }).join("");
    let route = "";
    for (let i = 0; i + 1 < c.MAIN; i++) {
      const L = legs(spot(i), spot(i + 1));
      route += (i ? "" : `M${L[0][0]} ${L[0][1]}`) + L.slice(1).map((p) => ` L${p[0]} ${p[1]}`).join("");
    }
    flyer = document.createElement("div");
    flyer.className = "flyer";
    flyer.setAttribute("aria-hidden", "true");
    flyer.innerHTML = `<div class="fly-map"></div>
      <div class="fly-world"><svg class="fw-route" style="overflow:visible;position:absolute" width="1" height="1"><path d="${route}"/></svg>${pads}</div>
      <div class="fly-top"><div class="fly-ring"></div><div class="fly-scan"><i></i></div>
      <div class="fly-drone">${AX.uavSvg({ ducts: true })}</div>
      <div class="fly-hud"><i></i><span class="fh-to"></span></div></div>`;
    stage.prepend(flyer);
    fMap = flyer.querySelector(".fly-map"); fWorld = flyer.querySelector(".fly-world");
    fTop = flyer.querySelector(".fly-top"); fDrone = flyer.querySelector(".fly-drone");
    fScan = flyer.querySelector(".fly-scan"); fRing = flyer.querySelector(".fly-ring");
    fHud = flyer.querySelector(".fh-to"); fPads = flyer.querySelectorAll(".fw-pad");
    if (!AX.STATIC && !AX.RM) setTimeout(paintMap, 300);
  }

  /* The ground: a seamless maze plan carved on a torus (so the tile repeats
     without seams): 16 × 16 cells, some 2 × 2 rooms, a few loops. */
  function paintMap() {
    const S = TILE, N = 16, C = S / N, rnd = AX.rng(11);
    const cv = document.createElement("canvas");
    cv.width = cv.height = S;
    const g = cv.getContext("2d");
    const md = (v) => ((v % N) + N) % N;
    g.fillStyle = "#eef1e8"; g.fillRect(0, 0, S, S);
    g.strokeStyle = "rgba(201,208,195,.6)"; g.lineWidth = 2;
    g.beginPath();
    for (let v = 0; v <= S; v += C / 2) { g.moveTo(v, 0); g.lineTo(v, S); g.moveTo(0, v); g.lineTo(S, v); }
    g.stroke();
    // rooms
    const owner = new Map(), rooms = [];
    for (let t = 0; t < 400 && rooms.length < 12; t++) {
      const c0 = Math.floor(rnd() * N), r0 = Math.floor(rnd() * N);
      let free = true;
      for (let i = -1; i < 3 && free; i++) for (let j = -1; j < 3; j++) if (owner.has(md(c0 + i) + "," + md(r0 + j))) { free = false; break; }
      if (!free) continue;
      for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) owner.set(md(c0 + i) + "," + md(r0 + j), rooms.length);
      rooms.push([c0, r0]);
    }
    // depth-first maze on the torus
    const open = new Set(), key = (a, b) => (a < b ? a + "|" + b : b + "|" + a);
    const id = (c, r) => md(c) + "," + md(r);
    const seen = new Set([id(0, 0)]), stack = [[0, 0]];
    while (stack.length) {
      const [c, r] = stack[stack.length - 1];
      const nb = [[c + 1, r], [c - 1, r], [c, r + 1], [c, r - 1]].map(([a, b]) => [md(a), md(b)]).filter(([a, b]) => !seen.has(id(a, b)));
      if (!nb.length) { stack.pop(); continue; }
      const nx = nb[Math.floor(rnd() * nb.length)];
      open.add(key(id(c, r), id(nx[0], nx[1]))); seen.add(id(nx[0], nx[1])); stack.push(nx);
    }
    for (let t = 0; t < 22; t++) {
      const c = Math.floor(rnd() * N), r = Math.floor(rnd() * N);
      if (rnd() < .5) open.add(key(id(c, r), id(c + 1, r))); else open.add(key(id(c, r), id(c, r + 1)));
    }
    rooms.forEach(([c, r]) => {
      open.add(key(id(c, r), id(c + 1, r))); open.add(key(id(c, r + 1), id(c + 1, r + 1)));
      open.add(key(id(c, r), id(c, r + 1))); open.add(key(id(c + 1, r), id(c + 1, r + 1)));
    });
    const wrapRect = (x, y, w, h) => { for (const dx of [0, -S]) for (const dy of [0, -S]) g.fillRect(x + dx, y + dy, w, h); };
    g.fillStyle = "#e2efd2";
    rooms.forEach(([c, r]) => wrapRect(c * C + 6, r * C + 6, 2 * C - 12, 2 * C - 12));
    // walls
    g.strokeStyle = "#5b665d"; g.lineWidth = 10; g.lineCap = "square";
    const seg = (x0, y0, x1, y1) => {
      for (const dx of [0, S, -S]) for (const dy of [0, S, -S]) {
        if (Math.max(x0, x1) + dx < -10 || Math.min(x0, x1) + dx > S + 10 || Math.max(y0, y1) + dy < -10 || Math.min(y0, y1) + dy > S + 10) continue;
        g.beginPath(); g.moveTo(x0 + dx, y0 + dy); g.lineTo(x1 + dx, y1 + dy); g.stroke();
      }
    };
    for (let c = 0; c < N; c++) for (let r = 0; r < N; r++) {
      if (!open.has(key(id(c, r), id(c + 1, r)))) seg((c + 1) * C, r * C, (c + 1) * C, (r + 1) * C);
      if (!open.has(key(id(c, r), id(c, r + 1)))) seg(c * C, (r + 1) * C, (c + 1) * C, (r + 1) * C);
    }
    flyer.style.setProperty("--map", `url(${cv.toDataURL("image/jpeg", 0.88)})`);
  }

  // Point and heading at fraction p of an L-shaped route.
  function along(L, p) {
    const lens = [], total = L.slice(1).reduce((a, q, i) => { const l = Math.hypot(q[0] - L[i][0], q[1] - L[i][1]); lens.push(l); return a + l; }, 0) || 1;
    let s = Math.max(0, Math.min(1, p)) * total;
    for (let i = 0; i < lens.length; i++) {
      if (s <= lens[i] || i === lens.length - 1) {
        const f = lens[i] ? Math.min(1, s / lens[i]) : 0;
        return { x: L[i][0] + (L[i + 1][0] - L[i][0]) * f, y: L[i][1] + (L[i + 1][1] - L[i][1]) * f };
      }
      s -= lens[i];
    }
    return { x: L[L.length - 1][0], y: L[L.length - 1][1] };
  }

  function end() { if (flight) flight.end(); }

  function fly(from, to) {
    const { stage, slides, lab, MAIN } = ctx;
    if (flight) flight.end();
    const D = 1500;
    const iF = slides.indexOf(from), iT = slides.indexOf(to);
    const A = spot(iF), B = spot(iT), L = legs(A, B);
    const dist = Math.hypot(B.x - A.x, B.y - A.y);
    const zm = Math.max(0.05, 0.3 * Math.min(1, 3200 / dist));       // long jumps fly higher
    const smooth = (a, b, t) => { const x = Math.max(0, Math.min(1, (t - a) / (b - a))); return x * x * (3 - 2 * x); };
    const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
    stage.classList.add("flying");
    from.classList.add("leaving");
    fPads.forEach((p) => { const i = +p.dataset.i; p.classList.toggle("tgt", i === iT); p.classList.toggle("src", i === iF); });
    fHud.textContent = `${lab(iT)} / ${String(MAIN).padStart(2, "0")} · ${to.dataset.title || ""}`;
    const f = { done: false };
    let lastHead = 0;
    const place = (el, P, c, z) => {
      if (z > 0.999) { el.style.transform = ""; el.style.borderRadius = el.style.boxShadow = ""; return; }
      const k = (1 - z) / (1 - zm);
      el.style.transform = `translate(${(P.x - 960 - c.x) * z + 960}px, ${(P.y - 540 - c.y) * z + 540}px) scale(${z})`;
      el.style.borderRadius = `${Math.min(1, k * 3) * 36}px`;
      el.style.boxShadow = `0 ${60 * k}px ${120 * k}px rgba(20,32,14,${0.4 * Math.min(1, k * 2)}), 0 0 0 ${14 * Math.min(1, k * 3)}px rgba(134,207,63,.9)`;
    };
    const frame = (t) => {
      const up = smooth(0, 0.3, t), down = smooth(0.7, 1, t);
      const z = Math.exp(Math.log(zm) * (up - down));                  // zoom out, hold, dive in
      const pc = ease(smooth(0.16, 0.84, t)), pd = ease(smooth(0.12, 0.78, t));
      const c = { x: A.x + (B.x - A.x) * pc, y: A.y + (B.y - A.y) * pc };   // camera: straight line
      const d = along(L, pd);                                             // drone: along the corridors
      const ahead = along(L, Math.min(1, pd + 0.06)), behind = along(L, Math.max(0, pd - 0.02));
      if (Math.hypot(ahead.x - behind.x, ahead.y - behind.y) > 1) lastHead = Math.atan2(ahead.y - behind.y, ahead.x - behind.x) * 180 / Math.PI;
      place(from, A, c, z); place(to, B, c, z);
      to.style.opacity = smooth(0.6, 0.76, t);
      fWorld.style.transform = `translate(${960 - c.x * z}px, ${540 - c.y * z}px) scale(${z})`;
      fMap.style.backgroundSize = `${TILE * z * 1.6}px`;
      fMap.style.backgroundPosition = `${960 - c.x * z * 1.6}px ${540 - c.y * z * 1.6}px`;
      const vis = smooth(0.04, 0.2, t) * (1 - smooth(0.8, 0.94, t));
      const bob = 5 * Math.sin(t * 22);
      const ds = 0.85 + 0.7 * (1 - smooth(0.04, 0.24, t)) + 1.1 * smooth(0.78, 1, t);
      const sx = 960 + (d.x - c.x) * z, sy = 540 + (d.y - c.y) * z + bob;
      fDrone.style.opacity = vis;
      fDrone.style.transform = `translate(${sx}px, ${sy}px) rotate(${lastHead}deg) scale(${ds})`;
      fScan.style.opacity = vis * 0.9;
      fScan.style.transform = `translate(${sx}px, ${sy}px) scale(${ds})`;
      const r = smooth(0.62, 0.82, t);
      fRing.style.opacity = r > 0 && r < 1 ? 1 - r : 0;
      fRing.style.transform = `translate(${960 + (B.x - c.x) * z}px, ${540 + (B.y - c.y) * z}px) scale(${0.2 + r * 1.3 * z / zm})`;
      fTop.style.setProperty("--hud", smooth(0.15, 0.3, t) * (1 - smooth(0.72, 0.84, t)));
    };
    f.end = () => {
      if (f.done) return; f.done = true;
      from.classList.remove("leaving");
      for (const el of [from, to]) { el.style.transform = el.style.borderRadius = el.style.boxShadow = el.style.opacity = ""; }
      requestAnimationFrame(() => { if (flight === f) { stage.classList.remove("flying"); flight = null; } });
    };
    const t0 = performance.now();
    const tick = (now) => {
      if (f.done) return;
      const t = Math.min(1, (now - t0) / D);
      frame(t);
      if (t < 1) requestAnimationFrame(tick); else f.end();
    };
    frame(0);
    requestAnimationFrame(tick);
    flight = f;
    return D;
  }

  AX.flight = { setup, fly, end, get active() { return !!flight; } };
})(window.AX);
