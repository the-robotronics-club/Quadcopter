(function () {
  'use strict';

  var navToggle = document.getElementById('nav-toggle');
  var navLinks = document.getElementById('nav-links');

  function closeNav() {
    navLinks.classList.remove('open');
    navToggle.setAttribute('aria-expanded', 'false');
  }

  if (navToggle) {
    navToggle.addEventListener('click', function () {
      var open = navLinks.classList.toggle('open');
      navToggle.setAttribute('aria-expanded', String(open));
    });
  }

  document.querySelectorAll('.nav-links a').forEach(function (link) {
    link.addEventListener('click', closeNav);
  });

  document.addEventListener('click', function (event) {
    if (!navLinks) return;
    var inHeader = navLinks.contains(event.target) || navToggle.contains(event.target);
    if (!inHeader && navLinks.classList.contains('open')) {
      closeNav();
    }
  });

  var header = document.getElementById('site-header');
  var backToTop = document.getElementById('back-to-top');
  if (header && backToTop) {
    var scrolled = function () {
      header.classList.toggle('scrolled', window.scrollY > 8);
      backToTop.classList.toggle('show', window.scrollY > 480);
    };
    window.addEventListener('scroll', scrolled, { passive: true });
    scrolled();
  }

  var year = document.getElementById('year');
  if (year) {
    year.textContent = String(new Date().getFullYear());
  }

  var revealSelectors = '.section-head, .panel, .feature-item, .arch-card, .spec-table, .chip, .step, .demo-card, .lab, .flow, .sim, .live-card, .stat-tile, .scope, .compass-card, .net-card, .term-demo';
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Siblings follow each other in; the delay is cleared afterwards so it never slows hover effects.
  function staggerWithin(elements) {
    var counts = new Map();
    elements.forEach(function (el) {
      var n = counts.get(el.parentNode) || 0;
      counts.set(el.parentNode, n + 1);
      el.style.transitionDelay = Math.min(n * 90, 540) + 'ms';
    });
  }

  var revealEls = Array.prototype.slice.call(document.querySelectorAll(revealSelectors));
  if (reduceMotion) {
    revealEls.forEach(function (el) { el.classList.add('in-view'); });
  } else {
    staggerWithin(revealEls);
    revealEls.forEach(function (el) { el.classList.add('reveal'); });
    if ('IntersectionObserver' in window) {
      var revealObserver = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add('in-view');
            revealObserver.unobserve(entry.target);
            setTimeout(function () {
              entry.target.classList.remove('reveal', 'in-view');
              entry.target.style.transitionDelay = '';
            }, 1500);
          }
        });
      }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
      revealEls.forEach(function (el) { revealObserver.observe(el); });
    } else {
      revealEls.forEach(function (el) { el.classList.add('in-view'); });
    }
  }

  var navAnchors = Array.prototype.slice.call(document.querySelectorAll('.nav-links a[href^="#"]'));
  var sections = navAnchors
    .map(function (a) { return document.querySelector(a.getAttribute('href')); })
    .filter(Boolean);

  function setActive(id) {
    navAnchors.forEach(function (a) {
      var active = a.getAttribute('href') === '#' + id;
      a.classList.toggle('active', active);
    });
  }

  if ('IntersectionObserver' in window && sections.length) {
    var sectionObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          setActive(entry.target.id);
        }
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    sections.forEach(function (s) { sectionObserver.observe(s); });
  }

  var typed = document.querySelector('.typewriter');
  if (typed && !reduceMotion) {
    var text = typed.textContent;
    var speed = 18;
    var i = 0;
    typed.classList.add('typing');
    typed.textContent = '';
    function typeNext() {
      if (i < text.length) {
        typed.textContent = text.slice(0, ++i);
        setTimeout(typeNext, speed);
      } else {
        typed.classList.remove('typing');
      }
    }
    setTimeout(typeNext, 400);
  }
})();

/* ===== AEROXMD live systems (mission-control layer, adapted from RMD.SYS) ===== */
(function () {
  'use strict';

  var AEROXMD_CONFIG = {
    org: 'the-robotronics-club',
    primaryRepo: 'quadcopter',
    galleryRepo: 'quadcopter',
    galleryPath: 'website/assets/gallery',
    featuredRepositories: ['quadcopter'],
    cacheDuration: 900000,
    topicsToDomain: {
      'ros2': 'autonomy', 'ros': 'autonomy', 'px4': 'flight', 'mavlink': 'flight',
      'opencv': 'vision', 'yolo': 'vision', 'detection': 'vision', 'tracking': 'vision',
      'gazebo': 'sim', 'sitl': 'sim', 'simulation': 'sim',
      'jetson': 'compute', 'cuda': 'compute', 'tensorrt': 'compute', 'edge': 'compute',
      'ekf': 'autonomy', 'vio': 'autonomy', 'planning': 'autonomy', 'control': 'flight'
    }
  };

  var CURATED = {
    'quadcopter': {
      mission: 'AXM-001', title: 'AEROXMD Full-Stack Autonomy', domain: 'autonomy',
      status: 'ACTIVE', blurb: 'Flagship open-source aerial navigation framework for mountain terrain.',
      tech: 'ros2 px4 jetson gazebo', objective: 'Deliver a rugged, reproducible autonomy stack on Pixhawk 6C + Jetson Orin Nano.',
      arch: 'Pixhawk 6C (PX4) over uXRCE-DDS to Jetson; VIO+EKF, occupancy-grid planning, YOLOv8 perception.',
      results: 'SITL-verified bringup; keyboard teleop with offboard arm sequence; bench-tested failsafes.',
      challenges: 'GPS-denied drift, Jetson thermal envelope, TELEM2 baud reliability.'
    },
    'vio-ekf': {
      mission: 'AXM-011', title: 'VIO + EKF State Estimation', domain: 'autonomy',
      status: 'BENCH-TESTED', blurb: 'RealSense D435i visual-inertial odometry fused for GPS-denied hold.',
      tech: 'ros2 vio ekf realsense', objective: 'Stable odometry without GPS for indoor and valley flights.',
      arch: 'D435i depth+IMU into VIO frontend, EKF fusion, /fmu/out attitude cross-check.',
      results: 'Bench drift within test envelope; SITL hold verified.', challenges: 'Vibration coupling, exposure swings.'
    },
    'planner': {
      mission: 'AXM-012', title: '3D Trajectory Planning', domain: 'autonomy',
      status: 'SIM-VERIFIED', blurb: 'Dynamic occupancy-grid mapping with real-time 3D path optimization.',
      tech: 'ros2 planning occupancy-grid', objective: 'Collision-free trajectories in cluttered mountain proxies.',
      arch: 'Voxel grid updater, kinodynamic planner, trajectory optimizer over ROS 2 graph.',
      results: 'Gazebo obstacle courses cleared in SITL.', challenges: 'Replan latency vs map resolution.'
    },
    'yolov8-edge': {
      mission: 'AXM-013', title: 'YOLOv8 Edge Perception', domain: 'vision',
      status: 'ACTIVE', blurb: 'Onboard detection, landing-zone recognition and visual tracking on Jetson GPU.',
      tech: 'yolo opencv cuda tensorrt', objective: 'Real-time detection at the edge without a ground link.',
      arch: 'IMX219 CSI feed, TensorRT-optimized YOLOv8, tracker handoff to planner.',
      results: 'Live detection overlay in field trials prep.', challenges: 'Frame-rate vs power budget.'
    },
    'failsafe-rtl': {
      mission: 'AXM-014', title: 'Fail-Safe + RTL Triggers', domain: 'flight',
      status: 'BENCH-TESTED', blurb: 'Return-to-launch, obstacle fallback and low-battery management.',
      tech: 'px4 mavlink failsafe', objective: 'Deterministic safe recovery on link, obstacle or battery faults.',
      arch: 'PX4 failsafe params + companion monitor node commanding RTL/offboard hold.',
      results: 'SITL RTL and low-battery triggers verified.', challenges: 'RC override arbitration.'
    },
    'sitl-gazebo': {
      mission: 'AXM-015', title: 'SITL + Gazebo Pipeline', domain: 'sim',
      status: 'ACTIVE', blurb: 'Full software-in-the-loop loop with PX4 SITL, Gazebo and MicroXRCE agent.',
      tech: 'gazebo sitl px4 micro-ros', objective: 'One-command simulated flight before any hardware arm.',
      arch: 'Agent on UDP 8888, PX4 SITL client, bringup launch, teleop velocity setpoints.',
      results: 'Documented 3-terminal bringup; CI-friendly.', challenges: 'Gazebo/PX4 version pinning.'
    }
  };

  var FALLBACK_REPOS = [
    { name: 'quadcopter', description: 'Autonomous quadcopter framework (ROS 2 + PX4 + Jetson).', stargazers_count: 0, forks_count: 0, language: 'Python', topics: ['ros2', 'px4'], updated_at: '', html_url: 'https://github.com/the-robotronics-club/quadcopter', homepage: '' },
    { name: 'vio-ekf', description: 'VIO + EKF state estimation bench.', stargazers_count: 0, forks_count: 0, language: 'C++', topics: ['vio'], updated_at: '', html_url: '#missions', homepage: '' },
    { name: 'planner', description: '3D trajectory planning notes.', stargazers_count: 0, forks_count: 0, language: 'Python', topics: ['planning'], updated_at: '', html_url: '#missions', homepage: '' },
    { name: 'yolov8-edge', description: 'Edge perception pipeline.', stargazers_count: 0, forks_count: 0, language: 'Python', topics: ['yolo'], updated_at: '', html_url: '#missions', homepage: '' },
    { name: 'failsafe-rtl', description: 'Fail-safe triggers.', stargazers_count: 0, forks_count: 0, language: 'C', topics: ['px4'], updated_at: '', html_url: '#missions', homepage: '' },
    { name: 'sitl-gazebo', description: 'SITL simulation support.', stargazers_count: 0, forks_count: 0, language: 'CMake', topics: ['gazebo'], updated_at: '', html_url: '#missions', homepage: '' }
  ];

  var EXPERIMENTS = [
    { id: 'T-01', name: 'Offboard arm sequence', result: 'Arms after ~30 setpoints at 20 Hz; RC override held.' },
    { id: 'T-02', name: 'RTL trigger', result: 'SITL return verified; QGC preflight green.' },
    { id: 'T-03', name: 'VIO bench', result: 'Indoor hold within envelope; vibration isolation next.' }
  ];

  var SKILL_TREE = [
    { name: 'ROS 2 Humble', cat: 'autonomy', tech: 'ros2' },
    { name: 'PX4 v1.14+', cat: 'flight', tech: 'px4' },
    { name: 'Jetson Orin', cat: 'compute', tech: 'jetson' },
    { name: 'YOLOv8', cat: 'vision', tech: 'yolo' },
    { name: 'Gazebo SITL', cat: 'sim', tech: 'gazebo' },
    { name: 'OpenCV', cat: 'vision', tech: 'opencv' },
    { name: 'uXRCE-DDS', cat: 'flight', tech: 'micro-ros' },
    { name: 'EKF / VIO', cat: 'autonomy', tech: 'ekf' }
  ];

  function $(s, r) { return (r || document).querySelector(s); }
  function $all(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }

  // fx-*.js listen for these to animate fresh data.
  function emit(name) { document.dispatchEvent(new CustomEvent('ax:' + name)); }

  function toast(msg) {
    var t = $('#toast');
    if (!t) return;
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(t._h);
    t._h = setTimeout(function () { t.hidden = true; }, 2600);
  }

  function timeAgo(iso) {
    if (!iso) return 'date unknown';
    try {
      var d = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
      if (d < 60) return d + 's ago';
      if (d < 3600) return Math.floor(d / 60) + 'm ago';
      if (d < 86400) return Math.floor(d / 3600) + 'h ago';
      return Math.floor(d / 86400) + 'd ago';
    } catch (e) { return ''; }
  }

  function storeGet(k) {
    try {
      var v = JSON.parse(localStorage.getItem(k) || 'null');
      return v;
    } catch (e) { return null; }
  }
  function storeSet(k, v) {
    try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {}
  }

  function fetchJSON(url, accept) {
    return fetch(url, { headers: { 'Accept': accept || 'application/vnd.github+json' } }).then(function (r) {
      if (!r.ok) {
        var err = new Error('HTTP ' + r.status);
        err.status = r.status;
        throw err;
      }
      return r.json();
    });
  }

  /* ---------- Boot ---------- */
  var Boot = {
    run: function () {
      var boot = $('#boot');
      if (!boot) return;
      var log = $('#boot-log');
      var seen = null;
      try { seen = localStorage.getItem('aeroxmd_boot_seen'); } catch (e) {}
      function lines(extra) {
        var base = ['AEROXMD GROUND STATION v2.4.1', 'Mounting autonomy stack.... OK', 'Linking ROS2/Humble.... OK'];
        if (extra) base.push(extra);
        base.push('Press ENTER or click below.');
        if (log) log.textContent = base.join('\n');
      }
      GitHub.ping().then(function () { lines('Establishing GitHub connection.... OK'); }, function () { lines('Establishing GitHub connection.... CACHED'); });
      if (seen) { boot.hidden = true; return; }
      boot.hidden = false;
      function enter() {
        var cb = $('#boot-remember');
        try { if (cb && cb.checked) localStorage.setItem('aeroxmd_boot_seen', '1'); } catch (e) {}
        boot.hidden = true;
      }
      var btn = $('#boot-enter');
      if (btn) btn.addEventListener('click', enter);
      boot.addEventListener('keydown', function (e) { if (e.key === 'Enter') enter(); });
    },
    replay: function () {
      var boot = $('#boot');
      if (boot) { boot.hidden = false; try { localStorage.removeItem('aeroxmd_boot_seen'); } catch (e) {} }
    }
  };

  /* ---------- Telemetry strip (simulated CPU/MEM + real FPS/clock/NET) ---------- */
  var Telemetry = {
    init: function () {
      var cpu = 34, mem = 48, fps = 0, frames = 0, last = performance.now();
      function raf(t) {
        frames++;
        if (t - last >= 1000) {
          fps = frames; frames = 0; last = t;
          var f = $('#ts-fps'); if (f) f.textContent = String(fps);
        }
        requestAnimationFrame(raf);
      }
      requestAnimationFrame(raf);
      setInterval(function () {
        cpu = Math.max(8, Math.min(96, cpu + (Math.random() * 10 - 5)));
        mem = Math.max(20, Math.min(92, mem + (Math.random() * 6 - 3)));
        var c = $('#ts-cpu'); if (c) c.textContent = cpu.toFixed(0) + '%';
        var m = $('#ts-mem'); if (m) m.textContent = mem.toFixed(0) + '%';
        var k = $('#ts-clock'); if (k) k.textContent = new Date().toLocaleTimeString();
      }, 1000);
      function net() {
        var n = $('#ts-net');
        if (n) n.textContent = navigator.onLine ? 'ONLINE' : 'OFFLINE';
      }
      window.addEventListener('online', net);
      window.addEventListener('offline', net);
      net();
    }
  };

  // Where the visitor points or tilts, 0..1. Drives the hero terrain in fx-core.js.
  var Particles = { ptr: { x: 0.5, y: 0.5 } };

  /* ---------- Animated flowcharts ---------- */
  // Content mirrors electronics/README.md (system) and src/airmouse_mission (mission).
  // Node: [x, y, w, h, icon, name, sub]. Link: { p: points, on: steps' nodes it belongs to, label, at, both, warn }.
  var FLOWS = {
    system: {
      w: 1380, h: 580,
      label: 'System flowchart: cameras feed the Jetson, which localises, maps, detects and plans, then sends setpoints to the Pixhawk, which drives the motors.',
      groups: [[335, 12, 440, 358, 'Jetson Orin Nano · ROS 2']],
      nodes: {
        d435: [40, 88, 215, 80, 'camera', 'RealSense D435i', 'depth + IMU'],
        imx: [40, 252, 215, 80, 'camera', 'IMX219 camera', 'RGB video'],
        vio: [355, 88, 185, 80, 'sweep', 'VIO', 'position, no GPS'],
        map: [570, 88, 185, 80, 'grid', 'Occupancy grid', 'free / blocked'],
        det: [355, 252, 185, 80, 'detect', 'YOLOv8', 'detect + track'],
        plan: [570, 252, 185, 80, 'path', 'Planner', 'trajectories'],
        px4: [870, 160, 210, 100, 'chip', 'Pixhawk 6C', 'PX4 flight control'],
        bat: [870, 24, 210, 72, 'battery', '4S LiPo', 'PM02 + PDB'],
        esc: [1150, 170, 190, 80, 'bolt', '4× ESC', 'BLHeli S 20A'],
        mot: [1150, 320, 190, 80, 'rotor', '4× Motor', '2216 KV920'],
        gps: [870, 470, 190, 80, 'pin', 'M10 GPS', 'fix + compass'],
        rc: [1120, 470, 220, 80, 'radio', 'R81 receiver', 'manual override'],
        gcs: [355, 470, 225, 80, 'laptop', 'Ground station', 'QGC + ROS 2']
      },
      links: [
        { a: 'd435', b: 'vio', p: [[255, 138], [355, 138]], proto: 'usb', label: 'USB 3.0', at: [300, 154] },
        { a: 'd435', b: 'map', p: [[255, 108], [295, 108], [295, 62], [662, 62], [662, 88]], proto: 'usb', label: 'depth', at: [480, 58] },
        { a: 'imx', b: 'det', p: [[255, 292], [355, 292]], proto: 'csi', label: 'CSI', at: [300, 284] },
        { a: 'vio', b: 'map', p: [[540, 128], [570, 128]] },
        { a: 'map', b: 'plan', p: [[662, 168], [662, 252]], label: 'obstacles', at: [692, 214] },
        { a: 'det', b: 'plan', p: [[540, 292], [570, 292]] },
        { a: 'plan', b: 'px4', p: [[755, 292], [815, 292], [815, 210], [870, 210]], both: 1, proto: 'dds', label: 'TELEM2 · uXRCE-DDS', at: [803, 198] },
        { a: 'bat', b: 'px4', p: [[975, 96], [975, 160]], proto: 'power', label: '5 V', at: [992, 132] },
        { a: 'bat', b: 'esc', p: [[1080, 60], [1245, 60], [1245, 170]], proto: 'power', label: 'XT30', at: [1270, 115] },
        { a: 'px4', b: 'esc', p: [[1080, 210], [1150, 210]], proto: 'pwm', label: 'PWM 1–4', at: [1115, 200] },
        { a: 'esc', b: 'mot', p: [[1245, 250], [1245, 320]] },
        { a: 'gps', b: 'px4', p: [[965, 470], [965, 260]], proto: 'uart', label: 'GPS port', at: [994, 400] },
        { a: 'rc', b: 'px4', p: [[1230, 470], [1230, 430], [1040, 430], [1040, 260]], proto: 'uart', label: 'SBUS', at: [1135, 426] },
        { a: 'px4', b: 'gcs', p: [[905, 260], [905, 415], [530, 415], [530, 470]], proto: 'mav', label: 'SiK 433/915 MHz · MAVLink', at: [715, 411] },
        { a: 'det', b: 'gcs', p: [[420, 332], [420, 470]], both: 1, proto: 'dds', label: 'WiFi · ROS 2', at: [466, 398] }
      ],
      steps: [
        ['Sensors to propellers', 'How the aircraft works: cameras feed the Jetson, the Jetson decides, and the Pixhawk flies. Follow the packets.', []],
        ['Signal path', 'One chain from light to lift: camera, odometry, map, planner, Pixhawk, speed controllers, motors. Colours show the protocol on each cable.', ['d435', 'vio', 'map', 'plan', 'px4', 'esc', 'mot']],
        ['Sense', 'The RealSense D435i streams depth and motion over USB 3.0. A second camera, the IMX219, supplies the video used for detection.', ['d435', 'imx']],
        ['Localise and map', 'Visual-inertial odometry works out where the drone is without GPS. Depth fills an occupancy grid of free and blocked space.', ['vio', 'map']],
        ['Detect and plan', 'YOLOv8 finds and tracks targets in the video. The planner turns the map into a trajectory the drone can fly.', ['det', 'plan']],
        ['Fly', 'Setpoints cross to the Pixhawk 6C over TELEM2. PX4 holds attitude, runs the failsafes and reports its state back.', ['px4', 'plan']],
        ['Thrust', 'Four PWM outputs drive four speed controllers and motors, all powered by one 4S battery.', ['esc', 'mot', 'bat', 'px4']],
        ['Stay in touch', 'SiK radio and WiFi link the drone to the ground station. A pilot can take over at any time through the RC receiver.', ['gcs', 'rc', 'gps', 'px4']]
      ]
    },
    mission: {
      w: 1230, h: 580,
      label: 'AirMouse mission flowchart: take off, enter the maze, loop through localise, map, choose, fly and detect until every cell is searched, then return, exit and land.',
      groups: [[280, 14, 650, 400, 'Explore · repeats until done']],
      nodes: {
        ready: [30, 40, 180, 76, 'flag', 'Ready', 'one START command'],
        takeoff: [30, 175, 180, 76, 'rotor', 'Take off', 'from a 2 ft pad'],
        enter: [30, 310, 180, 76, 'door', 'Enter', 'through the opening'],
        slam: [305, 78, 180, 80, 'sweep', 'Localise', '360° lidar match'],
        walls: [515, 78, 180, 80, 'grid', 'Map walls', '480 panels'],
        pick: [725, 78, 180, 80, 'pin', 'Pick a cell', 'cheapest first'],
        fly: [725, 262, 180, 80, 'path', 'Fly there', 'mid-corridor'],
        find: [515, 262, 180, 80, 'detect', 'Find people', 'YOLOv8n-pose'],
        done: [305, 262, 180, 80, 'check', 'All searched?', '225 cells'],
        ret: [1020, 40, 180, 76, 'path', 'Return', 'mapped route'],
        exit: [1020, 175, 180, 76, 'door', 'Exit', 'same opening'],
        land: [1020, 310, 180, 76, 'flag', 'Land', 'back on the pad'],
        safe: [500, 474, 230, 80, 'shield', 'Failsafes', 'always watching']
      },
      links: [
        { a: 'ready', b: 'takeoff', p: [[120, 116], [120, 175]] },
        { a: 'takeoff', b: 'enter', p: [[120, 251], [120, 310]] },
        { a: 'enter', b: 'slam', p: [[210, 348], [248, 348], [248, 118], [305, 118]] },
        { a: 'slam', b: 'walls', p: [[485, 118], [515, 118]] },
        { a: 'walls', b: 'pick', p: [[695, 118], [725, 118]] },
        { a: 'pick', b: 'fly', p: [[815, 158], [815, 262]] },
        { a: 'fly', b: 'find', p: [[725, 302], [695, 302]] },
        { a: 'find', b: 'done', p: [[515, 302], [485, 302]] },
        { a: 'done', b: 'slam', p: [[395, 262], [395, 158]], label: 'no', at: [408, 214] },
        { a: 'done', b: 'ret', p: [[395, 342], [395, 386], [962, 386], [962, 66], [1020, 66]], label: 'yes', at: [412, 368] },
        { a: 'ret', b: 'exit', p: [[1110, 116], [1110, 175]] },
        { a: 'exit', b: 'land', p: [[1110, 251], [1110, 310]] },
        { a: 'safe', b: 'ret', p: [[730, 500], [988, 500], [988, 92], [1020, 92]], warn: 1, label: 'battery · link · fence · time', at: [860, 494] },
        { a: 'safe', b: 'land', p: [[730, 532], [1110, 532], [1110, 386]], warn: 1, label: 'lost position: land now', at: [920, 546] }
      ],
      steps: [
        ['AirMouse: search a maze alone', 'The mission logic behind the maze demo: no GPS, no pilot and no map to start with.', []],
        ['Launch', 'One START command. The drone takes off from a 2 ft pad and flies in through the marked opening.', ['ready', 'takeoff', 'enter']],
        ['Localise and map', 'Each lidar scan is matched against the map so far. Evidence builds up until each of 480 possible wall panels is marked wall or open.', ['slam', 'walls']],
        ['Choose and fly', 'It heads for the cheapest cell that still needs work, keeps to the middle of the corridor, and turns the camera to unsearched cells on the way.', ['pick', 'fly']],
        ['Find people', 'YOLOv8n-pose spots survivors and the depth camera places them on the map. The loop repeats until all 225 cells are searched.', ['find', 'done']],
        ['Come home', 'It flies back along the mapped route, out of the same opening and onto the pad. In ten simulated mazes it landed within 3 cm every time.', ['ret', 'exit', 'land']],
        ['When things go wrong', 'Low battery, a lost link, the boundary fence or the time limit all send it home. If it loses its position, it lands at once.', ['safe', 'ret', 'land']]
      ]
    }
  };
  var FLOW_ICONS = {
    camera: '<rect x="3" y="7" width="18" height="12" rx="2"/><path d="M8 7l1.5-3h5L16 7"/><circle class="fl-pulse" cx="12" cy="13" r="3.4"/>',
    sweep: '<circle cx="12" cy="12" r="9"/><circle class="solid" cx="12" cy="12" r="1.8"/><path class="fl-spin" d="M12 12V3"/>',
    grid: '<path d="M3 3h18v18H3zM9 3v18M15 3v18M3 9h18M3 15h18"/><path class="solid fl-blink" d="M3 3h6v6H3z"/><path class="solid fl-blink b" d="M15 9h6v6h-6z"/><path class="solid fl-blink c" d="M9 15h6v6H9z"/>',
    detect: '<path class="fl-pulse" d="M3 8V3h5M16 3h5v5M21 16v5h-5M8 21H3v-5"/><circle cx="12" cy="9" r="2.4"/><path d="M7.5 17.5c0-3 2-4.5 4.5-4.5s4.5 1.5 4.5 4.5"/>',
    path: '<circle cx="5" cy="19" r="2"/><path d="M7 19h8a4 4 0 0 0 0-8H9a3.5 3.5 0 0 1 0-7h6"/><circle class="solid fl-pulse" cx="18" cy="4" r="2.4"/>',
    chip: '<rect x="6" y="6" width="12" height="12" rx="1.5"/><path d="M9 6V3M15 6V3M9 21v-3M15 21v-3M6 9H3M6 15H3M21 9h-3M21 15h-3"/><rect class="solid fl-blink" x="10" y="10" width="4" height="4"/>',
    battery: '<rect x="2.5" y="7" width="17" height="10" rx="2"/><path d="M22 10.500v3"/><path class="solid" d="M5 9.500h3v5H5z"/><path class="solid" d="M9.5 9.500h3v5h-3z"/><path class="solid fl-blink" d="M14 9.500h3v5h-3z"/>',
    bolt: '<path class="fl-pulse" d="M13 2 4.5 13.500H11L10 22l9-12h-6.500z"/>',
    rotor: '<circle cx="12" cy="12" r="10"/><path class="solid fl-spin" d="M12 12C9 9 9.5 4 12 2.500c1.5 3 1.5 6 0 9.5 3 3 2.5 8 0 9.5-1.5-3-1.5-6 0-9.500z"/>',
    pin: '<path d="M12 21.500s7-6.5 7-12a7 7 0 0 0-14 0c0 5.5 7 12 7 12z"/><circle class="solid fl-pulse" cx="12" cy="9.5" r="2.5"/>',
    radio: '<path d="M12 21V11M7 21h10"/><circle class="solid" cx="12" cy="9" r="2"/><path class="fl-blink" d="M7.5 13a6 6 0 0 1 0-8M16.5 5a6 6 0 0 1 0 8"/><path class="fl-blink b" d="M4.5 15.500a10 10 0 0 1 0-13M19.5 2.500a10 10 0 0 1 0 13"/>',
    laptop: '<rect x="4" y="4" width="16" height="11" rx="1.5"/><path d="M2 19h20"/><path class="fl-blink" d="M8 11l2.5-3 2.5 2 3-3"/>',
    flag: '<path d="M5 22V3M5 4h13l-3 4 3 4H5"/>',
    door: '<path d="M9 3H4v18h5M13 12h8M17.5 8.5 21 12l-3.5 3.5"/>',
    check: '<path d="M12 2.5 21.5 12 12 21.5 2.5 12z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    shield: '<path d="M12 2.5 4 6v6c0 5 3.5 8 8 9.5 4.5-1.5 8-4.5 8-9.500V6z"/><path class="fl-blink" d="M12 8v5M12 16v.1"/>'
  };
  var FlowChart = {
    HOLD: 6500, MOVE: 1300, SPEED: 95,
    init: function () {
      var root = $('#flow'), stage = $('#flow-stage');
      if (!root || !stage) return;
      var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
      function still() { return mq.matches || document.body.classList.contains('reduced-motion'); }
      var flow, name, step = 0, packets = [], cam = null, from = null, to = null, moveT = 1, held = 0;
      var playing = true, visible = false, queued = false, last = 0;

      // Rounded orthogonal path through the points.
      function route(p) {
        var d = 'M' + p[0];
        for (var i = 1; i < p.length - 1; i++) {
          var a = p[i - 1], b = p[i], c = p[i + 1];
          var la = Math.hypot(b[0] - a[0], b[1] - a[1]), lc = Math.hypot(c[0] - b[0], c[1] - b[1]);
          var r = Math.min(10, la / 2, lc / 2);
          d += 'L' + (b[0] - (b[0] - a[0]) / la * r) + ' ' + (b[1] - (b[1] - a[1]) / la * r) +
            'Q' + b + ' ' + (b[0] + (c[0] - b[0]) / lc * r) + ' ' + (b[1] + (c[1] - b[1]) / lc * r);
        }
        return d + 'L' + p[p.length - 1];
      }

      function build(next) {
        name = next;
        flow = FLOWS[name];
        var h = '<defs><pattern id="fl-dots" width="30" height="30" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#20262a"/></pattern>' +
          '<marker id="fl-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path class="fl-arrow" d="M0 0 8 4 0 8z"/></marker></defs>' +
          '<rect x="-2000" y="-2000" width="6000" height="6000" fill="url(#fl-dots)"/>';
        flow.groups.forEach(function (g) {
          h += '<rect class="fl-group" x="' + g[0] + '" y="' + g[1] + '" width="' + g[2] + '" height="' + g[3] + '" rx="10"/>' +
            '<text class="fl-group-name" x="' + (g[0] + 18) + '" y="' + (g[1] + 25) + '">' + g[4] + '</text>';
        });
        flow.links.forEach(function (l) {
          h += '<path class="fl-link' + (l.warn ? ' warn' : '') + (l.proto ? ' pr-' + l.proto : '') + '" d="' + route(l.p) + '" marker-end="url(#fl-arrow)"' + (l.both ? ' marker-start="url(#fl-arrow)"' : '') + '/>';
        });
        h += '<g id="fl-packets"></g>';
        Object.keys(flow.nodes).forEach(function (k) {
          var n = flow.nodes[k], cy = n[3] / 2;
          h += '<g class="fl-node" data-node="' + k + '" transform="translate(' + n[0] + ' ' + n[1] + ')"><rect class="fl-box" width="' + n[2] + '" height="' + n[3] + '" rx="7"/>' +
            '<svg class="fl-icon" x="13" y="' + (cy - 14) + '" width="28" height="28" viewBox="0 0 24 24">' + FLOW_ICONS[n[4]] + '</svg>' +
            '<text class="fl-name" x="52" y="' + (cy - 1) + '">' + n[5] + '</text><text class="fl-sub" x="52" y="' + (cy + 16) + '">' + n[6] + '</text></g>';
        });
        flow.links.forEach(function (l, i) {
          if (l.label) h += '<text class="fl-label" data-link="' + i + '" text-anchor="middle" x="' + l.at[0] + '" y="' + l.at[1] + '">' + l.label + '</text>';
        });
        stage.innerHTML = h;
        stage.setAttribute('aria-label', flow.label);

        packets = [];
        var layer = $('#fl-packets');
        $all('.fl-link', stage).forEach(function (path, i) {
          var len = path.getTotalLength(), count = Math.max(1, Math.round(len / 130));
          for (var k = 0; k < count; k++) {
            var c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
            c.setAttribute('class', 'fl-packet' + (flow.links[i].proto ? ' pr-' + flow.links[i].proto : ''));
            c.setAttribute('r', 3);
            layer.appendChild(c);
            packets.push({ el: c, path: path, len: len, pos: len * (k + 0.5) / count, dir: flow.links[i].both && k % 2 ? -1 : 1, link: i });
          }
        });
        $all('[data-flow]', root).forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-flow') === name)); });
        advance(0);
        cam = null;
      }

      // Camera box for a set of nodes, widened to the stage's shape.
      function frameFor(keys) {
        var x0 = 0, y0 = 0, x1 = flow.w, y1 = flow.h, pad = 14;
        if (keys.length) {
          var ns = keys.map(function (k) { return flow.nodes[k]; });
          x0 = Math.min.apply(null, ns.map(function (n) { return n[0]; }));
          y0 = Math.min.apply(null, ns.map(function (n) { return n[1]; }));
          x1 = Math.max.apply(null, ns.map(function (n) { return n[0] + n[2]; }));
          y1 = Math.max.apply(null, ns.map(function (n) { return n[1] + n[3]; }));
          pad = 46;
        }
        var ratio = (stage.clientWidth || 1160) / (stage.clientHeight || 500);
        var w = x1 - x0 + pad * 2, h = y1 - y0 + pad * 2;
        w = Math.max(w, h * ratio, keys.length ? 300 : 0);
        return { x: (x0 + x1) / 2, y: (y0 + y1) / 2, w: w, ratio: ratio };
      }
      function setCam(c) {
        cam = c;
        var h = c.w / c.ratio;
        stage.setAttribute('viewBox', [c.x - c.w / 2, c.y - h / 2, c.w, h].join(' '));
        $('#flow-zoom').textContent = (frameFor([]).w / c.w).toFixed(1) + '×';
      }

      function focus(keys) {
        stage.classList.toggle('focused', keys.length > 0);
        $all('.fl-node', stage).forEach(function (n) { n.classList.toggle('on', keys.indexOf(n.getAttribute('data-node')) >= 0); });
        var lit = flow.links.map(function (l) {
          return keys.length === 1 ? keys[0] === l.a || keys[0] === l.b : keys.indexOf(l.a) >= 0 && keys.indexOf(l.b) >= 0;
        });
        // Also light what feeds the stage's lead block and what its first three blocks send on.
        if (keys.length > 1) flow.links.forEach(function (l, i) {
          var out = keys.indexOf(l.a);
          if (keys.length < 6 && (l.b === keys[0] || (out >= 0 && out < 3))) lit[i] = true;
        });
        $all('.fl-link', stage).forEach(function (p, i) { p.classList.toggle('on', lit[i]); });
        $all('.fl-label', stage).forEach(function (t) { t.classList.toggle('on', lit[+t.getAttribute('data-link')]); });
        packets.forEach(function (p) { p.el.classList.toggle('on', lit[p.link]); });
        from = cam; to = frameFor(keys); moveT = 0; held = 0;
        if (!from || still()) { moveT = 1; setCam(to); }
        wake();
      }
      function caption(tag, title, text) {
        $('#flow-step').textContent = tag;
        $('#flow-title').textContent = title;
        $('#flow-text').textContent = text;
      }
      function go(i) {
        step = i;
        var s = flow.steps[i];
        caption(i ? 'Step ' + i + ' of ' + (flow.steps.length - 1) : 'Overview', s[0], s[1]);
        focus(s[2]);
      }
      // Past either end, carry on into the other chart.
      function move(d) {
        var i = step + d;
        if (i >= 0 && i < flow.steps.length) return go(i);
        build(name === 'system' ? 'mission' : 'system');
        go(d > 0 ? 0 : flow.steps.length - 1);
      }
      function setPlaying(on) {
        playing = on;
        held = 0;
        $('#flow-play').textContent = on ? '❚❚' : '▶';
        $('#flow-play').setAttribute('aria-label', on ? 'Pause tour' : 'Play tour');
        $('#flow-bar').style.transform = 'scaleX(0)';
        wake();
      }

      function frame(t) {
        queued = false;
        if (still()) { last = 0; stage.classList.remove('live'); return; }
        stage.classList.add('live');
        var dt = last ? Math.min(t - last, 60) : 0;
        last = t;
        if (moveT < 1) {
          moveT = Math.min(1, moveT + dt / FlowChart.MOVE);
          var e = moveT < 0.5 ? 4 * moveT * moveT * moveT : 1 - Math.pow(-2 * moveT + 2, 3) / 2;
          setCam({ x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e, w: from.w * Math.pow(to.w / from.w, e), ratio: to.ratio });
        } else if (playing) {
          held += dt;
          $('#flow-bar').style.transform = 'scaleX(' + Math.min(1, held / FlowChart.HOLD) + ')';
          if (held >= FlowChart.HOLD) move(1);
        }
        advance(dt);
        wake();
      }
      function advance(dt) {
        packets.forEach(function (p) {
          p.pos = (p.pos + dt / 1000 * FlowChart.SPEED) % p.len;
          var q = p.path.getPointAtLength(p.dir > 0 ? p.pos : p.len - p.pos);
          p.el.setAttribute('cx', q.x);
          p.el.setAttribute('cy', q.y);
        });
      }
      function wake() {
        if (queued || !visible || document.hidden) return;
        queued = true;
        requestAnimationFrame(frame);
      }
      function resume() { last = 0; wake(); }

      $('#flow-prev').addEventListener('click', function () { setPlaying(false); move(-1); });
      $('#flow-next').addEventListener('click', function () { setPlaying(false); move(1); });
      $('#flow-play').addEventListener('click', function () { setPlaying(!playing); });
      $all('[data-flow]', root).forEach(function (b) {
        b.addEventListener('click', function () { build(b.getAttribute('data-flow')); go(0); });
      });
      stage.addEventListener('click', function (e) {
        var n = e.target.closest('.fl-node');
        setPlaying(false);
        if (!n || (n.classList.contains('on') && $all('.fl-node.on', stage).length === 1)) return go(0);
        var k = n.getAttribute('data-node'), node = flow.nodes[k];
        // Reuse the caption of the step that introduces this block.
        for (var i = 1; i < flow.steps.length; i++) if (flow.steps[i][2].indexOf(k) >= 0) break;
        step = i;
        caption(flow.steps[i][0], node[5], flow.steps[i][1]);
        focus([k]);
      });

      root.hidden = false;
      build('system');
      go(0);
      if (still()) setPlaying(false);
      new ResizeObserver(function () {
        var on = $all('.fl-node.on', stage).map(function (n) { return n.getAttribute('data-node'); });
        moveT = 1;
        setCam(frameFor(on));
      }).observe(stage);
      document.addEventListener('visibilitychange', resume);
      new MutationObserver(resume).observe(document.body, { attributes: true, attributeFilter: ['class'] });
      new IntersectionObserver(function (en) { visible = en[0].isIntersecting; resume(); }, { threshold: 0.25 }).observe(root);
    }
  };

  /* ---------- Demo videos ---------- */
  // Cards are plain YouTube links; nothing is requested from YouTube until one is played.
  var Demos = {
    init: function () {
      var box = $('#demo-player'), frame = $('#demo-frame'), last = null;
      if (!box) return;
      function close() {
        box.hidden = true;
        frame.innerHTML = '';
        document.body.style.overflow = '';
        if (last) last.focus();
      }
      $all('[data-video]').forEach(function (card) {
        card.addEventListener('click', function (e) {
          if (e.ctrlKey || e.metaKey || e.shiftKey) return;
          e.preventDefault();
          last = card;
          var title = card.querySelector('h3').textContent;
          var f = document.createElement('iframe');
          f.src = 'https://www.youtube-nocookie.com/embed/' + card.getAttribute('data-video') + '?autoplay=1&rel=0';
          f.title = title;
          f.allow = 'autoplay; encrypted-media; fullscreen; picture-in-picture';
          f.allowFullscreen = true;
          f.referrerPolicy = 'strict-origin-when-cross-origin';
          frame.appendChild(f);
          $('#demo-title').textContent = title;
          $('#demo-link').href = card.href;
          box.hidden = false;
          document.body.style.overflow = 'hidden';
          $('#demo-close').focus();
        });
      });
      $('#demo-close').addEventListener('click', close);
      box.addEventListener('click', function (e) { if (e.target === box) close(); });
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !box.hidden) close(); });
    }
  };

  /* ---------- Hero drone (PX4 x500 model, WebGL) ---------- */
  var Drone3D = {
    // Spin direction per rotor, from PX4's x500 model.sdf (0,1 = ccw; 2,3 = cw).
    SPIN: { rotor_0: 1, rotor_1: 1, rotor_2: -1, rotor_3: -1 },
    START_YAW: -0.95,
    init: function () {
      var box = $('#drone');
      if (!box) return;
      // Without WebGL or the model, the poster image simply stays in place.
      Drone3D.load('x500.glb').then(function (r) { Drone3D.start(r.T, box, r.scene.clone(true)); })
        .catch(function (e) { console.warn('3D drone unavailable, showing still image:', e); });
    },
    // Resolves to { T: three.js, scene }. Each file is fetched once and shared between viewers.
    load: function (file) {
      var url = function (f) { return new URL('assets/drone/' + f, document.baseURI).href; };
      var cache = Drone3D.cache || (Drone3D.cache = {});
      return cache[file] || (cache[file] = import(url('three.bundle.min.js')).then(function (T) {
        return new T.GLTFLoader().setMeshoptDecoder(T.MeshoptDecoder).loadAsync(url(file))
          .then(function (gltf) { return { T: T, scene: gltf.scene }; });
      }));
    },
    start: function (T, box, model) {
      var renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.toneMapping = T.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 0.85;
      var cv = renderer.domElement;
      cv.className = 'drone-canvas';

      var scene = new T.Scene();
      var pmrem = new T.PMREMGenerator(renderer);
      scene.environment = pmrem.fromScene(new T.RoomEnvironment(), 0.04).texture;
      pmrem.dispose();
      function light(color, power, x, y, z) {
        var l = new T.DirectionalLight(color, power);
        l.position.set(x, y, z);
        scene.add(l);
      }
      light(0xffffff, 2.2, 1, 3, 2);
      light(0xffa02e, 5, -2.5, 0.8, -2);
      light(0xff6b1a, 3, 2.5, -0.4, -2);

      var rig = new T.Group();
      model.position.sub(new T.Box3().setFromObject(model).getCenter(new T.Vector3()));
      rig.add(model);
      scene.add(rig);
      var rotors = Object.keys(Drone3D.SPIN).map(function (name) {
        return { node: model.getObjectByName(name), dir: Drone3D.SPIN[name] };
      }).filter(function (r) { return r.node; });

      var camera = new T.PerspectiveCamera(26, 1, 0.1, 10);
      camera.position.set(0, 0.95, 1.5);
      camera.lookAt(0, 0, 0);

      var yaw = Drone3D.START_YAW, pitch = 0, spin = 0, time = 0, dragging = false, px = 0, py = 0;
      var visible = true, queued = false, last = 0;
      var motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
      function still() { return motionQuery.matches || document.body.classList.contains('reduced-motion'); }

      function draw() {
        rig.rotation.set(pitch + Math.sin(time * 0.9) * 0.03, yaw, Math.sin(time * 0.7) * 0.03);
        rig.position.y = Math.sin(time * 1.3) * 0.012;
        rotors.forEach(function (r) { r.node.rotation.z = r.dir * spin; });
        renderer.render(scene, camera);
      }
      // Runs only while the hero is on screen; under reduced motion it draws on demand.
      function frame(t) {
        queued = false;
        var dt = last ? Math.min((t - last) / 1000, 0.05) : 0;
        last = t;
        if (!still()) {
          time += dt;
          spin += dt * 16;
          if (!dragging) { yaw += dt * 0.25; pitch *= Math.exp(-dt * 1.5); }
        }
        draw();
        if (!still()) wake();
      }
      function wake() {
        if (queued || !visible || document.hidden) return;
        queued = true;
        requestAnimationFrame(frame);
      }
      function resume() { last = 0; wake(); }

      function size() {
        var w = cv.clientWidth;
        if (w) { renderer.setSize(w, w, false); draw(); }
      }

      cv.addEventListener('pointerdown', function (e) {
        dragging = true; px = e.clientX; py = e.clientY;
        cv.setPointerCapture(e.pointerId);
      });
      cv.addEventListener('pointermove', function (e) {
        if (!dragging) return;
        yaw += (e.clientX - px) * 0.01;
        pitch = Math.max(-0.5, Math.min(0.7, pitch + (e.clientY - py) * 0.006));
        px = e.clientX; py = e.clientY;
        wake();
      });
      ['pointerup', 'pointercancel'].forEach(function (n) {
        cv.addEventListener(n, function () { dragging = false; });
      });

      var poster = box.querySelector('.drone-poster');
      box.appendChild(cv);
      size();
      if (poster) poster.remove();
      window.addEventListener('resize', size);
      document.addEventListener('visibilitychange', resume);
      new MutationObserver(resume).observe(document.body, { attributes: true, attributeFilter: ['class'] });
      if ('IntersectionObserver' in window) {
        new IntersectionObserver(function (en) { visible = en[0].isIntersecting; resume(); }).observe(box);
      }
      wake();
    }
  };

  /* ---------- Environment telemetry (real) ---------- */
  var EnvTelemetry = {
    init: function () {
      var grid = $('#env-grid');
      if (!grid) return;
      function webgl() {
        try {
          var c = document.createElement('canvas');
          var g = c.getContext('webgl');
          return g ? g.getParameter(g.VERSION) : 'unavailable';
        } catch (e) { return 'unavailable'; }
      }
      function cells() {
        var conn = navigator.connection || {};
        return [
          ['Resolution', screen.width + '×' + screen.height],
          ['Viewport', window.innerWidth + '×' + window.innerHeight],
          ['DPR', String(window.devicePixelRatio || 1)],
          ['Orientation', (screen.orientation && screen.orientation.type) || 'unknown'],
          ['CPU threads', String(navigator.hardwareConcurrency || 'n/a')],
          ['WebGL', webgl()],
          ['Network', (conn.effectiveType || (navigator.onLine ? 'online' : 'offline'))],
          ['Locale', navigator.language || 'n/a'],
          ['Scheme', window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'],
          ['Load', Math.round(performance.now()) + ' ms'],
          ['Touch', ('ontouchstart' in window) ? 'yes' : 'no'],
          ['Motion', EnvTelemetry.live ? 'LIVE' : 'idle (opt-in)']
        ];
      }
      function paint() {
        grid.innerHTML = '';
        cells().forEach(function (c) {
          var d = document.createElement('div');
          d.className = 'env-cell';
          var s = document.createElement('span'); s.textContent = c[0];
          var b = document.createElement('b'); b.textContent = String(c[1]).slice(0, 48);
          d.appendChild(s); d.appendChild(b);
          grid.appendChild(d);
        });
      }
      paint();
      window.addEventListener('resize', paint);
      var logEl = $('#env-log');
      var lastLog = 0;
      function log(msg) {
        var t = Date.now();
        if (t - lastLog < 120) return;
        lastLog = t;
        if (logEl) {
          logEl.textContent += new Date().toLocaleTimeString() + ' ' + msg + '\n';
          logEl.scrollTop = logEl.scrollHeight;
        }
      }
      window.addEventListener('pointermove', function (e) { log('pointer ' + e.clientX + ',' + e.clientY); });
      window.addEventListener('scroll', function () { log('scroll y=' + Math.round(window.scrollY)); }, { passive: true });
      var btn = $('#motion-btn');
      if (btn) btn.addEventListener('click', function () {
        function enable() {
          EnvTelemetry.live = true;
          window.addEventListener('deviceorientation', function (e) {
            if (e.gamma == null) return;
            EnvTelemetry.heading = e.webkitCompassHeading != null ? e.webkitCompassHeading : e.alpha == null ? null : 360 - e.alpha;
            EnvTelemetry.tilt = [e.beta || 0, e.gamma || 0];
            Particles.ptr.x = Math.min(1, Math.max(0, (e.gamma + 45) / 90));
            Particles.ptr.y = Math.min(1, Math.max(0, (e.beta + 45) / 90));
            log('gyro ' + Math.round(e.alpha || 0) + '/' + Math.round(e.beta || 0) + '/' + Math.round(e.gamma || 0));
          });
          window.addEventListener('devicemotion', function (e) {
            var a = e.accelerationIncludingGravity;
            if (a && a.x != null) EnvTelemetry.accel = [a.x, a.y, a.z];
          });
          paint();
          toast('Motion sensors LIVE — tilt steers particles');
        }
        var DOE = window.DeviceOrientationEvent;
        if (DOE && typeof DOE.requestPermission === 'function') {
          DOE.requestPermission().then(function (s) { if (s === 'granted') enable(); else toast('Motion denied'); }).catch(function () { toast('Motion unavailable'); });
        } else { enable(); }
      });
    }
  };

  /* ---------- Section FX (one shared rAF) ---------- */
  var SectionFX = {
    init: function () {
      var cvs = $all('canvas.fx');
      if (!cvs.length) return;
      var items = [];
      cvs.forEach(function (cv) {
        var ctx = cv.getContext('2d');
        function fit() {
          var r = cv.parentElement.getBoundingClientRect();
          cv.width = r.width; cv.height = 120;
        }
        fit();
        if ('ResizeObserver' in window) new ResizeObserver(fit).observe(cv.parentElement);
        items.push({ cv: cv, ctx: ctx, kind: cv.getAttribute('data-fx'), vis: true, t: Math.random() * 100 });
      });
      if ('IntersectionObserver' in window) {
        var io = new IntersectionObserver(function (en) {
          en.forEach(function (e) {
            items.forEach(function (it) { if (it.cv === e.target) it.vis = e.isIntersecting; });
          });
        }, { threshold: 0 });
        items.forEach(function (it) { io.observe(it.cv); });
      }
      function draw(it) {
        var ctx = it.ctx, W = it.cv.width, H = it.cv.height;
        ctx.clearRect(0, 0, W, H);
        it.t += 0.02;
        var i, x, y;
        if (it.kind === 'waves' || it.kind === 'trace') {
          ctx.strokeStyle = 'rgba(255,160,46,0.5)';
          ctx.beginPath();
          for (x = 0; x < W; x += 6) {
            y = H / 2 + Math.sin(x / 40 + it.t * 2) * 18;
            if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
          }
          ctx.stroke();
        } else if (it.kind === 'scan') {
          var sx = (it.t * 60) % W;
          var g = ctx.createLinearGradient(sx - 60, 0, sx, 0);
          g.addColorStop(0, 'rgba(255,160,46,0)');
          g.addColorStop(1, 'rgba(255,160,46,0.5)');
          ctx.fillStyle = g;
          ctx.fillRect(sx - 60, 0, 60, H);
        } else if (it.kind === 'embers') {
          ctx.fillStyle = 'rgba(255,158,44,0.6)';
          for (i = 0; i < 24; i++) {
            x = (i * 97 + it.t * 30) % W;
            y = H - ((i * 53 + it.t * 40) % H);
            ctx.fillRect(x, y, 2, 2);
          }
        } else if (it.kind === 'radar') {
          ctx.strokeStyle = 'rgba(255,160,46,0.5)';
          var cx = W / 2;
          ctx.beginPath(); ctx.arc(cx, H, 60 + (it.t * 20) % 50, Math.PI, 0); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(cx, H); ctx.lineTo(cx + Math.cos(it.t) * 90, H + Math.sin(it.t) * 90); ctx.stroke();
        } else {
          ctx.strokeStyle = 'rgba(255,160,46,0.5)';
          var r = (it.t * 30) % 70;
          ctx.beginPath(); ctx.arc(W / 2, H / 2, r, 0, Math.PI * 2); ctx.stroke();
        }
      }
      (function loop() {
        requestAnimationFrame(loop);
        if (document.hidden || document.body.classList.contains('reduced-motion')) return;
        if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        items.forEach(function (it) { if (it.vis) draw(it); });
      })();
    }
  };

  /* ---------- GitHub client ---------- */
  var GitHub = {
    data: null,
    ping: function () {
      return fetchJSON('https://api.github.com/orgs/' + AEROXMD_CONFIG.org).then(function () { return true; });
    },
    refresh: function (force) {
      var self = this;
      var KEY = 'aeroxmd_gh_v1';
      var cached = storeGet(KEY);
      var fresh = cached && (Date.now() - cached.at < AEROXMD_CONFIG.cacheDuration);
      if (fresh && !force && !navigator.onLine === false) {
        self.data = cached.data;
        self.paint('CACHED ' + new Date(cached.at).toLocaleTimeString(), false);
        Missions.setRepos(cached.data.repos);
        return Promise.resolve();
      }
      if (!navigator.onLine && cached) {
        self.data = cached.data;
        self.paint('CACHED (offline)', false);
        Missions.setRepos(cached.data.repos);
        return Promise.resolve();
      }
      emit('sync');
      return Promise.all([
        fetchJSON('https://api.github.com/orgs/' + AEROXMD_CONFIG.org),
        fetchJSON('https://api.github.com/orgs/' + AEROXMD_CONFIG.org + '/repos?per_page=100&sort=updated'),
        fetchJSON('https://api.github.com/repos/' + AEROXMD_CONFIG.org + '/' + AEROXMD_CONFIG.primaryRepo + '/commits?per_page=5')
      ]).then(function (res) {
        var org = res[0], repos = res[1], commits = res[2];
        var featured = repos.filter(function (r) { return AEROXMD_CONFIG.featuredRepositories.indexOf(r.name.toLowerCase()) !== -1; }).slice(0, 6);
        var need = featured.length ? featured : repos.slice(0, 6);
        return Promise.all(need.map(function (r) {
          return fetchJSON('https://api.github.com/repos/' + AEROXMD_CONFIG.org + '/' + r.name + '/topics', 'application/vnd.github.mercy-preview+json')
            .then(function (t) { r.topics = t.names || []; })
            .catch(function () {});
        })).then(function () {
          var data = { org: org, repos: repos, commits: commits, at: Date.now() };
          storeSet(KEY, { at: data.at, data: data });
          self.data = data;
          self.paint('LIVE ✓ ' + new Date(data.at).toLocaleTimeString(), true);
          Missions.setRepos(repos);
        });
      }).catch(function (err) {
        var reason = err && err.status === 404 ? 'NOT FOUND' : (err && (err.status === 403 || err.status === 429) ? 'RATE_LIMITED' : 'OFFLINE');
        if (cached) {
          self.data = cached.data;
          self.paint('CACHED ' + new Date(cached.at).toLocaleTimeString() + ' · ' + reason, false);
          Missions.setRepos(cached.data.repos);
        } else {
          self.data = { org: null, repos: FALLBACK_REPOS, commits: [], at: Date.now() };
          self.paint('OFFLINE — CURATED FALLBACK · ' + reason, false);
          Missions.setRepos(FALLBACK_REPOS);
        }
      });
    },
    paint: function (label, live) {
      var s = $('#gh-sync-state'); if (s) s.textContent = label;
      var g = $('#ts-gh'); if (g) { g.textContent = live ? '●' : '○'; g.style.color = live ? '#ffa02e' : '#e0a63b'; }
      var mn = $('#mission-sync-note'); if (mn) mn.textContent = label;
      if (!this.data) return;
      var repos = this.data.repos || [];
      var stars = repos.reduce(function (a, r) { return a + (r.stargazers_count || 0); }, 0);
      var forks = repos.reduce(function (a, r) { return a + (r.forks_count || 0); }, 0);
      var cutoff = Date.now() - 90 * 86400 * 1000;
      var active = repos.filter(function (r) { return new Date(r.updated_at || r.pushed_at || 0).getTime() > cutoff; }).length;
      function set(id, v) { var e = $(id); if (e) e.textContent = String(v); }
      // Without a reply from GitHub there is nothing true to show here.
      var real = !!this.data.org;
      set('#gh-repos', real ? this.data.org.public_repos : '–');
      set('#gh-stars', real ? stars : '–');
      set('#gh-forks', real ? forks : '–');
      set('#gh-active', real ? active : '–');
      var langs = {};
      if (real) repos.forEach(function (r) { if (r.language) langs[r.language] = (langs[r.language] || 0) + 1; });
      var top = Object.keys(langs).sort(function (a, b) { return langs[b] - langs[a]; }).slice(0, 6);
      var lb = $('#lang-bars');
      if (lb) {
        lb.innerHTML = '';
        var max = top.length ? langs[top[0]] : 1;
        top.forEach(function (L) {
          var row = document.createElement('div'); row.className = 'lang-row';
          var a = document.createElement('span'); a.textContent = L;
          var bar = document.createElement('div'); bar.className = 'lang-bar';
          var fill = document.createElement('i'); fill.style.width = Math.round(langs[L] / max * 100) + '%';
          bar.appendChild(fill);
          var n = document.createElement('span'); n.textContent = String(langs[L]);
          row.appendChild(a); row.appendChild(bar); row.appendChild(n);
          lb.appendChild(row);
        });
        if (!top.length) lb.innerHTML = '<p class="muted">No language data.</p>';
      }
      var tx = $('#gh-transmission');
      if (tx) {
        var c = (this.data.commits || [])[0];
        if (c) tx.textContent = (c.commit.author ? c.commit.author.date.slice(0, 10) + ' ' : '') + (c.commit.message || '').split('\n')[0] + '\n' + (c.sha || '').slice(0, 7) + ' · ' + AEROXMD_CONFIG.primaryRepo;
        else tx.textContent = 'No recent commits found.';
      }
      var rl = $('#gh-recent');
      if (rl) {
        rl.innerHTML = real ? '' : '<li class="muted">GitHub is unavailable right now.</li>';
        if (real)
        repos.slice().sort(function (a, b) { return new Date(b.updated_at) - new Date(a.updated_at); }).slice(0, 5).forEach(function (r) {
          var li = document.createElement('li');
          var a = document.createElement('a');
          a.href = r.html_url; a.target = '_blank'; a.rel = 'noopener'; a.textContent = r.name;
          li.appendChild(a);
          li.appendChild(document.createTextNode(' ★' + (r.stargazers_count || 0) + ' · ' + timeAgo(r.updated_at)));
          rl.appendChild(li);
        });
      }
      var cn = $('#gh-cache-note');
      if (cn) cn.textContent = 'Synced ' + new Date(this.data.at).toLocaleTimeString() + ' · unauthenticated (60 req/hr shared)';
      emit('github');
    }
  };

  /* ---------- Missions ---------- */
  var Missions = {
    repos: [], filter: 'all', shown: 10,
    enrich: function (repo) {
      var key = String(repo.name || '').toLowerCase();
      if (CURATED[key]) {
        var c = CURATED[key];
        return { repo: repo, num: c.mission, title: c.title, domain: c.domain, status: c.status, blurb: c.blurb, tech: c.tech, objective: c.objective, arch: c.arch, results: c.results, featured: AEROXMD_CONFIG.featuredRepositories.indexOf(repo.name.toLowerCase()) !== -1 };
      }
      var topics = (repo.topics || []).join(' ').toLowerCase();
      var hay = (repo.name + ' ' + (repo.description || '') + ' ' + topics).toLowerCase();
      var domain = 'autonomy';
      Object.keys(AEROXMD_CONFIG.topicsToDomain).forEach(function (t) {
        if (hay.indexOf(t) !== -1) domain = AEROXMD_CONFIG.topicsToDomain[t];
      });
      return { repo: repo, num: 'AXM-' + String(100 + (repo.name || '?').length * 7 % 800), title: repo.name, domain: domain, status: 'TRACKED', blurb: repo.description || 'Tracked upstream repository.', tech: topics || (repo.language || '').toLowerCase(), objective: 'Track upstream development for the AEROXMD stack.', arch: 'Upstream module; interface via documented topics/services.', results: 'Updated ' + timeAgo(repo.updated_at) + '.', featured: AEROXMD_CONFIG.featuredRepositories.indexOf(repo.name.toLowerCase()) !== -1 };
    },
    setRepos: function (repos) {
      var feat = AEROXMD_CONFIG.featuredRepositories;
      this.repos = (repos || []).slice().sort(function (a, b) {
        var fa = feat.indexOf(a.name.toLowerCase()) !== -1, fb = feat.indexOf(b.name.toLowerCase()) !== -1;
        if (fa !== fb) return fa ? -1 : 1;
        return new Date(b.updated_at) - new Date(a.updated_at);
      });
      this.shown = 10;
      this.render();
    },
    filtered: function () {
      var self = this;
      return this.repos.map(function (r) { return self.enrich(r); }).filter(function (m) {
        return self.filter === 'all' || m.domain === self.filter;
      });
    },
    render: function () {
      var grid = $('#mission-grid');
      if (!grid) return;
      var list = this.filtered();
      grid.innerHTML = '';
      list.slice(0, this.shown).forEach(function (m) {
        var b = document.createElement('div');
        b.className = 'mission-card' + (m.featured ? ' featured' : '');
        b.setAttribute('data-tech', m.tech);
        b.setAttribute('data-domain', m.domain);
        var inner = document.createElement('div'); inner.className = 'mc-inner';
        var front = document.createElement('button'); front.type = 'button'; front.className = 'mc-face mc-front';
        var top = document.createElement('span'); top.className = 'mission-top';
        var n = document.createElement('span'); n.textContent = m.num + ' · ' + m.domain.toUpperCase();
        var f = document.createElement('span'); f.textContent = m.featured ? '◆ FEATURED' : m.status;
        top.appendChild(n); top.appendChild(f);
        var h = document.createElement('h3'); h.textContent = m.title;
        var p = document.createElement('p'); p.textContent = m.blurb;
        var meta = document.createElement('span'); meta.className = 'mission-meta';
        meta.textContent = m.repo.updated_at ? '★' + (m.repo.stargazers_count || 0) + '  ⑂' + (m.repo.forks_count || 0) + '  ' + (m.repo.language || '') + '  ·  ' + timeAgo(m.repo.updated_at) : 'GitHub unavailable';
        front.appendChild(top); front.appendChild(h); front.appendChild(p); front.appendChild(meta);
        inner.appendChild(front); b.appendChild(inner);
        front.addEventListener('click', function () { if (Missions.flip) Missions.flip(b, m); else Missions.open(m); });
        grid.appendChild(b);
      });
      var more = $('#mission-more');
      if (more) {
        var rest = list.length - this.shown;
        more.style.display = rest > 0 ? '' : 'none';
        more.textContent = rest > 0 ? 'Show more — ' + rest + ' more ▸' : 'Show more ▸';
      }
      emit('missions');
    },
    open: function (m) {
      var modal = $('#mission-modal');
      if (!modal) return;
      function set(id, v) { var e = $(id); if (e) e.textContent = v; }
      set('#mm-num', m.num + ' · ' + m.domain.toUpperCase() + ' · ' + m.status);
      set('#mm-title', m.title);
      set('#mm-meta', '★' + (m.repo.stargazers_count || 0) + ' ⑂' + (m.repo.forks_count || 0) + ' · ' + (m.repo.language || '') + ' · updated ' + timeAgo(m.repo.updated_at));
      set('#mm-blurb', m.blurb);
      set('#mm-objective', m.objective);
      set('#mm-arch', m.arch);
      set('#mm-results', m.results);
      var code = $('#mm-code'); if (code) code.href = m.repo.html_url || '#missions';
      var demo = $('#mm-demo'); if (demo) { demo.href = m.repo.homepage || m.repo.html_url || '#missions'; demo.style.display = m.repo.homepage ? '' : 'none'; }
      modal.hidden = false;
      Missions._last = document.activeElement;
      var c = $('#mission-close'); if (c) c.focus();
      document.body.style.overflow = 'hidden';
    },
    close: function () {
      var modal = $('#mission-modal');
      if (modal) modal.hidden = true;
      document.body.style.overflow = '';
      if (Missions._last && Missions._last.focus) Missions._last.focus();
    },
    mark: function (tech) {
      $all('.mission-card').forEach(function (card) {
        var has = tech && (card.getAttribute('data-tech') || '').indexOf(tech) !== -1;
        card.classList.toggle('flash', !!has);
        card.classList.toggle('dim', !!tech && !has);
      });
    },
    init: function () {
      var self = this;
      var sel = $('#mission-filter');
      if (sel) sel.addEventListener('change', function () { self.filter = sel.value; self.shown = 10; self.render(); });
      var more = $('#mission-more');
      if (more) more.addEventListener('click', function () { self.shown += 10; self.render(); });
      var c = $('#mission-close');
      if (c) c.addEventListener('click', function () { self.close(); });
      var modal = $('#mission-modal');
      if (modal) modal.addEventListener('click', function (e) { if (e.target === modal) self.close(); });
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape') self.close(); });
      var rs = $('#mission-resync');
      if (rs) rs.addEventListener('click', function () { GitHub.refresh(true).then(function () { toast('GitHub resynced'); }); });
    }
  };

  /* ---------- Gallery ---------- */
  var Gallery = {
    photos: [], idx: 0,
    apiBase: function () {
      return 'https://api.github.com/repos/' + AEROXMD_CONFIG.org + '/' + AEROXMD_CONFIG.galleryRepo + '/contents/' + AEROXMD_CONFIG.galleryPath;
    },
    sync: function () {
      var note = $('#gallery-note'), wall = $('#gallery-wall');
      var KEY = 'aeroxmd_gallery_v1';
      var cached = storeGet(KEY);
      function paint(list, msg) {
        Gallery.photos = list;
        Gallery.render();
        if (note) note.textContent = msg;
      }
      if (cached && cached.list) paint(cached.list, 'GALLERY CACHED · ' + cached.list.length + ' frames');
      var host = location.hostname;
      var local = (host === 'localhost' || host === '127.0.0.1' || location.protocol === 'file:');
      return fetchJSON(this.apiBase()).then(function (entries) {
        var list = (entries || []).filter(function (e) { return e.type === 'file' && /\.(jpe?g|png|webp|avif)$/i.test(e.name); })
          .map(function (e) { return { name: e.name, url: e.download_url }; })
          .sort(function (a, b) { return a.name.localeCompare(b.name); });
        var join = list.map(function (p) { return p.name; }).join('|');
        if (!cached || cached.join !== join) {
          storeSet(KEY, { join: join, list: list });
          paint(list, list.length ? ('GALLERY LIVE ✓ · ' + list.length + ' frames') : 'GALLERY EMPTY — drop photos into assets/gallery/ and push.');
        } else if (note && !list.length) {
          note.textContent = 'GALLERY EMPTY — drop photos into assets/gallery/ and push.';
        } else if (note && note.textContent.indexOf('CACHED') === 0) {
          note.textContent = 'GALLERY LIVE ✓ · ' + list.length + ' frames';
        }
        if (local && note && list.length) note.textContent += ' · (pushed copy; local-only files appear after push)';
      }).catch(function (err) {
        var reason = err && (err.status === 403 || err.status === 429) ? 'RATE_LIMITED' : 'UNREACHABLE';
        if (note) note.textContent = cached && cached.list ? ('GALLERY OFFLINE — cached frames shown · ' + reason) : ('GALLERY ' + reason + ' — push assets/gallery/ to GitHub first.');
      });
    },
    render: function () {
      var wall = $('#gallery-wall');
      if (!wall) return;
      wall.innerHTML = '';
      this.photos.forEach(function (p, i) {
        var b = document.createElement('button');
        b.className = 'g-frame';
        var img = document.createElement('img');
        img.loading = 'lazy';
        img.src = p.url;
        img.alt = p.name.replace(/\.[a-z]+$/i, '').replace(/[-_]+/g, ' ');
        b.appendChild(img);
        b.addEventListener('click', function () { Gallery.open(i); });
        wall.appendChild(b);
      });
      emit('gallery');
    },
    open: function (i) {
      var v = $('#viewer');
      if (!v || !this.photos.length) return;
      this.idx = (i + this.photos.length) % this.photos.length;
      var p = this.photos[this.idx];
      var img = $('#viewer-img');
      if (img) { img.src = p.url; img.alt = p.name; }
      var cap = $('#viewer-cap');
      if (cap) cap.textContent = (this.idx + 1) + '/' + this.photos.length + ' · ' + p.name;
      v.hidden = false;
      document.body.style.overflow = 'hidden';
      Gallery._last = document.activeElement;
      var c = $('#viewer-close'); if (c) c.focus();
    },
    close: function () {
      var v = $('#viewer');
      if (v) v.hidden = true;
      document.body.style.overflow = '';
      if (Gallery._last && Gallery._last.focus) Gallery._last.focus();
    },
    init: function () {
      var self = this;
      var c = $('#viewer-close'); if (c) c.addEventListener('click', function () { self.close(); });
      var p = $('#viewer-prev'); if (p) p.addEventListener('click', function () { self.open(self.idx - 1); });
      var n = $('#viewer-next'); if (n) n.addEventListener('click', function () { self.open(self.idx + 1); });
      var v = $('#viewer');
      if (v) v.addEventListener('click', function (e) { if (e.target === v) self.close(); });
      document.addEventListener('keydown', function (e) {
        if (!v || v.hidden) return;
        if (e.key === 'Escape') self.close();
        if (e.key === 'ArrowLeft') self.open(self.idx - 1);
        if (e.key === 'ArrowRight') self.open(self.idx + 1);
      });
      var sx = null;
      if (v) {
        v.addEventListener('touchstart', function (e) { sx = e.touches[0].clientX; }, { passive: true });
        v.addEventListener('touchend', function (e) {
          if (sx == null) return;
          var dx = e.changedTouches[0].clientX - sx;
          if (dx > 40) self.open(self.idx - 1);
          if (dx < -40) self.open(self.idx + 1);
          sx = null;
        });
      }
    }
  };

  /* ---------- Skill graph ---------- */
  var SkillGraph = {
    init: function () {
      var g = $('#skill-graph');
      if (!g) return;
      g.innerHTML = '';
      SKILL_TREE.forEach(function (s) {
        var b = document.createElement('button');
        b.className = 'skill-node';
        b.setAttribute('aria-pressed', 'false');
        var t = document.createElement('b'); t.textContent = s.name;
        var c = document.createElement('span'); c.textContent = s.cat + ' · ' + s.tech;
        b.appendChild(t); b.appendChild(c);
        b.setAttribute('data-skill', s.tech);
        function pick() {
          var on = b.getAttribute('aria-pressed') === 'true';
          SkillGraph.select(on ? null : s.tech);
        }
        b.addEventListener('click', pick);
        g.appendChild(b);
      });
    },
    select: function (tech) {
      $all('.skill-node').forEach(function (x) { x.setAttribute('aria-pressed', String(x.getAttribute('data-skill') === tech)); });
      Missions.mark(tech);
      SkillGraph.current = tech;
      emit('skill');
    }
  };

  /* ---------- Terminal ---------- */
  var Terminal = {
    clearance: false,
    init: function () {
      var term = $('#terminal');
      if (!term) return;
      var out = $('#term-out'), inp = $('#term-in');
      function print(s) { if (out) { out.textContent += s + '\n'; out.scrollTop = out.scrollHeight; } }
      function toggle(show) {
        term.hidden = (show === undefined) ? !term.hidden : !show;
        if (!term.hidden && inp) inp.focus();
      }
      document.addEventListener('keydown', function (e) {
        if (e.key === '`' && document.activeElement !== inp) { e.preventDefault(); toggle(); }
        if (e.key === 'Escape' && !term.hidden && document.activeElement === inp) toggle(false);
      });
      var c = $('#term-close');
      if (c) c.addEventListener('click', function () { toggle(false); });
      var seq = ['ArrowUp', 'ArrowUp', 'ArrowDown', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'ArrowLeft', 'ArrowRight', 'b', 'a'];
      var ki = 0;
      document.addEventListener('keydown', function (e) {
        ki = (e.key === seq[ki]) ? ki + 1 : 0;
        if (ki === seq.length) { Terminal.clearance = true; ki = 0; toast('Clearance granted — Konami accepted'); print('CLEARANCE GRANTED'); }
      });
      if (inp) inp.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter') return;
        var raw = inp.value.trim();
        inp.value = '';
        print('> ' + raw);
        Terminal.exec(raw, print, toggle);
      });
      Terminal.print = print;
      Terminal.toggle = toggle;
    },
    exec: function (raw, print, toggle) {
      var parts = raw.split(/\s+/).filter(Boolean);
      var cmd = (parts[0] || '').toLowerCase();
      var arg = parts.slice(1).join(' ');
      function missions() {
        var list = Missions.filtered().slice(0, 10);
        list.forEach(function (m) { print(m.num + ' ' + m.title + ' [' + m.domain + '] ★' + (m.repo.stargazers_count || 0)); });
      }
      switch (cmd) {
        case 'help': print('help status missions mission <name> lab skills gallery [sync] github [resync] env telemetry ls open <section> motion boot [replay] clear sudo'); break;
        case 'status': print('repos=' + Missions.repos.length + ' photos=' + Gallery.photos.length + ' net=' + (navigator.onLine ? 'online' : 'offline') + (Terminal.clearance ? ' clearance=GRANTED' : '')); break;
        case 'missions': missions(); break;
        case 'mission': {
          var q = arg.toLowerCase();
          var m = Missions.repos.map(function (r) { return Missions.enrich(r); }).filter(function (x) { return (x.title + ' ' + x.num).toLowerCase().indexOf(q) !== -1; })[0];
          if (m) { Missions.open(m); print('Opening ' + m.num); } else print('Mission not found: ' + arg);
          break;
        }
        case 'lab': EXPERIMENTS.forEach(function (x) { print(x.id + ' ' + x.name + ' — ' + x.result); }); break;
        case 'skills': SKILL_TREE.forEach(function (s) { print(s.name + ' [' + s.cat + ']'); }); break;
        case 'gallery': if (arg === 'sync') { Gallery.sync().then(function () { print('Gallery synced: ' + Gallery.photos.length); }); } else print('photos=' + Gallery.photos.length); break;
        case 'github': if (arg === 'resync' || arg === 'resync'.slice(0, arg.length)) { GitHub.refresh(true).then(function () { print('GitHub resynced'); }); } else print($('#gh-sync-state') ? $('#gh-sync-state').textContent : 'n/a'); break;
        case 'env': print('viewport=' + window.innerWidth + 'x' + window.innerHeight + ' dpr=' + (window.devicePixelRatio || 1) + ' threads=' + (navigator.hardwareConcurrency || 'n/a')); break;
        case 'telemetry': print('strip=simulation; env panel=real device data'); break;
        case 'ls': print('missions demos gallery live telemetry stack get-started sponsors contact'); break;
        case 'open': { var t = document.getElementById(arg); if (t) { t.scrollIntoView({ behavior: 'smooth' }); print('Opening #' + arg); } else print('Unknown section: ' + arg); break; }
        case 'motion': { var b = $('#motion-btn'); if (b) b.click(); print('Motion requested'); break; }
        case 'boot': Boot.replay(); print('Boot replaying'); break;
        case 'clear': { var o = $('#term-out'); if (o) o.textContent = ''; break; }
        case 'sudo': print('Nice try. This console flies drones, not privilege escalations.'); break;
        case '': break;
        default: print('Unknown: ' + cmd + ' — try help');
      }
    }
  };

  /* ---------- Contact ---------- */
  function initContact() {
    $all('[data-copy]').forEach(function (b) {
      b.addEventListener('click', function () {
        var v = b.getAttribute('data-copy');
        function ok() { toast('Handle copied'); }
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(v).then(ok, function () { toast(v); });
        else { toast(v); }
      });
    });
    var f = $('#contact-form');
    if (f) f.addEventListener('submit', function (e) {
      e.preventDefault();
      var n = ($('#cf-name') || {}).value || '';
      var m = ($('#cf-msg') || {}).value || '';
      var url = 'mailto:robotronics@iitmandi.ac.in?subject=' + encodeURIComponent('AEROXMD contact — ' + n) + '&body=' + encodeURIComponent(m);
      window.location.href = url;
      toast('Opening mail client…');
    });
  }

  /* ---------- Bootstrap ---------- */
  function initChrome() {
    var prog = $('#progress');
    function onScroll() {
      var h = document.documentElement;
      var max = h.scrollHeight - h.clientHeight;
      if (prog) prog.style.width = (max > 0 ? (h.scrollTop / max * 100) : 0) + '%';
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    var rb = $('#reduce-motion-btn');
    if (rb) rb.addEventListener('click', function () {
      var on = document.body.classList.toggle('reduced-motion');
      toast(on ? 'Reduced motion ON' : 'Reduced motion OFF');
    });
  }

  Missions.init();
  FlowChart.init();
  Demos.init();
  Gallery.init();
  Terminal.init();
  Telemetry.init();
  Drone3D.init();
  EnvTelemetry.init();
  SectionFX.init();
  SkillGraph.init();
  initContact();
  initChrome();
  Boot.run();
  GitHub.refresh(false);
  Gallery.sync();

  // Shared with the fx-*.js files.
  window.AX = {
    $: $, $all: $all, toast: toast, timeAgo: timeAgo, storeGet: storeGet, storeSet: storeSet, fetchJSON: fetchJSON,
    config: AEROXMD_CONFIG, CURATED: CURATED, SKILL_TREE: SKILL_TREE,
    Particles: Particles, Drone3D: Drone3D, GitHub: GitHub, Missions: Missions, Gallery: Gallery,
    SkillGraph: SkillGraph, EnvTelemetry: EnvTelemetry
  };
})();
