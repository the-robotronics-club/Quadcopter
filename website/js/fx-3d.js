/* Interactive 3D: the avionics lab and the airframe lab. */
(function () {
  'use strict';
  var AX = window.AX, $ = AX.$, $all = AX.$all, el = AX.el;
  var COL = { dds: '#c98500', usb: '#3987e5', mav: '#d55181', csi: '#9085e9', uart: '#199e70', dc: '#99a3a8' };

  /* ---------- Shared viewer ---------- */
  function Viewer(T, host, opt) {
    var v = { T: T, yaw: opt.yaw || 0, pitch: opt.pitch || 0, spots: [] };
    var r = new T.WebGLRenderer({ antialias: true, alpha: true });
    r.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    r.toneMapping = T.ACESFilmicToneMapping;
    r.toneMappingExposure = 0.9;
    var cv = v.canvas = r.domElement, scene = v.scene = new T.Scene(), rig = v.rig = new T.Group();
    var pm = new T.PMREMGenerator(r);
    scene.environment = pm.fromScene(new T.RoomEnvironment(), 0.04).texture;
    pm.dispose();
    [[0xffffff, 2, 1, 3, 2], [0xffa02e, 3, -2.5, 0.8, -2]].forEach(function (d) {
      var l = new T.DirectionalLight(d[0], d[1]); l.position.set(d[2], d[3], d[4]); scene.add(l);
    });
    scene.add(rig);
    var cam = v.camera = new T.PerspectiveCamera(opt.fov, 1, 0.01, 10);
    cam.position.fromArray(opt.eye); cam.lookAt(0, 0, 0);
    host.textContent = '';
    host.appendChild(cv);
    cv.tabIndex = 0;
    cv.setAttribute('role', 'img');
    cv.setAttribute('aria-label', opt.label + ' Drag or use the arrow keys to rotate.');

    var drag = null, touched = 0, pos = new T.Vector3();
    cv.addEventListener('pointerdown', function (e) { drag = { x: e.clientX, y: e.clientY, far: 0 }; cv.setPointerCapture(e.pointerId); });
    cv.addEventListener('pointermove', function (e) {
      if (!drag) return;
      var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      drag.far += Math.abs(dx) + Math.abs(dy); drag.x = e.clientX; drag.y = e.clientY;
      v.yaw += dx * 0.009;
      if (e.pointerType === 'mouse') v.pitch = AX.clamp(v.pitch + dy * 0.007, -0.6, 1);
      touched = performance.now();
      AX.kick();
    });
    cv.addEventListener('pointerup', function (e) { if (drag && drag.far < 6 && opt.pick) pick(e); drag = null; });
    cv.addEventListener('pointercancel', function () { drag = null; });
    cv.addEventListener('keydown', function (e) {
      var k = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, -0.1], ArrowDown: [0, 0.1] }[e.key];
      if (!k) return;
      e.preventDefault();
      v.yaw += k[0]; v.pitch = AX.clamp(v.pitch + k[1], -0.6, 1); touched = performance.now(); AX.kick();
    });
    function pick(e) {
      var b = cv.getBoundingClientRect(), ray = new T.Raycaster();
      ray.setFromCamera(new T.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2), cam);
      var hit = ray.intersectObjects(rig.children, true).filter(function (h) { return h.object.visible && h.object.isMesh; })[0];
      if (hit) opt.pick(hit.object);
    }
    // A label that follows a point: at() returns a world position, or null to hide it.
    v.spot = function (text, at, onClick) {
      var b = el(onClick ? 'button' : 'div', 'spot');
      b.appendChild(el('span', '', text));
      if (onClick) { b.type = 'button'; b.setAttribute('aria-label', text); b.addEventListener('click', onClick); }
      host.appendChild(b);
      v.spots.push({ el: b, at: at });
      return b;
    };
    var w = 0, h = 0;
    function fit() {
      w = host.clientWidth; h = host.clientHeight;
      if (!w || !h) return;
      r.setSize(w, h, false);
      cam.aspect = w / h;
      cam.fov = opt.fov * Math.max(1, (opt.wide || 1.2) / cam.aspect);
      cam.updateProjectionMatrix();
      AX.kick();
    }
    new ResizeObserver(fit).observe(host);
    fit();
    v.run = function (frame) {
      v.loop = AX.loop(host, function (dt, t) {
        if (!drag && performance.now() - touched > 2500) v.yaw += dt * (opt.spin == null ? 0.16 : opt.spin);
        rig.rotation.set(v.pitch, v.yaw, 0);
        frame(dt, t);
        rig.updateMatrixWorld(true);
        var taken = [];
        v.spots.forEach(function (s) {
          var p = s.at(pos);
          if (p) p.project(cam);
          s.el.style.display = p ? '' : 'none';
          if (!p) return;
          var x = (p.x + 1) / 2 * w, y = (1 - p.y) / 2 * h;
          s.el.style.transform = 'translate(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px)';
          // Labels that would land on an earlier one stay hidden until the view turns.
          var clash = taken.some(function (q) { return Math.abs(q[0] - x) < 165 && Math.abs(q[1] - y) < 15; });
          s.el.classList.toggle('crowded', clash);
          if (!clash) taken.push([x, y]);
        });
        r.render(scene, cam);
      });
    };
    return v;
  }
  // GLTFLoader strips ':' and '.' from names but keeps the original in userData.
  function named(root, name) {
    var hit = null;
    root.traverse(function (o) { if (!hit && (o.userData.name || o.name) === name) hit = o; });
    return hit;
  }
  // Give a model its own materials, remembering how they looked.
  function own(root) {
    root.traverse(function (o) {
      if (!o.isMesh) return;
      o.material = o.material.clone();
      var m = o.material;
      o.userData.look = { color: m.color.clone(), map: m.map, metalness: m.metalness, roughness: m.roughness, emissive: m.emissive.clone(), emissiveMap: m.emissiveMap };
    });
  }
  function look(o, colour, glow) {
    o.traverse(function (x) {
      if (!x.isMesh) return;
      var m = x.material, k = x.userData.look;
      if (!colour) {
        m.color.copy(k.color); m.map = k.map; m.metalness = k.metalness; m.roughness = k.roughness; m.emissive.copy(k.emissive); m.emissiveMap = k.emissiveMap;
      } else {
        m.color.copy(colour); m.map = null; m.emissiveMap = null; m.metalness = 0; m.roughness = 0.7; m.emissive.copy(colour).multiplyScalar(glow == null ? 0.35 : glow);
      }
      m.needsUpdate = true;
    });
  }
  function ramp(T, k) {
    var stops = ['#3a2408', '#7a4a0c', '#c98500', '#ffcf87'], i = Math.min(Math.floor(AX.clamp(k, 0, 1) * 3), 2);
    return new T.Color(stops[i]).lerp(new T.Color(stops[i + 1]), AX.clamp(k, 0, 1) * 3 - i);
  }
  function html(side, parts) {
    side.textContent = '';
    parts.forEach(function (p) { if (p) side.appendChild(typeof p === 'string' ? el('p', '', p) : p); });
  }
  function kv(rows) {
    var d = el('div', 'kv');
    rows.forEach(function (r) { d.appendChild(el('span', '', r[0])); d.appendChild(el('b', '', r[1])); });
    return d;
  }
  function press(group, btn) { $all('button', group).forEach(function (b) { b.setAttribute('aria-pressed', String(b === btn)); }); }

  /* ---------- Avionics ---------- */
  // Pin order follows the Pixhawk connector standard (DS-009).
  var UART = [['VCC', '+5 V', 'dc'], ['TX', 'data out', 'out'], ['RX', 'data in', 'in'], ['CTS', 'clear to send', 'in'], ['RTS', 'ready to send', 'out'], ['GND', 'ground', 'dc']];
  var PARTS = {
    pixhawk_case_top: { z: 0.088, name: 'Pixhawk 6C lid', text: 'Keeps dust and prop wash off the barometer. The arrow marks the front of the aircraft.' },
    pixhawk_imu: { z: 0.066, name: 'IMU board', text: 'Accelerometers and gyros on their own soft-mounted, temperature-controlled board, so vibration and heat do not reach the attitude estimate.', kv: [['IMUs', 'ICM-42688-P, BMI055'], ['Mount', 'vibration-isolated']] },
    pixhawk_fmu: { z: 0.042, name: 'FMU board', text: 'The flight controller itself. PX4 runs here: attitude control, EKF2 and the failsafes keep working even if the Jetson stops.', kv: [['Processor', 'STM32H743'], ['Firmware', 'PX4 v1.14+']] },
    pixhawk_base: { z: 0.016, name: 'Base board and PWM outputs', text: 'Outputs 1–4 carry one signal wire to each speed controller, white wire facing up.', pins: [['SIG', 'throttle', 'out'], ['V+', 'servo rail', 'dc'], ['GND', 'ground', 'dc']], c: 'dc' },
    pixhawk_case_bottom: { z: 0, name: 'Pixhawk 6C case', text: 'Sits near the centre of gravity, under the payload deck.' },
    port_telem1: { z: 0.016, name: 'TELEM1 → SiK radio', text: 'The long-range link to QGroundControl at 433 or 915 MHz.', pins: UART, c: 'mav', kv: [['Protocol', 'MAVLink']] },
    port_telem2: { z: 0.016, name: 'TELEM2 → Jetson', text: 'The autonomy link. Setpoints come in from ROS 2 and PX4 state goes back out.', pins: UART, c: 'dds', kv: [['Protocol', 'uXRCE-DDS'], ['Baud', '921600'], ['Other end', 'ttyTHS1']] },
    port_gps1: { z: 0.016, name: 'GPS port → Holybro M10', text: 'Position over serial and the compass over I²C, in one cable up the mast.', pins: [['VCC', '+5 V', 'dc'], ['TX', 'data out', 'out'], ['RX', 'data in', 'in'], ['SCL', 'I²C clock', 'out'], ['SDA', 'I²C data', 'in'], ['GND', 'ground', 'dc']], c: 'uart' },
    port_power: { z: 0.016, name: 'POWER → PM02 module', text: 'Feeds the Pixhawk and reports battery voltage and current. This is what triggers the low-battery return.', pins: [['VCC', '+5 V', 'dc'], ['VCC', '+5 V', 'dc'], ['CUR', 'current sense', 'in'], ['VOLT', 'voltage sense', 'in'], ['GND', 'ground', 'dc'], ['GND', 'ground', 'dc']], c: 'dc' },
    port_usb: { z: 0.016, name: 'USB-C', text: 'Used on the bench to flash PX4 and to configure it in QGroundControl.' },
    port_i2c: { z: 0.016, name: 'I²C port', text: 'Spare bus for external sensors. Left empty on this build.', pins: [['VCC', '+5 V', 'dc'], ['SCL', 'clock', 'out'], ['SDA', 'data', 'in'], ['GND', 'ground', 'dc']], c: 'uart' },
    port_rc: { z: 0.016, name: 'RC IN → R81 receiver', text: 'SBUS from the pilot’s transmitter. Manual control overrides the autonomy at any time.', c: 'uart', kv: [['Protocol', 'SBUS']] },
    jetson_fan: { z: 0.095, name: 'Fan', text: 'Pulls air down through the fins. Try switching it off in the Heat view.' },
    jetson_heatsink: { z: 0.062, name: 'Heatsink', text: 'Spreads heat from the module. Thermal headroom limits how long YOLOv8 can run at full rate.' },
    jetson_module: { z: 0.034, name: 'Jetson Orin Nano module', text: 'Runs ROS 2: visual odometry, mapping, YOLOv8 detection and the planner.', kv: [['Memory', '8 GB'], ['CPU', '6-core Cortex-A78AE'], ['GPU', '1024-core Ampere']] },
    jetson_carrier: { z: 0, name: 'Carrier board', text: 'USB 3 for the RealSense, CSI for the IMX219 and a 40-pin header whose UART goes to TELEM2.', pins: [['8', 'UART TX', 'out'], ['10', 'UART RX', 'in'], ['6', 'ground', 'dc']], c: 'dds' }
  };
  var JX = -0.083, PX = 0.058;

  function avionics(r) {
    var T = r.T, box = $('#avionics'), host = $('#av-view'), side = $('#av-side'), slider = $('#av-explode');
    var v = Viewer(T, host, { fov: 26, eye: [0, 0.29, 0.43], yaw: -0.35, spin: 0.1, wide: 1.5, label: '3D model of the Pixhawk 6C and Jetson Orin Nano.', pick: function (o) { while (o && !PARTS[o.name]) o = o.parent; if (o && mode === 'parts') choose(o.name); } });
    var model = r.scene.clone(true);
    own(model); v.rig.add(model);
    var frame = named(model, 'avionics'), nodes = {}, mode = 'parts', chosen = null, explode = 0, target = 0;
    Object.keys(PARTS).forEach(function (n) { nodes[n] = named(model, n); nodes[n].position.x = n.indexOf('jetson') ? PX : JX; });

    function pins(p) {
      var d = el('div', 'pins');
      p.pins.forEach(function (q, i) {
        var row = el('div'), w = el('span', 'wire ' + q[2]);
        w.style.setProperty('--c', q[2] === 'dc' ? COL.dc : COL[p.c]);
        row.title = q[1];
        row.appendChild(el('i', '', p.pins.length === 3 && p.c === 'dds' ? q[0] : String(i + 1)));
        row.appendChild(el('b', '', p.pins.length === 3 && p.c === 'dds' ? q[1].replace('UART ', '') : q[0]));
        row.appendChild(w); d.appendChild(row);
      });
      return d;
    }
    function choose(n) {
      if (chosen) look(nodes[chosen]);
      chosen = n;
      if (!n) return;
      var p = PARTS[n];
      look(nodes[n], new T.Color('#ffa02e'), 0.45);
      html(side, [el('h4', '', p.name), p.text, p.pins && pins(p), p.kv && kv(p.kv)]);
      Object.keys(spots).forEach(function (k) { spots[k].classList.toggle('on', k === n); });
      AX.kick();
    }
    var spots = {};
    function corner(n, out) {
      var b = boxes[n];
      out.set((b.min.x + b.max.x) / 2, n.indexOf('port') ? b.min.y * 0.8 : (b.min.y + b.max.y) / 2, (b.min.z + b.max.z) / 2);
      return out.add(nodes[n].position).applyMatrix4(frame.matrixWorld);
    }
    // Bounding boxes in the z-up frame the parts were modelled in.
    var boxes = {};
    v.rig.updateMatrixWorld(true);
    var inv = frame.matrixWorld.clone().invert();
    Object.keys(nodes).forEach(function (n) { boxes[n] = new T.Box3().setFromObject(nodes[n]).applyMatrix4(inv); boxes[n].translate(nodes[n].position.clone().negate()); });
    Object.keys(PARTS).forEach(function (n) {
      spots[n] = v.spot(PARTS[n].name, function (out) { return mode === 'parts' && (explode > 0.25 || chosen === n) ? corner(n, out) : null; }, function () { choose(n); });
    });

    // Cables, in the same frame. Each end may move with a part as it lifts.
    var J = function (x, y, z) { return [JX + x, y, z, 'jetson_carrier']; }, P = function (x, y) { return [PX + x, y, 0.0065, 'port_telem2']; };
    var CABLES = [
      { p: 'usb', name: 'USB 3.0', from: 'RealSense D435i', a: [-0.13, -0.12, 0.05], b: J(0, -0.041, 0.014) },
      { p: 'csi', name: 'CSI', from: 'IMX219', a: [-0.2, 0.03, 0.045], b: J(-0.05, 0.01, 0.009) },
      { p: 'dds', name: 'uXRCE-DDS', from: '', a: J(0.02, 0.036, 0.016), b: P(-0.044, 0), both: 1 },
      { p: 'mav', name: 'MAVLink', from: 'SiK radio', a: [0.02, -0.11, 0.05], b: P(-0.044, -0.0135), both: 1 },
      { p: 'uart', name: 'UART and SBUS', from: 'M10 GPS', a: [-0.005, 0.11, 0.07], b: P(-0.044, 0.0135) },
      { p: 'uart', from: 'R81 receiver', a: [0.17, 0.07, 0.05], b: P(0.044, 0.016) },
      { p: 'dc', name: 'PWM and power', from: 'ESCs → motors', a: [0.07, 0.12, 0.04], b: [PX, 0.024, 0.01, 'pixhawk_base'], out: 1 },
      { p: 'dc', from: '4S battery', a: [0.17, -0.06, 0.04], b: P(0.044, -0.0135) }
    ];
    var wires = new T.Group(), ball = new T.SphereGeometry(0.0021, 10, 8);
    frame.add(wires);
    CABLES.forEach(function (c) {
      c.mat = new T.MeshBasicMaterial({ color: COL[c.p], transparent: true, opacity: 0.55 });
      c.hot = new T.MeshBasicMaterial({ color: new T.Color(COL[c.p]).lerp(new T.Color('#ffffff'), 0.45) });
      c.tube = new T.Mesh(new T.BufferGeometry(), c.mat);
      wires.add(c.tube);
      c.dots = [0, 1, 2, 3].map(function () { var m = new T.Mesh(ball, c.hot); wires.add(m); return m; });
      if (c.from) v.spot(c.from, function (out) { return mode === 'signals' ? out.fromArray(c.a).applyMatrix4(frame.matrixWorld) : null; }).classList.add('on');
    });
    var built = -1;
    function cables() {
      if (Math.abs(built - explode) < 0.002) return;
      built = explode;
      CABLES.forEach(function (c) {
        var e = [c.a, c.b].map(function (q) { return new T.Vector3(q[0], q[1], q[2] + (q[3] ? PARTS[q[3]].z * explode : 0)); });
        var mid = e[0].clone().add(e[1]).multiplyScalar(0.5); mid.z += 0.035;
        c.curve = new T.CatmullRomCurve3([e[0], mid, e[1]]);
        c.tube.geometry.dispose();
        c.tube.geometry = new T.TubeGeometry(c.curve, 28, 0.0008, 6);
      });
    }

    /* Packets: a real MAVLink 2 heartbeat, built and checksummed here. */
    var seq = 0, packetTimer = 0;
    function heartbeat() {
      var b = [0xFD, 9, 0, 0, seq & 255, 1, 1, 0, 0, 0, 0, 0, 6, 0, 2, 12, 157, 4, 3], crc = 0xffff;
      b.slice(1).concat(50).forEach(function (x) { // 50 = CRC_EXTRA of HEARTBEAT
        var t = (x ^ (crc & 255)) & 255; t = (t ^ (t << 4)) & 255;
        crc = ((crc >> 8) ^ (t << 8) ^ (t << 3) ^ (t >> 4)) & 0xffff;
      });
      return b.concat(crc & 255, crc >> 8).map(function (x) { return ('0' + x.toString(16)).slice(-2).toUpperCase(); });
    }
    function cells(list) {
      var d = el('div', 'frame');
      list.forEach(function (f) { var s = el('span', f[2] ? 'pay' : '', f[1]); s.title = f[0]; d.appendChild(s); });
      return d;
    }
    function packets() {
      var h = heartbeat();
      html(side, [el('h4', '', 'Packets on the wire'),
        'MAVLink on TELEM1. This heartbeat is built and checksummed in your browser, byte for byte as PX4 would send it.',
        cells([['start', h[0]], ['payload length', h[1]], ['flags', h[2] + ' ' + h[3]], ['sequence', h[4]], ['system, component', h[5] + ' ' + h[6]], ['message id 0', h.slice(7, 10).join(' ')], ['payload', h.slice(10, 19).join(' '), 1], ['checksum', h.slice(19).join(' ')]]),
        kv([['Message', 'HEARTBEAT (0)'], ['Sequence', String(seq & 255)], ['Vehicle', 'quadrotor, PX4']]),
        'uXRCE-DDS on TELEM2. Teleop sends this setpoint 20 times a second.',
        cells([['start flag', '7E'], ['addresses', 'src dst'], ['length', 'len'], ['ROS 2 message', '/fmu/in/trajectory_setpoint', 1], ['checksum', 'CRC16']]),
        kv([['velocity', '[x, y, z] m/s'], ['position', 'NaN (unused)'], ['yawspeed', 'rad/s']])]);
    }
    function signals() {
      var l = el('div', 'legend');
      CABLES.filter(function (c) { return c.name; }).forEach(function (c) {
        var s = el('span', '', c.name), i = el('i'); i.style.setProperty('--c', COL[c.p]);
        s.insertBefore(i, s.firstChild);
        s.appendChild(el('small', '', { usb: 'depth + IMU', csi: 'RGB video', dds: 'setpoints, state', mav: 'ground station', uart: 'GPS, pilot', dc: 'motors, battery' }[c.p]));
        l.appendChild(s);
      });
      html(side, [el('h4', '', 'Signal path'), 'Cameras feed the Jetson. The Jetson sends setpoints over TELEM2. The Pixhawk turns them into four motor signals.', l]);
    }

    /* Heat: first-order model, two settings. */
    var temp = { soc: 38 }, load = 0.6, fan = true, readout = null, tint = 0;
    function heatPanel() {
      var rg = el('label', 'row-lab', 'Jetson load'), i = el('input'), f = el('label', 'row-lab'), cb = el('input');
      i.type = 'range'; i.min = 0; i.max = 100; i.value = load * 100;
      i.addEventListener('input', function () { load = i.value / 100; AX.kick(); });
      rg.appendChild(i);
      cb.type = 'checkbox'; cb.checked = fan;
      cb.addEventListener('change', function () { fan = cb.checked; AX.kick(); });
      f.style.display = 'flex'; f.style.gap = '0.5rem'; f.appendChild(cb); f.appendChild(document.createTextNode('Fan on'));
      readout = el('b', '', '');
      var k = el('div', 'kv'); k.appendChild(el('span', '', 'Module')); k.appendChild(readout);
      var ends = el('div', 'ramp-ends'); ends.appendChild(el('span', '', '25 °C')); ends.appendChild(el('span', '', '95 °C'));
      html(side, [el('h4', '', 'Heat'), 'See how load and cooling change the Jetson’s temperature.', rg, f, k, el('div', 'ramp'), ends, 'Simplified model, sped up. Not measured on our hardware.']);
    }
    function heat(dt) {
      var want = 25 + (7 + 8 * load) * (fan ? 2.2 : 4.6);
      temp.soc = AX.ease(temp.soc, want, fan ? 0.7 : 0.35, dt);
      if ((tint += dt) < 0.12 && dt) return;
      tint = 0;
      var d = temp.soc - 25, at = { jetson_module: d, jetson_heatsink: d * 0.82, jetson_fan: d * 0.35, jetson_carrier: d * 0.42, pixhawk_fmu: 19, pixhawk_imu: 22, pixhawk_base: 12 };
      Object.keys(nodes).forEach(function (n) { look(nodes[n], ramp(T, (at[n] || 7) / 70), 0.12); });
      if (readout) readout.textContent = Math.round(temp.soc) + ' °C' + (temp.soc > 85 ? ' · throttling risk' : '');
    }
    function setMode(m) {
      mode = m;
      $all('[data-mode]', box).forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-mode') === m)); });
      chosen = null;
      Object.keys(nodes).forEach(function (n) { look(nodes[n]); spots[n].classList.remove('on'); });
      wires.visible = m === 'signals' || m === 'packets';
      if (m === 'parts') choose('port_telem2');
      if (m === 'signals') signals();
      if (m === 'packets') packets();
      if (m === 'heat') heatPanel();
      AX.kick();
    }
    $all('[data-mode]', box).forEach(function (b) { b.addEventListener('click', function () { setMode(b.getAttribute('data-mode')); }); });
    slider.addEventListener('input', function () { target = slider.value / 100; AX.kick(); });
    setMode('parts');
    v.run(function (dt, t) {
      explode = AX.ease(explode, target, 7, dt);
      Object.keys(nodes).forEach(function (n) { nodes[n].position.z = PARTS[n].z * explode; });
      model.position.y = -0.045 * explode;
      if (wires.visible) {
        cables();
        CABLES.forEach(function (c, i) {
          var on = mode === 'signals' || c.p === 'dds' || c.p === 'mav';
          c.tube.visible = on;
          c.dots.forEach(function (m, j) {
            var k = (t * 0.32 + j / 4 + i * 0.13) % 1;
            if (c.out || (c.both && j % 2)) k = 1 - k;
            m.visible = on;
            m.scale.setScalar(mode === 'packets' ? 1.7 : 1);
            c.curve.getPoint(k, m.position);
          });
        });
        if (mode === 'packets' && (packetTimer += dt) > 1) { packetTimer = 0; seq++; packets(); }
      }
      if (mode === 'heat') heat(dt);
    });
    // Opens up by itself the first time it is seen.
    AX.near(host, function () { if (!AX.still() && slider.value === '0') { target = 0.75; slider.value = 75; } }, '-30%');
  }

  /* ---------- Airframe ---------- */
  // Masses in grams, rounded. mode: payload can be taken off.
  var AF = [
    { id: 'frame', nodes: ['base_link_visual:CarbonFiber'], name: 'Carbon-fibre frame', g: 610, text: 'X500 V2, 500 mm between opposite motors. The arms slot into two centre plates.', up: [0, 0, 0] },
    { id: 'm0', nodes: ['rotor_0', '5010_motor_base_0:Material.003'], name: 'Motors and propellers', g: 65, text: 'Four 2216 KV920 motors with 10-inch 1045 propellers. Two spin each way so their torque cancels out.', up: [0.12, -0.12, 0.09] },
    { id: 'm1', nodes: ['rotor_1', '5010_motor_base_1:Material.003'], g: 65, up: [-0.12, 0.12, 0.09] },
    { id: 'm2', nodes: ['rotor_2', '5010_motor_base_2:Material.003'], g: 65, up: [0.12, 0.12, 0.09] },
    { id: 'm3', nodes: ['rotor_3', '5010_motor_base_3:Material.003'], g: 65, up: [-0.12, -0.12, 0.09] },
    { id: 'fc', nodes: ['base_link_visual:FMUK66', 'base_link_visual:FMURubber'], name: 'Flight controller', g: 35, text: 'Pixhawk 6C running PX4, close to the centre of gravity on soft mounts. The model shows a similar Pixhawk board.', up: [0, 0, 0.075] },
    { id: 'gear', nodes: ['base_link_visual:LandingPlastic', 'base_link_visual:LandingFoam', 'base_link_visual:LandingRubber'], name: 'Landing gear', text: 'Foam-padded skids that leave room for the battery and downward sensors.', up: [0, 0, -0.14] },
    { id: 'rails', nodes: ['base_link_visual:RailsRubber', 'base_link_visual:RailsAntennaHolder'], up: [0, 0, -0.05] },
    { id: 'deck', nodes: ['payload_deck'], name: 'Payload deck', text: 'Carries the Jetson and the sensors above the autopilot.', up: [0, 0, 0.13] },
    { id: 'jetson', nodes: ['jetson_orin_nano'], chip: 'Jetson', name: 'Jetson Orin Nano', g: 176, text: 'Companion computer for vision, mapping and planning.', up: [0, 0, 0.21] },
    { id: 'd435', nodes: ['realsense_d435i'], chip: 'D435i', name: 'RealSense D435i', g: 72, text: 'Depth camera with a built-in IMU. Feeds odometry and the obstacle map.', up: [0.13, 0, 0.02] },
    { id: 'imx', nodes: ['imx219_camera'], chip: 'IMX219', name: 'IMX219 camera', g: 3, text: 'RGB video for YOLOv8 detection.', up: [0.12, 0, -0.07] },
    { id: 'gps', nodes: ['gps_m10'], chip: 'GPS', name: 'Holybro M10 GPS', g: 32, text: 'On a mast, so the compass stays clear of motor currents.', up: [-0.1, 0, 0.16] },
    { id: 'lidar', nodes: ['lidar_2d'], chip: 'Lidar', name: '2D lidar', g: 370, text: 'Used in the AirMouse simulation to navigate a maze. It is not on the hardware parts list yet.', up: [0, 0, 0.28] },
    { id: 'lw20', nodes: ['lw20_rangefinder'], chip: 'LW20', name: 'LW20 rangefinder', g: 20, text: 'Looks down to measure height above ground. Simulation only for now.', up: [0.02, 0, -0.1] }
  ];
  var BATTERY = 480, THRUST = 3400;

  function airframe(r) {
    var T = r.T, host = $('#af-view'), side = $('#af-side'), chips = $('#af-payload');
    var model = r.scene.clone(true), center = new T.Box3().setFromObject(model).getCenter(new T.Vector3());
    own(model);
    var v = Viewer(T, host, { fov: 27, eye: [0, 0.7, 1.45], yaw: -0.85, spin: 0.14, wide: 1.35, label: '3D model of the X500 V2 with its payload.', pick: function (o) {
      for (; o; o = o.parent) for (var i = 0; i < AF.length; i++) if (AF[i].list.indexOf(o) !== -1) return choose(AF[i].id[0] === 'm' ? AF[1] : AF[i]);
    } });
    model.position.sub(center);
    v.rig.add(model);
    var base = named(model, 'base_link'), root = named(model, 'x500');
    var rotors = [0, 1, 2, 3].map(function (i) { return named(model, 'rotor_' + i); });
    v.rig.updateMatrixWorld(true);
    AF.forEach(function (p) {
      p.list = p.nodes.map(function (n) { return named(model, n); }).filter(Boolean);
      p.home = p.list.map(function (n) { return n.position.clone(); });
      p.on = p.k = 1; p.vel = 0;
      var b = new T.Box3(); p.list.forEach(function (n) { b.expandByObject(n); });
      p.mid = base.worldToLocal(b.getCenter(new T.Vector3()));
    });
    var open = 0, target = 0, weigh = false, current = null, bat = 16.8;

    // Centre of mass marker
    var com = new T.Mesh(new T.SphereGeometry(0.011, 20, 14), new T.MeshBasicMaterial({ color: '#ffffff' })), cg = new T.Vector3();
    com.material.depthTest = false; com.renderOrder = 9; com.visible = false;
    base.add(com);
    var comSpot = v.spot('Centre of mass', function (out) { return weigh ? base.localToWorld(out.copy(com.position)) : null; });
    comSpot.classList.add('on');
    function mass(out) {
      var m = BATTERY; out.set(0, 0, -0.03).multiplyScalar(BATTERY);
      AF.forEach(function (p) { if (p.g && p.on) { m += p.g; out.addScaledVector(p.mid, p.g); } });
      out.multiplyScalar(1 / m);
      return m;
    }
    function paint() {
      AF.forEach(function (p) {
        p.list.forEach(function (n) {
          if (weigh) look(n, p.g ? ramp(T, Math.sqrt(p.g / 610)) : new T.Color('#2a3136'), 0.1);
          else look(n, p === current ? new T.Color('#ffa02e') : null, 0.35);
        });
      });
      com.visible = weigh;
    }
    function panel() {
      var m = mass(cg), payload = AF.reduce(function (a, p) { return a + (p.chip && p.on ? p.g : 0); }, 0);
      var off = Math.hypot(cg.x, cg.y) * 1000, ends = null;
      if (weigh) { ends = el('div', 'ramp-ends'); ends.appendChild(el('span', '', 'lighter')); ends.appendChild(el('span', '', 'heavier')); }
      var c = current || { name: 'X500 V2', text: 'Drag to turn it. Select a marker for details, or take payload off and watch the weight and balance change.' };
      html(side, [el('h4', '', c.name), c.text,
        c.g && kv([['Mass', '≈ ' + c.g + ' g' + (c.id === 'm0' ? ' each' : '')]]),
        weigh && el('div', 'ramp'), ends,
        kv([['Payload', payload + ' g of 1500 g'], ['Take-off mass', '≈ ' + (m / 1000).toFixed(2) + ' kg'], ['Centre of mass', off.toFixed(0) + ' mm off centre']]),
        el('p', '', 'Approximate component masses, with a 480 g battery that is not drawn.')]);
    }
    function choose(p) {
      current = p;
      AF.forEach(function (q) { if (q.spot) q.spot.classList.toggle('on', q === p); });
      paint(); panel(); AX.kick();
    }
    AF.forEach(function (p) {
      if (!p.name) return;
      p.spot = v.spot(p.name, function (out) {
        if (!p.on) return null;
        out.copy(p.mid);
        if (p.id === 'gear') out.z -= 0.06;
        if (p.id === 'frame') out.set(0.1, -0.1, p.mid.z);
        return base.localToWorld(out.addScaledVector(p.off || (p.off = new T.Vector3()), 1));
      }, function () { choose(p); });
      if (!p.chip) return;
      var b = el('button', '', p.chip);
      b.type = 'button'; b.setAttribute('aria-pressed', 'true');
      b.addEventListener('click', function () {
        p.on = p.on ? 0 : 1;
        b.setAttribute('aria-pressed', String(!!p.on));
        if (p.on) AX.Sound.blip(520, 0.08);
        choose(p.on ? p : null);
      });
      chips.appendChild(b);
    });
    $('#af-weight').addEventListener('click', function () { weigh = !weigh; this.setAttribute('aria-pressed', String(weigh)); paint(); panel(); AX.kick(); });
    $('#af-explode').addEventListener('click', function () {
      target = target ? 0 : 1;
      this.setAttribute('aria-pressed', String(!!target));
      this.textContent = target ? 'Reassemble' : 'Disassemble';
      host.classList.toggle('spots-all', !!target);
      AX.kick();
    });
    panel();
    var out = {}; ['alt', 'vel', 'pitch', 'thr', 'bat'].forEach(function (k) { out[k] = $('#af-' + k); });
    var tick = 1;
    v.run(function (dt, t) {
      open = AX.ease(open, target, 5, dt);
      AF.forEach(function (p) {
        // Payload springs back into place with a small overshoot: the "snap".
        if (dt) { p.vel += ((p.on - p.k) * 190 - p.vel * 17) * dt; p.k += p.vel * dt; } else { p.k = p.on; p.vel = 0; }
        var away = 1 - p.k, off = p.off || (p.off = new T.Vector3());
        off.set(p.up[0], p.up[1], p.up[2]).multiplyScalar(open + away * 1.3);
        p.list.forEach(function (n, i) { n.position.copy(p.home[i]).add(off); n.visible = p.on || away < 0.93; });
      });
      rotors.forEach(function (n, i) { n.rotation.z = (i < 2 ? 1 : -1) * t * 26 * (1 - open); });
      v.rig.position.y = Math.sin(t * 1.2) * 0.008 * (1 - open) - open * 0.03;
      v.rig.scale.setScalar(1 - open * 0.25);
      var m = mass(cg);
      com.position.x = AX.ease(com.position.x, cg.x, 6, dt); com.position.y = AX.ease(com.position.y, cg.y, 6, dt); com.position.z = cg.z;
      if ((tick += dt) < 0.2 && dt) return;
      tick = 0;
      bat = bat < 14.4 ? 16.8 : bat - 0.0012;
      var fly = 1 - open;
      out.alt.textContent = ((2 + Math.sin(t * 1.2) * 0.06) * fly).toFixed(2) + ' m';
      out.vel.textContent = Math.abs(Math.cos(t * 1.2) * 0.07 * fly).toFixed(2) + ' m/s';
      out.pitch.textContent = (v.pitch * 57.3).toFixed(0) + '°';
      out.thr.textContent = Math.round(m / THRUST * 100 * fly + Math.sin(t * 5) * fly) + '%';
      out.bat.textContent = bat.toFixed(2) + ' V';
    });
  }

  function boot(id, file, start) {
    var box = $(id);
    if (!box) return;
    box.hidden = false;
    AX.near(box, function () {
      AX.Drone3D.load(file).then(start).catch(function (e) {
        console.warn('3D view unavailable:', e);
        box.hidden = true;
      });
    }, '700px');
  }
  boot('#avionics', 'avionics.glb', avionics);
  boot('#airframe', 'x500.glb', airframe);
})();
