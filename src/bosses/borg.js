import * as THREE from 'three';
import { Boss } from '../boss.js';
import { mat, glow, box, cyl, group, sphere, rand, damp, clamp, yawTo, angleDiff, approachAngle, hdist } from '../util.js';

// ボルグ: 四脚の移動要塞。遅く硬く、手順どおりに撃ってくる律儀な老兵。
export const BORG_INFO = {
  id: 'borg',
  name: 'ボルグ',
  title: '第七防衛線 自律要塞',
  theme: 'noon',
  music: 'borg',
  color: '#e0a050',
  stars: 1,
  blurb: '四本脚で歩く移動要塞。主砲・迫撃砲・機銃と、近づくと踏みつけ。脚を2本壊すと倒れ、背中の炉心がむき出しになる。',
  personality: '規則に忠実な老兵。何をするにも手順を読み上げる。',
  hint: '赤い円には砲弾が落ちる。踏みつけの衝撃波はジャンプで越えられる。',
};

const LINES = {
  start: ['こちら第七防衛線、自律要塞ボルグ。所属不明機の進入を確認。規定に従い、排除する。'],
  cannon: ['主砲、照準。…撃て。', '射線上の味方機なし。主砲、発射。'],
  mortar: ['迫撃砲、効力射。', '座標送信。砲撃開始。'],
  stomp: ['近接防御、実行。', '足元に入るなと、教本に書いてあったろう。'],
  gatling: ['機銃、掃射。'],
  legBroken: ['脚部損傷。…問題ない、歩けずとも撃てる。', '脚が一本、持っていかれた。'],
  cannonBroken: ['主砲沈黙。副兵装で対処を継続する。'],
  podBroken: ['迫撃砲ポッド、応答なし。'],
  gunBroken: ['機銃喪失。報告書が長くなるな。'],
  down: ['姿勢制御、喪失…！ 背部ハッチ、閉鎖できない…！'],
  latched: ['背部に異物！ 誰だ、点検口を開けたのは！'],
  phase2: ['固定砲台モードへ移行。ここから先へは、一歩も通さん。'],
  recover: ['再起動完了。防衛任務を継続する。'],
  playerHit: ['命中を確認。', 'まだ動くか。しぶとい。'],
  lowHp: ['防衛線…維持…せよ…'],
  defeat: ['任務…完了できず…。後続の部隊へ…通達……'],
};

export class Borg extends Boss {
  constructor(G) {
    super(G, { name: 'ボルグ', coreHp: 2200, staggerMax: 100, downDuration: 8.5, radioColor: '#e0a050', lines: LINES });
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
    const armor = mat(0x9a8a5c, { metalness: 0.5, roughness: 0.65 });
    const armor2 = mat(0x7d7048, { metalness: 0.5, roughness: 0.7 });
    const dark = mat(0x3d3b35, { metalness: 0.6, roughness: 0.6 });
    const stripe = mat(0xd0702a, { metalness: 0.3, roughness: 0.6 });
    const eye = glow(0xffd040);

    const body = this.body = group(this.root, 0, 13, 0);
    const hullMeshes = [
      box(body, 14, 6, 22, armor, 0, 0, 0),
      box(body, 12, 2, 18, armor2, 0, 3.6, -1),
      box(body, 14.4, 0.8, 4, stripe, 0, 1.5, 9),
      box(body, 10, 3, 4, dark, 0, -2, 10.5, 0.3, 0, 0),
      box(body, 4, 1.2, 1.2, eye, 0, 0.5, 11.2),
    ];
    for (let i = 0; i < 4; i++) hullMeshes.push(box(body, 1, 1, 18, dark, -6 + i * 4, -3.2, 0));
    this.hull = this.addPart({
      name: 'hull', label: '装甲', meshes: hullMeshes, hp: 1e9, armor: 0.15, breakable: false, listed: false, coreShare: 0.5, staggerMul: 0.4,
      colliders: [{ obj: body, off: new THREE.Vector3(0, 0, -6.5), r: 5.6 }, { obj: body, off: new THREE.Vector3(0, 0, 0), r: 6 }, { obj: body, off: new THREE.Vector3(0, 0, 6.5), r: 5.6 }],
    });

    // 脚 4 本
    this.legs = [];
    const legDefs = [
      { s: -1, z: 1, label: '右前脚' }, { s: 1, z: 1, label: '左前脚' },
      { s: -1, z: -1, label: '右後脚' }, { s: 1, z: -1, label: '左後脚' },
    ];
    legDefs.forEach((d, i) => {
      const hip = group(body, d.s * 6.5, -1, d.z * 8);
      const meshes = [];
      meshes.push(box(hip, 3, 3, 3, dark, 0, 0, 0));
      meshes.push(box(hip, 8.5, 2.4, 2.6, armor, d.s * 4.2, 1.1, 0, 0, 0, d.s * 0.26));
      const knee = group(hip, d.s * 8, 2.2, 0);
      meshes.push(box(knee, 3.2, 3.2, 3.2, dark, 0, 0, 0));
      meshes.push(box(knee, 2.6, 13, 2.8, armor2, 0, -7, 0));
      meshes.push(box(knee, 2.9, 1, 2.9, stripe, 0, -4, 0));
      meshes.push(box(knee, 4.6, 1.4, 5, dark, 0, -13.7, 0.4));
      const part = this.addPart({
        name: 'leg' + i, label: d.label, meshes, hp: 300, armor: 1, staggerMul: 0.04, breakStagger: 42, coreShare: 0.08,
        colliders: [{ obj: knee, off: new THREE.Vector3(0, -1, 0), r: 2.6 }, { obj: knee, off: new THREE.Vector3(0, -6.5, 0), r: 2.3 }, { obj: knee, off: new THREE.Vector3(0, -11.5, 0), r: 2.3 }],
        onBreak: () => {
          knee.visible = false;
          this.G.fx.debrisBurst(new THREE.Vector3().setFromMatrixPosition(knee.matrixWorld).setY(4), 10, 10, 2.5);
          this.radio('legBroken', true);
        },
      });
      this.legs.push({ hip, knee, part, s: d.s, z: d.z, phase: i === 0 || i === 3 ? 0 : Math.PI });
    });

    // 主砲の砲塔
    const turret = this.turret = group(body, 0, 4.6, 2);
    const tm = [box(turret, 8, 3.4, 8, armor, 0, 0, 0), box(turret, 6, 1, 6, dark, 0, 2, -0.5), box(turret, 8.2, 0.6, 2, stripe, 0, 0.6, 3)];
    const barrel = this.barrel = group(turret, 0, 0.6, 3.5);
    tm.push(cyl(barrel, 0.9, 1.2, 16, dark, 0, 0, 8, Math.PI / 2, 0, 0, 10));
    tm.push(cyl(barrel, 1.4, 1.4, 2.4, armor2, 0, 0, 15, Math.PI / 2, 0, 0, 10));
    this.muzzle = group(barrel, 0, 0, 16.5);
    this.cannon = this.addPart({
      name: 'cannon', label: '主砲', meshes: tm, hp: 380, armor: 0.85, staggerMul: 0.04, breakStagger: 22,
      colliders: [{ obj: turret, off: new THREE.Vector3(0, 0, 0), r: 4.3 }, { obj: barrel, off: new THREE.Vector3(0, 0, 8), r: 1.7 }, { obj: barrel, off: new THREE.Vector3(0, 0, 14), r: 1.7 }],
      onBreak: () => { this.barrel.rotation.x = 0.45; this.radio('cannonBroken', true); },
    });

    // 迫撃砲ポッド（左右）
    this.pods = [];
    for (const s of [-1, 1]) {
      const pod = group(body, s * 8.6, 2.2, -4);
      const pm = [box(pod, 4, 4, 7.5, armor2, 0, 0, 0), box(pod, 4.2, 0.6, 7.7, stripe, 0, 1.2, 0)];
      for (let k = 0; k < 3; k++) pm.push(cyl(pod, 0.7, 0.7, 2.4, dark, 0, 2.6, -2.2 + k * 2.2));
      const part = this.addPart({
        name: 'pod' + s, label: s < 0 ? '右迫撃砲' : '左迫撃砲', meshes: pm, hp: 230, armor: 1, staggerMul: 0.04, breakStagger: 15,
        colliders: [{ obj: pod, off: new THREE.Vector3(0, 0, -1.8), r: 3 }, { obj: pod, off: new THREE.Vector3(0, 0, 1.8), r: 3 }],
        onBreak: () => this.radio('podBroken', true),
      });
      this.pods.push({ pod, part, s });
    }

    // 機銃（前面の下）
    const gun = this.gun = group(body, 0, -3.4, 11.5);
    const gm = [box(gun, 3, 2.2, 3, dark, 0, 0, 0)];
    this.gunSpin = group(gun, 0, 0, 1.5);
    for (let k = 0; k < 5; k++) {
      const a = (k / 5) * Math.PI * 2;
      gm.push(cyl(this.gunSpin, 0.22, 0.22, 4, armor2, Math.cos(a) * 0.6, Math.sin(a) * 0.6, 2, Math.PI / 2, 0, 0, 6));
    }
    this.gunMuzzle = group(gun, 0, 0, 5.5);
    this.gunPart = this.addPart({
      name: 'gun', label: '機銃', meshes: gm, hp: 180, armor: 1, staggerMul: 0.04, breakStagger: 12,
      colliders: [{ obj: gun, off: new THREE.Vector3(0, 0, 1), r: 2.4 }],
      onBreak: () => this.radio('gunBroken', true),
    });

    // 背中の炉心とハッチ
    const coreG = group(body, 0, 3.3, -8);
    const coreMesh = sphere(coreG, 2.4, mat(0xff5020, { emissive: 0xff3010, emissiveIntensity: 1.2 }), 0, -0.6, 0, 14);
    this.coreGlow = coreMesh;
    this.hatches = [];
    for (const s of [-1, 1]) {
      const h = group(coreG, s * 3, 1.2, 0);
      box(h, 3, 0.7, 6, armor, -s * 1.5, 0, 0);
      this.hatches.push({ h, s });
    }
    this.addPart({
      name: 'core', label: '炉心', isCore: true, meshes: [coreMesh], hp: 1, breakable: false, listed: false,
      colliders: [{ obj: coreG, off: new THREE.Vector3(0, -0.4, 0), r: 3.0 }],
    });
    this.coreAnchor = group(coreG, 0, 4.5, -1.5);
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

    // 砲塔は常にプレイヤーへ
    if (!this.cannon.broken && !this.down) {
      const rel = angleDiff(this.yaw, yawTo(this.root.position, pl.pos));
      const lock = st === 'cannon' && t > 1.15;
      if (!lock) {
        this.turret.rotation.y = approachAngle(this.turret.rotation.y, clamp(rel, -2.2, 2.2), dt * 1.4);
        this.muzzle.updateWorldMatrix(true, false);
        const mp = new THREE.Vector3().setFromMatrixPosition(this.barrel.matrixWorld);
        const want = Math.atan2(mp.y - pl.center.y, hdist(mp, pl.pos));
        this.barrel.rotation.x = damp(this.barrel.rotation.x, clamp(want, -0.3, 0.5), 3, dt);
      }
    }
    this.gunSpin.rotation.z += dt * (st === 'gatling' ? 25 : 1);

    let walk = false;
    let bodyTargetY = this.fortress ? 8.5 : 13 - (4 - this.legsAlive) * 1.2;
    let pitch = 0, roll = 0;
    // 壊れた脚の側へ傾く
    for (const l of this.legs) if (l.part.broken) { pitch += l.z * 0.06; roll -= l.s * 0.06; }

    switch (st) {
      case 'intro':
        if (t > 0.6 && !this.stateData.said) { this.stateData.said = true; this.radio('start', true); }
        if (t > 3) this.setState('idle');
        break;
      case 'idle': {
        const range = this.fortress ? 0 : 34;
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
            warn: 1.45, fire: 0.16, width: 2.4, dmg: 26, color: 0xffc060, warnColor: 0xff3020,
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
              G.fx.muzzle(a, 0xffe0a0);
              G.fx.explosion(a, 0.8);
              if (end.y < 1) { G.fx.explosion(end, 1.6); G.combat.burst(end, 6, 18); }
              G.sound.play('explode', 1.2);
              G.addShake(0.35);
              this.barrel.position.z = 1.5;
            },
          });
        }
        this.barrel.position.z = damp(this.barrel.position.z, 3.5, 3, dt);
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
          const from = new THREE.Vector3().setFromMatrixPosition(pod.matrixWorld).add(new THREE.Vector3(0, 3, 0));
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
          G.combat.shell({ pos: from, vel: dir.multiplyScalar(90), r: 0.45, dmg: 5, color: 0xffa040, life: 2.5 });
          G.fx.muzzle(from, 0xffc060);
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
          G.fx.marker(this.root.position, 14, 1.1);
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
          const r = 14 + d.fired * 3;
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
        bodyTargetY = 5;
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
    this.coreGlow.material.emissiveIntensity = (this.down ? 2.5 : 0.6) + Math.sin(G.time * 8) * 0.3;

    // 歩く
    if (walk && this.legsAlive >= 3) {
      const speed = this.legsAlive === 4 ? 4.2 : 2.6;
      const fw = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
      this.root.position.addScaledVector(fw, speed * dt);
      this.walkPhase += dt * 2.0;
      if (Math.sin(this.walkPhase) > 0.97 && !this._stepped) { this._stepped = true; G.sound.play('stomp'); G.addShake(0.1, this.root.position); }
      if (Math.sin(this.walkPhase) < 0.5) this._stepped = false;
    }
    const r = Math.hypot(this.root.position.x, this.root.position.z);
    if (r > 95) this.root.position.multiplyScalar(95 / r);
    for (const l of this.legs) {
      const ph = this.walkPhase + l.phase;
      const amp = walk ? 1 : 0;
      l.hip.rotation.y = damp(l.hip.rotation.y, Math.sin(ph) * 0.22 * amp * l.s, 6, dt);
      const lift = Math.max(0, Math.cos(ph)) * 0.18 * amp;
      const splay = this.down ? 0.35 : (this.fortress ? 0.3 : 0);
      l.knee.rotation.z = damp(l.knee.rotation.z, l.s * (lift + splay), 6, dt);
    }
  }

  lob(from, target, T, dmg, blast) {
    const G = this.G;
    const g = 30;
    const vel = new THREE.Vector3((target.x - from.x) / T, (target.y - from.y + 0.5 * g * T * T) / T, (target.z - from.z) / T);
    const marker = G.fx.marker(target, blast, T, 0xff4020);
    G.combat.shell({ pos: from, vel, grav: g, r: 0.9, dmg, blast, color: 0xff6030, trail: 0xff8040, marker, size: 0.9, life: T + 1 });
  }

  slam() {
    const G = this.G;
    G.sound.play('stomp');
    G.addShake(0.8);
    G.hitstop(0.05);
    G.combat.ring({ pos: this.root.position, r0: 6, speed: 30, maxR: 50, height: 2.4, dmg: 20 });
    G.combat.burst(this.root.position.clone().setY(1), 10, 22, 6);
    for (let i = 0; i < 10; i++) G.fx.smoke(this.root.position.clone().add(new THREE.Vector3(rand(-8, 8), 0.5, rand(-8, 8))), 5, 0x9a8466, 1.4);
  }

  chooseAttack(dist) {
    const opts = [];
    if (dist < 26) opts.push(['stomp', 6]);
    if (!this.cannon.broken) opts.push(['cannon', 3]);
    if (this.pods.some((p) => !p.part.broken)) opts.push(['mortar', 3]);
    if (!this.gunPart.broken && dist < 70) opts.push(['gatling', 2.5]);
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
    this.body.position.y = damp(this.body.position.y, 3, 0.8, dt);
    this.body.rotation.z = damp(this.body.rotation.z, 0.25, 0.8, dt);
    this.body.rotation.x = damp(this.body.rotation.x, 0.15, 0.8, dt);
  }
}
