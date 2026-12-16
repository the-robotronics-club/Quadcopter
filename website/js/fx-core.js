/* Shared motion engine and page-wide effects. Loaded after main.js, which provides window.AX. */
(function () {
  'use strict';
  var AX = window.AX, $ = AX.$, $all = AX.$all;
  var query = window.matchMedia('(prefers-reduced-motion: reduce)');
  var TAU = Math.PI * 2;

  /* ---------- Engine: one animation frame loop; only what is on screen gets drawn ---------- */
  AX.still = function () { return query.matches || document.body.classList.contains('reduced-motion'); };
  AX.clamp = function (v, a, b) { return v < a ? a : v > b ? b : v; };
  // Move towards a target; jumps straight there under reduced motion.
  AX.ease = function (v, to, rate, dt) { return AX.still() ? to : v + (to - v) * (1 - Math.exp(-rate * dt)); };
  AX.el = function (tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  };

  var loops = [], running = false, last = 0;
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      loops.forEach(function (l) { if (l.el === e.target) l.vis = e.isIntersecting; });
    });
    kick();
  }, { rootMargin: '60px' });
  function tick(now) {
    // A frame's timestamp can precede the kick() that asked for it.
    var dt = AX.clamp((now - last) / 1000, 0, 0.05);
    last = now;
    var any = false, still = AX.still();
    loops.forEach(function (l) {
      if (!l.vis) return;
      any = true;
      l.t += still ? 0 : dt;
      l.fn(still ? 0 : dt, l.t);
    });
    running = any && !still && !document.hidden;
    if (running) requestAnimationFrame(tick);
  }
  function kick() {
    if (running || document.hidden) return;
    running = true;
    last = performance.now();
    requestAnimationFrame(tick);
  }
  // fn(dt, t) runs each frame while el is visible. Under reduced motion it runs once per kick(), with dt 0.
  AX.loop = function (el, fn) {
    var l = { el: el, fn: fn, vis: false, t: 0 };
    loops.push(l);
    io.observe(el);
    return l;
  };
  AX.kick = kick;
  document.addEventListener('visibilitychange', kick);
  query.addEventListener('change', kick);
  new MutationObserver(kick).observe(document.body, { attributes: true, attributeFilter: ['class'] });

  // Keeps a canvas at its displayed size; draw in CSS pixels.
  AX.fit = function (cv, onSize) {
    var s = { w: 0, h: 0, ctx: cv.getContext('2d') };
    function size() {
      var r = Math.min(window.devicePixelRatio || 1, 2), w = cv.clientWidth, h = cv.clientHeight;
      if (w === s.w && h === s.h) return;
      s.w = w; s.h = h;
      cv.width = Math.round(w * r); cv.height = Math.round(h * r);
      s.ctx.setTransform(r, 0, 0, r, 0, 0);
      if (onSize) onSize(s);
      kick();
    }
    new ResizeObserver(size).observe(cv);
    size();
    return s;
  };
  // Runs fn once, shortly before el scrolls into view.
  AX.near = function (el, fn, margin) {
    var o = new IntersectionObserver(function (en) {
      if (!en.some(function (e) { return e.isIntersecting; })) return;
      o.disconnect();
      fn();
    }, { rootMargin: margin || '500px' });
    o.observe(el);
  };
  AX.count = function (el, to, fmt) {
    fmt = fmt || String;
    if (AX.still() || !to) { el.textContent = fmt(to); return; }
    var t0 = performance.now();
    (function step(now) {
      var k = AX.clamp((now - t0) / 1100, 0, 1);
      el.textContent = fmt(Math.round(to * (1 - Math.pow(1 - k, 3))));
      if (k < 1) requestAnimationFrame(step);
    })(t0);
  };

  /* ---------- Hero terrain: mountain ridges as a particle cloud ---------- */
  function ridge(x, z) {
    var h = 0, a = 1, f = 0.16;
    for (var i = 0; i < 4; i++) {
      h += a * (1 - Math.abs(Math.sin(x * f + i * 1.7 + Math.sin(z * f * 0.7 + i)) * Math.cos(z * f * 0.9 - i * 2.1)));
      a *= 0.5; f *= 2.03;
    }
    return h;
  }
  function terrain() {
    var cv = $('#particles'), hero = $('#home');
    if (!cv) return;
    var s = AX.fit(cv), ptr = AX.Particles.ptr, yaw = 0, lift = 0;
    var COLS = window.innerWidth < 700 ? 64 : 150, ROWS = window.innerWidth < 700 ? 34 : 54;
    AX.loop(hero, function (dt, t) {
      var c = s.ctx, W = s.w, H = s.h;
      yaw = AX.ease(yaw, (ptr.x - 0.5) * 0.35, 3, dt);
      lift = AX.ease(lift, (ptr.y - 0.5) * 1.6, 3, dt);
      hero.style.setProperty('--px', (yaw / 0.175).toFixed(3));
      hero.style.setProperty('--py', (lift / 0.8).toFixed(3));
      c.clearRect(0, 0, W, H);
      var travel = t * 0.9, row = Math.floor(travel), frac = travel - row;
      var cs = Math.cos(yaw), sn = Math.sin(yaw), focal = Math.max(W, 700) * 0.62;
      for (var j = ROWS; j > 0; j--) {
        var z = (j - frac) * 0.62 + 2;
        var near = 1 - j / ROWS;
        for (var i = 0; i < COLS; i++) {
          var x = (i - COLS / 2) * 0.3;
          var h = ridge(x, (j + row) * 0.62);
          // A valley down the middle keeps the headline and the drone clear.
          h = (h - 0.7) * (0.35 + Math.min(Math.abs(x) / 9, 1) * 3.4);
          var rx = x * cs - z * sn, rz = x * sn + z * cs;
          if (rz < 0.6) continue;
          var px = W / 2 + rx / rz * focal, py = H * 0.7 + (2.6 + lift - h) / rz * focal * 0.62;
          if (px < 0 || px > W || py > H) continue;
          var peak = AX.clamp((h - 0.3) / 2.6, 0, 1);
          c.globalAlpha = (0.2 + near * 0.6) * (0.4 + peak * 0.6);
          c.fillStyle = peak > 0.45 ? '#ffa02e' : '#7d8a91';
          var r = 1.1 + near * 1.7;
          c.fillRect(px, py, r, r);
        }
      }
      c.globalAlpha = 1;
    });
    hero.addEventListener('pointermove', function (e) {
      if (e.pointerType !== 'mouse' || AX.EnvTelemetry.live) return;
      var r = hero.getBoundingClientRect();
      ptr.x = (e.clientX - r.left) / r.width;
      ptr.y = (e.clientY - r.top) / r.height;
    });
  }

  /* ---------- Headline resolves from corrupted data ---------- */
  function glitch() {
    var h = $('.hero h1');
    if (!h || AX.still()) return;
    var clean = h.innerHTML, NOISE = '█▓▒░01<>/\\#%$&*+=', chars = [];
    h.setAttribute('aria-label', h.textContent.replace(/\s+/g, ' ').replace('AUTONOMOUSAERIAL', 'AUTONOMOUS AERIAL'));
    (function split(node) {
      Array.prototype.slice.call(node.childNodes).forEach(function (n) {
        if (n.nodeType !== 3) { split(n); return; }
        var f = document.createDocumentFragment();
        n.textContent.split(/( )/).forEach(function (word) {
          if (!word.trim()) { f.appendChild(document.createTextNode(word)); return; }
          var w = AX.el('span', 'gl-word');
          word.split('').forEach(function (ch) {
            var sp = AX.el('span', 'gl-ch', ch);
            sp.setAttribute('aria-hidden', 'true');
            chars.push({ el: sp, ch: ch });
            w.appendChild(sp);
          });
          f.appendChild(w);
        });
        node.replaceChild(f, n);
      });
    })(h);
    function run() {
      // Lock each letter's width, so the noise cannot shift the layout.
      chars.map(function (c) { return c.el.getBoundingClientRect().width; })
        .forEach(function (w, i) { chars[i].el.style.width = w + 'px'; });
      h.classList.add('glitching');
      var t0 = performance.now(), prev = 0;
      (function step(now) {
        var t = now - t0, left = false;
        if (now - prev > 45) {
          prev = now;
          chars.forEach(function (c, i) {
            var done = t > 350 + i * 45;
            if (!done) left = true;
            c.el.textContent = done ? c.ch : NOISE[Math.floor(Math.random() * NOISE.length)];
            c.el.classList.toggle('bad', !done);
          });
          if (!left) { h.innerHTML = clean; h.classList.remove('glitching'); return; }
        }
        requestAnimationFrame(step);
      })(t0);
    }
    var ready = document.fonts && document.fonts.ready || Promise.resolve();
    ready.then(function wait() {
      var boot = $('#boot');
      if (boot && !boot.hidden) setTimeout(wait, 200); else run();
    });
  }

  /* ---------- Overlay: scroll-flown drone and cursor trail ---------- */
  function overlay() {
    var cv = AX.el('canvas', 'fx-overlay');
    cv.setAttribute('aria-hidden', 'true');
    document.body.appendChild(cv);
    var s = AX.fit(cv), dots = [], trail = [], show = 0, live = false, prev = 0, lastY = window.scrollY;
    function wake() {
      if (live || AX.still()) return;
      live = true;
      prev = performance.now();
      requestAnimationFrame(frame);
    }
    function place() {
      var max = document.documentElement.scrollHeight - innerHeight, k = max > 0 ? window.scrollY / max : 0;
      var a = k * TAU * 5;
      return { x: s.w * (0.5 - 0.44 * Math.cos(a)), y: s.h * (0.3 + 0.14 * Math.sin(a * 1.7)), dir: Math.sin(a) };
    }
    function drone(c, p, bank) {
      c.save();
      c.translate(p.x, p.y);
      c.rotate(bank);
      c.strokeStyle = c.fillStyle = '#eef2f0';
      c.lineWidth = 2.4; c.lineCap = 'round';
      c.beginPath(); c.moveTo(-22, -3); c.lineTo(22, -3); c.moveTo(-9, 3); c.lineTo(-12, 12); c.moveTo(9, 3); c.lineTo(12, 12); c.stroke();
      c.fillRect(-9, -7, 18, 9);
      c.fillStyle = '#ffa02e';
      [-22, 22].forEach(function (x) {
        var w = 12 * Math.abs(Math.cos(performance.now() / 34 + x));
        c.fillRect(x - 1, -8, 2, 5);
        c.globalAlpha *= 0.8;
        c.fillRect(x - w, -9.5, w * 2, 1.6);
        c.globalAlpha /= 0.8;
      });
      c.restore();
    }
    function frame(now) {
      var dt = AX.clamp((now - prev) / 1000, 0, 0.05), c = s.ctx;
      prev = now;
      c.clearRect(0, 0, s.w, s.h);
      show = Math.max(0, show - dt * 0.9);
      if (show > 0) {
        var p = place(), o = trail[trail.length - 1];
        if (!o || Math.hypot(o.x - p.x, o.y - p.y) > 2) trail.push({ x: p.x, y: p.y, a: 1 });
        var vis = Math.min(show, 1);
        for (var i = 1; i < trail.length; i++) {
          trail[i].a -= dt * 0.9;
          if (trail[i].a <= 0) continue;
          c.globalAlpha = trail[i].a * 0.5 * vis;
          c.strokeStyle = '#ffa02e'; c.lineWidth = trail[i].a * 3;
          c.beginPath(); c.moveTo(trail[i - 1].x, trail[i - 1].y); c.lineTo(trail[i].x, trail[i].y); c.stroke();
        }
        while (trail.length > 1 && trail[1].a <= 0) trail.shift();
        c.globalAlpha = 0.8 * vis;
        drone(c, p, (window.scrollY >= lastY ? 1 : -1) * p.dir * 0.25);
      } else trail.length = 0;
      lastY += (window.scrollY - lastY) * 0.2;
      dots = dots.filter(function (d) { return (d.a -= dt * 1.9) > 0; });
      c.fillStyle = '#ffb648';
      dots.forEach(function (d) {
        d.x += d.vx * dt; d.y += d.vy * dt;
        c.globalAlpha = d.a * 0.6;
        c.beginPath(); c.arc(d.x, d.y, d.a * 2.4, 0, TAU); c.fill();
      });
      c.globalAlpha = 1;
      live = (show > 0 || dots.length > 0) && !AX.still();
      if (live) requestAnimationFrame(frame); else c.clearRect(0, 0, s.w, s.h);
    }
    window.addEventListener('scroll', function () {
      if (Math.abs(window.scrollY - lastY) < 4) return;
      show = Math.min(1.5, show + 0.25);
      wake();
    }, { passive: true });
    if (window.matchMedia('(pointer: fine)').matches) window.addEventListener('pointermove', function (e) {
      if (dots.length < 90) dots.push({ x: e.clientX + 5, y: e.clientY + 8, vx: Math.random() * 30 - 15, vy: Math.random() * 30 + 4, a: 1 });
      wake();
    }, { passive: true });
  }

  /* ---------- Buttons ripple ---------- */
  function ripples() {
    document.addEventListener('pointerdown', function (e) {
      var b = e.target.closest && e.target.closest('.btn, .seg button, .sim-split');
      if (!b || AX.still()) return;
      var r = b.getBoundingClientRect(), d = AX.el('span', 'ripple');
      d.style.left = e.clientX - r.left + 'px';
      d.style.top = e.clientY - r.top + 'px';
      b.appendChild(d);
      setTimeout(function () { d.remove(); }, 650);
    });
  }

  /* ---------- Sound: off until asked for, synthesised, no audio files ---------- */
  var Sound = AX.Sound = {
    on: false,
    init: function () {
      var b = $('#sound-btn');
      if (!b || !(window.AudioContext || window.webkitAudioContext)) { if (b) b.hidden = true; return; }
      b.addEventListener('click', function () {
        Sound.on = !Sound.on;
        b.setAttribute('aria-pressed', String(Sound.on));
        $('b', b).textContent = Sound.on ? 'ON' : 'OFF';
        if (Sound.on) Sound.start(); else Sound.ctx.suspend();
      });
      document.addEventListener('click', function (e) {
        if (e.target.closest && e.target.closest('button, a, summary')) Sound.blip(880, 0.05);
      });
      document.addEventListener('visibilitychange', function () {
        if (Sound.ctx && Sound.on) Sound.ctx[document.hidden ? 'suspend' : 'resume']();
      });
    },
    start: function () {
      if (!Sound.ctx) {
        var C = Sound.ctx = new (window.AudioContext || window.webkitAudioContext)();
        var lp = C.createBiquadFilter(), g = Sound.hum = C.createGain();
        lp.type = 'lowpass'; lp.frequency.value = 420;
        g.gain.value = 0.012;
        Sound.osc = [92, 93.4, 184.6].map(function (f) {
          var o = C.createOscillator();
          o.type = 'sawtooth'; o.frequency.value = f;
          o.connect(lp); o.start();
          return o;
        });
        lp.connect(g); g.connect(C.destination);
        var y = window.scrollY;
        window.addEventListener('scroll', function () {
          var v = Math.min(Math.abs(window.scrollY - y), 200) / 200;
          y = window.scrollY;
          Sound.osc.forEach(function (o) { o.detune.setTargetAtTime(v * 500, C.currentTime, 0.08); o.detune.setTargetAtTime(0, C.currentTime + 0.15, 0.4); });
        }, { passive: true });
      }
      Sound.ctx.resume();
      Sound.blip(660, 0.12);
    },
    blip: function (f, len) {
      if (!Sound.on || !Sound.ctx) return;
      var C = Sound.ctx, o = C.createOscillator(), g = C.createGain();
      o.frequency.value = f;
      g.gain.setValueAtTime(0.05, C.currentTime);
      g.gain.exponentialRampToValueAtTime(0.0001, C.currentTime + len);
      o.connect(g); g.connect(C.destination);
      o.start(); o.stop(C.currentTime + len);
    }
  };

  terrain();
  glitch();
  overlay();
  ripples();
  Sound.init();
})();
