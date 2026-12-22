import * as THREE from 'three';
import { Hittable } from './combat.js';
import { group, rand, pick, hdist, yawTo, approachAngle } from './util.js';
import { P } from './player.js';

// ボスの大きさ。モデル（blender/ で作った寸法）に掛ける倍率。
// ボスの体に付くもの（部品・当たり判定）は自動で大きくなる。間合い・予告の円・移動の速さなど、
// 世界の座標で書く値は、各ボスの中で this.S を掛けて合わせる。
export const BOSS_SCALE = 2.625;

// ボスの部位。メッシュの材質は部位ごとに複製し、被弾で光らせたり、壊れたら黒くしたりする。
export class Part extends Hittable {
  constructor(boss, o) {
    super(o);
    this.boss = boss;
    this.meshes = [];
    for (const m of o.meshes ?? []) m.traverse((x) => { if (x.isMesh && x.material?.isMeshStandardMaterial) this.meshes.push(x); });
    for (const m of this.meshes) { m.material = m.material.clone(); m.userData.baseEmissive = m.material.emissive.clone(); }
    this.breakable = o.breakable ?? true;
    this.isCore = !!o.isCore;
    this.broken = false;
    this.flash = 0;
    this.staggerMul = o.staggerMul ?? 0;
    this.breakStagger = o.breakStagger ?? 0;
    this.coreShare = o.coreShare ?? 0.1;
    this.onBreak = o.onBreak;
    this.listed = o.listed ?? true;
    this.smokeT = 0;
  }
  get active() { return this.enabled && !this.broken && !this.boss.dead; }
  hit(dmg, point, dir, kind) { return this.boss.damagePart(this, dmg, point, dir, kind); }
}

export class Boss {
  constructor(G, def) {
    this.G = G;
    this.def = def;
    this.name = def.name;
    this.radioColor = def.radioColor ?? '#ffb060';
    this.S = BOSS_SCALE;
    this.root = group(G.scene);
    this.root.scale.setScalar(this.S);
    this.height = (def.height ?? 20) * this.S;   // 背の高さ。自機が上へ飛ぶ高さの基準
    this.parts = [];
    this.extra = [];   // シールドなど、部位一覧に出さない標的
    this.minions = [];
    this.maxCoreHp = this.coreHp = def.coreHp ?? 1600;
    this.staggerMax = def.staggerMax ?? 100;
    this.stagger = 0;
    this.downDuration = def.downDuration ?? 8;
    this.down = false;
    this.downT = 0;
    this.downs = 0;
    this.dead = false;
    this.deadT = 0;
    this.phase = 1;
    this.state = 'intro';
    this.stateT = 0;
    this.yaw = 0;
    this.radioCd = {};
    this.lines = def.lines ?? {};
    this._hits = [];
  }

  addPart(o) {
    const p = new Part(this, o);
    if (p.isCore) this.core = p;
    this.parts.push(p);
    return p;
  }
  hittables() { return this._hits; }
  defaultTarget() {
    if (this.down && this.core?.active) return this.core;
    return this.parts.find((p) => p.active && !p.isCore && p.listed) ?? this.core;
  }

  setState(s) { this.state = s; this.stateT = 0; this.stateData = {}; }

  radio(key, force = false) {
    const arr = this.lines[key];
    if (!arr || !arr.length) return;
    const now = this.G.time;
    if (!force && (this.radioCd[key] ?? -99) > now) return;
    if (!force && this.G.ui.radioBusy() && !['down', 'defeat', 'phase2', 'start'].includes(key)) return;
    this.radioCd[key] = now + 8;
    this.G.ui.radio(this.name, pick(arr), this.radioColor);
    this.G.sound.play('radio');
  }

  // 被弾の倍率。正面のガードなど、ボスごとに上書きする
  damageMod(part, point, dir, kind) { return 1; }
  coreArmor() { return this.down ? 1 : 0.12; }

  damagePart(part, dmg, point, dir, kind) {
    if (this.dead) return 0;
    let eff = dmg * part.armor * this.damageMod(part, point, dir, kind);
    if (part.isCore) eff *= this.coreArmor();
    if (eff <= 0) return 0;
    part.flash = 1;
    this.G.stats.damageDealt += eff;
    if (part.isCore) {
      this.coreHp -= eff;
    } else {
      part.hp -= eff;
      this.coreHp -= eff * part.coreShare;
      this.addStagger(eff * part.staggerMul);
      if (part.hp <= 0 && part.breakable) this.breakPart(part);
      else if (part.hp <= 0) part.hp = 0;
    }
    this.onDamaged?.(part, eff, point, dir, kind);
    if (this.coreHp <= 0) this.die();
    return eff;
  }

  breakPart(part) {
    if (part.broken) return;
    const G = this.G;
    part.broken = true;
    part.hp = 0;
    for (const m of part.meshes) {
      m.material.color.multiplyScalar(0.3);
      m.material.emissive.setRGB(0.15, 0.03, 0);
      m.userData.baseEmissive.setRGB(0.15, 0.03, 0);
    }
    for (const c of part.colliders) {
      G.fx.explosion(c.wp, 2.1);
      G.fx.debrisBurst(c.wp, 6, 22, 2.2);
    }
    G.sound.play('break');
    G.addShake(0.6);
    G.hitstop(0.12);
    G.stats.partsBroken++;
    G.ui.toast(`${part.label} 破壊`);
    G.combat.pickup(part.colliders[0].wp.clone());
    this.coreHp -= 50;
    part.onBreak?.(part);
    this.onPartBroken?.(part);
    this.addStagger(part.breakStagger);
  }

  addStagger(n) {
    if (this.down || this.dead || !n) return;
    this.stagger += n;
    if (this.stagger >= this.staggerMax) this.goDown();
  }
  goDown() {
    this.down = true;
    this.downs++;
    this.downT = this.downDuration;
    this.stagger = 0;
    this.G.sound.play('down');
    this.G.addShake(0.7);
    this.G.ui.toast('ダウン！ 弱点に取りつけ', 3);
    this.radio('down', true);
    this.onDown?.();
  }
  endDown() {
    this.down = false;
    const pl = this.G.player;
    if (pl.latched?.boss === this) pl.unlatch(true);
    this.G.addShake(0.4);
    this.onRecover?.();
  }
  // 取りつける位置（弱点の外側）
  latchAnchor() { return this.coreAnchor ? { obj: this.coreAnchor, off: new THREE.Vector3(), boss: this } : null; }
  canLatch(player) {
    if (!this.down || this.dead || !this.coreAnchor) return null;
    const wp = new THREE.Vector3().setFromMatrixPosition(this.coreAnchor.matrixWorld);
    return wp.distanceTo(player.center) < P.LATCH_RANGE * this.S ? this.latchAnchor() : null;
  }

  die() {
    if (this.dead) return;
    this.dead = true;
    this.coreHp = 0;
    this.deadT = 0;
    this.radio('defeat', true);
    if (this.G.player.latched) this.G.player.unlatch(true);
    for (const m of this.minions) m.hp = 0;
    this.G.onBossDefeated();
  }

  // 毎フレームの共通処理。各ボスは think() で動きを書く
  update(dt) {
    const G = this.G;
    this.root.updateMatrixWorld(true);
    this._hits.length = 0;
    for (const p of this.parts) {
      p.updateWorld();
      if (p.active) this._hits.push(p);
      p.flash = Math.max(0, p.flash - dt * 8);
      for (const m of p.meshes) m.material.emissive.copy(m.userData.baseEmissive).addScalar(p.flash * 0.6);
      if (p.broken) {
        p.smokeT -= dt;
        if (p.smokeT <= 0) { p.smokeT = 0.12; G.fx.smoke(p.colliders[0].wp, 4.5, 0x2a2420, 1.6); if (Math.random() < 0.15) G.fx.sparks(p.colliders[0].wp, 0xffa040, 3, 10); }
      }
    }
    for (const e of this.extra) { e.updateWorld?.(); if (e.active) this._hits.push(e); }
    for (let i = this.minions.length - 1; i >= 0; i--) {
      const m = this.minions[i];
      m.update(dt);
      if (m.hp <= 0) { m.destroy(); this.minions.splice(i, 1); continue; }
      this._hits.push(m);
    }
    if (this.dead) { this.deadT += dt; this.dying(dt); return; }
    if (G.state === 'menu') {
      // メニューの背景では登場ポーズのまま止めておく
      this.state = 'intro';
      this.stateT = Math.min(this.stateT, 1.9);
      this.stateData.said = true;
    }
    if (this.down) {
      this.downT -= dt;
      if (this.downT <= 0) this.endDown();
    }
    this.stateT += dt;
    this.think(dt);
  }

  dying(dt) {
    const G = this.G;
    const S = this.S;
    if (Math.random() < dt * 9 && this.deadT < 3.2) {
      const p = pick(this.parts).colliders[0].wp.clone().add(new THREE.Vector3(rand(-3, 3), rand(-2, 3), rand(-3, 3)).multiplyScalar(S));
      G.fx.explosion(p, rand(1.2, 2.7));
      G.sound.play('explode', 0.8);
      G.addShake(0.25);
    }
    if (this.deadT > 3.2 && !this.finalBoom) {
      this.finalBoom = true;
      const c = this.core.colliders[0].wp;
      for (let i = 0; i < 6; i++) G.fx.explosion(c.clone().add(new THREE.Vector3(rand(-6, 6), rand(-4, 6), rand(-6, 6)).multiplyScalar(S)), 4.5);
      G.fx.debrisBurst(c, 30, 40, 4);
      G.sound.play('break');
      G.addShake(1);
    }
    this.dyingPose?.(dt);
  }

  // よく使う動き
  facePlayer(dt, rate) {
    this.yaw = approachAngle(this.yaw, yawTo(this.root.position, this.G.player.pos), rate * dt);
    this.root.rotation.y = this.yaw;
  }
  distToPlayer() { return hdist(this.root.position, this.G.player.pos); }
  remove() {
    for (const m of this.minions) m.destroy();
    this.G.scene.remove(this.root);
    this.root.traverse((o) => { if (o.isMesh) { o.geometry.dispose(); } });
  }
}
