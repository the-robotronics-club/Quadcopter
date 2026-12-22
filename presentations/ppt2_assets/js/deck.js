/* =====================================================================
   DECK ENGINE
   - Scales the fixed 1920×1080 stage to the window (letterboxed).
   - Builds: an element with data-step="k" appears at build k (0 = on
     entry). Every .rv / .draw / .bar-fill / .count / .pk / .hl inherits k
     from its nearest [data-step]. <p data-only="k"> inside .takeaway
     shows only at build k. The state of a slide is a pure function of
     its build index, so going back restores it exactly and fast key
     presses cannot leave it half-built.
   - Navigation: → Space PgDn ↓ / ← PgUp ↑ Backspace, Home / End,
     number + Enter, click (left quarter = back), swipe. F fullscreen,
     O overview, N notes, Z zoom tour, I internal slide, H / ? help.
   - URL: #n.k deep-links slide n, build k. ?static shows every slide at
     its final build without motion; ?slide=n&build=k also works.
   - Slides with class "internal" come last and are skipped unless I is
     pressed. data-continue on a slide = it shares a figure with the
     slide before, so it cross-fades in place instead of flying.
   ===================================================================== */
(function (AX) {
  "use strict";

  const stage = document.querySelector(".deck-stage");
  const viewport = document.querySelector(".deck-viewport");
  const slides = Array.from(stage.querySelectorAll(":scope > .slide"));
  const MAIN = (() => { const k = slides.findIndex((s) => s.classList.contains("internal")); return k < 0 ? slides.length : k; })();
  const lab = (i) => (i < MAIN ? String(i + 1).padStart(2, "0") : "INT");
  const params = new URLSearchParams(location.search);
  const STATIC = AX.STATIC, RM = AX.RM;
  if (STATIC) document.documentElement.classList.add("static");
  if (RM) document.documentElement.classList.add("rm");

  let cur = -1, step = 0, showInternal = false;
  let zoomOn = !STATIC;
  try { if (localStorage.getItem("ax-zoom") === "off") zoomOn = false; } catch (e) { /* private mode */ }
  const last = () => (showInternal ? slides.length - 1 : MAIN - 1);

  /* === PREPARE SLIDES: notes out, camera layer in, captions outside the camera === */
  slides.forEach((s) => {
    const notes = s.querySelector(":scope > aside.notes");
    s._notes = notes ? notes.innerHTML.trim() : "";
    if (notes) notes.remove();
    const cam = document.createElement("div");
    cam.className = "cam";
    while (s.firstChild) cam.appendChild(s.firstChild);
    const spot = document.createElement("div");
    spot.className = "cam-spot";
    cam.appendChild(spot);
    s.appendChild(cam);
    cam.querySelectorAll(":scope > .takeaway").forEach((t) => s.appendChild(t));
    if (!s.classList.contains("cover")) {
      s.insertAdjacentHTML("beforeend", `<div class="brand" aria-hidden="true"><i class="nidar"></i><em class="sep"></em><b>AeroXMD</b><span>N2621827</span></div>`);
    }
    s._cam = cam; s._spot = spot;
  });

  // Embedded videos: a large play button over the poster; hidden while playing.
  document.querySelectorAll("figure.vid").forEach((f) => {
    const v = f.querySelector("video");
    if (!v) return;
    const btn = document.createElement("button");
    btn.className = "vplay"; btn.type = "button"; btn.setAttribute("aria-label", "Play video");
    btn.addEventListener("click", (e) => { e.stopPropagation(); v.play(); });
    f.appendChild(btn);
    const sync = () => f.classList.toggle("playing", !v.paused && !v.ended);
    ["play", "pause", "ended"].forEach((ev) => v.addEventListener(ev, sync));
  });

  // Plain-text status tags (content slides) get their visual class.
  stage.querySelectorAll(".tag").forEach((t) => {
    const c = AX.statusClass(t.textContent);
    t.classList.add("st"); if (c) t.classList.add(c);
  });

  buildBackdrop();

  /* === STEP BOOKKEEPING === */
  const ITEMS = ".rv, .draw, .bar-fill, .count, .pk, .hl, [data-step], [data-only], [data-until], .takeaway > p";
  slides.forEach((s) => {
    // builds come from data-step; captions count too, except on data-cap-exact
    // slides, where captions past the last build belong to zoom stops
    let max = 0;
    s.querySelectorAll(s.hasAttribute("data-cap-exact") ? "[data-step]" : "[data-step],[data-only]").forEach((el) => {
      max = Math.max(max, +(el.dataset.step || el.dataset.only || 0));
    });
    s._origMax = max;
    s._stops = [];
    let lastK = max;
    (s.dataset.cam || "").split("|").map((t) => t.trim()).filter(Boolean).forEach((t) => {
      const m = t.match(/^(\d+)\s*:\s*(.+)$/);
      const k = m ? +m[1] : lastK + 1;
      s._stops.push({ k, sel: (m ? m[2] : t).trim() });
      lastK = Math.max(lastK, k);
    });
    s._camMax = lastK;
    s._max = zoomOn ? s._camMax : s._origMax;
    s._items = Array.from(s.querySelectorAll(ITEMS)).map((el) => {
      const host = el.closest("[data-step]");
      return { el, k: host ? +host.dataset.step : 0, only: el.dataset.only != null ? +el.dataset.only : null,
        until: el.dataset.until != null ? +el.dataset.until : null };
    });
  });

  /* === SCALE STAGE TO WINDOW (leaving room for the notes panel) === */
  function fit() {
    const w = window.innerWidth;
    const h = window.innerHeight * (AX.panels.notesOpen() ? 0.72 : 1);
    const s = Math.min(w / 1920, h / 1080);
    const x = (w - 1920 * s) / 2, y = (h - 1080 * s) / 2;
    stage.style.transform = `translate(${x}px, ${y}px) scale(${s})`;
  }

  /* === RENDER A SLIDE AT A BUILD === */
  function apply(s, k, instant) {
    s.dataset.build = k;
    const capK = s.hasAttribute("data-cap-exact") ? k : Math.min(k, s._origMax);
    s._items.forEach(({ el, k: need, only, until }) => {
      // data-step = from click k on; data-only = at click k only; data-until = hidden from click k on
      const on = only != null ? only === capK : need <= k && (until == null || k < until);
      if (instant) el.style.transitionDelay = "0s";
      if (on && !el.classList.contains("in")) {
        el.classList.add("in");
        if (el.classList.contains("count")) countUp(el, instant);
      } else if (!on && el.classList.contains("in")) {
        el.classList.remove("in");
      }
      if (instant) requestAnimationFrame(() => (el.style.transitionDelay = ""));
    });
    s.classList.toggle("final", k >= s._origMax);
    AX.camera.to(s, k, instant, zoomOn);
    s.dispatchEvent(new CustomEvent("build", { detail: k }));
  }

  // Apply without any transition (used when going back, so the earlier state returns exactly).
  function snap(s, k) {
    s.classList.add("snap");
    apply(s, k, true);
    void s.offsetWidth;
    requestAnimationFrame(() => s.classList.remove("snap"));
  }

  // SMIL packets run only on the visible slide.
  function animate(s, on) {
    s.querySelectorAll("svg").forEach((v) => {
      if (!v.pauseAnimations) return;
      if (on && !RM && !STATIC) v.unpauseAnimations(); else v.pauseAnimations();
    });
  }

  let resetT = new Map(), xfadeT;
  function go(n, k, opts = {}) {
    n = Math.max(0, Math.min(last(), n));
    const target = slides[n];
    k = k == null ? 0 : Math.max(0, Math.min(target._max, k));
    if (n === cur) {
      const back = k < step;
      step = k;
      if (back) snap(target, k); else apply(target, k);
      ui();
      return;
    }
    const prevS = slides[cur], from = cur;
    AX.flight.end();
    if (prevS) prevS.querySelectorAll("video").forEach((v) => v.pause());
    const forward = !!prevS && n > from;
    const cont = forward && n === from + 1 && target.hasAttribute("data-continue");
    const fly = forward && !cont && n < MAIN && !STATIC && !opts.instant && !RM;
    if (fly) stage.classList.add("flying");
    clearTimeout(xfadeT);
    stage.classList.toggle("xfade", cont);
    if (cont) xfadeT = setTimeout(() => stage.classList.remove("xfade"), 900);
    slides.forEach((s, i) => {
      s.classList.toggle("before", i < n);
      s.classList.toggle("active", i === n);
    });
    if (prevS) {
      // reset the slide we left once it is out of sight, so re-entry replays
      const p = prevS;
      clearTimeout(resetT.get(p));
      resetT.set(p, setTimeout(() => { if (slides[cur] !== p) { apply(p, -1, true); animate(p, false); } }, fly ? 2500 : 900));
    }
    clearTimeout(resetT.get(target));
    cur = n; step = k;
    stage.classList.toggle("on-cover", target.classList.contains("cover"));
    stage.classList.toggle("bare", target.hasAttribute("data-bare"));
    animate(target, true);
    if (STATIC || opts.instant) {
      apply(target, k, true);
    } else if (!forward && prevS) {
      snap(target, k);                     // going back: the slide returns exactly as it was left
    } else {
      apply(target, -1, true);
      const D = fly ? AX.flight.fly(prevS, target) : 0;
      const kk = k;
      setTimeout(() => { if (slides[cur] === target && step === kk) apply(target, kk); }, fly ? D * 0.74 : 40);
    }
    ui();
  }

  function next() {
    if (step < slides[cur]._max) go(cur, step + 1);
    else if (cur < last()) go(cur + 1, 0);
  }
  function prev() {
    if (step > 0) go(cur, step - 1);
    else if (cur > 0) go(cur - 1, slides[cur - 1]._max);
  }

  /* === CHROME: counter, build dots, progress, section === */
  const chrome = stage.querySelector(".chrome");
  function ui() {
    const s = slides[cur];
    chrome.querySelector(".count").innerHTML = cur < MAIN
      ? `<b>${lab(cur)}</b> <span>/</span> ${String(MAIN).padStart(2, "0")}`
      : `<span class="int">${s.classList.contains("backup") ? "BACKUP" : "INTERNAL"}</span>`;
    chrome.querySelector(".sect").textContent = s.dataset.section || "";
    const frac = Math.min(1, (cur + (s._max ? (step + 1) / (s._max + 1) : 1)) / MAIN);
    chrome.querySelector(".bar i").style.transform = `scaleX(${frac})`;
    chrome.querySelector(".steps").innerHTML = s._max
      ? Array.from({ length: s._max + 1 }, (_, i) => `<i class="${i <= step ? "on" : ""}${i > s._origMax ? " cam" : ""}"></i>`).join("") : "";
    const pos = document.querySelector(".ui .pos");
    if (pos) pos.textContent = cur < MAIN ? `${cur + 1} / ${MAIN}` : slides[cur].classList.contains("backup") ? "backup" : "internal";
    if (!STATIC) history.replaceState(null, "", `#${cur + 1}${step ? "." + step : ""}`);
    document.title = `${cur < MAIN ? `${cur + 1}/${MAIN}` : s.classList.contains("backup") ? "BACKUP" : "INTERNAL"} · ${s.dataset.title || ""} · AirMouse PR2 · AeroXMD`;
    AX.panels.updateNotes(cur, step);
  }

  /* === COUNT-UP NUMBERS === */
  function countUp(el, instant) {
    const to = parseFloat(el.dataset.to), dec = +(el.dataset.dec || 0);
    const fmt = (v) => (el.dataset.sep === "," ? Number(v.toFixed(dec)).toLocaleString("en-US", { minimumFractionDigits: dec }) : v.toFixed(dec));
    if (instant || STATIC || RM) { el.textContent = fmt(to); return; }
    const from = parseFloat(el.dataset.from || 0), dur = +(el.dataset.dur || 1400);
    const delay = parseFloat(getComputedStyle(el).getPropertyValue("--d")) || 0;
    const t0 = performance.now() + delay;
    el.textContent = fmt(from);
    (function tick(t) {
      const p = Math.min(1, Math.max(0, (t - t0) / dur)), e = 1 - Math.pow(1 - p, 4);
      el.textContent = fmt(from + (to - from) * e);
      if (p < 1 && el.classList.contains("in")) requestAnimationFrame(tick);
      else if (el.classList.contains("in")) el.textContent = fmt(to);
    })(performance.now());
  }

  /* === MODES === */
  function setZoom(on) {
    zoomOn = on;
    try { localStorage.setItem("ax-zoom", on ? "on" : "off"); } catch (e) { /* ignore */ }
    slides.forEach((s) => { s._max = on ? s._camMax : s._origMax; s._camSel = null; });
    AX.panels.toast(on ? "Zoom tour on" : "Zoom tour off");
    go(cur, Math.min(step, slides[cur]._max));
    AX.camera.to(slides[cur], step, false, zoomOn);
    ui();
  }
  function setInternal(on) {
    showInternal = on;
    AX.panels.toast(on ? "Hidden slides shown (press I to hide)" : "Hidden slides hidden");
    if (!on && cur >= MAIN) go(MAIN - 1, slides[MAIN - 1]._max, { instant: true });
    else ui();
  }
  function toggleFull() {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
    else document.exitFullscreen?.();
  }
  function toggleNotes() { AX.panels.toggleNotes(!AX.panels.notesOpen()); fit(); }

  /* === INPUT === */
  let numBuf = "", numT;
  document.addEventListener("keydown", (e) => {
    if (e.target.closest && e.target.closest("input,textarea,select")) return;
    // A focused video keeps Space/Enter (play, pause); arrow keys still change slides.
    if (e.target.closest && e.target.closest("video") && (e.key === " " || e.key === "Enter")) return;
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const k = e.key;
    if (AX.panels.overviewOpen()) {
      if (k === "Escape" || k === "o" || k === "O") { AX.panels.toggleOverview(false); e.preventDefault(); }
      return;
    }
    if (k === "Escape") { AX.panels.toggleHelp(false); return; }
    if (["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"].includes(k)) {
      if (k === "Enter" && numBuf) { go(+numBuf - 1, 0); numBuf = ""; }
      else next();
      e.preventDefault();
    } else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(k)) { prev(); e.preventDefault(); }
    else if (k === "Home") { go(0, 0); e.preventDefault(); }
    else if (k === "End") { go(last(), slides[last()]._max); e.preventDefault(); }
    else if (k === "f" || k === "F") toggleFull();
    else if (k === "z" || k === "Z") setZoom(!zoomOn);
    else if (k === "o" || k === "O") AX.panels.toggleOverview(true);
    else if (k === "n" || k === "N") toggleNotes();
    else if (k === "i" || k === "I") setInternal(!showInternal);
    else if (k === "h" || k === "H" || k === "?") AX.panels.toggleHelp(!AX.panels.helpOpen());
    else if (/^[0-9]$/.test(k)) { numBuf += k; clearTimeout(numT); numT = setTimeout(() => (numBuf = ""), 1500); }
  });

  viewport.addEventListener("click", (e) => {
    if (e.target.closest("a, button, .ui, video")) return;
    if (e.clientX < window.innerWidth * 0.25) prev(); else next();
  });
  let tx = null;
  viewport.addEventListener("touchstart", (e) => { tx = e.touches[0].clientX; }, { passive: true });
  viewport.addEventListener("touchend", (e) => {
    if (tx == null) return;
    const dx = e.changedTouches[0].clientX - tx;
    if (Math.abs(dx) > 40) (dx < 0 ? next : prev)();
    tx = null;
  });

  // Hover-revealed control bar (hidden while presenting)
  const bar = document.querySelector(".ui");
  let hideT;
  document.addEventListener("mousemove", (e) => {
    if (e.clientY < window.innerHeight - 140 && !bar.matches(":hover")) { bar.classList.remove("show"); return; }
    bar.classList.add("show");
    clearTimeout(hideT);
    hideT = setTimeout(() => { if (!bar.matches(":hover")) bar.classList.remove("show"); }, 2200);
  });
  bar.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    e.stopPropagation();
    ({ prev, next, full: toggleFull, grid: () => AX.panels.toggleOverview(true), notes: toggleNotes,
      help: () => AX.panels.toggleHelp(!AX.panels.helpOpen()) })[b.dataset.act]();
  });

  /* === SHARED BACKDROP: faint survey contours and corner shards === */
  function buildBackdrop() {
    const svg = stage.querySelector(".backdrop svg");
    if (!svg) return;
    const rnd = AX.rng(7);
    let out = "";
    [[1720, 980, 14, 0.06], [180, 140, 9, 0.05], [1580, 120, 6, 0.04]].forEach(([cx, cy, rings, op]) => {
      const ph = Array.from({ length: 5 }, () => rnd() * Math.PI * 2);
      for (let r = 1; r <= rings; r++) {
        const base = r * 46;
        let d = "";
        for (let a = 0; a <= 64; a++) {
          const t = (a / 64) * Math.PI * 2;
          const wob = 1 + 0.13 * Math.sin(3 * t + ph[0] + r * 0.18) + 0.07 * Math.sin(5 * t + ph[1] - r * 0.11) + 0.04 * Math.sin(2 * t + ph[2]);
          d += (a ? "L" : "M") + (cx + Math.cos(t) * base * wob * 1.25).toFixed(1) + " " + (cy + Math.sin(t) * base * wob * 0.85).toFixed(1);
        }
        out += `<path d="${d}Z" fill="none" stroke="#3a8a17" stroke-opacity="${(op * (1 - r / (rings + 4))).toFixed(3)}" stroke-width="1.4"/>`;
      }
    });
    svg.innerHTML = out +
      `<path d="M0 0 L250 0 L0 118 Z" fill="#86cf3f" opacity=".22"/><path d="M0 0 L130 0 L0 62 Z" fill="#3a8a17" opacity=".22"/>` +
      `<path d="M1920 1080 L1920 930 L1760 1080 Z" fill="#86cf3f" opacity=".22"/>`;
  }

  /* === START === */
  const ctx = { stage, slides, MAIN, lab, last, go, index: () => cur };
  AX.panels.setup(ctx);
  AX.flight.setup(ctx);
  window.addEventListener("resize", fit);
  document.addEventListener("fullscreenchange", fit);
  fit();
  const m = location.hash.match(/^#(\d+)(?:\.(\d+))?/);
  let startN = m ? +m[1] - 1 : 0, startK = m && m[2] ? +m[2] : 0;
  if (params.has("slide")) startN = +params.get("slide") - 1;
  if (params.has("build")) startK = +params.get("build");
  if (STATIC) startK = 99;
  if (startN >= MAIN) showInternal = true;
  slides.forEach((s) => animate(s, false));
  // fonts first, so camera boxes and wrapped text are measured with the real metrics
  const start = () => go(startN, startK, { instant: STATIC || startK > 0 });
  (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(start);
  // a #slide.step typed into the address bar while the deck is open
  window.addEventListener("hashchange", () => {
    const h = location.hash.match(/^#(\d+)(?:\.(\d+))?/);
    if (!h) return;
    const n = +h[1] - 1, k = h[2] ? +h[2] : 0;
    if (n >= MAIN && !showInternal) showInternal = true;
    if (n !== cur || k !== step) go(n, k, { instant: true });
  });
  AX.deck = { go, next, prev, setZoom, setInternal, get index() { return cur; }, get build() { return step; }, slides, MAIN };
})(window.AX);
