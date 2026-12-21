import * as THREE from 'three';
import { Boss } from '../boss.js';
import { mat, glow, box, cyl, group, sphere, rand, damp, clamp, yawTo, angleDiff, approachAngle, hdist, TAU } from '../util.js';

// ヴェスパー: 剣士型の人型ロボ。速く、構えを見せてから斬り込む。一騎打ちを好む気取った騎士。
export const VESPER_INFO = {
  id: 'vesper',
  name: 'ヴェスパー',
  title: '決闘機',
  theme: 'sunset',
  music: 'vesper',
  color: '#70e0ff',
  stars: 2,
  blurb: '光の剣と盾を持つ細身の人型。構えてから突進・回転斬り・地を走る斬撃を放つ。攻撃の構え中に撃つと大きく崩れる。正面から撃ち続けると盾で防ぐ。',
  personality: '騎士道にこだわる決闘者。背後を取られると本気で怒る。',
  hint: '回転斬りと地を走る斬撃はジャンプで越えられる。突進は横へダッシュ。盾は背後から撃てば無視できる。',
};

const LINES = {
  start: ['我が名はヴェスパー。小さき騎士よ、剣を交えよう。…ああ、君は銃か。構わんよ。'],
  lunge: ['参る！', '受けてみよ！', 'はぁッ！'],
  sweep: ['近すぎるぞ！', '間合いの内だ！'],
  wave: ['斬り裂け！', '剣圧よ、走れ！'],
  guard: ['甘い！', '正面からとは、潔い。だが通さん！'],
  backstab: ['背後から…！ 騎士道を知らんのか！', '後ろを取るとは…卑怯な！'],
  taunt: ['降りてこい！ 空から撃つのが君の流儀か！'],
  shieldBroken: ['盾が…！ ふふ、これで対等だな。'],
  thrusterBroken: ['翼をもがれたか。ならば地を駆けるまで。'],
  bladeBroken: ['剣が折れようと、我が誇りは折れぬ！'],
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
  guard:   { hipsY: -0.9, torsoX: 0.15, torsoY: -0.3, headX: 0.1, lShX: -1.45, lShZ: -0.45, lElX: -0.5, rShX: 0.2, rShZ: -0.2, rElX: -0.4, lHipX: -0.5, lKneeX: 0.8, rHipX: 0.4, rKneeX: 0.6 },
  lungeW:  { hipsY: -2.2, torsoX: 0.55, torsoY: 0.4, headX: -0.3, lShX: -0.9, lShZ: 0.3, lElX: -0.8, rShX: 0.7, rShZ: -0.4, rElX: -0.3, lHipX: -1.0, lKneeX: 1.5, rHipX: 0.6, rKneeX: 1.1 },
  lunge:   { hipsY: -1.2, torsoX: 0.65, torsoY: -0.2, headX: -0.4, lShX: 0.4, lShZ: 0.3, lElX: -0.3, rShX: -1.6, rShZ: 0, rElX: 0, lHipX: -1.1, lKneeX: 0.6, rHipX: 0.8, rKneeX: 0.4 },
  sweepW:  { hipsY: -1.5, torsoX: 0.2, torsoY: 1.1, headX: 0, lShX: -0.5, lShZ: 0.6, lElX: -0.8, rShX: -0.2, rShZ: -1.4, rElX: -0.1, lHipX: -0.6, lKneeX: 1.0, rHipX: 0.5, rKneeX: 0.9 },
  sweep:   { hipsY: -1.5, torsoX: 0.2, torsoY: -1.0, headX: 0, lShX: -0.3, lShZ: 0.8, lElX: -0.5, rShX: -0.3, rShZ: -1.5, rElX: 0, lHipX: -0.6, lKneeX: 1.0, rHipX: 0.5, rKneeX: 0.9 },
  overW:   { hipsY: -0.3, torsoX: -0.25, torsoY: 0, headX: -0.2, lShX: -0.4, lShZ: 0.4, lElX: -0.6, rShX: -2.9, rShZ: 0.1, rElX: -0.4, lHipX: -0.4, lKneeX: 0.3, rHipX: 0.3, rKneeX: 0.2 },
  overS:   { hipsY: -1.6, torsoX: 0.7, torsoY: 0, headX: 0.2, lShX: 0.3, lShZ: 0.4, lElX: -0.4, rShX: -0.4, rShZ: 0, rElX: 0, lHipX: -1.0, lKneeX: 1.1, rHipX: 0.6, rKneeX: 0.7 },
  kneel:   { hipsY: -4.2, torsoX: 0.45, torsoY: 0, headX: 0.5, lShX: -0.2, lShZ: 0.4, lElX: -0.3, rShX: -0.9, rShZ: 0, rElX: -0.4, lHipX: -1.5, lKneeX: 1.6, rHipX: 0.1, rKneeX: 2.3 },
  stagger: { hipsY: -1.4, torsoX: -0.4, torsoY: 0.3, headX: -0.5, lShX: 0.3, lShZ: 0.8, lElX: -0.2, rShX: 0.4, rShZ: -0.6, rElX: -0.2, lHipX: -0.3, lKneeX: 0.9, rHipX: 0.5, rKneeX: 0.6 },
};

export class Vesper extends Boss {
  constructor(G) {
    super(G, { name: 'ヴェスパー', coreHp: 1900, staggerMax: 100, downDuration: 7, radioColor: '#70e0ff', lines: LINES });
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
    const white = mat(0xe6e8f0, { metalness: 0.5, roughness: 0.4 });
    const navy = mat(0x233a6a, { metalness: 0.5, roughness: 0.5 });
    const gold = mat(0xd4a640, { metalness: 0.8, roughness: 0.35 });
    const dark = mat(0x1b1d24, { metalness: 0.6, roughness: 0.6 });
    const bladeMat = mat(0x80f4ff, { emissive: 0x30d0ff, emissiveIntensity: 1.6, metalness: 0.2, roughness: 0.2 });

    const hips = this.hips = group(this.root, 0, 10.4, 0);
    const pelvisMeshes = [box(hips, 4, 2, 2.6, navy, 0, 0, 0), box(hips, 4.4, 0.5, 2.8, gold, 0, 0.9, 0)];
    // 腰布のような前垂れ
    pelvisMeshes.push(box(hips, 2.2, 3, 0.4, navy, 0, -1.6, 1.3, 0.15, 0, 0));
    // 脚
    this.legJ = [];
    const legMeshes = [];
    for (const s of [-1, 1]) {
      const hip = group(hips, s * 1.4, -0.6, 0);
      legMeshes.push(box(hip, 1.7, 4.8, 1.9, white, 0, -2.4, 0));
      legMeshes.push(box(hip, 1.9, 1.2, 2.1, navy, 0, -0.3, 0));
      const knee = group(hip, 0, -4.8, 0);
      legMeshes.push(box(knee, 1.9, 1.4, 2.4, gold, 0, 0, 0.3));
      legMeshes.push(box(knee, 1.5, 4.6, 1.7, white, 0, -2.4, 0));
      legMeshes.push(box(knee, 1.9, 0.8, 3.6, navy, 0, -4.7, 0.5));
      this.legJ.push({ hip, knee, s });
    }
    // 胴
    const torso = this.torso = group(hips, 0, 1, 0);
    const torsoMeshes = [box(torso, 2.4, 2.2, 2.0, dark, 0, 1, 0)];
    const chest = this.chest = group(torso, 0, 2.4, 0);
    torsoMeshes.push(box(chest, 5, 3.6, 3, white, 0, 1.6, -0.2));
    torsoMeshes.push(box(chest, 5.4, 0.6, 3.2, gold, 0, 3.3, -0.2));
    // 胸の弱点と、それを覆う胸板
    const coreMesh = sphere(chest, 1.1, mat(0x60f0ff, { emissive: 0x20c0ff, emissiveIntensity: 1.5 }), 0, 1.6, 1.0, 12);
    this.coreGlow = coreMesh;
    this.plates = [];
    for (const s of [-1, 1]) {
      const pg = group(chest, s * 1.3, 1.6, 1.4);
      torsoMeshes.push(box(pg, 2.5, 3.2, 0.6, white, -s * 0.05, 0, 0));
      torsoMeshes.push(box(pg, 0.3, 3.2, 0.7, gold, -s * 1.15, 0, 0.05));
      this.plates.push({ pg, s });
    }
    // 頭と羽飾り
    const head = this.head = group(chest, 0, 3.9, 0.2);
    torsoMeshes.push(box(head, 1.6, 1.8, 1.9, white, 0, 0.6, 0));
    box(head, 1.3, 0.25, 0.2, glow(0x80f4ff), 0, 0.7, 0.98);
    torsoMeshes.push(box(head, 0.3, 1.8, 2.6, gold, 0, 1.9, -0.4, -0.3, 0, 0));
    torsoMeshes.push(box(head, 0.2, 0.9, 0.9, navy, 0.85, 0.9, 0));
    torsoMeshes.push(box(head, 0.2, 0.9, 0.9, navy, -0.85, 0.9, 0));
    // マント
    const cape = this.cape = group(chest, 0, 3, -1.8);
    torsoMeshes.push(box(cape, 4.6, 8, 0.25, mat(0x8a1c2c, { metalness: 0.1, roughness: 0.9 }), 0, -4, 0));
    // 背中のスラスター
    this.flames = [];
    const thrMeshes = [];
    for (const s of [-1, 1]) {
      const tg = group(chest, s * 1.6, 2.2, -1.9, -0.5, 0, s * 0.25);
      thrMeshes.push(cyl(tg, 0.7, 0.9, 3.2, navy, 0, 0, 0));
      thrMeshes.push(cyl(tg, 0.95, 0.95, 0.5, gold, 0, -1.4, 0));
      const f = new THREE.Mesh(new THREE.ConeGeometry(0.75, 4, 10), glow(0x70d8ff, 0.85));
      f.rotation.x = Math.PI;
      f.position.y = -3.6;
      tg.add(f);
      this.flames.push(f);
    }
    this.thrusterGroup = chest;
    // 腕
    const arm = (s) => {
      const sh = group(chest, s * 3.1, 2.6, 0);
      const meshes = [box(sh, 2.4, 1.7, 2.9, navy, s * 0.3, 0.4, 0), box(sh, 2.6, 0.4, 3.1, gold, s * 0.3, 1.3, 0)];
      meshes.push(box(sh, 1.2, 3.6, 1.2, white, 0, -2, 0));
      const el = group(sh, 0, -3.8, 0);
      meshes.push(box(el, 1.4, 3.4, 1.5, white, 0, -1.7, 0));
      const hand = group(el, 0, -3.6, 0);
      meshes.push(box(hand, 1, 1, 1, dark, 0, 0, 0));
      return { sh, el, hand, meshes };
    };
    this.armL = arm(1);
    this.armR = arm(-1);
    // 剣
    const bladeG = this.bladeG = group(this.armR.hand, 0, 0, 0);
    const bladeMeshes = [box(bladeG, 0.5, 0.5, 2.2, gold, 0, 0, 0.6), box(bladeG, 2.2, 0.4, 0.5, gold, 0, 0, 1.6)];
    this.bladeBody = group(bladeG, 0, 0, 1.8);
    bladeMeshes.push(box(this.bladeBody, 0.35, 1.3, 13, bladeMat, 0, 0, 6.5));
    this.bladeTip = group(this.bladeBody, 0, 0, 13);
    // 盾
    const shieldG = group(this.armL.el, 1.0, -1.8, 0.4);
    const shieldMeshes = [box(shieldG, 0.6, 7.5, 4.8, white, 0, 0, 0), box(shieldG, 0.7, 5.5, 0.6, gold, 0.1, 0, 0), box(shieldG, 0.7, 0.6, 3.6, gold, 0.1, 1, 0), box(shieldG, 0.4, 7.9, 5.2, navy, -0.2, 0, 0)];
    this.shieldG = shieldG;

    // 部位
    this.body = this.addPart({
      name: 'body', label: '胴体', meshes: [...pelvisMeshes, ...torsoMeshes, ...this.armL.meshes, ...this.armR.meshes], hp: 1e9, armor: 0.2, breakable: false, listed: false, coreShare: 0.5, staggerMul: 0.25,
      colliders: [{ obj: chest, off: new THREE.Vector3(0, 1.6, 0), r: 3.0 }, { obj: torso, off: new THREE.Vector3(0, 0.6, 0), r: 2.2 }, { obj: hips, off: new THREE.Vector3(0, 0, 0), r: 2.2 }, { obj: head, off: new THREE.Vector3(0, 0.7, 0), r: 1.3 }],
    });
    this.shield = this.addPart({
      name: 'shield', label: '盾', meshes: shieldMeshes, hp: 240, armor: 1, breakStagger: 25, coreShare: 0.05,
      colliders: [{ obj: shieldG, off: new THREE.Vector3(0, 2, 0), r: 2.4 }, { obj: shieldG, off: new THREE.Vector3(0, -2, 0), r: 2.4 }],
      onBreak: () => { shieldG.visible = false; this.radio('shieldBroken', true); },
    });
    this.thrusters = this.addPart({
      name: 'thrusters', label: '背部スラスター', meshes: thrMeshes, hp: 220, armor: 1, breakStagger: 35, coreShare: 0.1,
      colliders: [{ obj: chest, off: new THREE.Vector3(-1.6, 2.2, -2.2), r: 1.5 }, { obj: chest, off: new THREE.Vector3(1.6, 2.2, -2.2), r: 1.5 }],
      onBreak: () => { for (const f of this.flames) f.visible = false; this.radio('thrusterBroken', true); },
    });
    this.blade = this.addPart({
      name: 'blade', label: '光の剣', meshes: bladeMeshes, hp: 260, armor: 0.8, breakStagger: 20, coreShare: 0.05,
      colliders: [{ obj: this.bladeBody, off: new THREE.Vector3(0, 0, 4), r: 1.2 }, { obj: this.bladeBody, off: new THREE.Vector3(0, 0, 9), r: 1.2 }],
      onBreak: () => { this.bladeBody.scale.z = 0.35; this.radio('bladeBroken', true); },
    });
    this.legs = this.addPart({
      name: 'legs', label: '脚部', meshes: legMeshes, hp: 380, armor: 1, staggerMul: 0.16, breakStagger: 40, coreShare: 0.1,
      colliders: this.legJ.flatMap((l) => [{ obj: l.hip, off: new THREE.Vector3(0, -2.4, 0), r: 1.6 }, { obj: l.knee, off: new THREE.Vector3(0, -2.4, 0), r: 1.4 }]),
      onBreak: () => this.radio('legBroken', true),
    });
    this.addPart({
      name: 'core', label: '胸部コア', isCore: true, meshes: [coreMesh], hp: 1, breakable: false, listed: false,
      colliders: [{ obj: chest, off: new THREE.Vector3(0, 1.6, 1.4), r: 1.6 }],
    });
    this.coreAnchor = group(chest, 0, 1.0, 4.4);
  }

  // 正面からの弾は盾で受ける。背後からは痛い
  damageMod(part, point, dir, kind) {
    if (kind === 'pile') return 1;
    const f = new THREE.Vector3(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    const inc = dir ? new THREE.Vector3(-dir.x, 0, -dir.z).normalize() : f;
    const front = inc.dot(f);
    if (this.state === 'guard' && !this.shield.broken && front > 0.2 && part !== this.thrusters) {
      this.G.fx.sparks(point, 0x80e0ff, 3, 10);
      this.G.sound.play('shield');
      this.blocked = (this.blocked ?? 0) + 1;
      return part === this.shield ? 0.5 : 0.06;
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
  get speed() { return (this.legs.broken ? 5 : this.phase >= 2 ? 12 : 10) * (this.canDash ? 1 : 0.75); }

  think(dt) {
    const G = this.G;
    const pl = G.player;
    const dist = this.distToPlayer();
    const st = this.state;
    const t = this.stateT;
    const d = this.stateData;
    let moving = 0;
    this.poseSpeed = 8;
    let flame = 0.4;
    this.recent = this.recent.filter((r) => G.time - r.t < 1.2);

    // 空に逃げ続けると挑発する
    this.airTime = pl.pos.y > 12 ? this.airTime + dt : 0;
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
        const want = 20;
        const toP = new THREE.Vector3(pl.pos.x - this.root.position.x, 0, pl.pos.z - this.root.position.z).normalize();
        const side = new THREE.Vector3(toP.z, 0, -toP.x).multiplyScalar(this.strafeDir);
        const radial = clamp((dist - want) / 8, -1, 1);
        const mv = side.multiplyScalar(0.8).addScaledVector(toP, radial);
        this.root.position.addScaledVector(mv, this.speed * dt);
        moving = mv.length();
        // 正面から撃たれ続けたら盾で受ける
        const frontDmg = this.recent.filter((r) => r.front).reduce((a, r) => a + r.eff, 0);
        if (!this.shield.broken && frontDmg > 30 && G.time > (this.guardUntil ?? 0)) { this.guardUntil = G.time + 6; this.setState('guard'); break; }
        this.atkCd -= dt;
        if (this.atkCd <= 0) this.chooseAttack(dist);
        break;
      }
      case 'guard': {
        this.pose = 'guard';
        this.poseSpeed = 14;
        this.facePlayer(dt, 6);
        if (!d.said) { d.said = true; this.radio('guard'); this.blocked = 0; }
        if (t > 1.8 || this.shield.broken) {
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
            d.lane = G.fx.lane(this.root.position, this.root.position.clone().addScaledVector(d.dir, 34), 10, 0.25 + 0.4);
          }
          flame = 1.2;
          if (t >= wind) { d.phase = 'dash'; d.t0 = t; G.sound.play('slash'); G.sound.play('dash'); d.hit = false; }
        } else if (d.phase === 'dash') {
          this.pose = 'lunge';
          this.poseSpeed = 25;
          flame = 2.5;
          this.root.position.addScaledVector(d.dir, 80 * dt);
          G.fx.trail(this.bladeTip.getWorldPosition(new THREE.Vector3()), 0x80f0ff, 3);
          if (!d.hit && hdist(this.root.position, pl.pos) < 7 && pl.pos.y < 13) {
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
        if (!d.phase) { d.phase = 'wind'; G.sound.play('warn'); this.radio('sweep'); G.fx.marker(this.root.position, 17, 0.65, 0x60e0ff); }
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
          G.fx.trail(this.bladeTip.getWorldPosition(new THREE.Vector3()), 0x80f0ff, 4);
          const reach = this.blade.broken ? 9 : 17;
          if (!d.hit && hdist(this.root.position, pl.pos) < reach && pl.pos.y < 4.5) { d.hit = true; pl.damage(24, this.root.position); }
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
              G.combat.wave({ pos: this.root.position.clone().addScaledVector(dir, 6).setY(0), dir, speed: 46, width: 16, height: 3.2, dmg: 22, life: 3 });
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
        if (t < 0.4) { this.root.position.addScaledVector(back, 40 * dt); flame = 2; }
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
    if (moving > 0.1) this.walkPhase += dt * this.speed * 0.6;
    const sw = moving > 0.1 ? Math.sin(this.walkPhase) * 0.5 : 0;
    const j = this.j;
    this.hips.position.y = 10.4 + j.hipsY + Math.abs(sw) * 0.3;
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
    this.cape.rotation.x = damp(this.cape.rotation.x, 0.15 + moving * 0.3 + (flame > 1 ? 0.6 : 0), 5, dt);

    // 胸板の開閉と光
    const open = this.down ? 1 : 0;
    for (const p of this.plates) p.pg.rotation.y = damp(p.pg.rotation.y, p.s * open * 1.6, 5, dt);
    this.coreGlow.material.emissiveIntensity = (this.down ? 3 : 0.8) + Math.sin(G.time * 10) * 0.3;
    // 剣の光は構え中に強く
    const bm = this.blade.meshes[2]?.material;
    if (bm && !this.blade.broken) bm.emissiveIntensity = this.vulnerable ? 3 + Math.sin(G.time * 40) : 1.6;
    for (const f of this.flames) { f.visible = this.canDash && flame > 0; f.scale.set(1, flame * (0.8 + Math.random() * 0.4), 1); }
  }

  chooseAttack(dist) {
    const opts = [];
    if (dist < 14) { opts.push(['sweep', 5]); if (this.canDash) opts.push(['backstep', 2]); }
    if (this.canDash && dist > 10 && dist < 50) opts.push(['lunge', 4]);
    if (!this.blade.broken && dist > 10) opts.push(['wave', 3]);
    if (!opts.length) opts.push([dist < 14 ? 'sweep' : 'wave', 1]);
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
    this.hips.position.y = 10.4 + j.hipsY;
    this.torso.rotation.x = damp(this.torso.rotation.x, 0.9, 1, dt);
    this.armR.sh.rotation.x = damp(this.armR.sh.rotation.x, -0.2, 2, dt);
    for (const f of this.flames) f.visible = false;
  }
}
