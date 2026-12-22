import * as THREE from 'three';
import { rand } from './util.js';

// 弾・爆発・煙の絵（fx/*.webp、作り方は tools/fx_atlas.py）と、それを描く道具。
// 絵はすべて 1 回の描画命令（instancing）でまとめて描くので、数が増えても軽い。

// 絵の中の位置 [x, y, 幅, 高さ]（2048px 基準）。sheet 0 = fire.webp、1 = atlas.webp
const at = (x, y, w, h = w) => [x / 2048, y / 2048, w / 2048, h / 2048];
const cell = (c, r) => at(1024 + c * 256, r * 256, 256);
export const ART = {
  orb: [cell(0, 0), cell(1, 0)],
  fireball: [cell(2, 0), cell(3, 0)],
  fireTail: [cell(0, 1)],
  plasmaTail: [cell(1, 1)],
  tracer: [cell(2, 1)],
  flare: [cell(3, 1)],
  muzzle: [cell(0, 2)],
  jet: [cell(1, 2)],
  ring: [cell(2, 2)],
  dustRing: [cell(3, 2)],
  scatter: [cell(0, 3)],
  bolt: [cell(2, 3)],
  glow: [cell(3, 3)],
  puff: [at(0, 1024, 512), at(512, 1024, 512)],
  rock: [at(0, 1536, 512)],
  scorch: [at(512, 1536, 512)],
};
const CRESCENT = at(1024, 1024, 1024, 512);
const FRAMES = 16;
const FIRE_FRAMES = Array.from({ length: FRAMES }, (_, i) => at((i % 4) * 512, (i >> 2) * 512, 512));
const PLASMA_FRAMES = Array.from({ length: FRAMES }, (_, i) => at((i % 4) * 256, (i >> 2) * 256, 256));
// 絵そのものの色で描くもの。ほかは白黒の光の絵で、色はゲーム側で付ける
const PAINTED = new Set(['puff', 'rock', 'scorch']);

const loader = new THREE.TextureLoader();
function load(name, ready, repeat = false) {
  const t = loader.load(`./fx/${name}.webp`, () => { ready.value = 1; });
  t.flipY = false;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  if (repeat) t.wrapS = THREE.RepeatWrapping;
  return t;
}
const ready = { atlas: { value: 0 }, fire: { value: 0 }, beam: { value: 0 }, wall: { value: 0 } };
const tex = {
  fire: load('fire', ready.fire),
  atlas: load('atlas', ready.atlas),
  beam: load('beam', ready.beam, true),
  wall: load('wall', ready.wall, true),
};

// 白黒の光の絵に色を付ける: 暗い所は色、明るい芯は白
const RAMP = /* glsl */`
  vec3 ramp(vec3 tint, float l) { return tint * l * (0.3 + 0.5 * l) + vec3(0.3) * smoothstep(0.8, 1.0, l) * max(max(tint.r, tint.g), tint.b); }`;

// ---- まとめて描くスプライト ----
const STRIDE = 28;
const BOARD = 0, AXIS = 1, FLAT = 2; // カメラを向く / 進む向きに伸びる / 地面に寝る

const VERT = /* glsl */`
  attribute vec4 iPos;    // 位置, 向きの種類
  attribute vec4 iAxis;   // 進む向き, 回転
  attribute vec4 iSize;   // 幅, 高さ, 覆う強さ, 絵の番号（0 爆発 1 光の絵 2 色つきの絵）
  attribute vec4 iUv0;
  attribute vec4 iUv1;
  attribute vec4 iColor;
  attribute vec4 iMisc;   // 次のコマの割合, 地面でぼかす幅, 近すぎるとき消す距離, 左右反転
  varying vec2 vUv0; varying vec2 vUv1; varying vec2 vQuad;
  varying vec4 vColor;
  varying float vMix; varying float vFog; varying float vY; varying float vSoft;
  flat varying float vCover; flat varying float vKind;
  uniform float fogNear; uniform float fogFar;
  void main() {
    vec2 q = position.xy;
    float c = cos(iAxis.w), s = sin(iAxis.w);
    vec2 r = vec2(q.x * c - q.y * s, q.x * s + q.y * c);
    vec3 wp;
    if (iPos.w > 1.5) {
      wp = iPos.xyz + vec3(r.x * iSize.x, 0.0, r.y * iSize.y);
    } else if (iPos.w > 0.5) {
      vec3 side = cross(iAxis.xyz, cameraPosition - iPos.xyz);
      side /= max(length(side), 1e-4);
      wp = iPos.xyz + iAxis.xyz * q.x * iSize.x + side * q.y * iSize.y;
    } else {
      vec3 right = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]);
      vec3 up = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
      wp = iPos.xyz + right * r.x * iSize.x + up * r.y * iSize.y;
    }
    vec4 mv = viewMatrix * vec4(wp, 1.0);
    gl_Position = projectionMatrix * mv;
    vec2 uv = vec2(q.x * iMisc.w + 0.5, 0.5 - q.y);
    vUv0 = iUv0.xy + uv * iUv0.zw;
    vUv1 = iUv1.xy + uv * iUv1.zw;
    vQuad = q * 2.0;
    vColor = iColor;
    vColor.a *= smoothstep(iMisc.z * 0.3, iMisc.z, -(viewMatrix * vec4(iPos.xyz, 1.0)).z + 0.001);
    vMix = iMisc.x; vCover = iSize.z; vKind = iSize.w;
    vY = wp.y; vSoft = iMisc.y;
    vFog = smoothstep(fogNear, fogFar, -mv.z);
  }`;
const FRAG = /* glsl */`
  uniform sampler2D fireMap; uniform sampler2D atlasMap;
  uniform float fireReady; uniform float atlasReady;
  uniform vec3 fogColor;
  varying vec2 vUv0; varying vec2 vUv1; varying vec2 vQuad;
  varying vec4 vColor;
  varying float vMix; varying float vFog; varying float vY; varying float vSoft;
  flat varying float vCover; flat varying float vKind;
  ${RAMP}
  vec4 frames(sampler2D m, vec2 dx, vec2 dy) {
    vec4 a = textureGrad(m, vUv0, dx, dy);
    if (vMix <= 0.0) return a;
    vec4 b = textureGrad(m, vUv1, dx, dy);
    float al = mix(a.a, b.a, vMix);
    return vec4(mix(a.rgb * a.a, b.rgb * b.a, vMix) / max(al, 1e-4), al);
  }
  void main() {
    vec2 dx = dFdx(vUv0), dy = dFdy(vUv0);
    vec4 t;
    // 絵がまだ読めていないときは、丸い光で代わりに描く（弾が見えないと避けられないため）
    float blob = max(0.0, 1.0 - length(vQuad) * 1.6);
    if (vKind < 0.5) t = fireReady > 0.5 ? frames(fireMap, dx, dy) : vec4(1.0, 0.5, 0.15, blob);
    else t = atlasReady > 0.5 ? frames(atlasMap, dx, dy) : vec4(1.0, 1.0, 1.0, blob);
    vec3 col; float cover = vCover;
    float a = t.a * vColor.a;
    if (vSoft > 0.0) a *= clamp(vY / vSoft, 0.0, 1.0);
    if (a < 0.003) discard;
    if (vKind < 0.5) {
      // 爆発: 炎の明るい所だけを光らせ、煙は光らせない
      float l = max(t.r, max(t.g, t.b));
      col = t.rgb * vColor.rgb * (0.85 + 1.9 * smoothstep(0.5, 1.0, l) * t.r);
    } else if (vKind < 1.5) {
      col = ramp(vColor.rgb, t.a) / max(t.a, 1e-3);
    } else if (vKind < 2.5) {
      col = t.rgb * vColor.rgb;
      a *= smoothstep(1.0, 0.35, length(vQuad)); // 煙の縁をぼかして、判を押したように見えないようにする
    } else {
      // 岩: 白いひびを熱い色で光らせる
      float hotk = smoothstep(0.45, 0.85, min(t.r, min(t.g, t.b)));
      col = mix(t.rgb * vec3(1.15, 0.95, 0.8), vColor.rgb, hotk);
    }
    col = mix(col, fogColor * cover, vFog);
    a *= 1.0 - vFog * (1.0 - cover);
    gl_FragColor = vec4(col, 1.0);
    #include <colorspace_fragment>
    gl_FragColor = vec4(gl_FragColor.rgb * a, a * cover);
  }`;

const fogUniforms = { fogColor: { value: new THREE.Color() }, fogNear: { value: 100 }, fogFar: { value: 600 } };

export class SpriteBatch {
  constructor(scene, max) {
    this.max = max;
    this.items = Array.from({ length: max }, () => ({ position: new THREE.Vector3(), vel: new THREE.Vector3(), axis: new THREE.Vector3(1, 0, 0), color: new THREE.Color(), on: false, remove() { this.on = false; } }));
    this.next = 0;
    this.live = [];
    this.camPos = new THREE.Vector3();
    const geo = new THREE.InstancedBufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0]), 3));
    geo.setIndex([0, 1, 2, 0, 2, 3]);
    this.buf = new THREE.InstancedInterleavedBuffer(new Float32Array(max * STRIDE), STRIDE);
    this.buf.setUsage(THREE.DynamicDrawUsage);
    ['iPos', 'iAxis', 'iSize', 'iUv0', 'iUv1', 'iColor', 'iMisc'].forEach((n, i) => geo.setAttribute(n, new THREE.InterleavedBufferAttribute(this.buf, 4, i * 4)));
    geo.instanceCount = 1; // 何も出ていなくても 1 つ（透明）描き、最初の戦闘の前に絵の読み込みを済ませる
    this.geo = geo;
    this.mesh = new THREE.Mesh(geo, new THREE.ShaderMaterial({
      uniforms: { fireMap: { value: tex.fire }, atlasMap: { value: tex.atlas }, fireReady: ready.fire, atlasReady: ready.atlas, ...fogUniforms },
      vertexShader: VERT, fragmentShader: FRAG,
      transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false,
      // 色は掛け算済みで渡す。覆う強さ 0 なら足し算（光）、1 なら普通の重ね塗り（煙）になる
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 5;
    this.mesh.onBeforeRender = (r, sc, cam) => {
      this.camPos.setFromMatrixPosition(cam.matrixWorld);
      if (sc.fog) { fogUniforms.fogColor.value.copy(sc.fog.color); fogUniforms.fogNear.value = sc.fog.near; fogUniforms.fogFar.value = sc.fog.far; }
    };
    scene.add(this.mesh);
  }

  // 1 枚出す。life を省くと remove() するまで残る（弾など）
  add(pos, o) {
    let it = null;
    for (let k = 0; k < this.max; k++) {
      const c = this.items[(this.next + k) % this.max];
      if (!c.on) { it = c; this.next = (this.next + k + 1) % this.max; break; }
    }
    if (!it) {
      // 空きがなければ、弾以外でいちばん古そうなものを上書きする
      for (let k = 0; k < this.max; k++) {
        const c = this.items[(this.next + k) % this.max];
        if (!c.hold) { it = c; this.next = (this.next + k + 1) % this.max; break; }
      }
      if (!it) it = this.items[this.next];
    }
    it.on = true;
    it.position.copy(pos);
    it.vel.set(o.vx ?? 0, o.vy ?? 0, o.vz ?? 0);
    it.hold = o.life === undefined;
    it.max = o.life ?? 1;
    it.age = -(o.delay ?? 0);
    it.s0 = o.s0 ?? 1; it.s1 = o.s1 ?? it.s0;
    it.stretch = o.stretch ?? 1;           // 幅 = 大きさ × stretch
    it.ease = o.ease ?? 1;                 // 大きいほど、はじめに一気に広がる
    it.grav = o.grav ?? 0; it.drag = o.drag ?? 0;
    it.alpha = o.alpha ?? 1;
    it.fade = o.fade ?? 0;                 // この割合を過ぎてから薄れる
    it.rot = o.rot ?? 0; it.spin = o.spin ?? 0;
    it.flip = o.flip ?? 1;
    it.soft = o.soft ?? 0;
    it.near = o.near ?? 2.5;
    it.mode = o.flat ? FLAT : o.axis || o.streak ? AXIS : BOARD;
    it.streak = !!o.streak;                // 進む向きに合わせて向きを変える
    if (o.axis) it.axis.copy(o.axis).normalize();
    it.color.set(o.color ?? 0xffffff).multiplyScalar(o.gain ?? 1);
    it.anim = o.anim === 'fire' ? FIRE_FRAMES : o.anim === 'plasma' ? PLASMA_FRAMES : null;
    const art = o.art ?? 'glow';
    const list = ART[art];
    it.uv = list[o.variant ?? Math.floor(Math.random() * list.length)];
    it.kind = o.anim === 'fire' ? 0 : art === 'rock' ? 3 : PAINTED.has(art) && !it.anim ? 2 : 1;
    it.cover = o.cover ?? (it.kind === 1 ? 0.45 : 1);
    return it;
  }

  update(dt) {
    const live = this.live;
    live.length = 0;
    for (const it of this.items) {
      if (!it.on) continue;
      it.age += dt;
      if (it.age < 0) continue;
      if (!it.hold) {
        if (it.age >= it.max) { it.on = false; continue; }
        it.vel.y -= it.grav * dt;
        if (it.drag) it.vel.multiplyScalar(Math.exp(-it.drag * dt));
        it.position.addScaledVector(it.vel, dt);
        if (it.streak && it.vel.lengthSq() > 1e-6) it.axis.copy(it.vel).normalize();
      }
      it.rot += it.spin * dt;
      it.d = it.mode === FLAT ? 1e9 : it.position.distanceToSquared(this.camPos);
      live.push(it);
    }
    live.sort((a, b) => b.d - a.d); // 遠いものから描く
    const a = this.buf.array;
    let j = 0;
    for (const it of live) {
      const k = it.hold ? 0 : it.age / it.max;
      const s = it.s0 + (it.s1 - it.s0) * (it.ease === 1 ? k : 1 - Math.pow(1 - k, it.ease));
      const f = it.hold || k <= it.fade ? 1 : 1 - (k - it.fade) / (1 - it.fade);
      let u0 = it.uv, u1 = it.uv, mix = 0;
      if (it.anim) {
        const x = Math.min(FRAMES - 1.001, k * FRAMES);
        u0 = it.anim[Math.floor(x)]; u1 = it.anim[Math.floor(x) + 1] ?? u0; mix = x % 1;
      }
      a[j++] = it.position.x; a[j++] = it.position.y; a[j++] = it.position.z; a[j++] = it.mode;
      a[j++] = it.axis.x; a[j++] = it.axis.y; a[j++] = it.axis.z; a[j++] = it.rot;
      a[j++] = s * it.stretch; a[j++] = s; a[j++] = it.cover; a[j++] = it.kind;
      a[j++] = u0[0]; a[j++] = u0[1]; a[j++] = u0[2]; a[j++] = u0[3];
      a[j++] = u1[0]; a[j++] = u1[1]; a[j++] = u1[2]; a[j++] = u1[3];
      a[j++] = it.color.r; a[j++] = it.color.g; a[j++] = it.color.b; a[j++] = it.alpha * f;
      a[j++] = mix; a[j++] = it.soft; a[j++] = it.near; a[j++] = it.flip;
    }
    if (!live.length) a.fill(0, 0, STRIDE);
    this.geo.instanceCount = Math.max(1, live.length);
    this.buf.clearUpdateRanges();
    this.buf.addUpdateRange(0, Math.max(1, live.length) * STRIDE);
    this.buf.needsUpdate = true;
  }
  clear() { for (const it of this.items) it.on = false; }
}

// ---- 流れる光（ビーム・衝撃波の壁・斬撃）----
const ENERGY_FRAG = /* glsl */`
  uniform sampler2D map; uniform float ready; uniform vec3 color; uniform float opacity; uniform float time;
  uniform vec4 rect; uniform vec2 repeat; uniform float scroll; uniform float cover; uniform float endFade;
  varying vec2 vUv;
  ${RAMP}
  void main() {
    vec2 uv = vec2(vUv.x * repeat.x - time * scroll, vUv.y);
    float l = texture2D(map, rect.xy + uv * rect.zw).a;
    if (repeat.y > 0.0) l = max(l, 0.85 * texture2D(map, rect.xy + vec2(uv.x * 0.61 + time * scroll * 0.35, uv.y) * rect.zw).a);
    if (ready < 0.5) l = max(0.0, 1.0 - abs(vUv.y - 0.5) * 3.0);
    if (endFade > 0.0) l *= smoothstep(0.0, endFade, vUv.x) * smoothstep(1.0, 1.0 - endFade, vUv.x);
    float a = l * opacity;
    if (a < 0.003) discard;
    gl_FragColor = vec4(ramp(color, l) / max(l, 1e-3), 1.0);
    #include <colorspace_fragment>
    gl_FragColor = vec4(gl_FragColor.rgb * a, a * cover);
  }`;
function energy(o) {
  const m = new THREE.ShaderMaterial({
    uniforms: {
      map: { value: tex[o.map] }, ready: ready[o.map], color: { value: new THREE.Color(o.color).multiplyScalar(o.gain ?? 3) },
      opacity: { value: 1 }, time: { value: Math.random() * 10 }, rect: { value: new THREE.Vector4(...(o.rect ?? [0, 0, 1, 1])) },
      repeat: { value: new THREE.Vector2(o.repeat ?? 1, o.double ? 1 : 0) }, scroll: { value: o.scroll ?? 0 }, cover: { value: o.cover ?? 0.5 }, endFade: { value: o.endFade ?? 0 },
      from: { value: new THREE.Vector3() }, to: { value: new THREE.Vector3(0, 0, 1) }, width: { value: 1 },
    },
    vertexShader: o.beam ? /* glsl */`
      uniform vec3 from; uniform vec3 to; uniform float width; varying vec2 vUv;
      void main() {
        vUv = uv;
        vec3 p = mix(from, to, uv.x);
        vec3 side = cross(to - from, cameraPosition - p);
        side /= max(length(side), 1e-4);
        gl_Position = projectionMatrix * viewMatrix * vec4(p + side * (uv.y - 0.5) * width, 1.0);
      }` : 'varying vec2 vUv; void main() { vUv = vec2(uv.x, 1.0 - uv.y); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: ENERGY_FRAG,
    transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor,
  });
  return m;
}
function energyMesh(geo, o) {
  const m = new THREE.Mesh(geo, energy(o));
  m.frustumCulled = false;
  m.renderOrder = 4;
  m.userData.tick = (dt) => { m.material.uniforms.time.value += dt; };
  return m;
}

const beamGeo = new THREE.PlaneGeometry(1, 1, 24, 1);
const flatGeo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
const wallGeo = new THREE.CylinderGeometry(1, 1, 1, 64, 1, true).translate(0, 0.5, 0);
const arcGeo = new THREE.CylinderGeometry(1, 1, 1, 28, 1, true, -Math.PI * 0.42, Math.PI * 0.84).translate(0, 0.5, 0);

export function beamSprite(color) {
  return energyMesh(beamGeo, { map: 'beam', color, beam: true, scroll: 2.6, double: true, gain: 2.6, cover: 0.6 });
}
// 足元から広がる衝撃波。1m の大きさで作り、半径と高さに合わせて伸ばす
export function shockwave(color) {
  const g = new THREE.Group();
  g.userData.wall = energyMesh(wallGeo, { map: 'wall', color, repeat: 14, scroll: 0.5, double: true, gain: 2.4 });
  g.userData.ring = energyMesh(flatGeo, { map: 'atlas', color, rect: ART.dustRing[0], gain: 2 });
  g.add(g.userData.wall, g.userData.ring);
  return g;
}
// 地を走る三日月の斬撃。+Z が進む向き
export function slashWave(color) {
  const g = new THREE.Group();
  g.userData.blade = energyMesh(flatGeo, { map: 'atlas', color, rect: CRESCENT, gain: 3.2, cover: 0.65 });
  g.userData.wall = energyMesh(arcGeo, { map: 'wall', color, repeat: 3, scroll: 0.9, double: true, gain: 2.6, endFade: 0.22 });
  g.add(g.userData.blade, g.userData.wall);
  return g;
}
