import * as THREE from 'three';
import { Boss } from '../boss.js';
import { group, glow, rand, damp, clamp, yawTo, hdist, distPointSeg, TAU } from '../util.js';
import { attach } from '../models.js';

// ラプター: 空を飛び回る猛禽型。急降下の爪、羽根ミサイルの雨、地を走る翼の斬撃。高く飛んだ相手は追尾弾で狩る。
// 両翼の推進器を壊すと墜落し、背中の炉心に取りつける。
export const RAPTOR_INFO = {
  id: 'raptor',
  name: 'ラプター',
  title: '猛禽型 高速空戦機',
  theme: 'storm',
  music: 'raptor',
  color: '#ff6a55',
  stars: 3,
  blurb: '両翼の推進器で空を飛び回る猛禽型。急降下して鉤爪でつかみかかり、刃の羽根をミサイルにして降らせる。上へ逃げた相手には追尾弾を放つ。両翼の推進器を壊すと墜落し、背中の炉心に手が届く。',
  personality: '獲物をいたぶる狩人。すぐには仕留めず、逃げる姿を楽しむ。',
  hint: '赤い照準線が出たら急降下。横へブーストしてかわせ。空に長居すると追尾弾が来る。',
  orders: [
    { part: 'engine', first: 'カザマだ。奴は両翼の推進器で飛んでいる。二つとも壊して地面に引きずり下ろせ。', line: '残った推進器を狙え！ 落とせば背中の炉心に手が届く！' },
    { part: 'claw', line: '次は鉤爪だ。壊せば急降下の威力が落ちる。' },
    { part: 'wing', line: '翼の刃を砕け。羽根のミサイルが減るはずだ。' },
  ],
};

const LINES = {
  start: ['小さいのが一匹…。いいぞ、逃げろ。追うのが一番の楽しみだ。'],
  dive: ['そこだ、動くなよ。', '影が見えたら、もう遅い。'],
  feathers: ['羽根の雨だ。どこまで走れる？', '踊れ、踊れ！'],
  seekers: ['空は俺の庭だ。誰が飛んでいいと言った？', '飛んだな？ そこが一番の狙い目だ。'],
  slash: ['地べたごと刈り取ってやる。'],
  engineBroken: ['片翼だと…？ 面白い、狩りはこうでなくては！', '翼が…！ だが、まだ飛べる。'],
  clawBroken: ['爪を折ったか。高くつくぞ、獲物。'],
  wingBroken: ['俺の羽根を…！ 一枚残らず覚えておけ。'],
  down: ['落ちる…！ この俺が、地に…！'],
  latched: ['背に乗るな！ 降りろ、獲物の分際で！'],
  phase2: ['遊びは終わりだ。ここからは、本気で狩る。'],
  recover: ['まだだ…まだ空は俺のものだ！'],
  playerHit: ['いい声で鳴く。', 'ほら、もっと逃げろ。'],
  lowHp: ['狩られているのは…俺の方か…？'],
  defeat: ['見事だ…狩人は…お前だったか……'],
};

// 組み上げた姿での関節の位置（blender/raptor.py の js_consts() の値。左の部品。右は x を反転）
const J = {
  body: [0.000, 12.700, 0.000],
  head: [0.000, 13.700, 2.700],
  cradle: [0.000, 15.700, -2.300],
  core: [0.000, 16.960, -2.440],
  tail: [0.000, 10.100, -1.800],
  arm: [2.400, 14.500, -0.100],
  fore: [5.360, 16.460, -0.100],
  thruster: [7.060, 16.240, -0.100],
  fan1: [7.060, 16.240, -0.100],
  fan2: [7.060, 16.240, -0.100],
  fan3: [7.060, 16.240, -0.100],
  thigh: [2.800, 10.100, -0.100],
  shin: [3.380, 5.340, -1.320],
  foot: [3.960, 2.580, -0.340],
  toeF: [4.580, 1.500, 0.440],
  toeO: [5.000, 1.500, 0.040],
  toeI: [4.120, 1.500, 0.040],
  toeB: [4.520, 1.500, -0.800],
};
// 部品と親。左右にある部品は名前の後ろに _L / _R が付く
const MID = [['body', null], ['head', 'body'], ['cradle', 'body'], ['core', 'body'], ['tail', 'body']];
const PAIR = [
  ['arm', 'body'], ['fore', 'arm'], ['thruster', 'fore'], ['fan1', 'fore'], ['fan2', 'fore'], ['fan3', 'fore'],
  ['thigh', 'body'], ['shin', 'thigh'], ['foot', 'shin'], ['toeF', 'foot'], ['toeO', 'foot'], ['toeI', 'foot'], ['toeB', 'foot'],
];

const BODY_Y = J.body[1];                 // 立ち姿での胴の高さ（倍率を掛ける前）
const FLY_Y = 19, LOW_Y = 13.5, DOWN_Y = 4.3;   // 胴の高さ: ふだん / 低く構えるとき / 墜落したとき
const REACH = 92;                         // 闘技場の中心からこれより遠くへは行かない

// 姿勢。角度はどれも立ち姿からの差。sweep=翼を後ろへ, lift=翼を上へ, thigh/shin=脚（+ で後ろへ）, close=両足を寄せる, grip=爪を閉じる
const STAND = { pitch: 0, sweep: 0, lift: 0, fore: 0, fan: 0, thigh: 0, shin: 0, foot: 0, grip: 0, close: 0, head: 0, tail: 0 };
const POSES = {
  hover: { pitch: 0.42, sweep: 0.05, lift: -0.05, fore: 0, fan: 0, thigh: 0.35, shin: 0.55, foot: 0.5, grip: 0.5, head: -0.3, tail: 0.15 },
  cruise: { pitch: 0.85, sweep: 0.12, lift: -0.12, fore: 0, fan: 0, thigh: 0.55, shin: 0.5, foot: 0.7, grip: 0.7, head: -0.6, tail: 0.1 },
  climb: { pitch: -0.1, sweep: -0.35, lift: 0.2, fore: 0.1, fan: 0.08, thigh: -0.3, shin: 0.9, foot: 0.2, grip: 0.2, head: 0.25, tail: 0.3 },
  strike: { pitch: -0.15, sweep: 0.75, lift: 0.05, fore: 0.15, fan: -0.12, thigh: -0.95, shin: 0.25, foot: 0.35, grip: -0.25, close: 0.22, head: 0.35, tail: 0.4 },
  spread: { pitch: 0.12, sweep: -0.3, lift: 0.12, fore: 0.05, fan: 0.14, thigh: 0.2, shin: 0.5, foot: 0.3, grip: 0.4, head: 0.05, tail: 0.2 },
  windup: { pitch: 0.1, sweep: 0.75, lift: 0.25, fore: 0.15, fan: 0.1, thigh: 0.1, shin: 0.5, foot: 0.3, grip: 0.3, head: 0, tail: 0.2 },
  cut: { pitch: 0.6, sweep: -0.8, lift: -0.35, fore: -0.15, fan: -0.05, thigh: 0.5, shin: 0.5, foot: 0.4, grip: 0.4, head: -0.4, tail: 0 },
  down: { pitch: 1.2, sweep: -0.12, lift: -0.5, fore: -0.2, fan: -0.08, thigh: 0.25, shin: 0.1, foot: 0.6, grip: 0.3, head: -0.75, tail: -0.1 },
};

// 急降下の姿勢で、爪が胴よりどれだけ前・下にあるか（倍率を掛ける前）
const CLAW_AHEAD = 6.2, CLAW_BELOW = 6.5;

const _p = new THREE.Vector3();

export class Raptor extends Boss {
  constructor(G) {
    super(G, { name: 'ラプター', height: 23, coreHp: 2500, staggerMax: 1e9, downDuration: 9.5, radioColor: '#ff6a55', lines: LINES,
      downLine: '落ちたぞ！ 背中の炉心だ、取りついて止めを刺せ！' });
    this.pose = { ...STAND };
    this.vel = new THREE.Vector3();      // 動く速さ。自機の射撃が先回りして狙うのに使う
    this.build();
    this.root.position.set(0, 0, 45);
    this.yaw = Math.PI;
    this.root.rotation.y = this.yaw;
    this.alt = BODY_Y * this.S;          // 胴の高さ（世界の座標）
    this.roll = 0;
    this.flapT = 0;
    this.atkCd = 1.6;
    this.airCd = 4;                      // 上へ逃げた相手に追尾弾を撃つまでの間
    this.airT = 0;
    this.orbit = Math.random() < 0.5 ? 1 : -1;
    this.orbitT = 4;
    this.setState('intro');
  }

  build() {
    const j = this.joints = {}, m = this.pieces = {};
    const add = (name, parent, side) => {
      const at = J[name], from = parent ? J[parent] : [0, 0, 0], s = side === '_R' ? -1 : 1;
      const p = parent ? j[parent + side] ?? j[parent] : this.root;
      const g = j[name + side] = group(p, s * (at[0] - from[0]), at[1] - from[1], at[2] - from[2]);
      m[name + side] = attach(g, 'rap_' + name + side);
    };
    for (const [n, p] of MID) add(n, p, '');
    for (const s of ['_L', '_R']) for (const [n, p] of PAIR) add(n, p, s);
    const v = (x, y, z) => new THREE.Vector3(x, y, z);
    const both = (...names) => names.flatMap((n) => [m[n + '_L'], m[n + '_R']]);

    // 本体（効きが悪い）
    this.hull = this.addPart({
      name: 'hull', label: '機体', hp: 1e9, armor: 0.1, breakable: false, listed: false, coreShare: 0.4,
      meshes: [m.body, m.head, m.cradle, m.tail, ...both('arm', 'fore', 'thigh', 'shin')],
      colliders: [
        { obj: j.body, off: v(0, 0.6, -0.2), r: 2.9 },
        { obj: j.body, off: v(0, -1.6, -0.4), r: 2.0 },
        { obj: j.head, off: v(0, 0.4, 1.2), r: 1.4 },
        { obj: j.thigh_L, off: v(0.4, -2.2, 0), r: 1.4 },
        { obj: j.thigh_R, off: v(-0.4, -2.2, 0), r: 1.4 },
      ],
    });

    // 両翼の推進器。二つとも壊すと墜落する
    this.engines = [];
    this.flames = [];
    for (const s of [-1, 1]) {
      const side = s > 0 ? '_L' : '_R', th = j['thruster' + side];
      const flame = new THREE.Mesh(new THREE.ConeGeometry(1.0, 5, 16, 1, true).rotateX(-Math.PI / 2).translate(0, 0, -2.5), glow(0xff5a38, 0.55, 2.4));
      flame.position.set(0, 0, -1.6);
      flame.castShadow = false;
      th.add(flame);
      this.flames.push(flame);
      const part = this.addPart({
        name: 'engine' + s, label: s < 0 ? '右翼の推進器' : '左翼の推進器', meshes: [m['thruster' + side]], hp: 420, coreShare: 0.1, solid: false,
        colliders: [{ obj: th, r: 1.9 }],
        onBreak: () => { flame.visible = false; this.onEngineBroken(); },
      });
      this.engines.push({ part, flame, s, th });
    }

    // 鉤爪（左右まとめて一つ）
    this.claw = this.addPart({
      name: 'claw', label: '鉤爪', hp: 280, coreShare: 0.1, solid: false,
      meshes: both('foot', 'toeF', 'toeO', 'toeI', 'toeB'),
      colliders: [{ obj: j.foot_L, off: v(0.6, -0.9, 0.2), r: 1.8 }, { obj: j.foot_R, off: v(-0.6, -0.9, 0.2), r: 1.8 }],
      onBreak: () => this.radio('clawBroken', true),
    });

    // 翼の刃（左右別）。壊すと羽根ミサイルと斬撃がその側から出なくなる
    this.wings = [];
    for (const s of [-1, 1]) {
      const side = s > 0 ? '_L' : '_R', fore = j['fore' + side];
      const part = this.addPart({
        name: 'wing' + s, label: s < 0 ? '右翼の刃' : '左翼の刃', hp: 240, coreShare: 0.08, solid: false,
        meshes: [m['fan1' + side], m['fan2' + side], m['fan3' + side]],
        colliders: [{ obj: fore, off: v(s * 5.6, 1.6, 0), r: 2.2 }, { obj: fore, off: v(s * 5.2, 4.6, 0), r: 1.9 }, { obj: fore, off: v(s * 4.0, -3.0, 0), r: 2.0 }],
        onBreak: () => this.radio('wingBroken', true),
      });
      // 羽根の出る所（束ごとに 3 枚の先のほう）
      const tips = [[4.4, 5.6], [6.0, 3.4], [6.2, 1.2], [5.4, -1.0], [3.6, -3.6]].map(([x, y]) => group(fore, s * x, y, 0));
      this.wings.push({ part, s, tips });
    }

    this.addPart({
      name: 'core', label: '炉心', isCore: true, meshes: [m.core], hp: 1, breakable: false, listed: false,
      colliders: [{ obj: j.core, r: 1.5 }],
    });
    this.coreMats = [];
    m.core?.traverse((o) => { if (o.isMesh) this.coreMats.push({ m: o.material, base: o.material.emissiveIntensity }); });
    this.coreAnchor = group(j.core, 0, 0.6, -3.0);   // 墜落した姿勢では、背中の側が上になる
  }

  get enginesAlive() { return this.engines.filter((e) => !e.part.broken).length; }
  get wingsAlive() { return this.wings.filter((w) => !w.part.broken); }
  onEngineBroken() { if (this.enginesAlive === 0) this.goDown(); else this.radio('engineBroken', true); }
  onDown() { this.clearSight(); this.setState('down'); }
  onRecover() {
    if (this.phase === 1) { this.phase = 2; this.radio('phase2', true); } else this.radio('recover', true);
    // 予備の推進器で飛び直す
    for (const e of this.engines) {
      e.part.broken = false;
      e.part.hp = e.part.maxHp = 320;
      e.flame.visible = true;
      for (const x of e.part.meshes) { x.material.color.multiplyScalar(2.6); x.userData.baseEmissive.setRGB(0.12, 0.02, 0.01); }
    }
    this.G.ui.toast('予備推進器 点火', 2);
    this.G.sound.play('jet');
    this.setState('rise');
  }
  onLatched() { this.radio('latched', true); }
  onPlayerDamaged() { if (Math.random() < 0.4) this.radio('playerHit'); }
  onDamaged() { if (this.coreHp < this.maxCoreHp * 0.25) this.radio('lowHp'); }
  coreArmor() { return this.down ? 1 : 0.1; }

  // 急降下の照準線
  clearSight() { if (this.sight) { this.G.fx.remove(this.sight); this.sight = null; } }

  // ---- 動き ----
  think(dt) {
    if (this.state === 'gallery') { this.standIdle(); return; }
    const G = this.G, pl = G.player, S = this.S;
    const pos = this.root.position, before = _p.copy(pos).clone();
    before.y = this.alt;
    const t = this.stateT, d = this.stateData;
    const p2 = this.phase >= 2;
    const lame = this.enginesAlive === 1;
    let pose = POSES.hover, altT = FLY_Y * S, altK = 2.2, poseK = 5, turn = 2.4, flap = 1, rollT = 0, thrust = 0.6, lead = 0;

    switch (this.state) {
      case 'intro':
        // 翼を広げて地面に立ち、飛び立つ
        if (t > 0.5 && !d.said) { d.said = true; this.radio('start', true); }
        if (t < 2) { pose = STAND; altT = BODY_Y * S; altK = 8; flap = 0; thrust = 0; turn = 0; }
        else {
          if (!d.off) { d.off = true; G.sound.play('jet'); G.addShake(0.4); this.dust(10); }
          pose = POSES.climb; thrust = 1; flap = 1.6;
        }
        if (t > 3.4) this.setState('idle');
        break;

      case 'idle': {
        const moved = this.cruise(dt, (p2 ? 36 : 28) * (lame ? 0.65 : 1));
        pose = moved > 12 ? POSES.cruise : POSES.hover;
        lead = this.orbit * 0.7;
        rollT = -this.orbit * 0.32 * clamp(moved / 28, 0, 1);
        altT = (FLY_Y + Math.sin(G.time * 0.9) * 1.6) * S;
        thrust = 0.8;
        this.atkCd -= dt;
        // 高く飛び続ける相手には、追尾弾で応える
        this.airCd -= dt;
        this.airT = pl.pos.y > 14 ? this.airT + dt : 0;
        if (this.airT > 0.45 && this.airCd <= 0) this.setState('seekers');
        else if (this.atkCd <= 0) this.chooseAttack();
        break;
      }

      case 'dive': ({ pose, altT, altK, poseK, turn, flap, thrust } = this.dive(dt, t, d, { pose, altT, altK, poseK, turn, flap, thrust })); break;

      case 'feathers': {
        // 翼を広げて止まり、刃の羽根を打ち上げて降らせる
        pose = t < 0.55 ? POSES.windup : POSES.spread; poseK = 7; flap = 0.3; altT = (FLY_Y + 2) * S;
        if (!d.said) { d.said = true; this.radio('feathers'); G.sound.play('warn'); }
        const wings = this.wingsAlive, n = (p2 ? 11 : 8) * wings.length, gap = 0.085;
        d.n = d.n ?? 0;
        while (d.n < n && t > 0.7 + d.n * gap) { this.featherShot(wings[d.n % wings.length], d.n); d.n++; }
        if (t > 0.7 + n * gap + 1.1) this.endAttack();
        break;
      }

      case 'seekers': {
        // 翼の付け根から追尾弾。高く飛んでいるほどよく曲がる
        pose = POSES.spread; poseK = 8; flap = 0.5; turn = 4;
        if (!d.said) { d.said = true; this.radio('seekers'); G.sound.play('warn'); this.airCd = p2 ? 4 : 5.5; this.airT = 0; }
        const n = p2 ? 7 : 5;
        d.n = d.n ?? 0;
        while (d.n < n && t > 0.6 + d.n * 0.14) { this.seeker(d.n); d.n++; }
        if (t > 0.6 + n * 0.14 + 0.6) this.endAttack(0.5);
        break;
      }

      case 'slash': {
        // 低く構えて翼を振り抜き、地を走る斬撃を放つ。飛び越えられる
        altT = LOW_Y * S; altK = 4; flap = 0; turn = t < 0.75 ? 3 : 0.6;
        const n = p2 ? 2 : 1;
        d.n = d.n ?? 0;
        const c = t - 0.95 - d.n * 0.8;
        pose = d.n >= n || c > -0.12 || (d.n > 0 && c < -0.45) ? POSES.cut : POSES.windup; poseK = pose === POSES.cut ? 16 : 7;
        if (!d.said) { d.said = true; this.radio('slash'); G.sound.play('warn'); }
        if (d.n < n && c > 0) { this.slashWaves(d.n); d.n++; }
        if (t > 0.95 + n * 0.8 + 0.6) this.endAttack();
        break;
      }

      case 'down': {
        // 墜落。前のめりに落ち、背中の炉心が上を向く
        pose = POSES.down; poseK = 4; flap = 0; turn = 0; thrust = 0; altT = DOWN_Y * S;
        d.v = (d.v ?? 0) + 75 * dt;
        if (this.alt > DOWN_Y * S) {
          this.alt = Math.max(DOWN_Y * S, this.alt - d.v * dt);
          rollT = 0.5;
          if (Math.random() < dt * 30) G.fx.smoke(this.joints.body.getWorldPosition(_p), 4 * S, 0x2a2420, 1.4);
        } else if (!d.crash) {
          d.crash = true;
          G.sound.play('explode', 1.3); G.sound.play('stomp');
          G.addShake(0.9);
          G.fx.debrisBurst(pos.clone().setY(1), 20, 34, 3.2, 0x9a7a50);
          this.dust(16);
        }
        altK = 0;
        if (Math.random() < dt * 5) G.fx.smoke(pos.clone().add(new THREE.Vector3(rand(-7, 7) * S, 2, rand(-5, 5) * S)), 3 * S, 0x2a2420, 1.6);
        break;
      }

      case 'rise':
        pose = POSES.climb; thrust = 1; flap = 1.8; turn = 1.5; altK = 1.6;
        if (!d.off) { d.off = true; this.dust(12); G.addShake(0.4); }
        if (t > 1.7) { this.atkCd = 0.8; this.setState('idle'); }
        break;
    }

    // 闘技場の中に収める
    const r = Math.hypot(pos.x, pos.z);
    if (r > REACH) { pos.x *= REACH / r; pos.z *= REACH / r; }
    if (altK) this.alt = damp(this.alt, altT, altK, dt);
    pos.y = this.alt - BODY_Y * S;
    if (turn) {
      const want = yawTo(pos, pl.pos) + lead;
      this.yaw += clamp(((want - this.yaw + Math.PI) % TAU + TAU) % TAU - Math.PI, -turn * dt, turn * dt);
      this.root.rotation.y = this.yaw;
    }
    // 片方の推進器を失うと、その側へ傾く
    if (lame && !this.down) rollT += this.engines[0].part.broken ? -0.2 : 0.2;
    this.roll = damp(this.roll, rollT, 3, dt);
    this.applyPose(dt, pose, poseK, flap);

    // 推進器の炎と炉心の光
    for (const e of this.engines) if (!e.part.broken) {
      e.flame.scale.set(1, 1, Math.max(0.05, thrust * (0.85 + Math.random() * 0.3)));
      if (thrust >= 1 && Math.random() < dt * 40) G.fx.trail(e.flame.localToWorld(_p.set(0, 0, -3)), 0xff7050, 2.6);
    }
    for (const c of this.coreMats) c.m.emissiveIntensity = c.base * ((this.down ? 1.8 : 0.9) + Math.sin(G.time * 7) * 0.2);
    if (dt > 0) this.vel.set(pos.x - before.x, this.alt - before.y, pos.z - before.z).divideScalar(dt);
  }

  // 図鑑の立ち姿。翼と頭と尾がわずかに揺れる
  standIdle() {
    const t = this.G.time, j = this.joints, sway = Math.sin(t * 1.3) * 0.018;
    this.root.position.y = 0;
    j.arm_L.rotation.z = sway;
    j.arm_R.rotation.z = -sway;
    j.head.rotation.x = Math.sin(t * 0.9) * 0.02;
    j.tail.rotation.x = Math.sin(t * 1.1 + 1) * 0.015;
  }

  applyPose(dt, want, k, flap) {
    const q = this.pose, j = this.joints;
    for (const n in q) q[n] = damp(q[n], want[n] ?? 0, k, dt);
    this.flapT += dt * (5.5 + flap * 2.5);
    this.flapA = damp(this.flapA ?? 0, flap, 4, dt);
    const f = Math.sin(this.flapT) * 0.3 * this.flapA, f2 = Math.sin(this.flapT - 0.9) * 0.2 * this.flapA;   // 翼の先は遅れてついてくる
    j.body.rotation.set(q.pitch + f * 0.06, 0, this.roll);
    for (const s of [1, -1]) {
      const e = s > 0 ? '_L' : '_R';
      j['arm' + e].rotation.set(0, s * (q.sweep + f), s * q.lift);
      j['fore' + e].rotation.set(0, s * f2, s * q.fore);
      j['fan1' + e].rotation.z = s * q.fan;
      j['fan3' + e].rotation.z = -s * q.fan;
      j['thigh' + e].rotation.set(q.thigh, 0, -s * q.close);
      j['shin' + e].rotation.x = q.shin;
      j['foot' + e].rotation.x = q.foot;
      j['toeF' + e].rotation.x = q.grip;
      j['toeB' + e].rotation.x = -q.grip;
      j['toeO' + e].rotation.z = -s * q.grip;
      j['toeI' + e].rotation.z = s * q.grip;
    }
    j.head.rotation.x = q.head;
    j.tail.rotation.x = q.tail - f * 0.15;
  }

  // 相手の周りを回って飛ぶ。戻り値は進んだ速さ
  cruise(dt, speed) {
    const pos = this.root.position, pl = this.G.player;
    this.orbitT -= dt;
    if (this.orbitT <= 0) { this.orbitT = rand(3, 6); if (Math.random() < 0.5) this.orbit *= -1; }
    let dx = pos.x - pl.pos.x, dz = pos.z - pl.pos.z;
    const dist = Math.max(1, Math.hypot(dx, dz));
    dx /= dist; dz /= dist;
    const radial = clamp((66 - dist) / 20, -1, 1);
    const go = new THREE.Vector3(dz * this.orbit + dx * radial, 0, -dx * this.orbit + dz * radial).normalize();
    // 端に着いたら回る向きを変える
    if (Math.hypot(pos.x, pos.z) > REACH - 4 && go.x * pos.x + go.z * pos.z > 0) {
      if ((this.edgeT ?? 0) < this.G.time) { this.orbit *= -1; this.edgeT = this.G.time + 1.5; }
      go.set(-pos.x, 0, -pos.z).normalize().addScaledVector(new THREE.Vector3(dz * this.orbit, 0, -dx * this.orbit), 1).normalize();
    }
    this.move = (this.move ?? new THREE.Vector3()).lerp(go.multiplyScalar(speed), 1 - Math.exp(-dt * 2));
    pos.addScaledVector(this.move, dt);
    return this.move.length();
  }

  // 急降下: 高く上がって狙いを定め、爪を前に突っ込み、反対側へ抜ける。相手が空にいればその高さへ来る
  dive(dt, t, d, o) {
    const G = this.G, pl = G.player, S = this.S, pos = this.root.position;
    const tracking = 0.95, hold = 0.4;
    if (!d.phase) {
      d.phase = 'aim'; d.count = (this.phase >= 2 ? 2 : 1); d.t0 = 0;
      this.radio('dive');
    }
    const u = t - d.t0;
    if (d.phase === 'aim') {
      Object.assign(o, { pose: POSES.climb, altT: (FLY_Y + 7) * S, altK: 3.2, turn: 5, flap: 1.4, thrust: 0.9 });
      if (!this.sight) { this.sight = G.fx.beamMesh(0xff2010, 0.35); G.sound.play('warn'); }
      if (u < tracking) {
        const k = clamp(0.25 + hdist(pos, pl.pos) / 260, 0.25, 0.6);
        d.to = pl.pos.clone().add(new THREE.Vector3(pl.vel.x, 0, pl.vel.z).multiplyScalar(k));
      } else if (!d.mark) {
        d.mark = true;
        G.sound.play('lock');
        d.dir = new THREE.Vector3(d.to.x - pos.x, 0, d.to.z - pos.z);
        if (d.dir.lengthSq() < 1) d.dir.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
        d.dir.normalize();
        G.fx.marker(d.to, 11, hold + 0.55, 0xff3018);
        if (d.to.y < 8) G.fx.lane(d.to.clone().addScaledVector(d.dir, -26), d.to.clone().addScaledVector(d.dir, 20), 22, hold + 0.5);
      }
      const eye = this.joints.head.getWorldPosition(_p).clone();
      G.fx.setBeam(this.sight, eye, d.to.clone().setY(d.to.y + 3));
      this.sight.material.opacity = d.mark ? 0.95 : 0.35 + 0.25 * Math.sin(t * 30);
      if (u > tracking + hold) {
        this.clearSight();
        d.phase = 'strike'; d.t0 = t; d.hit = false;
        d.from = pos.clone().setY(this.alt);
        // 爪が d.to に届くときの胴の位置
        d.at = d.to.clone().addScaledVector(d.dir, -CLAW_AHEAD * S).setY(d.to.y + CLAW_BELOW * S);
        d.out = d.at.clone().addScaledVector(d.dir, 48);
        const r = Math.hypot(d.out.x, d.out.z);
        if (r > REACH) { d.out.x *= REACH / r; d.out.z *= REACH / r; }
        d.out.y = FLY_Y * S;
        d.T = clamp(d.from.distanceTo(d.at) / (this.enginesAlive === 1 ? 85 : 115), 0.38, 0.85);
        this.hull.solid = false;         // 通り抜けるあいだは相手を押さない
        G.sound.play('dash'); G.sound.play('jet');
      }
    } else if (d.phase === 'strike') {
      Object.assign(o, { pose: POSES.strike, poseK: 12, altK: 0, turn: 0, flap: 0, thrust: 1.5 });
      const k = Math.min(1, u / d.T), e = k * k * (0.6 + 0.4 * k);
      const a = d.from.clone().lerp(d.at, e);
      pos.x = a.x; pos.z = a.z; this.alt = a.y;
      this.yaw = Math.atan2(d.dir.x, d.dir.z); this.root.rotation.y = this.yaw;
      this.clawHit(d);
      if (k >= 1) {
        d.phase = 'pass'; d.t0 = t;
        G.addShake(0.45, pos);
        if (d.to.y < 8) { G.sound.play('stomp'); this.dust(8, d.to); G.fx.debrisBurst(d.to.clone().setY(1), 10, 26, 2, 0x9a7a50); }
      }
    } else if (d.phase === 'pass') {
      Object.assign(o, { pose: u < 0.25 ? POSES.strike : POSES.cruise, poseK: 7, altK: 0, turn: 0, flap: 0.6, thrust: 1.2 });
      const k = Math.min(1, u / 0.75), e = 1 - (1 - k) * (1 - k);
      const a = d.at.clone().lerp(d.out, e);
      pos.x = a.x; pos.z = a.z; this.alt = d.at.y + (d.out.y - d.at.y) * k * k;
      if (u < 0.2) this.clawHit(d);
      if (k >= 1) {
        this.hull.solid = true;
        d.count--;
        if (d.count > 0) { d.phase = 'aim'; d.t0 = t + 0.25; d.mark = false; } else { d.phase = 'rec'; d.t0 = t; }
      }
    } else {
      // 息を整えて低く浮く。斬りかかる好機
      Object.assign(o, { pose: POSES.hover, altT: LOW_Y * S, altK: 2.5, turn: 1.6, flap: 1 });
      if (u > 1.5) this.endAttack();
    }
    return o;
  }
  // 爪が触れたか
  clawHit(d) {
    if (d.hit) return;
    const pl = this.G.player;
    const [a, b] = this.claw.colliders.map((c) => { c.obj.updateWorldMatrix(true, false); return c.off.clone().applyMatrix4(c.obj.matrixWorld); });
    if (distPointSeg(pl.center, a, b) > 5 + pl.radius) return;   // 両足の間も届く
    d.hit = true;
    if (pl.damage(this.claw.broken ? 15 : 28, a.lerp(b, 0.5))) this.G.hitstop(0.06);
  }

  // 羽根を 1 枚打ち上げ、予告の円へ落とす
  featherShot(w, i) {
    const G = this.G, pl = G.player;
    const from = w.tips[(i >> 1) % w.tips.length].getWorldPosition(new THREE.Vector3());
    const at = pl.pos.clone().setY(0);
    if (i % 4 === 0) at.add(new THREE.Vector3(pl.vel.x, 0, pl.vel.z).multiplyScalar(1.3));   // 行く先を読む
    else if (i % 4 !== 2) { const a = rand(0, TAU), r = rand(7, 24); at.x += Math.sin(a) * r; at.z += Math.cos(a) * r; }
    const T = 1.75, g = 34;
    const vel = new THREE.Vector3((at.x - from.x) / T, (at.y - from.y + 0.5 * g * T * T) / T, (at.z - from.z) / T);
    const marker = G.fx.marker(at, 4.6, T, 0xff4030);
    G.combat.shell({ pos: from, vel, grav: g, r: 0.8, dmg: 12, blast: 4.6, look: 'feather', color: 0xff5a40, trail: 0xff7050, marker, size: 0.75, life: T + 1 });
    G.fx.muzzle(from, 0xff8060, 2.6);
    if (i % 2 === 0) G.sound.play('missile');
  }

  // 追尾弾。地面の近くへ降りた相手は追いきれない
  seeker(i) {
    const G = this.G, pl = G.player;
    const e = this.engines[i % 2], from = e.th.getWorldPosition(new THREE.Vector3());
    const dir = pl.center.clone().sub(from).normalize();
    const out = new THREE.Vector3(e.s * Math.cos(this.yaw), 0.35 + rand(-0.3, 0.5), -e.s * Math.sin(this.yaw));
    const vel = dir.addScaledVector(out, 0.9).normalize().multiplyScalar(this.phase >= 2 ? 58 : 50);
    G.combat.shell({ pos: from, vel, r: 0.8, dmg: 10, look: 'feather', color: 0xff3a50, trail: 0xff5060, life: 4.2, home: { turn: 3.1, low: 0.4, minY: 12, time: 3 } });
    G.fx.muzzle(from, 0xff6050, 3);
    G.sound.play('missile');
  }

  // 残っている翼の数だけ、扇形に斬撃を走らせる
  slashWaves(i) {
    const G = this.G, S = this.S, n = this.wingsAlive.length;
    const a0 = yawTo(this.root.position, G.player.pos);
    const angs = n === 2 ? (i % 2 ? [-0.2, 0.2] : [-0.38, 0, 0.38]) : [0];
    for (const a of angs) {
      const dir = new THREE.Vector3(Math.sin(a0 + a), 0, Math.cos(a0 + a));
      G.combat.wave({ pos: this.root.position.clone().setY(0).addScaledVector(dir, 7 * S), dir, speed: 50, width: 17, height: 3, dmg: 16, life: 2.6, color: 0xff5040 });
    }
    G.sound.play('blade');
    G.addShake(0.3);
    this.dust(5);
  }

  dust(n, at = this.root.position) {
    const S = this.S;
    for (let i = 0; i < n; i++) this.G.fx.smoke(new THREE.Vector3(at.x + rand(-7, 7) * S, rand(0.5, 3), at.z + rand(-7, 7) * S), 4.5 * S, 0x9a8466, 1.6);
  }

  chooseAttack() {
    const dist = this.distToPlayer(), high = this.G.player.pos.y > 14;
    const opts = [['dive', 3.5]];
    if (this.wingsAlive.length) opts.push(['feathers', 3], ['slash', high ? 0.3 : dist < 60 ? 3 : 1.8]);
    if (high) opts.push(['seekers', 3]);
    for (const o of opts) if (o[0] === this.lastAtk) o[1] *= 0.35;
    let r = Math.random() * opts.reduce((a, o) => a + o[1], 0), choice = opts[0][0];
    for (const o of opts) { r -= o[1]; if (r <= 0) { choice = o[0]; break; } }
    this.lastAtk = choice;
    this.setState(choice);
  }
  endAttack(cd = 1) {
    this.atkCd = rand(0.9, 1.7) * cd * (this.phase >= 2 ? 0.7 : 1);
    this.setState('idle');
  }

  dyingPose(dt) {
    this.clearSight();
    this.fallV = (this.fallV ?? 0) + 40 * dt;
    this.alt = Math.max(DOWN_Y * this.S, this.alt - this.fallV * dt);
    this.root.position.y = this.alt - BODY_Y * this.S;
    for (const e of this.engines) e.flame.visible = false;
    this.roll = damp(this.roll, 0.35, 1, dt);
    this.applyPose(dt, POSES.down, 2.5, 0);
  }
  remove() {
    this.clearSight();
    super.remove();
  }
}
