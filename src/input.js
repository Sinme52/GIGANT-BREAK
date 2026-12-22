// 入力。キーボード・マウス・タッチをまとめて「左右」「上下」の 2 軸と、いくつかのボタンにする。
// 押した瞬間は buffer に INPUT_BUFFER 秒だけ覚えておき、少し早く押しても受け付ける（input buffering）。
const INPUT_BUFFER = 0.15;
const STICK_R = 56;   // 仮想スティックの半径（px）
const TAP_MOVE = 14;  // これ以上動いたらタップではない（px）
const TAP_TIME = 0.35;

export class Input {
  constructor(el) {
    this.el = el;
    this.down = new Set();
    this.buffer = new Map(); // 名前 -> 残り時間
    this.taps = [];          // 画面のタップ（部位を選ぶ）
    this.stick = { id: null, x0: 0, y0: 0, x: 0, y: 0, active: false };
    this.touchUsed = matchMedia('(pointer: coarse)').matches;
    this.onStick = null;     // スティックの表示を更新する（UI がつなぐ）

    addEventListener('keydown', (e) => {
      if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Tab'].includes(e.code)) e.preventDefault();
      if (e.repeat) return;
      this.down.add(e.code);
      this.buffer.set(e.code, INPUT_BUFFER);
      if (e.code === 'ShiftLeft' || e.code === 'ShiftRight' || e.code === 'Space') this.press('boost');
    });
    addEventListener('keyup', (e) => this.down.delete(e.code));
    addEventListener('blur', () => { this.down.clear(); this.releaseStick(); });

    // 指（またはマウス）。画面の左半分を押すとそこがスティックの中心になる。それ以外の短い押しはタップ
    const pts = new Map();
    el.style.touchAction = 'none';
    el.addEventListener('pointerdown', (e) => {
      if (e.pointerType === 'touch') this.touchUsed = true;
      const useStick = e.pointerType === 'touch' && e.clientX < innerWidth * 0.5 && this.stick.id === null;
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY, t: performance.now(), stick: useStick });
      if (useStick) {
        Object.assign(this.stick, { id: e.pointerId, x0: e.clientX, y0: e.clientY, x: 0, y: 0, active: true });
        this.onStick?.(this.stick);
      }
      el.setPointerCapture?.(e.pointerId);
    });
    el.addEventListener('pointermove', (e) => {
      if (e.pointerId !== this.stick.id) return;
      let dx = e.clientX - this.stick.x0, dy = e.clientY - this.stick.y0;
      const d = Math.hypot(dx, dy);
      // 指が大きく外へ出たら、中心を引きずってついていく
      if (d > STICK_R * 1.6) { const k = (d - STICK_R * 1.6) / d; this.stick.x0 += dx * k; this.stick.y0 += dy * k; dx -= dx * k; dy -= dy * k; }
      const m = Math.min(1, Math.hypot(dx, dy) / STICK_R);
      const a = Math.atan2(dy, dx);
      this.stick.x = Math.cos(a) * m;
      this.stick.y = -Math.sin(a) * m;
      this.onStick?.(this.stick);
    });
    const end = (e) => {
      const p = pts.get(e.pointerId);
      pts.delete(e.pointerId);
      if (e.pointerId === this.stick.id) this.releaseStick();
      if (!p || p.stick || e.type === 'pointercancel') return;
      const moved = Math.hypot(e.clientX - p.x, e.clientY - p.y);
      if (moved < TAP_MOVE && (performance.now() - p.t) / 1000 < TAP_TIME) this.taps.push({ x: e.clientX, y: e.clientY });
    };
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
    el.addEventListener('contextmenu', (e) => e.preventDefault());
  }

  releaseStick() {
    Object.assign(this.stick, { id: null, x: 0, y: 0, active: false });
    this.onStick?.(this.stick);
  }
  // 画面のボタンなどから押されたことにする
  press(name) { this.buffer.set(name, INPUT_BUFFER); }

  // 左右（右が +）と上下（上が +）。キーボードとスティックを足して長さ 1 までにする
  axis() {
    let x = this.stick.x, y = this.stick.y;
    if (this.down.has('KeyA') || this.down.has('ArrowLeft')) x -= 1;
    if (this.down.has('KeyD') || this.down.has('ArrowRight')) x += 1;
    if (this.down.has('KeyW') || this.down.has('ArrowUp')) y += 1;
    if (this.down.has('KeyS') || this.down.has('ArrowDown')) y -= 1;
    const l = Math.hypot(x, y);
    if (l > 1) { x /= l; y /= l; }
    // 小さな揺れは無視する（デッドゾーン）
    if (Math.abs(x) < 0.12) x = 0;
    if (Math.abs(y) < 0.12) y = 0;
    return { x, y };
  }
  isDown(code) { return this.down.has(code); }
  // バッファに残っていれば消費して true
  consume(name) {
    if ((this.buffer.get(name) ?? 0) > 0) { this.buffer.delete(name); return true; }
    return false;
  }
  takeTaps() { const t = this.taps; this.taps = []; return t; }
  endFrame(dt) {
    for (const [k, v] of this.buffer) {
      if (v - dt <= 0) this.buffer.delete(k); else this.buffer.set(k, v - dt);
    }
  }
}
