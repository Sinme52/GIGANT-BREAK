import * as THREE from 'three';
import { Boss } from '../boss.js';
import { group, rand, damp, clamp, yawTo, angleDiff, approachAngle, hdist } from '../util.js';
import { attach, findMesh } from '../models.js';

// ドレッジ: キャタピラで走る採掘機。右腕のドリルで突っ込み、地面に潜って足元から突き上げ、左のショベルで岩を投げる。
export const DREDGE_INFO = {
  id: 'dredge',
  name: 'ドレッジ',
  title: '第三採掘区 自律掘削機',
  theme: 'haze',
  music: 'dredge',
  color: '#e8b830',
  stars: 2,
  blurb: '右腕のドリルで地面を掘り進む採掘機。ドリル突進、地面に潜って足元から突き上げ、ショベルで岩を投げる。キャタピラを壊すと鈍り、ドリルを壊すと潜れなくなる。崩れると胸の格子が開き、炉心に手が届く。',
  personality: '口の悪い現場監督。「ここは俺の現場だ」。',
  hint: '地面に赤い円が出たら真下から来る。円の外へ逃げろ。',
  orders: [
    { part: 'track', first: 'カザマだ。あの採掘機はキャタピラで突っ込んでくる。まず足回りを止めろ。', line: 'もう片方のキャタピラだ！ 止めれば突進は鈍る！' },
    { part: 'drill', line: '右腕のドリルを潰せ。あれが無ければ地面に潜れん。' },
    { part: 'turbine', line: '背中の吸気タービンを狙え。息を止めてやれ。' },
    { part: 'claw', line: '最後に左のショベルだ。岩を投げてくるぞ。' },
  ],
};

const LINES = {
  start: ['おいおい、誰の許可でここに入った？ ここは俺の現場だ。…まとめて埋めてやる。'],
  charge: ['どけどけ！ 掘削中だ！', 'ドリル全開！ 道を空けろ！'],
  burrow: ['ちょっと潜るぞ。足元に気をつけな。', '地下から失礼するぜ！'],
  rocks: ['土砂の搬出だ、受け取れ！', 'ほらよ、お届け物だ！'],
  smash: ['近ぇんだよ！', '現場で立ち止まるな！'],
  geyser: ['地盤がゆるんでるぜ。どこが抜けるかな？'],
  trackBroken: ['キャタピラが…！ 修理代は誰が払うんだ！', '足回りをやられた！'],
  drillBroken: ['俺のドリルが！ 特注品だぞ、それ！'],
  clawBroken: ['ショベルがいかれた！ くそっ、手作業かよ！'],
  turbineBroken: ['吸気が足りねえ…エンジンが咳き込んでやがる。'],
  down: ['うおっ、重心が…！ 胸の格子が開いちまう！'],
  latched: ['てめえ、炉心に触るな！ 降りろ！'],
  phase2: ['休憩は終わりだ。残業してでも片付けてやる！'],
  recover: ['よっこらせ…作業再開だ。'],
  playerHit: ['ヘルメットかぶってこいよ！', 'へっ、当たったな。'],
  lowHp: ['工期…守れ…ねえ…'],
  defeat: ['くそ…今日は…早上がりだ……'],
};

// 寸法は blender/dredge.py と同じ
const WAIST_Y = 7.2;
const FINGERS = [[-1.35, 0], [0.7, 1.2], [0.7, -1.2]];
const FORE = { x: -0.2, z: 0.12 };
const BURY = -30;   // 潜る深さ（倍率を掛ける前）

export class Dredge extends Boss {
  constructor(G) {
    super(G, { name: 'ドレッジ', height: 24.6, coreHp: 2300, staggerMax: 100, downDuration: 8.5, radioColor: '#e8b830', lines: LINES });
    this.build();
    this.root.position.set(0, 0, 42);
    this.yaw = Math.PI;
    this.root.rotation.y = this.yaw;
    this.atkCd = 2;
    this.drillSpeed = 2;
    this.fanSpeed = 6;
    this.smokeT = 0;
    this.roll = 0;
    this.setState('intro');
  }

  build() {
    const root = this.root;
    // キャタピラ（左右で同じ形。位置で別の形が選ばれる）
    this.tracks = [];
    for (const s of [-1, 1]) {
      const g = group(root, s * 5.0, 0, -0.8);
      const part = this.addPart({
        name: 'track' + (s < 0 ? 'R' : 'L'), label: s < 0 ? '右キャタピラ' : '左キャタピラ', meshes: [attach(g, 'dr_track')],
        hp: 300, armor: 1, staggerMul: 0.05, breakStagger: 38, coreShare: 0.08,
        colliders: [{ obj: g, off: new THREE.Vector3(0, 2.4, 2.4), r: 2.9 }, { obj: g, off: new THREE.Vector3(0, 2.4, -2.0), r: 2.9 }, { obj: g, off: new THREE.Vector3(0, 5.0, -2.5), r: 2.2 }],
        onBreak: () => { g.rotation.z = s * 0.12; g.position.y = -0.4; this.radio('trackBroken', true); },
      });
      this.tracks.push({ g, part, s });
    }
    const pelvis = attach(root, 'dr_pelvis');

    // 上半身（腰で旋回する）
    const body = this.body = group(root, 0, WAIST_Y, 0);
    const hull = attach(body, 'dr_hull');
    const cab = this.cab = group(body, 0, 16.8 - WAIST_Y, 4.6);
    const cabMesh = attach(cab, 'dr_cab');
    this.lamps = findMesh(cabMesh, (m) => m.material.emissive && m.material.emissive.getHex() !== 0);
    this.grille = group(body, 0, 15.6 - WAIST_Y, 4.5);
    const grilleMesh = attach(this.grille, 'dr_grille');

    // 肩と腕
    const arm = (s) => {
      const sh = group(body, s * 7.4, 16.2 - WAIST_Y, 1.0);
      const meshes = [attach(sh, s > 0 ? 'dr_shoulder_L' : 'dr_shoulder_R'), attach(sh, s > 0 ? 'dr_uarm_L' : 'dr_uarm_R')];
      const el = group(sh, s * 3.4, -4.0, 0.6, FORE.x, 0, s * FORE.z);
      return { sh, el, meshes };
    };
    this.armR = arm(-1);
    this.armL = arm(1);
    this.hull = this.addPart({
      name: 'hull', label: '装甲', meshes: [hull, pelvis, cabMesh, grilleMesh, ...this.armR.meshes, ...this.armL.meshes], hp: 1e9, armor: 0.15, breakable: false, listed: false, coreShare: 0.5, staggerMul: 0.4,
      colliders: [
        { obj: body, off: new THREE.Vector3(0, 9.5, 0.5), r: 5.4 }, { obj: body, off: new THREE.Vector3(0, 8.6, -3.6), r: 4.2 }, { obj: body, off: new THREE.Vector3(0, 3.2, 1.0), r: 3.6 },
        { obj: this.armR.sh, off: new THREE.Vector3(-0.9, 0.5, 0.3), r: 3.4 }, { obj: this.armL.sh, off: new THREE.Vector3(0.9, 0.5, 0.3), r: 3.4 },
        { obj: cab, off: new THREE.Vector3(0, 1.7, 1.2), r: 2.0 },
      ],
    });

    // 右腕のドリル
    const elR = this.armR.el;
    this.drill = group(elR, 0, -2.2, 0);
    this.drillTip = group(this.drill, 0, -8.6, 0);
    this.drillPart = this.addPart({
      name: 'drill', label: 'ドリル', meshes: [attach(elR, 'dr_drill_arm'), attach(this.drill, 'dr_drill')], hp: 340, armor: 0.9, staggerMul: 0.04, breakStagger: 26, coreShare: 0.1,
      colliders: [{ obj: elR, off: new THREE.Vector3(0, -1.2, 0), r: 2.9 }, { obj: this.drill, off: new THREE.Vector3(0, -3.0, 0), r: 2.5 }, { obj: this.drill, off: new THREE.Vector3(0, -6.0, 0), r: 1.6 }],
      onBreak: () => { this.drill.rotation.z = 0.5; this.drill.position.y -= 0.6; this.radio('drillBroken', true); },
    });

    // 左腕の三本爪（ショベル）
    const elL = this.armL.el;
    this.wrist = group(elL, 0, -3.9, 0);
    this.fingers = [];
    const clawMeshes = [attach(elL, 'dr_claw_arm')];
    for (const [x, z] of FINGERS) {
      const fy = group(this.wrist, x, 0, z, 0, Math.atan2(-x, -z), 0);
      const fh = group(fy);
      fh.rotation.x = -0.5;
      clawMeshes.push(attach(fh, 'dr_finger'));
      this.fingers.push(fh);
    }
    this.clawTip = group(this.wrist, 0, -6.0, 0);
    this.claw = this.addPart({
      name: 'claw', label: 'ショベル', meshes: clawMeshes, hp: 300, armor: 1, staggerMul: 0.04, breakStagger: 22, coreShare: 0.1,
      colliders: [{ obj: elL, off: new THREE.Vector3(0.2, -2.0, 0), r: 2.8 }, { obj: this.wrist, off: new THREE.Vector3(0, -3.2, 0), r: 2.8 }],
      onBreak: () => { for (const f of this.fingers) f.rotation.x = 0.6; this.radio('clawBroken', true); },
    });

    // 背中の吸気タービン 2 基
    this.turbines = [];
    for (const s of [-1, 1]) {
      const g = group(body, s * 4.95, 21.2 - WAIST_Y, -2.2);
      const fan = group(g);
      const part = this.addPart({
        name: 'turbine' + (s < 0 ? 'R' : 'L'), label: s < 0 ? '右タービン' : '左タービン', meshes: [attach(g, 'dr_turbine'), attach(fan, 'dr_fan')],
        hp: 210, armor: 1, staggerMul: 0.05, breakStagger: 18, coreShare: 0.08,
        colliders: [{ obj: g, off: new THREE.Vector3(0, 0, 0), r: 3.0 }],
        onBreak: () => this.radio('turbineBroken', true),
      });
      this.turbines.push({ g, fan, part, s });
    }

    // 胸の檻の奥の炉心
    const coreG = this.coreG = group(body, 0, 13.8 - WAIST_Y, 3.4);
    const corePiece = attach(coreG, 'dr_core');
    this.coreGlow = findMesh(corePiece, (m) => m.material.name === 'dr_core') || findMesh(corePiece, (m) => m.material.emissive.getHex() !== 0);
    this.coreGlowBase = this.coreGlow.material.emissiveIntensity;
    this.addPart({
      name: 'core', label: '炉心', isCore: true, meshes: [corePiece], hp: 1, breakable: false, listed: false,
      colliders: [{ obj: coreG, off: new THREE.Vector3(0, 0, 0.6), r: 2.4 }],
    });
    this.coreAnchor = group(coreG, 0, -1.0, 3.4);
  }

  get tracksAlive() { return this.tracks.filter((t) => !t.part.broken).length; }
  get canBurrow() { return !this.drillPart.broken && this.turbines.some((t) => !t.part.broken); }

  onLatched() { this.radio('latched', true); }
  onDown() { this.setState('down'); this.setBuried(false); }
  onRecover() {
    if (this.phase === 1) { this.phase = 2; this.radio('phase2', true); } else this.radio('recover', true);
    this.staggerMax = 110;
    this.setState('rise');
  }
  onPlayerDamaged() { if (Math.random() < 0.4) this.radio('playerHit'); }
  onDamaged() { if (this.coreHp < this.maxCoreHp * 0.25) this.radio('lowHp'); }
  coreArmor() { return this.down ? 1 : (this.phase >= 2 ? 0.2 : 0.12); }

  setBuried(b) {
    for (const p of this.parts) p.enabled = !b;
    this.root.visible = !b;
    this.hidden = b;
  }

  // ---- 動き ----
  think(dt) {
    const G = this.G;
    const pl = G.player;
    const dist = this.distToPlayer();
    const st = this.state;
    const t = this.stateT;
    const d = this.stateData;
    const S = this.S;
    const bury = BURY * S;
    const fw = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));

    let drive = 0;           // キャタピラの速さ
    let twist = clamp(angleDiff(this.yaw, yawTo(this.root.position, pl.pos)), -1.3, 1.3);  // 上半身の向き
    let lean = 0, bodyY = WAIST_Y;
    let armR = 0, armL = 0, foreR = FORE.x, foreL = FORE.x, grip = -0.5;
    let drillSpin = 2, fanSpin = 6;
    let rootY = 0;

    switch (st) {
      case 'intro':
        if (t > 0.6 && !d.said) { d.said = true; this.radio('start', true); }
        drillSpin = 8;
        if (t > 3) this.setState('idle');
        break;
      case 'idle': {
        this.turnTo(dt, 0.55);
        if (dist > 27 * S) drive = 1;
        this.atkCd -= dt;
        if (this.atkCd <= 0) this.chooseAttack(dist);
        break;
      }
      case 'charge': {
        // ドリルを前へ構え、帯の上をまっすぐ突っ込む
        armR = -1.25; foreR = -0.2; twist = 0; drillSpin = 30;
        if (!d.phase) { d.phase = 'wind'; G.sound.play('warn'); this.radio('charge'); }
        if (d.phase === 'wind') {
          if (t < 0.8) this.turnTo(dt, 2.2);
          else if (!d.lane) {
            d.dir = fw.clone();
            d.lane = G.fx.lane(this.root.position, this.root.position.clone().addScaledVector(d.dir, 72), 9 * S, 0.5);
          }
          if (t > 1.3) { d.phase = 'dash'; d.t0 = t; G.sound.play('dash'); }
        } else if (d.phase === 'dash') {
          const sp = this.tracksAlive === 2 ? 60 : (this.tracksAlive === 1 ? 39 : 24);
          this.root.position.addScaledVector(d.dir, sp * dt);
          drillSpin = 40;
          if (Math.random() < dt * 30) G.fx.smoke(this.root.position.clone().add(new THREE.Vector3(rand(-4, 4) * S, 0.5, rand(-4, 4) * S)), 4 * S, 0x9a8466, 1.2);
          const tip = this.drillTip.getWorldPosition(new THREE.Vector3());
          if (!d.hit && (tip.distanceTo(pl.center) < 6 * S || hdist(this.root.position, pl.pos) < 7 * S) && pl.pos.y < 16 * S) {
            d.hit = true;
            pl.damage(30, tip);
            G.hitstop(0.06);
          }
          if (t - d.t0 > 72 / sp) { d.phase = 'rec'; d.t0 = t; G.addShake(0.3); }
        } else if (t - d.t0 > 0.8) this.endAttack();
        break;
      }
      case 'burrow': {
        // ドリルで地面に潜り、足元へ回って突き上げる
        if (!d.phase) { d.phase = 'dig'; this.radio('burrow'); G.sound.play('warn'); }
        armR = 0.3; foreR = 0.5; armL = 0.2; drillSpin = 45; fanSpin = 30;
        if (d.phase === 'dig') {
          rootY = bury * clamp((t - 0.5) / 1.6, 0, 1);
          lean = 0.35;
          if (Math.random() < dt * 25) G.fx.smoke(this.root.position.clone().add(new THREE.Vector3(rand(-7, 7) * S, 0.4, rand(-7, 7) * S)), 6 * S, 0x9a8466, 1.6);
          if (Math.random() < dt * 4) { G.addShake(0.2); G.sound.play('stomp'); }
          if (t > 2.1) { d.phase = 'under'; d.t0 = t; this.setBuried(true); }
        } else if (d.phase === 'under') {
          rootY = bury;
          if (!d.mark && t - d.t0 > 0.5) {
            const lead = new THREE.Vector3(pl.vel.x, 0, pl.vel.z).multiplyScalar(0.6);
            d.at = pl.pos.clone().add(lead).setY(0);
            const r = Math.hypot(d.at.x, d.at.z);
            if (r > 90) d.at.multiplyScalar(90 / r);
            d.mark = G.fx.marker(d.at, 9 * S, 1.3, 0xff4020);
            G.sound.play('warn');
          }
          if (d.mark && Math.random() < dt * 12) G.fx.smoke(d.at.clone().add(new THREE.Vector3(rand(-6, 6) * S, 0.3, rand(-6, 6) * S)), 3 * S, 0xb09070, 0.8);
          if (t - d.t0 > 1.8) {
            d.phase = 'erupt'; d.t0 = t;
            this.root.position.set(d.at.x, bury, d.at.z);
            this.yaw = yawTo(this.root.position, pl.pos);
            this.root.rotation.y = this.yaw;
            this.setBuried(false);
          }
        } else if (d.phase === 'erupt') {
          armR = -2.6; foreR = 0; twist = 0; lean = -0.3;
          rootY = Math.min(0, bury + (t - d.t0) * 75 * S);
          if (!d.burst && rootY > -10 * S) {
            d.burst = true;
            G.combat.burst(d.at.clone().setY(2), 9 * S, 28, 14 * S);
            G.combat.ring({ pos: d.at, r0: 6 * S, speed: 32, maxR: 28 * S, height: 2.8, dmg: 14 });
            G.fx.debrisBurst(d.at.clone().setY(1), 22, 36, 3.6, 0x9a7a50);
            for (let i = 0; i < 12; i++) G.fx.smoke(d.at.clone().add(new THREE.Vector3(rand(-8, 8), rand(0, 6), rand(-8, 8)).multiplyScalar(S)), 7 * S, 0x9a8466, 1.8);
            G.sound.play('explode', 1.3); G.sound.play('stomp');
            G.addShake(0.9); G.hitstop(0.05);
          }
          if (t - d.t0 > 1.6) this.endAttack();
        }
        break;
      }
      case 'rocks': {
        // 爪で地面をすくって岩を投げる
        const n = this.phase >= 2 ? 5 : 3;
        d.n = d.n ?? 0;
        if (!d.said) { d.said = true; this.radio('rocks'); }
        this.turnTo(dt, 1.2);
        twist = clamp(twist, -0.6, 0.6);
        armL = t < 0.7 ? 0.5 : -1.6 + Math.sin(t * 8) * 0.2;
        grip = t < 0.7 ? -0.9 : -0.1;
        if (t > 0.9 && d.n < n && t > 0.9 + d.n * 0.32) {
          const from = this.clawTip.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, 2, 0));
          const lead = new THREE.Vector3(pl.vel.x, 0, pl.vel.z).multiplyScalar(1.3);
          const target = pl.pos.clone().add(lead).setY(0);
          if (d.n > 0) target.add(new THREE.Vector3(rand(-9, 9), 0, rand(-9, 9)));
          this.lob(from, target, 1.6, 16, 6);
          G.fx.smoke(from, 3 * S, 0x9a8466, 0.8);
          G.sound.play('explode', 0.25);
          d.n++;
        }
        if (t > 0.9 + n * 0.32 + 0.8) this.endAttack();
        break;
      }
      case 'smash': {
        // 近い相手を、残っている腕で叩き潰す
        const useClaw = !this.claw.broken && (this.drillPart.broken || Math.random() < 0.5 || d.claw);
        if (!d.phase) {
          d.phase = 'wind'; d.claw = useClaw;
          G.sound.play('warn'); this.radio('smash');
          d.at = this.root.position.clone().addScaledVector(fw, 9 * S).add(new THREE.Vector3(fw.z, 0, -fw.x).multiplyScalar((d.claw ? 6 : -6) * S)).setY(0);
          if (this.drillPart.broken && this.claw.broken) d.at = this.root.position.clone().setY(0);
          G.fx.marker(d.at, 9 * S, 1.0);
        }
        this.turnTo(dt, 0.8);
        if (t < 1.0) { if (d.claw) armL = -2.2; else armR = -2.2; lean = -0.15; }
        else {
          if (d.claw) armL = 0.4; else armR = 0.4;
          lean = 0.25;
          if (!d.hit) {
            d.hit = true;
            G.combat.burst(d.at.clone().setY(1), 9 * S, 24, 8 * S);
            G.combat.ring({ pos: d.at, r0: 4 * S, speed: 34, maxR: 22 * S, height: 2.6, dmg: 12 });
            G.fx.debrisBurst(d.at.clone().setY(1), 12, 26, 2.8, 0x9a7a50);
            for (let i = 0; i < 6; i++) G.fx.smoke(d.at.clone().add(new THREE.Vector3(rand(-5, 5) * S, 0.5, rand(-5, 5) * S)), 5 * S, 0x9a8466, 1.4);
            G.sound.play('stomp'); G.addShake(0.6); G.hitstop(0.04);
          }
        }
        if (t > 2.0) this.endAttack();
        break;
      }
      case 'geyser': {
        // 地下の掘削跡が次々と噴き上がる
        if (!d.said) { d.said = true; this.radio('geyser'); }
        d.n = d.n ?? 0;
        drillSpin = 30; armR = 0.4; foreR = 0.6;
        if (d.n < 6 && t > 0.3 + d.n * 0.35) {
          const at = d.n % 2 === 0 ? pl.pos.clone() : pl.pos.clone().add(new THREE.Vector3(rand(-12, 12), 0, rand(-12, 12)));
          at.y = 0;
          G.fx.marker(at, 4.5, 1.1, 0xffa030);
          G.combat.after(1.1, () => {
            if (this.dead) return;
            G.combat.burst(at.clone().setY(1), 4.5, 14, 12);
            for (let i = 0; i < 5; i++) G.fx.smoke(at.clone().add(new THREE.Vector3(rand(-1.5, 1.5), 1 + i * 2.2, rand(-1.5, 1.5))), 4, 0xb09070, 1.2);
            G.fx.debrisBurst(at.clone().setY(1), 6, 20, 1.0, 0x9a7a50);
            G.sound.play('explode', 0.5);
          });
          d.n++;
        }
        if (t > 3.6) this.endAttack();
        break;
      }
      case 'down': {
        // 前のめりに崩れ、ドリルと爪を地面に突き立てる。胸の檻が開く
        lean = 0.85; bodyY = 3.6; twist = 0; armR = 0.6; armL = 0.6; foreR = 0.3; foreL = 0.3;
        drillSpin = 0; fanSpin = 1;
        break;
      }
      case 'rise': {
        if (t > 1.5) this.setState('idle');
        break;
      }
    }

    if (st !== 'burrow') { rootY = 0; if (this.hidden) this.setBuried(false); }
    this.root.position.y = st === 'burrow' ? rootY : damp(this.root.position.y, 0, 4, dt);

    // キャタピラで走る
    if (drive && this.tracksAlive > 0 && st === 'idle') {
      const sp = this.tracksAlive === 2 ? 10 : 5;
      this.root.position.addScaledVector(fw, sp * dt);
      this.roll += dt * 9;
      if (Math.random() < dt * 6) G.fx.smoke(this.root.position.clone().addScaledVector(fw, -5 * S).add(new THREE.Vector3(rand(-5, 5) * S, 0.4, rand(-1, 1) * S)), 3 * S, 0xa08a6a, 1.0);
    }
    const r = Math.hypot(this.root.position.x, this.root.position.z);
    if (r > 92) { this.root.position.x *= 92 / r; this.root.position.z *= 92 / r; }

    // 上半身・腕・爪
    const k = st === 'smash' && t > 1.0 ? 22 : 5;
    this.body.rotation.y = approachAngle(this.body.rotation.y, twist, dt * 1.6);
    this.body.rotation.x = damp(this.body.rotation.x, lean + Math.sin(this.roll) * 0.01, 3, dt);
    this.body.position.y = damp(this.body.position.y, bodyY, 3, dt);
    this.armR.sh.rotation.x = damp(this.armR.sh.rotation.x, armR, k, dt);
    this.armL.sh.rotation.x = damp(this.armL.sh.rotation.x, armL, k, dt);
    this.armR.el.rotation.x = damp(this.armR.el.rotation.x, foreR, 4, dt);
    this.armL.el.rotation.x = damp(this.armL.el.rotation.x, foreL, 4, dt);
    if (!this.claw.broken) for (const f of this.fingers) f.rotation.x = damp(f.rotation.x, grip, 6, dt);
    if (!this.drillPart.broken) {
      this.drillSpeed = damp(this.drillSpeed, drillSpin, 3, dt);
      this.drill.rotation.y += this.drillSpeed * dt;
    }
    this.fanSpeed = damp(this.fanSpeed, fanSpin, 2, dt);
    for (const tb of this.turbines) if (!tb.part.broken) tb.fan.rotation.z += this.fanSpeed * dt * tb.s;
    // 胸の檻の開閉と炉心の光、排気
    this.grille.rotation.x = damp(this.grille.rotation.x, this.down ? -1.6 : 0, 4, dt);
    this.coreGlow.material.emissiveIntensity = this.coreGlowBase * ((this.down ? 2.5 : 0.45) + Math.sin(G.time * 7) * 0.2);
    this.smokeT -= dt;
    if (this.smokeT <= 0 && this.root.visible && this.root.position.y > -5 * S) {
      this.smokeT = st === 'idle' && drive ? 0.12 : 0.35;
      for (const s of [-1, 1]) G.fx.smoke(this.body.localToWorld(new THREE.Vector3(s * 1.45, 17.2, -4.6)), 2.2 * S, 0x3a342e, 1.4);
    }
  }

  turnTo(dt, rate) {
    if (this.tracksAlive === 0) rate *= 0.4;
    this.facePlayer(dt, rate);
  }

  lob(from, target, T, dmg, blast) {
    const G = this.G;
    const g = 30;
    const vel = new THREE.Vector3((target.x - from.x) / T, (target.y - from.y + 0.5 * g * T * T) / T, (target.z - from.z) / T);
    const marker = G.fx.marker(target, blast, T, 0xff4020);
    G.combat.shell({ pos: from, vel, grav: g, r: 1.8, dmg, blast, look: 'rock', color: 0xc08040, trail: 0x9a8466, marker, size: 1.3, life: T + 1 });
  }

  chooseAttack(dist) {
    const opts = [];
    const S = this.S;
    if (dist < 20 * S) opts.push(['smash', 6]);
    if (!this.drillPart.broken && dist > 14 * S) opts.push(['charge', 3.5]);
    if (this.canBurrow) opts.push(['burrow', dist > 25 * S ? 3 : 2]);
    if (!this.claw.broken && dist > 12 * S) opts.push(['rocks', 3]);
    if (this.phase >= 2 && !this.drillPart.broken) opts.push(['geyser', 2.5]);
    if (!opts.length) opts.push(['smash', 1]);
    let r = Math.random() * opts.reduce((a, o) => a + o[1], 0);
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
    this.root.position.y = damp(this.root.position.y, 0, 3, dt);
    this.body.position.y = damp(this.body.position.y, 3.4, 0.8, dt);
    this.body.rotation.x = damp(this.body.rotation.x, 0.75, 0.8, dt);
    this.body.rotation.z = damp(this.body.rotation.z, -0.2, 0.8, dt);
    this.armR.sh.rotation.x = damp(this.armR.sh.rotation.x, 0.6, 1, dt);
    this.armL.sh.rotation.x = damp(this.armL.sh.rotation.x, 0.6, 1, dt);
  }
}
