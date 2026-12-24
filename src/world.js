import * as THREE from 'three';
import { rand, mat, box, cyl, glowTexture, hot } from './util.js';

export const ARENA_R = 120;

const THEMES = {
  noon: {
    top: 0x4f86c6, horizon: 0xf0d6a0, bottom: 0xd8b77a,
    sun: 0xfff0d0, sunI: 2.6, sunDir: [0.35, 0.8, -0.5],
    hemiSky: 0xcfe0ff, hemiGround: 0x8a6a40, hemiI: 1.2,
    sandA: 0xd2ae70, sandB: 0xb88d52, fogNear: 140, fogFar: 700, stars: false, dust: 0xffe2b0,
    exposure: 1.0, bloom: 2.0,
  },
  sunset: {
    top: 0x1c2250, horizon: 0xf2925a, bottom: 0xb8774a,
    sun: 0xffa060, sunI: 2.5, sunDir: [-0.7, 0.32, -0.55],
    hemiSky: 0xffb08a, hemiGround: 0x5a3a2a, hemiI: 0.8,
    sandA: 0xc8875a, sandB: 0x95603e, fogNear: 120, fogFar: 600, stars: false, dust: 0xffc090,
    exposure: 1.05, bloom: 1.7,
  },
  haze: {
    top: 0x7d6a58, horizon: 0xe0a868, bottom: 0xa8784a,
    sun: 0xffdcaa, sunI: 2.2, sunDir: [0.55, 0.55, 0.45],
    hemiSky: 0xf2cc98, hemiGround: 0x6a4a30, hemiI: 1.1,
    sandA: 0xc89c62, sandB: 0xa27446, fogNear: 90, fogFar: 460, stars: false, dust: 0xffd2a0,
    exposure: 1.0, bloom: 1.9,
  },
  storm: {   // 嵐の夕暮れ。青黒い雲の下で地平だけが燃える
    top: 0x4a7f9c, horizon: 0xf0b684, bottom: 0x93603f,
    sun: 0xffc090, sunI: 2.9, sunDir: [-0.55, 0.5, -0.5],
    hemiSky: 0xb4cade, hemiGround: 0x7a5238, hemiI: 1.4, envI: 1.5,
    sandA: 0xb5835a, sandB: 0x835c42, fogNear: 120, fogFar: 580, stars: false, dust: 0xffc8a0,
    exposure: 1.1, bloom: 1.9,
  },
  night: {
    top: 0x03051a, horizon: 0x1f2c5e, bottom: 0x2a2440,
    sun: 0xa8bcff, sunI: 1.15, sunDir: [0.3, 0.7, -0.6],
    hemiSky: 0x6070c0, hemiGround: 0x201828, hemiI: 0.8, envI: 1.6,
    sandA: 0x6a6488, sandB: 0x4a4466, fogNear: 100, fogFar: 520, stars: true, dust: 0xb8a0ff,
    exposure: 1.15, bloom: 1.4,
  },
};

// 砂の細かい模様（風紋と粒）と、その凹凸。地面の頂点色に掛け合わせる
function sandTextures() {
  const N = 512;
  const h = new Float32Array(N * N);
  const TAU = Math.PI * 2;
  // 繰り返しても継ぎ目が出ないよう、整数周期の波だけを重ねる
  const waves = [];
  for (let i = 0; i < 26; i++) {
    const kx = Math.round(rand(-3, 3)), ky = Math.round(rand(6, 14)) * (i < 8 ? 1 : 0.5) | 0;
    waves.push({ kx: i < 8 ? kx : Math.round(rand(-20, 20)), ky: i < 8 ? ky : Math.round(rand(-20, 20)), a: i < 8 ? 1 / (1 + i * 0.4) : 0.12, p: rand(0, TAU) });
  }
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const u = x / N, v = y / N;
    let s = 0;
    for (const w of waves) {
      const t = (w.kx * u + w.ky * v) * TAU + w.p;
      s += w.a * (w.a > 0.5 ? Math.pow(0.5 + 0.5 * Math.sin(t), 2.2) : Math.sin(t));
    }
    h[y * N + x] = s + (Math.random() - 0.5) * 0.35;
  }
  const map = document.createElement('canvas'), nor = document.createElement('canvas'), rock = document.createElement('canvas');
  map.width = map.height = nor.width = nor.height = N;
  const mc = map.getContext('2d'), nc = nor.getContext('2d');
  const md = mc.createImageData(N, N), nd = nc.createImageData(N, N);
  let lo = Infinity, hi = -Infinity;
  for (const v of h) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const i = y * N + x;
    const at = (xx, yy) => h[((yy + N) % N) * N + ((xx + N) % N)];
    const dx = at(x + 1, y) - at(x - 1, y), dy = at(x, y + 1) - at(x, y - 1);
    const nx = -dx * 1.4, ny = -dy * 1.4, nz = 1, l = Math.hypot(nx, ny, nz);
    nd.data[i * 4] = (nx / l * 0.5 + 0.5) * 255; nd.data[i * 4 + 1] = (ny / l * 0.5 + 0.5) * 255; nd.data[i * 4 + 2] = (nz / l * 0.5 + 0.5) * 255; nd.data[i * 4 + 3] = 255;
    const k = (h[i] - lo) / (hi - lo);
    const grain = Math.random() < 0.03 ? 0.75 : 1;
    const c = (0.84 + k * 0.16) * grain * 255;
    md.data[i * 4] = c; md.data[i * 4 + 1] = c * 0.98; md.data[i * 4 + 2] = c * 0.95; md.data[i * 4 + 3] = 255;
  }
  mc.putImageData(md, 0, 0); nc.putImageData(nd, 0, 0);
  // 岩肌: まだらと筋
  rock.width = rock.height = 256;
  const rc = rock.getContext('2d');
  rc.fillStyle = '#d8d0c4'; rc.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 900; i++) {
    const g = rand(150, 255) | 0;
    rc.fillStyle = `rgba(${g},${g * 0.93 | 0},${g * 0.85 | 0},0.25)`;
    rc.fillRect(rand(0, 256), rand(0, 256), rand(2, 30), rand(1, 4));
  }
  const tex = (c, srgb, rep) => {
    const t = new THREE.CanvasTexture(c);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(rep, rep);
    t.anisotropy = 8;
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    return t;
  };
  return { map: tex(map, true, 90), normal: tex(nor, false, 90), rock: tex(rock, true, 1) };
}

// 角ばった岩。正二十面体を細かくして、頂点をでこぼこに押し出す
function rockGeometry(size, detail) {
  const g = new THREE.IcosahedronGeometry(size, detail);
  const p = g.attributes.position;
  const seed = [rand(0, 9), rand(0, 9), rand(0, 9)];
  const v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const n = v.clone().normalize();
    const d = 1 + 0.22 * Math.sin(n.x * 3.1 + seed[0]) * Math.cos(n.y * 2.7 + seed[1]) + 0.12 * Math.sin(n.z * 6.3 + n.x * 4 + seed[2]);
    v.multiplyScalar(d);
    if (v.y < -size * 0.2) v.y = -size * 0.2;
    p.setXYZ(i, v.x, v.y, v.z);
  }
  g.computeVertexNormals();
  // 平面に近い UV（岩肌の模様用）
  const uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) { uv[i * 2] = (p.getX(i) + p.getZ(i)) / (size * 3); uv[i * 2 + 1] = p.getY(i) / (size * 2); }
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  return g;
}

export class World {
  constructor(scene, renderer) {
    this.scene = scene;
    this.renderer = renderer;

    // 空（グラデーションと太陽のにじみ）
    this.skyUniforms = {
      top: { value: new THREE.Color() }, horizon: { value: new THREE.Color() }, bottom: { value: new THREE.Color() },
      sunDir: { value: new THREE.Vector3(0, 1, 0) }, sunColor: { value: new THREE.Color() },
    };
    const sky = new THREE.Mesh(
      new THREE.SphereGeometry(900, 32, 16),
      new THREE.ShaderMaterial({
        side: THREE.BackSide, depthWrite: false, fog: false, uniforms: this.skyUniforms,
        vertexShader: `varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
        fragmentShader: `uniform vec3 top, horizon, bottom, sunColor; uniform vec3 sunDir; varying vec3 vDir;
          void main(){
            float h = vDir.y;
            vec3 c = h > 0.0 ? mix(horizon, top, pow(clamp(h,0.0,1.0), 0.55)) : mix(horizon, bottom, clamp(-h*4.0,0.0,1.0));
            float s = max(dot(normalize(vDir), normalize(sunDir)), 0.0);
            c += sunColor * (pow(s, 600.0) * 2.0 + pow(s, 12.0) * 0.35);
            gl_FragColor = vec4(c, 1.0);
          }`,
      }),
    );
    sky.renderOrder = -10;
    sky.frustumCulled = false;
    scene.add(sky);
    this.sky = sky;
    // 空の色をそのまま環境光（映り込み）に使う。金属の面が真っ黒にならないように
    this.envScene = new THREE.Scene();
    this.envScene.add(new THREE.Mesh(sky.geometry, sky.material));
    this.pmrem = new THREE.PMREMGenerator(renderer);

    this.hemi = new THREE.HemisphereLight(0xffffff, 0x444444, 1);
    scene.add(this.hemi);
    this.sun = new THREE.DirectionalLight(0xffffff, 2);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    const sc = this.sun.shadow.camera;
    sc.left = sc.bottom = -95; sc.right = sc.top = 95; sc.near = 10; sc.far = 600;
    this.sun.shadow.bias = -0.0008;
    this.sun.shadow.normalBias = 0.6;
    scene.add(this.sun);
    scene.add(this.sun.target);

    scene.fog = new THREE.Fog(0xffffff, 100, 600);

    // 地面。色の揺らぎと、アリーナの外ほど大きくなる砂丘
    const g = new THREE.PlaneGeometry(1400, 1400, 140, 140);
    g.rotateX(-Math.PI / 2);
    const pos = g.attributes.position;
    const cols = new Float32Array(pos.count * 3);
    this.groundNoise = [];
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), z = pos.getZ(i);
      const r = Math.hypot(x, z);
      const dune = Math.sin(x * 0.021 + Math.sin(z * 0.013) * 2) * Math.cos(z * 0.017 + x * 0.004);
      const outer = THREE.MathUtils.smoothstep(r, ARENA_R + 10, ARENA_R + 120);
      pos.setY(i, dune * (0.25 + outer * 9) + outer * 2 - 0.05);
      this.groundNoise.push(0.5 + 0.5 * Math.sin(x * 0.11 + z * 0.07) * Math.cos(z * 0.09 - x * 0.03) + rand(-0.12, 0.12));
    }
    g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    g.computeVertexNormals();
    this.groundGeo = g;
    const sand = sandTextures();
    this.ground = new THREE.Mesh(g, new THREE.MeshStandardMaterial({
      vertexColors: true, roughness: 0.95, metalness: 0, map: sand.map, normalMap: sand.normal, normalScale: new THREE.Vector2(0.9, 0.9),
    }));
    this.ground.receiveShadow = true;
    scene.add(this.ground);

    // アリーナの縁の標識（境界の目安）
    const postMat = mat(0x3a3530);
    this.beacons = [];
    for (let i = 0; i < 24; i++) {
      const a = (i / 24) * Math.PI * 2;
      const x = Math.sin(a) * (ARENA_R + 4), z = Math.cos(a) * (ARENA_R + 4);
      cyl(scene, 0.4, 0.6, 6, postMat, x, 3, z);
      const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.5, 8, 6), new THREE.MeshBasicMaterial({ color: hot(0xff5530, 4), toneMapped: false }));
      lamp.position.set(x, 6.3, z);
      scene.add(lamp);
      this.beacons.push(lamp);
    }

    // 岩山と遺棄された構造物（遠景）
    const rockMat = new THREE.MeshStandardMaterial({ color: 0x8a6a4c, roughness: 0.95, metalness: 0, flatShading: true, map: sand.rock });
    const wreckMat = mat(0x4a4744, { metalness: 0.6 });
    for (let i = 0; i < 40; i++) {
      const a = rand(0, Math.PI * 2), r = rand(ARENA_R + 40, 520);
      const s = rand(8, 40);
      const m = new THREE.Mesh(rockGeometry(s, 2), rockMat);
      m.position.set(Math.sin(a) * r, s * 0.3, Math.cos(a) * r);
      m.scale.set(1, rand(0.5, 1.6), 1);
      m.rotation.set(rand(0, 3), rand(0, 3), rand(0, 3));
      m.castShadow = m.receiveShadow = true;
      scene.add(m);
    }
    for (let i = 0; i < 6; i++) {
      const a = rand(0, Math.PI * 2), r = rand(ARENA_R + 25, ARENA_R + 70);
      const w = box(scene, rand(4, 8), rand(14, 30), rand(4, 8), wreckMat, Math.sin(a) * r, 6, Math.cos(a) * r, rand(-0.5, 0.5), rand(0, 3), rand(-0.6, 0.6));
      w.castShadow = true;
    }
    // アリーナ内の遮蔽物（低い岩）
    this.covers = [];
    for (let i = 0; i < 9; i++) {
      const a = (i / 9) * Math.PI * 2 + rand(-0.2, 0.2), r = rand(45, 95);
      const s = rand(3, 5.5);
      const m = new THREE.Mesh(rockGeometry(s, 2), rockMat);
      m.position.set(Math.sin(a) * r, s * 0.45, Math.cos(a) * r);
      m.scale.set(1.3, 0.9, 1.1);
      m.castShadow = m.receiveShadow = true;
      scene.add(m);
      this.covers.push({ pos: m.position, r: s * 1.2 });
    }

    // 星
    const starGeo = new THREE.BufferGeometry();
    const sp = [];
    for (let i = 0; i < 900; i++) {
      const v = new THREE.Vector3(rand(-1, 1), rand(0.05, 1), rand(-1, 1)).normalize().multiplyScalar(850);
      sp.push(v.x, v.y, v.z);
    }
    starGeo.setAttribute('position', new THREE.Float32BufferAttribute(sp, 3));
    this.stars = new THREE.Points(starGeo, new THREE.PointsMaterial({ color: 0xffffff, size: 1.6, sizeAttenuation: false, fog: false }));
    scene.add(this.stars);

    // 舞う砂ぼこり
    const dustGeo = new THREE.BufferGeometry();
    const dp = [];
    for (let i = 0; i < 500; i++) dp.push(rand(-150, 150), rand(0.5, 30), rand(-150, 150));
    dustGeo.setAttribute('position', new THREE.Float32BufferAttribute(dp, 3));
    this.dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({
      color: 0xffffff, size: 0.5, map: glowTexture(), transparent: true, opacity: 0.55, depthWrite: false,
    }));
    scene.add(this.dust);
  }

  setTheme(name) {
    const t = THEMES[name] ?? THEMES.noon;
    this.theme = t;
    const u = this.skyUniforms;
    u.top.value.set(t.top); u.horizon.value.set(t.horizon); u.bottom.value.set(t.bottom);
    u.sunColor.value.set(t.sun);
    const sd = new THREE.Vector3(...t.sunDir).normalize();
    u.sunDir.value.copy(sd);
    this.sun.color.set(t.sun);
    this.sun.intensity = t.sunI;
    this.sun.position.copy(sd).multiplyScalar(300);
    this.sun.target.position.set(0, 0, 0);
    this.hemi.color.set(t.hemiSky); this.hemi.groundColor.set(t.hemiGround); this.hemi.intensity = t.hemiI;
    this.scene.fog.color.set(t.horizon);
    this.scene.fog.near = t.fogNear; this.scene.fog.far = t.fogFar;
    this.stars.visible = t.stars;
    this.dust.material.color.set(t.dust);
    this.renderer.toneMappingExposure = t.exposure;
    if (this.envRT) this.envRT.dispose();
    this.envRT = this.pmrem.fromScene(this.envScene, 0.02);
    this.scene.environment = this.envRT.texture;
    this.scene.environmentIntensity = t.envI ?? 0.9;
    const a = new THREE.Color(t.sandA), b = new THREE.Color(t.sandB), c = new THREE.Color();
    const col = this.groundGeo.attributes.color;
    for (let i = 0; i < col.count; i++) {
      c.copy(b).lerp(a, this.groundNoise[i]);
      col.setXYZ(i, c.r, c.g, c.b);
    }
    col.needsUpdate = true;
  }

  update(dt, time, focus) {
    // 影の範囲を注目点に寄せる
    const sd = this.skyUniforms.sunDir.value;
    this.sun.position.set(focus.x + sd.x * 300, sd.y * 300, focus.z + sd.z * 300);
    this.sun.target.position.set(focus.x, 0, focus.z);
    const p = this.dust.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) {
      let x = p.getX(i) + dt * 3.0, y = p.getY(i) + Math.sin(time + i) * dt * 0.3;
      if (x > 150) x -= 300;
      p.setX(i, x); p.setY(i, y);
    }
    p.needsUpdate = true;
    this.dust.position.set(Math.round(focus.x / 50) * 50, 0, Math.round(focus.z / 50) * 50);
    const blink = (Math.sin(time * 3) > 0) ? 1 : 0.25;
    for (const b of this.beacons) b.material.color.setRGB(4, 1.3 * blink, 0.8 * blink);
  }
}
