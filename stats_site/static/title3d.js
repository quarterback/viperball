// Title screen scene: a night game in a small stadium, built in code from
// boxes and low polygon shapes, drawn at a low resolution and scaled up with
// hard pixel edges so it sits with the pixel art on the rest of the site.
// Loaded only while the title screen shows. home.html keeps a still CSS
// scene underneath for reduced motion and browsers without WebGL.
import * as THREE from 'three';

const LOW_W = 320;                 // render width in pixels before scaling up
const FIELD_L = 120, FIELD_W = 53; // the field, end zones included, in yards
const PLAY_SECONDS = 7;            // one snap, kick and catch, then reset

export function start(host, opts = {}) {
  const home = new THREE.Color(opts.home || '#ff7a2e');
  const away = new THREE.Color(opts.away || '#e9ebef');

  const canvas = document.createElement('canvas');
  canvas.className = 'ts-3d';
  canvas.setAttribute('aria-hidden', 'true');
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'low-power' });
  } catch (e) {
    return null;                   // no WebGL: the CSS scene stays
  }
  renderer.setPixelRatio(1);
  host.prepend(canvas);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#070912');
  scene.fog = new THREE.Fog('#070912', 90, 210);

  const camera = new THREE.PerspectiveCamera(42, 16 / 9, 1, 400);

  // Light: moonlit fill plus warm stadium lights from the four towers
  scene.add(new THREE.HemisphereLight('#8fa0c8', '#16301b', 1.4));
  const key = new THREE.DirectionalLight('#fff3d6', 3.0);
  key.position.set(-40, 80, 30);
  scene.add(key);

  const flat = (c) => new THREE.MeshLambertMaterial({ color: c, flatShading: true });
  const box = (w, h, d, mat) => new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);

  // Field: mowed stripes every 10 yards, orange end zones, white lines
  const grassA = flat('#2f6b33'), grassB = flat('#367a3a');
  for (let i = 0; i < 10; i++) {
    const s = box(10, 0.2, FIELD_W, i % 2 ? grassA : grassB);
    s.position.set(-50 + 5 + i * 10, 0, 0);
    scene.add(s);
  }
  const zoneMat = flat('#c74400');
  for (const x of [-55, 55]) {
    const z = box(10, 0.2, FIELD_W, zoneMat);
    z.position.set(x, 0, 0);
    scene.add(z);
  }
  const lineMat = new THREE.MeshBasicMaterial({ color: '#e9ebef' });
  for (let x = -50; x <= 50; x += 10) {
    const l = box(0.5, 0.25, FIELD_W, lineMat);
    l.position.set(x, 0.05, 0);
    scene.add(l);
  }
  for (const z of [-FIELD_W / 2, FIELD_W / 2]) {
    const l = box(FIELD_L, 0.25, 0.6, lineMat);
    l.position.set(0, 0.05, z);
    scene.add(l);
  }
  const apron = box(FIELD_L + 24, 0.1, FIELD_W + 24, flat('#1d3b22'));
  apron.position.y = -0.1;
  scene.add(apron);

  // Stands: stepped tiers on all four sides, the crowd as colored blocks
  const standMat = flat('#2a2f38');
  const crowdColors = ['#c74400', '#e9ebef', '#3b4a6b', '#8a6a00', '#6b2b2b', '#1d5fd1', '#7fd48a'];
  const crowdGeo = new THREE.BoxGeometry(1.4, 1.6, 1.4);
  const crowdMat = new THREE.MeshLambertMaterial({ flatShading: true });
  const seats = [];
  const tier = (cx, cz, len, along, out) => {
    for (let r = 0; r < 6; r++) {
      const step = box(along === 'x' ? len : 3, 2 + r * 2.2, along === 'x' ? 3 : len, standMat);
      const off = r * 3;
      step.position.set(cx + (along === 'z' ? out * off : 0), 1 + r * 1.1, cz + (along === 'x' ? out * off : 0));
      scene.add(step);
      for (let i = -len / 2 + 2; i < len / 2 - 1; i += 2.2) {
        if (Math.random() < 0.18) continue;
        const p = new THREE.Vector3(
          along === 'x' ? cx + i : cx + out * off,
          2.2 + r * 2.2 + 0.8,
          along === 'x' ? cz + out * off : cz + i);
        seats.push(p);
      }
    }
  };
  tier(0, -FIELD_W / 2 - 16, FIELD_L + 20, 'x', -1);
  tier(0, FIELD_W / 2 + 16, FIELD_L + 20, 'x', 1);
  tier(-FIELD_L / 2 - 16, 0, FIELD_W + 20, 'z', -1);
  tier(FIELD_L / 2 + 16, 0, FIELD_W + 20, 'z', 1);
  const crowd = new THREE.InstancedMesh(crowdGeo, crowdMat, seats.length);
  const m = new THREE.Matrix4(), col = new THREE.Color();
  seats.forEach((p, i) => {
    m.makeTranslation(p.x, p.y, p.z);
    crowd.setMatrixAt(i, m);
    crowd.setColorAt(i, col.set(crowdColors[(i * 7 + (i >> 3)) % crowdColors.length]));
  });
  scene.add(crowd);

  // Light towers in the corners, with glowing banks of lamps
  const poleMat = flat('#4b515c');
  const lampMat = new THREE.MeshBasicMaterial({ color: '#fff7d6' });
  const lamps = [];
  for (const [x, z] of [[-75, -48], [75, -48], [-75, 48], [75, 48]]) {
    const pole = box(1.6, 46, 1.6, poleMat);
    pole.position.set(x, 23, z);
    scene.add(pole);
    const bank = box(8, 4, 1.2, lampMat);
    bank.position.set(x, 47, z);
    bank.lookAt(0, 0, 0);
    scene.add(bank);
    lamps.push(bank);
  }

  // Players: a block body, round head and legs, in team colors
  const skin = ['#8d5524', '#c68642', '#e0ac69', '#f1c27d', '#5a3825'];
  const makePlayer = (color, i) => {
    const g = new THREE.Group();
    const body = box(1.6, 2.4, 1.1, flat(color));
    body.position.y = 2.6;
    const head = new THREE.Mesh(new THREE.IcosahedronGeometry(0.75, 0), flat(skin[i % skin.length]));
    head.position.y = 4.4;
    const legL = box(0.6, 1.6, 0.6, flat('#1b1d22'));
    const legR = legL.clone();
    legL.position.set(0, 0.8, -0.35);
    legR.position.set(0, 0.8, 0.35);
    g.add(body, head, legL, legR);
    g.userData.legs = [legL, legR];
    g.scale.setScalar(1.7);
    scene.add(g);
    return g;
  };
  // Offense moving toward +x, defense facing it. Spots in yards from the ball.
  const offenseSpots = [[0, 0], [-1, -6], [-1, 6], [-1, -12], [-1, 12], [-7, 0], [-4, -16], [-4, 18]];
  const defenseSpots = [[2, -4], [2, 4], [2, 12], [6, -10], [6, 0], [6, 10], [14, -14], [16, 6]];
  const offense = offenseSpots.map((s, i) => makePlayer(home, i));
  const defense = defenseSpots.map((s, i) => makePlayer(away, i + 3));
  const ball = new THREE.Mesh(new THREE.OctahedronGeometry(0.7, 0), flat('#8a4a1f'));
  ball.scale.set(1.4, 0.9, 0.9);
  scene.add(ball);

  // One play: the kicker (offense[5]) gets the snap and kicks to a runner
  // breaking deep on the wide side (offense[7]); everyone flows to the ball.
  const LOS = -20;
  const catchAt = new THREE.Vector3(LOS + 34, 0, 14);
  const lerp = THREE.MathUtils.lerp;
  const ease = (t) => t * t * (3 - 2 * t);
  function pose(t) {
    const snap = Math.min(Math.max((t - 0.8) / 0.4, 0), 1);
    const kick = Math.min(Math.max((t - 1.6) / 2.2, 0), 1);
    const run = Math.min(Math.max((t - 1.0) / 3.0, 0), 1);
    offense.forEach((p, i) => {
      const [dx, dz] = offenseSpots[i];
      let x = LOS + dx, z = dz;
      if (i === 7) { x = lerp(x, catchAt.x, ease(run)); z = lerp(z, catchAt.z, ease(run)); }
      else if (i !== 5) { x += run * 6; }
      p.position.set(x, 0, z);
      p.rotation.y = 0;
      stride(p, i !== 5 ? run : 0, t);
    });
    defense.forEach((p, i) => {
      const [dx, dz] = defenseSpots[i];
      const x0 = LOS + dx, z0 = dz;
      const k = ease(run) * (i > 5 ? 0.8 : 0.5);
      p.position.set(lerp(x0, catchAt.x + 3, k), 0, lerp(z0, catchAt.z, k));
      p.lookAt(catchAt.x, 0, catchAt.z);
      p.rotation.y += Math.PI / 2;
      stride(p, run, t);
    });
    const kicker = offense[5].position;
    if (kick <= 0) {
      const from = new THREE.Vector3(LOS, 1.5, 0);
      ball.position.lerpVectors(from, new THREE.Vector3(kicker.x + 0.8, 1.5, kicker.z), snap);
    } else {
      ball.position.set(lerp(kicker.x, catchAt.x, kick), 1.5 + Math.sin(Math.PI * kick) * 22, lerp(kicker.z, catchAt.z, kick));
      if (kick >= 1) ball.position.copy(offense[7].position).setY(3);
    }
    ball.rotation.z = t * 6;
  }
  function stride(p, moving, t) {
    const a = moving > 0 && moving < 1 ? Math.sin(t * 14) * 0.6 : 0;
    p.userData.legs[0].rotation.z = a;
    p.userData.legs[1].rotation.z = -a;
  }

  const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function resize() {
    const w = host.clientWidth || window.innerWidth, h = host.clientHeight || window.innerHeight;
    const lowH = Math.max(120, Math.round(LOW_W * h / w));
    renderer.setSize(LOW_W, lowH, false);   // CSS stretches it to the screen
    camera.aspect = LOW_W / lowH;
    camera.updateProjectionMatrix();
  }
  resize();
  window.addEventListener('resize', resize);

  const t0 = performance.now();
  let last = t0;
  function frame(now) {
    const dt = Math.min(Math.max((now - last) / 1000, 0), 0.1);
    last = now;
    const secs = (now - t0) / 1000;
    const ang = 0.6 + secs * 0.05;          // slow circle around the field
    camera.position.set(Math.cos(ang) * 105, 52, Math.sin(ang) * 105);
    camera.lookAt(0, -6, 0);
    pose(secs % PLAY_SECONDS);
    lamps.forEach((l, i) => { l.visible = !(Math.sin(secs * 3 + i * 2.1) > 0.995); });
    renderer.render(scene, camera);
    return dt;
  }

  if (reduce) {
    pose(4.2);
    frame(t0 + 6000);
  } else {
    renderer.setAnimationLoop(frame);
  }
  window.vbTitle3d = renderer;               // for smoke checks

  return function stop() {
    renderer.setAnimationLoop(null);
    window.removeEventListener('resize', resize);
    scene.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      if (o.material) o.material.dispose();
    });
    renderer.dispose();
    canvas.remove();
  };
}
