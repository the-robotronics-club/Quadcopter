/* Flight simulator above the demo videos: generated terrain, not recorded flights. */
(function () {
  'use strict';
  var AX = window.AX, $ = AX.$, $all = AX.$all, el = AX.el, TAU = Math.PI * 2;
  var box = $('#sim'), views = $('#sim-views'), list = $('#sim-list');
  if (!box) return;
  var flights = $all('.demo-card').map(function (a, i) {
    return { title: $('h3', a).textContent, video: a.getAttribute('data-video'), seed: i * 17.3 + 4, radius: 130 + (i * 37) % 60, clear: 13 + (i * 11) % 12, speed: 24 + (i * 7) % 14 };
  });
  var HOME = [31.7754, 76.9861], SIZE = 620, SEG = 130;

  function height(x, z, s) {
    var h = 0, a = 34, f = 0.011;
    for (var i = 0; i < 4; i++) {
      h += a * (1 - Math.abs(Math.sin(x * f + s + i * 1.3 + Math.sin(z * f * 0.8 + s * 0.7)) * Math.cos(z * f * 1.1 - s * 0.6 + i)));
      a *= 0.46; f *= 2.1;
    }
    return h - 22;
  }

  function start(r) {
    var T = r.T, gl = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }), cam = new T.PerspectiveCamera(62, 1, 0.5, 900);
    gl.toneMapping = T.ACESFilmicToneMapping;
    var pm = new T.PMREMGenerator(gl), env = pm.fromScene(new T.RoomEnvironment(), 0.04).texture;
    pm.dispose();
    var panes = [], active = 0, split = false, worlds = {};

    function world(f) {
      if (worlds[f.video]) return worlds[f.video];
      var sc = new T.Scene(), pos = [], col = [], idx = [], lo = new T.Color('#1a2226'), mid = new T.Color('#55636b'), hi = new T.Color('#ffa02e'), c = new T.Color();
      sc.background = new T.Color('#0b0d0f'); sc.fog = new T.Fog('#0b0d0f', 90, 420);
      for (var j = 0; j <= SEG; j++) for (var i = 0; i <= SEG; i++) {
        var x = (i / SEG - 0.5) * SIZE, z = (j / SEG - 0.5) * SIZE, h = height(x, z, f.seed), k = AX.clamp((h + 10) / 62, 0, 1);
        pos.push(x, h, z);
        c.copy(lo).lerp(mid, Math.min(k * 1.5, 1)).lerp(hi, Math.pow(Math.max(0, k - 0.62) / 0.38, 1.5) * 0.8);
        col.push(c.r, c.g, c.b);
        if (i < SEG && j < SEG) { var a = j * (SEG + 1) + i; idx.push(a, a + SEG + 1, a + 1, a + 1, a + SEG + 1, a + SEG + 2); }
      }
      var g = new T.BufferGeometry();
      g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new T.Float32BufferAttribute(col, 3));
      g.setIndex(idx); g.computeVertexNormals();
      sc.add(new T.Mesh(g, new T.MeshStandardMaterial({ vertexColors: true, flatShading: true, roughness: 1 })));
      sc.add(new T.Mesh(g, new T.MeshBasicMaterial({ color: '#8fa0a8', wireframe: true, transparent: true, opacity: 0.07 })));
      [[0xffffff, 2.2, 1, 1.4, 0.6], [0xffa02e, 2, -1, 0.3, -1]].forEach(function (d) { var l = new T.DirectionalLight(d[0], d[1]); l.position.set(d[2], d[3], d[4]); sc.add(l); });

      var pts = [];
      for (var q = 0; q < 14; q++) {
        var an = q / 14 * TAU, rad = f.radius * (1 + 0.32 * Math.sin(an * 3 + f.seed)), px = Math.cos(an) * rad, pz = Math.sin(an) * rad, top = -99;
        for (var u = -14; u <= 14; u += 7) for (var w = -14; w <= 14; w += 7) top = Math.max(top, height(px + u, pz + w, f.seed));
        pts.push(new T.Vector3(px, top + f.clear, pz));
      }
      var curve = new T.CatmullRomCurve3(pts, true), n = 700, line = new T.BufferGeometry().setFromPoints(curve.getSpacedPoints(n));
      var trail = new T.Line(line, new T.LineBasicMaterial({ color: '#ffb648' }));
      sc.add(trail);
      var drone = r.scene.clone(true), holder = new T.Group(), props = [0, 1, 2, 3].map(function (i) { return drone.getObjectByName('rotor_' + i); });
      drone.traverse(function (o) { if (o.isMesh) { o.material = o.material.clone(); o.material.envMap = env; o.material.envMapIntensity = 1.6; } });
      holder.scale.setScalar(13); holder.add(drone); sc.add(holder);
      return (worlds[f.video] = { scene: sc, curve: curve, n: n, line: line, drone: holder, props: props, len: curve.getLength(), map: curve.getSpacedPoints(90) });
    }

    function Pane() {
      var p = { root: el('div', 'pane'), shot: el('canvas'), hud: el('canvas'), bar: el('div', 'pane-bar'), play: el('button', 'btn btn-primary btn-sm', '▶ Play the real video'), k: 0, age: 0, cam: new T.Vector3(), eye: new T.Vector3(), bank: 0 };
      p.play.type = 'button';
      p.root.appendChild(p.shot); p.root.appendChild(p.hud);
      p.bar.appendChild(p.play); p.bar.appendChild(el('span', 'sim-tag', 'Simulated flythrough')); p.root.appendChild(p.bar);
      views.appendChild(p.root);
      p.hud.setAttribute('role', 'img');
      p.s = AX.fit(p.shot); p.h = AX.fit(p.hud);
      p.root.addEventListener('pointerdown', function () { focus(panes.indexOf(p)); });
      p.play.addEventListener('click', function () { video(p, !p.frame); });
      return p;
    }
    function video(p, on) {
      if (p.frame) { p.frame.remove(); p.frame = null; }
      if (on) {
        var f = p.frame = el('iframe');
        f.src = 'https://www.youtube-nocookie.com/embed/' + p.flight.video + '?autoplay=1&rel=0';
        f.title = p.flight.title; f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen'; f.allowFullscreen = true;
        f.referrerPolicy = 'strict-origin-when-cross-origin';
        p.root.insertBefore(f, p.bar);
      }
      p.root.classList.toggle('playing', on);
      p.play.textContent = on ? '✕ Back to simulator' : '▶ Play the real video';
      AX.kick();
    }
    function load(p, f) {
      video(p, false);
      p.flight = f; p.k = 0; p.age = 0; p.fresh = true;
      p.hud.setAttribute('aria-label', 'Simulated flythrough for ' + f.title);
      mark(); AX.kick();
    }
    function focus(i) { active = i; mark(); }
    function mark() {
      $all('button', list).forEach(function (b, i) {
        b.setAttribute('aria-pressed', String(panes.some(function (p) { return p.flight === flights[i]; })));
      });
      panes.forEach(function (p, i) { p.root.classList.toggle('active', split && i === active); });
    }
    $all('button', list).forEach(function (b, i) {
      b.disabled = false;
      b.addEventListener('click', function () { load(panes[active], flights[i]); });
    });
    $('#sim-split').addEventListener('click', function () {
      split = !split;
      this.setAttribute('aria-pressed', String(split));
      views.classList.toggle('split', split);
      if (split) {
        var two = Pane();
        panes.push(two);
        load(two, flights[(flights.indexOf(panes[0].flight) + 1) % flights.length]);
        focus(1);
      } else {
        video(panes[1], false);
        panes.pop().root.remove();
        focus(0);
      }
    });

    var P = new T.Vector3(), Q = new T.Vector3(), want = new T.Vector3();
    function draw(p, dt, t) {
      var f = p.flight, w = world(f), W = p.s.w, H = p.s.h;
      if (!W || !H) return;
      p.age = AX.still() ? 8 : p.age + dt;
      var rush = 1 + 2.6 * Math.exp(-p.age * 1.1), v = f.speed * rush * (0.85 + 0.15 * Math.sin(t * 0.7));
      p.k = AX.still() ? 0.3 : p.k + v * dt / w.len;
      var k = p.k % 1;
      w.curve.getPointAt(k, P); w.curve.getPointAt((k + 0.03) % 1, Q);
      var yaw = Math.atan2(Q.x - P.x, Q.z - P.z), turn = Math.atan2(Math.sin(yaw - (p.yaw == null ? yaw : p.yaw)), Math.cos(yaw - (p.yaw == null ? yaw : p.yaw)));
      p.yaw = yaw;
      p.bank = AX.ease(p.bank, dt ? AX.clamp(-turn / dt * 0.9, -0.6, 0.6) : 0, 3, dt);
      w.drone.position.copy(P); w.drone.rotation.set(0, yaw - Math.PI / 2, 0); w.drone.rotateX(p.bank); w.drone.rotateZ(-0.16);
      w.props.forEach(function (n, i) { if (n) n.rotation.z = t * 30 * (i < 2 ? 1 : -1); });
      w.line.setDrawRange(0, p.k >= 1 ? w.n + 1 : Math.floor(k * w.n) + 1);
      // Chase camera: swoops in from above, then follows; shakes with speed.
      var back = 24 + 120 * Math.exp(-p.age * 1.5);
      want.copy(P).addScaledVector(Q.clone().sub(P).normalize(), -back); want.y = P.y + 6 + back * 0.22;
      want.y = Math.max(want.y, height(want.x, want.z, f.seed) + 5);
      if (p.fresh || !dt) { p.cam.copy(want); p.fresh = false; }
      p.cam.lerp(want, dt ? 1 - Math.exp(-4.5 * dt) : 1);
      var shake = AX.still() ? 0 : 0.05 + (rush - 1) * 0.35;
      cam.position.copy(p.cam);
      cam.position.x += Math.sin(t * 31) * shake; cam.position.y += Math.sin(t * 43 + 1) * shake;
      cam.lookAt(p.eye.copy(P).lerp(Q, 0.35));
      cam.rotateZ(p.bank * 0.35);
      cam.aspect = W / H; cam.fov = 58 + (rush - 1) * 9; cam.updateProjectionMatrix();
      if (gl.domElement.width !== W || gl.domElement.height !== H) gl.setSize(W, H, false);
      gl.render(w.scene, cam);
      // Motion blur: blend with what is already on the canvas.
      p.s.ctx.globalAlpha = dt && p.age > 0.1 ? AX.clamp(0.95 - rush * 0.16, 0.4, 0.8) : 1;
      p.s.ctx.drawImage(gl.domElement, 0, 0, W, H);
      hud(p, w, v, P, yaw, k);
    }
    function hud(p, w, v, P, yaw, k) {
      var c = p.h.ctx, W = p.h.w, H = p.h.h, small = W < 520;
      c.clearRect(0, 0, W, H);
      c.font = '500 ' + (small ? 10 : 12) + 'px "JetBrains Mono", monospace';
      c.strokeStyle = c.fillStyle = 'rgba(238,242,240,0.9)'; c.lineWidth = 1.2;
      var cx = W / 2, cy = H / 2, agl = P.y - height(P.x, P.z, p.flight.seed), x;
      c.textAlign = 'center'; c.fillText(p.flight.title, cx, 22);
      // Horizon
      c.save(); c.translate(cx, cy); c.rotate(p.bank * 0.6);
      c.beginPath(); c.moveTo(-90, 0); c.lineTo(-36, 0); c.moveTo(36, 0); c.lineTo(90, 0); c.moveTo(-6, 0); c.lineTo(6, 0); c.moveTo(0, -6); c.lineTo(0, 6); c.stroke(); c.restore();
      // Heading
      var deg = (450 - yaw * 57.2958 + 90) % 360;
      c.save(); c.beginPath(); c.rect(cx - 100, 30, 200, 30); c.clip();
      for (var d = -60; d <= 60; d += 10) {
        var m = Math.round((deg + d) / 10) * 10; x = cx + (m - deg) * 2.4;
        c.beginPath(); c.moveTo(x, 34); c.lineTo(x, 39); c.stroke(); if (m % 30 === 0) c.fillText(String((m + 360) % 360), x, 52);
      }
      c.restore();
      // Speed and altitude tapes
      [[small ? 46 : 74, v, 'm/s', 5, -1], [W - (small ? 46 : 74), agl, 'm', 5, 1]].forEach(function (q) {
        x = q[0]; c.textAlign = q[4] < 0 ? 'right' : 'left';
        c.save(); c.beginPath(); c.rect(x - 60, cy - 70, 120, 140); c.clip();
        for (var s = Math.floor(q[1] / q[3]) - 4; s < q[1] / q[3] + 5; s++) { if (s < 0) continue; var y = cy - (s * q[3] - q[1]) * 5; c.globalAlpha = 0.55; c.beginPath(); c.moveTo(x, y); c.lineTo(x + q[4] * 7, y); c.stroke(); if (Math.abs(y - cy) > 15) c.fillText(String(s * q[3]), x + q[4] * 12, y + 4); }
        c.restore();
        c.globalAlpha = 1; c.strokeRect(q[4] < 0 ? x - 52 : x + 2, cy - 11, 50, 22); c.fillText(q[1].toFixed(0), x + q[4] * 10, cy + 4);
        c.textAlign = 'center'; c.fillText(q[4] < 0 ? 'VEL ' + q[2] : 'ALT ' + q[2], x, cy - 80);
      });
      // Battery and position
      var left = AX.clamp(1 - p.age / 420, 0.2, 1);
      c.textAlign = 'left';
      c.fillText('BAT ' + Math.round(left * 100) + '%', 16, 22); c.strokeRect(16, 29, 60, 8); c.fillStyle = left < 0.3 ? '#ff5a4a' : '#ffa02e'; c.fillRect(17.5, 30.5, 57 * left, 5);
      c.fillStyle = 'rgba(238,242,240,0.9)';
      if (!small) { c.fillText((HOME[0] - P.z / 111000).toFixed(5) + '° N', 16, 56); c.fillText((HOME[1] + P.x / 94000).toFixed(5) + '° E', 16, 72); }
      // Map: the path as flown so far
      var R = small ? 30 : 50, mx = W - R - 16, my = R + 16, sc = R / 260;
      c.globalAlpha = 0.55; c.fillStyle = '#0a0b0c'; c.beginPath(); c.arc(mx, my, R, 0, TAU); c.fill(); c.stroke(); c.globalAlpha = 1;
      c.strokeStyle = '#ffa02e'; c.lineWidth = 1.8; c.beginPath();
      var to = p.k >= 1 ? 90 : Math.floor(k * 90);
      for (var i = 0; i <= to; i++) c[i ? 'lineTo' : 'moveTo'](mx + w.map[i].x * sc, my + w.map[i].z * sc);
      c.stroke(); c.fillStyle = '#fff'; c.beginPath(); c.arc(mx + P.x * sc, my + P.z * sc, 3, 0, TAU); c.fill();
    }

    views.textContent = '';
    panes.push(Pane());
    load(panes[0], flights[0]);
    AX.loop(views, function (dt, t) { panes.forEach(function (p) { if (!p.frame) draw(p, dt, t); }); });
  }

  // Hold the space from the start, so nothing below jumps when the model arrives.
  box.hidden = false;
  var note = el('div', 'pane'); note.appendChild(el('p', 'lab-load', 'Loading simulator…')); views.appendChild(note);
  flights.forEach(function (f) { var b = el('button', '', f.title); b.type = 'button'; b.disabled = true; list.appendChild(b); });
  AX.near($('#demos'), function () {
    AX.Drone3D.load('x500.glb').then(start).catch(function (e) { console.warn('Simulator unavailable:', e); box.hidden = true; });
  }, '900px');
})();
