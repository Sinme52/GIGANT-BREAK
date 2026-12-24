import * as THREE from 'three';
import { clamp, damp, mat, glow, box, cyl, group, sphere, approachAngle, rand, segSphere } from './util.js';
import { ARENA_R } from './world.js';
import { attach, hasPiece, pickVariants } from './models.js';
import { placeLeg, makePose, mixPose, swingPose, GUARD, READY, STAB_BACK, STAB_IN, SWINGS, SWING, BladeTrail } from './pose.js';

// 調整用の数値（遊びながら変える前提）
export const P = {
  MAX_SPEED: 17,
  ACCEL_TIME: 0.16,     // 最高速まで
  STOP_TIME: 0.1,       // 停止まで
  DASH_SPEED: 52,
  DASH_TIME: 0.24,
  DASH_COST: 22,
  DASH_IFRAME: 0.3,
  GRAVITY: 30,
  MAX_FALL: 55,         // 落ちる速さの上限
  // 上へのブースト（移動の入力がないときにブースト）
  RISE_HEIGHT: 2,       // 届く高さ。ボスの背の高さの何倍か
  RISE_COST: 28,
  RISE_MIN_V: 16,       // 届く高さの近くで押したときも、少しは浮く
  RISE_IFRAME: 0.3,
  BODY_GAP: 3.8,        // ボスの当たり判定の球から体の中心までを空ける距離。前傾や踏み込みで機体が埋まらず、刃だけが届く
  SLIDE_SPEED: 21,      // ボスの上に乗ったときに滑り落ちる速さ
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
  LATCH_RANGE: 15,      // ボスの倍率を掛ける前
  LATCH_TIME: 0.25,
  COYOTE: 0.12,
  // ロック先を中心に回る操作と自動攻撃
  BLADE_RANGE: 7,       // 当たり判定の表面からこの距離まで近づくとブレード
  BLADE_CD: 0.5,        // 一振りの間隔。振りの型（pose.js の SWING）の振り抜きが終わる頃に次を振る
  BLADE_DMG: 34,
  RANGED_MAX: 165,      // これより遠いと何もしない
  HOP_MAX_V: 75,        // 高い所の部位へ跳び上がる速さの上限
};

// 立ち姿の股・膝・足首の角度（左脚。右は y と z の符号が逆）。blender/player.py の js_consts() が書き出す値（三面図の立ち姿）
const LEG_REST = { hip: [0.226, -0.063, 0.268], knee: [-0.166, 0.021, -0.148], ankle: [-0.067, 0, -0.129] };
const restRot = (o, r, s) => o.rotation.set(r[0], s * r[1], s * r[2]);
// 部品が左右で分かれていれば左右の名前で、なければ共通の名前で付ける（Meshy 版は共通）
const attachSide = (g, base, s) => attach(g, hasPiece(`${base}_${s > 0 ? 'L' : 'R'}`) ? `${base}_${s > 0 ? 'L' : 'R'}` : base);

const tmpV = new THREE.Vector3(), tmpA = new THREE.Vector3(), tmpB = new THREE.Vector3();
const tmpE = new THREE.Euler(), tmpQ = new THREE.Quaternion();

// 戦闘中の構え。脚を開いて膝を曲げ、胴を少し前へ傾ける（図鑑の立ち姿には使わない）
const STANCE = {
  CROUCH: 1.05,        // 腰を落とす量
  WIDE: 1.36,          // 足を開く幅（中心から片足まで）
  STAGGER: 0.7,        // 左足を前、右足を後ろへずらす量
  LEAN: 0.10,          // 体全体の前傾
  TORSO: 0.16,         // 胴の前傾（体全体に足す）
  TOE: 0.32,           // つま先の開き
};
const PIVOT = new THREE.Vector3(0, 3.4, 0);   // 体を傾ける中心（腰）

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

  get center() { return this._center.set(this.pos.x, this.pos.y + 3.4, this.pos.z); }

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
    this.riseT = 0;
    this.fireCd = 0;
    this.missileCd = 0;
    this.missileQueue = [];
    this.bladeCd = 0;
    this.swing = null;
    this.swingN = 0;
    this.crouch = 0;
    this.orbitR = null;
    this.mode = 'none';
    this.pileCd = 0;
    this.latched = null;
    this.dead = false;
    this.grounded = true;
    this.airT = 0;
    this.walkPhase = 0;
    this.root.visible = true;
  }

  buildModel() {
    this.root = group(null);
    const body = this.body = group(this.root, 0, 0, 0);
    // 腰（左右の推進器ごと）
    const pelvis = this.pelvis = group(body, 0, 3.69, 0);
    attach(pelvis, 'pl_pelvis');
    // 脚（三面図の立ち姿。寸法は blender/player.py の関節と同じ）
    this.legs = [];
    for (const s of [-1, 1]) {
      const hip = group(body, s * 0.519, 3.776, 0.035);
      restRot(hip, LEG_REST.hip, s);
      attachSide(hip, 'pl_thigh', s);
      const knee = group(hip, 0, -1.109, 0);
      restRot(knee, LEG_REST.knee, s);
      attachSide(knee, 'pl_shin', s);
      // 足は水平に戻す
      const ankle = group(knee, 0, -1.789, 0);
      restRot(ankle, LEG_REST.ankle, s);
      if (hasPiece('pl_foot') || hasPiece('pl_foot_L')) attachSide(ankle, 'pl_foot', s);   // Meshy 版（?models=meshy）には足の部品がない
      // かかとの噴射
      const flame = new THREE.Mesh(new THREE.ConeGeometry(0.2, 1.2, 8), glow(0x60a8ff, 0.8));
      flame.rotation.x = Math.PI;
      flame.position.set(s * 0.08, -1.36, -0.30);
      ankle.add(flame);
      this.legs.push({ side: s, hip, knee, ankle, flame, foot: new THREE.Vector3(), pitch: 0 });
    }
    // 足が地面に着いているときの足首の高さ
    this.root.updateMatrixWorld(true);
    this.ankleY = this.legs[1].ankle.getWorldPosition(new THREE.Vector3()).y;
    for (const l of this.legs) l.foot.set(l.side * STANCE.WIDE, this.ankleY, l.side * STANCE.STAGGER);
    // 胴と頭、翼のような肩
    const torso = this.torso = group(body, 0, 4.484, 0);
    attach(torso, 'pl_torso');
    const head = this.head = group(torso, 0, 1.09, 0.236);
    attach(head, 'pl_head');
    attach(group(torso, 0.767, 0.855, -0.059), 'pl_shoulder_L');
    attach(group(torso, -0.767, 0.855, -0.059), 'pl_shoulder_R');
    // 腰の推進器の炎（ブーストのときに噴く）と、推進器の上から出るミサイル。
    // 推進器の噴射口は後ろ下を向く（blender/player.py の POD_N と同じ位置。側面図の向き）
    this.backFlames = [];
    this.podMuzzles = [];
    const tilt = 0.524;
    for (const s of [-1, 1]) {
      const f = new THREE.Mesh(new THREE.ConeGeometry(0.28, 2.0, 10), glow(0x60a8ff, 0.85));
      f.position.set(s * 0.919, -0.227 - 1.0 * Math.sin(tilt), -1.076 - 1.0 * Math.cos(tilt));
      f.rotation.x = -(Math.PI / 2 + tilt);
      pelvis.add(f);
      this.backFlames.push(f);
      this.podMuzzles.push(group(pelvis, s * 0.65, 0.78, -0.18));
    }
    this.podMuzzle = this.podMuzzles[0];
    this.missileSide = 0;
    // 右腕とライフル（肩→肘。ゲームでは前へ構える）
    const armR = this.armR = group(torso, -0.826, 0.796, -0.059);
    attachSide(armR, 'pl_uarm', -1);
    const elR = this.elbowR = group(armR, 0, hasPiece('pl_uarm_R') ? -0.780 : -0.885, 0);
    attach(elR, 'pl_forearmR');
    this.muzzle = group(elR, 0, -3.49, -0.215);
    // 左腕とブレード（とどめはこのブレードを突き刺す）
    const armL = this.armL = group(torso, 0.826, 0.796, -0.059);
    attachSide(armL, 'pl_uarm', 1);
    const elL = this.elbowL = group(armL, 0, hasPiece('pl_uarm_L') ? -0.739 : -0.885, 0);
    attach(elL, 'pl_forearmL');
    // ブレードは前腕の外側から斜め前へ張り出す。突き刺すときは刃の向きへ伸ばす
    const mount = group(elL, 0.321, -0.332, -0.115);
    mount.rotation.set(-0.118, 0.026, -0.214);
    this.pile = group(mount, 0, 0, 0);
    attach(this.pile, 'pl_blade');
    this.pile.userData.base = 0;
    // ブレードの刃の光（近づいたときだけ強く光る）
    this.blade = new THREE.Group();
    this.pile.add(this.blade);
    const bm = new THREE.Mesh(new THREE.BoxGeometry(0.14, 2.7, 0.42), glow(0x80f0ff, 0.45));
    bm.position.y = -1.5;
    const core = new THREE.Mesh(new THREE.BoxGeometry(0.03, 2.6, 0.05), glow(0xffffff, 1, 4));
    core.position.set(0, -1.5, 0.2);
    this.blade.add(bm, core);
    this.blade.scale.y = 0.01;
    this.blade.visible = false;
    this.root.traverse((o) => { if (o.isMesh) o.castShadow = true; });
    pickVariants(this.root);
    this.trail = new BladeTrail(this.root);
    this.arm = makePose();        // 左腕と胴の今の姿勢
    this.armFrom = makePose();    // 振り始めたときの姿勢
    mixPose(this.arm, GUARD, GUARD, 0);
  }

  heal(n) { this.hp = Math.min(this.maxHp, this.hp + n); }

  damage(dmg, src) {
    if (this.dead || this.iframe > 0 || this.dashT > 0 || this.riseT > 0 || this.G.state !== 'battle') return false;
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
    this.latchFrom = this.pos.clone();
    this.latchT = 0;
    this.riseT = 0;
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
    this.riseT = Math.max(0, this.riseT - dt);
    this.fireCd = Math.max(0, this.fireCd - dt);
    this.missileCd = Math.max(0, this.missileCd - dt);
    this.pileCd = Math.max(0, this.pileCd - dt);
    this.bladeCd = Math.max(0, (this.bladeCd ?? 0) - dt);
    this.updateSlash(dt);
    const controls = G.state === 'battle';

    // ロック先へ向かう向き（地面の上で）と、その右
    const lp = G.lock.point;
    let fx = lp.x - this.pos.x, fz = lp.z - this.pos.z;
    const hd = Math.hypot(fx, fz);
    if (hd > 0.01) { fx /= hd; fz /= hd; } else { fx = Math.sin(this.yaw); fz = Math.cos(this.yaw); }
    const fwd = new THREE.Vector3(fx, 0, fz);
    const right = new THREE.Vector3(-fz, 0, fx);

    // 左右でロック先の周りを回り、上下で近づく・離れる。回るあいだは距離を保つ
    const ax = controls ? input.axis() : { x: 0, y: 0 };
    if (ax.y !== 0 || this.orbitR == null || ax.x === 0) this.orbitR = hd;
    let radial = ax.y;
    if (ax.y === 0 && ax.x !== 0) radial = clamp((hd - this.orbitR) * 0.3, -0.7, 0.7);
    if (hd < 3 && this.pos.y > lp.y) radial = Math.min(radial, 0);   // ロック先の真上では、それ以上前へ出ない
    const wish = right.clone().multiplyScalar(ax.x).addScaledVector(fwd, radial);
    if (wish.lengthSq() > 1) wish.normalize();

    if (this.latched) {
      this.updateLatched(dt, input, ax);
    } else {
      // ブースト。移動の入力があればその向きへダッシュ、なければ上へ飛ぶ（どちらも出だしは無敵。空中でも使える）
      const neutral = ax.x === 0 && ax.y === 0;
      const cost = neutral ? P.RISE_COST : P.DASH_COST;
      if (controls && this.dashCd <= 0 && this.en >= cost * 0.5 && input.consume('boost')) {
        this.en = Math.max(0, this.en - cost);
        this.enDelay = P.EN_DELAY;
        G.stats.dashes++;
        if (neutral) this.rise(); else this.dash(wish.lengthSq() > 0.01 ? wish : fwd);
      }
      if (this.dashT > 0) {
        this.dashT -= dt;
        this.vel.x = this.dashDir.x * P.DASH_SPEED;
        this.vel.z = this.dashDir.z * P.DASH_SPEED;
        this.vel.y = Math.max(this.vel.y, 0);   // 落ちている間のダッシュは高さを保つ。上昇中なら昇りながら横へ飛ぶ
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
      this.hovering = !this.grounded && this.vel.y > 0;
      if (this.dashT <= 0 || this.vel.y > 0) this.vel.y = Math.max(this.vel.y - P.GRAVITY * dt, -P.MAX_FALL);
      if (this.hovering && this.vel.y > 12) {
        G.fx.trail(tmpV.set(this.pos.x + rand(-0.6, 0.6), this.pos.y + 0.4, this.pos.z + rand(-0.6, 0.6)), 0x80c8ff, 2.4);
        if (Math.random() < dt * 20) G.fx.smoke(this.pos, 2.4, 0xb8b0a8, 0.8);
      }

      this.pos.addScaledVector(this.vel, dt);
      if (this.pos.y <= 0) {
        if (!this.grounded && this.vel.y < -14) { G.addShake(0.12); G.fx.smoke(this.pos, 3, 0x9a8466, 0.8); }
        this.pos.y = 0; this.vel.y = 0; this.grounded = true;
      } else this.grounded = false;

      // アリーナの外に出ない
      const r = Math.hypot(this.pos.x, this.pos.z);
      if (r > ARENA_R) { this.pos.x *= ARENA_R / r; this.pos.z *= ARENA_R / r; }
      // 遮蔽物とボスの体にめり込まない
      for (const c of G.world.covers) this.pushOut(c.pos, c.r + 1.5, 6);
      if (G.boss) for (const h of G.boss.hittables()) {
        if (!h.solid || !h.active) continue;
        for (const c of h.colliders) this.pushOutSphere(c.wp, c.r + P.BODY_GAP, G.boss.root.position, dt);
      }
    }

    // EN の回復
    this.enDelay -= dt;
    if (this.enDelay <= 0 && this.dashT <= 0) this.en = Math.min(100, this.en + (this.grounded || this.latched ? P.EN_REGEN : P.EN_REGEN_AIR) * dt);

    // 向き: いつもロック先を向く
    this.yaw = approachAngle(this.yaw, Math.atan2(fx, fz), dt * 12);

    // 距離で決まる自動攻撃
    this.mode = 'none';
    if (controls && !this.latched) this.autoAttack(dt);
    for (let i = this.missileQueue.length - 1; i >= 0; i--) {
      const m = this.missileQueue[i];
      m.t -= dt;
      if (m.t > 0) continue;
      this.missileQueue.splice(i, 1);
      const pm = this.podMuzzles[this.missileSide++ % 2];
      pm.updateWorldMatrix(true, false);
      const mp = new THREE.Vector3().setFromMatrixPosition(pm.matrixWorld);
      const dir = new THREE.Vector3(rand(-0.6, 0.6), 1, rand(-0.6, 0.6)).normalize();
      if (m.target && m.collider && m.target.active) G.combat.fireMissile(mp, dir, m.target, m.collider, P.MISSILE_DMG);
      else G.combat.fireMissile(mp, new THREE.Vector3(fx, 0.3, fz).normalize(), null, null, P.MISSILE_DMG);
      G.sound.play('missile');
    }

    this.animate(dt);
  }

  // 上へのブーストで届く高さ（足元の高さ）
  get riseTop() { return (this.G.boss?.height ?? 30) * P.RISE_HEIGHT; }

  // 上へ飛ぶ。どの高さから押しても、頂点が riseTop になる速さで打ち上げる
  rise() {
    const G = this.G;
    this.vel.y = Math.max(P.RISE_MIN_V, Math.sqrt(2 * P.GRAVITY * Math.max(0, this.riseTop - this.pos.y)));
    this.riseT = P.RISE_IFRAME;
    this.dashCd = 0.3;
    G.sound.play('jet');
    G.sound.play('dash');
    if (this.pos.y < 1) {
      for (let i = 0; i < 6; i++) G.fx.smoke(tmpV.set(this.pos.x + rand(-2, 2), 0.4, this.pos.z + rand(-2, 2)), 4, 0xb09a78, 1);
      G.addShake(0.15);
    }
    this.grounded = false;
  }
  dash(dir) {
    this.dashT = P.DASH_TIME;
    this.dashCd = P.DASH_TIME + 0.12;
    this.dashDir.copy(dir).normalize();
    this.G.sound.play('dash');
  }

  // 近ければブレード、離れていれば射撃、遠すぎると何もしない
  autoAttack() {
    const G = this.G;
    const t = G.lock.target, c = G.lock.collider();
    if (!t || !c || !t.active) return;
    const cc = this.center;
    const d3 = cc.distanceTo(c.wp) - c.r;
    const hdist = Math.hypot(c.wp.x - cc.x, c.wp.z - cc.z) - c.r;
    const dy = c.wp.y - c.r * 0.5 - cc.y;
    this.aimPitch = -Math.atan2(c.wp.y - cc.y - 0.8, Math.max(1, hdist + c.r)) * 0.9;
    if (hdist <= P.BLADE_RANGE && d3 <= P.BLADE_RANGE + 1.5) {
      this.mode = 'blade';
      if (this.bladeCd <= 0) this.slash(t, c);
    } else if (hdist <= P.BLADE_RANGE && dy > 3) {
      // 高い所の部位には跳び上がって斬りかかる
      this.mode = 'blade';
      if (this.grounded && this.dashT <= 0) {
        this.vel.y = Math.min(P.HOP_MAX_V, Math.sqrt(2 * P.GRAVITY * (dy + 1.5)));
        this.grounded = false;
        G.sound.play('jet');
      }
    } else if (d3 <= P.RANGED_MAX) {
      this.mode = 'ranged';
      if (this.fireCd <= 0) {
        this.fireCd = P.RIFLE_RATE;
        this.muzzle.updateWorldMatrix(true, false);
        const mp = new THREE.Vector3().setFromMatrixPosition(this.muzzle.matrixWorld);
        const aim = c.wp.clone();
        if (t.boss?.vel) aim.addScaledVector(t.boss.vel, cc.distanceTo(c.wp) / 260);   // 速く飛ぶ相手は、弾が届く頃の位置を狙う
        const sp = Math.min(1.6, c.r * 0.45);
        aim.x += rand(-sp, sp); aim.y += rand(-sp, sp); aim.z += rand(-sp, sp);
        G.combat.fireBullet(mp, aim, P.RIFLE_DMG);
        G.fx.muzzle(mp);
        G.sound.play('rifle');
        this.armR.position.z = -0.25;
      }
      if (this.missileCd <= 0) {
        this.missileCd = P.MISSILE_CD;
        for (let i = 0; i < P.MISSILE_N; i++) this.missileQueue.push({ t: i * 0.07, target: t, collider: c });
      }
    } else this.mode = 'far';
  }

  // ブレードを振り始める。三つの型を順に出し、刃が正面を通るときに当たる
  slash(t, c) {
    this.bladeCd = P.BLADE_CD;
    mixPose(this.armFrom, this.arm, this.arm, 0);
    this.swing = { form: SWINGS[this.swingN++ % SWINGS.length], t: 0, target: t, collider: c, done: false };
  }

  updateSlash(dt) {
    const w = this.swing;
    if (!w) return;
    if (this.latched) { this.swing = null; return; }
    w.prev = w.t;
    w.t += dt;
    if (w.prev <= SWING.WINDUP && w.t > SWING.WINDUP) this.G.sound.play('blade');
    if (!w.done && w.t >= SWING.HIT) { w.done = true; this.slashHit(w.target, w.collider); }
    if (w.t >= SWING.TOTAL) this.swing = null;
  }

  // 刃が届いた瞬間。間にシールドや装甲があればそちらに当たる
  slashHit(t, c) {
    const G = this.G;
    if (G.state !== 'battle' || !t.active) return;
    const cc = this.center;
    const hit = G.combat.sweep(cc, c.wp);
    const target = hit ? hit.target : t;
    const point = hit ? hit.point : c.wp.clone();
    const dir = c.wp.clone().sub(cc).normalize();
    const eff = target.hit(P.BLADE_DMG, point, dir, 'blade');
    if (target.name === 'shield') return;
    if (eff > 0) {
      G.fx.sparks(point, 0x90f0ff, 14, 22, 0.5);
      G.sound.play(eff >= P.BLADE_DMG * 0.6 ? 'hit' : 'armor');
      G.ui.hitmarker(eff < P.BLADE_DMG * 0.6);
      G.hitstop(0.04);
    }
  }

  updateLatched(dt, input, ax) {
    const G = this.G;
    const a = this.latched;
    a.obj.updateWorldMatrix(true, false);
    const wp = new THREE.Vector3().copy(a.off).applyMatrix4(a.obj.matrixWorld);
    wp.y -= 3.2;
    // 取りつく瞬間は、短い時間で飛び込む
    this.latchT += dt;
    const k = clamp(this.latchT / P.LATCH_TIME, 0, 1);
    this.pos.lerpVectors(this.latchFrom, wp, k * (2 - k));
    this.vel.set(0, 0, 0);
    this.grounded = false;
    if (G.state !== 'battle') return;
    // ブーストか、下に倒すと離れる。それ以外は自動でブレードを突き刺し続ける
    if (input.consume('boost') || ax.y < -0.7) { this.unlatch(false); return; }
    if (k >= 1 && this.pileCd <= 0) {
      this.pileCd = P.PILE_CD;
      this.pile.position.y = this.pile.userData.base - 0.6;
      G.onPile(a);
    }
  }

  pushOut(c, r, h) {
    if (this.pos.y > c.y + h) return;
    const dx = this.pos.x - c.x, dz = this.pos.z - c.z;
    const d = Math.hypot(dx, dz);
    if (d < r && d > 0.001) { this.pos.x = c.x + dx / d * r; this.pos.z = c.z + dz / d * r; }
  }
  pushOutSphere(c, r, root, dt) {
    const p = this.center;
    const d = p.distanceTo(c);
    if (d < r && d > 0.001) {
      const push = new THREE.Vector3().subVectors(p, c).multiplyScalar((r - d) / d);
      push.y = Math.max(push.y, 0);
      this.pos.add(push);
      if (push.y > 0 && this.vel.y < 0) { 
        this.vel.y = 0; this.grounded = true; this.airT = 0;
        // ボスの上に乗ったら、外側へ滑り落ちる（上に居座れないように）
        const ox = this.pos.x - root.x, oz = this.pos.z - root.z, l = Math.hypot(ox, oz);
        const k = P.SLIDE_SPEED * dt / Math.max(l, 0.01);
        if (l > 0.01) { this.pos.x += ox * k; this.pos.z += oz * k; } else this.pos.x += P.SLIDE_SPEED * dt;
      }
    }
  }

  animate(dt) {
    this.root.position.copy(this.pos);
    this.root.rotation.y = this.yaw;
    // 機体から見た動きの向き（前と左が正）
    const sin = Math.sin(this.yaw), cos = Math.cos(this.yaw);
    const fwdV = (this.vel.x * sin + this.vel.z * cos) / P.MAX_SPEED;
    const sideV = (this.vel.x * cos - this.vel.z * sin) / P.MAX_SPEED;

    this.animateBlade(dt);
    this.animateBody(dt, fwdV, sideV);
    this.animateLegs(dt, fwdV, sideV);

    // ライフルは前へ構える（肩を前へ上げ、肘を曲げる）。体の前傾の分だけ起こし、照準の上下に合わせる
    this.armR.position.z = damp(this.armR.position.z, 0, 20, dt);
    const lean = this.body.rotation.x + this.torso.rotation.x;
    this.rifleX = damp(this.rifleX ?? 0, -0.85 - lean + (this.aimPitch ?? 0), 15, dt);
    // 胴をひねっても銃口は前を向いたままにする
    this.armR.quaternion.setFromEuler(tmpE.set(0, -this.arm.yaw * 0.85, 0)).multiply(tmpQ.setFromEuler(tmpE.set(this.rifleX, 0, -0.16)));
    this.elbowR.rotation.x = -0.72;
    this.pile.position.y = damp(this.pile.position.y, this.pile.userData.base, 10, dt);

    const jets = this.hovering || this.dashT > 0 || (!this.grounded && !this.latched);
    const fl = 0.6 + Math.random() * 0.5;
    for (const l of this.legs) { l.flame.visible = jets; l.flame.scale.set(1, fl * (this.hovering ? 1.6 : 1), 1); }
    for (const f of this.backFlames) { f.visible = this.dashT > 0 || this.hovering; f.scale.set(1, fl * (this.dashT > 0 ? 2 : 1), 1); }
    // 被弾後の無敵時間は点滅（約 10Hz）
    this.root.visible = this.iframe > 0 ? Math.floor(this.iframe * 20) % 2 === 0 : true;
  }

  // 左腕とブレード。this.arm に腕の向き・肘・胴のひねりを求め、腕に当てはめる
  animateBlade(dt) {
    const w = this.swing;
    const near = this.mode === 'blade';
    // 刃の光。振り抜く間は長く伸びる
    const cutting = w && w.t > SWING.WINDUP * 0.7 && w.t < SWING.WINDUP + SWING.CUT + 0.05;
    const len = cutting ? 1.75 : near || w || this.latched ? 1 : 0.01;
    this.blade.scale.y = damp(this.blade.scale.y, len, cutting ? 40 : 14, dt);
    this.blade.visible = this.blade.scale.y > 0.05;

    if (this.latched) {
      // 肘を引き、突き刺す瞬間に合わせて伸ばす
      const k = 1 - clamp(this.pileCd / P.PILE_CD, 0, 1);
      const back = k < 0.25 ? 0 : k < 0.7 ? (k - 0.25) / 0.45 : 1 - (k - 0.7) / 0.3;
      mixPose(this.arm, STAB_IN, STAB_BACK, back * back * (3 - 2 * back));
    } else if (w) {
      // 振りは速いので、1コマの間を細かく分けて刃の通り道を記録する
      const n = cutting ? 5 : 1, t1 = w.t, t0 = Math.min(w.prev ?? 0, t1);
      for (let i = 1; i <= n; i++) {
        const t = t0 + (t1 - t0) * i / n;
        swingPose(this.arm, w.form, this.armFrom, near ? READY : GUARD, t);
        this.applyArm();
        if (cutting && t > SWING.WINDUP && t1 > t0) this.sampleBlade((n - i) / n * dt);
      }
    } else {
      mixPose(this.arm, this.arm, near ? READY : GUARD, 1 - Math.exp(-10 * dt));
    }
    this.applyArm();
    this.trail.update(dt);
  }

  applyArm() {
    this.armL.quaternion.copy(this.arm.q);
    this.elbowL.rotation.x = this.arm.elbow;
    // 胴のひねりの3割は腰から回す
    this.body.rotation.y = this.arm.yaw * 0.3;
    this.torso.rotation.y = this.arm.yaw * 0.7;
  }

  // 刃の根元と先の位置（機体の座標）を軌跡に足す
  sampleBlade(age) {
    this.blade.updateWorldMatrix(true, false);
    this.blade.localToWorld(tmpA.set(0, -0.5, 0.1));
    this.blade.localToWorld(tmpB.set(0, -2.85, 0.1));
    this.trail.add(this.root.worldToLocal(tmpA), this.root.worldToLocal(tmpB), age);
  }

  // 腰の高さと体の傾き。動く向きへ傾け、着地では深く沈む
  animateBody(dt, fwdV, sideV) {
    const b = this.body, w = this.swing;
    const landed = this.grounded && !this.wasGrounded;
    this.wasGrounded = this.grounded;
    if (landed) this.landT = 0.22;
    this.landT = Math.max(0, (this.landT ?? 0) - dt);
    // 振り抜くときは踏み込んで沈む
    const step = w && this.grounded ? clamp((w.t - SWING.WINDUP * 0.6) / 0.1, 0, 1) * clamp((SWING.TOTAL - w.t) / SWING.BACK, 0, 1) : 0;
    this.step = damp(this.step ?? 0, step, 25, dt);
    const crouch = this.latched ? 0.2 : !this.grounded ? 0.1
      : STANCE.CROUCH + (this.landT > 0 ? 0.55 : 0) + (this.dashT > 0 ? 0.3 : 0) + this.step * 0.2;
    this.crouch = damp(this.crouch, crouch, 14, dt);
    // 歩くと一歩ごとに腰が上下する
    const bob = this.grounded ? Math.abs(Math.sin(this.walkPhase)) * 0.16 * clamp(Math.hypot(fwdV, sideV), 0, 1) : 0;
    b.rotation.x = damp(b.rotation.x, STANCE.LEAN + clamp(fwdV * 0.16, -0.22, 0.35), 10, dt);
    b.rotation.z = damp(b.rotation.z, clamp(-sideV * 0.14, -0.3, 0.3), 10, dt);
    this.torso.rotation.x = STANCE.TORSO + this.arm.pitch;
    // 頭は前傾とひねりを打ち消して相手を見る
    this.head.rotation.set(-(b.rotation.x + this.torso.rotation.x) * 0.8 + (this.aimPitch ?? 0) * 0.4, -this.arm.yaw * 0.8, 0);
    b.position.copy(PIVOT).applyQuaternion(b.quaternion).negate().add(PIVOT);
    b.position.y += bob - this.crouch;
    b.position.z += this.step * 0.45;
  }

  // 足を置く所を決めて、そこへ脚を曲げる
  animateLegs(dt, fwdV, sideV) {
    const v = clamp(Math.hypot(fwdV, sideV), 0, 1);
    if (this.grounded && v > 0.06 && this.dashT <= 0) this.walkPhase += dt * v * P.MAX_SPEED * 0.55;
    for (const l of this.legs) {
      const s = l.side;
      let x = s * STANCE.WIDE, y = this.ankleY, z = s * STANCE.STAGGER, pitch = 0;
      if (this.latched) {
        // 相手の体に足を突く
        x = s * 1.25; y += s > 0 ? 1.15 : 0.55; z = s > 0 ? 0.75 : 0.35; pitch = -0.7;
      } else if (this.dashT > 0) {
        // ブースト中は足を進む向きの後ろへ流す
        const k = 1 / Math.max(1, Math.hypot(fwdV, sideV));
        x -= sideV * k * 0.75; z -= fwdV * k * 1.0; y += this.grounded ? 0.12 : 0.35; pitch = fwdV * k * 0.35;
      } else if (!this.grounded) {
        // 昇るときは脚を後ろへ流して膝を畳み、落ちるときは前へ出して着地に備える
        const up = clamp(this.vel.y / 20, -1, 1);
        x = s * 1.05; y += (s > 0 ? 0.75 : 0.3) + (1 - Math.abs(up)) * 0.15;
        z = (s > 0 ? 0.25 : -0.55) - up * 0.45; pitch = 0.35 + up * 0.3;
      } else if (v > 0.06) {
        const ph = this.walkPhase + (s > 0 ? 0 : Math.PI);
        const c = Math.cos(ph), lift = Math.max(0, -Math.sin(ph));
        z = z * (1 - v * 0.6) + c * fwdV * 1.25; x += c * sideV * 0.8;
        y += lift * 0.75 * v; pitch = lift * fwdV * 0.5;
      } else if (s > 0) z += this.step * 0.75;    // 踏み込み
      const k = 1 - Math.exp(-(this.grounded ? 22 : 10) * dt);
      l.foot.lerp(tmpV.set(x, y, z), k);
      l.pitch += (pitch - l.pitch) * k;
      placeLeg(l, this.body, l.foot, l.pitch, s * STANCE.TOE);
    }
  }
}

// 三人称カメラ。自機の後ろから、自機とロック先の両方が入るように向ける
const MAX_LOOK_UP = 0.46;   // 約 26 度
export class CameraRig {
  constructor(camera) {
    this.camera = camera;
    this.yaw = 0;
    this.pitch = 0.08;
    this.dist = 13;
    this.height = 4.5;
    this.pos = new THREE.Vector3();
    this.dir = new THREE.Vector3();
    this.right = new THREE.Vector3();
    this.look = new THREE.Vector3();
    this.aimAt = new THREE.Vector3();
    this.shake = 0;
    this.elev = 0;
    this.fov = 70;
  }
  // すぐにその向きへ置く（戦闘の始め）
  snap(player, lockPoint) {
    this.yaw = Math.atan2(lockPoint.x - player.pos.x, lockPoint.z - player.pos.z);
    this.look.copy(lockPoint);
    this.snapped = false;
    this.elev = 0;
  }
  update(dt, input, player, G) {
    const lp = G.lock.point;
    const hd = Math.hypot(lp.x - player.pos.x, lp.z - player.pos.z);
    // ロック先より高い所にいるほど（elev）、カメラを後ろ上へ回して、自機とその下のボスを一緒に写す
    const elev = player.latched ? 0 : Math.max(0, Math.atan2(player.pos.y + 4.2 - lp.y, Math.max(hd, 1)) - 0.1);
    this.elev = damp(this.elev, Math.min(elev, 1.25) * 0.85, 6, dt);
    // 真上では向きが定まらないので、向きを保つ
    const wantYaw = hd > (elev > 0.8 ? 8 : 1) ? Math.atan2(lp.x - player.pos.x, lp.z - player.pos.z) : this.yaw;
    this.yaw = approachAngle(this.yaw, wantYaw, dt * 5 * Math.PI);
    // 近いほど少し下がって低く構え、巨体を見上げる
    const near = clamp(1 - hd / 60, 0, 1);
    const targetDist = player.latched ? 14 : 14.5 + near * 4;
    this.dist = damp(this.dist, targetDist, 5, dt);
    // ロック先が高いほどカメラを低く構える（見上げても自機が画面の下に切れないように）
    const rise = clamp(Math.atan2(lp.y - player.pos.y - 4.2, Math.max(hd, 1)), 0, 0.8) / 0.8;
    this.height = damp(this.height, player.latched ? 4.6 : 5 - Math.max(near * 1.8, rise * 3.2), 5, dt);
    const fx = Math.sin(this.yaw), fz = Math.cos(this.yaw);
    this.right.set(-fz, 0, fx);
    const back = this.dist * Math.cos(this.elev), up = this.height * Math.cos(this.elev) + this.dist * Math.sin(this.elev);
    const want = new THREE.Vector3(player.pos.x - fx * back, player.pos.y + up, player.pos.z - fz * back)
      .addScaledVector(this.right, 1.6);
    // ボスの体にカメラがめり込まないよう、当たり判定の外へ押し出す
    if (G.boss) for (let k = 0; k < 2; k++) for (const h of G.boss.hittables()) {
      if (!h.solid || !h.active || h.name === 'shield') continue;
      for (const c of h.colliders) {
        const d = want.distanceTo(c.wp), r = c.r + 1.8;
        if (d < r && d > 0.001) want.sub(c.wp).multiplyScalar(r / d).add(c.wp);
      }
    }
    // 岩が自機とカメラの間に入ったら、カメラを岩の手前まで寄せる
    const pcen = new THREE.Vector3(player.pos.x, player.pos.y + 3.6, player.pos.z);
    for (const c of G.world.covers) {
      const t = segSphere(pcen, want, c.pos, c.r + 0.6);
      if (t >= 0) want.lerpVectors(pcen, want, Math.max(0.12, t - 0.04));
    }
    if (want.y < 1.2) want.y = 1.2;
    this.pos.copy(want);
    // 自機の少し上と、ロック先の間を見る。ロック先が高いほど見上げる
    const pc = new THREE.Vector3(player.pos.x, player.pos.y + 4.2, player.pos.z);
    const lookT = pc.clone().lerp(lp, 0.62);
    if (!this.snapped) { this.look.copy(lookT); this.snapped = true; }
    this.look.x = damp(this.look.x, lookT.x, 8, dt);
    this.look.y = damp(this.look.y, lookT.y, 6, dt);
    this.look.z = damp(this.look.z, lookT.z, 8, dt);
    // 見上げる角度の上限。これより上を向くと自機が画面から外れる
    this.aimAt.copy(this.look);
    const lh = Math.hypot(this.look.x - this.pos.x, this.look.z - this.pos.z);
    this.aimAt.y = Math.min(this.aimAt.y, this.pos.y + lh * Math.tan(MAX_LOOK_UP));
    this.dir.subVectors(this.aimAt, this.pos).normalize();
    this.pitch = Math.asin(clamp(this.dir.y, -1, 1));
    // 画面の揺れ（trauma の 2 乗で揺らし、約 1 秒で収まる）
    this.shake = Math.max(0, this.shake - dt * 1.1);
    const k = this.shake * this.shake;
    const t = G.realTime * 40;
    this.camera.position.copy(this.pos);
    this.camera.position.x += Math.sin(t * 1.1) * k * 1.4;
    this.camera.position.y += Math.sin(t * 1.7 + 1) * k * 1.2;
    this.camera.position.z += Math.sin(t * 1.3 + 2) * k * 1.4;
    this.camera.lookAt(this.aimAt);
    this.camera.rotation.z += Math.sin(t * 0.9) * k * 0.05;
    // 縦長の画面では広めに写す
    const portrait = this.camera.aspect < 1;
    const fovT = (portrait ? 88 : 68) + (player.dashT > 0 ? 8 : 0);
    this.fov = damp(this.fov, fovT, 8, dt);
    this.camera.fov = this.fov;
    this.camera.updateProjectionMatrix();
  }
}
