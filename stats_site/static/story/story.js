/* The Ninth Point: an interactive film of a Viperball national championship.
   Every play comes from story.json, written by scripts/build_story.py, which
   plays the game with the real engine and replays it for every choice. This
   file stages those records in 3D; it never decides an outcome itself. */
{
const $ = s => document.querySelector(s);
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let D = null;
const ST = {wp: [], marks: [], skip: false, follow: null, d1: null, d3: null, mode: 'orbit', poss: 'h'};

/* ── sound: synthesized, nothing downloaded ─────────────────────────── */
const Snd = {
  ctx: null, out: null, on: true,
  init() {
    try {
      const c = this.ctx = new (window.AudioContext || window.webkitAudioContext)();
      this.out = c.createGain(); this.out.gain.value = .8; this.out.connect(c.destination);
      const n = c.sampleRate * 2, b = c.createBuffer(1, n, c.sampleRate), d = b.getChannelData(0);
      let last = 0;
      for (let i = 0; i < n; i++) { last = (last + .02 * (Math.random() * 2 - 1)) / 1.02; d[i] = last * 3.5; }
      this.noise = b;
      const s = this.src(), f = c.createBiquadFilter(), g = c.createGain();
      f.type = 'lowpass'; f.frequency.value = 480; g.gain.value = .2;
      s.connect(f).connect(g).connect(this.out); s.start();
      const lfo = c.createOscillator(), lg = c.createGain();
      lfo.frequency.value = .11; lg.gain.value = .06; lfo.connect(lg).connect(g.gain); lfo.start();
      this.amb = g;
    } catch (e) { this.ctx = null; }
  },
  src() { const s = this.ctx.createBufferSource(); s.buffer = this.noise; s.loop = true; return s; },
  roar(level = 1) {
    if (!this.ctx) return;
    const c = this.ctx, t = c.currentTime, s = this.src(), f = c.createBiquadFilter(), g = c.createGain();
    f.type = 'bandpass'; f.Q.value = .6;
    f.frequency.setValueAtTime(450, t); f.frequency.linearRampToValueAtTime(1500, t + .5); f.frequency.linearRampToValueAtTime(700, t + 3);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.95 * level, t + .3); g.gain.exponentialRampToValueAtTime(.001, t + 3.4);
    s.connect(f).connect(g).connect(this.out); s.start(t); s.stop(t + 3.5);
  },
  tone(freqs, dur, type = 'sine', vol = .12, attack = .02) {
    if (!this.ctx) return;
    const c = this.ctx, t = c.currentTime, g = c.createGain();
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + attack); g.gain.exponentialRampToValueAtTime(.0008, t + dur);
    g.connect(this.out);
    freqs.forEach(fq => { const o = c.createOscillator(); o.type = type; o.frequency.value = fq; o.connect(g); o.start(t); o.stop(t + dur + .05); });
  },
  whistle() {
    if (!this.ctx) return;
    const c = this.ctx, t = c.currentTime, o = c.createOscillator(), o2 = c.createOscillator(), g = c.createGain(), trem = c.createOscillator(), tg = c.createGain();
    o.frequency.value = 2950; o2.frequency.value = 3180; trem.frequency.value = 28; tg.gain.value = .05;
    trem.connect(tg).connect(g.gain); g.gain.setValueAtTime(.07, t); g.gain.exponentialRampToValueAtTime(.001, t + .42);
    o.connect(g); o2.connect(g); g.connect(this.out);
    [o, o2, trem].forEach(x => { x.start(t); x.stop(t + .45); });
  },
  thud() {
    if (!this.ctx) return;
    const c = this.ctx, t = c.currentTime, o = c.createOscillator(), g = c.createGain();
    o.frequency.setValueAtTime(150, t); o.frequency.exponentialRampToValueAtTime(42, t + .18);
    g.gain.setValueAtTime(.55, t); g.gain.exponentialRampToValueAtTime(.001, t + .22);
    o.connect(g).connect(this.out); o.start(t); o.stop(t + .25);
  },
  sting(kind) { // a short chord for the turns of the story
    const ch = {open: [146.8, 220, 293.7], tense: [138.6, 207.7, 261.6], win: [196, 246.9, 293.7, 392], lose: [130.8, 155.6, 196]}[kind] || [220];
    this.tone(ch, 3.2, 'triangle', .07, .4);
  },
  toggle() { this.on = !this.on; if (this.out) this.out.gain.value = this.on ? .8 : 0; return this.on; }
};

/* ── the stadium ───────────────────────────────────────────────────── */
const canvas = $('#scene');
const R = new THREE.WebGLRenderer({canvas, antialias: true, powerPreference: 'high-performance'});
R.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFSoftShadowMap;
R.outputEncoding = THREE.sRGBEncoding;
const S = new THREE.Scene();
S.background = new THREE.Color(0x04070b);
S.fog = new THREE.Fog(0x04070b, 150, 340);
const cam = new THREE.PerspectiveCamera(38, 1, .5, 900);
cam.position.set(50, 60, -140);
const camGoal = {pos: new THREE.Vector3(50, 60, -140), look: new THREE.Vector3(50, 0, 0)};
const camLook = new THREE.Vector3(50, 0, 0);
function resize() {
  const w = innerWidth, h = innerHeight;
  R.setSize(w, h, false); cam.aspect = w / h;
  cam.fov = w < 700 ? 52 : 38; cam.updateProjectionMatrix();
}
addEventListener('resize', resize); resize();

S.add(new THREE.HemisphereLight(0x9fb6d6, 0x0a160c, .55));
const sun = new THREE.DirectionalLight(0xfff4e0, .95);
sun.position.set(30, 90, -60); sun.target.position.set(50, 0, 0);
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, {left: -80, right: 80, top: 50, bottom: -50, near: 10, far: 260});
S.add(sun, sun.target);
const fill = new THREE.DirectionalLight(0xbfd4ff, .35); fill.position.set(70, 60, 80); S.add(fill);

function fieldTexture(colH, colA, nameH, nameA) {
  const PX = 20, W = 130 * PX, H = 63 * PX, c = document.createElement('canvas');
  c.width = W; c.height = H;
  const g = c.getContext('2d');
  const X = x => (x + 15) * PX, Z = z => (z + 31.5) * PX;
  g.fillStyle = '#123d22'; g.fillRect(0, 0, W, H);
  for (let y = 0; y < 100; y += 5) { g.fillStyle = (y / 5) % 2 ? '#1d5a31' : '#1a522d'; g.fillRect(X(y), Z(-26.67), 5 * PX, 53.33 * PX); }
  g.fillStyle = colH; g.fillRect(X(-10), Z(-26.67), 10 * PX, 53.33 * PX);
  g.fillStyle = colA; g.fillRect(X(100), Z(-26.67), 10 * PX, 53.33 * PX);
  const word = (txt, x, rot, color) => {
    g.save(); g.translate(X(x), Z(0)); g.rotate(rot); g.fillStyle = color;
    g.font = `700 ${7 * PX}px "Barlow Condensed", Arial Narrow, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(txt.toUpperCase(), 0, 0); g.restore();
  };
  word(nameH, -5, -Math.PI / 2, 'rgba(255,255,255,.92)');
  word(nameA, 105, Math.PI / 2, '#154733');
  g.strokeStyle = '#f4f1ea'; g.lineWidth = .22 * PX;
  g.strokeRect(X(-10), Z(-26.67), 120 * PX, 53.33 * PX);
  for (let y = 0; y <= 100; y += 5) {
    g.lineWidth = (y % 50 === 0 ? .35 : .18) * PX;
    g.beginPath(); g.moveTo(X(y), Z(-26.67)); g.lineTo(X(y), Z(26.67)); g.stroke();
  }
  g.lineWidth = .12 * PX;
  for (let y = 1; y < 100; y++) {
    for (const z of [-26.2, -9.5, 9.5, 26.2]) { g.beginPath(); g.moveTo(X(y), Z(z - .45)); g.lineTo(X(y), Z(z + .45)); g.stroke(); }
  }
  g.fillStyle = '#f4f1ea'; g.font = `600 ${2.6 * PX}px "Barlow Condensed", Arial Narrow, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
  for (let y = 10; y < 100; y += 10) {
    const n = String(y <= 50 ? y : 100 - y);
    for (const [z, r] of [[-19, 0], [19, Math.PI]]) { g.save(); g.translate(X(y), Z(z)); g.rotate(r); g.fillText(n, 0, 0); g.restore(); }
  }
  g.strokeStyle = 'rgba(244,241,234,.55)'; g.lineWidth = .25 * PX;
  g.beginPath(); g.arc(X(50), Z(0), 5 * PX, 0, Math.PI * 2); g.stroke();
  g.fillStyle = 'rgba(244,241,234,.75)'; g.font = `700 ${3 * PX}px "Barlow Condensed", sans-serif`; g.fillText('CVL', X(50), Z(0));
  const t = new THREE.CanvasTexture(c); t.anisotropy = R.capabilities.getMaxAnisotropy(); t.encoding = THREE.sRGBEncoding;
  return t;
}
let field;
function buildField() {
  const tex = fieldTexture(D.teams.h.colors[0], D.teams.a.colors[1], D.teams.h.name, D.teams.a.name);
  field = new THREE.Mesh(new THREE.PlaneGeometry(130, 63), new THREE.MeshStandardMaterial({map: tex, roughness: .95}));
  field.rotation.x = -Math.PI / 2; field.position.set(50, 0, 0); field.receiveShadow = true; S.add(field);
  const apron = new THREE.Mesh(new THREE.PlaneGeometry(420, 320), new THREE.MeshStandardMaterial({color: 0x0b1a10, roughness: 1}));
  apron.rotation.x = -Math.PI / 2; apron.position.set(50, -.05, 0); S.add(apron);
}
const posts = [];
function buildPosts() {
  const m = new THREE.MeshStandardMaterial({color: 0xffd23f, emissive: 0x332600, roughness: .4});
  for (const x of [-10, 110]) {
    const grp = new THREE.Group();
    const cyl = (h, r) => new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 10), m);
    const base = cyl(3.3, .18); base.position.y = 1.65;
    const bar = cyl(6.2, .12); bar.rotation.x = Math.PI / 2; bar.position.y = 3.3;
    const l = cyl(9, .1), r = cyl(9, .1); l.position.set(0, 7.8, -3.1); r.position.set(0, 7.8, 3.1);
    grp.add(base, bar, l, r); grp.position.set(x, 0, 0);
    grp.traverse(o => { o.castShadow = true; });
    S.add(grp); posts.push(grp);
  }
}
function buildStands() {
  const concrete = new THREE.MeshStandardMaterial({color: 0x1a1f26, roughness: .9});
  const palette = [D.teams.h.colors[0], '#dfe6ee', D.teams.a.colors[0], D.teams.a.colors[1], '#2a2f36', '#8b95a1', D.teams.h.colors[0]].map(c => new THREE.Color(c));
  const fans = [];
  let seed = 7;
  const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  for (const sgn of [-1, 1]) {
    for (let k = 0; k < 14; k++) {
      const z = sgn * (35 + k * 1.9), y = 1 + k * 1.35;
      const step = new THREE.Mesh(new THREE.BoxGeometry(130, 1.35, 1.9), concrete);
      step.position.set(50, y - .7, z); step.receiveShadow = true; S.add(step);
      for (let x = -12; x <= 112; x += .95) {
        if (rnd() < .12) continue;
        const homeSide = sgn < 0;
        let c = palette[Math.floor(rnd() * palette.length)];
        if (rnd() < .5) c = homeSide ? palette[0] : palette[3];
        fans.push([x + (rnd() - .5) * .3, y + .55, z + (rnd() - .5) * .4, c]);
      }
    }
  }
  for (const sx of [-1, 1]) {
    for (let k = 0; k < 9; k++) {
      const x = 50 + sx * (72 + k * 1.9), y = 1 + k * 1.35;
      const step = new THREE.Mesh(new THREE.BoxGeometry(1.9, 1.35, 70), concrete);
      step.position.set(x, y - .7, 0); S.add(step);
      for (let z = -33; z <= 33; z += .95) { if (rnd() < .2) continue; fans.push([x, y + .55, z, palette[Math.floor(rnd() * palette.length)]]); }
    }
  }
  const geo = new THREE.BoxGeometry(.6, .95, .55);
  const mat = new THREE.MeshLambertMaterial();
  const crowd = new THREE.InstancedMesh(geo, mat, fans.length);
  const m4 = new THREE.Matrix4();
  fans.forEach((f, i) => { m4.makeTranslation(f[0], f[1], f[2]); crowd.setMatrixAt(i, m4); crowd.setColorAt(i, f[3]); });
  S.add(crowd);
  ST.crowd = {mesh: crowd, fans, phase: 0};
  // light towers
  const glow = new THREE.SpriteMaterial({map: glowTexture(), color: 0xfff1d6, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false});
  for (const [x, z] of [[-18, -58], [118, -58], [-18, 58], [118, 58]]) {
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(.5, .8, 44, 8), concrete); pole.position.set(x, 22, z); S.add(pole);
    const panel = new THREE.Mesh(new THREE.BoxGeometry(8, 4, .6), new THREE.MeshBasicMaterial({color: 0xfff6e6}));
    panel.position.set(x, 45, z); panel.lookAt(50, 0, 0); S.add(panel);
    const sp = new THREE.Sprite(glow); sp.scale.set(34, 34, 1); sp.position.set(x, 45, z); S.add(sp);
  }
  const starGeo = new THREE.BufferGeometry(), pts = [];
  for (let i = 0; i < 700; i++) { const a = rnd() * Math.PI * 2, e = .25 + rnd() * .9, r = 600; pts.push(50 + r * Math.cos(a) * Math.cos(e), r * Math.sin(e), r * Math.sin(a) * Math.cos(e)); }
  starGeo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
  S.add(new THREE.Points(starGeo, new THREE.PointsMaterial({color: 0x9fb2c8, size: 1.4, sizeAttenuation: false, fog: false})));
}
function glowTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d'), gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(.25, 'rgba(255,240,210,.5)'); gr.addColorStop(1, 'rgba(255,240,210,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

/* ── players, ball, markers ────────────────────────────────────────── */
const players = {h: [], a: []};
const labelCache = new Map();
function labelSprite(text, color) {
  const key = text + color;
  if (!labelCache.has(key)) {
    const c = document.createElement('canvas'), g = c.getContext('2d');
    g.font = '600 46px "Barlow Condensed", Arial Narrow, sans-serif';
    const w = Math.ceil(g.measureText(text).width) + 28; c.width = w; c.height = 64;
    g.font = '600 46px "Barlow Condensed", Arial Narrow, sans-serif';
    g.fillStyle = 'rgba(7,11,16,.86)'; g.fillRect(0, 0, w, 64);
    g.fillStyle = color; g.fillRect(0, 0, 6, 64);
    g.fillStyle = '#f3efe6'; g.textBaseline = 'middle'; g.fillText(text, 16, 34);
    const t = new THREE.CanvasTexture(c); t.encoding = THREE.sRGBEncoding;
    labelCache.set(key, {t, w});
  }
  const {t, w} = labelCache.get(key);
  // Constant size on screen, whatever the camera distance.
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({map: t, depthTest: false, transparent: true, sizeAttenuation: false}));
  const h = innerWidth < 700 ? .042 : .034;
  sp.scale.set(w / 64 * h, h, 1); sp.renderOrder = 10;
  return sp;
}
function buildPlayers() {
  const body = new THREE.CapsuleGeometry(.42, 1.0, 4, 10), head = new THREE.SphereGeometry(.3, 12, 10);
  const ringGeo = new THREE.RingGeometry(.75, 1.0, 28);
  for (const side of ['h', 'a']) {
    const [c1, c2] = D.teams[side].colors;
    const jersey = new THREE.MeshStandardMaterial({color: side === 'h' ? c1 : c2, roughness: .6});
    const trim = new THREE.MeshStandardMaterial({color: side === 'h' ? '#e8edf3' : c1, roughness: .7});
    for (let i = 0; i < 13; i++) {
      const g = new THREE.Group();
      const b = new THREE.Mesh(body, jersey); b.position.y = .95; b.castShadow = true;
      const hd = new THREE.Mesh(head, trim); hd.position.y = 1.95; hd.castShadow = true;
      const ring = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({color: 0xfee123, transparent: true, opacity: .9, side: THREE.DoubleSide}));
      ring.rotation.x = -Math.PI / 2; ring.position.y = .04; ring.visible = false;
      g.add(b, hd, ring); S.add(g);
      players[side].push({g, ring, label: null, tag: '', name: '', role: '', side, from: new THREE.Vector3(), to: new THREE.Vector3(), path: null});
    }
  }
}
const ball = new THREE.Mesh(new THREE.SphereGeometry(.34, 14, 10), new THREE.MeshStandardMaterial({color: 0x7a3c1c, roughness: .55}));
ball.scale.set(1, .62, .62); ball.castShadow = true; S.add(ball);
const ballGlow = new THREE.Sprite(new THREE.SpriteMaterial({map: glowTexture(), color: 0xffe9b0, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false}));
ballGlow.scale.set(3, 3, 1); S.add(ballGlow);
const markerMat = (c) => new THREE.MeshBasicMaterial({color: c, transparent: true, opacity: .85});
const losLine = new THREE.Mesh(new THREE.PlaneGeometry(.35, 53.3), markerMat(0x4f9bff)); losLine.rotation.x = -Math.PI / 2; losLine.position.y = .03; S.add(losLine);
const fdLine = new THREE.Mesh(new THREE.PlaneGeometry(.35, 53.3), markerMat(0xfee123)); fdLine.rotation.x = -Math.PI / 2; fdLine.position.y = .03; S.add(fdLine);
const flag = new THREE.Mesh(new THREE.PlaneGeometry(.7, .7), new THREE.MeshBasicMaterial({color: 0xffd400, side: THREE.DoubleSide})); flag.visible = false; S.add(flag);

function clearLabels() {
  for (const side of ['h', 'a']) for (const p of players[side]) {
    if (p.label) { p.g.remove(p.label); p.label = null; }
    p.ring.visible = false;
  }
}
function setLabel(p, text, color) {
  if (p.label) p.g.remove(p.label);
  p.label = labelSprite(text, color); p.label.position.y = 3.3; p.g.add(p.label);
}

/* ── formations from the engine's records ──────────────────────────── */
const absX = (side, fp) => side === 'h' ? fp : 100 - fp;
const dirOf = side => side === 'h' ? 1 : -1;
const OFF_ROLE = {ZB: 'ZB', VP: 'VP', HB: 'MID', WB: 'MID', SB: 'MID', SH: 'MID', OL: 'OL', CC: 'CC', UB: 'FLEX', SE: 'FLEX', SG: 'END', DL: 'OL', KP: 'MID', RV: 'MID', WM: 'MID'};
const DEF_ROLE = {DL: 'DL', KP: 'KP', WM: 'WM', RV: 'RV', HB: 'BACK', WB: 'BACK', SB: 'BACK', VP: 'BACK', SG: 'BACK', SH: 'BACK', ZB: 'BACK', OL: 'DL', CC: 'DL', UB: 'BACK', SE: 'BACK'};
const LINEUP_ROLE = {'Zeroback': 'ZB', 'Offensive Line': 'OL', 'Seagull': 'END', 'Midfield': 'MID', 'Concierge': 'CC', 'Upback': 'FLEX', 'Split End': 'FLEX',
  'Defensive Line': 'DL', 'Keeper': 'KP', 'Wide Monitor': 'WM', 'Rover': 'RV', 'Punter': 'ZB'};
function slots(p) {
  const off = p.pos, d = dirOf(off), X0 = absX(off, p.fp ?? 50);
  const zs = x => (x == null ? 0 : (x - 26.67)) * d;
  const zc = Math.max(-18, Math.min(18, zs(p.x0)));
  const at = (dx, z) => new THREE.Vector3(X0 + d * dx, 0, Math.max(-25.5, Math.min(25.5, z)));
  const o = [
    {r: 'CC', v: at(-.6, zc)}, {r: 'OL', v: at(-.6, zc - 2.2)}, {r: 'OL', v: at(-.6, zc + 2.2)}, {r: 'OL', v: at(-.6, zc - 4.4)}, {r: 'OL', v: at(-.6, zc + 4.4)},
    {r: 'END', v: at(-.6, zc + 6.6)}, {r: 'ZB', v: at(-5.5, zc)},
    {r: 'FLEX', v: p.pers === 'Upback' ? at(-3, zc + 2) : at(-.8, zc > 0 ? zc - 19 : zc + 19)},
    {r: 'VP', v: at(-4, zc - 3.5)}, {r: 'MID', v: at(-7, zc - 13)}, {r: 'MID', v: at(-6.5, zc - 7)}, {r: 'MID', v: at(-6.5, zc + 9)}, {r: 'MID', v: at(-7.5, zc + 15)},
  ];
  const sp = p.spread || {left: 4, box: 4, right: 4};
  const backsZ = [];
  for (let i = 0; i < Math.min(2, sp.left || 0); i++) backsZ.push(zc - 10 - i * 6);
  for (let i = 0; i < Math.min(2, sp.right || 0); i++) backsZ.push(zc + 10 + i * 6);
  while (backsZ.length < 4) backsZ.push(zc + (backsZ.length % 2 ? 4 : -4));
  const wm = p.wm ?? 15, rv = p.rv ?? 8;
  const dl = [0, -2.4, 2.4, -4.8, 4.8];
  const df = [
    ...dl.map(z => ({r: 'DL', v: at(1.3, zc + z)})),
    ...backsZ.slice(0, 4).map(z => ({r: 'BACK', v: at(7 + Math.abs(z - zc) * .12, z)})),
    {r: 'KP', v: at(Math.max(wm + 6, 20), -9)}, {r: 'KP', v: at(Math.max(wm + 6, 20), 9)},
    {r: 'WM', v: at(wm, zc * .4)}, {r: 'RV', v: at(rv, zc + (p.pers === 'Upback' ? 2 : -3))},
  ];
  return {off: o, def: df, X0, d, zc, zs, at};
}
function place(p, lineup) {
  clearLabels(); flag.visible = false;
  const s = slots(p), offSide = p.pos, defSide = offSide === 'h' ? 'a' : 'h';
  const assign = (side, list, roster, roleMap, involved) => {
    const free = list.map((x, i) => ({...x, i, used: false}));
    const pick = r => free.find(f => !f.used && f.r === r) || free.find(f => !f.used);
    const out = new Array(13).fill(null);
    const named = [];
    if (roster) for (const [tag, name, role] of roster) named.push({tag, name, r: LINEUP_ROLE[role] || 'MID'});
    for (const inv of involved) if (!named.find(n => n.name === inv[1])) named.unshift({tag: inv[0], name: inv[1], r: roleMap[(inv[0] || '').slice(0, 2)] || 'MID'});
    let k = 0;
    for (const n of named) {
      if (k >= 13) break;
      const sl = pick(n.r); if (!sl) break; sl.used = true;
      const pl = players[side][k++];
      Object.assign(pl, {tag: n.tag, name: n.name, role: n.r});
      pl.g.position.copy(sl.v); pl.from.copy(sl.v); pl.to.copy(sl.v); pl.path = null;
    }
    for (; k < 13; k++) {
      const sl = pick('MID'); sl.used = true;
      const pl = players[side][k];
      Object.assign(pl, {tag: '', name: '', role: sl.r});
      pl.g.position.copy(sl.v); pl.from.copy(sl.v); pl.to.copy(sl.v); pl.path = null;
    }
  };
  assign(offSide, s.off, lineup && lineup.off, OFF_ROLE, p.pl || []);
  assign(defSide, s.def, lineup && lineup.def, DEF_ROLE, p.df || []);
  for (const side of ['h', 'a']) for (const pl of players[side]) pl.g.rotation.y = side === offSide ? (s.d > 0 ? -Math.PI / 2 : Math.PI / 2) : (s.d > 0 ? Math.PI / 2 : -Math.PI / 2);
  const zbP = players[offSide].find(x => x.role === 'ZB') || players[offSide][0];
  ball.position.set(s.X0, .45, s.zc);
  losLine.position.x = s.X0;
  const fdX = s.X0 + s.d * (p.ytg ?? 20);
  fdLine.position.x = Math.max(-10, Math.min(110, fdX)); fdLine.visible = (p.dn ?? 0) > 0 && Math.abs(fdX - s.X0) < 60;
  ST.poss = offSide;
  return {s, zb: zbP, offSide, defSide};
}
const find = (side, who) => who ? players[side].find(p => p.name === who[1]) || players[side].find(p => p.tag === who[0]) : null;

/* ── staging a play ────────────────────────────────────────────────── */
const SCORE = new Set(['touchdown', 'successful_kick', 'safety', 'int_return_td', 'punt_return_td', 'kick_return_td', 'missed_dk_return_td', 'interception_mark', 'pindown']);
const TURN = new Set(['fumble', 'kick_pass_intercepted', 'lateral_intercepted', 'turnover_on_downs', 'int_return_td', 'interception_mark']);
const ease = t => t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
function track(pl, keys) { pl.path = keys; }
function evalPath(keys, t) {
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    if (t <= keys[i][0]) {
      const [t0, a] = keys[i - 1], [t1, b] = keys[i];
      return a.clone().lerp(b, ease((t - t0) / Math.max(1e-6, t1 - t0)));
    }
  }
  return keys[keys.length - 1][1];
}
let anim = null;
function stage(p, opts = {}) {
  const lineup = opts.lineup || null;
  const {s, zb, offSide, defSide} = place(p, lineup);
  const d = s.d, V = (x, z, y = 0) => new THREE.Vector3(x, y, z);
  const type = p.type || 'run', res = p.res || '';
  const color = D.teams[offSide].colors[offSide === 'h' ? 0 : 1];
  const dcolor = D.teams[defSide].colors[defSide === 'h' ? 0 : 1];
  const yds = p.yds || 0;
  let endX = s.X0 + d * yds;
  if (res === 'touchdown' && !TURN.has(res)) endX = d > 0 ? 104 : -4;
  endX = Math.max(-9, Math.min(109, endX));
  const endZ = p.x1 != null ? Math.max(-25, Math.min(25, s.zs(p.x1))) : s.zc + (Math.random() - .5) * 6;
  const carrierWho = (p.pl || [])[ (p.pl || []).length - 1 ];
  const first = find(offSide, (p.pl || [])[0]);
  const carrier = find(offSide, carrierWho) || zb;
  const tackler = find(defSide, (p.df || [])[0]);
  const ballKeys = [[0, ball.position.clone()]];
  const center = players[offSide].find(x => x.role === 'CC') || players[offSide][0];
  ballKeys.push([.1, zb.g.position.clone().setY(1.1)]);
  const lbl = (pl, who, col) => { if (pl && who) { setLabel(pl, `${who[0]} ${who[1].split(' ').slice(-1)[0]}`, col); pl.ring.visible = true; } };
  (p.pl || []).forEach(w => lbl(find(offSide, w), w, color));
  if (tackler) lbl(tackler, p.df[0], dcolor);
  if (ST.follow) for (const side of ['h', 'a']) { const f = players[side].find(x => x.name === ST.follow.name); if (f) { f.ring.visible = true; if (!f.label) setLabel(f, `${ST.follow.tag || ''} ${ST.follow.name.split(' ').slice(-1)[0]}`, '#fee123'); } }
  let kickT = -1, scoreAt = .9;
  const drift = (side, k) => { for (const pl of players[side]) if (!pl.path) track(pl, [[0, pl.g.position.clone()], [1, pl.g.position.clone().add(V(d * k, (Math.random() - .5) * 2))]]); };
  const converge = (target, amt) => { for (const pl of players[defSide]) if (!pl.path) { const a = pl.g.position.clone(); track(pl, [[0, a], [.25, a], [1, a.clone().lerp(target, amt)]]); } };
  if (type === 'drop_kick' || type === 'place_kick') {
    const kicker = first || zb;
    const kx = s.X0 - d * 7;
    track(kicker, [[0, kicker.g.position.clone()], [.15, V(kx, s.zc)]]);
    const made = res === 'successful_kick';
    const goalX = d > 0 ? 110 : -10;
    const gz = made ? (Math.random() - .5) * 3 : (Math.random() < .5 ? -1 : 1) * (3.6 + Math.random() * 2);
    ballKeys.push([.2, V(kx, s.zc, .6)]);
    ballKeys.push({arc: [.24, .82, V(kx, s.zc, .6), V(goalX + d * 2, gz, made ? 6.5 : 4.8), 9 + Math.abs(goalX - kx) * .08]});
    kickT = .24; scoreAt = .8;
    drift(offSide, .5); converge(V(kx, s.zc), .35);
  } else if (type === 'punt') {
    const kx = s.X0 - d * 12;
    const land = V(Math.max(-8, Math.min(108, s.X0 + d * 42)), endZ);
    track(zb, [[0, zb.g.position.clone()], [.15, V(kx, s.zc)]]);
    ballKeys.push([.2, V(kx, s.zc, 1)]);
    ballKeys.push({arc: [.24, .78, V(kx, s.zc, 1), land.clone().setY(1), 16]});
    const ret = tackler || players[defSide].find(x => x.role === 'KP');
    if (ret) track(ret, [[0, ret.g.position.clone()], [.7, land.clone()], [1, land.clone().add(V(-d * 6, 3))]]);
    kickT = .24; drift(offSide, 20);
  } else if (type === 'kick_pass') {
    const kicker = first || zb;
    const rec = carrier !== kicker ? carrier : find(offSide, (p.pl || [])[1]) || carrier;
    const air = Math.max(4, Math.min(45, yds > 0 ? yds * .65 + 3 : 8));
    const catchV = V(Math.max(-9, Math.min(109, s.X0 + d * air)), (endZ + s.zc) / 2);
    const intercepted = res.includes('intercept') || res === 'interception_mark' || res === 'int_return_td';
    track(kicker, [[0, kicker.g.position.clone()], [.2, kicker.g.position.clone().add(V(-d * 1.5, 0))]]);
    if (rec) track(rec, [[0, rec.g.position.clone()], [.55, catchV.clone()], [.95, V(endX, endZ)]]);
    ballKeys.push([.18, kicker.g.position.clone().setY(1)]);
    const incomplete = res === 'incomplete' || (yds === 0 && !intercepted && res === 'gain' && false);
    ballKeys.push({arc: [.2, .55, kicker.g.position.clone().setY(1), catchV.clone().setY(1.6), 4 + air * .22]});
    kickT = .2;
    if (intercepted && tackler) {
      track(tackler, [[0, tackler.g.position.clone()], [.55, catchV.clone()], [.95, catchV.clone().add(V(-d * 8, 2))]]);
      ballKeys.push([.95, catchV.clone().add(V(-d * 8, 2, 1))]);
    } else if (!incomplete) {
      ballKeys.push([.95, V(endX, endZ, 1)]);
      if (tackler) track(tackler, [[0, tackler.g.position.clone()], [.5, tackler.g.position.clone().lerp(catchV, .6)], [.95, V(endX + d * .8, endZ)]]);
    }
    converge(catchV, .45); drift(offSide, 2);
  } else if (type === 'lateral_chain' || (p.lat || 0) >= 2) {
    const chain = (p.pl || []).map(w => find(offSide, w)).filter(Boolean);
    if (!chain.length) chain.push(zb);
    const n = chain.length;
    chain.forEach((pl, i) => {
      const v = V(s.X0 + d * (1 + i * 2.5) , s.zc + (i + 1) * 4 * (endZ > s.zc ? 1 : -1));
      track(pl, [[0, pl.g.position.clone()], [.15 + i * .14, v], [i === n - 1 ? .95 : .2 + i * .14 + .2, i === n - 1 ? V(endX, endZ) : v.clone().add(V(d * 2, 0))]]);
      ballKeys.push([.16 + i * .14, v.clone().setY(1)]);
    });
    ballKeys.push([.95, V(endX, endZ, 1)]);
    if (tackler) track(tackler, [[0, tackler.g.position.clone()], [.95, V(endX + d * .8, endZ)]]);
    converge(V(endX, endZ), .5); drift(offSide, 3);
  } else if (type === 'penalty') {
    flag.visible = true; flag.position.set(s.X0 + d * 2, .2, s.zc + 3); flag.rotation.x = -Math.PI / 2;
    drift(offSide, .3); drift(defSide, -.3);
  } else if (type === 'kneel') {
    track(zb, [[0, zb.g.position.clone()], [.3, zb.g.position.clone().add(V(-d * .5, 0))]]);
    ballKeys.push([.3, zb.g.position.clone().setY(.4)]);
  } else { // runs, trick plays, option reads
    const c = carrier || zb;
    const startC = c.g.position.clone();
    track(c, [[0, startC], [.22, startC.clone().lerp(V(s.X0 - d * 1, s.zc), .7)], [.92, V(endX, endZ)]]);
    if (c !== zb) ballKeys.push([.22, startC.clone().lerp(V(s.X0 - d * 1, s.zc), .7).setY(1)]);
    ballKeys.push([.92, V(endX, endZ, 1)]);
    if (tackler) track(tackler, [[0, tackler.g.position.clone()], [.4, tackler.g.position.clone().lerp(V(endX, endZ), .5)], [.92, V(endX + d * .7, endZ + .4)]]);
    for (const pl of players[offSide]) if (!pl.path && (pl.role === 'OL' || pl.role === 'CC' || pl.role === 'END')) track(pl, [[0, pl.g.position.clone()], [.5, pl.g.position.clone().add(V(d * 1.6, 0))]]);
    converge(V(endX, endZ), .55); drift(offSide, 1.5);
  }
  const dur = (opts.fast ? 1.6 : 3.2) * (REDUCED ? .5 : 1);
  return new Promise(resolve => {
    let sounded = false, roared = false, whistled = false;
    anim = {
      t: 0, dur, update(dt) {
        this.t = Math.min(1, this.t + dt / this.dur);
        const t = this.t;
        for (const side of ['h', 'a']) for (const pl of players[side]) if (pl.path) pl.g.position.copy(evalPath(pl.path, t));
        // ball
        let pos = null;
        for (const k of ballKeys) if (k.arc) { const [a, b, from, to, h] = k.arc; if (t >= a && t <= b) { const u = (t - a) / (b - a); pos = from.clone().lerp(to, u); pos.y = from.y + (to.y - from.y) * u + Math.sin(Math.PI * u) * h; } }
        if (!pos) {
          const plain = ballKeys.filter(k => !k.arc);
          const arcs = ballKeys.filter(k => k.arc);
          const afterArc = arcs.find(k => t > k.arc[1]);
          let keys = plain;
          if (afterArc) keys = [[afterArc.arc[1], afterArc.arc[3]], ...plain.filter(k => k[0] > afterArc.arc[1])];
          else keys = plain.filter(k => !arcs.length || k[0] <= arcs[0].arc[0]);
          if (keys.length) { pos = evalPath(keys.map(k => [k[0], k[1]]), t); if (pos.y < .3) pos.y = .45; }
        }
        if (pos) { ball.position.copy(pos); ballGlow.position.copy(pos); }
        if (!sounded && kickT >= 0 && t >= kickT) { sounded = true; Snd.thud(); }
        if (!roared && t >= scoreAt && (SCORE.has(res) || Math.abs(yds) >= 25)) { roared = true; Snd.roar(res === 'touchdown' ? 1 : .7); }
        if (!whistled && t >= .97) { whistled = true; Snd.whistle(); }
        if (t >= 1) { anim = null; resolve(); }
      }
    };
  });
}

/* ── camera ────────────────────────────────────────────────────────── */
function aim(mode, extra) { ST.mode = mode; ST.camExtra = extra || null; }
let orbitA = 0;
function updateCamera(dt) {
  const d = dirOf(ST.poss), bx = ball.position.x, bz = ball.position.z;
  const narrow = innerWidth < 700;
  if (ST.mode === 'orbit') {
    orbitA += dt * .05;
    camGoal.pos.set(50 + Math.cos(orbitA) * 125, 46, Math.sin(orbitA) * 105); camGoal.look.set(50, 0, 0);
  } else if (ST.mode === 'broadcast') {
    camGoal.pos.set(bx - d * 4, narrow ? 34 : 24, -54); camGoal.look.set(bx + d * 6, 0, bz * .25);
  } else if (ST.mode === 'high') {
    // The whole formation, from behind the offense, in the open space left
    // of the data panel and above the caption.
    // Centered a few yards past the line, so the front sits above the
    // caption and the deep players near the top.
    const X = losLine.position.x + d * (narrow ? 10 : 1);
    const zOff = narrow ? 0 : 9 * d;
    camGoal.pos.set(X - d * 12, narrow ? 104 : 72, zOff); camGoal.look.set(X, 0, zOff);
  } else if (ST.mode === 'follow' && ST.camExtra) {
    const f = ST.camExtra.g.position;
    camGoal.pos.set(f.x - d * 16, 12, f.z - 12); camGoal.look.set(f.x + d * 8, 1, f.z);
  } else if (ST.mode === 'goal') {
    const gx = d > 0 ? 110 : -10;
    camGoal.pos.set(losLine.position.x - d * 34, 15, ball.position.z * .4 - 6); camGoal.look.set((losLine.position.x + gx) / 2, 3, 0);
  } else if (ST.mode === 'rules' && ST.camExtra) {
    camGoal.pos.copy(ST.camExtra.pos); camGoal.look.copy(ST.camExtra.look);
  }
  const k = 1 - Math.exp(-dt * (ST.mode === 'orbit' ? 1.2 : 2.4));
  cam.position.lerp(camGoal.pos, k); camLook.lerp(camGoal.look, k); cam.lookAt(camLook);
}
let last = performance.now();
function frame(now) {
  const dt = Math.min(.05, (now - last) / 1000); last = now;
  if (anim) anim.update(dt);
  if (ST.crowd && !REDUCED) { // a gentle wave of standing fans
    ST.crowd.phase += dt;
  }
  updateCamera(dt);
  R.render(S, cam);
  requestAnimationFrame(frame);
}

/* ── broadcast graphics ────────────────────────────────────────────── */
const fmtClock = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
const qName = q => q <= 4 ? `Q${q}` : 'OT';
const num = v => (Math.round(v * 2) / 2).toString();
const ORD = ['', '1st', '2nd', '3rd', '4th', '5th', '6th'];
function board(p, after = true) {
  const b = $('#board'); b.hidden = false;
  const H = D.teams.h, A = D.teams.a;
  const sh = after ? p.sh : (ST.lastScore ? ST.lastScore[0] : 0), sa = after ? p.sa : (ST.lastScore ? ST.lastScore[1] : 0);
  if (after) ST.lastScore = [p.sh, p.sa];
  const dd = p.dn ? `${ORD[p.dn]} & ${p.ytg >= 20 && p.fp + p.ytg >= 100 ? 'goal' : p.ytg}` : '';
  b.innerHTML = `<div class="tm ${p.pos === 'h' ? 'pos' : ''}" style="background:${H.colors[0]}"><span>${esc(H.abbr)}</span><b>${num(sh ?? 0)}</b></div>`
    + `<div class="tm ${p.pos === 'a' ? 'pos' : ''}" style="background:${A.colors[0]};color:${A.colors[1]}"><span>${esc(A.abbr)}</span><b>${num(sa ?? 0)}</b></div>`
    + `<div class="clock"><span>${qName(p.q)} ${fmtClock(p.t)}</span><small>${esc(dd)}${p.fp != null ? ` at ${p.fp > 50 ? 'opp ' + (100 - p.fp) : 'own ' + p.fp}` : ''}</small></div>`;
}
function onKeyContinue(fn) {
  const h = e => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); fn(); } };
  addEventListener('keydown', h); return () => removeEventListener('keydown', h);
}
function say({kick = '', title = '', body = '', go = 'Continue', auto = 0, meta = ''} = {}) {
  const cap = $('#cap');
  cap.hidden = false;
  cap.innerHTML = `${kick ? `<p class="kick">${esc(kick)}</p>` : ''}${title ? `<h2>${esc(title)}</h2>` : ''}${body ? body.split('\n').map(x => `<p>${esc(x)}</p>`).join('') : ''}`
    + `<div class="row">${auto ? '' : `<button class="btn primary" type="button" id="go">${esc(go)}</button>`}${meta ? `<span class="meta">${esc(meta)}</span>` : ''}</div>`;
  document.documentElement.style.setProperty('--caph', cap.offsetHeight + 12 + 'px');
  return new Promise(resolve => {
    let off = () => {};
    const done = () => { off(); clearTimeout(timer); resolve(); };
    const btn = $('#go');
    if (btn) { btn.onclick = done; btn.focus({preventScroll: true}); off = onKeyContinue(done); }
    const timer = auto ? setTimeout(done, ST.skip ? 0 : auto) : 0;
  });
}
function choose({title, body, options}) {
  $('#cap').hidden = true;
  const box = $('#choices'); box.hidden = false;
  box.innerHTML = `<h2>${esc(title)}</h2>${body ? `<p>${esc(body)}</p>` : ''}<div class="cards">${options.map((o, i) => `<button class="card" type="button" data-k="${esc(o.key)}" style="--c:${o.color || 'var(--ore)'}">${o.tag ? `<span class="tag">${esc(o.tag)}</span>` : ''}<h3>${esc(o.title)}</h3><p>${esc(o.body || '')}</p>${o.bar != null ? `<div class="bar"><i style="width:${Math.round(o.bar * 100)}%"></i></div>` : ''}${o.data ? `<div class="data">${esc(o.data)}</div>` : ''}</button>`).join('')}</div>`;
  Snd.sting('tense');
  box.querySelector('.card').focus({preventScroll: true});
  return new Promise(resolve => {
    box.querySelectorAll('.card').forEach(b => b.onclick = () => { box.hidden = true; Snd.thud(); resolve(b.dataset.k); });
  });
}

/* win chance line */
function panel(show = true) { $('#panel').hidden = !show; }
function pushWin(vals, mark) {
  if (mark) ST.marks.push({i: ST.wp.length, label: mark});
  ST.wp.push(...vals); drawWin();
}
function drawWin() {
  const svg = $('#wp'), W = svg.clientWidth || 300, H = svg.clientHeight || 120;
  const n = Math.max(ST.wp.length, 300), pad = 6;
  const x = i => pad + (W - 2 * pad) * i / (n - 1), y = v => pad + (H - 2 * pad) * (1 - v);
  const pts = ST.wp.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  const last = ST.wp[ST.wp.length - 1] ?? .5;
  svg.innerHTML = `<line x1="${pad}" x2="${W - pad}" y1="${y(.5)}" y2="${y(.5)}" stroke="rgba(243,239,230,.25)" stroke-dasharray="3 4"/>`
    + ST.marks.map(m => `<line x1="${x(m.i)}" x2="${x(m.i)}" y1="${pad}" y2="${H - pad}" stroke="#fee123" stroke-opacity=".55"/><text x="${x(m.i) + 3}" y="${pad + 11}" fill="#fee123" font-size="12" font-family="Barlow Condensed">${esc(m.label)}</text>`).join('')
    + `<polyline points="${pts}" fill="none" stroke="${D.teams.h.colors[0] === '#0f4d92' ? '#5b9cf0' : D.teams.h.colors[0]}" stroke-width="2.5" stroke-linejoin="round"/>`
    + (ST.wp.length ? `<circle cx="${x(ST.wp.length - 1)}" cy="${y(last)}" r="4" fill="#f3efe6"/>` : '');
  $('#wpNow').textContent = Math.round(last * 100) + '%';
}
function legend(rows, heading) {
  $('#panelMore').innerHTML = rows ? `<h4 style="margin-top:10px">${esc(heading || '')}</h4><ul class="legend">${rows.map(r => `<li><b>${esc(r[0])}</b><span>${esc(r[1])}</span><span>${esc(r[2] || '')}</span></li>`).join('')}</ul>` : '';
}

/* ── playing a stretch of the game ─────────────────────────────────── */
const isKey = p => SCORE.has(p.res) || TURN.has(p.res) || Math.abs(p.yds || 0) >= 20;
const involves = (p, name) => [...(p.pl || []), ...(p.df || [])].some(w => w[1] === name);
const OBJ = {normal: 'the normal game plan', sustain_possession: 'sustaining possession', protect_ball: 'protecting the ball', extend_lead: 'extending the lead',
  consume_clock: 'running out the clock', hurry_up: 'the hurry up', pursue_score: 'chasing the winning score', multi_score_comeback: 'a comeback of more than one score',
  territorial_control: 'field position', force_possession_change: 'forcing a turnover', contain_explosive: 'containing big plays', close_out: 'closing the game out', damage_limitation: 'limiting the damage'};
async function run(plays, wins, {follow = null, objectives = null, every = false, fastAll = false} = {}) {
  const notes = [];
  if (objectives) for (const side of ['h', 'a']) for (const [q, t, obj] of (objectives[side] || [])) notes.push({side, q, t, obj});
  notes.sort((a, b) => a.q - b.q || b.t - a.t);
  for (let i = 0; i < plays.length; i++) {
    const p = plays[i];
    if (wins && wins[i] != null) pushWin([wins[i]]);
    while (notes.length && (notes[0].q < p.q || (notes[0].q === p.q && notes[0].t >= p.t))) {
      const nt = notes.shift();
      if (ST.skip) continue;
      if (nt.q >= 3) {
        const team = D.teams[nt.side];
        board(p, false);
        await say({kick: `Sideline · ${qName(nt.q)} ${fmtClock(nt.t)}`, title: `${team.name} turns to ${OBJ[nt.obj] || nt.obj}`,
          body: `${team.coach}, ${team.name}'s head coach, reads the clock, the score and the possessions left, and changes the plan.`, auto: 2600});
      }
    }
    const mine = follow && involves(p, follow.name);
    const show = every || isKey(p) || mine;
    if (!show || ST.skip) { board(p); continue; }
    board(p, false);
    aim(mine ? 'follow' : (p.type === 'drop_kick' || p.type === 'place_kick') ? 'goal' : 'broadcast');
    const playPromise = stage(p, {fast: fastAll && !isKey(p)});
    if (mine) { const f = players.h.concat(players.a).find(x => x.name === follow.name); if (f) aim('follow', f); }
    say({kick: `${qName(p.q)} ${fmtClock(p.t)} · ${p.dn ? ORD[p.dn] + ' & ' + p.ytg : ''}`, title: p.hd || '', body: p.txt || '', auto: 1, meta: mine ? `Following ${follow.name}` : ''});
    await playPromise;
    board(p);
    if (!ST.skip) await say({kick: `${qName(p.q)} ${fmtClock(p.t)}`, title: p.hd || '', body: p.txt || '', auto: SCORE.has(p.res) ? 2600 : 1500, meta: mine ? `Following ${follow.name}` : ''});
  }
  ST.skip = false; $('#skip').hidden = true;
}

/* ── the film ──────────────────────────────────────────────────────── */
function rules(pos, look) { aim('rules', {pos: new THREE.Vector3(...pos), look: new THREE.Vector3(...look)}); }
function familyStats(plays, side) {
  const g = {run: [0, 0], kick_pass: [0, 0], lateral: [0, 0]};
  const RUN = new Set(['dive_option', 'power', 'sweep_option', 'counter', 'draw', 'speed_option', 'viper_jet']);
  for (const p of plays) {
    if (p.pos !== side || p.type === 'penalty') continue;
    const k = p.type === 'kick_pass' ? 'kick_pass' : (p.type === 'lateral_chain' || p.fam === 'lateral_spread') ? 'lateral' : RUN.has(p.fam) ? 'run' : null;
    if (k) { g[k][0]++; g[k][1] += p.yds || 0; }
  }
  return g;
}
async function prologue() {
  aim('orbit');
  await say({kick: '1906', title: 'The game that kept its old shape',
    body: 'The year American football made the forward pass legal, a handful of women\'s colleges refused to follow. They kept the game their founders knew: the ball moved forward by foot, sideways by hand, never thrown.\nThey called it Viperball, after the one player who could go anywhere on the field.'});
  await say({kick: 'In our world', title: 'It began with a question',
    body: 'Outside the story, the sport started in 2026 with a question on a message board: what if the 1894 Yale team came back to life and played a modern game, under rules closer to its own?\nThe answer became a rulebook, a 205 team league, and a simulation that plays every snap.'});
  rules([30, 14, -34], [50, 0, 0]);
  await say({kick: 'The rules', title: 'Six downs to gain twenty yards',
    body: 'A team has six plays to move the ball twenty yards. The blue line is the line of scrimmage; the yellow one, the line to gain.'});
  losLine.position.x = 30; fdLine.position.x = 50; fdLine.visible = true;
  rules([112, 16, -26], [110, 6, 0]);
  await say({kick: 'The rules', title: 'Nine points, five, three',
    body: 'Carry or kick the ball into the end zone and it is a touchdown, worth nine. Drop the ball and kick it through the uprights on the bounce, in open play, and it is a snap kick, worth five. A field goal off a tee is worth three.\nKick or drive: nearly every possession that crosses midfield turns on that question.'});
  rules([60, 30, -52], [72, 0, 0]);
  await say({kick: 'The rules', title: 'No forward pass. Thirteen a side.',
    body: 'The ball goes forward only by foot: a kick pass, caught on the fly. Behind the line it moves by hand, in lateral chains. Version three of the rulebook put thirteen players on each side, adding a center called the Concierge, a deep defender called the Wide Monitor who starts fifteen yards back, a Rover, and a flex spot for an Upback or a Split End.'});
}
async function actOne() {
  const H = D.teams.h, A = D.teams.a;
  Snd.sting('open');
  rules([50, 40, -96], [50, 0, 0]);
  await say({kick: 'Act one', title: 'Championship night',
    body: `${H.name} ${H.mascot} against ${A.name} ${A.mascot}, for the national title, at a neutral field on a ${String(D.weather || 'clear').toLowerCase()} night.\n${H.name} is coached by ${H.coach}. ${A.name} by ${A.coach}. Both run a ${H.offense.replace(/_/g, ' ')} offense and the ${H.defense} defense, which makes it a game of small edges.`});
  panel(true); legend(null);
  $('#skip').hidden = false; $('#skip').onclick = () => { ST.skip = true; };
  await say({kick: 'How to watch', title: 'The line on the right is the game',
    body: 'It is Yale\'s chance to win before every snap, from the same model the head coaches use: score, field position and the possessions left. Big plays are shown; the rest go by on the scoreboard. Skip ahead whenever you like.', go: 'Kick off'});
  await run(D.prologue.plays, D.prologue.win);
  const last = D.prologue.plays[D.prologue.plays.length - 1];
  aim('broadcast');
  await say({kick: 'Third quarter', title: `${num(last.sh)} to ${num(last.sa)}`,
    body: `It is still anybody's game. Yale has the ball.`});
}
async function chooseD1() {
  const d1 = D.d1, p = d1.play, H = D.teams.h, A = D.teams.a;
  const {s} = place(p, d1.lineup);
  board({...p, sh: ST.lastScore ? ST.lastScore[0] : 0, sa: ST.lastScore ? ST.lastScore[1] : 0}, false);
  aim('high');
  const defRows = (d1.lineup.def || []).map(([tag, name, role]) => {
    const note = role === 'Wide Monitor' ? `${d1.lineup.wm ?? 15} yards deep` : role === 'Rover' ? `${d1.lineup.rv ?? '?'} yards off the ball` : role;
    return [tag, name, note];
  });
  legend(defRows, `${A.name} on defense`);
  const narrow = innerWidth < 760;
  if (narrow) panel(false); // on a phone the names are on the field
  const defSide = 'a';
  // Linemen stand shoulder to shoulder, so they carry only their tag on the
  // field; every full name is in the panel.
  for (const pl of players[defSide]) if (pl.tag) { setLabel(pl, pl.role === 'DL' ? pl.tag : `${pl.tag} ${pl.name.split(' ').slice(-1)[0]}`, A.colors[1]); }
  const sp = p.spread || {};
  await say({kick: `${qName(p.q)} ${fmtClock(p.t)} · ${ORD[p.dn]} & ${p.ytg} at own ${p.fp}`, title: 'Examine the defense',
    body: `This is ${A.name}'s defense as the engine set it for this snap: a ${p.align || 'balanced'} front, ${sp.box ?? '?'} in the box, ${sp.left ?? '?'} to the left and ${sp.right ?? '?'} to the right. The Wide Monitor sits ${d1.lineup.wm ?? 15} yards deep; the Rover ${d1.lineup.rv ?? '?'} yards off the ball, where ${A.name}'s coordinator put her against Yale's ${d1.lineup.pers || 'personnel'}.\nEvery defender is named in the panel.`, go: 'Call the play'});
  const fs = familyStats(D.prologue.plays, 'h');
  const avg = k => fs[k][0] ? `${fs[k][0]} tonight, ${(fs[k][1] / fs[k][0]).toFixed(1)} yards each` : 'not tried yet tonight';
  const oc = (D.d1.coordinator || '').replace(/_/g, ' ');
  const k = await choose({title: 'Call the play', body: `${ORD[p.dn]} and ${p.ytg} at Yale's own ${p.fp}. ${sp.box ?? '?'} defenders in the box.`,
    options: [
      {key: 'power', title: 'Power run', body: 'Downhill behind the Concierge and the Upback, straight at the box.', data: `Runs: ${avg('run')}`, color: '#5b9cf0'},
      {key: 'kick_pass', title: 'Kick pass', body: 'The Zeroback kicks it over the front to a receiver in space.', data: `Kick passes: ${avg('kick_pass')}`, color: '#5b9cf0'},
      {key: 'lateral', title: 'Lateral chain', body: 'Hands to the edge, then again, and again, toward the short side.', data: `Laterals: ${avg('lateral')}`, color: '#5b9cf0'},
      {key: 'coordinator', title: 'Trust the coordinator', body: `Yale's offensive coordinator has a call ready, a ${oc || 'run'}. Leave it with her staff.`, data: 'What the coaches called', color: '#fee123', tag: 'The real call'},
    ]});
  ST.d1 = k;
  panel(true);
  const b = D.branches[k];
  ST.marks.push({i: ST.wp.length, label: 'your call'});
  legend(null);
  aim('broadcast');
  const first = b.plays[0];
  if (b.win && b.win.length) pushWin([b.win[0]]);
  const pr = stage(first, {lineup: d1.lineup});
  say({kick: 'The snap', title: first.hd || '', body: first.txt || '', auto: 1});
  await pr; board(first);
  await say({kick: k === 'coordinator' ? 'The call that was made' : 'Your call', title: first.hd || 'The play', body: `${first.txt || ''}\nThe engine plays the rest of the game from here. Nothing after this point is written in advance.`});
  return k;
}
async function actTwo(k) {
  const b = D.branches[k];
  const opts = D.follow.map((f, i) => ({key: String(i), title: f.name, body: `${f.tag || ''} · ${f.position} · ${D.teams[f.side].name}. ${f.why[0].toUpperCase() + f.why.slice(1)}.`,
    color: f.side === 'h' ? '#5b9cf0' : '#fee123'}));
  const pick = await choose({title: 'Follow a player', body: 'The camera will stay with her whenever she touches the play. Nothing else changes.', options: opts});
  ST.follow = D.follow[+pick];
  $('#skip').hidden = false;
  await say({kick: 'Act two', title: 'The long middle', body: `${ST.follow.name}, ${ST.follow.position.toLowerCase()} for ${D.teams[ST.follow.side].name}. Watch the head coaches too: when one changes the plan, the sideline note says so.`, go: 'Play on'});
  await run(b.plays.slice(1), b.win.slice(1), {follow: ST.follow, objectives: b.objectives});
}
async function chooseD3(k) {
  const b = D.branches[k], d3 = b.d3, p = d3.play, H = D.teams.h;
  const before = b.plays[b.plays.length - 1] || p;
  const lead = (before.sh ?? 0) - (before.sa ?? 0);
  place(p, d3.lineup); board({...p, sh: before.sh, sa: before.sa}, false);
  aim(p.fp >= 60 ? 'goal' : 'broadcast');
  Snd.sting('tense');
  const sit = `${qName(p.q)} ${fmtClock(p.t)}. ${ORD[p.dn]} and ${p.ytg} at ${p.fp > 50 ? `${D.teams.a.name}'s ${100 - p.fp}` : `Yale's own ${p.fp}`}. Yale ${lead > 0 ? 'leads by' : lead < 0 ? 'trails by' : 'is tied'}${lead ? ' ' + num(Math.abs(lead)) : ''}.`;
  await say({kick: 'Act three', title: 'The call', body: `${sit}\n${H.coach} has the headset. This is the head coach's decision, and now it is yours.`, go: 'See the options'});
  const LBL = {go: 'Go for it', drop_kick: 'Snap kick', place_kick: 'Field goal', punt: 'Punt'};
  const PTS = {drop_kick: 5, place_kick: 3, go: null, punt: null};
  const WHAT = {go: d3.kind === 'early_kick' ? 'Keep driving for the nine point touchdown.' : 'Run a play for the line to gain. Fail and the other team takes over here.',
    drop_kick: 'Drop it on the bounce and kick it through: five points.', place_kick: 'Off the tee: three points.', punt: 'Give the ball back deep in their end.'};
  const options = Object.keys(b.endings).map(o => {
    const w = d3.win ? d3.win[o] : null, pts = PTS[o];
    const after = pts ? lead + pts : lead;
    return {key: o, title: LBL[o] || o, body: WHAT[o] || '', color: o === d3.choice ? '#fee123' : '#5b9cf0', tag: o === d3.choice ? `${H.coach.split(' ').slice(-1)[0]}'s call` : '',
      bar: w != null ? w : null,
      data: w != null ? `Coach's model: ${Math.round(w * 100)}% to win` : pts ? `If it goes in: Yale ${after > 0 ? 'up' : after < 0 ? 'down' : 'level'}${after ? ' ' + num(Math.abs(after)) : ''}` : 'Points now: none'};
  });
  const body = d3.kind === 'sixth_down'
    ? 'The bars are the head coach\'s own estimates of Yale\'s chance to win after each option, from the game management model: points needed, possessions left, and where the other team would start after a score.'
    : 'A kick on this down is not the last chance; a miss keeps the ball. The question is points now against a touchdown later, with the clock running and the other team due a possession.';
  const o = await choose({title: 'Make the call', body, options});
  ST.d3 = o;
  return o;
}
async function ending(k, o) {
  const b = D.branches[k], e = b.endings[o];
  ST.marks.push({i: ST.wp.length, label: 'the call'});
  $('#skip').hidden = false;
  const lastTwo = p => p.q >= 4 && p.t <= 150;
  const plays = e.plays, wins = e.win;
  // The decision snap and the final minutes play in full.
  await run(plays.slice(0, 1), wins.slice(0, 1), {every: true});
  const rest = plays.slice(1), rw = wins.slice(1);
  const cut = rest.findIndex(lastTwo);
  if (cut > 0) await run(rest.slice(0, cut), rw.slice(0, cut), {follow: ST.follow});
  await run(cut >= 0 ? rest.slice(cut) : rest, cut >= 0 ? rw.slice(cut) : rw, {every: true, fastAll: true, follow: ST.follow});
}
async function finale(k, o) {
  const b = D.branches[k], e = b.endings[o], H = D.teams.h, A = D.teams.a;
  const [fh, fa] = e.final, won = fh > fa;
  pushWin([won ? 1 : fh === fa ? .5 : 0]);
  aim('orbit'); Snd.sting(won ? 'win' : 'lose'); if (won) Snd.roar(1);
  board({...b.d3.play, q: 4, t: 0, dn: 0, fp: null, sh: fh, sa: fa});
  const real = D.actual.final;
  const same = k === 'coordinator' && o === b.d3.choice;
  await say({kick: 'Final', title: `${won ? H.name : A.name} ${num(Math.max(fh, fa))}, ${won ? A.name : H.name} ${num(Math.min(fh, fa))}`,
    body: same ? `This is the game as the coaches called it. ${H.name} lost it by one point, on a field goal with a second left. The ninth point never came.`
      : `${won ? 'Yale are national champions.' : 'Yale fall short.'} In the game the coaches actually called, ${A.name} won ${num(real[1])} to ${num(real[0])}, on a field goal with one second left.`});
  const worlds = [];
  for (const [key, br] of Object.entries(D.branches)) for (const [opt, en] of Object.entries(br.endings)) worlds.push([key, opt, en.final]);
  const L1 = {power: 'Power run', kick_pass: 'Kick pass', lateral: 'Lateral chain', coordinator: 'Coordinator\'s call'};
  const L3 = {go: 'go for it', drop_kick: 'snap kick', place_kick: 'field goal', punt: 'punt'};
  legend(worlds.map(([a, bb, f]) => [f[0] > f[1] ? 'Yale' : 'Ore.', `${L1[a]}, then ${L3[bb]}`, `${num(f[0])}–${num(f[1])}${a === k && bb === o ? ' · yours' : ''}`]), 'Every game the engine played');
  const wonCount = worlds.filter(w => w[2][0] > w[2][1]).length;
  await say({kick: 'The other games', title: `Yale won ${wonCount} of ${worlds.length}`,
    body: `The panel lists every version of this night the engine played: each third quarter call, then each option at the late decision. The same players, the same coaches, the same seed. One or two choices apart, the title went both ways.`});
  const f = ST.follow, line = f && f.lines[k];
  if (line) {
    const bits = [];
    if (line.kick_passes_thrown) bits.push(`${line.kick_passes_completed || 0} of ${line.kick_passes_thrown} kick passes for ${line.kick_pass_passing_yards || 0} yards`);
    if (line.rushing_yards) bits.push(`${line.rushing_yards} rushing yards`);
    if (line.kick_pass_receiving_yards) bits.push(`${line.kick_pass_receiving_yards} receiving yards`);
    if (line.tds) bits.push(`${line.tds} touchdown${line.tds > 1 ? 's' : ''}`);
    if (line.kick_att) bits.push(`${line.kick_made || 0} of ${line.kick_att} kicks`);
    if (line.tackles) bits.push(`${line.tackles} tackles`);
    if (line.sacks) bits.push(`${line.sacks} sacks`);
    await say({kick: 'The player you followed', title: f.name, body: `${f.position}, ${D.teams[f.side].name}. ${bits.length ? bits.join(', ') : 'A quiet night on the stat sheet'} in the game that followed your third quarter call.`});
  }
}
async function epilogue() {
  rules([50, 70, -120], [50, 0, 0]);
  legend(null);
  await say({kick: 'How this was made', title: 'Nothing here was scripted but the questions',
    body: 'Every snap came from the Viperball simulation engine, playing a stored roster of real ratings with each school\'s real coaching staff. At each of your choices the same game was replayed with one decision changed, and the engine played on.\nThe players on the field are placed from the engine\'s own record of each snap: the formation, the defensive front and box count, the Wide Monitor\'s and Rover\'s depth, who carried the ball and who made the tackle, and where across the field the ball went.'});
  await say({kick: 'How this was made', title: 'The coaches think',
    body: 'The head coaches you watched change their plans are the game management model: a live objective each snap, timeouts weighed against keeping them, and late downs valued by the chance to win. Coordinators keep their own play calling; the strength coach runs the line rotations.\nThe sport has been rebuilt many times: the snap kick, the discount, the six down rule, thirteen a side. It will change again.'});
  await say({kick: 'The Ninth Point', title: 'Play it again', body: 'Make different calls and the engine plays a different night.', go: 'Watch again'});
  location.reload();
}

async function film() {
  $('#title').hidden = true;
  Snd.init(); Snd.sting('open');
  await prologue();
  await actOne();
  const k = await chooseD1();
  await actTwo(k);
  const o = await chooseD3(k);
  await ending(k, o);
  await finale(k, o);
  await epilogue();
}

/* ── boot ──────────────────────────────────────────────────────────── */
async function load() {
  const btn = $('#begin');
  try {
    const res = await fetch('story.json');
    const reader = res.body && res.body.getReader ? res.body.getReader() : null;
    let text = '';
    if (reader) {
      const dec = new TextDecoder(); let got = 0;
      for (;;) { const {done, value} = await reader.read(); if (done) break; got += value.length; text += dec.decode(value, {stream: true}); btn.textContent = `Loading the game · ${Math.round(got / 1024)} KB`; }
    } else text = await res.text();
    D = JSON.parse(text);
  } catch (e) { btn.textContent = 'Could not load the game data'; return; }
  buildField(); buildPosts(); buildStands(); buildPlayers();
  const kick = D.prologue.plays[0];
  place(kick, null);
  btn.disabled = false; btn.textContent = 'Begin';
  btn.onclick = () => film();
  $('#sound').onclick = () => { const on = Snd.toggle(); $('#sound').textContent = on ? 'Sound on' : 'Sound off'; $('#sound').setAttribute('aria-pressed', on); };
}
requestAnimationFrame(frame);
load();
}
