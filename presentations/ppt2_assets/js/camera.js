/* =====================================================================
   CAMERA: zoom into a region of a dense slide (the "zoom tour").
   data-cam on a slide lists stops separated by "|". Each stop is
   "k: selector" (zoom at build k) or "selector" (appended after the
   slide's last build); "all" zooms back out; "@2.4" allows more than the
   default 1.9× zoom. Targets are usually .camzone boxes placed over a
   figure. Siblings that would sit half inside the viewfinder fade out,
   except elements marked .cam-keep (a figure the zone boxes sit on).
   ===================================================================== */
(function (AX) {
  "use strict";

  function stopFor(s, k, zoomOn) {
    if (!zoomOn || k < 0) return "all";
    let sel = "all";
    s._stops.forEach((st) => { if (st.k <= k) sel = st.sel; });
    return sel;
  }

  // Layout box of an element in slide coordinates (ignores reveal transforms).
  function boxOf(el, cam) {
    if (el.offsetParent) {
      let x = 0, y = 0, e = el;
      while (e && e !== cam) { x += e.offsetLeft; y += e.offsetTop; e = e.offsetParent; }
      if (e === cam) return { x, y, w: el.offsetWidth, h: el.offsetHeight };
    }
    const cr = cam.getBoundingClientRect(), r = el.getBoundingClientRect(), f = cr.width / 1920 || 1;
    return { x: (r.left - cr.left) / f, y: (r.top - cr.top) / f, w: r.width / f, h: r.height / f };
  }

  function to(s, k, instant, zoomOn) {
    const cam = s._cam, spot = s._spot;
    const sel = stopFor(s, k, zoomOn);
    if (sel === s._camSel && !instant) return;
    s._camSel = sel;
    if (instant) { cam.style.transition = spot.style.transition = "none"; }
    let maxZ = 1.9, q = sel;
    const zm = q.match(/^(.*?)\s*@([\d.]+)\s*$/);
    if (zm) { q = zm[1]; maxZ = +zm[2]; }
    const targets = sel === "all" ? [] : Array.from(cam.querySelectorAll(q));
    if (!targets.length) {
      cam.style.transform = "";
      s.classList.remove("zoomed");
    } else {
      let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      targets.forEach((t) => {
        const b = boxOf(t, cam);
        x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y); x1 = Math.max(x1, b.x + b.w); y1 = Math.max(y1, b.y + b.h);
      });
      const pad = 26;
      x0 -= pad; y0 -= pad; x1 += pad; y1 += pad;
      const w = x1 - x0, h = y1 - y0;
      // frame the region in the band above the caption line
      const AX_ = 960, AY = 450, AW = 1920 * 0.9, AH = 760;
      // the whole viewfinder stays on screen, above the caption and chrome
      const SL = 28, ST = 28, SR = 1920 - 28, SB = 1080 - 190;
      const z = Math.max(0.5, Math.min(Math.max(1, Math.min(maxZ, AW / w, AH / h)), (SR - SL) / w, (SB - ST) / h));
      let tx = AX_ - (x0 + w / 2) * z, ty = AY - (y0 + h / 2) * z;
      tx = Math.min(0, Math.max(1920 - 1920 * z, tx));
      ty = Math.min(0, Math.max(1080 - 1080 * z, ty));
      tx = Math.min(SR - (x0 + w) * z, Math.max(SL - x0 * z, tx));
      ty = Math.min(SB - (y0 + h) * z, Math.max(ST - y0 * z, ty));
      cam.style.transform = `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) scale(${z.toFixed(4)})`;
      spot.style.left = x0 + "px"; spot.style.top = y0 + "px";
      spot.style.width = w + "px"; spot.style.height = h + "px";
      s.classList.add("zoomed");
    }
    cam.querySelectorAll(".cam-off").forEach((e) => e.classList.remove("cam-off"));
    if (targets.length) {
      const keep = new Set(targets);
      keep.forEach((t) => {
        for (let e = t; e && e !== cam; e = e.parentElement) {
          for (const sib of e.parentElement.children) {
            if (sib === e || sib === spot || sib.classList.contains("cam-keep") || sib.classList.contains("camzone")) continue;
            if ([...keep].some((k) => sib === k || sib.contains(k) || k.contains(sib))) continue;
            sib.classList.add("cam-off");
          }
        }
      });
    }
    if (instant) requestAnimationFrame(() => requestAnimationFrame(() => { cam.style.transition = spot.style.transition = ""; }));
  }

  AX.camera = { to, stopFor };
})(window.AX);
