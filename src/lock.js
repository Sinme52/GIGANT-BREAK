import * as THREE from 'three';

// ロック先（移動の中心であり、自動攻撃の的）。
// 司令官の指示（ボスごとの orders）で切り替わり、プレイヤーが部位をタップしても変えられる。
export const COMMANDER = { name: 'カザマ司令', color: '#8fd8ff' };

export class Lock {
  constructor(G) {
    this.G = G;
    this.target = null;
    this.point = new THREE.Vector3();
    this.manual = false;  // プレイヤーが自分で選んだ
    this.wasDown = false;
    this.orderIdx = 0;
  }

  reset(boss, info) {
    this.boss = boss;
    this.orders = info.orders ?? [];
    this.target = null;
    this.manual = false;
    this.wasDown = false;
    this.lastLine = null;
    this.pending = null;
    this.nextOrder(true);
  }

  // ボスの体そのもの（部位が残っていないときの的）
  body() { return this.boss.parts.find((p) => !p.breakable && !p.isCore) ?? this.boss.core; }

  set(target, { manual = false, say = null } = {}) {
    if (!target) return;
    const changed = target !== this.target;
    this.target = target;
    this.manual = manual;
    if (say) this.say(say);
    if (changed) this.G.sound.play('lock');
  }

  // ボスの無線が流れている間は待ってから話す
  say(text) {
    if (text === this.lastLine) return;
    this.lastLine = text;
    this.pending = text;
    this.pendingT = 0;
  }
  flushSay(dt) {
    if (!this.pending) return;
    this.pendingT += dt;
    if (this.G.ui.radioBusy() && this.pendingT < 2.5) return;
    this.G.ui.radio(COMMANDER.name, this.pending, COMMANDER.color);
    this.G.sound.play('radio');
    this.pending = null;
  }

  // 指示の中から、まだ壊れていない最初の部位を選ぶ
  nextOrder(first = false) {
    const b = this.boss;
    for (const o of this.orders) {
      const part = b.parts.find((p) => p.name.startsWith(o.part) && p.active);
      if (part) {
        this.set(part, { say: first ? o.first ?? o.line : o.line });
        return;
      }
    }
    this.set(this.body(), { say: first ? null : this.boss.def.allBrokenLine ?? '武装はすべて潰した。本体を削れ！' });
  }

  // 部位のタップ。弱点はダウン中だけ選べる
  pick(target) {
    if (!target || !target.active) return false;
    if (target.name === 'shield' && !target.listed) return false;
    if (target.isCore && !this.boss.down) return false;
    if (!target.listed && !target.isCore && target !== this.body()) return false;
    this.set(target, { manual: true });
    return true;
  }

  // 一覧の順に次の部位へ（PC の Tab）
  cycle() {
    const list = this.candidates();
    if (!list.length) return;
    const i = list.indexOf(this.target);
    this.set(list[(i + 1) % list.length], { manual: true });
  }
  candidates() {
    const b = this.boss;
    const l = b.parts.filter((p) => p.listed && !p.isCore && p.active);
    if (b.down && b.core?.active) l.unshift(b.core);
    l.push(this.body());
    return l;
  }

  update(dt = 0) {
    const b = this.boss;
    if (!b) return;
    this.flushSay(dt);
    if (b.hidden) return;   // 地面に潜っている間は狙いを変えない
    // ダウンしたら弱点へ。起き上がったら指示に戻る
    if (b.down && !this.wasDown && b.core) this.set(b.core, { say: b.def.downLine ?? '倒れたぞ！ 今だ、弱点に取りついて止めを刺せ！' });
    if (!b.down && this.wasDown) this.nextOrder();
    this.wasDown = b.down;
    const t = this.target;
    if (!t || !t.active || (t.isCore && !b.down && !b.dead)) {
      if (!b.dead) this.nextOrder();
    }
    const c = this.collider();
    if (c) this.point.copy(c.wp);
  }

  collider() {
    const t = this.target;
    if (!t) return null;
    // いちばん高い所にある当たり判定ではなく、最初のもの（部位の中心）を使う
    return t.colliders[0];
  }
}
