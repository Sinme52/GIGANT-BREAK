import * as THREE from 'three';
import { rand, glowTexture, hot } from './util.js';

// 火花・炎・煙はスプライトを使い回す（object pooling）。
class SpritePool {
  constructor(scene, n, blending) {
    this.items = [];
    for (let i = 0; i < n; i++) {
      const m = new THREE.SpriteMaterial({ map: glowTexture(), blending, transparent: true, depthWrite: false, toneMapped: blending !== THREE.AdditiveBlending ? true : false });
      const s = new THREE.Sprite(m);
      s.visible = false;
      scene.add(s);
      this.gain = blending === THREE.AdditiveBlending ? 2.2 : 1;
      this.items.push({ s, vel: new THREE.Vector3(), life: 0, max: 1, s0: 1, s1: 1, grav: 0, drag: 0, alpha: 1 });
    }
    this.i = 0;
  }
  get() {
    // 空きがなければいちばん古いものを上書きする
    for (let k = 0; k < this.items.length; k++) {
      const it = this.items[(this.i + k) % this.items.length];
      if (it.life <= 0) { this.i = (this.i + k + 1) % this.items.length; return it; }
    }
    const it = this.items[this.i];
    this.i = (this.i + 1) % this.items.length;
    return it;
  }
  update(dt) {
    for (const it of this.items) {
      if (it.life <= 0) continue;
      it.life -= dt;
      if (it.life <= 0) { it.s.visible = false; continue; }
      const k = 1 - it.life / it.max;
      it.vel.y -= it.grav * dt;
      it.vel.multiplyScalar(Math.exp(-it.drag * dt));
      it.s.position.addScaledVector(it.vel, dt);
      const sc = it.s0 + (it.s1 - it.s0) * k;
      it.s.scale.set(sc, sc, sc);
      it.s.material.opacity = it.alpha * (1 - k) * (k < 0.1 ? k * 10 : 1);
    }
  }
}

const markerGeo = new THREE.CircleGeometry(1, 40).rotateX(-Math.PI / 2);
const ringGeo = new THREE.RingGeometry(0.92, 1, 48).rotateX(-Math.PI / 2);
const unitBox = new THREE.BoxGeometry(1, 1, 1);
// 斬撃の弧（半円の帯）
const slashGeo = new THREE.RingGeometry(2.2, 3.4, 32, 1, -Math.PI * 0.45, Math.PI * 0.9);

export class FX {
  constructor(scene) {
    this.scene = scene;
    this.add = new SpritePool(scene, 420, THREE.AdditiveBlending);
    this.norm = new SpritePool(scene, 260, THREE.NormalBlending);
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

  particle(pool, pos, o) {
    const it = pool.get();
    it.s.position.copy(pos);
    it.vel.set(o.vx ?? 0, o.vy ?? 0, o.vz ?? 0);
    it.life = it.max = o.life ?? 0.5;
    it.s0 = o.s0 ?? 1; it.s1 = o.s1 ?? it.s0;
    it.grav = o.grav ?? 0; it.drag = o.drag ?? 0;
    it.alpha = o.alpha ?? 1;
    it.s.material.color.set(o.color ?? 0xffffff).multiplyScalar(pool.gain);
    it.s.material.opacity = 0;
    it.s.visible = true;
    it.s.scale.setScalar(it.s0);
  }

  sparks(pos, color = 0xffd080, n = 6, speed = 18, size = 0.5) {
    for (let i = 0; i < n; i++) {
      this.particle(this.add, pos, {
        vx: rand(-1, 1) * speed, vy: rand(-0.3, 1) * speed, vz: rand(-1, 1) * speed,
        life: rand(0.15, 0.35), s0: size, s1: size * 0.2, grav: 25, drag: 3, color,
      });
    }
  }
  muzzle(pos, color = 0xffe0a0) {
    this.particle(this.add, pos, { life: 0.06, s0: 1.6, s1: 0.8, color });
  }
  smoke(pos, size = 3, color = 0x3a342e, life = 1.6) {
    this.particle(this.norm, pos, {
      vx: rand(-1.5, 1.5), vy: rand(2, 5), vz: rand(-1.5, 1.5),
      life: life * rand(0.7, 1.2), s0: size * 0.5, s1: size * 1.8, drag: 0.6, color, alpha: 0.55,
    });
  }
  trail(pos, color = 0xffb060, size = 0.9) {
    this.particle(this.add, pos, { life: 0.25, s0: size, s1: 0.1, color });
  }
  explosion(pos, size = 1) {
    const n = Math.round(10 + size * 10);
    for (let i = 0; i < n; i++) {
      const sp = 6 + size * 8;
      this.particle(this.add, pos, {
        vx: rand(-1, 1) * sp, vy: rand(-0.4, 1.2) * sp, vz: rand(-1, 1) * sp,
        life: rand(0.3, 0.7), s0: 2 + size * 2.5, s1: 0.6, drag: 3, color: i % 3 ? 0xff8a30 : 0xffe080,
      });
    }
    for (let i = 0; i < 4 + size * 4; i++) this.smoke(pos.clone().add(new THREE.Vector3(rand(-1, 1) * size * 2, rand(0, 2) * size, rand(-1, 1) * size * 2)), 3 + size * 3);
    this.sparks(pos, 0xffd080, Math.round(6 + size * 6), 20 + size * 10, 0.7);
    this.flash.position.copy(pos);
    this.flashI = Math.max(this.flashI, 40 * size + 20);
    this.flash.distance = 30 + size * 40;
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
  // 地面を広がる衝撃波の見た目
  ringMesh(color = 0xffb070) {
    const geo = new THREE.CylinderGeometry(1, 1, 1, 48, 1, true);
    const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: hot(color), transparent: true, opacity: 0.7, side: THREE.DoubleSide, depthWrite: false, toneMapped: false, blending: THREE.AdditiveBlending }));
    this.scene.add(m);
    return m;
  }
  remove(obj) {
    this.scene.remove(obj);
    obj.traverse?.((o) => { if (o.material && o.material !== this.debris[0]?.m.material) o.material.dispose?.(); });
  }

  update(dt) {
    this.add.update(dt);
    this.norm.update(dt);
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
    for (const it of [...this.add.items, ...this.norm.items]) { it.life = 0; it.s.visible = false; }
    for (const d of this.debris) { d.life = 0; d.m.visible = false; }
    this.flashI = 0;
  }
}
