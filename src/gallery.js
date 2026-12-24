import * as THREE from 'three';
import { angleDiff, clamp, damp, TAU } from './util.js';
import { Player } from './player.js';
import { pickVariants } from './models.js';
import { BOSS_SCALE } from './boss.js';

// 図鑑: 自機とボスのモデルを、回したり近づけたりして眺めるだけの画面。元になったコンセプト画と三面図も見られる。
// 戦闘とは別の場面（scene）とカメラを持ち、機体はゲームと同じクラスで組み立てるので、
// モデルや関節や大きさを直せば、そのままここにも出る。

const PLAYER_INFO = {
  id: 'player',
  name: '自機',
  title: '巨機討伐用の人型機',
  color: '#80e0ff',
  blurb: '右手にライフル、左腕にブレード。腰の左右の推進器で飛び回り、推進器の上からミサイルを放つ。倒れた巨機の弱点に取りつき、ブレードを突き刺して止めを刺す。',
};
const VIEWS = [['前', 0], ['左', Math.PI / 2], ['後ろ', Math.PI], ['右', -Math.PI / 2]];
const FOV = 32;
const FOV_BOTH = 12;           // 並べるときは遠くから望遠で写し、遠近のない三面図に近づける
const TURN = 0.3;              // 自動で回る速さ（毎秒ラジアン）
const TILT = [-0.75, 1.4];     // 見下ろす・見上げる角度の範囲。下からのぞくと床は消える
const ZOOM = [0.22, 1.5];      // 1 で全身がちょうど収まる
// 見るものの種類。絵は art/<id>-<種類>.webp（tools/concept_art.py が書き出す）
const MODES = [['both', '三面図とモデル'], ['model', 'モデル'], ['sheet', '三面図'], ['concept', 'コンセプト画']];
const NO_CONCEPT = ['player'];           // 1枚絵のない機体
// 三面図の中の、それぞれの向きの絵がある範囲 [左, 上, 右, 下]（元の絵の画素）。
// m は 1 画素の長さ（m）。モデルは三面図の画素を写して作ってあるので、これで縮尺がそろう（blender/<名前>.py の KPX）
const SHEETS = {
  player: { w: 2048, m: 0.0059, side: '左', '前': [26, 29, 773, 1096], '左': [840, 28, 1257, 1089], '後ろ': [1283, 29, 2018, 1089] },
  borg: { w: 3072, m: 0.0196 * BOSS_SCALE, side: '左', '前': [0, 126, 744, 1039], '左': [791, 126, 2272, 1039], '後ろ': [2305, 125, 3044, 1039] },
  vesper: { w: 2560, m: 0.0138 * BOSS_SCALE, side: '右', '前': [44, 21, 819, 1384], '右': [981, 9, 1473, 1382], '後ろ': [1740, 21, 2499, 1381] },
  maestro: { w: 2560, m: 0.0205 * BOSS_SCALE, side: '左', '前': [14, 49, 930, 1352], '左': [980, 48, 1559, 1354], '後ろ': [1625, 51, 2537, 1354] },
  dredge: { w: 3072, m: 0.02312 * BOSS_SCALE, side: '左', '前': [27, 29, 1270, 1065], '左': [1310, 29, 1889, 1065], '後ろ': [1948, 31, 3057, 1065] },
  raptor: { w: 3840, m: 0.02 * BOSS_SCALE, side: '左', '前': [17, 43, 1531, 1197], '左': [1584, 42, 2418, 1198], '後ろ': [2324, 45, 3823, 1196] },
};
const ART_ZOOM = [1, 6];
const FLOAT_GAP = 3;           // 浮いている機体と床のすき間（m）

// ボスの動き（think）を戦闘なしで動かすための代役。音や煙などは何もしない
function idleGame(scene) {
  const nothing = new Proxy({}, { get: () => () => new THREE.Mesh() });
  const far = new THREE.Vector3(0, 0, 1000);   // 相手は正面の遠く。砲塔も体も前を向く
  return {
    scene, state: 'gallery', time: 0, realTime: 0, stats: {},
    fx: nothing, sound: nothing, combat: nothing, ui: nothing,
    player: { pos: far, center: far, vel: new THREE.Vector3() },
    addShake() {}, hitstop() {},
  };
}

export class Gallery {
  constructor(G, bosses) {
    this.G = G;
    this.entries = [{ info: PLAYER_INFO }, ...Object.values(bosses)];
    this.models = new Map();   // id -> 組み立てた機体（一度作ったら使い回す）
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(FOV, 1, 0.1, 1000);
    this.idle = idleGame(this.scene);
    this.isOpen = false;
    this.auto = true;
    this.mode = 'both';                  // いま出ている種類
    this.wantMode = 'both';              // 選んだ種類。その機体に絵がなければ mode だけが変わる
    this.infoOn = { model: true };       // 絵は広く見せたいので、説明は閉じておく
    this.art = { zoom: 1, x: 0, y: 0, w: 1, h: 1, focus: null };   // focus: モデルと大きさをそろえて出している向き
    this.goal = { yaw: 0.6, tilt: 0.12, zoom: 1, at: new THREE.Vector3() };
    this.cur = { yaw: 0.6, tilt: 0.12, zoom: 1, at: new THREE.Vector3() };
    addEventListener('resize', () => { if (this.isOpen) this.layout(); });
    addEventListener('keydown', (e) => { if (this.isOpen && e.code === 'Escape') this.close(); });
  }

  // ---- 場面 ----
  buildStage() {
    const s = this.scene;
    // 背景。機体の明るい所も暗い所も見分けられる、中くらいの明るさの灰青
    const gradient = (top, mid, low) => new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false, depthTest: false,
      uniforms: { top: { value: new THREE.Color(top) }, mid: { value: new THREE.Color(mid) }, low: { value: new THREE.Color(low) } },
      vertexShader: 'varying vec3 vDir; void main(){ vDir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: `uniform vec3 top, mid, low; varying vec3 vDir;
        void main(){ float h = normalize(vDir).y; gl_FragColor = vec4(h > 0.0 ? mix(mid, top, smoothstep(0.0, 0.8, h)) : mix(mid, low, smoothstep(0.0, 0.6, -h)), 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }));
    this.back = gradient(0x2c3440, 0x6d7884, 0x3a424c);
    this.back.renderOrder = -10;
    this.back.frustumCulled = false;
    s.add(this.back);

    // 映り込み用の明るい空
    const env = new THREE.Scene();
    env.add(gradient(0xe8eef6, 0x8d959e, 0x4c4a48));
    const pmrem = new THREE.PMREMGenerator(this.G.renderer);
    s.environment = pmrem.fromScene(env, 0.02, 0.1, 10).texture;
    s.environmentIntensity = 0.8;
    pmrem.dispose();

    s.add(new THREE.HemisphereLight(0xdfe8f4, 0x6a6058, 0.9));
    this.key = new THREE.DirectionalLight(0xfff2e0, 2.4);
    this.key.castShadow = true;
    this.key.shadow.mapSize.set(2048, 2048);
    this.key.shadow.bias = -0.0008;
    const rim = new THREE.DirectionalLight(0xbcd4ff, 1.1);
    rim.position.set(-0.6, 0.5, -0.8);
    s.add(this.key, this.key.target, rim);

    // 床: 5m ごとの線と、機体を囲む円。遠くは背景に溶ける
    this.floorU = { size: { value: 10 } };
    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, uniforms: this.floorU,
      vertexShader: 'varying vec2 vP; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vP = w.xz; gl_Position = projectionMatrix * viewMatrix * w; }',
      fragmentShader: `uniform float size; varying vec2 vP;
        float line(float d, float w){ float f = fwidth(d); return (1.0 - smoothstep(w, w + f * 1.5, abs(d))) * min(1.0, w * 3.0 / f); }
        void main(){
          float r = length(vP);
          vec2 g = abs(fract(vP / 5.0 - 0.5) - 0.5) * 5.0;
          float l = max(line(g.x, 0.03), line(g.y, 0.03)) * 0.4;
          l = max(l, line(r - size, size * 0.006));
          float fade = 1.0 - smoothstep(size * 0.9, size * 3.2, r);
          gl_FragColor = vec4(mix(vec3(0.10, 0.12, 0.14), vec3(0.55, 0.72, 0.80), l), fade * mix(0.75, 1.0, l));
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }));
    this.floor.renderOrder = -2;
    this.shade = new THREE.Mesh(this.floor.geometry, new THREE.ShadowMaterial({ opacity: 0.45, depthWrite: false }));
    this.shade.renderOrder = -1;
    this.shade.receiveShadow = true;
    s.add(this.floor, this.shade);
  }

  // ---- 機体 ----
  build(entry) {
    const holder = new THREE.Group();
    const g = { ...this.idle, scene: holder };
    let think = null;
    if (!entry.cls) {
      const p = new Player(g);     // 組み立てたままの立ち姿（三面図と同じ）
      for (const f of [...p.legs.map((l) => l.flame), ...p.backFlames]) f.visible = false;
      p.root.position.set(0, 0, 0);
    } else {
      const b = new entry.cls(g);
      pickVariants(b.root);
      b.yaw = b.root.rotation.y = 0;
      b.setState('gallery');       // どの攻撃でもない状態。立ち姿のまま、輪やドリルだけが動く
      if ('pose' in b) b.pose = 'idle';
      const flames = [...(b.flames ?? []), ...(b.engines ?? []).map((e) => e.flame)];
      // 戦闘用の飾り（シールド、防壁ビット、噴射の炎、明かり）は、機体が見やすいように隠す
      if (b.shieldMesh) b.shieldMesh.visible = false;
      if (b.shield) b.shield.enabled = false;
      const lights = [];
      b.root.traverse((o) => { if (o.isLight) lights.push(o); });
      for (const l of lights) l.removeFromParent();
      think = (dt) => {
        g.time += dt;
        b.think(dt);
        b.root.position.x = b.root.position.z = 0;
        for (const p of b.pods ?? []) if (p.link) p.pg.visible = false;
        for (const f of flames) f.visible = false;
      };
      for (let i = 0; i < 120; i++) think(1 / 30);   // 立ち姿に落ち着くまで進めておく
    }
    // 大きさ。光や炎を除いた、塗ってある部品だけで測る
    holder.updateMatrixWorld(true);
    const box = new THREE.Box3();
    let reach = 0;
    const seen = (o) => { for (let q = o; q; q = q.parent) if (!q.visible) return false; return true; };
    const v = new THREE.Vector3();
    holder.traverse((o) => {
      if (!o.isMesh || !o.material.isMeshStandardMaterial || !seen(o)) return;
      const p = o.geometry.attributes.position;
      for (let i = 0; i < p.count; i++) {
        v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
        box.expandByPoint(v);
        reach = Math.max(reach, Math.hypot(v.x, v.z));
      }
    });
    const floats = box.min.y > 1;
    const lift = (floats ? FLOAT_GAP : 0) - box.min.y;
    holder.position.y = lift;
    return { entry, holder, think, reach, height: box.max.y - box.min.y, bottom: box.min.y + lift, top: box.max.y + lift };
  }

  show(id) {
    const entry = this.entries.find((e) => e.info.id === id);
    if (!this.models.has(id)) this.models.set(id, this.build(entry));
    if (this.model) this.scene.remove(this.model.holder);
    this.entry = entry;
    const m = this.model = this.models.get(id);
    this.scene.add(m.holder);

    const size = Math.max(m.reach * 1.15, m.height * 0.45);
    this.floorU.size.value = size;
    this.floor.scale.setScalar(size * 7);
    this.shade.scale.setScalar(size * 7);
    const far = m.top + m.reach;
    this.key.position.set(0.55, 0.95, 0.8).normalize().multiplyScalar(far * 2);
    this.key.target.position.set(0, m.top / 2, 0);
    const sc = this.key.shadow.camera;
    sc.left = sc.bottom = -far; sc.right = sc.top = far; sc.near = far * 0.2; sc.far = far * 5;
    sc.updateProjectionMatrix();
    this.key.shadow.normalBias = far * 0.004;

    for (const b of this.el.list.children) b.setAttribute('aria-pressed', b.dataset.id === id);
    const i = entry.info;
    this.el.name.textContent = i.name;
    this.el.name.style.color = i.color;
    this.el.title.textContent = i.title;
    this.el.size.textContent = `全高 約${Math.round(m.height)}m`;
    this.el.text.textContent = i.blurb;
    this.el.info.scrollTop = 0;
    this.fit();
    this.cur.zoom = 1;
    this.cur.at.copy(this.goal.at);
    this.setMode(this.wantMode);
  }

  // 全身が入る位置に戻す（向きはそのまま）
  fit() {
    this.goal.zoom = 1;
    this.goal.at.set(0, (this.model.bottom + this.model.top) / 2, 0);
  }

  // ---- 画面 ----
  open(onClose) {
    if (!this.back) this.buildStage();
    this.onClose = onClose;
    this.isOpen = true;
    const G = this.G;
    G.ui.screen(`
      <div class="gallery">
        <div class="gal-stage"><div class="gal-art"><img alt="" draggable="false"><div class="gal-wait"></div></div></div>
        <div class="gal-side"><h2>図鑑</h2><div class="gal-list"></div><button class="btn gal-back">戻る</button></div>
        <div class="gal-tabs"></div>
        <div class="gal-view"></div>
        <div class="gal-bar"></div>
        <div class="gal-info"><div class="gal-name"></div><div class="gal-title"></div><div class="gal-size"></div><div class="gal-size-note for-model">床の線は 5m おき</div><p></p>
          <div class="gal-help for-model"><span class="pc">ドラッグで回す / ホイールで拡大 / 右ドラッグで位置をずらす</span><span class="sp">なぞって回す / 2本指で拡大と移動</span></div>
          <div class="gal-help for-art-only"><span class="pc">ホイールで拡大 / ドラッグで位置をずらす</span><span class="sp">2本指で拡大 / なぞって位置をずらす</span></div></div>
      </div>`);
    const $ = (q) => G.ui.el.screen.querySelector(q);
    this.el = {
      root: $('.gallery'), stage: $('.gal-stage'), list: $('.gal-list'), view: $('.gal-view'), bar: $('.gal-bar'),
      tabs: $('.gal-tabs'), art: $('.gal-art'), img: $('.gal-art img'), wait: $('.gal-wait'),
      info: $('.gal-info'), name: $('.gal-name'), title: $('.gal-title'), size: $('.gal-size'), text: $('.gal-info p'),
    };
    const button = (parent, text, fn) => {
      const b = document.createElement('button');
      b.className = 'gal-btn';
      b.textContent = text;
      b.addEventListener('click', fn);
      parent.appendChild(b);
      return b;
    };
    for (const { info } of this.entries) {
      const b = button(this.el.list, info.name, () => { G.sound.play('ui'); this.show(info.id); });
      b.dataset.id = info.id;
      b.style.setProperty('--c', info.color);
    }
    for (const [mode, label] of MODES) button(this.el.tabs, label, () => { G.sound.play('ui'); this.wantMode = mode; this.setMode(mode); }).dataset.mode = mode;
    this.el.caption = document.createElement('div');
    this.el.caption.className = 'gal-caption for-art';
    this.el.bar.appendChild(this.el.caption);
    for (const [label, yaw] of VIEWS) button(this.el.bar, label, () => { this.setAuto(false); this.turnTo(yaw); this.focusSheet(label); }).classList.add('for-model');
    button(this.el.bar, '全身', () => { this.goal.tilt = 0.12; this.nextFocus = null; this.fit(); if (this.mode === 'both') this.fitArt(); }).classList.add('for-model');
    button(this.el.bar, '絵の全体', () => this.fitArt()).classList.add('for-art-only');
    this.el.auto = button(this.el.bar, '自動回転', () => this.setAuto(!this.auto));
    this.el.auto.classList.add('for-model');
    this.el.infoBtn = button(this.el.bar, '説明', () => this.setInfo(!this.infoOn[this.mode]));
    this.el.img.addEventListener('load', () => {
      Object.assign(this.art, { w: this.el.img.naturalWidth, h: this.el.img.naturalHeight });
      this.el.wait.textContent = '';
      this.el.img.classList.add('ready');
      this.fitArt();
      const label = this.nextFocus;
      this.nextFocus = null;
      if (label) { this.turnTo(VIEWS.find(([l]) => l === label)[1]); this.focusSheet(label); }
    });
    this.el.img.addEventListener('error', () => { this.el.wait.textContent = '絵を読み込めませんでした'; });
    $('.gal-back').addEventListener('click', () => { G.sound.play('ui'); this.close(); });
    this.bindPointer(this.el.stage);
    this.setAuto(true);

    G.renderer.toneMappingExposure = 1;
    if (G.bloom) G.bloom.threshold = 1.8;
    this.show(this.model?.entry.info.id ?? PLAYER_INFO.id);
  }

  close() {
    this.isOpen = false;
    const { renderer, bloom, world } = this.G;
    renderer.toneMappingExposure = world.theme.exposure;
    if (bloom) bloom.threshold = world.theme.bloom ?? 1.6;
    this.onClose();
  }

  setAuto(on) { this.auto = on; this.el.auto.setAttribute('aria-pressed', on); }
  setInfo(on) {
    this.infoOn[this.mode] = on;
    this.el.infoBtn.setAttribute('aria-pressed', on);
    this.el.root.classList.toggle('noinfo', !on);
    this.layout();
  }

  // ---- コンセプト画と三面図 ----
  get showsModel() { return this.mode === 'model' || this.mode === 'both'; }
  get showsArt() { return this.mode !== 'model'; }
  setMode(mode) {
    const id = this.entry.info.id, { img, wait, tabs, root, caption } = this.el;
    if (mode === 'concept' && NO_CONCEPT.includes(id)) mode = 'sheet';
    this.mode = mode;
    for (const b of tabs.children) {
      b.setAttribute('aria-pressed', b.dataset.mode === mode);
      b.hidden = b.dataset.mode === 'concept' && NO_CONCEPT.includes(id);
    }
    root.classList.toggle('with-art', this.showsArt);
    root.classList.toggle('with-model', this.showsModel);
    // 向きをそろえて見ていたら、機体を替えてもその向きのまま（横は、三面図にある側にする）。絵が読めてから合わせる
    const label = this.art.focus ?? this.nextFocus, sheet = SHEETS[id];
    this.nextFocus = label && mode === 'both' ? (sheet[label] ? label : sheet.side) : null;
    this.art.focus = null;
    img.classList.remove('ready');
    if (this.showsArt) {
      const file = mode === 'concept' ? 'concept' : 'sheet';
      wait.textContent = '読み込み中…';
      img.alt = `${this.entry.info.name}の${file === 'sheet' ? '三面図' : 'コンセプト画'}`;
      caption.textContent = mode === 'sheet' ? `左から 正面・${SHEETS[id].side}側面・背面` : '';
      img.src = `art/${id}-${file}.webp`;
    } else img.removeAttribute('src');
    this.setInfo(!!this.infoOn[this.mode]);
  }
  fitArt() { Object.assign(this.art, { zoom: 1, x: 0, y: 0, focus: null }); this.placeArt(); }
  // 三面図のその向きの絵を、モデルと同じ縮尺・同じ足元の高さで出す。その向きの絵がなければ全体を出す
  focusSheet(label) {
    if (this.mode !== 'both') return;
    if (!this.el.img.classList.contains('ready')) { this.nextFocus = label in SHEETS[this.entry.info.id] ? label : null; return; }
    this.fit();
    this.fitArt();
    const sheet = SHEETS[this.entry.info.id], box = sheet[label], a = this.art, m = this.model;
    if (!box) return;
    const px = innerHeight / (2 * Math.tan(this.fov * Math.PI / 360) * this.dist);   // 画面で 1m が何画素か
    const k = px * sheet.m * sheet.w / a.w;                                          // 絵の 1 画素を何画素で出すか
    const f = a.w / sheet.w;
    a.zoom = k / this.artFit();
    a.x = (a.w / 2 - (box[0] + box[2]) / 2 * f) * k;
    a.y = (m.top - m.bottom) / 2 * px - (box[3] * f - a.h / 2) * k;
    a.focus = label;
    this.placeArt();
  }
  // 絵とモデルを出す範囲。並べるときは空いた所を半分ずつ使う（縦長なら上下、横長なら左右）
  panes() {
    const v = this.el.view.getBoundingClientRect(), { left, top, width, height } = v, gap = 8;
    if (this.mode !== 'both') return { art: v, model: v };
    if (width > height) {
      const w = (width - gap) / 2;
      return { art: { left, top, width: w, height }, model: { left: left + w + gap, top, width: w, height } };
    }
    const h = (height - gap) / 2;
    return { art: { left, top, width, height: h }, model: { left, top: top + h + gap, width, height: h } };
  }
  artFit() { const r = this.panes().art; return Math.min(r.width / this.art.w, r.height / this.art.h); }
  // 範囲の中央に、全体が収まる大きさを 1 倍として置く
  placeArt() {
    const a = this.art, r = this.panes().art, both = this.mode === 'both';
    const k = this.artFit() * a.zoom, w = a.w * k, h = a.h * k;
    a.x = clamp(a.x, -w / 2, w / 2);
    a.y = clamp(a.y, -h / 2, h / 2);
    // 並べるときは枠の中だけに、絵だけのときは画面いっぱいに出す
    Object.assign(this.el.art.style, both
      ? { left: `${r.left}px`, top: `${r.top}px`, width: `${r.width}px`, height: `${r.height}px` }
      : { left: 0, top: 0, width: '100%', height: '100%' });
    const ox = both ? 0 : r.left, oy = both ? 0 : r.top;
    Object.assign(this.el.img.style, {
      width: `${w}px`, height: `${h}px`,
      left: `${ox + r.width / 2 + a.x - w / 2}px`, top: `${oy + r.height / 2 + a.y - h / 2}px`,
    });
  }
  turnTo(yaw) {
    this.goal.yaw = this.cur.yaw + angleDiff(this.cur.yaw, yaw);
    this.goal.tilt = 0.03;
  }

  // 空いた所（panes）に機体が収まるよう、カメラの中心と距離を決める
  layout() {
    const r = this.panes().model, w = innerWidth, h = innerHeight, m = this.model;
    const cam = this.camera;
    cam.fov = this.fov = this.mode === 'both' ? FOV_BOTH : FOV;
    cam.aspect = w / h;
    cam.setViewOffset(w, h, w / 2 - (r.left + r.width / 2), h / 2 - (r.top + r.height / 2), w, h);
    const t = Math.tan(this.fov * Math.PI / 360);
    const forH = (m.height / 2 + m.reach * 0.08) / (t * r.height / h), forW = m.reach / (t * w / h * r.width / w);
    this.dist = Math.max(forH + m.reach * 0.65, forW + m.reach * 0.2) * 1.02;
    if (!this.showsArt) return;
    if (this.art.focus) this.focusSheet(this.art.focus); else this.placeArt();
  }

  // 1本指（左ドラッグ）で回し、2本指（右ドラッグ・Shift）でずらす。つまむかホイールで拡大
  bindPointer(el) {
    const pts = new Map();
    let onArt = false;   // 絵の上で始めた操作か
    const over = (e) => {
      if (this.mode !== 'both') return this.showsArt;
      const r = this.panes().art;
      return e.clientX >= r.left && e.clientX <= r.left + r.width && e.clientY >= r.top && e.clientY <= r.top + r.height;
    };
    const pair = () => { const [a, b] = [...pts.values()]; return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.hypot(a.x - b.x, a.y - b.y) }; };
    el.addEventListener('pointerdown', (e) => {
      if (pts.size >= 2) return;
      if (!pts.size) onArt = over(e);
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY, pan: e.button === 2 || e.shiftKey });
      el.setPointerCapture(e.pointerId);
    });
    el.addEventListener('pointermove', (e) => {
      const p = pts.get(e.pointerId);
      if (!p) return;
      const before = pts.size === 2 ? pair() : null;
      const dx = e.clientX - p.x, dy = e.clientY - p.y;
      p.x = e.clientX; p.y = e.clientY;
      if (before) {
        const now = pair();
        if (now.d > 1) this.zoomBy(onArt, before.d / now.d, now.x, now.y);
        this.pan(onArt, now.x - before.x, now.y - before.y);
      } else if (p.pan || onArt) this.pan(onArt, dx, dy);
      else this.rotate(-dx * 0.008, dy * 0.006);
    });
    const end = (e) => pts.delete(e.pointerId);
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    // 指を払うとブラウザが慣性スクロール中とみなし、次に押したボタンの1回目を無視するので、スクロール扱いにさせない
    el.addEventListener('touchstart', (e) => e.preventDefault(), { passive: false });
    el.addEventListener('wheel', (e) => { e.preventDefault(); this.zoomBy(over(e), Math.exp(clamp(e.deltaY, -120, 120) * 0.0015), e.clientX, e.clientY); }, { passive: false });
  }
  rotate(yaw, tilt) {
    if (this.auto) this.setAuto(false);
    this.goal.yaw += yaw;
    this.goal.tilt = clamp(this.goal.tilt + tilt, ...TILT);
  }
  // k 倍に離れる（1 より小さいと近づく）。絵は、指やカーソルの下の点を動かさずに拡大する
  zoomBy(onArt, k, sx, sy) {
    if (!onArt) { this.goal.zoom = clamp(this.goal.zoom * k, ...ZOOM); return; }
    const a = this.art, r = this.panes().art, z = clamp(a.zoom / k, ...ART_ZOOM), f = z / a.zoom;
    const px = sx - r.left - r.width / 2, py = sy - r.top - r.height / 2;
    a.x = px + (a.x - px) * f;
    a.y = py + (a.y - py) * f;
    a.zoom = z;
    a.focus = null;
    this.placeArt();
  }
  // 画面で動かした分だけ、見ている点をずらす（機体の外までは行かない）
  pan(onArt, dx, dy) {
    if (onArt) { this.art.x += dx; this.art.y += dy; this.art.focus = null; this.placeArt(); return; }
    const m = this.model, at = this.goal.at;
    const k = 2 * Math.tan(this.fov * Math.PI / 360) * this.dist * this.goal.zoom / innerHeight;
    at.x -= Math.cos(this.cur.yaw) * dx * k;
    at.z += Math.sin(this.cur.yaw) * dx * k;
    at.y = clamp(at.y + dy * k, m.bottom, m.top);
    const r = Math.hypot(at.x, at.z);
    if (r > m.reach) { at.x *= m.reach / r; at.z *= m.reach / r; }
  }

  update(dt) {
    if (!this.showsModel) return;
    const m = this.model, c = this.cur, g = this.goal, down = (k) => this.G.input.isDown(k);
    m.think?.(dt);
    const kx = down('ArrowRight') - down('ArrowLeft'), ky = down('ArrowUp') - down('ArrowDown');
    if (kx || ky) this.rotate(kx * dt * 1.8, ky * dt * 1.2);
    if (this.auto) g.yaw += dt * TURN;
    // 回し続けても数が大きくなりすぎないように、一周ごとに戻す
    if (Math.abs(g.yaw) > TAU) { const n = Math.trunc(g.yaw / TAU) * TAU; g.yaw -= n; c.yaw -= n; }
    c.yaw = damp(c.yaw, g.yaw, 12, dt);
    c.tilt = damp(c.tilt, g.tilt, 12, dt);
    c.zoom = damp(c.zoom, g.zoom, 12, dt);
    c.at.lerp(g.at, 1 - Math.exp(-12 * dt));
    const d = this.dist * c.zoom, cam = this.camera;
    cam.position.set(
      c.at.x + Math.sin(c.yaw) * Math.cos(c.tilt) * d,
      c.at.y + Math.sin(c.tilt) * d,
      c.at.z + Math.cos(c.yaw) * Math.cos(c.tilt) * d,
    );
    cam.lookAt(c.at);
    cam.near = d * 0.02;
    cam.far = d * 12;
    cam.updateProjectionMatrix();
    this.back.position.copy(cam.position);
    this.back.scale.setScalar(d);
  }
}
