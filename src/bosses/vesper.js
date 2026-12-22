import * as THREE from 'three';
import { Boss } from '../boss.js';
import { mat, glow, box, cyl, group, sphere, rand, damp, clamp, yawTo, angleDiff, approachAngle, hdist, TAU } from '../util.js';
import { attach, findMesh, hasPiece } from '../models.js';

// ヴェスパー: 剣士型の人型ロボ。速く、構えを見せてから斬り込む。一騎打ちを好む気取った騎士。
export const VESPER_INFO = {
  id: 'vesper',
  name: 'ヴェスパー',
  title: '決闘機',
  theme: 'sunset',
  music: 'vesper',
  color: '#70e0ff',
  stars: 2,
  blurb: '白と紫の装甲に、背中の推進翼とぼろぼろのマント。光の大剣で突進・回転斬り・地を走る斬撃を放つ。攻撃の構え中に撃つと大きく崩れる。正面から撃ち続けると剣で弾く。',
  personality: '騎士道にこだわる決闘者。背後を取られると本気で怒る。',
  hint: '構えたら横へ回り込め。斬撃は上へ飛ぶかブーストで抜けられる。正面からの弾は剣で弾かれるので、背後へ回れ。',
  orders: [
    { part: 'thrusters', first: 'カザマだ。剣士型か…。正面からの弾は剣で弾かれる。回り込んで背中の推進翼を壊せ。突進が止まる。', line: '背中の推進翼を狙え。' },
    { part: 'legs', line: '脚を削れ。踏ん張りが利かなくなれば崩れる。' },
    { part: 'blade', line: '光の剣を折れ。あれさえなければ弾も防げん。' },
  ],
};

const LINES = {
  start: ['我が名はヴェスパー。小さき騎士よ、剣を交えよう。…ああ、君は銃か。構わんよ。'],
  lunge: ['参る！', '受けてみよ！', 'はぁッ！'],
  sweep: ['近すぎるぞ！', '間合いの内だ！'],
  wave: ['斬り裂け！', '剣圧よ、走れ！'],
  guard: ['甘い！', '正面からとは、潔い。だが通さん！'],
  backstab: ['背後から…！ 騎士道を知らんのか！', '後ろを取るとは…卑怯な！'],
  taunt: ['降りてこい！ 空から撃つのが君の流儀か！'],
  thrusterBroken: ['翼をもがれたか。ならば地を駆けるまで。'],
  bladeBroken: ['剣が…！ ふふ、これで対等だな。だが我が誇りは折れぬ！'],
  legBroken: ['脚が…まだだ、まだ立てる！'],
  down: ['膝を…つくとは…！'],
  latched: ['無礼者め、懐に入るなど…！ 離れろ！'],
  phase2: ['認めよう、君は強い。ここからは…本気だ。'],
  recover: ['まだ…終わらんよ。'],
  playerHit: ['浅いぞ。', 'そこだ！', '良い反応だ。だが遅い。'],
  lowHp: ['これほどの使い手が…まだいたとは。'],
  defeat: ['見事…。この剣、君に…預けよう……'],
};

// 関節の角度の組み合わせ（ポーズ）
const POSES = {
  idle:    { hipsY: -0.4, torsoX: 0.1, torsoY: 0, headX: 0, lShX: -0.7, lShZ: 0.25, lElX: -1.1, rShX: -0.5, rShZ: 0, rElX: -0.7, lHipX: -0.25, lKneeX: 0.35, rHipX: 0.2, rKneeX: 0.25 },
  bow:     { hipsY: -0.6, torsoX: 0.75, torsoY: 0, headX: 0.5, lShX: -0.3, lShZ: 0.1, lElX: -0.5, rShX: -0.9, rShZ: 0.3, rElX: -1.4, lHipX: 0, lKneeX: 0.2, rHipX: 0, rKneeX: 0.2 },
  salute:  { hipsY: 0, torsoX: -0.05, torsoY: 0, headX: -0.1, lShX: -0.2, lShZ: 0.15, lElX: -0.3, rShX: -2.3, rShZ: 0, rElX: -0.9, lHipX: 0, lKneeX: 0, rHipX: 0, rKneeX: 0 },
  guard:   { hipsY: -0.9, torsoX: 0.15, torsoY: 0.25, headX: 0.1, lShX: -0.5, lShZ: 0.25, lElX: -0.8, rShX: -1.3, rShZ: 0.55, rElX: -0.9, lHipX: -0.5, lKneeX: 0.8, rHipX: 0.4, rKneeX: 0.6 },
  lungeW:  { hipsY: -2.2, torsoX: 0.55, torsoY: 0.4, headX: -0.3, lShX: -0.9, lShZ: 0.3, lElX: -0.8, rShX: 0.7, rShZ: -0.4, rElX: -0.3, lHipX: -1.0, lKneeX: 1.5, rHipX: 0.6, rKneeX: 0.75 },
  lunge:   { hipsY: -1.2, torsoX: 0.65, torsoY: -0.2, headX: -0.4, lShX: 0.4, lShZ: 0.3, lElX: -0.3, rShX: -1.6, rShZ: 0, rElX: 0, lHipX: -1.1, lKneeX: 0.6, rHipX: 0.8, rKneeX: 0.4 },
  sweepW:  { hipsY: -1.5, torsoX: 0.2, torsoY: 1.1, headX: 0, lShX: -0.5, lShZ: 0.6, lElX: -0.8, rShX: -0.2, rShZ: -1.4, rElX: -0.1, lHipX: -0.6, lKneeX: 1.0, rHipX: 0.5, rKneeX: 0.65 },
  sweep:   { hipsY: -1.5, torsoX: 0.2, torsoY: -1.0, headX: 0, lShX: -0.3, lShZ: 0.8, lElX: -0.5, rShX: -0.3, rShZ: -1.5, rElX: 0, lHipX: -0.6, lKneeX: 1.0, rHipX: 0.5, rKneeX: 0.65 },
  overW:   { hipsY: -0.3, torsoX: -0.25, torsoY: 0, headX: -0.2, lShX: -0.4, lShZ: 0.4, lElX: -0.6, rShX: -2.9, rShZ: 0.1, rElX: -0.4, lHipX: -0.4, lKneeX: 0.3, rHipX: 0.3, rKneeX: 0.2 },
  overS:   { hipsY: -1.6, torsoX: 0.7, torsoY: 0, headX: 0.2, lShX: 0.3, lShZ: 0.4, lElX: -0.4, rShX: -0.4, rShZ: 0, rElX: 0, lHipX: -1.0, lKneeX: 1.1, rHipX: 0.6, rKneeX: 0.45 },
  kneel:   { hipsY: -5.0, torsoX: 0.45, torsoY: 0, headX: 0.5, lShX: -0.2, lShZ: 0.4, lElX: -0.3, rShX: -0.9, rShZ: 0, rElX: -0.4, lHipX: -1.75, lKneeX: 1.75, rHipX: 0.1, rKneeX: 1.56 },
  stagger: { hipsY: -1.4, torsoX: -0.4, torsoY: 0.3, headX: -0.5, lShX: 0.3, lShZ: 0.8, lElX: -0.2, rShX: 0.4, rShZ: -0.6, rElX: -0.2, lHipX: -0.3, lKneeX: 0.9, rHipX: 0.5, rKneeX: 0.6 },
};

// 関節の位置（左側。右は x を反転）。blender/vesper.py の定数と同じ値にする
const JOINTS = {
  hip: [1.38, 0.43, 0.2], knee: [0.66, -4.42, 0.07], plate: [1.6, 1.5, 0.95], head: [0, 2.9, 0.75], cape: [0, 2.2, -1.2],
  wing: [1.8, 2.1, -1.7], wingRot: [0, 0, 0], flame: [-0.12, -0.8, -0.7], flameTilt: 1.05,
  shoulder: [3.1, 2.2, -0.35], elbow: [0.2, -2.28, -0.2], hand: [1.08, -2.69, -0.07], grip: [0.05, -0.62, 0.07], blade: 1.05, bladeLen: 8.4,
};
// 前の版のモデル（?models=meshy）の関節
const JOINTS_OLD = {
  hip: [1.25, -0.5, 0], knee: [0, -4.4, 0], plate: [2.2, 1.6, 1.05], head: [0, 3.4, 0.1], cape: [0, 2.6, -1.5],
  wing: [1.3, 1.8, -1.3], wingRot: [-0.2, 0, -0.57], flame: [0, -0.9, 0], flameTilt: 0,
  shoulder: [2.9, 2.2, 0], elbow: [0, -3.2, 0], hand: [0, -2.3, 0], grip: [0, -0.5, 0], blade: 1.4, bladeLen: 10.6,
};

export class Vesper extends Boss {
  constructor(G) {
    super(G, { name: 'ヴェスパー', height: 22, coreHp: 1900, staggerMax: 100, downDuration: 7, radioColor: '#70e0ff', lines: LINES });
    this.build();
    this.root.position.set(0, 0, 30);
    this.yaw = Math.PI;
    this.root.rotation.y = this.yaw;
    this.j = { ...POSES.bow };
    this.pose = 'bow';
    this.poseSpeed = 8;
    this.atkCd = 1.5;
    this.strafeDir = 1;
    this.recent = []; // 直近の被弾（ガード判定用）
    this.walkPhase = 0;
    this.spin = 0;
    this.airTime = 0;
    this.setState('intro');
  }

  build() {
    // 左右で別の形の部品（<名前>_L / _R）を持つモデルかどうかで、関節の位置を選ぶ
    const J = hasPiece('ves_thigh_L') ? JOINTS : JOINTS_OLD;
    const joint = (parent, p, s = 1, r = [0, 0, 0]) => group(parent, s * p[0], p[1], p[2], r[0], s * r[1], s * r[2]);
    const sided = (name, s) => { const n = name + (s > 0 ? '_L' : '_R'); return hasPiece(n) ? n : name; };
    const hips = this.hips = group(this.root, 0, 10.2, 0);
    const pelvisMeshes = [attach(hips, 'ves_pelvis')];
    // 脚
    this.legJ = [];
    const legMeshes = [];
    for (const s of [-1, 1]) {
      const hip = joint(hips, J.hip, s);
      legMeshes.push(attach(hip, sided('ves_thigh', s)));
      const knee = joint(hip, J.knee, s);
      legMeshes.push(attach(knee, sided('ves_shin', s)));
      this.legJ.push({ hip, knee, s });
    }
    // 胴
    const torso = this.torso = group(hips, 0, 0.9, 0);
    const torsoMeshes = [attach(torso, 'ves_waist')];
    const chest = this.chest = group(torso, 0, 1.8, 0);
    torsoMeshes.push(attach(chest, 'ves_chest'));
    // 胸の弱点と、それを覆う胸板（外側の端が蝶番で、ダウン中は前へ開く）
    const corePiece = attach(chest, 'ves_core');
    this.coreGlow = findMesh(corePiece, (m) => m.material.emissive.getHex() !== 0);
    this.coreGlowBase = this.coreGlow.material.emissiveIntensity;
    this.plates = [];
    for (const s of [-1, 1]) {
      const pg = joint(chest, J.plate, s);
      torsoMeshes.push(attach(pg, sided('ves_plate', s)));
      this.plates.push({ pg, s });
    }
    // 頭
    const head = this.head = joint(chest, J.head);
    torsoMeshes.push(attach(head, 'ves_head'));
    // マント
    const cape = this.cape = joint(chest, J.cape);
    torsoMeshes.push(attach(cape, 'ves_cape'));
    // 背中の推進翼（下端の噴射口から炎）
    this.flames = [];
    const thrMeshes = [];
    for (const s of [-1, 1]) {
      const tg = joint(chest, J.wing, s, J.wingRot);
      thrMeshes.push(attach(tg, sided('ves_thruster', s)));
      const f = new THREE.Mesh(new THREE.ConeGeometry(0.4, 3.4, 10), glow(0x70d8ff, 0.85));
      f.rotation.x = Math.PI;
      f.position.y = -1.7;
      joint(tg, J.flame, s, [J.flameTilt, 0, 0]).add(f);
      this.flames.push(f);
    }
    this.thrusterGroup = chest;
    // 腕
    const arm = (s) => {
      const sh = joint(chest, J.shoulder, s);
      const meshes = [attach(sh, sided('ves_upperarm', s))];
      const el = joint(sh, J.elbow, s);
      meshes.push(attach(el, sided('ves_forearm', s)));
      const hand = joint(el, J.hand, s);
      meshes.push(attach(hand, sided('ves_hand', s)));
      return { sh, el, hand, meshes };
    };
    this.armL = arm(1);
    this.armR = arm(-1);
    // 剣（右手）。盾はなく、正面からの弾は剣で弾く
    const bladeG = this.bladeG = joint(this.armR.hand, J.grip, -1);
    const bladeMeshes = [attach(bladeG, 'ves_hilt')];
    this.bladeBody = group(bladeG, 0, 0, J.blade);
    const bladePiece = attach(this.bladeBody, 'ves_blade');
    bladeMeshes.push(bladePiece);
    this.bladeMesh = findMesh(bladePiece, (m) => m.material.emissive.getHex() !== 0);
    this.bladeGlowBase = this.bladeMesh.material.emissiveIntensity;
    this.bladeTip = group(this.bladeBody, 0, 0, J.bladeLen);

    // 部位
    this.body = this.addPart({
      name: 'body', label: '胴体', meshes: [...pelvisMeshes, ...torsoMeshes, ...this.armL.meshes, ...this.armR.meshes], hp: 1e9, armor: 0.2, breakable: false, listed: false, coreShare: 0.5, staggerMul: 0.25,
      colliders: [{ obj: chest, off: new THREE.Vector3(0, 1.6, 0), r: 3.0 }, { obj: torso, off: new THREE.Vector3(0, 0.6, 0), r: 2.2 }, { obj: hips, off: new THREE.Vector3(0, 0, 0), r: 2.2 }, { obj: head, off: new THREE.Vector3(0, 0.5, 0.2), r: 1.3 }],
    });
    this.thrusters = this.addPart({
      name: 'thrusters', label: '背中の推進翼', meshes: thrMeshes, hp: 220, armor: 1, breakStagger: 35, coreShare: 0.1,
      colliders: [-1, 1].flatMap((s) => [{ obj: chest, off: new THREE.Vector3(s * 1.9, 2.4, -1.6), r: 1.3 }, { obj: chest, off: new THREE.Vector3(s * 2.6, 4.0, -2.4), r: 1.3 }, { obj: chest, off: new THREE.Vector3(s * 3.2, 5.4, -3.1), r: 1.1 }]),
      onBreak: () => { for (const f of this.flames) f.visible = false; this.radio('thrusterBroken', true); },
    });
    this.blade = this.addPart({
      name: 'blade', label: '光の剣', meshes: bladeMeshes, hp: 260, armor: 0.8, breakStagger: 20, coreShare: 0.05,
      colliders: [{ obj: this.bladeBody, off: new THREE.Vector3(0, 0, 2.6), r: 1.2 }, { obj: this.bladeBody, off: new THREE.Vector3(0, 0, 6.2), r: 1.2 }],
      onBreak: () => { this.bladeBody.scale.z = 0.35; this.radio('bladeBroken', true); },
    });
    this.legs = this.addPart({
      name: 'legs', label: '脚部', meshes: legMeshes, hp: 380, armor: 1, staggerMul: 0.16, breakStagger: 40, coreShare: 0.1,
      colliders: this.legJ.flatMap((l) => [{ obj: l.hip, off: new THREE.Vector3(l.s * 0.3, -2.2, 0), r: 1.6 }, { obj: l.knee, off: new THREE.Vector3(l.s * 0.5, -2.8, -0.2), r: 1.5 }]),
      onBreak: () => this.radio('legBroken', true),
    });
    this.addPart({
      name: 'core', label: '胸部コア', isCore: true, meshes: [corePiece], hp: 1, breakable: false, listed: false,
      colliders: [{ obj: chest, off: new THREE.Vector3(0, 1.6, 1.4), r: 1.6 }],
    });
    this.coreAnchor = group(chest, 0, 1.0, 4.4);
  }

  // 構えた剣で正面からの弾を弾く。背後からは痛い
  damageMod(part, point, dir, kind) {
    if (kind === 'pile') return 1;
    const f = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const inc = dir ? new THREE.Vector3(-dir.x, 0, -dir.z).normalize() : f;
    const front = inc.dot(f);
    if (this.state === 'guard' && !this.blade.broken && front > 0.2 && part !== this.thrusters) {
      this.G.fx.sparks(point, 0x80e0ff, 3, 10);
      this.G.sound.play('shield');
      this.blocked = (this.blocked ?? 0) + 1;
      return part === this.blade ? 0.5 : 0.06;
    }
    if (front < -0.5 && this.state === 'guard') { this.radio('backstab'); return 1.4; }
    return 1;
  }
  coreArmor() { return this.down ? 1 : 0.1; }

  get vulnerable() { return ['lunge', 'sweep', 'wave'].includes(this.state) && this.stateData.phase === 'wind'; }
  onDamaged(part, eff, point, dir, kind) {
    // 構え中を撃たれると崩れやすい
    if (this.vulnerable) this.addStagger(eff * 0.25);
    if (part.isCore) return;
    this.recent.push({ t: this.G.time, eff, front: dir ? (-(dir.x * Math.sin(this.yaw) + dir.z * Math.cos(this.yaw)) > 0.2) : true });
    if (this.coreHp < this.maxCoreHp * 0.25) this.radio('lowHp');
  }
  onLatched() { this.radio('latched', true); }
  onPlayerDamaged() { if (Math.random() < 0.5) this.radio('playerHit'); }
  onDown() { this.setState('down'); }
  onRecover() {
    if (this.phase === 1) { this.phase = 2; this.radio('phase2', true); } else this.radio('recover', true);
    this.staggerMax = 115;
    this.setState('rise');
  }

  get canDash() { return !this.thrusters.broken; }
  get speed() { return (this.legs.broken ? 7.5 : this.phase >= 2 ? 18 : 15) * (this.canDash ? 1 : 0.75); }

  think(dt) {
    const G = this.G;
    const pl = G.player;
    const dist = this.distToPlayer();
    const st = this.state;
    const t = this.stateT;
    const d = this.stateData;
    const S = this.S;
    let moving = 0;
    this.poseSpeed = 8;
    let flame = 0.4;
    this.recent = this.recent.filter((r) => G.time - r.t < 1.2);

    // 空に逃げ続けると挑発する
    this.airTime = pl.pos.y > 12 * S ? this.airTime + dt : 0;
    if (this.airTime > 3) { this.radio('taunt'); }

    switch (st) {
      case 'intro':
        this.pose = t < 1.6 ? 'bow' : 'salute';
        this.poseSpeed = 4;
        if (t > 0.5 && !d.said) { d.said = true; this.radio('start', true); }
        if (t > 3.4) this.setState('stance');
        break;
      case 'stance': {
        this.pose = 'idle';
        this.facePlayer(dt, 5);
        // 相手の周りを回りながら間合いを取る
        if (t > 2.5 && Math.random() < dt * 0.5) this.strafeDir *= -1;
        const want = 18 * S;
        const toP = new THREE.Vector3(pl.pos.x - this.root.position.x, 0, pl.pos.z - this.root.position.z).normalize();
        const side = new THREE.Vector3(toP.z, 0, -toP.x).multiplyScalar(this.strafeDir);
        const radial = clamp((dist - want) / 12, -1, 1);
        const mv = side.multiplyScalar(0.8).addScaledVector(toP, radial);
        this.root.position.addScaledVector(mv, this.speed * dt);
        moving = mv.length();
        // 正面から撃たれ続けたら剣を構えて弾く
        const frontDmg = this.recent.filter((r) => r.front).reduce((a, r) => a + r.eff, 0);
        if (!this.blade.broken && frontDmg > 30 && G.time > (this.guardUntil ?? 0)) { this.guardUntil = G.time + 6; this.setState('guard'); break; }
        this.atkCd -= dt;
        if (this.atkCd <= 0) this.chooseAttack(dist);
        break;
      }
      case 'guard': {
        this.pose = 'guard';
        this.poseSpeed = 14;
        this.facePlayer(dt, 6);
        if (!d.said) { d.said = true; this.radio('guard'); this.blocked = 0; }
        if (t > 1.8 || this.blade.broken) {
          // 防いだ後は反撃の突進
          if (this.canDash) { this.setState('lunge'); this.stateData.quick = true; }
          else this.setState('sweep');
        }
        break;
      }
      case 'lunge': {
        const wind = d.quick ? 0.45 : (this.phase >= 2 ? 0.55 : 0.75);
        if (!d.phase) {
          d.phase = 'wind';
          d.count = d.count ?? (this.phase >= 2 ? 3 : 1);
          G.sound.play('warn');
          if (!d.chain) this.radio('lunge');
        }
        if (d.phase === 'wind') {
          this.pose = 'lungeW';
          this.poseSpeed = 12;
          if (t < wind - 0.25) this.facePlayer(dt, 6);
          else if (!d.lane) {
            d.dir = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
            d.lane = G.fx.lane(this.root.position, this.root.position.clone().addScaledVector(d.dir, 50), 16, 0.25 + 0.4);
          }
          flame = 1.2;
          if (t >= wind) { d.phase = 'dash'; d.t0 = t; G.sound.play('slash'); G.sound.play('dash'); d.hit = false; }
        } else if (d.phase === 'dash') {
          this.pose = 'lunge';
          this.poseSpeed = 25;
          flame = 2.5;
          this.root.position.addScaledVector(d.dir, 119 * dt);
          G.fx.trail(this.bladeTip.getWorldPosition(new THREE.Vector3()), 0x80f0ff, 3 * S);
          if (!d.hit && hdist(this.root.position, pl.pos) < 11 && pl.pos.y < 13 * S) {
            d.hit = true;
            pl.damage(this.blade.broken ? 16 : 28, this.root.position);
          }
          if (t - d.t0 > 0.42) { d.phase = 'rec'; d.t0 = t; }
        } else {
          this.pose = 'idle';
          if (t - d.t0 > (d.count > 1 ? 0.2 : 0.7)) {
            if (d.count > 1 && this.canDash) {
              const c = d.count - 1;
              this.setState('lunge');
              this.stateData.count = c; this.stateData.quick = true; this.stateData.chain = true;
            } else this.endAttack();
          }
        }
        break;
      }
      case 'sweep': {
        if (!d.phase) { d.phase = 'wind'; G.sound.play('warn'); this.radio('sweep'); G.fx.marker(this.root.position, 17 * S, 0.65, 0x60e0ff); }
        if (d.phase === 'wind') {
          this.pose = 'sweepW';
          this.poseSpeed = 12;
          this.facePlayer(dt, 3);
          if (t > 0.65) { d.phase = 'spin'; d.t0 = t; d.hit = false; G.sound.play('slash'); }
        } else if (d.phase === 'spin') {
          this.pose = 'sweep';
          this.poseSpeed = 20;
          const k = (t - d.t0) / 0.45;
          this.yaw += TAU * dt / 0.45;
          this.root.rotation.y = this.yaw;
          G.fx.trail(this.bladeTip.getWorldPosition(new THREE.Vector3()), 0x80f0ff, 4 * S);
          const reach = (this.blade.broken ? 9 : 17) * S;
          if (!d.hit && hdist(this.root.position, pl.pos) < reach && pl.pos.y < 4.5 * S) { d.hit = true; pl.damage(24, this.root.position); }
          if (k >= 1) { d.phase = 'rec'; d.t0 = t; }
        } else {
          this.pose = 'idle';
          if (t - d.t0 > 0.7) this.endAttack();
        }
        break;
      }
      case 'wave': {
        if (!d.phase) { d.phase = 'wind'; G.sound.play('warn'); this.radio('wave'); }
        if (d.phase === 'wind') {
          this.pose = 'overW';
          this.poseSpeed = 10;
          this.facePlayer(dt, 4);
          if (t > 0.8) {
            d.phase = 'slash'; d.t0 = t;
            G.sound.play('slash');
            const f = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
            const angles = this.phase >= 2 ? [-0.35, 0, 0.35] : [0];
            for (const a of angles) {
              const dir = f.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), a);
              G.combat.wave({ pos: this.root.position.clone().addScaledVector(dir, 6 * S).setY(0), dir, speed: 56, width: 25, height: 4, dmg: 22, life: 3 });
            }
            G.addShake(0.3);
          }
        } else {
          this.pose = 'overS';
          this.poseSpeed = 22;
          if (t - d.t0 > 0.9) this.endAttack();
        }
        break;
      }
      case 'backstep': {
        // 後ろへ跳んで間合いを取り、斬撃を飛ばす
        this.pose = 'guard';
        this.facePlayer(dt, 6);
        const back = new THREE.Vector3(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
        if (t < 0.4) { this.root.position.addScaledVector(back, 62 * dt); flame = 2; }
        if (t > 0.5) this.setState(this.blade.broken ? 'lunge' : 'wave');
        break;
      }
      case 'down':
        this.pose = 'kneel';
        this.poseSpeed = 6;
        flame = 0;
        break;
      case 'rise':
        this.pose = 'salute';
        this.poseSpeed = 5;
        if (t > 1.4) { this.atkCd = 0.4; this.setState('stance'); }
        break;
    }

    // アリーナの中に留まる
    const r = Math.hypot(this.root.position.x, this.root.position.z);
    if (r > 105) this.root.position.multiplyScalar(105 / r);

    // ポーズへ寄せる
    const target = POSES[this.pose] ?? POSES.idle;
    for (const k in target) this.j[k] = damp(this.j[k], target[k], this.poseSpeed, dt);
    // 歩き
    if (moving > 0.1) this.walkPhase += dt * this.speed * 0.6 / S;
    const sw = moving > 0.1 ? Math.sin(this.walkPhase) * 0.5 : 0;
    const j = this.j;
    this.hips.position.y = 10.2 + j.hipsY + Math.abs(sw) * 0.3;
    this.torso.rotation.set(j.torsoX, j.torsoY, 0);
    this.head.rotation.x = j.headX;
    this.armL.sh.rotation.set(j.lShX, 0, j.lShZ);
    this.armL.el.rotation.x = j.lElX;
    this.armR.sh.rotation.set(j.rShX, 0, j.rShZ);
    this.armR.el.rotation.x = j.rElX;
    this.legJ[1].hip.rotation.x = j.lHipX + sw;
    this.legJ[1].knee.rotation.x = j.lKneeX + Math.max(0, -sw) * 0.8;
    this.legJ[0].hip.rotation.x = j.rHipX - sw;
    this.legJ[0].knee.rotation.x = j.rKneeX + Math.max(0, sw) * 0.8;
    this.cape.rotation.x = damp(this.cape.rotation.x, 0.03 + moving * 0.3 + (flame > 1 ? 0.6 : 0), 5, dt);

    // 胸板の開閉と光
    const open = this.down ? 1 : 0;
    for (const p of this.plates) p.pg.rotation.y = damp(p.pg.rotation.y, p.s * open * 1.6, 5, dt);
    this.coreGlow.material.emissiveIntensity = this.coreGlowBase * ((this.down ? 3 : 0.8) + Math.sin(G.time * 10) * 0.3);
    // 剣の光は構え中に強く
    const bm = this.bladeMesh.material;
    if (bm && !this.blade.broken) bm.emissiveIntensity = this.bladeGlowBase * (this.vulnerable ? 2 + Math.sin(G.time * 40) * 0.6 : 1);
    for (const f of this.flames) { f.visible = this.canDash && flame > 0; f.scale.set(1, flame * (0.8 + Math.random() * 0.4), 1); }
  }

  chooseAttack(dist) {
    const opts = [];
    const S = this.S;
    if (dist < 14 * S) { opts.push(['sweep', 5]); if (this.canDash) opts.push(['backstep', 2]); }
    if (this.canDash && dist > 10 * S && dist < 80) opts.push(['lunge', 4]);
    if (!this.blade.broken && dist > 10 * S) opts.push(['wave', 3]);
    if (!opts.length) opts.push([dist < 14 * S ? 'sweep' : 'wave', 1]);
    let sum = opts.reduce((a, o) => a + o[1], 0);
    let r = Math.random() * sum;
    let choice = opts[0][0];
    for (const o of opts) { r -= o[1]; if (r <= 0) { choice = o[0]; break; } }
    if (choice === this.lastAtk && opts.length > 1 && Math.random() < 0.5) choice = opts.find((o) => o[0] !== choice)[0];
    this.lastAtk = choice;
    this.setState(choice);
  }
  endAttack() {
    this.atkCd = rand(0.9, 1.8) * (this.phase >= 2 ? 0.7 : 1);
    this.setState('stance');
  }

  dyingPose(dt) {
    const j = this.j;
    for (const k in POSES.kneel) j[k] = damp(j[k], POSES.kneel[k], 2, dt);
    this.hips.position.y = 10.2 + j.hipsY;
    this.torso.rotation.x = damp(this.torso.rotation.x, 0.9, 1, dt);
    this.armR.sh.rotation.x = damp(this.armR.sh.rotation.x, -0.2, 2, dt);
    for (const f of this.flames) f.visible = false;
  }
}
