import * as THREE from 'three';
import { segSphere, distPointSeg, rand, glow, hot } from './util.js';

const tmpA = new THREE.Vector3();
const tmpB = new THREE.Vector3();
const tmpC = new THREE.Vector3();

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

// 敵の弾の絵。当たり判定の球（半径 r）より光がひと回り大きく見えるように重ねる
//   fire 炎をまとった砲弾 / tracer 細い曳光弾 / plasma 電撃をまとった光の弾 / rock 焼けた岩
function shellArt(fx, h) {
  const { pos, vel, r, color } = h;
  const tail = (art, len, width, gain) => {
    const a = fx.sprite(pos, { art, axis: vel, s0: width, stretch: len / width, color, gain });
    a.back = len * 0.36; // 絵の頭（右寄り）を弾の中心に合わせるため、後ろへずらす
    return a;
  };
  if (h.look === 'tracer') return [
    tail('tracer', r * 18, r * 7, 5),
    fx.sprite(pos, { art: 'glow', s0: r * 5, color, gain: 2.2, alpha: 0.8 }),
  ];
  if (h.look === 'feather') return [   // ラプターの刃の羽根
    fx.featherMesh(pos, r * 5.5),
    tail('fireTail', r * 12, r * 4.5, 2.6),
    fx.sprite(pos, { art: 'glow', s0: r * 5, color, gain: 1.4, alpha: 0.6 }),
  ];
  if (h.look === 'rock') return [
    fx.sprite(pos, { art: 'rock', s0: r * 4.4, color: 0xff6a18, gain: 1.7, rot: rand(0, 6.28), spin: rand(3, 6) * (Math.random() < 0.5 ? 1 : -1) }),
    fx.sprite(pos, { art: 'glow', s0: r * 6, color: 0xff7a20, gain: 1, alpha: 0.5 }),
  ];
  if (h.look === 'plasma') return [
    tail('plasmaTail', r * 13, r * 6.5, 2.8),
    fx.sprite(pos, { art: 'orb', s0: r * 5.6, color, gain: 3.6, cover: 0.75, rot: rand(0, 6.28), spin: 7 }),
    fx.sprite(pos, { art: 'glow', s0: r * 7, color, gain: 1.2, alpha: 0.5 }),
  ];
  return [
    tail('fireTail', r * 15, r * 7, 3.2),
    fx.sprite(pos, { art: 'fireball', s0: r * 5.6, color, gain: 3.6, cover: 0.75, rot: rand(0, 6.28), spin: 5 }),
    fx.sprite(pos, { art: 'glow', s0: r * 8, color, gain: 1.2, alpha: 0.5 }),
  ];
}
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
  // 弾（直進または放物線）。blast > 0 なら着弾で爆発。look で絵を選ぶ
  shell(o) {
    const h = {
      type: 'shell', pos: o.pos.clone(), vel: o.vel.clone(), grav: o.grav ?? 0, r: o.r ?? 0.6, dmg: o.dmg ?? 10,
      blast: o.blast ?? 0, life: o.life ?? 6, trail: o.trail, marker: o.marker, size: o.size ?? 1,
      ground: o.ground ?? 0, onLand: o.onLand, home: o.home, age: 0, color: o.color ?? 0xff4020, look: o.look ?? 'fire', puffT: 0,
    };
    h.art = shellArt(this.G.fx, h);
    this.hazards.push(h);
    return h;
  }
  // 弾の絵を当たった所の爆発の種類に対応させる
  shellBoom(h, pos, size) {
    this.G.fx.explosion(pos, size, h.look === 'plasma' ? 'plasma' : h.look === 'rock' ? 'rock' : 'fire', h.color);
  }
  // 爆発しない弾が当たった所の、小さな閃光
  shellHit(h, pos) {
    const fx = this.G.fx;
    fx.sprite(pos, { art: h.look === 'plasma' ? 'orb' : 'muzzle', life: 0.16, s0: h.r * 5, s1: h.r * 10, ease: 2, rot: rand(0, 6.28), color: h.color, gain: 3 });
    fx.sparks(pos, h.color, 4, 14, 0.4);
  }
  dropShell(h) {
    for (const a of h.art) a.remove();
    if (h.marker) h.marker.dead = true;
  }
  // 地面を広がる衝撃波。ジャンプで越えられる
  ring(o) {
    const color = o.color ?? 0xffa050;
    const mesh = this.G.fx.shockwave(color);
    const h = { type: 'ring', c: o.pos.clone(), r: o.r0 ?? 1, speed: o.speed ?? 30, maxR: o.maxR ?? 45, height: o.height ?? 2.2, dmg: o.dmg ?? 18, mesh, color, hit: false };
    this.hazards.push(h);
    return h;
  }
  // ビーム。warn 秒の予告のあと fire 秒照射。ends(t) が [始点, 終点] を返す
  beam(o) {
    const color = o.color ?? 0xff60c0;
    const warnMesh = this.G.fx.beamMesh(o.warnColor ?? 0xff2020, 0.15);
    const fireMesh = this.G.fx.beamSprite(color);
    fireMesh.visible = false;
    const h = { type: 'beam', t: 0, warn: o.warn ?? 1, fire: o.fire ?? 1, ends: o.ends, width: o.width ?? 1.5, dmg: o.dmg ?? 20, warnMesh, fireMesh, color, sounded: false, onFire: o.onFire };
    this.hazards.push(h);
    return h;
  }
  // 地面を走る三日月の斬撃。低いのでジャンプで越えられる
  wave(o) {
    const color = o.color ?? 0x40d0ff;
    const w = o.width ?? 14, height = o.height ?? 3;
    const g = this.G.fx.slashWave(color);
    const { blade, wall } = g.userData;
    // 絵の三日月は上が進む側なので半回転して +Z に向ける
    blade.rotation.y = Math.PI;
    blade.scale.set(w * 1.25, 1, w * 0.72);
    blade.position.set(0, 0.9, -w * 0.2);
    wall.scale.set(w * 0.55, height * 1.5, w * 0.38);
    wall.position.set(0, 0, -w * 0.3);
    g.position.copy(o.pos);
    g.rotation.y = Math.atan2(o.dir.x, o.dir.z);
    const h = { type: 'wave', pos: o.pos.clone(), dir: o.dir.clone().setY(0).normalize(), speed: o.speed ?? 45, width: w, height, dmg: o.dmg ?? 20, life: o.life ?? 3, mesh: g, color, hit: false };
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
        // 追尾: 1 秒に turn ラジアンまで曲がる。相手が minY より低いと low 倍しか曲がれない
        h.age += dt;
        if (h.home && h.age < h.home.time && !P.dead) {
          const sp = h.vel.length(), dir = tmpA.copy(h.vel).divideScalar(sp), want = tmpC.subVectors(P.center, h.pos).normalize();
          const ang = dir.angleTo(want), max = h.home.turn * (P.pos.y < h.home.minY ? h.home.low : 1) * dt;
          if (ang > 1e-4) h.vel.copy(dir.lerp(want, Math.min(1, max / ang)).normalize().multiplyScalar(sp));
        }
        const p1 = tmpB.copy(h.pos).addScaledVector(h.vel, dt);
        if (h.trail) {
          fx.trail(h.pos, h.look === 'rock' ? 0xff8030 : h.trail, h.r * 2.2);
          // 煙の尾（光の弾には付けない）
          h.puffT -= dt;
          if (h.puffT <= 0 && h.look !== 'plasma') { h.puffT = 0.045; fx.smoke(h.pos, h.r * 2.6, h.look === 'rock' ? 0x9a8466 : 0x4a423a, 0.8); }
        }
        if (segSphere(h.pos, p1, P.center, P.radius + h.r) >= 0 && !P.dead) {
          P.damage(h.dmg, h.pos);
          if (h.blast) { this.shellBoom(h, p1, h.size * 0.6); G.sound.play('explode', 0.4); }
          else this.shellHit(h, p1);
          alive = false;
        } else if (p1.y <= h.ground) {
          p1.y = Math.max(p1.y, 0.3);
          if (h.blast) {
            this.shellBoom(h, p1, h.size);
            G.sound.play('explode', h.size * 0.6);
            this.burst(p1, h.blast, h.dmg);
            G.addShake(0.12 * h.size, p1);
          } else this.shellHit(h, p1);
          h.onLand?.(p1);
          alive = false;
        } else {
          h.pos.copy(p1);
          for (const a of h.art) {
            a.position.copy(p1);
            if (a.isMesh && a.userData.aim) a.lookAt(tmpA.copy(p1).add(h.vel));
            if (a.back) { a.axis.copy(h.vel).normalize(); a.position.addScaledVector(a.axis, -a.back); }
          }
        }
        if (h.life <= 0) alive = false;
        if (!alive) this.dropShell(h);
      } else if (h.type === 'ring') {
        h.r += h.speed * dt;
        const { wall, ring } = h.mesh.userData;
        const fade = Math.min(1, 2.2 * (1 - h.r / h.maxR));
        h.mesh.position.set(h.c.x, 0, h.c.z);
        wall.scale.set(h.r, h.height * 1.9, h.r);
        ring.scale.set(h.r * 2.9, 1, h.r * 2.9); // 絵の輪は枠の約 7 割の大きさ
        ring.position.y = 0.3;
        wall.material.uniforms.opacity.value = fade;
        ring.material.uniforms.opacity.value = fade * 0.8;
        wall.userData.tick(dt);
        const d = Math.hypot(P.pos.x - h.c.x, P.pos.z - h.c.z);
        if (!h.hit && Math.abs(d - h.r) < 2 && P.pos.y < h.height) { P.damage(h.dmg, h.c); h.hit = true; }
        if (Math.random() < 0.6) {
          const a = rand(0, Math.PI * 2);
          fx.smoke(tmpA.set(h.c.x + Math.sin(a) * h.r, 0.8, h.c.z + Math.cos(a) * h.r), 3.5, 0x9a8466, 1);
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
          // 絵の光の芯は枠の 3 割ほどなので、当たる太さより大きめに描く
          const w = h.width * 3.6;
          fx.setBeam(h.fireMesh, a, b, w * (0.92 + 0.08 * Math.sin(h.t * 50)) * Math.min(1, 0.4 + k * 6));
          h.fireMesh.userData.tick(dt);
          fx.sprite(a, { art: 'muzzle', life: 0.08, s0: w * 0.9, s1: w * 1.2, rot: rand(0, 6.28), color: h.color, gain: 3 });
          fx.sprite(b, { art: 'glow', life: 0.1, s0: w * 1.3, s1: w * 0.8, color: h.color, gain: 2, soft: 1.5 });
          if (b.y < 1 && Math.random() < 0.5) fx.sprite(b, { anim: 'plasma', life: 0.35, s0: w * 0.8, s1: w * 1.5, rot: rand(0, 6.28), color: h.color, gain: 2.6, soft: 1.5 });
          if (distPointSeg(P.center, a, b) < h.width * 0.6 + P.radius) P.damage(h.dmg, a);
          if (b.y < 1 && Math.random() < 0.7) { fx.sparks(b, h.color, 2, 14, 0.6); fx.smoke(b, 2.5, 0x50463c, 0.8); }
          if (h.t > h.warn + h.fire) alive = false;
        }
        if (!alive) {
          fx.remove(h.warnMesh);
          const u = h.fireMesh.material.uniforms, w0 = u.width.value;
          fx.fadeOut(h.fireMesh, 0.22, (k) => { u.opacity.value = 1 - k; u.width.value = w0 * (1 - k * 0.7); });
        }
      } else if (h.type === 'wave') {
        h.life -= dt;
        h.pos.addScaledVector(h.dir, h.speed * dt);
        h.mesh.position.copy(h.pos);
        const rel = tmpA.subVectors(P.pos, h.pos);
        const along = rel.dot(h.dir);
        const side = Math.abs(rel.x * h.dir.z - rel.z * h.dir.x);
        if (!h.hit && Math.abs(along) < 2.5 && side < h.width / 2 && P.pos.y < h.height) { P.damage(h.dmg, h.pos); h.hit = true; }
        h.mesh.userData.wall.userData.tick(dt);
        const off = rand(-0.5, 0.5) * h.width;
        tmpA.set(h.pos.x + h.dir.z * off, 0.6, h.pos.z - h.dir.x * off);
        fx.sparks(tmpA, h.color, 1, 9, 0.6);
        if (Math.random() < 0.5) fx.smoke(tmpA, 2.6, 0x9a8466, 0.9);
        if (Math.random() < 0.3) fx.sprite(tmpA, { art: 'bolt', life: 0.14, s0: 5, s1: 7, rot: rand(0, 6.28), color: h.color, gain: 3 });
        if (h.life <= 0) {
          alive = false;
          const { blade, wall } = h.mesh.userData;
          fx.fadeOut(h.mesh, 0.25, (k) => { blade.material.uniforms.opacity.value = wall.material.uniforms.opacity.value = 1 - k; });
        }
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
      if (h.type === 'shell') this.dropShell(h);
      if (h.mesh) this.G.fx.remove(h.mesh);
      if (h.warnMesh) { this.G.fx.remove(h.warnMesh); this.G.fx.remove(h.fireMesh); }
      h.dispose?.();
    }
    for (const k of this.pickups) this.G.scene.remove(k.mesh);
    this.shots.length = this.hazards.length = this.timers.length = this.pickups.length = 0;
  }
}
