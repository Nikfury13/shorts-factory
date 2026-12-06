// Escalation mode for /zach-d-films.
//
// One hero object on a flat, saturated stage, pushed through a ladder of ever more extreme conditions,
// with big on-screen numbers and a scale twist at the end. Everything is driven by a spec (src/spec.js,
// written by plan.py from spec.json + the voiceover's word timings), so a new short needs no new 3D code.
//
// Shot kinds:  hero | micro | cutaway | fuse | zoomout | tunnel | earthcut   (see SKILL.md for every field;
//              tunnel and earthcut live in journey.js)
import * as THREE from 'three';
import { materials } from './materials.js';
import { glowSprite } from './props.js';
import { rng } from './textures.js';
import { lerp, smooth, easeOut, easeInOut, range, clamp, cam, place, shake } from './anim.js';
import { journeyBuilders } from './journey.js';

const EASE = { smooth, easeOut, easeInOut, linear: x => clamp(x) };
const BENCH_Y = 0.62; // height of the bench top above the floor
const HOT = new THREE.Color(0xff8a1f);
const HOT_EMISSIVE = new THREE.Color(0xff6a10);
const arr = (a, b, k) => a.map((x, i) => lerp(x, b[i], k));

// ---------- stage ----------
// The regular studio stage with the sky flattened to one colour, so the hero pops and captions sit on plain background.
function flatStage(makeStage, bg = '#14a3ea', opts = {}) {
  const scene = makeStage({ shadowSize: opts.shadowSize ?? 3 });
  const u = scene.userData.sky.material.uniforms;
  for (const k of ['top', 'mid', 'horizon', 'floorC']) u[k].value.set(bg);
  return scene;
}
function hideGround(scene) {
  scene.traverse(o => { if (o.isMesh && o.geometry && o.geometry.type === 'PlaneGeometry') o.visible = false; });
}

function bench() {
  const M = materials();
  const g = new THREE.Group();
  const top = new THREE.Mesh(new THREE.BoxGeometry(1.7, 0.1, 0.62), M.wood);
  top.position.y = BENCH_Y - 0.05;
  g.add(top);
  for (const [x, z, s] of [[-0.7, -0.2, 0.05], [0.7, -0.2, -0.05], [-0.7, 0.2, 0.05], [0.7, 0.2, -0.05]]) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.1, BENCH_Y - 0.1, 0.1), M.woodDark);
    leg.position.set(x, (BENCH_Y - 0.1) / 2, z);
    leg.rotation.z = s;
    g.add(leg);
  }
  g.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  return g;
}

// ---------- hero objects ----------
// Each hero is a THREE.Group with its origin at the bottom centre, plus:
//   .height              total height
//   .set(state)          { fill 0..1, glow 0..1, swell 0..1, shell 0|1 (opaque steel), shake 0..1 }
//   .tick(t, state)      time-based motion (bubbles, tremble)
function makeBottle(opts = {}) {
  const M = materials();
  const H = opts.height ?? 0.72, R = opts.radius ?? 0.135;
  const baseH = 0.05, capH = 0.1, bodyH = H - baseH - capH;
  const group = new THREE.Group();

  const base = new THREE.Mesh(new THREE.CylinderGeometry(R * 1.0, R * 1.02, baseH, 48), M.steelBright);
  base.position.y = baseH / 2; group.add(base);

  const body = new THREE.Group(); body.position.y = baseH; group.add(body); // scaled for the swell
  const glassMat = new THREE.MeshPhysicalMaterial({
    color: 0xcfeaff, transparent: true, opacity: 0.26, roughness: 0.04, metalness: 0,
    clearcoat: 1, clearcoatRoughness: 0.05, side: THREE.DoubleSide, depthWrite: false,
  });
  const glass = new THREE.Mesh(new THREE.CylinderGeometry(R, R, bodyH, 48, 1, true), glassMat);
  glass.position.y = bodyH / 2; glass.renderOrder = 3; body.add(glass);
  const steel = new THREE.Mesh(new THREE.CylinderGeometry(R, R, bodyH, 48), M.steelBright);
  steel.position.y = bodyH / 2; steel.visible = false; body.add(steel);

  const liquidMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(opts.liquid ?? '#6cc4ff'), transparent: true, opacity: 0.58, roughness: 0.15, depthWrite: false,
  });
  const liquidGeo = new THREE.CylinderGeometry(R * 0.94, R * 0.94, 1, 48); liquidGeo.translate(0, 0.5, 0);
  const liquid = new THREE.Mesh(liquidGeo, liquidMat);
  liquid.renderOrder = 2; body.add(liquid);
  const liquidBase = liquidMat.color.clone();

  const bubbleMat = new THREE.MeshStandardMaterial({ color: 0xffffff, transparent: true, opacity: 0.55, roughness: 0.1, depthWrite: false });
  const bubbleGeo = new THREE.SphereGeometry(1, 12, 8);
  const bubbles = [];
  for (let i = 0; i < 12; i++) {
    const b = new THREE.Mesh(bubbleGeo, bubbleMat);
    b.scale.setScalar(0.008 + (i % 4) * 0.004); b.renderOrder = 2.5;
    bubbles.push(b); body.add(b);
  }

  const capMat = new THREE.MeshStandardMaterial({ color: 0x151517, roughness: 0.45, metalness: 0.2 });
  const cap = new THREE.Mesh(new THREE.CylinderGeometry(R * 0.96, R * 1.0, capH, 40), capMat);
  cap.position.y = baseH + bodyH + capH / 2; group.add(cap);
  const tab = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.05, 0.03), capMat);
  tab.position.set(R * 1.0, baseH + bodyH + capH * 0.7, 0); group.add(tab);

  group.traverse(o => { if (o.isMesh && o !== glass && o !== liquid && !bubbles.includes(o)) { o.castShadow = true; o.receiveShadow = true; } });
  glass.castShadow = false; liquid.castShadow = false;

  group.height = H;
  group.set = (s = {}) => {
    const fill = clamp(s.fill ?? 0.6), glow = clamp(s.glow ?? 0), sw = s.swell ?? 0, shell = (s.shell ?? 0) > 0.5;
    body.scale.set(1 + sw * 0.28, 1 + sw * 0.05, 1 + sw * 0.28);
    glass.visible = !shell; steel.visible = shell;
    liquid.visible = !shell && fill > 0.004;
    liquid.scale.y = Math.max(fill, 0.001) * bodyH * 0.985;
    liquidMat.color.copy(liquidBase).lerp(HOT, glow);
    liquidMat.emissive.copy(HOT_EMISSIVE).multiplyScalar(glow);
    liquidMat.emissiveIntensity = 1 + glow * 1.6;
    liquidMat.opacity = lerp(0.58, 0.93, glow);
    group.userData.fillH = Math.max(fill, 0.001) * bodyH * 0.985;
    group.userData.boil = 0.5 + glow * 2.5 + (s.boil ?? 0);
    group.userData.hidden = shell || fill <= 0.004;
  };
  group.tick = (t, s = {}) => {
    const fh = group.userData.fillH ?? 0, boil = group.userData.boil ?? 0.5, hide = group.userData.hidden;
    bubbles.forEach((b, i) => {
      b.visible = !hide;
      if (hide) return;
      const sp = (0.12 + (i % 3) * 0.07) * boil;
      b.position.set(Math.sin(i * 2.1 + t * 1.3) * R * 0.55, ((i * 0.137 + t * sp) % 1) * fh, Math.cos(i * 1.7 + t * 1.1) * R * 0.55);
    });
    const tr = (s.shake ?? 0) * 0.006;
    group.position.x = Math.sin(t * 61) * tr; group.position.z = Math.cos(t * 53) * tr;
  };
  return group;
}

function makeSolid(kind, opts = {}) {
  const R = opts.radius ?? 0.3;
  const geo = kind === 'ball' ? new THREE.SphereGeometry(R, 48, 32) : new THREE.BoxGeometry(R * 1.8, R * 1.8, R * 1.8, 1, 1, 1);
  const baseColor = new THREE.Color(opts.color ?? '#e9eef5');
  const mat = new THREE.MeshStandardMaterial({ color: baseColor.clone(), roughness: 0.35, metalness: opts.metal ?? 0.2 });
  const mesh = new THREE.Mesh(geo, mat); mesh.castShadow = true; mesh.receiveShadow = true;
  const half = kind === 'ball' ? R : R * 0.9;
  mesh.position.y = half;
  const group = new THREE.Group(); group.add(mesh);
  group.height = half * 2;
  group.set = (s = {}) => {
    const glow = clamp(s.glow ?? 0), sw = s.swell ?? 0;
    mesh.scale.setScalar(1 + sw * 0.8);
    mesh.position.y = half * (1 + sw * 0.8);
    mat.color.copy(baseColor).lerp(HOT, glow);
    mat.emissive.copy(HOT_EMISSIVE).multiplyScalar(glow);
    mat.emissiveIntensity = 1 + glow * 1.6;
  };
  group.tick = (t, s = {}) => {
    const tr = (s.shake ?? 0) * 0.006;
    group.position.x = Math.sin(t * 61) * tr; group.position.z = Math.cos(t * 53) * tr;
  };
  return group;
}


// Paper plane: a classic dart folded from flat triangles (two wings plus a hanging keel), nose along +x.
//   set state: glow 0..1 (heats up orange), burn 0..1 (chars and shrinks), pitch/roll/yaw in degrees, shake
const PAPER = new THREE.Color('#f8fafc'), PAPER_SHADE = new THREE.Color('#d5dde8'), CHAR = new THREE.Color('#2a1d17');
function makePlane(opts = {}) {
  const S = opts.size ?? 1;
  const L = 0.62 * S, W = 0.5 * S, D = 0.13 * S, H = 0.3 * S;
  const group = new THREE.Group();
  const pivot = new THREE.Group(); pivot.rotation.order = 'YZX'; group.add(pivot);
  const nose = [L / 2, 0, 0], tail = [-L / 2, 0, 0], keelTip = [-L / 2, -D, 0];
  const tipL = [-L / 2, 0.045 * S, -W / 2], tipR = [-L / 2, 0.045 * S, W / 2];
  const mesh = (tris, color) => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(tris.flat(2), 3));
    g.computeVertexNormals();
    const m = new THREE.MeshStandardMaterial({ color: color.clone(), roughness: 0.85, metalness: 0, side: THREE.DoubleSide, flatShading: true });
    const o = new THREE.Mesh(g, m); o.castShadow = true; o.receiveShadow = true;
    o.material.shadowSide = THREE.DoubleSide;
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(g, 1), new THREE.LineBasicMaterial({ color: 0x8fa1b8 }));
    o.add(edges);
    pivot.add(o);
    return { o, m, edges };
  };
  const wings = mesh([[nose, tipL, tail], [nose, tail, tipR]], PAPER);
  const keel = mesh([[nose, tail, keelTip]], PAPER_SHADE);
  pivot.position.y = H / 2;
  const halo = glowSprite(0xff9a40, 1.1 * S); halo.position.y = H / 2; halo.material.opacity = 0; halo.visible = false;
  group.add(halo);

  group.height = H;
  group.set = (s = {}) => {
    const glow = clamp(s.glow ?? 0), burn = clamp(s.burn ?? 0);
    for (const [part, base] of [[wings, PAPER], [keel, PAPER_SHADE]]) {
      part.m.color.copy(base).lerp(HOT, glow).lerp(CHAR, burn);
      part.m.emissive.copy(HOT_EMISSIVE).multiplyScalar(glow * (1 - 0.5 * burn));
      part.m.emissiveIntensity = 1 + glow * 1.6;
      part.edges.material.color.set(burn > 0.3 ? 0x1b1410 : 0x8fa1b8);
    }
    pivot.scale.setScalar(1 - 0.55 * burn);
    halo.visible = glow > 0.02;
    halo.material.opacity = glow * (0.75 - 0.4 * burn);
    group.userData.att = { pitch: s.pitch ?? 6, roll: s.roll ?? 0, yaw: s.yaw ?? -32 };
  };
  group.tick = (t, s = {}) => {
    const a = group.userData.att || { pitch: 6, roll: 0, yaw: -32 }, d = Math.PI / 180;
    pivot.rotation.set((a.roll + Math.sin(t * 1.3) * 2.5) * d, (a.yaw + Math.sin(t * 0.5) * 6) * d, (a.pitch + Math.sin(t * 1.7) * 1.5) * d);
    pivot.position.y = H / 2 + Math.sin(t * 2.1) * 0.012;
    const tr = (s.shake ?? 0) * 0.006;
    group.position.x = Math.sin(t * 61) * tr; group.position.z = Math.cos(t * 53) * tr;
  };
  return group;
}

function makeHero(h = {}) {
  const kind = h.kind || 'bottle';
  const g = kind === 'bottle' ? makeBottle(h) : kind === 'plane' ? makePlane(h) : makeSolid(kind === 'ball' ? 'ball' : 'block', h);
  g.set({});
  return g;
}

const lerpState = (a = {}, b = {}, k) => {
  const out = {};
  for (const key of new Set([...Object.keys(a), ...Object.keys(b)])) out[key] = lerp(a[key] ?? b[key] ?? 0, b[key] ?? a[key] ?? 0, k);
  return out;
};

// camera = { pos:[x,y,z], look:[x,y,z], fov } from -> to, plus an optional orbit (degrees) around the look point
function cameraAt(c, spec, def, u, t) {
  const from = { ...def.from, ...(spec.cam?.from || {}) }, to = { ...def.to, ...(spec.cam?.to || spec.cam?.from || {}) };
  const pos = arr(from.pos, to.pos, u), look = arr(from.look, to.look, u);
  c.fov = lerp(from.fov ?? 30, to.fov ?? from.fov ?? 30, u);
  if (spec.orbit) {
    const a = lerp(spec.orbit.from ?? 0, spec.orbit.to ?? 0, u) * Math.PI / 180;
    const dx = pos[0] - look[0], dz = pos[2] - look[2];
    pos[0] = look[0] + dx * Math.cos(a) + dz * Math.sin(a);
    pos[2] = look[2] - dx * Math.sin(a) + dz * Math.cos(a);
  }
  if (spec.handheld !== false) { const s = shake(t, spec.shake ? 1 + spec.shake * 4 : 0.6, 3); pos[0] += s[0]; pos[1] += s[1]; }
  place(c, pos, look);
  return { pos, look };
}

// ---------- shot: hero ----------
function heroShot(spec, SPEC, dur) {
  return ({ makeStage }) => {
    const scene = flatStage(makeStage, spec.bg || SPEC.bg);
    if (spec.ground === false) hideGround(scene); // no floor shadow under a flying hero
    const onBench = spec.bench !== false;
    const hero = makeHero({ ...SPEC.hero, ...(spec.hero || {}) });
    const base = onBench ? BENCH_Y : 0.3;
    hero.position.y = base;
    scene.add(hero);
    if (onBench) scene.add(bench());
    const mid = base + hero.height * 0.5;
    const glowL = new THREE.PointLight(0xff9a40, 0, 4); glowL.position.set(0, mid, 0.5); scene.add(glowL);
    const c = cam(30);
    const def = {
      from: { pos: [0, mid + 0.12, 3.9], look: [0, mid, 0], fov: 30 },
      to: { pos: [0, mid + 0.05, 3.2], look: [0, mid, 0], fov: 30 },
    };
    const ease = EASE[spec.ease] || smooth;
    return {
      scene, camera: c,
      update(t) {
        const u = clamp(t / dur), k = ease(u);
        const st = lerpState(spec.from, spec.to || spec.from, k);
        st.shake = st.shake ?? spec.shake ?? 0;
        hero.set(st); hero.tick(t, st);
        const pulse = spec.pulse ? 1 + Math.sin(t * 14) * 0.012 * spec.pulse : 1;
        hero.scale.setScalar(pulse);
        glowL.intensity = (st.glow || 0) * 2.2;
        cameraAt(c, spec, def, easeInOut(u), t);
        return { bloom: 0.35 + (st.glow || 0) * 0.7, exposure: 1 };
      },
    };
  };
}

// ---------- shot: micro (molecules, camera flying through) ----------
function microShot(spec, SPEC, dur) {
  return ({ makeStage }) => {
    const scene = flatStage(makeStage, spec.bg || SPEC.bg);
    hideGround(scene);
    const r = rng(spec.seed ?? 7);
    const mats = {
      o: new THREE.MeshStandardMaterial({ color: 0xd7263d, roughness: 0.3, metalness: 0.05 }),
      h: new THREE.MeshStandardMaterial({ color: 0xf4f6f8, roughness: 0.3, metalness: 0.05 }),
    };
    const gO = new THREE.SphereGeometry(0.075, 24, 16), gH = new THREE.SphereGeometry(0.045, 20, 12);
    const N = spec.count ?? 55, speed = spec.speed ?? 1, mols = [];
    for (let i = 0; i < N; i++) {
      const m = new THREE.Group();
      const o = new THREE.Mesh(gO, mats.o); m.add(o);
      for (const s of [-1, 1]) { const h = new THREE.Mesh(gH, mats.h); h.position.set(s * 0.085, -0.06, 0); m.add(h); }
      const base = [(r() - 0.5) * 1.8, (r() - 0.5) * 3.0, -r() * 2.6 + 0.3];
      const ph = [r() * 6.28, r() * 6.28, r() * 6.28], fq = [0.8 + r(), 0.8 + r(), 0.8 + r()];
      scene.add(m); mols.push({ m, base, ph, fq, spin: [r() - 0.5, r() - 0.5, r() - 0.5] });
    }
    const c = cam(40);
    const def = { from: { pos: [0, 0, 2.3], look: [0, 0, -1], fov: 40 }, to: { pos: [0, 0, 1.0], look: [0, 0, -1], fov: 40 } };
    return {
      scene, camera: c,
      update(t) {
        const u = clamp(t / dur), ts = t * (1 + speed);
        for (const q of mols) {
          const a = 0.05 + 0.05 * speed;
          q.m.position.set(q.base[0] + Math.sin(ts * q.fq[0] + q.ph[0]) * a, q.base[1] + Math.sin(ts * q.fq[1] + q.ph[1]) * a, q.base[2] + Math.sin(ts * q.fq[2] + q.ph[2]) * a);
          q.m.rotation.set(ts * q.spin[0], ts * q.spin[1], ts * q.spin[2]);
        }
        cameraAt(c, { ...spec, handheld: false }, def, easeInOut(u), t);
        return { dof: { focus: 1.4, aperture: 0.004, maxblur: 0.012 }, bloom: 0.2 };
      },
    };
  };
}

// ---------- shot: cutaway (a disc with concentric layers) ----------
function cutawayShot(spec, SPEC, dur) {
  return ({ makeStage }) => {
    const scene = flatStage(makeStage, spec.bg || SPEC.bg);
    hideGround(scene);
    const R = 0.41 * (spec.size ?? 1);
    const rings = (spec.rings || [{ r: 1, color: '#8e3b12' }, { r: 0.72, color: '#e8741c' }, { r: 0.45, color: '#ffc02e' }, { r: 0.22, color: '#fff3a0' }]).slice().sort((a, b) => b.r - a.r);
    const g = new THREE.Group(); scene.add(g);
    rings.forEach((ring, i) => {
      const outline = new THREE.Mesh(new THREE.CircleGeometry(ring.r * R + 0.012, 96), new THREE.MeshBasicMaterial({ color: 0x1b1208, toneMapped: false }));
      outline.position.z = i * 0.01; g.add(outline);
      const disc = new THREE.Mesh(new THREE.CircleGeometry(ring.r * R, 96), new THREE.MeshBasicMaterial({ color: new THREE.Color(ring.color), toneMapped: false }));
      disc.position.z = i * 0.01 + 0.005; g.add(disc);
    });
    const halo = glowSprite(0xffd060, R * 2.6); halo.position.z = -0.05; g.add(halo);
    g.position.y = spec.y ?? 0.1;
    const c = cam(30);
    const def = { from: { pos: [0, 0.1, 3.4], look: [0, 0.1, 0], fov: 30 }, to: { pos: [0, 0.1, 3.0], look: [0, 0.1, 0], fov: 30 } };
    return {
      scene, camera: c,
      update(t) {
        const u = clamp(t / dur), pop = easeOut(range(t, 0, 0.35));
        g.scale.setScalar(0.6 + 0.4 * pop + Math.sin(t * 3) * 0.008);
        g.rotation.z = t * 0.05;
        halo.material.opacity = 0.5 + Math.sin(t * 4) * 0.15;
        cameraAt(c, { ...spec, handheld: false }, def, easeInOut(u), t);
        return { bloom: 0.5 };
      },
    };
  };
}

// ---------- shot: fuse (small particles drawn together into bigger, hotter ones) ----------
function fuseShot(spec, SPEC, dur) {
  return ({ makeStage }) => {
    const scene = flatStage(makeStage, spec.bg || SPEC.bg);
    hideGround(scene);
    const r = rng(spec.seed ?? 11);
    const N = spec.count ?? 18, K = 3;
    const orange = new THREE.Color(0xff8a2a), yellow = new THREE.Color(0xffe85a);
    const targets = [[-0.2, 0.55, 0], [0.22, -0.1, 0.1], [-0.12, -0.7, 0]].slice(0, K).map(p => new THREE.Vector3(...p));
    const small = [], big = [];
    for (let i = 0; i < N; i++) {
      const m = new THREE.Mesh(new THREE.SphereGeometry(0.05, 20, 14), new THREE.MeshBasicMaterial({ color: orange.clone(), toneMapped: false }));
      const from = new THREE.Vector3((r() - 0.5) * 1.5, (r() - 0.5) * 2.4, (r() - 0.5) * 0.8);
      small.push({ m, from, k: i % K, delay: (i % 6) * 0.05 }); scene.add(m);
    }
    for (let k = 0; k < K; k++) {
      const m = new THREE.Mesh(new THREE.SphereGeometry(0.12, 28, 20), new THREE.MeshBasicMaterial({ color: yellow.clone(), toneMapped: false }));
      m.position.copy(targets[k]); const halo = glowSprite(0xffe070, 0.7); halo.position.copy(targets[k]);
      scene.add(m, halo); big.push({ m, halo });
    }
    const c = cam(34);
    const def = { from: { pos: [0, 0, 3.3], look: [0, 0, 0], fov: 34 }, to: { pos: [0, 0, 3.0], look: [0, 0, 0], fov: 34 } };
    return {
      scene, camera: c,
      update(t) {
        const u = clamp(t / dur), arrive = [0, 0, 0];
        for (const p of small) {
          const k = easeInOut(range(u, 0.1 + p.delay, 0.75));
          p.m.position.lerpVectors(p.from, targets[p.k], k);
          p.m.scale.setScalar(1 - 0.6 * k);
          p.m.material.color.copy(orange).lerp(yellow, k);
          arrive[p.k] += k / (N / K);
        }
        big.forEach((b, i) => { const a = clamp(arrive[i]); b.m.scale.setScalar(0.5 + a * 1.4); b.halo.scale.setScalar(0.4 + a * 1.1); });
        cameraAt(c, { ...spec, handheld: false }, def, easeInOut(u), t);
        return { bloom: 0.8 };
      },
    };
  };
}

// ---------- shot: zoomout (the scale twist: pull back from the hero past ever bigger reference bodies) ----------
let _earth;
function earthTexture() {
  if (_earth) return _earth;
  const c = document.createElement('canvas'); c.width = 512; c.height = 256;
  const x = c.getContext('2d'), r = rng(5);
  x.fillStyle = '#1f62c4'; x.fillRect(0, 0, 512, 256);
  for (let i = 0; i < 26; i++) { x.fillStyle = r() > 0.2 ? '#3a9a4c' : '#d9c58a'; x.beginPath(); x.ellipse(r() * 512, 30 + r() * 196, 14 + r() * 38, 8 + r() * 22, r() * 3, 0, 6.3); x.fill(); }
  for (let i = 0; i < 30; i++) { x.fillStyle = 'rgba(255,255,255,.55)'; x.beginPath(); x.ellipse(r() * 512, r() * 256, 18 + r() * 40, 4 + r() * 8, r() * 3, 0, 6.3); x.fill(); }
  _earth = new THREE.CanvasTexture(c); _earth.colorSpace = THREE.SRGBColorSpace;
  return _earth;
}
function zoomoutShot(spec, SPEC, dur) {
  return ({ makeStage }) => {
    const scene = flatStage(makeStage, spec.bg || SPEC.bg);
    hideGround(scene);
    const hero = makeHero({ ...SPEC.hero, ...(spec.hero || {}) });
    hero.set(spec.heroState || { fill: 1, glow: 1 });
    hero.position.y = -hero.height / 2;
    scene.add(hero);
    const refs = spec.refs || [
      { kind: 'earth', radius: 1.6, pos: [-2.4, 0.4, -3.5], spin: 0.15 },
      { kind: 'sphere', color: '#ffd23f', radius: 3.4, pos: [4.2, 1.8, -11], spin: 0 },
    ];
    const bodies = refs.map(rf => {
      const mat = rf.kind === 'earth'
        ? new THREE.MeshStandardMaterial({ map: earthTexture(), roughness: 0.8 })
        : new THREE.MeshStandardMaterial({ color: new THREE.Color(rf.color || '#ffd23f'), roughness: 0.6, emissive: new THREE.Color(rf.color || '#ffd23f'), emissiveIntensity: rf.emit ?? 0.35 });
      const m = new THREE.Mesh(new THREE.SphereGeometry(rf.radius, 64, 40), mat);
      m.position.set(...rf.pos); scene.add(m);
      if (rf.atmo) { // thin glowing atmosphere shell: { atmo: '#6cc4ff', atmoThickness: 0.035 }
        const shell = new THREE.Mesh(new THREE.SphereGeometry(rf.radius * (1 + (rf.atmoThickness ?? 0.035)), 64, 40),
          new THREE.MeshBasicMaterial({ color: new THREE.Color(rf.atmo), transparent: true, opacity: 0.5, side: THREE.BackSide, depthWrite: false, toneMapped: false }));
        shell.position.copy(m.position); scene.add(shell);
      }
      return { m, spin: rf.spin ?? 0 };
    });
    const c = cam(30);
    const def = { from: { pos: [0, 0.05, 2.4], look: [0, 0, 0], fov: 30 }, to: { pos: [0, 0.7, 10], look: [0, 0, -2], fov: 30 } };
    return {
      scene, camera: c,
      update(t) {
        const u = clamp(t / dur);
        hero.tick(t, { shake: 0.4 });
        for (const b of bodies) b.m.rotation.y = t * b.spin;
        cameraAt(c, { ...spec, handheld: false }, def, easeInOut(u), t);
        return { bloom: 0.6 };
      },
    };
  };
}

const BUILDERS = { hero: heroShot, micro: microShot, cutaway: cutawayShot, fuse: fuseShot, zoomout: zoomoutShot, ...journeyBuilders({ flatStage, hideGround }) };

// Turns the spec (shots with start/end already filled in by plan.py) into the exports main.js expects.
export function compile(SPEC) {
  const SHOTS = SPEC.shots.map(s => {
    const make = BUILDERS[s.kind || 'hero'];
    if (!make) throw new Error(`Unknown shot kind "${s.kind}". Use one of: ${Object.keys(BUILDERS).join(', ')}`);
    const dur = Math.max(0.3, s.end - s.start);
    return { start: s.start, end: s.end, build: ctx => make(s, SPEC, dur)(ctx) };
  });
  const STATS = [];
  for (const s of SPEC.shots) {
    for (const st of [].concat(s.stat || [])) {
      const a = s.start + (st.delay ?? 0.15);
      STATS.push({ ...st, s: a, e: st.hold ? a + st.hold : s.end - 0.05 });
    }
  }
  return { SHOTS, CAPTIONS: SPEC.captions || [], DURATION: SPEC.duration, FADES: SPEC.fades || [], STATS };
}
