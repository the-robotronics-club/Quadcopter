/* =====================================================================
   PANELS outside the stage: overview grid (O), help (H / ?), speaker
   notes (N) and the toast. deck.js passes its context in setup().
   ===================================================================== */
(function (AX) {
  "use strict";
  let ctx, ov, help, notes, toastEl, toastT, clockT, t0 = Date.now();

  function setup(c) {
    ctx = c;
    ov = document.createElement("div");
    ov.className = "overview";
    ov.setAttribute("role", "dialog");
    ov.setAttribute("aria-label", "Slide overview");
    ov.innerHTML = `<h3>OVERVIEW · CLICK A SLIDE · ESC TO CLOSE</h3><div class="grid"></div>`;
    help = document.createElement("div");
    help.className = "help";
    help.setAttribute("role", "dialog");
    help.innerHTML = `<h4>KEYS</h4>
      <kbd>→</kbd><kbd>Space</kbd>next step / slide<br>
      <kbd>←</kbd>previous step / slide<br>
      <kbd>Home</kbd><kbd>End</kbd>first / last slide<br>
      <kbd>7</kbd><kbd>↵</kbd>jump to slide 7<br>
      <kbd>F</kbd>fullscreen &nbsp; <kbd>O</kbd>overview<br>
      <kbd>N</kbd>speaker notes &nbsp; <kbd>Z</kbd>zoom tour on / off<br>
      <kbd>I</kbd>hidden slides (backup wiring, team checklist) on / off<br>
      <kbd>H</kbd><kbd>?</kbd>this help &nbsp; <kbd>Esc</kbd>close
      <p>Click: right ¾ of the screen = next, left ¼ = back. Swipe on touch screens.
      Deep link: #slide.step (e.g. #6.3). ?static shows every slide complete, without motion.</p>`;
    notes = document.createElement("div");
    notes.className = "notes-panel";
    notes.setAttribute("aria-live", "polite");
    notes.innerHTML = `<div class="nt"><h5>Speaker notes</h5><div class="nb"></div></div>
      <div class="side"><b class="pos"></b><span class="bd"></span><div class="nx"></div><div class="clock"></div></div>`;
    toastEl = document.createElement("div");
    toastEl.className = "toast";
    document.body.append(ov, help, notes, toastEl);
  }

  function toast(t) {
    toastEl.textContent = t; toastEl.classList.add("show");
    clearTimeout(toastT); toastT = setTimeout(() => toastEl.classList.remove("show"), 1400);
  }

  const overviewOpen = () => ov.classList.contains("open");
  function toggleOverview(open) {
    if (!open) { ov.classList.remove("open"); return; }
    const grid = ov.querySelector(".grid");
    grid.innerHTML = "";
    ctx.slides.forEach((s, i) => {
      if (i > ctx.last()) return;
      const th = document.createElement("div");
      th.className = "th"; th.tabIndex = 0;
      const inner = document.createElement("div");
      inner.className = "inner";
      const c = s.cloneNode(true);
      c.classList.add("active", "final");
      c.classList.remove("before", "zoomed", "leaving", "snap");
      c.style.cssText = "transition:none";
      c.querySelectorAll("[id]").forEach((el) => el.removeAttribute("id"));
      c.querySelectorAll("video").forEach((v) => { const im = document.createElement("img"); im.src = v.poster; im.alt = ""; v.replaceWith(im); });
      const cc = c.querySelector(".cam");
      if (cc) { cc.style.transform = ""; cc.style.transition = "none"; }
      c.querySelectorAll(".cam-off").forEach((el) => el.classList.remove("cam-off"));
      c.querySelectorAll(".rv,.draw,.bar-fill,.count,.pk,.hl,[data-step]").forEach((el) => { el.classList.add("in"); el.style.transition = "none"; });
      c.querySelectorAll(".count").forEach((el) => { el.textContent = (+el.dataset.to).toFixed(+(el.dataset.dec || 0)); });
      c.querySelectorAll("[data-only]").forEach((p) => { p.style.transition = "none"; p.classList.toggle("in", +p.dataset.only === s._origMax); });
      c.querySelectorAll("[data-until]").forEach((p) => { p.style.transition = "none"; p.classList.toggle("in", s._origMax < +p.dataset.until); });
      const bg = document.createElement("div");
      bg.style.cssText = "position:absolute;inset:0;background:var(--paper)";
      inner.append(bg, c);
      th.append(inner);
      th.insertAdjacentHTML("beforeend", `<span class="n">${ctx.lab(i)}<i>${AX.esc(s.dataset.title || "")}</i></span>`);
      const pick = () => { toggleOverview(false); ctx.go(i, 0); };
      th.addEventListener("click", pick);
      th.addEventListener("keydown", (e) => { if (e.key === "Enter") pick(); });
      grid.append(th);
    });
    ov.classList.add("open");
    requestAnimationFrame(() => {
      ov.querySelectorAll(".th").forEach((th, i) => {
        th.classList.toggle("cur", i === ctx.index());
        th.querySelector(".inner").style.transform = `scale(${th.clientWidth / 1920})`;
      });
      const cur = ov.querySelector(".th.cur");
      if (cur) cur.focus({ preventScroll: false });
    });
  }

  const helpOpen = () => help.classList.contains("open");
  const toggleHelp = (on) => help.classList.toggle("open", on);

  const notesOpen = () => document.body.classList.contains("notes-on");
  function toggleNotes(on) {
    document.body.classList.toggle("notes-on", on);
    clearInterval(clockT);
    if (on) { clockT = setInterval(tickClock, 1000); tickClock(); }
  }
  function tickClock() {
    const s = Math.floor((Date.now() - t0) / 1000);
    notes.querySelector(".clock").textContent = `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")} elapsed`;
  }
  function updateNotes(i, k) {
    const s = ctx.slides[i], nx = ctx.slides[i + 1];
    notes.querySelector(".nb").innerHTML = s._notes || "<em>No notes for this slide.</em>";
    notes.querySelector(".pos").textContent = `${ctx.lab(i)} · ${s.dataset.title || ""}`;
    notes.querySelector(".bd").textContent = s._max ? `step ${k} of ${s._max}` : "single step";
    notes.querySelector(".nx").textContent = nx && i + 1 <= ctx.last() ? `next → ${nx.dataset.title || ""}` : "end of deck";
  }

  AX.panels = { setup, toast, toggleOverview, overviewOpen, toggleHelp, helpOpen, toggleNotes, notesOpen, updateNotes };
})(window.AX);
