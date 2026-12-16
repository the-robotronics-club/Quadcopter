/* Overview panels, the subsystem line and the Get Started terminal. */
(function () {
  'use strict';
  var AX = window.AX, $ = AX.$, $all = AX.$all, el = AX.el, TAU = Math.PI * 2;
  var AMBER = '#ffa02e', DIM = '#3a444a', TEXT = '#eef2f0', RED = '#ff5a4a';

  function quad(c, x, y, size, spin) {
    c.strokeStyle = TEXT; c.lineWidth = Math.max(1.4, size / 8);
    c.beginPath(); c.moveTo(x - size, y - size * 0.4); c.lineTo(x + size, y + size * 0.4); c.moveTo(x + size, y - size * 0.4); c.lineTo(x - size, y + size * 0.4); c.stroke();
    c.fillStyle = AMBER;
    [[-1, -0.4], [1, 0.4], [1, -0.4], [-1, 0.4]].forEach(function (p, i) {
      c.globalAlpha = 0.75;
      c.beginPath(); c.ellipse(x + p[0] * size, y + p[1] * size - 2, size * (0.35 + 0.2 * Math.abs(Math.sin(spin * 22 + i))), size * 0.16, 0, 0, TAU); c.fill();
    });
    c.globalAlpha = 1;
    c.fillStyle = TEXT; c.fillRect(x - size * 0.3, y - size * 0.22, size * 0.6, size * 0.44);
  }

  /* ---------- Overview panels ---------- */
  // A breadth-first search over blocks, replayed: frontier first, then the route, then the flight.
  var N = 11, walls = {}, order = [], route = [];
  [[2, 0, 3], [2, 2, 2], [4, 3, 4], [4, 4, 3], [4, 5, 2], [4, 8, 4], [6, 0, 2], [6, 1, 4], [6, 2, 3], [6, 6, 3], [6, 7, 4], [8, 3, 3], [8, 4, 2], [8, 5, 4], [8, 9, 3], [2, 6, 4], [2, 7, 2], [3, 7, 3], [9, 1, 2], [1, 4, 2]]
    .forEach(function (b) { walls[b[0] + ',' + b[1]] = b[2]; });
  (function () {
    var q = [[0, 5]], from = { '0,5': null };
    while (q.length) {
      var p = q.shift(), key = p.join();
      order.push(p);
      if (key === '10,5') break;
      [[1, 0], [0, 1], [0, -1], [-1, 0]].forEach(function (d) {
        var n = [p[0] + d[0], p[1] + d[1]], k = n.join();
        if (n[0] < 0 || n[1] < 0 || n[0] >= N || n[1] >= N || walls[k] || k in from) return;
        from[k] = p; q.push(n);
      });
    }
    for (var c = [10, 5]; c; c = from[c.join()]) route.unshift(c);
  })();

  var PANELS = {
    nav: function (c, W, H, t) {
      var u = Math.min(W, H * 1.1, 520) / 26, ox = W / 2, oy = H * 0.12 + u * 1.5;
      function iso(x, y, z) { return [ox + (x - y) * u, oy + (x + y) * u * 0.52 - (z || 0) * u * 0.8]; }
      function poly(pts, fill) { c.fillStyle = fill; c.beginPath(); pts.forEach(function (p, i) { c[i ? 'lineTo' : 'moveTo'](p[0], p[1]); }); c.closePath(); c.fill(); }
      var phase = t % 9, seen = AX.still() ? order.length : Math.floor(phase / 3 * order.length), k = AX.still() ? 0.6 : AX.clamp((phase - 3.6) / 4.4, 0, 1);
      var lit = {};
      order.slice(0, seen).forEach(function (p, i) { lit[p.join()] = Math.max(0.1, 0.5 - (seen - i) * 0.02); });
      for (var s = 0; s < N * 2; s++) for (var x = 0; x <= s; x++) {
        var y = s - x;
        if (x >= N || y >= N) continue;
        var key = x + ',' + y, h = walls[key];
        if (!h) {
          poly([iso(x + 0.06, y + 0.06), iso(x + 0.94, y + 0.06), iso(x + 0.94, y + 0.94), iso(x + 0.06, y + 0.94)], lit[key] ? 'rgba(255,160,46,' + lit[key] + ')' : '#15191c');
          continue;
        }
        poly([iso(x, y + 1), iso(x + 1, y + 1), iso(x + 1, y + 1, h), iso(x, y + 1, h)], '#262e33');
        poly([iso(x + 1, y), iso(x + 1, y + 1), iso(x + 1, y + 1, h), iso(x + 1, y, h)], '#1b2125');
        poly([iso(x, y, h), iso(x + 1, y, h), iso(x + 1, y + 1, h), iso(x, y + 1, h)], '#435058');
      }
      if (seen < order.length) return;
      var draw = AX.still() ? 1 : AX.clamp((phase - 3) / 0.7, 0, 1), n = draw * (route.length - 1);
      function at(q) { var i = Math.min(Math.floor(q), route.length - 2), f = q - i, a = route[i], b = route[i + 1]; return iso(a[0] + (b[0] - a[0]) * f + 0.5, a[1] + (b[1] - a[1]) * f + 0.5, 1.2); }
      c.strokeStyle = AMBER; c.lineWidth = 2.5; c.lineJoin = 'round'; c.beginPath();
      for (var q = 0; q <= n; q += 0.25) { var p = at(q); c[q ? 'lineTo' : 'moveTo'](p[0], p[1]); }
      c.stroke();
      var d = at(k * (route.length - 1));
      quad(c, d[0], d[1] - 4, u * 0.75, t);
    },
    vio: function (c, W, H, t) {
      var mx = W * 0.5, my = H * 0.3;
      function path(x) { return my + Math.sin(x * 0.018 + t * 0.9) * H * 0.07; }
      [[0.04, '#3987e5'], [0.52, '#c98500']].forEach(function (src, s) {
        for (var i = 0; i < 70; i++) {
          var k = (i / 70 + t * 0.16 + s * 0.13) % 1, spread = (Math.sin(i * 12.9 + s) * 0.5) * (1 - k) * (1 - k);
          var x0 = 0, y0 = H * (src[0] + 0.06), e = k * k * (3 - 2 * k);
          c.globalAlpha = 0.2 + k * 0.7; c.fillStyle = src[1];
          c.fillRect(x0 + (mx - x0) * k, y0 + (path(mx) - y0) * e + spread * H * 0.3, 2.4, 2.4);
        }
      });
      c.globalAlpha = 1;
      c.strokeStyle = TEXT; c.lineWidth = 2; c.beginPath();
      for (var x = mx; x < W; x += 5) c[x === mx ? 'moveTo' : 'lineTo'](x, path(x));
      c.stroke();
      c.strokeStyle = 'rgba(255,160,46,0.5)'; c.lineWidth = 1.5;
      for (var r = 0; r < 3; r++) { var g = (t * 0.6 + r / 3) % 1; c.globalAlpha = 1 - g; c.beginPath(); c.ellipse(mx, path(mx), 8 + g * 34, 5 + g * 20, 0.3, 0, TAU); c.stroke(); }
      c.globalAlpha = 1;
      c.font = '500 11px "JetBrains Mono", monospace'; c.fillStyle = TEXT;
      c.fillText('camera', 12, H * 0.04 + 12); c.fillText('IMU', 12, H * 0.62); c.textAlign = 'center'; c.fillText('EKF', mx, path(mx) - 34); c.textAlign = 'left';
    },
    vision: function (c, W, H, t) {
      var floor = H * 0.2;
      c.fillStyle = '#12171a'; c.fillRect(0, floor, W, H);
      c.strokeStyle = '#222a2f'; c.lineWidth = 1;
      for (var i = -8; i <= 8; i++) { c.beginPath(); c.moveTo(W / 2 + i * 22, floor); c.lineTo(W / 2 + i * 120, H); c.stroke(); }
      for (var j = 0; j < 9; j++) { var y = floor + Math.pow(((j + t * 0.4) % 9) / 9, 2) * (H - floor); c.beginPath(); c.moveTo(0, y); c.lineTo(W, y); c.stroke(); }
      function person(x, y, s, ph) {
        c.strokeStyle = '#a9b5ba'; c.fillStyle = '#a9b5ba'; c.lineWidth = s * 0.16; c.lineCap = 'round';
        var w = Math.sin(t * 5 + ph) * s * 0.28;
        c.beginPath(); c.arc(x, y - s * 1.75, s * 0.24, 0, TAU); c.fill();
        c.beginPath(); c.moveTo(x, y - s * 1.45); c.lineTo(x, y - s * 0.75); c.lineTo(x - w, y); c.moveTo(x, y - s * 0.75); c.lineTo(x + w, y); c.moveTo(x - w, y - s * 0.95); c.lineTo(x, y - s * 1.35); c.lineTo(x + w, y - s * 0.95); c.stroke();
        return [x - s * 0.55, y - s * 2.1, s * 1.1, s * 2.2];
      }
      var px = W * 0.5, py = H * 0.47;
      c.strokeStyle = '#a9b5ba'; c.lineWidth = 2; c.beginPath(); c.ellipse(px, py, 34, 11, 0, 0, TAU); c.stroke();
      c.fillStyle = '#a9b5ba'; c.font = '700 13px Oxanium, sans-serif'; c.textAlign = 'center'; c.fillText('H', px, py + 5); c.textAlign = 'left';
      var found = [
        ['person', person(W * (0.2 + 0.06 * Math.sin(t * 0.5)), H * 0.44, 26, 0), 0],
        ['person', person(W * (0.8 + 0.07 * Math.sin(t * 0.4 + 2)), H * 0.36, 18, 2), 0.9],
        ['landing zone', [px - 42, py - 18, 84, 36], 1.8]
      ];
      found.forEach(function (f) {
        var age = AX.still() ? 2 : t % 7 - 0.5 - f[2], b = f[1];
        if (age < 0) return;
        var k = Math.min(age / 0.35, 1), g = (1 - k) * 30, l = 9;
        c.globalAlpha = k; c.strokeStyle = AMBER; c.lineWidth = 2;
        var x0 = b[0] - g, y0 = b[1] - g, x1 = b[0] + b[2] + g, y1 = b[1] + b[3] + g;
        c.beginPath();
        [[x0, y0, 1, 1], [x1, y0, -1, 1], [x0, y1, 1, -1], [x1, y1, -1, -1]].forEach(function (q) { c.moveTo(q[0] + q[2] * l, q[1]); c.lineTo(q[0], q[1]); c.lineTo(q[0], q[1] + q[3] * l); });
        c.stroke();
        c.font = '500 11px "JetBrains Mono", monospace';
        c.fillStyle = AMBER; c.fillRect(x0, y0 - 17, c.measureText(f[0]).width + 10, 15);
        c.fillStyle = '#161006'; c.fillText(f[0], x0 + 5, y0 - 6);
        c.globalAlpha = 1;
      });
      if (!AX.still()) { c.fillStyle = 'rgba(255,160,46,0.35)'; c.fillRect(0, (t * 0.3 % 1) * H * 0.6, W, 1.5); }
    },
    rtl: function (c, W, H, t) {
      var home = [W * 0.2, H * 0.55], far = [W * 0.8, H * 0.2], ph = AX.still() ? 5 : t % 8;
      function out(k) { return [home[0] + (far[0] - home[0]) * k, home[1] + (far[1] - home[1]) * k - Math.sin(k * Math.PI) * H * 0.12]; }
      function back(k) { return [far[0] + (home[0] - far[0]) * k, k < 0.8 ? far[1] - Math.sin(k / 0.8 * Math.PI / 2) * H * 0.06 + k * H * 0.03 : far[1] - H * 0.036 + (home[1] - far[1] + H * 0.036) * Math.pow((k - 0.8) / 0.2, 1.2)]; }
      function trace(f, to, colour, dash) { c.strokeStyle = colour; c.lineWidth = 2; c.setLineDash(dash); c.beginPath(); for (var k = 0; k <= to + 0.001; k += 0.02) { var p = f(Math.min(k, 1)); c[k ? 'lineTo' : 'moveTo'](p[0], p[1]); } c.stroke(); c.setLineDash([]); }
      c.strokeStyle = DIM; c.lineWidth = 1;
      c.beginPath(); c.moveTo(0, home[1] + 12); c.lineTo(W, home[1] + 12); c.stroke();
      c.strokeStyle = AMBER; c.beginPath(); c.ellipse(home[0], home[1] + 10, 26, 7, 0, 0, TAU); c.stroke();
      var go = AX.clamp(ph / 2.4, 0, 1), ret = AX.clamp((ph - 3.6) / 3.6, 0, 1), alarm = ph > 2.4 && ph < 4.4;
      trace(out, go, DIM, [5, 5]);
      if (ret > 0) trace(back, ret, AMBER, []);
      var p = ret > 0 ? back(ret) : out(go);
      if (alarm) for (var i = 0; i < 3; i++) { var g = ((ph - 2.4) * 0.9 + i / 3) % 1; c.globalAlpha = 1 - g; c.strokeStyle = RED; c.lineWidth = 2; c.beginPath(); c.arc(p[0], p[1], 12 + g * 60, 0, TAU); c.stroke(); }
      c.globalAlpha = 1;
      quad(c, p[0], p[1], 13, t);
      c.font = '500 12px "JetBrains Mono", monospace'; c.textAlign = 'center';
      var msg = alarm ? '⚠ LOW BATTERY' : ret >= 1 ? '✓ LANDED' : ret > 0 ? 'RETURN TO LAUNCH' : 'ON MISSION';
      c.fillStyle = alarm ? RED : TEXT; c.fillText(msg, W / 2, H * 0.05 + 12); c.textAlign = 'left';
    }
  };
  $all('.panel').forEach(function (p) {
    var s = AX.fit($('canvas', p)), draw = PANELS[p.getAttribute('data-panel')];
    AX.loop(p, function (dt, t) { s.ctx.clearRect(0, 0, s.w, s.h); draw(s.ctx, s.w, s.h, t + 2); });
  });

  /* ---------- Code colouring (text in, DOM nodes out) ---------- */
  var TOKENS = /(#.*$)|('[^'\n]*'|"[^"\n]*")|\b(def|return|if|elif|else|for|in|is|not|None|self|and|or|import|from|source|cd|git|make|colcon|ros2|with)\b|\b(\d[\d.e-]*)\b/gm;
  function paint(code, into) {
    var i = 0;
    code.replace(TOKENS, function (m, com, str, key, num, at) {
      into.appendChild(document.createTextNode(code.slice(i, at)));
      into.appendChild(el('span', com ? 'tk-c' : str ? 'tk-s' : key ? 'tk-k' : 'tk-n', m));
      i = at + m.length;
      return m;
    });
    into.appendChild(document.createTextNode(code.slice(i)));
  }

  /* ---------- Subsystem line. Excerpts are copied from this repository. ---------- */
  var MISSION = 'src/airmouse_mission/airmouse_mission/';
  var STOPS = [
    { src: MISSION + 'height.py', chain: ['Rangefinder + accelerometer', 'Predict from acceleration', 'Update from range', 'Height, climb rate, bias'],
      code: 'def predict(self, accel, dt):\n    """accel: measured vertical acceleration, upward, without gravity."""\n    F = np.eye(4)\n    F[0, 1], F[0, 2], F[1, 2] = dt, -0.5 * dt * dt, -dt\n    self.x = F @ self.x\n    self.x[0] += 0.5 * accel * dt * dt\n    self.x[1] += accel * dt' },
    { src: MISSION + 'planner.py', chain: ['Occupancy grid', 'Clearance cost map', 'Cheapest route', 'Smoothed path'],
      code: 'tries = []\nfor sigma in (7, 4, 2):\n    p = smooth(raw, sigma)\n    q = self.cmap.index(p[2:-2]) if len(p) > 6 else self.cmap.index(p)\n    low = float(self.cmap.clear[q[:, 0], q[:, 1]].min())\n    if low >= self.cmap.R_WISH:   # the smoothest one with a comfortable margin\n        return p\n    tries.append((low, p))' },
    { src: MISSION + 'detector_node.py', chain: ['RGB + depth frames', 'Match by timestamp', 'YOLOv8 inference', '3D detections'],
      code: "def process(self, m, dm):\n    h, w = m.height, m.width\n    f = w / 2 / np.tan(FOV / 2)\n    img = np.frombuffer(m.data, np.uint8).reshape(h, w, 3)[..., ::-1].copy()\n    dep = np.frombuffer(dm.data, np.float32).reshape(h, w)\n    r = self.model.predict(img, device=self.dev, conf=self.conf, iou=0.5, imgsz=640, verbose=False)[0]" },
    { src: MISSION + 'autonomy_node.py', chain: ['Link, battery, fence, clock', 'Check every cycle', 'Recall along mapped route', 'Land on the pad'],
      code: "if not self.link_ok():\n    self.recall('GCS link lost')\nelif self.px4.battery < self.bat_recall:\n    self.recall(f'low battery ({self.px4.battery*100:.0f} %)')\nelif self.t_takeoff and s.t - self.t_takeoff > MISSION_LIMIT - 180:\n    self.recall('flying-time limit approaching')" },
    { src: 'README.md', chain: ['Gazebo world', 'PX4 SITL', 'uXRCE-DDS agent', 'ROS 2 nodes'],
      code: '# Build and launch the AirMouse mission\ncd src\ncolcon build --packages-select airmouse_gazebo airmouse_mission airmouse_gcs\nsource install/setup.bash\nros2 launch airmouse_mission mission.launch.py seed:=1' },
    { src: 'src/', chain: ['Fork', 'Build', 'Simulate', 'Open a pull request'],
      code: 'src/\n  airmouse_gazebo/        # arena and drone models\n  airmouse_mission/       # autonomy, SLAM, planner, detector\n  airmouse_gcs/           # ground station\n  maze_solving/\n  quadcopter_bringup/     # keyboard teleop\n  survivor_detection/' }
  ];
  (function () {
    var box = $('#subway'), list = $('#feature-list');
    if (!box || !list) return;
    var items = $all('.feature-item', list), line = el('div', 'subway-line'), card = el('div', 'stop-card'), stops = [], current = -1;
    line.setAttribute('role', 'tablist'); line.setAttribute('aria-label', 'Subsystems');
    card.setAttribute('role', 'tabpanel'); card.id = 'stop-card'; card.tabIndex = 0;
    function show(i) {
      if (i === current) return;
      current = i;
      stops.forEach(function (s, k) { s.setAttribute('aria-selected', String(k === i)); s.tabIndex = k === i ? 0 : -1; });
      var d = STOPS[i], left = el('div'), right = el('div'), chain = el('div', 'chain');
      left.appendChild(el('h3', '', $('h3', items[i]).textContent));
      left.appendChild(el('p', '', $('p', items[i]).textContent));
      d.chain.forEach(function (c) { chain.appendChild(el('span', '', c)); });
      left.appendChild(chain);
      var a = el('a', 'code-src', d.src + ' →'), pre = el('pre', 'code');
      a.href = 'https://github.com/' + AX.config.org + '/' + AX.config.primaryRepo + '/' + (/\/$/.test(d.src) ? 'tree' : 'blob') + '/main/' + d.src;
      a.target = '_blank'; a.rel = 'noopener';
      paint(d.code, pre);
      right.appendChild(a); right.appendChild(pre);
      card.textContent = '';
      card.appendChild(left); card.appendChild(right);
      card.classList.remove('swap'); void card.offsetWidth; card.classList.add('swap');
    }
    items.forEach(function (it, i) {
      var b = el('button', 'stop');
      b.type = 'button'; b.setAttribute('role', 'tab'); b.setAttribute('aria-controls', 'stop-card');
      b.appendChild(el('i')); b.appendChild(document.createTextNode($('h3', it).textContent));
      b.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') show(i); });
      b.addEventListener('focus', function () { show(i); });
      b.addEventListener('click', function () { show(i); });
      b.addEventListener('keydown', function (e) {
        var to = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : -1;
        if (stops[to]) { e.preventDefault(); stops[to].focus(); }
      });
      stops.push(b); line.appendChild(b);
    });
    box.appendChild(line); box.appendChild(card);
    show(0);
    box.hidden = false; list.hidden = true; list.style.display = 'none';
    // The dashes run along the line, faster while the page is being scrolled.
    var flow = 0, speed = 24, y = window.scrollY;
    AX.loop(box, function (dt) {
      var v = dt ? Math.abs(window.scrollY - y) / dt : 0;
      y = window.scrollY;
      speed = AX.ease(speed, 24 + Math.min(v * 0.35, 420), 4, dt);
      flow = (flow + speed * dt) % 42;
      line.style.setProperty('--flow', flow.toFixed(1) + 'px');
    });
  })();

  /* ---------- Get Started: the steps below it, typed out ---------- */
  (function () {
    var box = $('#term-demo'), steps = $('#steps');
    if (!box || !steps) return;
    var data = $all('.step', steps).map(function (s) { return { name: $('h3', s).textContent, code: $('code', s).textContent }; });
    var bar = el('div', 'term-bar'), tabs = el('div', 'seg'), copy = el('button', 'btn btn-ghost btn-sm copy'), body = el('div', 'term-body'), pre = el('pre'), cv = el('canvas');
    copy.type = 'button';
    function label(ok) { copy.classList.toggle('ok', ok); copy.innerHTML = ok ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="tick" pathLength="1" d="M4 12.5 9.5 18 20 6.5"/></svg>Copied' : 'Copy'; }
    label(false);
    var run = 0, now = 0, bits = [], s;
    function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
    function play(i) {
      var id = ++run, code = data[i].code;
      now = i;
      $all('button', tabs).forEach(function (b, k) { b.setAttribute('aria-pressed', String(k === i)); });
      pre.textContent = '';
      var lines = code.split('\n');
      function full() {
        lines.forEach(function (l) { row(l, l); });
      }
      function row(l, shown) {
        var d = el('div');
        if (l && l[0] !== '#') d.appendChild(el('span', 'ps', '$ '));
        var t = el('span'); d.appendChild(t);
        if (shown) paint(shown, t);
        if (!l) d.textContent = ' ';
        pre.appendChild(d);
        return t;
      }
      if (AX.still()) { full(); return; }
      var caret = el('span', 'caret');
      lines.reduce(function (chain, l) {
        return chain.then(function () {
          if (id !== run) return;
          var t = row(l, ''), n = 0;
          if (!l) return;
          t.after(caret);
          return (function type() {
            if (id !== run) return;
            n += 2;
            t.textContent = '';
            paint(l.slice(0, n), t);
            if (n < l.length) return wait(24).then(type);
            return wait(220);
          })();
        }).then(function () { if (id === run && /^colcon build/.test(l)) return build(id, caret); });
      }, wait(250)).then(function () { if (id === run) pre.appendChild(caret); });
    }
    function build(id, caret) {
      caret.remove();
      return ['airmouse_gazebo', 'airmouse_gcs', 'airmouse_mission', 'quadcopter_bringup'].reduce(function (chain, name, i) {
        return chain.then(function () {
          if (id !== run) return;
          var r = el('div', 'tbar'), u = el('u'), f = el('i'), pct = el('span', '', '0%');
          r.appendChild(el('span', '', name)); u.appendChild(f); r.appendChild(u); r.appendChild(pct); pre.appendChild(r);
          var k = 0;
          return (function grow() {
            if (id !== run) return;
            k = Math.min(1, k + 0.03 + Math.random() * 0.05);
            f.style.width = k * 100 + '%'; pct.textContent = Math.round(k * 100) + '%';
            var a = f.getBoundingClientRect(), b = body.getBoundingClientRect();
            for (var j = 0; j < 2; j++) bits.push({ x: a.right - b.left, y: a.top - b.top + 4, vx: 20 + Math.random() * 60, vy: Math.random() * 80 - 55, a: 1 });
            if (k < 1) return wait(38 + i * 6).then(grow);
          })();
        });
      }, Promise.resolve());
    }
    data.forEach(function (d, i) {
      var b = el('button', '', (i + 1) + '. ' + d.name);
      b.type = 'button';
      b.addEventListener('click', function () { play(i); });
      tabs.appendChild(b);
    });
    copy.addEventListener('click', function () {
      navigator.clipboard.writeText(data[now].code).then(function () {
        label(true);
        setTimeout(function () { label(false); }, 1800);
      }, function () { AX.toast('Copy blocked by the browser. Select the text instead.'); });
    });
    cv.setAttribute('aria-hidden', 'true');
    bar.appendChild(tabs); bar.appendChild(copy); body.appendChild(pre); body.appendChild(cv); box.appendChild(bar); box.appendChild(body);
    box.hidden = false; steps.style.display = 'none';
    s = AX.fit(cv);
    AX.loop(box, function (dt) {
      s.ctx.clearRect(0, 0, s.w, s.h);
      bits = bits.filter(function (p) { return (p.a -= dt * 1.8) > 0; });
      s.ctx.fillStyle = '#ffb648';
      bits.forEach(function (p) { p.x += p.vx * dt; p.y += p.vy * dt; p.vy += 130 * dt; s.ctx.globalAlpha = p.a; s.ctx.fillRect(p.x, p.y, 2.2, 2.2); });
      s.ctx.globalAlpha = 1;
    });
    AX.near(box, function () { play(0); }, '-15%');
  })();
})();
