/* Missions, gallery strip, live operations, environment instruments, stack graph, sponsors. */
(function () {
  'use strict';
  var AX = window.AX, $ = AX.$, $all = AX.$all, el = AX.el, TAU = Math.PI * 2, DAY = 86400000;
  var MONO = '500 11px "JetBrains Mono", monospace';
  function on(name, fn) { document.addEventListener('ax:' + name, fn); }
  function level(n, max) { return n ? Math.min(4, Math.ceil(n / Math.max(max, 1) * 4)) : 0; }
  function day(d) { return d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }); }

  /* ---------- Radar: sweeps while GitHub is being read; one blip per repository ---------- */
  (function () {
    var cv = $('#mission-radar');
    if (!cv) return;
    var s = AX.fit(cv), busy = 2, dot = $('#sync-dot');
    on('sync', function () { busy = Infinity; AX.kick(); });
    on('github', function () {
      busy = 1.8;
      if (dot) { dot.classList.toggle('live', /LIVE|CACHED/.test($('#gh-sync-state').textContent)); dot.classList.remove('ping'); void dot.offsetWidth; dot.classList.add('ping'); }
      AX.kick();
    });
    var a = 0, power = 0;
    AX.loop(cv, function (dt) {
      var c = s.ctx, r = s.w / 2 - 2;
      busy -= dt;
      power = AX.ease(power, busy > 0 ? 1 : 0.35, 3, dt);
      a += dt * (0.6 + power * 3.4);
      c.clearRect(0, 0, s.w, s.h); c.save(); c.translate(s.w / 2, s.h / 2);
      c.strokeStyle = '#4a3a22'; c.lineWidth = 1;
      [1, 0.66, 0.33].forEach(function (k) { c.beginPath(); c.arc(0, 0, r * k, 0, TAU); c.stroke(); });
      for (var i = 0; i < 26; i++) { c.globalAlpha = power * (1 - i / 26) * 0.4; c.fillStyle = '#ffa02e'; c.beginPath(); c.moveTo(0, 0); c.arc(0, 0, r, a - (i + 1) * 0.045, a - i * 0.045); c.fill(); }
      AX.Missions.repos.slice(0, 24).forEach(function (repo, j) {
        var ang = j * 2.4 + 0.6, d = r * (0.25 + (j * 0.37) % 0.65), behind = ((a - ang) % TAU + TAU) % TAU;
        c.globalAlpha = Math.max(0.2, 1 - behind / 4); c.fillStyle = '#ffcf87';
        c.beginPath(); c.arc(Math.cos(ang) * d, Math.sin(ang) * d, 2.2, 0, TAU); c.fill();
      });
      c.restore(); c.globalAlpha = 1;
    });
  })();

  /* ---------- Mission dossiers: fly in, then flip ---------- */
  var grid = $('#mission-grid'), landed = false;
  function number() { $all('.mission-card', grid).forEach(function (c, i) { c.style.setProperty('--i', Math.min(i, 9)); }); }
  if (grid) {
    on('missions', function () { number(); if (AX.SkillGraph.current) AX.Missions.mark(AX.SkillGraph.current); });
    number();
    AX.near(grid, function () {
      if (AX.still() || landed) return;
      landed = true;
      grid.classList.add('fly');
      setTimeout(function () { grid.classList.remove('fly'); }, 2400);
    }, '-12%');
  }
  function commits(repo) {
    var key = 'aeroxmd_commits_' + repo.name, hit = AX.storeGet(key);
    if (hit && Date.now() - hit.at < 6 * 3600000) return Promise.resolve(hit.list);
    return AX.fetchJSON('https://api.github.com/repos/' + AX.config.org + '/' + repo.name + '/commits?per_page=100').then(function (raw) {
      var list = raw.map(function (c) { return { s: c.sha, p: c.parents.map(function (x) { return x.sha; }), d: c.commit.committer.date }; });
      AX.storeSet(key, { at: Date.now(), list: list });
      return list;
    }, function (e) { if (hit) return hit.list; throw e; });
  }
  function history(list) {
    var frag = document.createDocumentFragment(), days = {}, max = 0, today = new Date();
    list.forEach(function (c) { var k = new Date(c.d).toDateString(); days[k] = (days[k] || 0) + 1; max = Math.max(max, days[k]); });
    var map = el('div', 'mc-days'), WEEKS = 26, total = 0;
    for (var i = WEEKS * 7 - 7 + today.getDay(); i >= 0; i--) {
      var d = new Date(today - i * DAY), n = days[d.toDateString()] || 0, cell = el('i', n ? 'lv' + level(n, max) : '');
      total += n;
      cell.title = day(d) + ': ' + n + (n === 1 ? ' commit' : ' commits');
      map.appendChild(cell);
    }
    map.setAttribute('role', 'img'); map.setAttribute('aria-label', total + ' commits in the last 26 weeks');
    frag.appendChild(map);
    // Branches, read from each commit's parents: newest on the right.
    var show = list.slice(0, 22), lanes = [], at = {}, svg = '', top = 0;
    show.forEach(function (c, i) {
      var l = lanes.indexOf(c.s);
      if (l < 0) { l = lanes.indexOf(null); if (l < 0) l = lanes.length; }
      lanes.forEach(function (x, q) { if (x === c.s) lanes[q] = null; });
      c.p.forEach(function (p, q) { if (lanes.indexOf(p) < 0) { var t = q ? lanes.indexOf(null) : l; if (t < 0) t = lanes.length; lanes[t] = p; } });
      at[c.s] = [290 - i * 13, l]; top = Math.max(top, l);
    });
    function y(l) { return 46 - l * Math.min(13, 38 / Math.max(top, 1)); }
    show.forEach(function (c) { c.p.forEach(function (p) {
      var a = at[c.s], b = at[p];
      if (b) svg += '<path pathLength="1" d="M' + b[0] + ' ' + y(b[1]) + ' C' + (b[0] + 8) + ' ' + y(b[1]) + ' ' + (a[0] - 8) + ' ' + y(a[1]) + ' ' + a[0] + ' ' + y(a[1]) + '"/>';
    }); });
    show.forEach(function (c) { svg += '<circle r="' + (c.p.length > 1 ? 3.4 : 2.8) + '" cx="' + at[c.s][0] + '" cy="' + y(at[c.s][1]) + '"' + (c.p.length > 1 ? ' class="merge"' : '') + '/>'; });
    var box = el('div');
    box.innerHTML = '<svg class="mc-graph" viewBox="0 0 300 54" role="img" aria-label="Branches and merges in the latest ' + show.length + ' commits">' + svg + '</svg>';
    frag.appendChild(box.firstChild);
    return frag;
  }
  AX.Missions.flip = function (card, m) {
    var inner = $('.mc-inner', card), front = $('.mc-front', card), back = $('.mc-back', card);
    if (!back) {
      back = el('div', 'mc-face mc-back');
      var top = el('span', 'mission-top'); top.appendChild(el('span', '', m.num)); top.appendChild(el('span', '', m.status));
      var nums = el('div', 'mc-nums'), body = el('div');
      body.style.display = 'grid'; body.style.gap = '0.6rem';
      if (m.repo.updated_at) [['Stars', m.repo.stargazers_count], ['Forks', m.repo.forks_count], ['Open issues', m.repo.open_issues_count]].forEach(function (p) {
        var s = el('span', '', p[0]), b = el('b', '', '0'); s.insertBefore(b, s.firstChild); nums.appendChild(s); b._to = p[1] || 0;
      });
      var btns = el('div', 'mc-btns'), open = el('button', '', 'Open dossier'), flip = el('button', '', 'Flip back');
      open.type = flip.type = 'button';
      open.addEventListener('click', function () { AX.Missions.open(m); });
      flip.addEventListener('click', function () { card.classList.remove('flipped'); front.inert = false; back.inert = true; setTimeout(function () { front.focus({ preventScroll: true }); }, AX.still() ? 0 : 380); });
      btns.appendChild(open); btns.appendChild(flip);
      [top, nums, body, btns].forEach(function (x) { back.appendChild(x); });
      inner.appendChild(back);
      back.open = open;
      if (!/^https:\/\/github\.com\//.test(m.repo.html_url || '')) body.appendChild(el('p', '', 'Commit history appears when this mission has a public repository.'));
      else {
        body.appendChild(el('p', 'skel-line')); body.appendChild(el('p', 'skel-line'));
        commits(m.repo).then(function (list) { body.textContent = ''; body.appendChild(list.length ? history(list) : el('p', '', 'No commits yet.')); },
          function (e) { body.textContent = ''; body.appendChild(el('p', '', e.status === 403 || e.status === 429 ? 'GitHub’s hourly request limit is reached. Try again later.' : 'Commit history is unavailable right now.')); });
      }
    }
    void back.offsetWidth;
    card.classList.add('flipped');
    front.inert = true; back.inert = false;
    $all('.mc-nums b', back).forEach(function (b) { AX.count(b, b._to); });
    setTimeout(function () { back.open.focus({ preventScroll: true }); }, AX.still() ? 0 : 380);
  };

  /* ---------- Film strip ---------- */
  (function () {
    var wall = $('#gallery-wall'), btn = $('#gallery-play');
    if (!wall) return;
    var play = true, hold = false, x = 0, half = 0;
    function dress() {
      var frames = $all('.g-frame', wall), list = AX.Gallery.photos;
      frames.forEach(function (f, i) {
        var p = list[i], img = $('img', f), m = /(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)/.exec(p.name), info = el('span', 'g-info');
        // Small local copies from tools/thumbs.py; a new photo without one falls back to the original.
        img.onerror = function () { img.onerror = null; img.src = p.url; };
        img.onload = function () { f.classList.toggle('wide', img.naturalWidth > img.naturalHeight); measure(); };
        img.src = new URL('assets/gallery/thumbs/' + p.name.replace(/\.[^.]+$/, '') + '.webp', document.baseURI).href;
        if (m) {
          var d = new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]);
          info.appendChild(el('b', '', day(d))); info.appendChild(el('span', '', d.toLocaleTimeString()));
          img.alt = 'Workshop photo taken ' + day(d);
        }
        info.appendChild(el('span', '', 'Frame ' + (i + 1) + ' of ' + list.length));
        f.appendChild(info);
      });
      // A second set makes the loop seamless; hidden from keyboard and screen readers.
      frames.forEach(function (f, i) {
        var c = f.cloneNode(true), a = $('img', f), b = $('img', c);
        c.tabIndex = -1; c.setAttribute('aria-hidden', 'true');
        b.onerror = function () { b.onerror = null; b.src = list[i].url; };
        b.onload = function () { c.classList.toggle('wide', b.naturalWidth > b.naturalHeight); measure(); };
        b.src = a.src;
        c.addEventListener('click', function () { AX.Gallery.open(i); });
        wall.appendChild(c);
      });
      measure();
    }
    function measure() { var f = wall.children; half = f.length > 1 ? f[f.length / 2].offsetLeft - f[0].offsetLeft : 0; }
    on('gallery', dress);
    wall.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') hold = true; });
    wall.addEventListener('pointerleave', function () { hold = false; });
    wall.addEventListener('touchstart', function () { hold = true; }, { passive: true });
    wall.addEventListener('touchend', function () { setTimeout(function () { hold = false; }, 2500); });
    wall.addEventListener('focusin', function () { hold = true; });
    wall.addEventListener('focusout', function () { hold = false; });
    btn.addEventListener('click', function () {
      play = !play;
      btn.setAttribute('aria-pressed', String(play));
      btn.textContent = play ? 'Pause strip' : 'Play strip';
    });
    AX.loop(wall, function (dt) {
      if (!half || !play || hold || !dt) { x = wall.scrollLeft; return; }
      if (Math.abs(x - wall.scrollLeft) > 2) x = wall.scrollLeft;
      x += dt * 46;
      if (x >= half) x -= half;
      wall.scrollLeft = x;
    });
  })();

  /* ---------- Live operations ---------- */
  (function () {
    var sec = $('#live'), seen = false, told = false, LANGS = ['#c98500', '#3987e5', '#199e70', '#9085e9', '#e66767'], slices = [];
    if (!sec) return;
    function paint() {
      if (!seen || !AX.GitHub.data) return;
      ['#gh-repos', '#gh-stars', '#gh-forks', '#gh-active'].forEach(function (id) { var e = $(id), n = parseInt(e.textContent, 10); if (!isNaN(n)) AX.count(e, n); });
      if (bytes) bars();
      var rows = $all('#lang-bars .lang-row'), total = 0;
      slices = rows.map(function (r, i) {
        // Five hues at most; a sixth language shares the neutral.
        var n = parseFloat(r.lastChild.textContent), c = LANGS[i] || '#7d8a91';
        r.style.setProperty('--c', c); total += n;
        return { n: n, c: c };
      });
      slices.forEach(function (s) { s.f = s.n / total; });
      AX.kick();
      if (!told && AX.GitHub.data.org) { told = true; notes(AX.GitHub.data.repos); }
    }
    // Share of code in the main repository, when GitHub can tell us; otherwise main.js counts repositories.
    var bytes = null;
    function languages() {
      var key = 'aeroxmd_langs_v1', hit = AX.storeGet(key);
      function use(v) { bytes = v; $('#lang-title').textContent = 'Languages · ' + AX.config.primaryRepo; paint(); }
      if (hit && Date.now() - hit.at < 6 * 3600000) return use(hit.v);
      AX.fetchJSON('https://api.github.com/repos/' + AX.config.org + '/' + AX.config.primaryRepo + '/languages').then(function (v) {
        if (!Object.keys(v).length) return;
        AX.storeSet(key, { at: Date.now(), v: v });
        use(v);
      }).catch(function () { if (hit) use(hit.v); });
    }
    function bars() {
      var box = $('#lang-bars'), all = Object.keys(bytes).sort(function (a, b) { return bytes[b] - bytes[a]; }), sum = all.reduce(function (a, k) { return a + bytes[k]; }, 0);
      var list = all.slice(0, 5).map(function (k) { return [k, bytes[k]]; }), rest = all.slice(5).reduce(function (a, k) { return a + bytes[k]; }, 0);
      if (rest) list.push(['Other', rest]);
      box.textContent = '';
      list.forEach(function (l) {
        var pct = l[1] / sum * 100, r = el('div', 'lang-row'), b = el('div', 'lang-bar'), i = el('i');
        i.style.width = l[1] / list[0][1] * 100 + '%';
        b.appendChild(i); r.appendChild(el('span', '', l[0])); r.appendChild(b); r.appendChild(el('span', '', pct.toFixed(1) + '%'));
        box.appendChild(r);
      });
    }
    function notes(repos) {
      repos.slice().sort(function (a, b) { return new Date(b.updated_at) - new Date(a.updated_at); }).slice(0, window.innerWidth < 700 ? 1 : 3).forEach(function (r, i) {
        setTimeout(function () {
          var a = el('a', 'note'); a.href = r.html_url; a.target = '_blank'; a.rel = 'noopener';
          a.appendChild(el('b', '', r.name)); a.appendChild(el('span', '', 'updated ' + AX.timeAgo(r.updated_at)));
          $('#notes').appendChild(a);
          setTimeout(function () { a.classList.add('out'); setTimeout(function () { a.remove(); }, 450); }, 5200);
        }, 700 + i * 650);
      });
    }
    on('github', paint);
    AX.near(sec, function () { seen = true; paint(); languages(); activity(0); }, '-20%');

    function activity(tries) {
      var key = 'aeroxmd_activity_v1', hit = AX.storeGet(key);
      if (hit && Date.now() - hit.at < 6 * 3600000) return heat(hit.weeks);
      AX.fetchJSON('https://api.github.com/repos/' + AX.config.org + '/' + AX.config.primaryRepo + '/stats/commit_activity').then(function (w) {
        // GitHub answers with an empty body while it is still counting.
        if (!Array.isArray(w) || !w.length) { if (tries < 3) setTimeout(function () { activity(tries + 1); }, 3000); return; }
        var weeks = w.map(function (x) { return { t: x.week, d: x.days }; });
        AX.storeSet(key, { at: Date.now(), weeks: weeks });
        heat(weeks);
      }).catch(function () { if (hit) heat(hit.weeks); });
    }
    function heat(weeks) {
      var box = $('#commit-heat'), max = 0, sum = 0, f = document.createDocumentFragment();
      weeks.forEach(function (w) { w.d.forEach(function (n) { max = Math.max(max, n); sum += n; }); });
      weeks.forEach(function (w, i) { w.d.forEach(function (n, j) {
        var d = new Date(w.t * 1000 + j * DAY), c = el('i', n ? 'lv' + level(n, max) : '');
        c.style.setProperty('--w', i);
        c.title = day(d) + ': ' + n + (n === 1 ? ' commit' : ' commits');
        f.appendChild(c);
      }); });
      box.textContent = ''; box.appendChild(f); box.hidden = false;
      box.setAttribute('role', 'img'); box.setAttribute('aria-label', sum + ' commits in the last 12 months');
      $('#commit-note').textContent = sum + ' commits to ' + AX.config.primaryRepo + ' in 12 months. Busiest day: ' + max + '.';
      $('#gh-chart-link').style.display = 'none';
      box.scrollLeft = box.scrollWidth;
    }

    // Languages: an extruded, slowly turning pie. The bars below carry names and counts.
    var cv = $('#lang-pie'), s = AX.fit(cv), grow = 0;
    AX.loop(cv, function (dt, t) {
      var c = s.ctx, cx = s.w / 2, cy = s.h / 2 - 8, R = Math.min(s.w / 2.3, 120), ry = R * 0.5, deep = 22;
      c.clearRect(0, 0, s.w, s.h);
      if (!slices.length) return;
      grow = AX.ease(grow, 1, 2.2, dt);
      var a = t * 0.35, list = slices.map(function (q) { var z = { a: a, b: a + q.f * TAU * grow, c: q.c }; a = z.b; return z; });
      function arc(z, y) { c.beginPath(); c.moveTo(cx, cy + y); c.ellipse(cx, cy + y, R, ry, 0, z.a, z.b); c.closePath(); }
      for (var y = deep; y > 0; y -= 1) list.forEach(function (z) { c.fillStyle = z.c; arc(z, y); c.fill(); });
      c.globalAlpha = 0.45; c.fillStyle = '#0a0b0c'; list.forEach(function (z) { for (var y2 = deep; y2 > 0; y2 -= 4) { arc(z, y2); c.fill(); } }); c.globalAlpha = 1;
      list.forEach(function (z) { c.fillStyle = z.c; arc(z, 0); c.fill(); if (list.length > 1) { c.strokeStyle = '#121518'; c.lineWidth = 2; c.stroke(); } });
    });
  })();

  /* ---------- Oscilloscope, compass, network ---------- */
  (function () {
    var cv = $('#scope');
    if (!cv) return;
    var Env = AX.EnvTelemetry, s = AX.fit(cv), N = 260, move = 0, scroll = 0, y0 = window.scrollY;
    var CH = [['Frame time', '#c98500', 'ms'], ['Pointer', '#3987e5', 'px/frame'], ['Scroll', '#199e70', 'px/frame'], ['Motion', '#9085e9', 'm/s²']].map(function (c) {
      var k = el('span', '', c[0] + ' '), i = el('i'), v = el('b', '', '–');
      i.style.setProperty('--c', c[1]); k.insertBefore(i, k.firstChild); k.appendChild(v); $('#scope-keys').appendChild(k);
      return { c: c[1], unit: c[2], v: v, d: [], top: 1 };
    });
    window.addEventListener('pointermove', function (e) { move += Math.abs(e.movementX) + Math.abs(e.movementY); }, { passive: true });
    var label = 0, prev = performance.now();
    AX.loop(cv, function (dt) {
      var now = performance.now(), ms = Math.min(now - prev, 100), c = s.ctx, W = s.w, H = s.h, row = H / CH.length;
      prev = now;
      var acc = Env.accel ? Math.hypot(Env.accel[0], Env.accel[1], Env.accel[2]) : null;
      var vals = [ms, move, Math.abs(window.scrollY - y0), acc];
      move = 0; y0 = window.scrollY;
      c.clearRect(0, 0, W, H);
      c.strokeStyle = '#1c2226'; c.lineWidth = 1; c.beginPath();
      for (var x = 0.5; x < W; x += 32) { c.moveTo(x, 0); c.lineTo(x, H); }
      for (var g = 1; g < CH.length; g++) { c.moveTo(0, g * row); c.lineTo(W, g * row); }
      c.stroke();
      CH.forEach(function (h, i) {
        if (dt && vals[i] != null) { h.d.push(vals[i]); if (h.d.length > N) h.d.shift(); }
        if (!h.d.length) { c.fillStyle = '#99a3a8'; c.font = MONO; c.fillText(i === 3 ? 'off: enable motion sensors below' : 'waiting', 10, (i + 0.5) * row + 4); return; }
        h.top = AX.ease(h.top, Math.max.apply(null, h.d) * 1.15 || 1, 5, dt || 1);
        c.strokeStyle = h.c; c.lineWidth = 2; c.lineJoin = 'round'; c.beginPath();
        h.d.forEach(function (v, j) { var px = W - (h.d.length - j) * W / N, py = (i + 1) * row - 5 - v / h.top * (row - 10); c[j ? 'lineTo' : 'moveTo'](px, py); });
        c.stroke();
      });
      if ((label += dt) > 0.25 || !dt) { label = 0; CH.forEach(function (h, i) { h.v.textContent = vals[i] == null ? 'off' : vals[i].toFixed(vals[i] < 10 ? 1 : 0) + ' ' + h.unit; }); }
    });

    var dial = $('.compass-dial'), needle = $('i', dial), note = $('#compass-note'), ang = 0, tx = 0, ty = 0, aim = { x: 0, y: -1 }, text = '';
    window.addEventListener('pointermove', function (e) { var b = dial.getBoundingClientRect(); aim.x = e.clientX - b.left - b.width / 2; aim.y = e.clientY - b.top - b.height / 2; }, { passive: true });
    AX.loop($('#compass'), function (dt) {
      var real = Env.live && Env.heading != null, want = real ? -Env.heading : Math.atan2(aim.x, -aim.y) * 57.2958;
      var diff = ((want - ang) % 360 + 540) % 360 - 180;
      ang = AX.ease(ang, ang + diff, 7, dt);
      var tilt = Env.live && Env.tilt;
      tx = AX.ease(tx, tilt ? AX.clamp(tilt[0], -60, 60) : AX.clamp(-aim.y / 14, -38, 38), 5, dt);
      ty = AX.ease(ty, tilt ? AX.clamp(tilt[1], -60, 60) : AX.clamp(aim.x / 14, -38, 38), 5, dt);
      dial.style.transform = 'rotateX(' + (28 + tx * 0.5).toFixed(1) + 'deg) rotateY(' + ty.toFixed(1) + 'deg)' + (real ? ' rotateZ(' + ang.toFixed(1) + 'deg)' : '');
      needle.style.transform = 'translateZ(22px) rotate(' + (real ? 0 : ang).toFixed(1) + 'deg)';
      var t = real ? 'Heading ' + Math.round((Env.heading % 360 + 360) % 360) + '°, from this device.' : 'Follows your pointer. On a phone, enable motion sensors to read its heading.';
      if (t !== text) note.textContent = text = t;
    });

    // Latency: a tiny request to this site itself, only while the panel is on screen.
    var net = $('#net-graph'), n = AX.fit(net), pings = [], next = 0, waiting = false, bars = $all('#net-bars i');
    function result(ms) {
      pings.push(ms); if (pings.length > 30) pings.shift();
      var up = ms != null, lv = !up ? 0 : ms < 60 ? 5 : ms < 150 ? 4 : ms < 300 ? 3 : ms < 700 ? 2 : 1, type = (navigator.connection || {}).effectiveType;
      bars.forEach(function (b, i) { b.classList.toggle('on', i < lv); });
      $('#net-text').textContent = up ? Math.round(ms) + ' ms to this site' + (type ? ' · ' + type : '') : navigator.onLine ? 'No reply from this site' : 'Offline';
      waiting = false;
      AX.kick();
    }
    AX.loop(net, function (dt, t) {
      if (!waiting && (t >= next || (!dt && !pings.length))) {
        waiting = true; next = t + 2;
        var t0 = performance.now();
        fetch(new URL('assets/drone/LICENSE', document.baseURI).href, { method: 'HEAD', cache: 'no-store' }).then(function (r) { result(r.ok ? performance.now() - t0 : null); }, function () { result(null); });
      }
      var c = n.ctx, W = n.w, H = n.h, max = Math.max(50, Math.max.apply(null, pings.map(Number))) * 1.15, w = W / 30;
      c.clearRect(0, 0, W, H);
      c.strokeStyle = '#22282c'; c.beginPath(); c.moveTo(0, H - 0.5); c.lineTo(W, H - 0.5); c.stroke();
      pings.forEach(function (p, i) {
        var x = W - (pings.length - i) * w, h = p == null ? 0 : Math.max(2, p / max * (H - 20));
        c.fillStyle = i === pings.length - 1 ? '#ffcf87' : '#c98500';
        c.beginPath(); c.roundRect(x, H - h, Math.max(w - 2, 1), h, [2, 2, 0, 0]); c.fill();
      });
      c.fillStyle = '#99a3a8'; c.font = MONO; c.fillText(Math.round(max) + ' ms', 0, 10);
    });
  })();

  /* ---------- Stack graph ---------- */
  (function () {
    var box = $('#graph'), cv = $('#graph-cv'), side = $('#graph-side');
    if (!box) return;
    var INFO = {
      ros2: ['Nodes, topics and launch files that tie the stack together.', 'ros2 run quadcopter_bringup teleop', 'https://docs.ros.org/en/humble/'],
      px4: ['Flight control, state estimation and failsafes on the Pixhawk.', 'make px4_sitl gazebo', 'https://docs.px4.io/main/en/'],
      jetson: ['Onboard computer for everything too heavy for the autopilot.', 'MicroXRCEAgent serial --dev /dev/ttyTHS1 -b 921600', 'https://developer.nvidia.com/embedded/learn/get-started-jetson-orin-nano-devkit'],
      yolo: ['Finds people and landing zones in the camera image.', 'self.model.predict(img, conf=self.conf, iou=0.5, imgsz=640)', 'https://docs.ultralytics.com/'],
      gazebo: ['Simulated worlds, so every mission flies before the hardware does.', 'ros2 launch airmouse_mission mission.launch.py seed:=1', 'https://gazebosim.org/docs'],
      opencv: ['Image handling around the detector.', 'import cv2', 'https://docs.opencv.org/'],
      'micro-ros': ['Carries ROS 2 topics between the Pixhawk and the Jetson.', 'MicroXRCEAgent udp4 -p 8888 -v', 'https://docs.px4.io/main/en/middleware/uxrce_dds.html'],
      ekf: ['Blends several imperfect sensors into one position estimate.', 'self.x = F @ self.x', 'https://docs.px4.io/main/en/advanced_config/tuning_the_ecl_ekf.html']
    };
    var nodes = [], links = [], s = AX.fit(cv), zoom = { x: 0, y: 0, k: 1 }, drag = null, heat = 1, hover = null;
    AX.SKILL_TREE.forEach(function (k, i) { var a = i / AX.SKILL_TREE.length * TAU; nodes.push({ id: k.tech, name: k.name, skill: k, x: Math.cos(a) * 210, y: Math.sin(a) * 150, vx: 0, vy: 0, r: 13 }); });
    Object.keys(AX.CURATED).forEach(function (id, i, all) {
      var m = AX.CURATED[id], a = i / all.length * TAU, n = { id: id, name: m.title, mission: m, x: Math.cos(a) * 80, y: Math.sin(a) * 60, vx: 0, vy: 0, r: 8 };
      nodes.push(n);
      AX.SKILL_TREE.forEach(function (k, j) { if (m.tech.indexOf(k.tech) !== -1) links.push([nodes[j], n]); });
    });
    function near(n) { return links.filter(function (l) { return l[0] === n || l[1] === n; }).map(function (l) { return l[0] === n ? l[1] : l[0]; }); }
    function step(dt) {
      if (heat < 0.02 && !drag) return;
      heat *= 0.994;
      nodes.forEach(function (a, i) {
        a.vx -= a.x * 0.9 * dt; a.vy -= a.y * 1.5 * dt;
        for (var j = i + 1; j < nodes.length; j++) {
          var b = nodes[j], dx = a.x - b.x, dy = a.y - b.y, d2 = Math.max(dx * dx + dy * dy, 60), f = 620000 / d2 / Math.sqrt(d2) * dt;
          a.vx += dx * f; a.vy += dy * f; b.vx -= dx * f; b.vy -= dy * f;
        }
      });
      links.forEach(function (l) {
        var dx = l[1].x - l[0].x, dy = l[1].y - l[0].y, d = Math.hypot(dx, dy) || 1, f = (d - 110) * 2.6 * dt / d;
        l[0].vx += dx * f; l[0].vy += dy * f; l[1].vx -= dx * f; l[1].vy -= dy * f;
      });
      nodes.forEach(function (n) { if (drag && n === drag.n) return; n.vx *= 0.93; n.vy *= 0.93; n.x += n.vx * dt * 4; n.y += n.vy * dt * 4; });
    }
    for (var i = 0; i < 400; i++) step(0.016);
    heat = 1;
    function picked() { var t = AX.SkillGraph.current; return (t && nodes.filter(function (n) { return n.id === t; })[0]) || current; }
    var current = null;
    function panel() {
      var n = picked(); side.textContent = '';
      function add(tag, text, cls) { var e = el(tag, cls, text); side.appendChild(e); return e; }
      if (!n) { add('h4', 'Skills and missions'); add('p', 'Large nodes are skills, small ones are missions. Select one to see what it connects to.'); return; }
      add('h4', n.name);
      var mates = near(n);
      if (n.mission) { add('p', n.mission.blurb); add('p', n.mission.arch); add('p', 'Built with ' + (mates.map(function (x) { return x.name; }).join(', ') || 'no listed skill') + '.'); return; }
      var d = INFO[n.id];
      add('p', d[0]);
      var pre = add('pre', d[1], 'code'); pre.style.whiteSpace = 'pre-wrap'; pre.style.marginTop = '0.8rem';
      add('p', mates.length ? 'Used in ' + mates.map(function (x) { return x.name; }).join(', ') + '.' : 'Supports the other skills; no mission lists it directly.');
      var p = add('p', ''), a = el('a', '', 'Documentation →'); a.href = d[2]; a.target = '_blank'; a.rel = 'noopener'; p.appendChild(a);
      p = add('p', ''); a = el('a', '', 'See the highlighted missions ↑'); a.href = '#missions'; p.appendChild(a);
    }
    on('skill', function () { if (AX.SkillGraph.current) current = null; panel(); AX.kick(); });
    function local(e) { var b = cv.getBoundingClientRect(); return { x: (e.clientX - b.left - s.w / 2) / zoom.k + zoom.x, y: (e.clientY - b.top - s.h / 2) / zoom.k + zoom.y }; }
    function hit(e) { var p = local(e), best = null, bd = 30 / zoom.k; nodes.forEach(function (n) { var d = Math.hypot(n.x - p.x, n.y - p.y); if (d < bd) { bd = d; best = n; } }); return best; }
    cv.addEventListener('pointerdown', function (e) { var n = hit(e); drag = { n: n, x: e.clientX, y: e.clientY, far: 0 }; if (n) cv.setPointerCapture(e.pointerId); });
    cv.addEventListener('pointermove', function (e) {
      if (!drag) { hover = hit(e); cv.style.cursor = hover ? 'pointer' : ''; return; }
      drag.far += Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y); drag.x = e.clientX; drag.y = e.clientY;
      if (drag.n && drag.far > 5) { var p = local(e); drag.n.x = p.x; drag.n.y = p.y; drag.n.vx = drag.n.vy = 0; heat = 1; AX.kick(); }
    });
    cv.addEventListener('pointerup', function () {
      var d = drag; drag = null;
      if (!d || d.far > 5) return;
      var same = d.n && d.n === picked();
      current = d.n && d.n.mission && !same ? d.n : null;
      AX.SkillGraph.select(d.n && d.n.skill && !same ? d.n.id : null);
    });
    cv.addEventListener('pointercancel', function () { drag = null; });
    AX.loop(cv, function (dt, t) {
      var c = s.ctx, n = picked(), set = n ? [n].concat(near(n)) : nodes;
      step(dt);
      var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      set.forEach(function (q) { x0 = Math.min(x0, q.x); y0 = Math.min(y0, q.y); x1 = Math.max(x1, q.x); y1 = Math.max(y1, q.y); });
      if (!drag) {
        var k = Math.min((s.w - 150) / Math.max(x1 - x0, 60), (s.h - 110) / Math.max(y1 - y0, 60), n ? 2 : 1.5);
        zoom.k = AX.ease(zoom.k, Math.max(k, 0.3), 3.5, dt); zoom.x = AX.ease(zoom.x, (x0 + x1) / 2, 3.5, dt); zoom.y = AX.ease(zoom.y, (y0 + y1) / 2, 3.5, dt);
      }
      function X(q) { return (q.x - zoom.x) * zoom.k + s.w / 2; } function Y(q) { return (q.y - zoom.y) * zoom.k + s.h / 2; }
      c.clearRect(0, 0, s.w, s.h);
      links.forEach(function (l, i) {
        var hot = n && (l[0] === n || l[1] === n), ax = X(l[0]), ay = Y(l[0]), bx = X(l[1]), by = Y(l[1]);
        c.globalAlpha = n && !hot ? 0.12 : 1;
        if (hot) { c.strokeStyle = 'rgba(255,160,46,0.22)'; c.lineWidth = 9; c.beginPath(); c.moveTo(ax, ay); c.lineTo(bx, by); c.stroke(); }
        c.strokeStyle = hot ? '#ffa02e' : '#39434a'; c.lineWidth = hot ? 2 : 1.2; c.beginPath(); c.moveTo(ax, ay); c.lineTo(bx, by); c.stroke();
        var f = (t * 0.35 + i * 0.17) % 1; c.fillStyle = '#ffb648'; c.beginPath(); c.arc(ax + (bx - ax) * f, ay + (by - ay) * f, 2, 0, TAU); c.fill();
      });
      c.font = '600 13px Rajdhani, sans-serif'; c.textAlign = 'center';
      nodes.forEach(function (q) {
        var x = X(q), y = Y(q), lit = set.indexOf(q) !== -1, big = q === n || q === hover;
        c.globalAlpha = lit ? 1 : 0.18;
        c.fillStyle = q.skill ? '#ffa02e' : '#0c0e10'; c.strokeStyle = q.skill ? '#ffcf87' : '#c3cdd1'; c.lineWidth = 2;
        c.beginPath(); c.arc(x, y, q.r + (big ? 3 : 0), 0, TAU); c.fill(); c.stroke();
        if (n ? lit || q === hover : q.skill || q === hover || s.w > 620) {
          var w = c.measureText(q.name).width / 2 + 4, tx = AX.clamp(x, w, s.w - w), ty = y + q.r + 17;
          c.lineWidth = 4; c.strokeStyle = '#0c0e10'; c.strokeText(q.name, tx, ty);
          c.fillStyle = q.skill ? '#eef2f0' : '#b4bfc4'; c.fillText(q.name, tx, ty);
        }
      });
      c.globalAlpha = 1; c.textAlign = 'left';
    });
    box.hidden = false;
    panel();
  })();

  /* ---------- Sponsors: cards on a turning ring ---------- */
  (function () {
    var g = $('#sponsor-grid');
    if (!g) return;
    var cards = $all('.sponsor-card', g), a = 0, hold = false, speed = 0.3;
    if (cards.length < 3) return;
    g.classList.add('ring-3d');
    cards.forEach(function (c) { c.tabIndex = 0; c.appendChild(el('span', 'tip', $('.sponsor-desc', c).textContent)); });
    g.addEventListener('pointerover', function (e) { hold = !!e.target.closest('.sponsor-card'); });
    g.addEventListener('pointerleave', function () { hold = false; });
    cards.forEach(function (c, i) { c.addEventListener('focus', function () { hold = true; a = -i / cards.length * TAU; AX.kick(); }); c.addEventListener('blur', function () { hold = false; }); });
    AX.loop(g, function (dt, t) {
      speed = AX.ease(speed, hold ? 0 : 0.3, 5, dt);
      a += speed * dt;
      var R = Math.min(g.clientWidth * 0.36, 390);
      cards.forEach(function (c, i) {
        var q = a + i / cards.length * TAU, z = Math.cos(q), up = hold && (c.matches(':hover') || c === document.activeElement);
        c.style.transform = 'translate3d(' + (Math.sin(q) * R).toFixed(1) + 'px,' + (Math.sin(t * 1.1 + i * 1.7) * 6).toFixed(1) + 'px,' + ((z - 1) * 260).toFixed(1) + 'px) rotateY(' + (Math.sin(q) * 24).toFixed(1) + 'deg) scale(' + (up ? 1.08 : 1) + ')';
        c.style.opacity = (0.35 + (z + 1) * 0.325).toFixed(2);
        c.style.zIndex = Math.round(z * 10) + 10;
      });
    });
  })();
})();
