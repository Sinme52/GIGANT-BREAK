import * as THREE from 'three';
import { Boss } from '../boss.js';
import { mat, glow, box, cyl, group, sphere, rand, damp, clamp, yawTo, angleDiff, approachAngle, hdist } from '../util.js';
import { attach, findMesh, hasPiece } from '../models.js';

// ボルグ: 四脚の移動要塞。遅く硬く、手順どおりに撃ってくる律儀な老兵。
export const BORG_INFO = {
  id: 'borg',
  name: 'ボルグ',
  title: '第七防衛線 自律要塞',
  theme: 'noon',
  music: 'borg',
  color: '#e0a050',
  stars: 1,
  blurb: '四本の柱のような脚で歩く移動要塞。連装主砲・ミサイル箱・後部砲塔と、近づくと踏みつけ。脚を2本壊すと崩れ落ち、腹の下の炉心に手が届く。',
  personality: '規則に忠実な老兵。何をするにも手順を読み上げる。',
  hint: '赤い円には砲弾が落ちる。踏みつけの衝撃波は、上へ飛ぶかブーストで抜けられる。',
  // 司令官の指示（上から順に、まだ壊れていない部位を狙わせる）
  orders: [
    { part: 'leg', first: 'カザマだ。奴の脚を狙え。四本のうち二本潰せば、あのデカブツは立っていられん。', line: '次の脚だ。もう一本で倒れるぞ！' },
    { part: 'cannon', line: '主砲を黙らせろ。あれが残っていると近づくのも命がけだ。' },
    { part: 'pod', line: '主砲の後ろのミサイル箱を潰せ。空から降ってくる弾が減る。' },
    { part: 'gun', line: '最後に後ろの砲塔だ。' },
  ],
};

const LINES = {
  start: ['こちら第七防衛線、自律要塞ボルグ。所属不明機の進入を確認。規定に従い、排除する。'],
  cannon: ['主砲、照準。…撃て。', '射線上の味方機なし。主砲、発射。'],
  mortar: ['ミサイル、効力射。', '座標送信。曲射開始。'],
  stomp: ['近接防御、実行。', '足元に入るなと、教本に書いてあったろう。'],
  gatling: ['後部砲塔、掃射。'],
  legBroken: ['脚部損傷。…問題ない、歩けずとも撃てる。', '脚が一本、持っていかれた。'],
  cannonBroken: ['主砲沈黙。副兵装で対処を継続する。'],
  podBroken: ['ミサイル箱、応答なし。'],
  gunBroken: ['後部砲塔、沈黙。報告書が長くなるな。'],
  down: ['姿勢制御、喪失…！ 炉心が地面に…！'],
  latched: ['炉心に取りつかれた！ 誰だ、檻を開けたのは！'],
  phase2: ['固定砲台モードへ移行。ここから先へは、一歩も通さん。'],
  recover: ['再起動完了。防衛任務を継続する。'],
  playerHit: ['命中を確認。', 'まだ動くか。しぶとい。'],
  lowHp: ['防衛線…維持…せよ…'],
  defeat: ['任務…完了できず…。後続の部隊へ…通達……'],
};

export class Borg extends Boss {
  constructor(G) {
    super(G, { name: 'ボルグ', height: 18, coreHp: 2200, staggerMax: 100, downDuration: 8.5, radioColor: '#e0a050', lines: LINES });
    this.build();
    this.root.position.set(0, 0, 40);
    this.yaw = Math.PI;
    this.root.rotation.y = this.yaw;
    this.walkPhase = 0;
    this.atkCd = 2;
    this.bodyY = 13;
    this.setState('intro');
  }

  build() {
    // 寸法は blender/borg.py と同じ
    const body = this.body = group(this.root, 0, 13, 0);
    const hullMeshes = [attach(body, 'borg_hull')];
    this.hull = this.addPart({
      name: 'hull', label: '装甲', meshes: hullMeshes, hp: 1e9, armor: 0.15, breakable: false, listed: false, coreShare: 0.5, staggerMul: 0.4,
      colliders: [-9, -3, 3, 9].map((z) => ({ obj: body, off: new THREE.Vector3(0, -0.6, z), r: 5.4 })),
    });

    // 脚 4 本（胴の真下へ伸びる柱）
    this.legs = [];
    const legDefs = [
      { s: -1, z: 1, label: '右前脚' }, { s: 1, z: 1, label: '左前脚' },
      { s: -1, z: -1, label: '右後脚' }, { s: 1, z: -1, label: '左後脚' },
    ];
    // 前脚と後脚、左右で形が違う（FL=左前, FR=右前, BL=左後, BR=右後）
    legDefs.forEach((d, i) => {
      const id = (d.z > 0 ? 'F' : 'B') + (d.s > 0 ? 'L' : 'R');
      const hip = group(body, d.s * 4.4, -4.1, d.z * 8.75);
      const knee = group(hip, 0, -3.2, 0);
      // 前の版のモデル（?models=meshy）は前後の区別がない
      const meshes = hasPiece('borg_upper_' + id)
        ? [attach(hip, 'borg_upper_' + id), attach(knee, 'borg_lower_' + id)]
        : [attach(hip, d.s > 0 ? 'borg_upper_L' : 'borg_upper_R'), attach(knee, 'borg_lower')];
      const part = this.addPart({
        name: 'leg' + i, label: d.label, meshes, hp: 300, armor: 1, staggerMul: 0.04, breakStagger: 42, coreShare: 0.08,
        colliders: [{ obj: hip, off: new THREE.Vector3(0, -1.6, 0), r: 2.6 }, { obj: knee, off: new THREE.Vector3(0, -1.0, 0), r: 2.3 }, { obj: knee, off: new THREE.Vector3(0, -4.2, d.z * 0.8), r: 3.2 }],
        onBreak: () => {
          knee.visible = false;
          this.G.fx.debrisBurst(new THREE.Vector3().setFromMatrixPosition(knee.matrixWorld).setY(6), 10, 16, 4);
          this.radio('legBroken', true);
        },
      });
      this.legs.push({ hip, knee, part, s: d.s, z: d.z, phase: i === 0 || i === 3 ? 0 : Math.PI });
    });

    // 前の連装主砲
    const turret = this.turret = group(body, 0, 2.3, 8.45);
    const barrel = this.barrel = group(turret, 0, 0.3, 2.4);
    barrel.userData.base = 2.4;
    const tm = [attach(turret, 'borg_turret'), attach(barrel, 'borg_barrel')];
    this.muzzle = group(barrel, 0, 0, 4.4);
    this.cannon = this.addPart({
      name: 'cannon', label: '主砲', meshes: tm, hp: 380, armor: 0.85, staggerMul: 0.04, breakStagger: 22,
      colliders: [{ obj: turret, off: new THREE.Vector3(0, 0.2, 0), r: 2.8 }, { obj: barrel, off: new THREE.Vector3(0, 0, 2.5), r: 1.3 }, { obj: barrel, off: new THREE.Vector3(0, 0, 4.0), r: 1.1 }],
      onBreak: () => { this.barrel.rotation.x = 0.45; this.radio('cannonBroken', true); },
    });

    // ミサイル箱（主砲の後ろの左右）
    this.pods = [];
    for (const s of [-1, 1]) {
      const pod = group(body, s * 3.75, 2.6, 3.85);
      const part = this.addPart({
        name: 'pod' + s, label: s < 0 ? '右ミサイル箱' : '左ミサイル箱', meshes: [attach(pod, 'borg_pod')], hp: 230, armor: 1, staggerMul: 0.04, breakStagger: 15,
        colliders: [{ obj: pod, off: new THREE.Vector3(0, 0.2, 0), r: 1.9 }],
        onBreak: () => this.radio('podBroken', true),
      });
      this.pods.push({ pod, part, s });
    }

    // 後部砲塔（後ろ向き。掃射のときはプレイヤーへ回る）
    const gun = this.gun = group(body, 0, 2.0, -9.85);
    gun.rotation.y = Math.PI;
    this.gunSpin = group(gun, 0, 0.6, 1.3);
    const gm = [attach(gun, 'borg_gun_base'), attach(this.gunSpin, 'borg_gun_barrels')];
    this.gunMuzzle = group(this.gunSpin, 0, 0, 2.8);
    this.gunPart = this.addPart({
      name: 'gun', label: '後部砲塔', meshes: gm, hp: 180, armor: 1, staggerMul: 0.04, breakStagger: 12,
      colliders: [{ obj: gun, off: new THREE.Vector3(0, 0.2, 0.3), r: 2.0 }],
      onBreak: () => this.radio('gunBroken', true),
    });

    // 腹の下の炉心（檻に入った光る球）
    const coreG = this.coreG = group(body, 0, -5.0, -0.8);
    const corePiece = attach(coreG, 'borg_core');
    // 塗ってある檻は別の部品。光るのは borg_core だけ
    const coreMeshes = hasPiece('borg_cage') ? [corePiece, attach(coreG, 'borg_cage')] : [corePiece];
    this.coreGlow = findMesh(corePiece, (m) => m.material.name === 'bg_glow' || m.material.name === 'bg_core') || findMesh(corePiece, (m) => m.material.emissive.getHex() !== 0);
    this.coreGlowBase = this.coreGlow.material.emissiveIntensity;
    this.hatches = [];
    this.addPart({
      name: 'core', label: '炉心', isCore: true, meshes: coreMeshes, hp: 1, breakable: false, listed: false,
      colliders: [{ obj: coreG, off: new THREE.Vector3(0, 0, 0), r: 2.6 }],
    });
    // 取りつく位置: 炉心の前（倒れたとき、自機の足が地面に着く高さ）
    this.coreAnchor = group(coreG, 0, -0.4, 2.6);
  }

  // 胴の高さに合わせて脚を外へ開き、足を地面に着ける（腿 3.2、膝から地面 5.7）
  legSplay(bodyY) {
    const h = bodyY - 4.1;
    if (h >= 8.9) return 0;
    let lo = 0, hi = 1.5;
    for (let k = 0; k < 14; k++) {
      const m = (lo + hi) / 2;
      const y = 3.2 * Math.cos(m) + 5.7 * Math.cos(m * 0.45);
      if (y > h) lo = m; else hi = m;
    }
    return (lo + hi) / 2;
  }

  get legsAlive() { return this.legs.filter((l) => !l.part.broken).length; }
  get fortress() { return this.phase >= 2 && this.legsAlive <= 2; }

  onLatched() { this.radio('latched', true); }
  onPartBroken() {}
  onDown() { this.setState('down'); }
  onRecover() {
    if (this.phase === 1) { this.phase = 2; this.radio('phase2', true); } else this.radio('recover', true);
    this.staggerMax = 110;
    this.setState('rise');
  }
  onPlayerDamaged() { if (Math.random() < 0.4) this.radio('playerHit'); }
  onDamaged() { if (this.coreHp < this.maxCoreHp * 0.25) this.radio('lowHp'); }
  coreArmor() { return this.down ? 1 : (this.phase >= 2 ? 0.2 : 0.12); }

  // ---- 動き ----
  think(dt) {
    const G = this.G;
    const pl = G.player;
    const dist = this.distToPlayer();
    const st = this.state;
    const t = this.stateT;
    const S = this.S;

    // 砲塔は常にプレイヤーへ
    if (!this.cannon.broken && !this.down) {
      const rel = angleDiff(this.yaw, yawTo(this.root.position, pl.pos));
      const lock = st === 'cannon' && t > 1.15;
      if (!lock) {
        this.turret.rotation.y = approachAngle(this.turret.rotation.y, clamp(rel, -2.2, 2.2), dt * 1.4);
        this.muzzle.updateWorldMatrix(true, false);
        const mp = new THREE.Vector3().setFromMatrixPosition(this.barrel.matrixWorld);
        const want = Math.atan2(mp.y - pl.center.y, hdist(mp, pl.pos));
        this.barrel.rotation.x = damp(this.barrel.rotation.x, clamp(want, -1.0, 0.5), 3, dt);
      }
    }
    // 後部砲塔はふだん後ろを向き、掃射のときだけプレイヤーへ回る
    if (!this.gunPart.broken && !this.down) {
      const rel = angleDiff(this.yaw, yawTo(this.root.position, pl.pos));
      const want = st === 'gatling' ? rel : Math.PI;
      this.gun.rotation.y = approachAngle(this.gun.rotation.y, want, dt * 2.5);
    }

    let walk = false;
    let bodyTargetY = this.fortress ? 10 : 13 - (4 - this.legsAlive) * 1.0;
    let pitch = 0, roll = 0;
    // 壊れた脚の側へ傾く
    for (const l of this.legs) if (l.part.broken) { pitch += l.z * 0.06; roll -= l.s * 0.06; }

    switch (st) {
      case 'intro':
        if (t > 0.6 && !this.stateData.said) { this.stateData.said = true; this.radio('start', true); }
        if (t > 3) this.setState('idle');
        break;
      case 'idle': {
        const range = this.fortress ? 0 : 30 * S;
        if (!this.fortress && dist > range) walk = true;
        this.facePlayer(dt, this.fortress ? 0.6 : 0.45);
        this.atkCd -= dt;
        if (this.atkCd <= 0) this.chooseAttack(dist);
        break;
      }
      case 'cannon': {
        const d = this.stateData;
        if (!d.started) {
          d.started = true;
          this.radio('cannon');
          G.sound.play('warn');
          const muzzle = this.muzzle;
          const holdDir = new THREE.Vector3();
          let held = false;
          G.combat.beam({
            warn: 1.45, fire: 0.16, width: 3.4, dmg: 26, color: 0xffc060, warnColor: 0xff3020,
            ends: (bt) => {
              muzzle.updateWorldMatrix(true, false);
              const a = new THREE.Vector3().setFromMatrixPosition(muzzle.matrixWorld);
              if (bt < 1.15 || !held) {
                if (bt >= 1.15) held = true;
                holdDir.subVectors(this.G.player.center, a).normalize();
              }
              let len = 220;
              if (holdDir.y < -0.01) len = Math.min(len, a.y / -holdDir.y);
              return [a, a.clone().addScaledVector(holdDir, len)];
            },
            onFire: () => {
              muzzle.updateWorldMatrix(true, false);
              const a = new THREE.Vector3().setFromMatrixPosition(muzzle.matrixWorld);
              let len = 220;
              if (holdDir.y < -0.01) len = Math.min(len, a.y / -holdDir.y);
              const end = a.clone().addScaledVector(holdDir, len);
              G.fx.muzzle(a, 0xffb060, 11);
              G.fx.explosion(a, 1.2);
              if (end.y < 1) { G.fx.explosion(end, 1.6); G.combat.burst(end, 6, 18); }
              G.sound.play('explode', 1.2);
              G.addShake(0.35);
              this.barrel.position.z = this.barrel.userData.base - 1.0;
            },
          });
        }
        this.barrel.position.z = damp(this.barrel.position.z, this.barrel.userData.base, 3, dt);
        if (t > 2.2) this.endAttack();
        break;
      }
      case 'mortar': {
        const d = this.stateData;
        const n = this.phase >= 2 ? 9 : 6;
        d.fired = d.fired ?? 0;
        if (t > 0.5 && d.fired < n && t > 0.5 + d.fired * 0.16) {
          const pods = this.pods.filter((p) => !p.part.broken);
          if (!pods.length) { this.endAttack(); break; }
          if (d.fired === 0) { this.radio('mortar'); }
          const pod = pods[d.fired % pods.length].pod;
          pod.updateWorldMatrix(true, false);
          const from = new THREE.Vector3().setFromMatrixPosition(pod.matrixWorld).add(new THREE.Vector3(0, 3 * S, 0));
          const lead = new THREE.Vector3(pl.vel.x, 0, pl.vel.z).multiplyScalar(1.2);
          const target = pl.pos.clone().add(lead);
          if (d.fired > 0) target.add(new THREE.Vector3(rand(-11, 11), 0, rand(-11, 11)));
          target.y = 0;
          this.lob(from, target, 1.9, 16, 5.5);
          G.fx.smoke(from, 2, 0x6a6058, 0.6);
          G.sound.play('explode', 0.2);
          d.fired++;
        }
        if (t > 0.5 + n * 0.16 + 0.8) this.endAttack();
        break;
      }
      case 'gatling': {
        const d = this.stateData;
        this.facePlayer(dt, 0.7);
        if (t < 0.6) { if (!d.w) { d.w = true; G.sound.play('warn'); this.radio('gatling'); } break; }
        d.cd = (d.cd ?? 0) - dt;
        if (d.cd <= 0 && t < 3.2) {
          d.cd = 0.06;
          this.gunMuzzle.updateWorldMatrix(true, false);
          const from = new THREE.Vector3().setFromMatrixPosition(this.gunMuzzle.matrixWorld);
          // 狙いは少し遅れて追う。横に走れば避けられる
          d.aim = d.aim ?? pl.center.clone();
          d.aim.lerp(pl.center, 1 - Math.exp(-dt * 2.2));
          const dir = d.aim.clone().sub(from).normalize();
          dir.x += rand(-0.03, 0.03); dir.y += rand(-0.02, 0.02); dir.z += rand(-0.03, 0.03);
          G.combat.shell({ pos: from, vel: dir.multiplyScalar(90), r: 0.45, dmg: 5, color: 0xffa040, look: 'tracer', life: 2.5 });
          G.fx.muzzle(from, 0xffc060, 2.6);
          G.sound.play('rifle');
        }
        if (t > 3.6) this.endAttack();
        break;
      }
      case 'stomp': {
        const d = this.stateData;
        if (!d.m) {
          d.m = true;
          G.sound.play('warn');
          G.fx.marker(this.root.position, 14 * S, 1.1);
          this.radio('stomp');
        }
        if (t < 1.1) { bodyTargetY += 3; pitch -= 0.12; }
        else if (!d.slam) {
          d.slam = true;
          this.slam();
          if (this.phase >= 2) G.combat.after(0.7, () => { if (!this.dead && !this.down) this.slam(); });
        }
        if (t > 2.2) this.endAttack();
        break;
      }
      case 'barrage': {
        const d = this.stateData;
        d.fired = d.fired ?? 0;
        if (d.fired === 0 && t > 0.1) this.radio('mortar');
        const n = 14;
        if (t > 0.4 && d.fired < n && t > 0.4 + d.fired * 0.09) {
          const a = d.fired * 0.9 + this.yaw;
          const r = 14 * S + d.fired * 3.5;
          const target = new THREE.Vector3(this.root.position.x + Math.sin(a) * r, 0, this.root.position.z + Math.cos(a) * r);
          if (d.fired % 4 === 3) target.copy(pl.pos).setY(0);
          const from = this.body.localToWorld(new THREE.Vector3(0, 6, -2));
          this.lob(from, target, 1.8, 16, 5.5);
          G.sound.play('explode', 0.15);
          d.fired++;
        }
        if (t > 0.4 + n * 0.09 + 1) this.endAttack();
        break;
      }
      case 'down': {
        bodyTargetY = 8;
        pitch = 0.08; roll = 0.05;
        break;
      }
      case 'rise': {
        if (t > 1.5) this.setState('idle');
        break;
      }
    }

    // 体の高さ・傾き
    this.body.position.y = damp(this.body.position.y, bodyTargetY, st === 'stomp' && t > 1.1 ? 30 : 3, dt);
    this.body.rotation.x = damp(this.body.rotation.x, pitch, 4, dt);
    this.body.rotation.z = damp(this.body.rotation.z, roll, 4, dt);

    // ハッチの開閉と炉心の光
    const open = this.down ? 1 : 0;
    for (const h of this.hatches) h.h.rotation.z = damp(h.h.rotation.z, h.s * open * 1.9, 4, dt);
    this.coreGlow.material.emissiveIntensity = this.coreGlowBase * ((this.down ? 2.5 : 0.6) + Math.sin(G.time * 8) * 0.3);

    // 歩く
    if (walk && this.legsAlive >= 3) {
      const speed = this.legsAlive === 4 ? 6 : 3.8;
      const fw = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
      this.root.position.addScaledVector(fw, speed * dt);
      this.walkPhase += dt * 2.0;
      if (Math.sin(this.walkPhase) > 0.97 && !this._stepped) { this._stepped = true; G.sound.play('stomp'); G.addShake(0.1, this.root.position); }
      if (Math.sin(this.walkPhase) < 0.5) this._stepped = false;
    }
    const r = Math.hypot(this.root.position.x, this.root.position.z);
    if (r > 88) this.root.position.multiplyScalar(88 / r);
    // 脚: 胴が下がった分だけ外へ開いて踏ん張る。歩くときは前後に振る
    const splay = this.legSplay(this.body.position.y);
    for (const l of this.legs) {
      const ph = this.walkPhase + l.phase;
      const amp = walk ? 1 : 0;
      l.hip.rotation.x = damp(l.hip.rotation.x, Math.sin(ph) * 0.16 * amp, 6, dt);
      l.hip.rotation.z = l.s * splay;
      const lift = Math.max(0, Math.cos(ph)) * 0.2 * amp;
      l.knee.rotation.z = -l.s * splay * 0.55;
      l.knee.rotation.x = damp(l.knee.rotation.x, -lift, 6, dt);
    }
  }

  lob(from, target, T, dmg, blast) {
    const G = this.G;
    const g = 30;
    const vel = new THREE.Vector3((target.x - from.x) / T, (target.y - from.y + 0.5 * g * T * T) / T, (target.z - from.z) / T);
    const marker = G.fx.marker(target, blast, T, 0xff4020);
    G.combat.shell({ pos: from, vel, grav: g, r: 1.3, dmg, blast, color: 0xff6030, trail: 0xff8040, marker, size: 0.9, life: T + 1 });
  }

  slam() {
    const G = this.G;
    const S = this.S;
    G.sound.play('stomp');
    G.addShake(0.8);
    G.hitstop(0.05);
    G.combat.ring({ pos: this.root.position, r0: 6 * S, speed: 36, maxR: 42 * S, height: 3, dmg: 20 });
    G.combat.burst(this.root.position.clone().setY(1), 10 * S, 22, 6 * S);
    for (let i = 0; i < 10; i++) G.fx.smoke(this.root.position.clone().add(new THREE.Vector3(rand(-8, 8) * S, 0.5, rand(-8, 8) * S)), 5 * S, 0x9a8466, 1.4);
  }

  chooseAttack(dist) {
    const opts = [];
    if (dist < 26 * this.S) opts.push(['stomp', 6]);
    if (!this.cannon.broken) opts.push(['cannon', 3]);
    if (this.pods.some((p) => !p.part.broken)) opts.push(['mortar', 3]);
    if (!this.gunPart.broken && dist < 95) opts.push(['gatling', 2.5]);
    if (this.phase >= 2) opts.push(['barrage', 2.5]);
    if (!opts.length) opts.push(['stomp', 1]);
    let sum = opts.reduce((a, o) => a + o[1], 0);
    let r = Math.random() * sum;
    // 同じ技を連続しにくくする
    for (const o of opts) { if (o[0] === this.lastAtk) r -= o[1] * 0.5; }
    let choice = opts[0][0];
    for (const o of opts) { r -= o[1]; if (r <= 0) { choice = o[0]; break; } }
    this.lastAtk = choice;
    this.setState(choice);
  }
  endAttack() {
    this.atkCd = rand(1.2, 2.2) * (this.phase >= 2 ? 0.7 : 1);
    this.setState('idle');
  }

  dyingPose(dt) {
    this.body.position.y = damp(this.body.position.y, 6.5, 0.8, dt);
    this.body.rotation.z = damp(this.body.rotation.z, 0.25, 0.8, dt);
    this.body.rotation.x = damp(this.body.rotation.x, 0.15, 0.8, dt);
  }
}
