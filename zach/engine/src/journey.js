// Journey shots for /zach-d-films: "travel through a thing" stories (fall through the Earth, dive into a volcano...).
//
// Two extra shot kinds, registered in escalation.js:
//   tunnel   the hero falls down a long bore; rock walls rush past and change layer (crust, mantle, outer core, inner core)
//   earthcut a cross-section of a planet with a straight tunnel, the hero inside it, gravity arrows, a path trace, stars
//
// Everything is driven by spec.json fields (see README.md in zach/). No existing shot kind is touched.
import * as THREE from 'three';
import { glowSprite } from './props.js';
import { glowTexture, rng } from './textures.js';
import { lerp, clamp, smooth, range, easeInOut, place, shake, cam } from './anim.js';

// number or { from, to } -> value at u (0..1)
const ft = (o, def, u) => (o == null ? def : typeof o === 'number' ? o : lerp(o.from ?? def, o.to ?? o.from ?? def, u));
const arr3 = (a, b, k) => a.map((x, i) => lerp(x, b[i], k));

// ---------- the hero ball (steel, heats up orange) ----------
const HOT = new THREE.Color(0xff8a1f), HOT_E = new THREE.Color(0xff6a10);
function makeBall(SPEC, spec, R) {
  const h = { ...(SPEC.hero || {}), ...(spec.hero || {}) };
  const base = new THREE.Color(h.color ?? '#9aa3ad');
  const mat = new THREE.MeshStandardMaterial({ color: base.clone(), roughness: 0.28, metalness: h.metal ?? 0.8 });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(R, 64, 40), mat);
  const halo = glowSprite(0xff8a2a, R * 3.6);
  halo.material.opacity = 0; halo.visible = false;
  const g = new THREE.Group();
  g.add(mesh, halo);
  g.R = R;
  g.mesh = mesh;
  g.setHeat = k => {
    k = clamp(k);
    mat.color.copy(base).lerp(HOT, k * 0.8);
    mat.emissive.copy(HOT_E).multiplyScalar(k);
    mat.emissiveIntensity = 0.2 + k * 1.6;
    halo.visible = k > 0.02;
    halo.material.opacity = k * 0.5;
  };
  g.setHeat(0);
  return g;
}

// ---------- periodic noise textures for the tunnel walls (cheap to sample, tile in both directions) ----------
function periodicField(N, base, oct, seed) {
  const r = rng(seed), out = new Float32Array(N * N);
  let amp = 0.5, tot = 0;
  for (let o = 0; o < oct; o++) {
    const P = base << o, lat = new Float32Array(P * P);
    for (let i = 0; i < lat.length; i++) lat[i] = r();
    for (let y = 0; y < N; y++) {
      const fy = (y / N) * P, iy = Math.floor(fy), ty = smooth(fy - iy), y0 = (iy % P) * P, y1 = ((iy + 1) % P) * P;
      for (let x = 0; x < N; x++) {
        const fx = (x / N) * P, ix = Math.floor(fx), tx = smooth(fx - ix), x0 = ix % P, x1 = (ix + 1) % P;
        const a = lat[y0 + x0], b = lat[y0 + x1], c = lat[y1 + x0], d = lat[y1 + x1];
        out[y * N + x] += amp * lerp(lerp(a, b, tx), lerp(c, d, tx), ty);
      }
    }
    tot += amp; amp *= 0.5;
  }
  for (let i = 0; i < out.length; i++) out[i] /= tot;
  return out;
}
const mixc = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const hex3 = h => [(h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255];
const ss = (a, b, x) => smooth((x - a) / (b - a));

let _rock;
function rockTextures() {
  if (_rock) return _rock;
  const N = 512, mk = fill => {
    const A = periodicField(N, 4, 5, 11), B = periodicField(N, 6, 5, 23), C = periodicField(N, 12, 3, 37);
    const data = new Uint8Array(N * N * 4);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const i = y * N + x, [c, e] = fill(A[i], B[i], C[i], y / N, x / N);
      data[i * 4] = clamp(c[0]) * 255; data[i * 4 + 1] = clamp(c[1]) * 255; data[i * 4 + 2] = clamp(c[2]) * 255; data[i * 4 + 3] = clamp(e) * 255;
    }
    const t = new THREE.DataTexture(data, N, N, THREE.RGBAFormat);
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter;
    t.generateMipmaps = true; t.anisotropy = 8; t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true;
    return t;
  };
  _rock = [
    // 0 crust: grey-brown strata with dark cracks, no emission
    mk((a, b, c, v) => {
      const band = 0.5 + 0.5 * Math.sin(v * Math.PI * 2 * 6 + a * 6);
      let col = mixc(hex3(0x3a322c), hex3(0x9a8873), a).map(q => q * (0.7 + 0.3 * band) * (0.85 + 0.3 * c));
      const crack = ss(0.86, 0.97, 1 - Math.abs(2 * b - 1));
      col = col.map(q => q * (1 - 0.65 * crack));
      return [col, 0];
    }),
    // 1 mantle: dark red rock cut by glowing lava veins
    mk((a, b, c) => {
      let col = mixc(hex3(0x2b0c07), hex3(0x86300f), a).map(q => q * (0.8 + 0.4 * c));
      const vein = Math.pow(1 - Math.abs(2 * b - 1), 9);
      col = [col[0] + 1.0 * vein, col[1] + 0.5 * vein, col[2] + 0.12 * vein];
      return [col, clamp(vein * 1.1 + 0.1)];
    }),
    // 2 outer core: flowing molten metal
    mk((a, b) => {
      const t = ss(0.3, 0.8, a + 0.3 * (b - 0.5));
      let col = mixc(hex3(0xb8330a), hex3(0xff8a1a), t);
      col = mixc(col, hex3(0xffe066), ss(0.55, 0.95, t * (0.6 + b * 0.6)));
      return [col, 1];
    }),
    // 3 inner core: pale white-gold
    mk((a, b) => [mixc(hex3(0xffe39a), hex3(0xfffbe6), ss(0.3, 0.8, a * 0.7 + b * 0.3)), 1]),
  ];
  return _rock;
}

const TUNNEL_VS = `varying vec3 vW; void main(){ vec4 w = modelMatrix*vec4(position,1.); vW = w.xyz; gl_Position = projectionMatrix*viewMatrix*w; }`;
const TUNNEL_FS = `
  uniform sampler2D t0, t1, t2, t3;
  uniform float uScroll, uLayer, uHeat, uBallZ;
  uniform vec3 uFar;
  varying vec3 vW;
  void main(){
    float a = atan(vW.y, vW.x) / 6.2831853;
    vec2 uv = vec2(a * 2.0, (vW.z - uScroll) * 0.3);
    vec4 s0 = texture2D(t0, uv), s1 = texture2D(t1, uv), s2 = texture2D(t2, uv), s3 = texture2D(t3, uv);
    vec4 w = clamp(1.0 - abs(uLayer - vec4(0.,1.,2.,3.)), 0.0, 1.0);
    vec4 s = s0*w.x + s1*w.y + s2*w.z + s3*w.w;
    float ek = dot(w, vec4(0.0, 1.9, 1.0, 0.75));
    float d = vW.z - uBallZ;
    float ball = exp(-d*d / 5.0);
    vec3 lightCol = mix(vec3(1.0, 0.93, 0.82), vec3(1.0, 0.55, 0.2), uHeat);
    vec3 col = s.rgb * (0.16 + 2.4 * ball) * lightCol + s.rgb * s.a * ek;
    float f = smoothstep(5.0, 36.0, -vW.z);
    col = mix(col, uFar, f);
    // gentle darkening under captions and the stat so text stays readable
    float fy = gl_FragCoord.y / 1920.0;
    col *= mix(0.62, 1.0, smoothstep(0.05, 0.32, fy)) * mix(0.55, 1.0, smoothstep(0.97, 0.7, fy));
    col *= mix(1.0, 0.72, w.z + w.w);
    gl_FragColor = vec4(col, 1.0);
  }`;

const FAR = [[0.04, 0.032, 0.028], [0.45, 0.1, 0.025], [0.85, 0.34, 0.05], [0.6, 0.45, 0.22]];

export function journeyBuilders({ flatStage, hideGround }) {
  // ---------- tunnel ----------
  // fields: layer {from,to} 0 crust, 1 mantle, 2 outer core, 3 inner core (fractions blend); speed {from,to} (units/s);
  //         heat {from,to} 0..1; fov {from,to}; roll {from,to} degrees; shake 0..1; embers: false to switch the sparks off
  function tunnelShot(spec, SPEC, dur) {
    return ({ makeStage }) => {
      const scene = flatStage(makeStage, '#000000');
      hideGround(scene);
      const TR = 1.0, LEN = 70, BALL_Z = -3.0;
      const tex = rockTextures();
      const U = {
        t0: { value: tex[0] }, t1: { value: tex[1] }, t2: { value: tex[2] }, t3: { value: tex[3] },
        uScroll: { value: 0 }, uLayer: { value: 0 }, uHeat: { value: 0 }, uBallZ: { value: BALL_Z }, uFar: { value: new THREE.Color() },
      };
      const geo = new THREE.CylinderGeometry(TR, TR, LEN, 96, 1, true);
      geo.rotateX(Math.PI / 2);
      const wall = new THREE.Mesh(geo, new THREE.ShaderMaterial({ uniforms: U, vertexShader: TUNNEL_VS, fragmentShader: TUNNEL_FS, side: THREE.BackSide, toneMapped: false }));
      wall.position.z = -LEN / 2 + 1; wall.frustumCulled = false;
      scene.add(wall);

      const ball = makeBall(SPEC, spec, 0.34);
      ball.position.set(0, 0, BALL_Z);
      scene.add(ball);
      const light = new THREE.PointLight(0xffb070, 0, 6); light.position.set(0, 0, BALL_Z + 0.9); scene.add(light);

      // embers / dust rushing toward the camera
      const r = rng(spec.seed ?? 5), NE = spec.embers === false ? 0 : 150;
      const eb = Array.from({ length: NE }, () => ({ a: r() * 6.283, rad: 0.12 + r() * 0.72, z: r() * 34, sz: 0.6 + r() }));
      const pos = new Float32Array(NE * 3), col = new Float32Array(NE * 3);
      const pg = new THREE.BufferGeometry();
      pg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); pg.setAttribute('color', new THREE.BufferAttribute(col, 3));
      const pm = new THREE.PointsMaterial({ size: 0.07, map: glowTexture(), vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, toneMapped: false });
      const pts = new THREE.Points(pg, pm); pts.frustumCulled = false; scene.add(pts);

      const c = cam(50);
      const sp = spec.speed || { from: 8, to: 14 };
      const v0 = sp.from ?? 8, v1 = sp.to ?? v0;
      return {
        scene, camera: c,
        update(t) {
          const u = clamp(t / dur);
          const layer = ft(spec.layer, 0, u), heat = ft(spec.heat, 0, u);
          const scroll = v0 * t + 0.5 * (v1 - v0) * t * t / dur;
          const w = [0, 1, 2, 3].map(i => clamp(1 - Math.abs(layer - i)));
          const far = U.uFar.value.setRGB(0, 0, 0);
          w.forEach((wi, i) => { far.r += FAR[i][0] * wi; far.g += FAR[i][1] * wi; far.b += FAR[i][2] * wi; });
          const sky = scene.userData.sky.material.uniforms;
          for (const k of ['top', 'mid', 'horizon', 'floorC']) sky[k].value.copy(far);
          U.uScroll.value = scroll; U.uLayer.value = layer; U.uHeat.value = heat;
          ball.setHeat(heat);
          light.intensity = 0.6 + heat * 3;
          light.color.setRGB(1, 0.8 - 0.25 * heat, 0.6 - 0.35 * heat);
          const shk = spec.shake ?? 0.3, sh = shake(t, 1 + shk * 6, 2);
          ball.position.set(Math.sin(t * 2.3) * 0.05 * (0.4 + shk) + sh[0] * 3, Math.cos(t * 1.9) * 0.04 * (0.4 + shk) + sh[1] * 3, BALL_Z);
          ball.mesh.rotation.x = t * 3.2;
          for (let i = 0; i < NE; i++) {
            const e = eb[i], z = -(((e.z + scroll * 0.9) % 34) + 0.6);
            pos[i * 3] = Math.cos(e.a) * e.rad; pos[i * 3 + 1] = Math.sin(e.a) * e.rad; pos[i * 3 + 2] = z;
            const fade = smooth(range(-z, 0.6, 3)) * (1 - smooth(range(-z, 18, 32)));
            const cc = layer < 0.5 ? [0.45, 0.4, 0.36] : layer < 1.5 ? [1.0, 0.45, 0.1] : [1.0, 0.85, 0.4];
            const k = fade * 0.9 * e.sz;
            col[i * 3] = cc[0] * k; col[i * 3 + 1] = cc[1] * k; col[i * 3 + 2] = cc[2] * k;
          }
          pg.attributes.position.needsUpdate = true; pg.attributes.color.needsUpdate = true;
          c.fov = ft(spec.fov, 50, u);
          place(c, [sh[0] * 2, sh[1] * 2, 0], [0, 0, -1], ft(spec.roll, 0, u) * Math.PI / 180);
          return { bloom: 0.2 + heat * 0.2, exposure: 0.9 };
        },
      };
    };
  }

  // ---------- earthcut ----------
  const DISC_VS = `varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`;
  const DISC_FS = `
    varying vec2 vP; uniform float uTime, uW;
    float hs(vec2 p){ p = fract(p*vec2(0.1031,0.1030)); p += dot(p, p.yx+33.33); return fract((p.x+p.y)*p.x); }
    float nz(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
      return mix(mix(hs(i),hs(i+vec2(1,0)),f.x), mix(hs(i+vec2(0,1)),hs(i+vec2(1,1)),f.x), f.y); }
    float fb(vec2 p){ float a=.5, s=0.; for(int i=0;i<6;i++){ s+=a*nz(p); p=p*2.03+vec2(7.1,3.7); a*=.5; } return s; }
    void main(){
      vec2 p = vP; float r = length(p);
      if (r > 1.0) discard;
      const float RS=0.972, RC=0.925, RM=0.546, RO=0.19;
      float n2 = fb(p*13.+3.), n3 = fb(p*40.+9.);
      vec3 c;
      if (r > RS) {
        float land = smoothstep(0.52, 0.56, fb(p*7.+vec2(2.)));
        c = mix(vec3(0.05,0.28,0.70), vec3(0.18,0.55,0.25), land) * (0.85+0.3*n3);
        c = mix(c, vec3(1.), smoothstep(0.58, 0.7, fb(p*9.+vec2(11.)))*0.6);
      } else if (r > RC) {
        c = mix(vec3(0.28,0.24,0.21), vec3(0.58,0.52,0.46), n2) * (0.8+0.4*n3);
      } else if (r > RM) {
        float t = (RC-r)/(RC-RM);
        c = mix(vec3(0.36,0.09,0.04), vec3(0.95,0.34,0.07), pow(t,1.3)) * (0.7+0.6*n2) * (0.85+0.3*n3);
        float vein = pow(1.-abs(2.*fb(p*9.+vec2(4.,1.))-1.), 6.);
        c += vec3(1.0,0.55,0.15)*vein*(0.35+0.9*t);
      } else if (r > RO) {
        float f = fb(p*10. + vec2(uTime*0.15, -uTime*0.1));
        c = mix(vec3(0.85,0.35,0.04), vec3(1.0,0.7,0.16), smoothstep(0.3,0.8,f)) * 0.95;
        c += vec3(1.0,0.85,0.4)*pow(f,4.)*0.25;
      } else {
        c = mix(vec3(0.95,0.78,0.38), vec3(1.0,0.9,0.62), n2) * 1.0;
      }
      float lw = 0.0045, line = 0.;
      line += 1.-smoothstep(0., lw, abs(r-RS));
      line += 1.-smoothstep(0., lw, abs(r-RC));
      line += 1.-smoothstep(0., lw, abs(r-RM));
      line += 1.-smoothstep(0., lw, abs(r-RO));
      line += 1.-smoothstep(0., lw*1.6, abs(r-0.997));
      c = mix(c, vec3(0.07,0.05,0.04), clamp(line,0.,1.)*0.9);
      float aw = abs(p.x);
      if (aw < uW) {
        float sh = 1. - 0.6*pow(aw/uW, 2.);
        c = (c*0.16 + vec3(0.01,0.012,0.02)) * sh;
      }
      float rim = 1. - smoothstep(0., 0.006, abs(aw-uW));
      c = mix(c, vec3(0.92,0.95,1.0), rim*0.8);
      gl_FragColor = vec4(c, 1.0);
    }`;

  const EASES = {
    linear: x => x, in: x => x * x, out: x => 1 - (1 - x) * (1 - x), inOut: smooth,
    quarter: x => 1 - Math.cos(x * Math.PI / 2), quarterOut: x => Math.sin(x * Math.PI / 2),
  };

  function makeArrow(color = 0xffd23f) {
    const mat = new THREE.MeshBasicMaterial({ color, transparent: true, toneMapped: false, depthWrite: false });
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 1, 12), mat); shaft.geometry.translate(0, 0.5, 0);
    const head = new THREE.Mesh(new THREE.ConeGeometry(1, 1, 16), mat); head.geometry.translate(0, 0.5, 0);
    const g = new THREE.Group(); g.add(shaft, head);
    g.renderOrder = 6;
    // len in world units, pointing along +y of the group
    g.setLen = (len, op = 1) => {
      const hl = Math.min(0.075, len * 0.45);
      g.visible = len > 0.004 && op > 0.01;
      shaft.scale.set(0.013, Math.max(len - hl, 0.0001), 0.013);
      head.position.y = Math.max(len - hl, 0); head.scale.set(0.034, hl, 0.034);
      mat.opacity = op;
    };
    return g;
  }

  // fields: ball {from,to,ease} (y in planet radii, + is up) or swing {amp,cycles,phase(deg)}; heat {from,to};
  //         arrows { g: true|false, ring: {from,to} }; trace {from,to} 0..1 lights the path along the tunnel;
  //         cam {from,to} (planet radius = 1 world unit) with follow 0..1 (camera tracks the ball); stars N; trail: false
  function earthcutShot(spec, SPEC, dur) {
    return ({ makeStage }) => {
      const scene = flatStage(makeStage, spec.bg || SPEC.bg);
      hideGround(scene);
      const TW = 0.1, BR = 0.08;
      const U = { uTime: { value: 0 }, uW: { value: TW } };
      const disc = new THREE.Mesh(new THREE.CircleGeometry(1.0, 160), new THREE.ShaderMaterial({ uniforms: U, vertexShader: DISC_VS, fragmentShader: DISC_FS, toneMapped: false }));
      scene.add(disc);
      const halo = glowSprite(0x7ec8ff, 3.1); halo.position.z = -0.05; halo.material.opacity = 0.5; scene.add(halo);
      const atmo = new THREE.Mesh(new THREE.RingGeometry(1.0, 1.035, 160), new THREE.MeshBasicMaterial({ color: 0x7ec8ff, transparent: true, opacity: 0.55, toneMapped: false, depthWrite: false }));
      atmo.position.z = -0.01; scene.add(atmo);

      // tunnel mouth lips (top and bottom), so the hole clearly goes through the surface
      for (const sgn of [1, -1]) {
        const lip = new THREE.Mesh(new THREE.BoxGeometry(TW * 2 + 0.05, 0.02, 0.03), new THREE.MeshStandardMaterial({ color: 0x59534d, roughness: 0.9 }));
        lip.position.set(0, sgn * 1.0, 0.012); scene.add(lip);
      }
      // path trace
      const traceMat = new THREE.MeshBasicMaterial({ color: 0xfff3b0, transparent: true, opacity: 0.9, toneMapped: false, depthWrite: false });
      const trace = new THREE.Mesh(new THREE.PlaneGeometry(0.018, 1), traceMat); trace.geometry.translate(0, 0.5, 0);
      trace.position.z = 0.02; trace.renderOrder = 4; scene.add(trace);

      const ball = makeBall(SPEC, spec, BR); ball.position.z = 0.06; scene.add(ball);
      scene.add(new THREE.PointLight(0xffffff, 1.6, 8).translateZ(2));
      scene.add(new THREE.HemisphereLight(0xffffff, 0x8899bb, 0.6));
      const gArrow = makeArrow(); scene.add(gArrow);
      const ring = Array.from({ length: 8 }, () => makeArrow(0xffe27a)); ring.forEach(a => scene.add(a));

      // trail
      const NT = 26, tpos = new Float32Array(NT * 3), tcol = new Float32Array(NT * 3);
      const tg = new THREE.BufferGeometry();
      tg.setAttribute('position', new THREE.BufferAttribute(tpos, 3)); tg.setAttribute('color', new THREE.BufferAttribute(tcol, 3));
      const trail = new THREE.Points(tg, new THREE.PointsMaterial({ size: 0.07, map: glowTexture(), vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, toneMapped: false }));
      trail.frustumCulled = false; if (spec.trail !== false) scene.add(trail);

      if (spec.stars) {
        const r = rng(spec.seed ?? 3), n = spec.stars, sp = new Float32Array(n * 3);
        for (let i = 0; i < n; i++) { sp[i * 3] = (r() - 0.5) * 24; sp[i * 3 + 1] = (r() - 0.5) * 40; sp[i * 3 + 2] = -8 - r() * 32; }
        const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.BufferAttribute(sp, 3));
        const stars = new THREE.Points(sg, new THREE.PointsMaterial({ size: 0.09, map: glowTexture(), color: 0xdfeaff, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, toneMapped: false, opacity: 0.85 }));
        stars.frustumCulled = false; scene.add(stars);
      }

      const ease = EASES[spec.ball?.ease] || EASES.linear;
      const ballY = t => {
        const u = clamp(t / dur);
        if (spec.swing) { const s = spec.swing; return (s.amp ?? 1) * Math.cos(2 * Math.PI * (s.cycles ?? 1) * u + (s.phase ?? 0) * Math.PI / 180); }
        const b = spec.ball || { from: 1.5, to: 1.0 };
        return lerp(b.from, b.to ?? b.from, ease(u));
      };
      const gOf = y => { const a = Math.abs(y); return a <= 1 ? a : 1 / (a * a); }; // uniform-density inside, inverse-square outside
      const c = cam(30);
      const dfl = { from: { pos: [0, 0.25, 8.4], look: [0, 0.25, 0], fov: 30 }, to: { pos: [0, 0.25, 8.4], look: [0, 0.25, 0], fov: 30 } };
      return {
        scene, camera: c,
        update(t) {
          const u = clamp(t / dur), y = ballY(t), heat = ft(spec.heat, 0, u);
          U.uTime.value = t;
          ball.position.y = y; ball.setHeat(heat); ball.mesh.rotation.x = t * 1.5;
          // gravity arrow: points at the centre, length follows g
          const g = gOf(y), dir = y > 0 ? -1 : 1, showG = spec.arrows?.g !== false && spec.arrows != null;
          gArrow.rotation.z = dir < 0 ? Math.PI : 0;
          gArrow.position.set(0, y + dir * BR * 1.25, 0.1);
          gArrow.setLen(showG ? 0.42 * g : 0, 1);
          const rk = clamp(ft(spec.arrows?.ring, 0, u));
          ring.forEach((a, i) => {
            const ang = i * Math.PI / 4;
            a.rotation.z = ang - Math.PI / 2;
            a.position.set(Math.cos(ang) * BR * 1.45, y + Math.sin(ang) * BR * 1.45, 0.1);
            a.setLen(0.2 * rk * (1 + Math.sin(t * 6) * 0.04), rk);
          });
          // path trace from the top mouth downward
          const tr = clamp(ft(spec.trace, 0, u));
          trace.visible = tr > 0.002; trace.position.y = 1.0; trace.scale.y = -2.0 * tr; traceMat.opacity = 0.85;
          // trail
          for (let i = 0; i < NT; i++) {
            const yy = ballY(Math.max(0, t - i * 0.05)), k = (1 - i / NT) ** 2 * (spec.trail === false ? 0 : 1);
            tpos[i * 3] = 0; tpos[i * 3 + 1] = yy; tpos[i * 3 + 2] = 0.04;
            tcol[i * 3] = 1.0 * k; tcol[i * 3 + 1] = (0.6 + 0.3 * heat) * k; tcol[i * 3 + 2] = (0.25 + 0.2 * heat) * k * 0.6;
          }
          tg.attributes.position.needsUpdate = true; tg.attributes.color.needsUpdate = true;
          // camera
          const cs = spec.cam || {}, from = { ...dfl.from, ...(cs.from || {}) }, to = { ...dfl.to, ...(cs.to || cs.from || {}) };
          const k = easeInOut(u), pos = arr3(from.pos, to.pos, k), look = arr3(from.look, to.look, k), fl = (spec.follow ?? 0) * y;
          pos[1] += fl; look[1] += fl;
          c.fov = lerp(from.fov ?? 30, to.fov ?? from.fov ?? 30, k);
          const s = spec.handheld === false ? [0, 0, 0] : shake(t, 0.6, 3);
          place(c, [pos[0] + s[0], pos[1] + s[1], pos[2]], look);
          return { bloom: 0.25 + heat * 0.2 };
        },
      };
    };
  }

  return { tunnel: tunnelShot, earthcut: earthcutShot };
}
