import * as THREE from 'three';
import { clamp, damp, mat, glow, box, cyl, group, sphere, approachAngle, rand } from './util.js';
import { ARENA_R } from './world.js';

// 調整用の数値（遊びながら変える前提）
export const P = {
  MAX_SPEED: 17,
  ACCEL_TIME: 0.16,     // 最高速まで
  STOP_TIME: 0.1,       // 停止まで
  DASH_SPEED: 52,
  DASH_TIME: 0.24,
  DASH_COST: 22,
  DASH_IFRAME: 0.3,
  JUMP_V: 13,
  GRAVITY: 30,
  HOVER_ACCEL: 46,
  HOVER_MAX_UP: 11,
  HOVER_COST: 26,       // 毎秒
  EN_REGEN: 38,
  EN_REGEN_AIR: 8,
  EN_DELAY: 0.45,
  HIT_IFRAME: 0.8,
  RIFLE_RATE: 0.085,
  RIFLE_DMG: 6,
  MISSILE_CD: 6.5,
  MISSILE_N: 6,
  MISSILE_DMG: 16,
  PILE_CD: 0.42,
  PILE_DMG: 38,
  LATCH_RANGE: 15,
  COYOTE: 0.12,
};

export class Player {
  constructor(G) {
    this.G = G;
    this.pos = new THREE.Vector3();
    this.vel = new THREE.Vector3();
    this.radius = 1.9;
    this._center = new THREE.Vector3();
    this.buildModel();
    G.scene.add(this.root);
    this.reset();
  }

  get center() { return this._center.set(this.pos.x, this.pos.y + 2.8, this.pos.z); }

  reset() {
    this.pos.set(0, 0, -70);
    this.vel.set(0, 0, 0);
    this.yaw = 0;
    this.hp = this.maxHp = 100;
    this.en = 100;
    this.enDelay = 0;
    this.iframe = 0;
    this.dashT = 0;
    this.dashCd = 0;
    this.dashDir = new THREE.Vector3();
    this.fireCd = 0;
    this.missileCd = 0;
    this.missileQueue = [];
    this.pileCd = 0;
    this.latched = null;
    this.dead = false;
    this.grounded = true;
    this.airT = 0;
    this.walkPhase = 0;
    this.root.visible = true;
  }

  buildModel() {
    const white = mat(0xd8dde0, { metalness: 0.45, roughness: 0.5 });
    const teal = mat(0x1d8a8a, { metalness: 0.4, roughness: 0.5 });
    const dark = mat(0x2a2e33, { metalness: 0.6, roughness: 0.6 });
    const eye = glow(0x80fff0);
    this.root = group(null);
    const body = this.body = group(this.root, 0, 0, 0);
    // 脚
    this.legs = [];
    for (const s of [-1, 1]) {
      const hip = group(body, s * 0.8, 2.3, 0);
      box(hip, 0.7, 1.4, 0.8, dark, 0, -0.6, 0);
      const knee = group(hip, 0, -1.3, 0.1);
      box(knee, 0.8, 1.2, 1.0, white, 0, -0.5, 0);
      const foot = box(knee, 1.0, 0.4, 1.6, teal, 0, -1.1, 0.2);
      const flame = new THREE.Mesh(new THREE.ConeGeometry(0.35, 1.6, 8), glow(0x60d0ff, 0.8));
      flame.rotation.x = Math.PI;
      flame.position.set(0, -2.1, 0);
      knee.add(flame);
      this.legs.push({ hip, knee, flame, foot });
    }
    // 胴と頭
    const torso = this.torso = group(body, 0, 2.6, 0);
    box(torso, 2.2, 1.6, 1.5, white, 0, 0.6, 0);
    box(torso, 1.6, 0.6, 1.2, dark, 0, -0.3, 0);
    box(torso, 2.4, 0.5, 1.2, teal, 0, 1.25, -0.1);
    const head = group(torso, 0, 1.75, 0.1);
    box(head, 0.9, 0.6, 1.0, white, 0, 0, 0);
    box(head, 0.7, 0.18, 0.1, eye, 0, 0.02, 0.52);
    box(head, 0.12, 0.7, 0.12, dark, 0.35, 0.45, -0.2);
    // 背中のスラスター
    this.backFlames = [];
    for (const s of [-1, 1]) {
      cyl(torso, 0.22, 0.3, 0.9, teal, s * 0.6, 0.6, -0.9, Math.PI / 2 + 0.4, 0, 0, 8);
      const f = new THREE.Mesh(new THREE.ConeGeometry(0.4, 2.2, 8), glow(0x60d0ff, 0.85));
      f.position.set(s * 0.6, 0.1, -1.6);
      f.rotation.x = -Math.PI / 2 - 0.4;
      torso.add(f);
      this.backFlames.push(f);
    }
    // 右腕のライフル
    const armR = this.armR = group(torso, -1.4, 0.8, 0);
    box(armR, 0.6, 0.6, 0.6, teal, 0, 0, 0);
    box(armR, 0.55, 0.55, 1.6, white, 0, -0.2, 0.6);
    box(armR, 0.35, 0.45, 2.6, dark, 0, -0.25, 1.8);
    this.muzzle = group(armR, 0, -0.25, 3.2);
    // 左肩のミサイルポッド
    const pod = group(torso, 1.35, 1.3, -0.1);
    box(pod, 0.9, 0.8, 1.6, teal, 0, 0, 0);
    for (let i = 0; i < 3; i++) box(pod, 0.18, 0.18, 0.1, dark, -0.25 + i * 0.25, 0.15, 0.8);
    this.podMuzzle = group(pod, 0, 0.2, 0.9);
    // 左腕のパイルバンカー
    const armL = this.armL = group(torso, 1.4, 0.5, 0);
    box(armL, 0.6, 0.6, 0.6, teal, 0, 0, 0);
    box(armL, 0.7, 0.7, 1.8, dark, 0, -0.3, 0.7);
    this.pile = cyl(armL, 0.18, 0.18, 2.0, white, 0, -0.3, 1.4, Math.PI / 2, 0, 0, 8);
    this.pile.userData.base = 1.4;
    this.root.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  }

  heal(n) { this.hp = Math.min(this.maxHp, this.hp + n); }

  damage(dmg, src) {
    if (this.dead || this.iframe > 0 || this.dashT > 0 || this.G.state !== 'battle') return false;
    this.G.stats.damageTaken += Math.min(dmg, this.hp);
    this.hp -= dmg;
    this.iframe = P.HIT_IFRAME;
    this.G.sound.play('hurt');
    this.G.addShake(0.45);
    this.G.ui.hurtFlash();
    if (src && !this.latched) {
      const k = new THREE.Vector3(this.pos.x - src.x, 0, this.pos.z - src.z);
      if (k.lengthSq() > 0.01) k.normalize().multiplyScalar(14);
      this.vel.x += k.x; this.vel.z += k.z;
      this.vel.y = Math.max(this.vel.y, 5);
    }
    this.G.boss?.onPlayerDamaged?.(dmg);
    if (this.hp <= 0) {
      this.hp = 0;
      this.dead = true;
      if (this.latched) this.unlatch(false);
      this.G.fx.explosion(this.center, 1.5);
      this.G.sound.play('explode', 1);
      this.root.visible = false;
      this.G.onPlayerDead();
    }
    return true;
  }

  latchTo(anchor) {
    this.latched = anchor;
    this.vel.set(0, 0, 0);
    this.G.sound.play('latch');
    this.G.addShake(0.2);
    this.G.stats.latches++;
  }
  unlatch(throwOff = true) {
    if (!this.latched) return;
    const a = this.latched;
    this.latched = null;
    if (throwOff) {
      const out = new THREE.Vector3(this.pos.x - a.boss.root.position.x, 0, this.pos.z - a.boss.root.position.z).normalize();
      this.vel.set(out.x * 30, 14, out.z * 30);
      this.iframe = Math.max(this.iframe, 0.6);
    } else {
      this.vel.set(0, 8, 0);
    }
  }

  update(dt, input, cam) {
    const G = this.G;
    if (this.dead) return;
    this.iframe = Math.max(0, this.iframe - dt);
    this.dashCd = Math.max(0, this.dashCd - dt);
    this.fireCd = Math.max(0, this.fireCd - dt);
    this.missileCd = Math.max(0, this.missileCd - dt);
    this.pileCd = Math.max(0, this.pileCd - dt);
    const controls = G.state === 'battle';

    // 移動の入力（カメラの向き基準）
    let mx = 0, mz = 0;
    if (controls) {
      if (input.isDown('KeyW')) mz += 1;
      if (input.isDown('KeyS')) mz -= 1;
      if (input.isDown('KeyA')) mx += 1;
      if (input.isDown('KeyD')) mx -= 1;
    }
    const cy = cam.yaw;
    const wish = new THREE.Vector3(
      Math.sin(cy) * mz + Math.cos(cy) * mx, 0,
      Math.cos(cy) * mz - Math.sin(cy) * mx,
    );
    if (wish.lengthSq() > 1) wish.normalize();

    if (this.latched) {
      this.updateLatched(dt, input);
    } else {
      // ダッシュ
      if (controls && (input.consume('ShiftLeft') || input.consume('ShiftRight')) && this.dashCd <= 0 && this.en >= P.DASH_COST * 0.5) {
        this.en = Math.max(0, this.en - P.DASH_COST);
        this.enDelay = P.EN_DELAY;
        this.dashT = P.DASH_TIME;
        this.dashCd = P.DASH_TIME + 0.12;
        this.dashDir.copy(wish.lengthSq() > 0.01 ? wish : new THREE.Vector3(Math.sin(cy), 0, Math.cos(cy))).normalize();
        G.sound.play('dash');
        G.stats.dashes++;
      }
      if (this.dashT > 0) {
        this.dashT -= dt;
        this.vel.x = this.dashDir.x * P.DASH_SPEED;
        this.vel.z = this.dashDir.z * P.DASH_SPEED;
        this.vel.y = Math.max(this.vel.y, 0);
        if (Math.random() < 0.9) G.fx.trail(this.center, 0x80e0ff, 2.2);
      } else {
        // 加速と減速（反対向きは強めに減速）
        const target = wish.clone().multiplyScalar(P.MAX_SPEED);
        const hv = new THREE.Vector3(this.vel.x, 0, this.vel.z);
        const diff = target.clone().sub(hv);
        const reversing = hv.dot(target) < 0;
        const rate = target.lengthSq() > 0.01 ? P.MAX_SPEED / P.ACCEL_TIME * (reversing ? 2 : 1) : P.MAX_SPEED / P.STOP_TIME;
        const step = rate * dt * (this.grounded ? 1 : 0.6);
        if (diff.length() <= step) hv.copy(target); else hv.addScaledVector(diff.normalize(), step);
        this.vel.x = hv.x; this.vel.z = hv.z;
      }

      // ジャンプとホバー（地面を離れて少しの間はジャンプできる: coyote time）
      this.airT = this.grounded ? 0 : this.airT + dt;
      const hoverHeld = controls && input.isDown('Space');
      if (controls && this.airT < P.COYOTE && input.consume('Space')) {
        this.vel.y = P.JUMP_V;
        this.grounded = false;
        this.airT = P.COYOTE;
      } else if (hoverHeld && !this.grounded && this.en > 0 && this.vel.y < P.HOVER_MAX_UP) {
        this.vel.y = Math.min(P.HOVER_MAX_UP, this.vel.y + P.HOVER_ACCEL * dt);
        this.en = Math.max(0, this.en - P.HOVER_COST * dt);
        this.enDelay = P.EN_DELAY;
        this.hovering = true;
        G.sound.play('jet');
      } else this.hovering = false;
      if (this.dashT <= 0) this.vel.y -= P.GRAVITY * dt;

      this.pos.addScaledVector(this.vel, dt);
      if (this.pos.y <= 0) {
        if (!this.grounded && this.vel.y < -14) { G.addShake(0.12); G.fx.smoke(this.pos, 3, 0x9a8466, 0.8); }
        this.pos.y = 0; this.vel.y = 0; this.grounded = true;
      } else this.grounded = false;
      if (this.pos.y > 60) { this.pos.y = 60; this.vel.y = Math.min(this.vel.y, 0); }

      // アリーナの外に出ない
      const r = Math.hypot(this.pos.x, this.pos.z);
      if (r > ARENA_R) { this.pos.x *= ARENA_R / r; this.pos.z *= ARENA_R / r; }
      // 遮蔽物とボスの体にめり込まない
      for (const c of G.world.covers) this.pushOut(c.pos, c.r + 1.5, 6);
      if (G.boss) for (const h of G.boss.hittables()) {
        if (!h.solid || !h.active) continue;
        for (const c of h.colliders) this.pushOutSphere(c.wp, c.r + this.radius * 0.8);
      }
    }

    // EN の回復
    this.enDelay -= dt;
    if (this.enDelay <= 0 && this.dashT <= 0) this.en = Math.min(100, this.en + (this.grounded || this.latched ? P.EN_REGEN : P.EN_REGEN_AIR) * dt);

    // 向き: 照準の方向を向く
    this.yaw = approachAngle(this.yaw, cy, dt * 14);

    // 射撃
    if (controls && !this.latched) {
      if (input.mouse.left && this.fireCd <= 0) {
        this.fireCd = P.RIFLE_RATE;
        this.muzzle.updateWorldMatrix(true, false);
        const mp = new THREE.Vector3().setFromMatrixPosition(this.muzzle.matrixWorld);
        const aim = G.aim.point.clone();
        aim.x += rand(-0.25, 0.25); aim.y += rand(-0.25, 0.25); aim.z += rand(-0.25, 0.25);
        G.combat.fireBullet(mp, aim, P.RIFLE_DMG);
        G.fx.muzzle(mp);
        G.sound.play('rifle');
        this.armR.position.z = -0.25;
      }
      if ((input.mouse.right || input.consume('KeyQ')) && this.missileCd <= 0) {
        this.missileCd = P.MISSILE_CD;
        const tgt = G.aim.target ?? G.boss?.defaultTarget();
        for (let i = 0; i < P.MISSILE_N; i++) this.missileQueue.push({ t: i * 0.07, target: tgt?.target ?? tgt, collider: tgt?.collider ?? tgt?.colliders?.[0] });
      }
    }
    for (let i = this.missileQueue.length - 1; i >= 0; i--) {
      const m = this.missileQueue[i];
      m.t -= dt;
      if (m.t > 0) continue;
      this.missileQueue.splice(i, 1);
      this.podMuzzle.updateWorldMatrix(true, false);
      const mp = new THREE.Vector3().setFromMatrixPosition(this.podMuzzle.matrixWorld);
      const dir = new THREE.Vector3(rand(-0.6, 0.6), 1, rand(-0.6, 0.6)).normalize();
      if (m.target && m.collider) G.combat.fireMissile(mp, dir, m.target, m.collider, P.MISSILE_DMG);
      else G.combat.fireMissile(mp, new THREE.Vector3(Math.sin(cy), 0.3, Math.cos(cy)).normalize(), null, null, P.MISSILE_DMG);
      G.sound.play('missile');
    }

    this.animate(dt);
  }

  updateLatched(dt, input) {
    const G = this.G;
    const a = this.latched;
    a.obj.updateWorldMatrix(true, false);
    const wp = new THREE.Vector3().copy(a.off).applyMatrix4(a.obj.matrixWorld);
    this.pos.copy(wp).y -= 2.6;
    this.vel.set(0, 0, 0);
    this.grounded = false;
    if (G.state !== 'battle') return;
    if (input.consume('Space')) { this.unlatch(false); return; }
    if ((input.mouse.left || input.consume('Mouse0')) && this.pileCd <= 0) {
      this.pileCd = P.PILE_CD;
      this.pile.position.z = this.pile.userData.base + 1.6;
      G.onPile(a);
    }
  }

  pushOut(c, r, h) {
    if (this.pos.y > c.y + h) return;
    const dx = this.pos.x - c.x, dz = this.pos.z - c.z;
    const d = Math.hypot(dx, dz);
    if (d < r && d > 0.001) { this.pos.x = c.x + dx / d * r; this.pos.z = c.z + dz / d * r; }
  }
  pushOutSphere(c, r) {
    const p = this.center;
    const d = p.distanceTo(c);
    if (d < r && d > 0.001) {
      const push = new THREE.Vector3().subVectors(p, c).multiplyScalar((r - d) / d);
      push.y = Math.max(push.y, 0);
      this.pos.add(push);
      if (push.y > 0 && this.vel.y < 0) { this.vel.y = 0; this.grounded = true; this.airT = 0; }
    }
  }

  animate(dt) {
    const G = this.G;
    this.root.position.copy(this.pos);
    this.root.rotation.y = this.yaw;
    const hs = Math.hypot(this.vel.x, this.vel.z);
    // 移動方向へ少し傾ける
    const fx = Math.sin(this.yaw), fz = Math.cos(this.yaw);
    const fwdV = (this.vel.x * fx + this.vel.z * fz) / P.MAX_SPEED;
    const sideV = (this.vel.x * fz - this.vel.z * fx) / P.MAX_SPEED;
    this.body.rotation.x = damp(this.body.rotation.x, clamp(fwdV * 0.25, -0.4, 0.4), 10, dt);
    this.body.rotation.z = damp(this.body.rotation.z, clamp(-sideV * 0.25, -0.4, 0.4), 10, dt);
    if (this.grounded && hs > 1) this.walkPhase += dt * hs * 0.55;
    const sw = this.grounded ? Math.sin(this.walkPhase) * clamp(hs / P.MAX_SPEED, 0, 1) * 0.7 : 0.3;
    this.legs[0].hip.rotation.x = damp(this.legs[0].hip.rotation.x, this.grounded ? sw : -0.5, 12, dt);
    this.legs[1].hip.rotation.x = damp(this.legs[1].hip.rotation.x, this.grounded ? -sw : -0.2, 12, dt);
    this.legs[0].knee.rotation.x = damp(this.legs[0].knee.rotation.x, this.grounded ? Math.max(0, -sw) * 0.8 : 0.9, 12, dt);
    this.legs[1].knee.rotation.x = damp(this.legs[1].knee.rotation.x, this.grounded ? Math.max(0, sw) * 0.8 : 0.5, 12, dt);
    const jets = this.hovering || this.dashT > 0 || (!this.grounded && !this.latched);
    const fl = 0.6 + Math.random() * 0.5;
    for (const l of this.legs) { l.flame.visible = jets; l.flame.scale.set(1, fl * (this.hovering ? 1.6 : 1), 1); }
    for (const f of this.backFlames) { f.visible = this.dashT > 0 || this.hovering; f.scale.set(1, fl * (this.dashT > 0 ? 2 : 1), 1); }
    this.armR.position.z = damp(this.armR.position.z, 0, 20, dt);
    // 照準の上下に腕を合わせる
    this.armR.rotation.x = damp(this.armR.rotation.x, -G.cam.pitch * 0.9, 15, dt);
    this.pile.position.z = damp(this.pile.position.z, this.pile.userData.base, 10, dt);
    // 被弾後の無敵時間は点滅（約 10Hz）
    this.root.visible = this.iframe > 0 ? Math.floor(this.iframe * 20) % 2 === 0 : true;
  }
}

// 三人称カメラ。マウスで向きを変える
export class CameraRig {
  constructor(camera) {
    this.camera = camera;
    this.yaw = 0;
    this.pitch = 0.08;
    this.dist = 11;
    this.pos = new THREE.Vector3();
    this.dir = new THREE.Vector3();
    this.right = new THREE.Vector3();
    this.shake = 0;
    this.fov = 70;
  }
  update(dt, input, player, G) {
    const { dx, dy } = input.takeMouse();
    const s = input.sensitivity;
    this.yaw -= dx * s;
    this.pitch = clamp(this.pitch - dy * s, -0.75, 1.0);
    // 矢印キーでも回せる（マウスが使えない環境向け）
    if (input.isDown('ArrowLeft')) this.yaw += dt * 2.2;
    if (input.isDown('ArrowRight')) this.yaw -= dt * 2.2;
    if (input.isDown('ArrowUp')) this.pitch = clamp(this.pitch + dt * 1.5, -0.75, 1.0);
    if (input.isDown('ArrowDown')) this.pitch = clamp(this.pitch - dt * 1.5, -0.75, 1.0);

    const targetDist = player.latched ? 9 : 12.5;
    this.dist = damp(this.dist, targetDist, 6, dt);
    const cp = Math.cos(this.pitch);
    this.dir.set(Math.sin(this.yaw) * cp, Math.sin(this.pitch), Math.cos(this.yaw) * cp);
    this.right.set(-Math.cos(this.yaw), 0, Math.sin(this.yaw));
    const pivot = new THREE.Vector3(player.pos.x, player.pos.y + 5, player.pos.z).addScaledVector(this.right, 2.8);
    const want = pivot.clone().addScaledVector(this.dir, -this.dist);
    if (want.y < 0.8) want.y = 0.8;
    this.pos.copy(want);
    // 画面の揺れ（trauma の 2 乗で揺らし、約 1 秒で収まる）
    this.shake = Math.max(0, this.shake - dt * 1.1);
    const k = this.shake * this.shake;
    const t = G.realTime * 40;
    this.camera.position.copy(this.pos);
    this.camera.position.x += Math.sin(t * 1.1) * k * 1.4;
    this.camera.position.y += Math.sin(t * 1.7 + 1) * k * 1.2;
    this.camera.position.z += Math.sin(t * 1.3 + 2) * k * 1.4;
    this.camera.lookAt(this.pos.clone().addScaledVector(this.dir, 60));
    this.camera.rotation.z += Math.sin(t * 0.9) * k * 0.05;
    const fovT = player.dashT > 0 ? 80 : 70;
    this.fov = damp(this.fov, fovT, 8, dt);
    this.camera.fov = this.fov;
    this.camera.updateProjectionMatrix();
  }
}
