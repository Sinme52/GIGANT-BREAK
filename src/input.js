// キーボードとマウスの入力。押した瞬間は pressed で 1 フレームだけ取れる。
// 押下は INPUT_BUFFER 秒だけ覚えておき、少し早く押しても受け付ける（input buffering）。
const INPUT_BUFFER = 0.12;

export class Input {
  constructor(el) {
    this.el = el;
    this.down = new Set();
    this.buffer = new Map(); // code -> 残り時間
    this.mouse = { dx: 0, dy: 0, left: false, right: false };
    this.locked = false;
    this.sensitivity = 0.0022;

    addEventListener('keydown', (e) => {
      if (e.repeat) return;
      this.down.add(e.code);
      this.buffer.set(e.code, INPUT_BUFFER);
      if (['Space', 'ArrowUp', 'ArrowDown', 'Tab'].includes(e.code)) e.preventDefault();
    });
    addEventListener('keyup', (e) => this.down.delete(e.code));
    addEventListener('blur', () => { this.down.clear(); this.mouse.left = this.mouse.right = false; });
    el.addEventListener('mousedown', (e) => {
      if (e.button === 0) { this.mouse.left = true; this.buffer.set('Mouse0', INPUT_BUFFER); }
      if (e.button === 2) { this.mouse.right = true; this.buffer.set('Mouse2', INPUT_BUFFER); }
    });
    addEventListener('mouseup', (e) => {
      if (e.button === 0) this.mouse.left = false;
      if (e.button === 2) this.mouse.right = false;
    });
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    addEventListener('mousemove', (e) => {
      if (!this.locked && !this.dragLook) return;
      this.mouse.dx += e.movementX || 0;
      this.mouse.dy += e.movementY || 0;
    });
    document.addEventListener('pointerlockchange', () => {
      this.locked = document.pointerLockElement === this.el;
      this.onLockChange?.(this.locked);
    });
  }
  requestLock() {
    try {
      const p = this.el.requestPointerLock?.();
      if (p && p.catch) p.catch(() => { this.dragLook = true; });
    } catch { this.dragLook = true; }
  }
  isDown(code) { return this.down.has(code); }
  // バッファに残っていれば消費して true
  consume(code) {
    if ((this.buffer.get(code) ?? 0) > 0) { this.buffer.delete(code); return true; }
    return false;
  }
  takeMouse() {
    const { dx, dy } = this.mouse;
    this.mouse.dx = this.mouse.dy = 0;
    return { dx, dy };
  }
  endFrame(dt) {
    for (const [k, v] of this.buffer) {
      if (v - dt <= 0) this.buffer.delete(k); else this.buffer.set(k, v - dt);
    }
  }
}
