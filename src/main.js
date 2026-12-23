import * as THREE from 'three';
import { Input } from './input.js';
import { Sound } from './audio.js';
import { World } from './world.js';
import { FX } from './fx.js';
import { Combat } from './combat.js';
import { Player, CameraRig, P } from './player.js';
import { UI } from './ui.js';
import { Borg, BORG_INFO } from './bosses/borg.js';
import { Vesper, VESPER_INFO } from './bosses/vesper.js';
import { Maestro, MAESTRO_INFO } from './bosses/maestro.js';
import { Dredge, DREDGE_INFO } from './bosses/dredge.js';
import { Raptor, RAPTOR_INFO } from './bosses/raptor.js';
import { loadModels, pickVariants } from './models.js';
import { Lock } from './lock.js';
import { Gallery } from './gallery.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const BOSSES = {
  borg: { cls: Borg, info: BORG_INFO },
  vesper: { cls: Vesper, info: VESPER_INFO },
  maestro: { cls: Maestro, info: MAESTRO_INFO },
  dredge: { cls: Dredge, info: DREDGE_INFO },
};
const GALLERY_ONLY = { raptor: { cls: Raptor, info: RAPTOR_INFO } };   // 図鑑にだけ出す機体（戦闘は準備中）
const MAX_DT = 0.05; // 重い瞬間に 1 フレームで進みすぎないための上限

// ---- 描画の準備 ----
const container = document.getElementById('game');
const LOW = /[?&]lowgfx/.test(location.search);
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: /[?&]test/.test(location.search) });
const TOUCH = matchMedia('(pointer: coarse)').matches;
renderer.setPixelRatio(Math.min(devicePixelRatio, TOUCH ? 1.5 : 2));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = !LOW;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.outputColorSpace = THREE.SRGBColorSpace;
container.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, 0.1, 2000);
// 光の滲み（ブルーム）。明るさが閾値を超えた所だけがにじむ。?lowgfx で切る
let composer = null, bloom = null, renderPass = null;
if (!LOW) {
  composer = new EffectComposer(renderer);
  renderPass = new RenderPass(scene, camera);
  composer.addPass(renderPass);
  bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth / 2, innerHeight / 2), 0.55, 0.45, 1.6);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
}
addEventListener('resize', () => {
  renderer.setSize(innerWidth, innerHeight);
  composer?.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
});

// ---- ゲーム全体の状態 ----
const G = {
  scene, camera, renderer,
  state: 'menu', // menu | gallery | battle | paused | victory | defeat
  time: 0, realTime: 0, timeScale: 1, hitstopT: 0,
  boss: null, bossId: 'borg',
  aim: { point: new THREE.Vector3(), target: null },
  latchable: null,
  stats: null,
};
G.input = new Input(renderer.domElement);
G.sound = new Sound();
G.world = new World(scene, renderer);
G.fx = new FX(scene);
G.combat = new Combat(G);
G.ui = new UI(document.getElementById('ui'));
G.bloom = bloom;
G.ui.screen('<div class="loading">機体を組み立て中…</div>');
await loadModels('./models/');
G.player = new Player(G);
G.cam = new CameraRig(camera);
G.lock = new Lock(G);
G.gallery = new Gallery(G, { ...BOSSES, ...GALLERY_ONLY });

G.addShake = (amount) => { G.cam.shake = Math.min(1, G.cam.shake + amount); };
G.hitstop = (t) => { G.hitstopT = Math.max(G.hitstopT, t); };

function newStats() {
  return { time: 0, partsBroken: 0, damageTaken: 0, damageDealt: 0, latches: 0, drones: 0, dashes: 0 };
}
G.stats = newStats();

// 自機の弾が何かに当たった
G.onPlayerHit = (target, dmg, point, vel, kind) => {
  const dir = vel.clone().normalize();
  const eff = target.hit(dmg, point, dir, kind);
  if (target.name === 'shield') return;
  if (kind === 'missile') { G.fx.explosion(point, 0.45); G.sound.play('explode', 0.25); }
  if (eff >= dmg * 0.6) {
    G.fx.sparks(point, 0xffd080, 4, 16, 0.5);
    G.sound.play('hit');
    G.ui.hitmarker(false);
  } else if (eff > 0) {
    G.fx.sparks(point, 0xb0b0b0, 2, 8, 0.3);
    G.sound.play('armor');
    G.ui.hitmarker(true);
  }
};
// とどめ: 左腕のブレードを突き刺す
G.onPile = (anchor) => {
  const b = G.boss;
  if (!b || b.dead) return;
  const c = b.core.colliders[0].wp;
  b.damagePart(b.core, P.PILE_DMG, c, null, 'pile');
  G.fx.explosion(c.clone().lerp(G.player.center, 0.4), 0.9);
  G.fx.sparks(c, 0xffffff, 14, 24, 0.7);
  G.sound.play('pile');
  G.hitstop(0.07);
  G.addShake(0.4);
};

G.onBossDefeated = () => {
  G.state = 'victory';
  G.timeScale = 0.3;
  G.sound.stopMusic();
  G.ui.toast('討伐完了', 3);
  setTimeout(() => { G.timeScale = 1; }, 1500);
  setTimeout(() => showResult(true), 5500);
};
G.onPlayerDead = () => {
  G.state = 'defeat';
  G.sound.stopMusic();
  G.sound.play('lose');
  G.ui.toast('機体大破', 2.5);
  setTimeout(() => showResult(false), 2800);
};

// ---- 画面の切り替え ----
function loadBest() {
  try { return JSON.parse(localStorage.getItem('gigant-break-best') || '{}'); } catch { return {}; }
}
function saveBest(b) { try { localStorage.setItem('gigant-break-best', JSON.stringify(b)); } catch { /* 保存できない環境 */ } }

function spawnBoss(id) {
  if (G.boss) G.boss.remove();
  G.combat.clear();
  G.fx.clear();
  G.bossId = id;
  const B = BOSSES[id];
  G.world.setTheme(B.info.theme);
  if (G.bloom) G.bloom.threshold = G.world.theme.bloom ?? 1.6;
  G.boss = new B.cls(G);
  pickVariants(G.boss.root);
}

function showTitle() {
  G.state = 'menu';
  G.ui.showHud(false);
  G.player.root.visible = false;
  G.menuView = 'title';
  if (!G.boss) spawnBoss(G.bossId);
  const enter = (next) => () => { G.sound.init(); G.sound.play('ui'); G.sound.startMusic('title'); next(); };
  G.ui.title(enter(showSelect), enter(showGallery));
}
function showGallery() {
  G.state = 'gallery';
  G.gallery.open(showTitle);
}
function showSelect() {
  G.state = 'menu';
  G.menuView = 'select';
  G.ui.showHud(false);
  G.player.root.visible = false;
  G.ui.select(Object.values(BOSSES).map((b) => b.info), loadBest(),
    (id) => { if (id !== G.bossId) spawnBoss(id); },
    (id) => startBattle(id),
    () => showTitle());
}
function startBattle(id) {
  G.sound.init();
  G.sound.play('ui');
  spawnBoss(id);
  G.player.reset();
  G.lock.reset(G.boss, BOSSES[id].info);
  G.lock.update();
  G.cam.snap(G.player, G.lock.point);
  G.stats = newStats();
  G.time = 0;
  G.timeScale = 1;
  G.state = 'battle';
  G.ui.screen('');
  G.ui.showHud(true);
  G.ui.setupBoss(G.boss, BOSSES[id].info);
  G.ui.briefing(BOSSES[id].info);
  setTimeout(() => { if (G.state === 'battle' && G.ui.el.screen.querySelector('.brief')) G.ui.screen(''); }, 3200);
  G.sound.startMusic(BOSSES[id].info.music);
}
function showResult(win) {
  if (G.state !== 'victory' && G.state !== 'defeat') return;
  const info = BOSSES[G.bossId].info;
  const s = G.stats;
  const score = s.time + s.damageTaken * 0.6;
  const rank = score < 150 ? 'S' : score < 240 ? 'A' : score < 360 ? 'B' : 'C';
  let isBest = false;
  if (win) {
    G.sound.play('win');
    const best = loadBest();
    if (!best[G.bossId] || s.time < best[G.bossId].time) { best[G.bossId] = { time: s.time, rank }; saveBest(best); isBest = true; }
  }
  G.state = 'menu';
  G.ui.showHud(false);
  G.ui.result(win, info, s, rank, isBest, () => startBattle(G.bossId), () => { spawnBoss(G.bossId); G.sound.startMusic('title'); showSelect(); });
}
function pause() {
  if (G.state !== 'battle') return;
  G.state = 'paused';
  G.ui.pause(resume, () => {
    G.sound.stopMusic();
    G.state = 'menu';
    spawnBoss(G.bossId);
    G.sound.startMusic('title');
    showSelect();
  });
}
function resume() {
  G.ui.screen('');
  G.state = 'battle';
}
G.ui.onPause = () => { if (G.state === 'battle') pause(); };
G.ui.onBoost = () => G.input.press('boost');
G.ui.onPickPart = (part) => { if (G.state === 'battle') G.lock.pick(part); };
G.input.onStick = (st) => G.ui.stick(st);
addEventListener('keydown', (e) => {
  if (e.code === 'KeyP' || e.code === 'Escape') { if (G.state === 'battle') pause(); else if (G.state === 'paused') resume(); }
  if (e.code === 'Tab' && G.state === 'battle') G.lock.cycle();
  if (e.code === 'KeyM') G.sound.setMuted(!G.sound.muted);
});
// ---- 画面のタップで部位を選ぶ: 指の近くにある部位（画面上の距離）を選ぶ ----
const _v = new THREE.Vector3();
function handleTaps() {
  const taps = G.input.takeTaps();
  if (G.state !== 'battle' || !G.boss) return;
  for (const tap of taps) {
    let best = null, bestD = Math.max(70, Math.min(innerWidth, innerHeight) * 0.12);
    for (const p of G.lock.candidates()) {
      for (const c of p.colliders) {
        _v.copy(c.wp).project(camera);
        if (_v.z > 1) continue;
        const sx = (_v.x * 0.5 + 0.5) * innerWidth, sy = (-_v.y * 0.5 + 0.5) * innerHeight;
        // 大きい部位は当たり判定の大きさのぶん選びやすく
        const d = Math.hypot(sx - tap.x, sy - tap.y) - Math.min(60, c.r * 6);
        if (d < bestD) { bestD = d; best = p; }
      }
    }
    if (best) G.lock.pick(best);
  }
}

// 照準はロック先
function updateAim() {
  G.aim.point.copy(G.lock.point);
  G.aim.display = G.lock.target ? { target: G.lock.target } : null;
}

// ---- メインループ ----
let last = performance.now();
let menuAng = 0;
function frame(now) {
  requestAnimationFrame(frame);
  const rdt = Math.min(MAX_DT, (now - last) / 1000);
  last = now;
  G.realTime += rdt;
  let dt = rdt * G.timeScale;
  if (G.hitstopT > 0) { G.hitstopT -= rdt; dt = 0; } // ヒットストップ
  if (G.state === 'paused') dt = 0;
  step(dt, rdt);
  const view = G.state === 'gallery' ? G.gallery : G;
  if (view === G.gallery && !view.showsModel) { /* 絵が画面を覆っているので、3D は描かない */ } else if (composer) {
    renderPass.scene = view.scene;
    renderPass.camera = view.camera;
    composer.render(rdt);
  } else renderer.render(view.scene, view.camera);
  G.input.endFrame(rdt);
}

function step(dt, rdt) {
  if (G.state === 'gallery') { G.gallery.update(rdt); return; }
  const inBattle = G.state === 'battle' || G.state === 'victory' || G.state === 'defeat';
  G.time += dt;
  if (inBattle) {
    if (G.state === 'battle') G.stats.time += dt;
    handleTaps();
    G.lock.update(dt);
    if (G.state !== 'paused') G.cam.update(rdt, G.input, G.player, G);
    G.player.update(dt, G.input, G.cam);
    G.boss?.update(dt);
    G.combat.update(dt);
    updateAim();
    // 取りつけるか
    G.latchable = null;
    if (G.state === 'battle' && !G.player.latched && G.boss && !G.player.dead) {
      const a = G.boss.canLatch(G.player);
      if (a) {
        G.latchable = a;
        // 弱点をロックしていれば、近づくだけで取りつく
        if (G.lock.target === G.boss.core) { G.player.latchTo(a); G.boss.onLatched?.(); }
      }
    }
    G.ui.update(rdt, G);
    G.ui.el.aimLabel.style.visibility = G.state === 'battle' ? 'visible' : 'hidden';
  } else if (G.state === 'menu') {
    // メニューの背景: ボスの周りをゆっくり回る
    menuAng += rdt * 0.15;
    const b = G.boss;
    if (b) {
      b.update(dt);
      // タイトルではボスを画面の右に、選択画面では上に置く
      const c = b.root.position;
      const air = b.def.name === 'マエストロ';
      const S = b.S;
      const r = ((air ? 66 : 58) + (G.menuView === 'title' ? 0 : 14)) * S;
      camera.position.set(c.x + Math.sin(menuAng) * r, (air ? 8 : 7) * S, c.z + Math.cos(menuAng) * r);
      const fx = -Math.sin(menuAng), fz = -Math.cos(menuAng);
      const side = (G.menuView === 'title' ? 16 : 0) * S;
      const ty = (air ? 19 : 11 * S) + (G.menuView === 'title' ? 0 : -15 * S);
      camera.lookAt(c.x + fz * side, ty, c.z - fx * side);
      camera.fov = 50;
      camera.updateProjectionMatrix();
    }
    G.combat.update(dt);
  }
  G.fx.update(dt);
  G.world.update(rdt, G.realTime, G.state === 'menu' && G.boss ? G.boss.root.position : G.player.pos);
}

// テスト用: ?test&boss=vesper で即戦闘
const qs = new URLSearchParams(location.search);
window.__G = G;
window.__start = startBattle;
if (qs.has('boss')) {
  spawnBoss(qs.get('boss'));
  startBattle(qs.get('boss'));
} else showTitle();
requestAnimationFrame(frame);
