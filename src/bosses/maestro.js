import * as THREE from 'three';
import { Boss } from '../boss.js';
import { Hittable } from '../combat.js';
import { attach, findMesh, hasPiece } from '../models.js';
import { mat, glow, box, cyl, group, sphere, rand, damp, clamp, yawTo, hdist, TAU } from '../util.js';

// マエストロ: 空に浮かぶ指揮官機。自分では戦わず、ドローンと砲台を「指揮」する。臆病で尊大。
export const MAESTRO_INFO = {
  id: 'maestro',
  name: 'マエストロ',
  title: '空中指揮機',
  theme: 'night',
  music: 'maestro',
  color: '#ff70d0',
  stars: 3,
  blurb: '夜空に浮かぶ人型の指揮者。肋骨の中にマゼンタの核、頭上に光輪。防壁ビット3基がシールドを張り、ドローン・回転ビーム・弾の輪で攻めてくる。ビットを壊すとシールドが消え、腰の左右の格納ポッドを壊すと墜落する。',
  personality: '臆病で尊大な指揮者。近づかれると取り乱して逃げる。',
  hint: '弾の輪には必ず隙間がある。ビームは回るので回転と同じ向きに回れ。防壁ビットを落とすまでシールドは消えない。',
  orders: [
    { part: 'pod', first: 'カザマだ。あの泡のようなシールドに弾は通らん。周りを回っている防壁ビットから落とせ。', line: '次の防壁ビットだ。全部落とせばシールドが消える！' },
    { part: 'engine', line: 'シールドが消えた！ 腰の左右の格納ポッドを壊して引きずり下ろせ！' },
    { part: 'turrets', line: '輪の下のビーム砲台を潰せ。' },
  ],
};

// 関節の位置と、三面図の姿勢の角度（blender/maestro.py の定数と同じ値にする）
const JOINTS = {
  head: [0, 3.3, 0], shoulder: [5.37, 0.66, -0.86], uarm: 4.7, farm: 4.57,
  sh: { 1: [0.10, 0.227], '-1': [-0.36, -0.22] }, el: { 1: [-0.56, 0.18], '-1': [-0.33, -0.18] }, // 左 1 / 右 -1 の [x, z]
  baton: [0, -1.1, 0.53, 1.03, 0, 0.5], rings: [-4.8, -7.15, -8.7], ribOpen: 0.55,
};
// 前の版（?models=meshy）の関節
const JOINTS_OLD = {
  head: [0, 3.7, 0.2], shoulder: [4.6, 2.0, 0], uarm: 5.6, farm: 3.7,
  sh: { 1: [-0.1, 0.33], '-1': [-0.15, -0.33] }, el: { 1: [-0.2, 0.22], '-1': [-0.25, -0.22] },
  baton: [0, -0.9, 0.55, 0, 0, 0.35], rings: [-4.8, -7.2, -8.8], ribOpen: 0.8,
};

const LINES = {
  start: ['ようこそ、我がコンサートホールへ！ …ちょ、ちょっと近くない？ 諸君、演奏開始だ！'],
  summon: ['第一楽章！ 前へ！', '弦楽隊、出番だ！', '諸君、あの無作法者に拍手を！ …弾でな！'],
  beams: ['照明さん、スポットを！', '光の五線譜だ！'],
  rings: ['フォルティッシモ！', 'クレッシェンドォ！'],
  rain: ['喝采の雨を！'],
  near: ['近い近い近い！', '舞台に上がるな！ 客席へ戻りたまえ！'],
  podBroken: ['わ、私の防壁が！ 高かったんだぞあれは！', 'ビットがまた一つ…！ 誰か修理を！'],
  shieldDown: ['防壁全損…だと…？ 下がれ、下がれ下がれ！'],
  engineBroken: ['ポッドがぁ！ 片肺で飛べと言うのか！'],
  down: ['墜落ッ…！ 誰か！ 誰か私を守れぇ！'],
  latched: ['やめろ、触るな！ 指揮台に上がるなぁ！'],
  phase2: ['…もういい。即興演奏(アドリブ)の時間だ。'],
  recover: ['予備動力点火！ ふ、ふはは、まだ幕は下りんぞ！'],
  playerHit: ['ブラボー！ …私の楽団に、な！', 'ほらほら、拍子を外しているぞ！'],
  droneDown: ['私の楽団員を！'],
  lowHp: ['な、なぜだ…完璧な楽譜だったのに…'],
  defeat: ['ブラボー…なんて…言うものか……'],
};

// ドローン（ボスの手下）
const DRONE_SCALE = 1.5;
class Drone extends Hittable {
  constructor(boss, pos) {
    const G = boss.G;
    const g = new THREE.Group();
    const piece = attach(g, 'drone');
    const m1 = findMesh(piece, (m) => m.material.emissive.getHex() === 0);
    m1.material = m1.material.clone();
    g.position.copy(pos);
    g.scale.setScalar(DRONE_SCALE);
    G.scene.add(g);
    super({ name: 'drone', label: 'ドローン', colliders: [{ obj: g, r: 1.7 }], hp: 30, armor: 1, solid: false });
    this.boss = boss;
    this.G = G;
    this.mesh = g;
    this.body = m1;
    this.vel = new THREE.Vector3(rand(-10, 10), -6, rand(-10, 10));
    this.ang = rand(0, TAU);
    this.rad = rand(14, 22);
    this.height = rand(3, 9);
    this.cd = rand(1.2, 2.4);
    this.flash = 0;
  }
  hit(dmg) { this.hp -= dmg; this.flash = 1; return dmg; }
  update(dt) {
    const G = this.G;
    const pl = G.player;
    this.ang += dt * 0.6 * (this.rad > 18 ? 1 : -1);
    const want = new THREE.Vector3(pl.pos.x + Math.sin(this.ang) * this.rad, this.height + Math.sin(G.time * 2 + this.rad) * 1.5, pl.pos.z + Math.cos(this.ang) * this.rad);
    const acc = want.sub(this.mesh.position).multiplyScalar(2.2);
    this.vel.addScaledVector(acc, dt).multiplyScalar(Math.exp(-dt * 1.6));
    this.mesh.position.addScaledVector(this.vel, dt);
    this.mesh.lookAt(pl.center);
    this.cd -= dt;
    if (this.cd <= 0 && !G.boss.dead && G.state === 'battle') {
      this.cd = rand(1.8, 2.8) * (this.boss.phase >= 2 ? 0.75 : 1);
      const dir = pl.center.clone().sub(this.mesh.position).normalize();
      G.combat.shell({ pos: this.mesh.position.clone(), vel: dir.multiplyScalar(38), r: 0.55, dmg: 7, color: 0xff50c0, look: 'plasma', life: 4 });
      G.fx.muzzle(this.mesh.position, 0xff60d0, 2.4);
    }
    this.flash = Math.max(0, this.flash - dt * 8);
    this.body.material.emissive?.setScalar(this.flash);
  }
  destroy() {
    const G = this.G;
    G.fx.explosion(this.mesh.position, 0.6);
    G.sound.play('explode', 0.4);
    G.scene.remove(this.mesh);
    if (!this.boss.dead) {
      G.stats.drones++;
      if (Math.random() < 0.3) G.combat.pickup(this.mesh.position.clone());
      if (Math.random() < 0.3) this.boss.radio('droneDown');
    }
  }
}

// シールド（撃っても通らない）
class Shield extends Hittable {
  constructor(boss, obj, mesh) {
    super({ name: 'shield', label: 'シールド', colliders: [{ obj, r: 14.5 }], hp: 1, solid: true });
    this.boss = boss;
    this.mesh = mesh;
    this.flash = 0;
  }
  get active() { return this.enabled && !this.boss.dead; }
  hit(dmg, point) {
    this.flash = 1;
    this.boss.G.fx.sparks(point, 0xff90e0, 2, 8);
    this.boss.G.sound.play('shield');
    return 0;
  }
}

const FLY_Y = 34;     // ふだんの高さ（腰の位置）
const DOWN_Y = 7.5;   // 墜落したときの高さ（倍率を掛ける前）

export class Maestro extends Boss {
  constructor(G) {
    super(G, { name: 'マエストロ', height: 26.7, coreHp: 1700, staggerMax: 1e9, downDuration: 9, radioColor: '#ff70d0', lines: LINES });
    this.build();
    this.root.position.set(0, FLY_Y, 45);
    this.yaw = Math.PI;
    this.alt = FLY_Y;
    this.atkCd = 2.5;
    this.waypoint = null;
    this.setState('intro');
  }

  build() {
    // 胴体（腰が原点）。名前の disc は傾き・墜落の処理で使う
    const body = this.disc = group(this.root, 0, 0, 0);
    const hullMeshes = [attach(body, 'mae_body')];
    // 胸と、肋骨の中の核（前からだけ見える）
    const isNew = hasPiece('mae_pad_L');
    const J = this.J = isNew ? JOINTS : JOINTS_OLD;
    const chest = this.dome = group(body, 0, 5.6, 0);
    const corePiece = attach(chest, 'mae_core');
    this.coreGlow = findMesh(corePiece, (m) => m.material.emissive.getHex() !== 0);
    this.coreGlowBase = this.coreGlow.material.emissiveIntensity;
    // 肋骨は左右に分かれ、背骨の横の蝶番でダウン中に前へ開く
    this.ribs = [];
    for (const s of [1, -1]) {
      const rg = group(chest, s * 0.45, 0, -2.3);
      hullMeshes.push(attach(rg, s > 0 ? 'mae_rib_L' : 'mae_rib_R'));
      this.ribs.push({ rg, s });
    }
    const head = this.head = group(chest, ...J.head);
    hullMeshes.push(attach(head, 'mae_head'));
    // 腕（右手に指揮棒）
    const arm = (s) => {
      const side = s > 0 ? 'L' : 'R';
      const at = [s * J.shoulder[0], J.shoulder[1], J.shoulder[2]];
      const sh = group(chest, ...at, J.sh[s][0], 0, J.sh[s][1]);
      attach(sh, 'mae_uarm_' + side);
      const el = group(sh, 0, -J.uarm, 0, J.el[s][0], 0, J.el[s][1]);
      attach(el, isNew ? 'mae_farm_' + side : 'mae_farm');
      const hand = group(el, 0, -J.farm, 0);
      attach(hand, 'mae_hand_' + side);
      // 肩当ては腕と別に、腕の動きへ半分だけついていく
      const pad = group(chest, ...at);
      if (isNew) hullMeshes.push(attach(pad, 'mae_pad_' + side));
      return { sh, el, hand, pad, s };
    };
    this.armL = arm(1);
    this.armR = arm(-1);
    for (const a of [this.armL, this.armR]) a.sh.traverse((o) => { if (o.isMesh && !hullMeshes.includes(o)) hullMeshes.push(o); });
    const baton = this.baton = group(this.armR.hand, ...J.baton);
    hullMeshes.push(attach(baton, 'mae_baton'));
    this.batonTip = sphere(baton, 0.24, glow(0xffffff), 0, 6.3, 0, 8);
    // 下の3つの輪（交互に回る）
    this.rings = J.rings.map((y, i) => {
      const rg = group(body, 0, y, 0);
      hullMeshes.push(attach(rg, 'mae_ring' + (i + 1)));
      return rg;
    });
    // 上の輪の明かり
    const pink = glow(0xff60d0);
    this.rimLights = [];
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * TAU;
      const l = sphere(this.rings[0], 0.2, pink, Math.sin(a) * 6.68, 0, Math.cos(a) * 6.68, 6);
      l.castShadow = false;
      this.rimLights.push(l);
    }

    this.hull = this.addPart({
      name: 'hull', label: '船体', meshes: hullMeshes, hp: 1e9, armor: 0.1, breakable: false, listed: false, coreShare: 0.4,
      colliders: [
        { obj: chest, off: new THREE.Vector3(0, 0.4, -0.8), r: 3.8 },
        { obj: body, off: new THREE.Vector3(0, -0.4, 0), r: 3.0 },
        { obj: body, off: new THREE.Vector3(0, -5, 0), r: 2.2 },
        { obj: body, off: new THREE.Vector3(0, -8.3, 0), r: 1.5 },
        { obj: head, off: new THREE.Vector3(0, 1.8, 0.8), r: 1.7 },
        { obj: this.armL.sh, off: new THREE.Vector3(0.7, 0.5, 0), r: 2.2 },
        { obj: this.armR.sh, off: new THREE.Vector3(-0.7, 0.5, 0), r: 2.2 },
      ],
    });

    // 上の輪の下面のビーム砲台
    this.turrets = [];
    const tMeshes = [];
    for (let i = 0; i < 4; i++) {
      const a = (i / 4) * TAU + Math.PI / 4;
      const tg = group(this.rings[0], Math.sin(a) * 6.3, -0.45, Math.cos(a) * 6.3);
      tMeshes.push(attach(tg, 'mae_turret'));
      const tip = group(tg, 0, -1.6, 0);
      this.turrets.push(tip);
    }
    this.turretPart = this.addPart({
      name: 'turrets', label: 'ビーム砲台', meshes: tMeshes, hp: 300, armor: 1, coreShare: 0.1,
      colliders: this.turrets.map((t) => ({ obj: t.parent, r: 1.6 })),
      onBreak: () => this.radio('podBroken', true),
    });

    // 腰の左右の格納ポッド（二枚貝）。下へ浮力の光を噴く。両方壊すと墜落
    this.engines = [];
    for (const s of [-1, 1]) {
      const eg = group(body, s * 4.6, -0.6, 0);
      const em = [attach(eg, isNew ? (s > 0 ? 'mae_clam_L' : 'mae_clam_R') : 'mae_clam')];
      const flame = new THREE.Mesh(new THREE.ConeGeometry(0.7, 3.5, 12), glow(0xff70d8, 0.6));
      flame.rotation.x = Math.PI;
      flame.position.y = -4.6;
      eg.add(flame);
      const part = this.addPart({
        name: 'engine' + s, label: s < 0 ? '右の格納ポッド' : '左の格納ポッド', meshes: em, hp: 200, armor: 1, coreShare: 0.1,
        colliders: [{ obj: eg, off: new THREE.Vector3(0, 0, 0), r: 2.9 }],
        onBreak: () => { flame.visible = false; this.onEngineBroken(); },
      });
      this.engines.push({ eg, part, flame, s });
    }

    // 防壁ビット 3 基（周りを回ってシールドを張る）
    this.pods = [];
    for (let i = 0; i < 3; i++) {
      const pg = group(this.root, 0, 0, 0);
      const pm = [attach(pg, 'mae_pod')];
      const link = this.G.fx.beamMesh(0xff60d0, 0.25);
      const part = this.addPart({
        name: 'pod' + i, label: '防壁ビット' + 'ABC'[i], meshes: pm, hp: 130, armor: 1, coreShare: 0.05,
        colliders: [{ obj: pg, r: 2.3 }],
        onBreak: () => { pg.visible = false; link.visible = false; this.onPodBroken(); },
      });
      this.pods.push({ pg, part, link, a0: (i / 3) * TAU });
    }

    // シールドの泡
    const shieldMesh = new THREE.Mesh(
      new THREE.SphereGeometry(14.5, 48, 24),
      // 縁ほど濃く、正面は透ける泡。中の機体が見えるように
      new THREE.ShaderMaterial({
        uniforms: { color: { value: new THREE.Color(0xff60d0) }, opacity: { value: 0.12 }, time: { value: 0 } },
        vertexShader: `varying vec3 vN; varying vec3 vV; varying vec3 vP;
          void main(){ vec4 wp = modelMatrix * vec4(position,1.0); vN = normalize(mat3(modelMatrix) * normal); vV = normalize(cameraPosition - wp.xyz); vP = position; gl_Position = projectionMatrix * viewMatrix * wp; }`,
        fragmentShader: `uniform vec3 color; uniform float opacity; uniform float time; varying vec3 vN; varying vec3 vV; varying vec3 vP;
          void main(){
            float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), 3.0);
            float hex = 0.5 + 0.5 * sin(vP.y * 1.6 + time * 2.0) * sin(atan(vP.z, vP.x) * 18.0);
            float a = f * 1.4 + 0.25 * hex * f + 0.01;
            gl_FragColor = vec4(color * a * opacity * 5.0, 1.0);
          }`,
        transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.FrontSide,
      }),
    );
    body.add(shieldMesh);
    this.shieldMesh = shieldMesh;
    this.shield = new Shield(this, body, shieldMesh);
    this.extra.push(this.shield);

    // 下を照らすスポットライト（夜の舞台）
    this.spot = new THREE.SpotLight(0xff80e0, 600, 140, 0.5, 0.6, 1.5);
    this.spot.position.set(0, -12, 0);
    body.add(this.spot);
    body.add(this.spot.target);
    this.spot.target.position.set(0, -30, 0);

    this.addPart({
      name: 'core', label: '指揮核', isCore: true, meshes: [corePiece], hp: 1, breakable: false, listed: false,
      colliders: [{ obj: chest, off: new THREE.Vector3(0, -0.6, 1.6), r: 2.2 }],
    });
    this.coreAnchor = group(chest, 0, -0.5, 4.6);
  }

  get podsAlive() { return this.pods.filter((p) => !p.part.broken).length; }
  onPodBroken() {
    if (this.podsAlive === 0) {
      this.shield.enabled = false;
      this.shieldMesh.visible = false;
      this.radio('shieldDown', true);
      this.G.ui.toast('シールド消滅！ 格納ポッドを狙え', 2.5);
      this.G.sound.play('break');
      this.setState('flee');
    } else this.radio('podBroken', true);
  }
  onEngineBroken() {
    if (this.engines.every((e) => e.part.broken)) this.goDown();
    else this.radio('engineBroken', true);
  }
  onDown() { this.setState('down'); }
  onRecover() {
    if (this.phase === 1) { this.phase = 2; this.radio('phase2', true); } else this.radio('recover', true);
    // 予備動力（格納ポッドが息を吹き返す）
    for (const e of this.engines) {
      e.part.broken = false;
      e.part.hp = e.part.maxHp = 150;
      e.flame.visible = true;
      for (const m of e.part.meshes) { m.material.color.multiplyScalar(2.6); m.userData.baseEmissive.setRGB(0.05, 0.02, 0.08); }
    }
    this.G.ui.toast('予備動力点火', 2);
    this.setState('rise');
  }
  onLatched() { this.radio('latched', true); }
  onPlayerDamaged() { if (Math.random() < 0.4) this.radio('playerHit'); }
  onDamaged() { if (this.coreHp < this.maxCoreHp * 0.25) this.radio('lowHp'); }
  coreArmor() { return this.down ? 1 : 0.1; }
  defaultTarget() {
    if (this.down && this.core.active) return this.core;
    const pod = this.pods.find((p) => p.part.active);
    if (pod) return pod.part;
    const eng = this.engines.find((e) => e.part.active);
    return eng ? eng.part : this.core;
  }

  think(dt) {
    const G = this.G;
    const pl = G.player;
    const st = this.state;
    const t = this.stateT;
    const d = this.stateData;
    const pos = this.root.position;
    const hd = hdist(pos, pl.pos);
    const S = this.S;
    let speed = this.phase >= 2 ? 14 : 10;
    let conduct = 0;
    let altT = FLY_Y;

    // 近づかれたら逃げる
    if (!this.down && st !== 'intro' && hd < 18 * S && pl.pos.y > 8 * S) {
      this.radio('near');
      this.waypoint = null;
      speed = 28;
      d.panic = true;
    }

    switch (st) {
      case 'intro':
        conduct = t > 1 ? 1 : 0;
        if (t > 0.5 && !d.said) { d.said = true; this.radio('start', true); }
        if (t > 3.2) this.setState('idle');
        break;
      case 'flee':
        speed = 26;
        if (t > 2) this.setState('idle');
        // fallthrough 的に移動だけ
        this.move(dt, speed);
        break;
      case 'idle':
        this.move(dt, speed);
        this.atkCd -= dt;
        if (this.atkCd <= 0) this.chooseAttack();
        break;
      case 'summon':
        conduct = 1;
        this.move(dt, speed * 0.5);
        if (!d.done && t > 0.8) {
          d.done = true;
          this.radio('summon');
          const n = Math.min(this.phase >= 2 ? 4 : 3, 7 - this.minions.length);
          for (let i = 0; i < n; i++) {
            const p = pos.clone().add(new THREE.Vector3(rand(-6, 6), -3, rand(-6, 6)).multiplyScalar(S));
            this.minions.push(new Drone(this, p));
            G.fx.sparks(p, 0xff80e0, 8, 10);
          }
          G.sound.play('warn');
        }
        if (t > 1.6) this.endAttack();
        break;
      case 'beams': {
        conduct = 2;
        if (!d.started) {
          d.started = true;
          this.radio('beams');
          G.sound.play('warn');
          const a0 = rand(0, TAU);
          const dirSign = Math.random() < 0.5 ? 1 : -1;
          const spin = (this.phase >= 2 ? 0.75 : 0.55) * dirSign;
          const center = new THREE.Vector3(pl.pos.x * 0.5 + pos.x * 0.5, 0, pl.pos.z * 0.5 + pos.z * 0.5);
          this.turrets.forEach((tip, i) => {
            G.combat.beam({
              warn: 1.2, fire: this.phase >= 2 ? 3.2 : 2.6, width: 2.2, dmg: 18, color: 0xff60d0, warnColor: 0xff2090,
              ends: (bt) => {
                const a = tip.getWorldPosition(new THREE.Vector3());
                if (this.turretPart.broken || this.dead || this.down) return [a, a];
                const ang = a0 + i * (TAU / 4) + Math.max(0, bt - 1.2) * spin;
                const r = 8 + Math.min(bt, 1.2) / 1.2 * 28 + Math.sin(bt * 1.5) * 6;
                return [a, new THREE.Vector3(center.x + Math.sin(ang) * r, 0, center.z + Math.cos(ang) * r)];
              },
            });
          });
        }
        if (t > (this.phase >= 2 ? 4.6 : 4)) this.endAttack();
        break;
      }
      case 'rings': {
        conduct = 3;
        const n = this.phase >= 2 ? 4 : 3;
        d.fired = d.fired ?? 0;
        if (d.fired === 0 && !d.said) { d.said = true; this.radio('rings'); }
        if (d.fired < n && t > 0.6 + d.fired * 0.9) { this.ringVolley(); d.fired++; }
        if (t > 0.6 + n * 0.9 + 1) this.endAttack();
        break;
      }
      case 'rain': {
        conduct = 2;
        d.fired = d.fired ?? 0;
        if (d.fired === 0 && !d.said) { d.said = true; this.radio('rain'); }
        const n = 10;
        if (d.fired < n && t > 0.4 + d.fired * 0.12) {
          const target = pl.pos.clone().add(new THREE.Vector3(rand(-14, 14), 0, rand(-14, 14)));
          if (d.fired % 3 === 0) target.copy(pl.pos).add(new THREE.Vector3(pl.vel.x, 0, pl.vel.z).multiplyScalar(1.2));
          target.y = 0;
          const from = pos.clone().add(new THREE.Vector3(0, -2 * S, 0));
          const T = 1.5, g = 20;
          const vel = new THREE.Vector3((target.x - from.x) / T, (target.y - from.y + 0.5 * g * T * T) / T, (target.z - from.z) / T);
          const marker = G.fx.marker(target, 5, T, 0xff3090);
          G.combat.shell({ pos: from, vel, grav: g, r: 0.9, dmg: 14, blast: 5, look: 'plasma', color: 0xff50c0, trail: 0xff80e0, marker, size: 0.8, life: T + 1 });
          d.fired++;
        }
        if (t > 0.4 + n * 0.12 + 1.2) this.endAttack();
        break;
      }
      case 'rise':
        if (t > 2.2) { this.atkCd = 1; this.setState('idle'); }
        break;
    }

    // 高度と傾き
    if (this.down) altT = DOWN_Y * S;
    this.alt = damp(this.alt, altT + (this.down ? 0 : Math.sin(G.time * 0.8) * 1.5), this.down ? 1.6 : 1.2, dt);
    pos.y = this.alt;
    const tiltT = this.down ? 0.22 : 0;
    this.disc.rotation.z = damp(this.disc.rotation.z, tiltT + (this.engines[0].part.broken !== this.engines[1].part.broken ? (this.engines[0].part.broken ? -0.12 : 0.12) : 0), 2, dt);
    // 体はいつも相手の方を向く（核は前からしか見えない）
    if (!this.dead) this.facePlayer(dt, this.down ? 0.3 : 1.0);
    for (const [i, r] of this.rings.entries()) r.rotation.y += dt * (this.down ? 0.1 : 1) * [0.4, -0.7, 1.1][i];

    // 右腕で指揮棒を振る。左腕は拍子をとる
    const bt = G.time * (conduct ? 4 + conduct : 1);
    const limp = this.down ? 1 : 0;
    const rA = this.armR, lA = this.armL, J = this.J;
    rA.sh.rotation.x = damp(rA.sh.rotation.x, limp ? 0.15 : conduct ? -1.1 + Math.sin(bt) * 0.45 : J.sh[-1][0] + Math.sin(G.time * 0.7) * 0.05, 8, dt);
    rA.sh.rotation.z = damp(rA.sh.rotation.z, J.sh[-1][1] + (conduct && !limp ? Math.cos(bt * 0.5) * 0.35 - 0.2 : 0), 8, dt);
    rA.el.rotation.x = damp(rA.el.rotation.x, limp ? 0 : conduct ? -0.8 + Math.sin(bt + 0.6) * 0.4 : J.el[-1][0], 8, dt);
    lA.sh.rotation.x = damp(lA.sh.rotation.x, limp ? 0.15 : conduct ? -0.6 + Math.sin(bt * 0.5) * 0.25 : J.sh[1][0], 5, dt);
    lA.el.rotation.x = damp(lA.el.rotation.x, limp ? 0 : conduct ? -0.7 : J.el[1][0], 5, dt);
    for (const a of [rA, lA]) {
      a.pad.rotation.x = (a.sh.rotation.x - J.sh[a.s][0]) * 0.5;
      a.pad.rotation.z = (a.sh.rotation.z - J.sh[a.s][1]) * 0.5;
    }
    this.head.rotation.x = damp(this.head.rotation.x, limp ? 0.5 : conduct ? Math.sin(bt * 0.5) * 0.1 : 0, 4, dt);

    // ポッドの周回とリンク
    for (const p of this.pods) {
      if (p.part.broken) continue;
      const a = p.a0 + G.time * 0.5;
      p.pg.position.set(Math.sin(a) * 20, Math.sin(G.time * 1.3 + p.a0) * 3, Math.cos(a) * 20);
      p.pg.rotation.y += dt * 2;
      const from = pos.clone();
      const to = p.pg.getWorldPosition(new THREE.Vector3());
      G.fx.setBeam(p.link, from, to);
      p.link.material.opacity = 0.4 + Math.sin(G.time * 6 + p.a0) * 0.2;
    }
    // シールドの見た目
    if (this.shield.enabled) {
      this.shield.flash = Math.max(0, this.shield.flash - dt * 4);
      this.shieldMesh.material.uniforms.opacity.value = 0.05 + this.shield.flash * 0.25 + Math.sin(G.time * 3) * 0.015;
      this.shieldMesh.material.uniforms.time.value = G.time;
    }
    // 肋骨の開閉
    const open = this.down ? 1 : 0;
    for (const r of this.ribs) r.rg.rotation.y = damp(r.rg.rotation.y, r.s * open * this.J.ribOpen, 3, dt);
    this.coreGlow.material.emissiveIntensity = this.coreGlowBase * ((this.down ? 3 : 1) + Math.sin(G.time * 6) * 0.3);
    const blink = Math.floor(G.time * 6);
    this.rimLights.forEach((l, i) => { l.visible = this.down ? (blink + i) % 2 === 0 : (blink + i) % 4 !== 0; });
    if (this.down && Math.random() < dt * 8) G.fx.smoke(pos.clone().add(new THREE.Vector3(rand(-8, 8), 1, rand(-8, 8)).multiplyScalar(S)), 5 * S, 0x2a2026, 2);
  }

  move(dt, speed) {
    const G = this.G;
    const pl = G.player;
    const pos = this.root.position;
    if (!this.waypoint || hdist(pos, this.waypoint) < 4) {
      // プレイヤーから 48〜66m 離れた場所を選ぶ
      for (let k = 0; k < 8; k++) {
        const a = rand(0, TAU), r = rand(48, 66);
        const w = new THREE.Vector3(pl.pos.x + Math.sin(a) * r, 0, pl.pos.z + Math.cos(a) * r);
        if (Math.hypot(w.x, w.z) < 95) { this.waypoint = w; break; }
      }
      if (!this.waypoint) this.waypoint = new THREE.Vector3(rand(-50, 50), 0, rand(-50, 50));
    }
    const dir = new THREE.Vector3(this.waypoint.x - pos.x, 0, this.waypoint.z - pos.z);
    const len = dir.length();
    if (len > 0.01) pos.addScaledVector(dir.normalize(), Math.min(len, speed * dt));
    const r = Math.hypot(pos.x, pos.z);
    if (r > 95) { pos.x *= 95 / r; pos.z *= 95 / r; }
    this.yaw = yawTo(pos, pl.pos);
  }

  // 隙間のある弾の輪を地面すれすれに広げる
  ringVolley() {
    const G = this.G;
    const center = this.root.position.clone();
    const N = 26;
    const gap = rand(0, TAU);
    const gapW = 0.55;
    const orbs = [];
    for (let i = 0; i < N; i++) {
      const a = (i / N) * TAU;
      const da = Math.abs(((a - gap + Math.PI * 3) % TAU) - Math.PI);
      if (da < gapW) continue;
      // 当たり判定は半径 1.1m。電撃をまとった光の弾の絵で描く
      const mesh = G.fx.sprite(center, { art: 'orb', s0: 6, color: 0xff50c8, gain: 3.6, cover: 0.75, rot: a, spin: 6 });
      orbs.push({ a, mesh, alive: true });
    }
    G.sound.play('beam', 0.4);
    let t = 0;
    const pl = G.player;
    const h = {
      type: 'custom',
      update: (dt) => {
        t += dt;
        const descend = Math.min(1, t / 0.7);
        const r = 4 + Math.max(0, t - 0.7) * 17 + descend * 4;
        const y = center.y + (2.2 - center.y) * (1 - Math.pow(1 - descend, 2));
        let any = false;
        for (const o of orbs) {
          if (!o.alive) continue;
          any = true;
          o.mesh.position.set(center.x + Math.sin(o.a) * r, y, center.z + Math.cos(o.a) * r);
          if (o.mesh.position.distanceTo(pl.center) < pl.radius + 1.1) {
            pl.damage(12, o.mesh.position);
            o.alive = false; o.mesh.remove();
            G.fx.explosion(o.mesh.position, 0.15, 'plasma', 0xff50c8);
          }
        }
        if (!any || r > 120) { h.dispose(); return false; }
      },
      dispose: () => { for (const o of orbs) if (o.alive) { o.mesh.remove(); o.alive = false; } },
    };
    G.combat.hazards.push(h);
  }

  chooseAttack() {
    const opts = [['summon', this.minions.length < 4 ? 3 : 0.5], ['rings', 3]];
    if (!this.turretPart.broken) opts.push(['beams', 3]);
    if (this.phase >= 2 || this.podsAlive === 0) opts.push(['rain', 2.5]);
    let sum = opts.reduce((a, o) => a + o[1], 0);
    let r = Math.random() * sum;
    let choice = opts[0][0];
    for (const o of opts) { r -= o[1]; if (r <= 0) { choice = o[0]; break; } }
    if (choice === this.lastAtk && Math.random() < 0.6) {
      const others = opts.filter((o) => o[0] !== choice && o[1] > 0.5);
      if (others.length) choice = others[Math.floor(Math.random() * others.length)][0];
    }
    this.lastAtk = choice;
    this.setState(choice);
  }
  endAttack() {
    this.atkCd = rand(1.4, 2.4) * (this.phase >= 2 ? 0.7 : 1);
    this.setState('idle');
  }

  dyingPose(dt) {
    this.alt = damp(this.alt, 2 * this.S, 0.6, dt);
    this.root.position.y = this.alt;
    this.disc.rotation.z = damp(this.disc.rotation.z, 0.5, 0.6, dt);
  }
  remove() {
    for (const p of this.pods) this.G.scene.remove(p.link);
    super.remove();
  }
}
