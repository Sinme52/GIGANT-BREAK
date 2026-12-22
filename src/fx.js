import * as THREE from 'three';
import { rand, hot } from './util.js';
import { SpriteBatch, beamSprite, shockwave, slashWave } from './sprites.js';


const markerGeo = new THREE.CircleGeometry(1, 40).rotateX(-Math.PI / 2);
const ringGeo = new THREE.RingGeometry(0.92, 1, 48).rotateX(-Math.PI / 2);
const unitBox = new THREE.BoxGeometry(1, 1, 1);
// 斬撃の弧（半円の帯）
const slashGeo = new THREE.RingGeometry(2.2, 3.4, 32, 1, -Math.PI * 0.45, Math.PI * 0.9);

export class FX {
  constructor(scene) {
    this.scene = scene;
    this.sprites = new SpriteBatch(scene, 900);
    this.flash = new THREE.PointLight(0xffa040, 0, 80, 1.5);
    scene.add(this.flash);
    this.flashI = 0;
    this.temps = []; // 時間で消える一時メッシュ
    // 破片（小さな箱）
    this.debris = [];
    const dm = new THREE.MeshStandardMaterial({ color: 0x3a3632, roughness: 0.8, metalness: 0.5, flatShading: true });
    for (let i = 0; i < 80; i++) {
      const m = new THREE.Mesh(unitBox, dm);
      m.visible = false; m.castShadow = true;
      scene.add(m);
      this.debris.push({ m, vel: new THREE.Vector3(), spin: new THREE.Vector3(), life: 0 });
    }
    this.di = 0;
  }

  // 絵を 1 枚出す（項目は sprites.js の add）。life を省くと remove() するまで残る
  sprite(pos, o) { return this.sprites.add(pos, o); }

  // 飛び散る火花。進む向きに伸びた光の筋で描く
  sparks(pos, color = 0xffd080, n = 6, speed = 18, size = 0.5) {
    for (let i = 0; i < n; i++) {
      this.sprite(pos, {
        art: 'tracer', streak: true, stretch: 5,
        vx: rand(-1, 1) * speed, vy: rand(-0.3, 1) * speed, vz: rand(-1, 1) * speed,
        life: rand(0.18, 0.42), s0: size * 1.5, s1: size * 0.5, grav: 25, drag: 3, color, gain: 3, near: 1,
      });
    }
  }
  muzzle(pos, color = 0xffe0a0, size = 1.6) {
    this.sprite(pos, { art: 'muzzle', life: 0.07, s0: size * 1.5, s1: size * 1.9, rot: rand(0, 6.28), color, gain: 3 });
    this.sprite(pos, { art: 'glow', life: 0.09, s0: size * 2.6, s1: size * 1.4, color, gain: 1.4, alpha: 0.7 });
  }
  smoke(pos, size = 3, color = 0x3a342e, life = 1.6) {
    this.sprite(pos, {
      art: 'puff', vx: rand(-1.5, 1.5), vy: rand(2, 5), vz: rand(-1.5, 1.5),
      life: life * rand(0.7, 1.2), s0: size * 0.9, s1: size * 2.7, ease: 1.6, drag: 0.6, color, gain: 1.35, alpha: 0.7,
      rot: rand(0, 6.28), spin: rand(-0.5, 0.5), flip: Math.random() < 0.5 ? 1 : -1, soft: size * 0.5, near: 6,
    });
  }
  trail(pos, color = 0xffb060, size = 0.9) {
    this.sprite(pos, { art: 'glow', life: 0.25, s0: size * 1.2, s1: 0.1, color, gain: 2.2 });
  }

  // 爆発。size 1 で差し渡し 13m ほど。kind: 'fire'（炎と黒煙）、'plasma'（光の爆発。color で色を選ぶ）、'rock'（土煙と岩）
  explosion(pos, size = 1, kind = 'fire', color = 0xff60d0) {
    const D = 4 + size * 9;
    const near = D * 1.3; // カメラに重なるほど近い爆発は薄くして、画面をふさがない
    const v = new THREE.Vector3();
    const around = (r) => v.set(rand(-1, 1) * r, rand(-0.4, 1) * r, rand(-1, 1) * r).add(pos);
    const flip = () => (Math.random() < 0.5 ? 1 : -1);
    const plasma = kind === 'plasma';
    const light = plasma ? color : 0xffa040;
    const ground = pos.y < D * 0.22;

    // 閃光
    this.sprite(pos, { art: 'glow', life: 0.16, s0: D * 1.5, s1: D * 0.8, color: light, gain: 2.6, soft: 1.5, near });
    this.sprite(pos, { art: 'flare', life: 0.2, s0: D * 0.9, s1: D * 2.1, ease: 2, rot: rand(-0.3, 0.3), color: light, gain: 3.5, soft: 1.5, near });
    this.sprite(pos, { art: 'scatter', life: 0.45, s0: D * 0.5, s1: D * 1.9, ease: 2.5, rot: rand(0, 6.28), color: plasma ? color : 0xffc070, gain: 3, soft: 1.5, near });

    if (plasma) {
      this.sprite(pos, { anim: 'plasma', life: 0.75 + size * 0.15, s0: D * 1.1, s1: D * 1.5, ease: 2, rot: rand(0, 6.28), color, gain: 3.4, cover: 0.4, fade: 0.8, soft: 1.5, near });
      this.sprite(pos, { anim: 'plasma', delay: 0.07, life: 0.6, s0: D * 0.6, s1: D * 1.1, ease: 2, rot: rand(0, 6.28), flip: flip(), color, gain: 2.6, cover: 0.2, soft: 1.5, near });
      for (let i = 0; i < 3; i++) this.sprite(around(D * 0.2), { art: 'bolt', delay: rand(0, 0.15), life: rand(0.1, 0.2), s0: D * 0.7, s1: D * 0.9, rot: rand(0, 6.28), color, gain: 3, soft: 1.5, near });
    } else if (kind === 'fire') {
      this.sprite(pos, { anim: 'fire', life: 0.7 + size * 0.3, s0: D * 0.95, s1: D * 1.25, ease: 2, vy: 1.5, rot: rand(-0.5, 0.5), flip: flip(), fade: 0.85, soft: 1.5, near });
      const n = Math.min(4, Math.round(1 + size * 1.4));
      for (let i = 0; i < n; i++) {
        this.sprite(around(D * 0.3), { anim: 'fire', delay: rand(0.04, 0.24), life: rand(0.45, 0.75) + size * 0.2, s0: D * 0.4, s1: D * rand(0.6, 0.85), ease: 2, vy: 3, rot: rand(-1, 1), flip: flip(), fade: 0.8, soft: 1.5, near });
      }
    }
    // 土煙・残り煙
    const dusty = kind === 'rock';
    const puffs = Math.round((dusty ? 5 : plasma ? 1 : 2) + size * 2);
    for (let i = 0; i < puffs; i++) this.smoke(around(D * (dusty ? 0.28 : 0.2)), D * (dusty ? 0.42 : 0.3), dusty ? 0xa08a6a : plasma ? 0x4a3a4c : 0x2e2924, dusty ? 1.3 : 2);

    // 衝撃波の輪と焦げ跡。地面の近くなら地面に寝かせる
    if (ground) {
      v.set(pos.x, 0.25, pos.z);
      this.sprite(v, { art: 'dustRing', flat: true, life: 0.5, s0: D * 0.5, s1: D * 2.6, ease: 2.2, rot: rand(0, 6.28), color: dusty ? 0xd0a878 : light, gain: 2, near: 0.1 });
      v.y = 0.1;
      if (!dusty) this.sprite(v, { art: 'scorch', flat: true, life: 7, s0: D * 0.95, rot: rand(0, 6.28), alpha: 0.75, fade: 0.5, near: 0.1 });
    } else {
      this.sprite(pos, { art: 'ring', life: 0.35, s0: D * 0.4, s1: D * 2.1, ease: 2.2, rot: rand(0, 6.28), color: light, gain: 2.2, alpha: 0.8, soft: 1.5, near });
    }
    this.sparks(pos, plasma ? color : 0xffc070, Math.round(6 + size * 7), 22 + size * 14, 0.5 + size * 0.2);

    this.flash.color.set(light);
    this.flash.position.copy(pos);
    this.flashI = Math.max(this.flashI, 60 * size + 30);
    this.flash.distance = 40 + size * 55;
  }
  debrisBurst(pos, n = 8, speed = 14, size = 1.2, color = null) {
    for (let i = 0; i < n; i++) {
      const d = this.debris[this.di];
      this.di = (this.di + 1) % this.debris.length;
      d.m.position.copy(pos);
      d.m.scale.set(rand(0.4, 1) * size, rand(0.3, 0.8) * size, rand(0.4, 1.2) * size);
      d.vel.set(rand(-1, 1) * speed, rand(0.5, 1.5) * speed, rand(-1, 1) * speed);
      d.spin.set(rand(-8, 8), rand(-8, 8), rand(-8, 8));
      d.life = rand(1.5, 3);
      d.m.visible = true;
    }
  }

  // 地面の予告円。fill が 0→1 で広がり、1 で発動。
  marker(pos, radius, dur, color = 0xff3020) {
    const g = new THREE.Group();
    const fill = new THREE.Mesh(markerGeo, new THREE.MeshBasicMaterial({ color: hot(color, 1.5), transparent: true, opacity: 0.28, depthWrite: false, toneMapped: false }));
    const ring = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ color: hot(color, 2), transparent: true, opacity: 0.85, depthWrite: false, toneMapped: false }));
    g.add(fill, ring);
    g.position.set(pos.x, 0.15, pos.z);
    ring.scale.setScalar(radius);
    fill.scale.setScalar(0.01);
    this.scene.add(g);
    const t = { obj: g, life: dur, max: dur, update: (k) => { fill.scale.setScalar(Math.max(0.01, radius * k)); ring.material.opacity = 0.5 + 0.4 * Math.sin(k * 30); } };
    this.temps.push(t);
    return t;
  }
  // 地面の帯（突進やビームの予告）
  lane(a, b, width, dur, color = 0xff3020) {
    const m = new THREE.Mesh(unitBox, new THREE.MeshBasicMaterial({ color: hot(color, 1.5), transparent: true, opacity: 0.3, depthWrite: false, toneMapped: false }));
    const len = Math.hypot(b.x - a.x, b.z - a.z);
    m.position.set((a.x + b.x) / 2, 0.12, (a.z + b.z) / 2);
    m.rotation.y = Math.atan2(b.x - a.x, b.z - a.z);
    m.scale.set(width, 0.05, len);
    this.scene.add(m);
    const t = { obj: m, life: dur, max: dur, update: (k) => { m.material.opacity = 0.18 + 0.25 * k + 0.1 * Math.sin(k * 40); } };
    this.temps.push(t);
    return t;
  }
  // 2 点を結ぶ光の棒（ビーム、照準線）
  beamMesh(color, thickness) {
    const m = new THREE.Mesh(unitBox, new THREE.MeshBasicMaterial({ color: hot(color), transparent: true, opacity: 0.9, depthWrite: false, toneMapped: false, blending: THREE.AdditiveBlending }));
    m.userData.th = thickness;
    this.scene.add(m);
    return m;
  }
  setBeam(m, a, b, thickness = m.userData.th) {
    const u = m.material.uniforms;
    if (u?.from) { u.from.value.copy(a); u.to.value.copy(b); u.width.value = thickness; u.repeat.value.x = a.distanceTo(b) / 26; return; }
    const len = a.distanceTo(b);
    m.position.addVectors(a, b).multiplyScalar(0.5);
    m.lookAt(b);
    m.scale.set(thickness, thickness, len);
  }
  // ブレードの斬撃の弧。side で振る向きが変わる
  slash(pos, yaw, side = 1) {
    const m = new THREE.Mesh(slashGeo, new THREE.MeshBasicMaterial({ color: hot(0x90f4ff, 3), transparent: true, opacity: 0.9, side: THREE.DoubleSide, depthWrite: false, toneMapped: false, blending: THREE.AdditiveBlending }));
    m.position.copy(pos);
    m.rotation.set(-Math.PI / 2 + side * 0.5, 0, 0);
    const g = new THREE.Group();
    g.position.copy(pos);
    g.rotation.y = yaw;
    m.position.set(0, 0, -1.5);
    m.rotation.set(-Math.PI / 2, side * 0.45, Math.PI / 2);
    g.add(m);
    this.scene.add(g);
    this.temps.push({ obj: g, life: 0.18, max: 0.18, update: (k) => { m.material.opacity = 0.9 * (1 - k); m.scale.setScalar(0.8 + k * 0.5); m.rotation.z = Math.PI / 2 - side * k * 1.2; } });
  }
  // ビームの本体（絵の光が流れる）。setBeam で両端と太さを決める
  beamSprite(color) { const m = beamSprite(color); this.scene.add(m); return m; }
  // 地面を広がる衝撃波と、地を走る斬撃の見た目
  shockwave(color) { const g = shockwave(color); this.scene.add(g); return g; }
  slashWave(color) { const g = slashWave(color); this.scene.add(g); return g; }
  // 役目を終えた光を、少しの間しぼませてから消す
  fadeOut(obj, dur, update) { this.temps.push({ obj, life: dur, max: dur, update }); }
  remove(obj) {
    this.scene.remove(obj);
    obj.traverse?.((o) => { if (o.material && o.material !== this.debris[0]?.m.material) o.material.dispose?.(); });
  }

  update(dt) {
    this.sprites.update(dt);
    this.flashI *= Math.exp(-dt * 12);
    this.flash.intensity = this.flashI;
    for (let i = this.temps.length - 1; i >= 0; i--) {
      const t = this.temps[i];
      t.life -= dt;
      if (t.life <= 0 || t.dead) { this.remove(t.obj); this.temps.splice(i, 1); continue; }
      t.update?.(1 - t.life / t.max);
    }
    for (const d of this.debris) {
      if (d.life <= 0) continue;
      d.life -= dt;
      d.vel.y -= 30 * dt;
      d.m.position.addScaledVector(d.vel, dt);
      d.m.rotation.x += d.spin.x * dt; d.m.rotation.y += d.spin.y * dt; d.m.rotation.z += d.spin.z * dt;
      if (d.m.position.y < 0.3) { d.m.position.y = 0.3; d.vel.y *= -0.3; d.vel.x *= 0.6; d.vel.z *= 0.6; d.spin.multiplyScalar(0.6); }
      if (d.life <= 0) d.m.visible = false;
    }
  }
  clear() {
    for (const t of this.temps) this.remove(t.obj);
    this.temps.length = 0;
    this.sprites.clear();
    for (const d of this.debris) { d.life = 0; d.m.visible = false; }
    this.flashI = 0;
  }
}
