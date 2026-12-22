import * as THREE from 'three';
import { segSphere, distPointSeg, rand, glow, hot } from './util.js';

const tmpA = new THREE.Vector3();
const tmpB = new THREE.Vector3();

// 撃てるもの（ボスの部位、ドローン、シールド）の共通部分。
// colliders は {obj, off, r}。off と r は obj の座標での値で、毎フレーム world の位置 wp と半径 r に直す（ボスを拡大しても合うように）。
export class Hittable {
  constructor(o) {
    this.name = o.name;
    this.label = o.label ?? o.name;
    this.colliders = o.colliders.map((c) => ({ obj: c.obj, off: c.off ?? new THREE.Vector3(), r0: c.r, r: c.r, wp: new THREE.Vector3() }));
    this.maxHp = this.hp = o.hp ?? 100;
    this.armor = o.armor ?? 1;
    this.solid = o.solid ?? true;
    this.enabled = true;
  }
  get active() { return this.enabled && this.hp > 0; }
  updateWorld() {
    for (const c of this.colliders) {
      c.obj.updateWorldMatrix(true, false);
      c.wp.copy(c.off).applyMatrix4(c.obj.matrixWorld);
      c.r = c.r0 * c.obj.matrixWorld.getMaxScaleOnAxis();
    }
  }
  // 戻り値: 実際に通ったダメージ
  hit(dmg, point, dir) { this.hp -= dmg; return dmg; }
}

// 光る弾
const orbGeo = new THREE.SphereGeometry(1, 10, 8);
const tracerGeo = new THREE.BoxGeometry(1, 1, 1);

export class Combat {
  constructor(G) {
    this.G = G;
    this.shots = [];   // 自機の弾
    this.hazards = []; // 敵の攻撃
    this.timers = [];
    this.pickups = [];
    this.tracerMat = new THREE.MeshBasicMaterial({ color: hot(0xfff0a0, 4), toneMapped: false });
    this.missileMat = new THREE.MeshBasicMaterial({ color: hot(0xffffff, 4), toneMapped: false });
  }

  get targets() { return this.G.boss ? this.G.boss.hittables() : []; }

  // 線分に最初に当たる標的
  sweep(p0, p1, ignoreNonSolid = false) {
    let best = null;
    for (const h of this.targets) {
      if (!h.active) continue;
      if (ignoreNonSolid && !h.solid) continue;
      for (const c of h.colliders) {
        const t = segSphere(p0, p1, c.wp, c.r);
        if (t >= 0 && (!best || t < best.t)) best = { t, target: h, collider: c };
      }
    }
    if (best) best.point = new THREE.Vector3().lerpVectors(p0, p1, best.t);
    return best;
  }

  after(t, fn) { this.timers.push({ t, fn }); }

  // ---- 自機の弾 ----
  fireBullet(from, to, dmg) {
    const dir = tmpA.subVectors(to, from).normalize();
    const m = new THREE.Mesh(tracerGeo, this.tracerMat);
    m.scale.set(0.18, 0.18, 4);
    m.position.copy(from);
    m.lookAt(to);
    this.G.scene.add(m);
    this.shots.push({ kind: 'bullet', pos: from.clone(), vel: dir.clone().multiplyScalar(260), life: 1.6, dmg, mesh: m });
  }
  fireMissile(from, dir, target, collider, dmg) {
    const m = new THREE.Mesh(tracerGeo, this.missileMat);
    m.scale.set(0.35, 0.35, 1.6);
    m.position.copy(from);
    this.G.scene.add(m);
    this.shots.push({ kind: 'missile', pos: from.clone(), vel: dir.clone().multiplyScalar(30), life: 5, dmg, mesh: m, target, collider, age: 0 });
  }

  // ---- 敵の攻撃 ----
  // 弾（直進または放物線）。blast > 0 なら着弾で爆発
  shell(o) {
    const mesh = new THREE.Mesh(orbGeo, glow(o.color ?? 0xff4020));
    mesh.scale.setScalar(o.r ?? 0.6);
    mesh.position.copy(o.pos);
    this.G.scene.add(mesh);
    const h = {
      type: 'shell', pos: o.pos.clone(), vel: o.vel.clone(), grav: o.grav ?? 0, r: o.r ?? 0.6, dmg: o.dmg ?? 10,
      blast: o.blast ?? 0, life: o.life ?? 6, mesh, trail: o.trail, marker: o.marker, size: o.size ?? 1,
      ground: o.ground ?? 0, onLand: o.onLand,
    };
    this.hazards.push(h);
    return h;
  }
  // 地面を広がる衝撃波。ジャンプで越えられる
  ring(o) {
    const mesh = this.G.fx.ringMesh(o.color ?? 0xffb070);
    const h = { type: 'ring', c: o.pos.clone(), r: o.r0 ?? 1, speed: o.speed ?? 30, maxR: o.maxR ?? 45, height: o.height ?? 2.2, dmg: o.dmg ?? 18, mesh, hit: false };
    this.hazards.push(h);
    return h;
  }
  // ビーム。warn 秒の予告のあと fire 秒照射。ends(t) が [始点, 終点] を返す
  beam(o) {
    const warnMesh = this.G.fx.beamMesh(o.warnColor ?? 0xff2020, 0.15);
    const fireMesh = this.G.fx.beamMesh(o.color ?? 0xff60c0, o.width ?? 1.5);
    fireMesh.visible = false;
    const h = { type: 'beam', t: 0, warn: o.warn ?? 1, fire: o.fire ?? 1, ends: o.ends, width: o.width ?? 1.5, dmg: o.dmg ?? 20, warnMesh, fireMesh, sounded: false, onFire: o.onFire };
    this.hazards.push(h);
    return h;
  }
  // 地面を走る三日月の斬撃。低いのでジャンプで越えられる
  wave(o) {
    const g = new THREE.Group();
    const m = new THREE.Mesh(new THREE.TorusGeometry(o.width / 2, 0.5, 6, 24, Math.PI), glow(o.color ?? 0x60f0ff, 0.85));
    m.rotation.x = -Math.PI / 2;
    m.scale.set(1, 1, 3);
    m.position.y = 1.2;
    g.add(m);
    g.position.copy(o.pos);
    g.rotation.y = Math.atan2(o.dir.x, o.dir.z) + Math.PI / 2;
    this.G.scene.add(g);
    const h = { type: 'wave', pos: o.pos.clone(), dir: o.dir.clone().setY(0).normalize(), speed: o.speed ?? 45, width: o.width ?? 14, height: o.height ?? 3, dmg: o.dmg ?? 20, life: o.life ?? 3, mesh: g, hit: false };
    this.hazards.push(h);
    return h;
  }
  // 範囲攻撃の当たり判定（その瞬間だけ）
  burst(pos, radius, dmg, height = Infinity) {
    const p = this.G.player;
    const c = p.center;
    if (c.distanceTo(pos) < radius + p.radius && p.pos.y < pos.y + height) p.damage(dmg, pos);
  }

  pickup(pos) {
    const mesh = new THREE.Mesh(new THREE.OctahedronGeometry(1.1), glow(0x60ff90));
    mesh.position.copy(pos);
    this.G.scene.add(mesh);
    this.pickups.push({ pos: pos.clone(), vel: new THREE.Vector3(rand(-6, 6), 12, rand(-6, 6)), mesh, life: 25 });
  }

  update(dt) {
    const G = this.G;
    const fx = G.fx;
    for (let i = this.timers.length - 1; i >= 0; i--) {
      const t = this.timers[i];
      t.t -= dt;
      if (t.t <= 0) { this.timers.splice(i, 1); t.fn(); }
    }

    // 自機の弾
    for (let i = this.shots.length - 1; i >= 0; i--) {
      const s = this.shots[i];
      s.life -= dt;
      if (s.kind === 'missile') {
        s.age += dt;
        const speed = Math.min(95, 30 + s.age * 160);
        if (s.target && s.target.active && s.age > 0.18) {
          const want = tmpA.subVectors(s.collider.wp, s.pos).normalize().multiplyScalar(speed);
          s.vel.lerp(want, 1 - Math.exp(-dt * 7));
        }
        s.vel.setLength(speed);
        if (Math.random() < 0.8) fx.trail(s.pos, 0xffc080, 1.1);
        if (Math.random() < 0.3) fx.smoke(s.pos, 1.2, 0x9a9088, 0.8);
      }
      const p1 = tmpB.copy(s.pos).addScaledVector(s.vel, dt);
      const hit = this.sweep(s.pos, p1);
      if (hit) {
        G.onPlayerHit(hit.target, s.dmg, hit.point, s.vel, s.kind);
        this.killShot(i);
        continue;
      }
      if (p1.y < 0) {
        fx.sparks(p1.setY(0.2), 0xffd8a0, 3, 8, 0.4);
        if (s.kind === 'missile') { fx.explosion(p1, 0.4); G.sound.play('explode', 0.3); }
        this.killShot(i);
        continue;
      }
      s.pos.copy(p1);
      s.mesh.position.copy(s.pos);
      if (s.kind === 'missile') s.mesh.lookAt(tmpA.copy(s.pos).add(s.vel));
      if (s.life <= 0) this.killShot(i);
    }

    // 敵の攻撃
    const P = G.player;
    for (let i = this.hazards.length - 1; i >= 0; i--) {
      const h = this.hazards[i];
      let alive = true;
      if (h.type === 'shell') {
        h.life -= dt;
        h.vel.y -= h.grav * dt;
        const p1 = tmpB.copy(h.pos).addScaledVector(h.vel, dt);
        if (h.trail) fx.trail(h.pos, h.trail, h.r * 2.2);
        if (segSphere(h.pos, p1, P.center, P.radius + h.r) >= 0 && !P.dead) {
          P.damage(h.dmg, h.pos);
          if (h.blast) { fx.explosion(p1, h.size * 0.6); G.sound.play('explode', 0.4); }
          else fx.sparks(p1, 0xff8060, 5);
          alive = false;
        } else if (p1.y <= h.ground) {
          p1.y = Math.max(p1.y, 0.3);
          if (h.blast) {
            fx.explosion(p1, h.size);
            G.sound.play('explode', h.size * 0.6);
            this.burst(p1, h.blast, h.dmg);
            G.addShake(0.12 * h.size, p1);
          } else fx.sparks(p1, 0xff8060, 3, 8);
          h.onLand?.(p1);
          alive = false;
        } else {
          h.pos.copy(p1);
          h.mesh.position.copy(p1);
        }
        if (h.life <= 0) alive = false;
        if (!alive) { G.scene.remove(h.mesh); h.mesh.material.dispose(); if (h.marker) h.marker.dead = true; }
      } else if (h.type === 'ring') {
        h.r += h.speed * dt;
        h.mesh.position.set(h.c.x, h.height / 2, h.c.z);
        h.mesh.scale.set(h.r, h.height, h.r);
        h.mesh.material.opacity = 0.8 * (1 - h.r / h.maxR);
        const d = Math.hypot(P.pos.x - h.c.x, P.pos.z - h.c.z);
        if (!h.hit && Math.abs(d - h.r) < 2 && P.pos.y < h.height) { P.damage(h.dmg, h.c); h.hit = true; }
        if (Math.random() < 0.6) {
          const a = rand(0, Math.PI * 2);
          fx.smoke(tmpA.set(h.c.x + Math.sin(a) * h.r, 0.5, h.c.z + Math.cos(a) * h.r), 3, 0x8a7458, 1);
        }
        if (h.r >= h.maxR) { alive = false; fx.remove(h.mesh); }
      } else if (h.type === 'beam') {
        h.t += dt;
        const [a, b] = h.ends(h.t);
        if (h.t < h.warn) {
          fx.setBeam(h.warnMesh, a, b);
          h.warnMesh.material.opacity = 0.4 + 0.4 * Math.sin(h.t * 40);
        } else {
          if (!h.sounded) { h.sounded = true; G.sound.play('beam', h.fire); h.onFire?.(); }
          h.warnMesh.visible = false;
          h.fireMesh.visible = true;
          const k = (h.t - h.warn) / h.fire;
          fx.setBeam(h.fireMesh, a, b, h.width * (k < 0.15 ? k / 0.15 : k > 0.85 ? (1 - k) / 0.15 : 1));
          if (distPointSeg(P.center, a, b) < h.width * 0.6 + P.radius) P.damage(h.dmg, a);
          if (b.y < 1 && Math.random() < 0.7) { fx.sparks(b, 0xff80d0, 2, 10); fx.smoke(b, 2, 0x50304a, 0.7); }
          if (h.t > h.warn + h.fire) alive = false;
        }
        if (!alive) { fx.remove(h.warnMesh); fx.remove(h.fireMesh); }
      } else if (h.type === 'wave') {
        h.life -= dt;
        h.pos.addScaledVector(h.dir, h.speed * dt);
        h.mesh.position.copy(h.pos);
        const rel = tmpA.subVectors(P.pos, h.pos);
        const along = rel.dot(h.dir);
        const side = Math.abs(rel.x * h.dir.z - rel.z * h.dir.x);
        if (!h.hit && Math.abs(along) < 2.5 && side < h.width / 2 && P.pos.y < h.height) { P.damage(h.dmg, h.pos); h.hit = true; }
        if (Math.random() < 0.5) fx.sparks(tmpA.copy(h.pos).setY(0.5), 0x80f0ff, 1, 6);
        if (h.life <= 0) { alive = false; G.scene.remove(h.mesh); }
      } else if (h.type === 'custom') {
        alive = h.update(dt) !== false;
      }
      if (!alive) this.hazards.splice(i, 1);
    }

    // 回復アイテム
    for (let i = this.pickups.length - 1; i >= 0; i--) {
      const k = this.pickups[i];
      k.life -= dt;
      k.vel.y -= 25 * dt;
      k.pos.addScaledVector(k.vel, dt);
      if (k.pos.y < 1.2) { k.pos.y = 1.2; k.vel.set(0, 0, 0); }
      k.mesh.position.copy(k.pos);
      k.mesh.position.y += Math.sin(G.time * 3 + i) * 0.3;
      k.mesh.rotation.y += dt * 2;
      if (k.pos.distanceTo(P.center) < 5 && !P.dead) {
        P.heal(20);
        G.sound.play('pickup');
        fx.sparks(k.pos, 0x80ffa0, 12, 10);
        k.life = 0;
      }
      if (k.life <= 0) { G.scene.remove(k.mesh); this.pickups.splice(i, 1); }
    }
  }

  killShot(i) {
    const s = this.shots[i];
    this.G.scene.remove(s.mesh);
    this.shots.splice(i, 1);
  }

  clear() {
    for (const s of this.shots) this.G.scene.remove(s.mesh);
    for (const h of this.hazards) {
      if (h.mesh) this.G.scene.remove(h.mesh);
      if (h.warnMesh) { this.G.scene.remove(h.warnMesh); this.G.scene.remove(h.fireMesh); }
      h.dispose?.();
    }
    for (const k of this.pickups) this.G.scene.remove(k.mesh);
    this.shots.length = this.hazards.length = this.timers.length = this.pickups.length = 0;
  }
}
