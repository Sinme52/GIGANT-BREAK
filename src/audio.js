// 効果音も曲も、Web Audio でその場で合成する（音声ファイルは使わない）。
const mtof = (m) => 440 * Math.pow(2, (m - 69) / 12);

// ボスごとの曲。16 分音符 1 つを 1 ステップとして並べる。
const THEMES = {
  borg: { // 重く遅い行進
    bpm: 96, steps: 16,
    bass: [38, null, null, 38, null, null, 41, null, 38, null, null, 36, null, null, 33, null],
    kick: 'x.....x.x.......', snare: '....x.......x...', hat: '..x...x...x...x.',
    lead: [62, null, null, null, 65, null, 64, null, 62, null, null, null, 57, null, null, null],
    leadType: 'sawtooth', leadGain: 0.05, leadCut: 900,
  },
  vesper: { // 速い決闘
    bpm: 148, steps: 16,
    bass: [40, 40, 52, 40, 40, 52, 43, 40, 38, 38, 50, 38, 43, 43, 45, 47],
    kick: 'x...x...x...x...', snare: '....x.......x..x', hat: 'xxxxxxxxxxxxxxxx',
    lead: [64, null, 67, null, 71, null, 69, 67, 66, null, 64, null, 62, null, 66, null],
    leadType: 'square', leadGain: 0.035, leadCut: 2400,
  },
  maestro: { // 3 拍子のワルツ風。指揮者らしく分散和音
    bpm: 132, steps: 12,
    bass: [45, null, null, null, 52, null, null, null, 52, null, null, null],
    kick: 'x...........', snare: '....x...x...', hat: '..x...x...x.',
    lead: [69, 72, 76, 72, 69, 72, 77, 72, 69, 71, 74, 71],
    leadType: 'triangle', leadGain: 0.06, leadCut: 3000,
    leadAlt: [68, 71, 76, 71, 68, 71, 74, 71, 69, 72, 76, 81],
  },
  dredge: { // 工事現場の重い機械のリズム
    bpm: 112, steps: 16,
    bass: [33, 33, null, 33, 36, null, 33, null, 31, 31, null, 31, 28, null, 31, 33],
    kick: 'x..x..x.x..x..x.', snare: '....x.......x.x.', hat: 'x.x.x.x.x.x.x.x.',
    lead: [57, null, null, 60, null, null, 58, null, 57, null, null, null, 55, null, 52, null],
    leadType: 'sawtooth', leadGain: 0.045, leadCut: 1200,
  },
  raptor: { // 追われる狩り。速い三連の刻み
    bpm: 164, steps: 16,
    bass: [36, null, 36, 36, null, 36, 39, null, 36, null, 36, 36, null, 34, 31, 34],
    kick: 'x..x..x...x..x..', snare: '....x.......x..x', hat: 'x.xxx.xxx.xxx.xx',
    lead: [60, null, null, 63, null, null, 67, null, 66, null, null, 63, null, null, 58, null],
    leadType: 'sawtooth', leadGain: 0.04, leadCut: 1900,
    leadAlt: [72, null, 70, null, 67, null, null, 66, null, 63, null, null, 60, 58, 60, null],
  },
  title: {
    bpm: 84, steps: 16,
    bass: [38, null, null, null, null, null, null, null, 34, null, null, null, 36, null, null, null],
    kick: 'x...............', snare: '................', hat: '........x.......',
    lead: [null, null, 62, null, null, null, 65, null, null, null, 69, null, 67, null, null, null],
    leadType: 'triangle', leadGain: 0.04, leadCut: 1600,
  },
};

export class Sound {
  constructor() {
    this.ctx = null;
    this.muted = false;
    this.last = {};
  }
  init() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ctx = this.ctx = new AC();
    this.master = ctx.createGain();
    this.master.gain.value = 0.7;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -14; comp.ratio.value = 4;
    this.master.connect(comp).connect(ctx.destination);
    this.sfx = ctx.createGain(); this.sfx.gain.value = 0.9; this.sfx.connect(this.master);
    this.music = ctx.createGain(); this.music.gain.value = 0.32; this.music.connect(this.master);
    const len = ctx.sampleRate;
    this.noise = ctx.createBuffer(1, len, ctx.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
  }
  setMuted(m) {
    this.muted = m;
    if (this.master) this.master.gain.value = m ? 0 : 0.7;
  }

  // --- 部品 ---
  _env(g, t, a, peak, dec) {
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t + a + dec);
  }
  _osc(type, f0, f1, t, dur, peak, dest = this.sfx, a = 0.005) {
    const ctx = this.ctx;
    const o = ctx.createOscillator(); o.type = type;
    o.frequency.setValueAtTime(f0, t);
    if (f1 !== f0) o.frequency.exponentialRampToValueAtTime(Math.max(1, f1), t + dur);
    const g = ctx.createGain(); this._env(g, t, a, peak, dur);
    o.connect(g).connect(dest);
    o.start(t); o.stop(t + a + dur + 0.05);
  }
  _noise(t, dur, peak, ftype, f0, f1, q = 1, dest = this.sfx, a = 0.004) {
    const ctx = this.ctx;
    const s = ctx.createBufferSource(); s.buffer = this.noise; s.loop = true;
    const f = ctx.createBiquadFilter(); f.type = ftype; f.Q.value = q;
    f.frequency.setValueAtTime(f0, t);
    f.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t + dur);
    const g = ctx.createGain(); this._env(g, t, a, peak, dur);
    s.connect(f).connect(g).connect(dest);
    s.start(t, Math.random() * 0.5); s.stop(t + a + dur + 0.05);
  }

  // 同じ音を短い間隔で重ねすぎないための間引き
  _throttle(name, gap) {
    const now = this.ctx.currentTime;
    if ((this.last[name] ?? -1) + gap > now) return false;
    this.last[name] = now; return true;
  }

  play(name, p = 1) {
    if (!this.ctx || this.muted) return;
    const t = this.ctx.currentTime + 0.005;
    const r = 0.92 + Math.random() * 0.16;
    switch (name) {
      case 'rifle':
        if (!this._throttle(name, 0.05)) return;
        this._noise(t, 0.07, 0.22, 'bandpass', 2400 * r, 700, 1.2);
        this._osc('square', 180 * r, 70, t, 0.06, 0.08);
        break;
      case 'missile':
        this._noise(t, 0.45, 0.16, 'lowpass', 400, 3000, 2);
        break;
      case 'hit':
        if (!this._throttle(name, 0.035)) return;
        this._osc('triangle', 1500 * r, 900, t, 0.07, 0.08);
        break;
      case 'armor':
        if (!this._throttle(name, 0.05)) return;
        this._osc('square', 520 * r, 480, t, 0.05, 0.04);
        this._noise(t, 0.04, 0.06, 'highpass', 3000, 2000);
        break;
      case 'shield':
        if (!this._throttle(name, 0.06)) return;
        this._osc('sine', 700 * r, 1400, t, 0.12, 0.06);
        break;
      case 'explode': {
        const s = p;
        this._noise(t, 0.4 + 0.5 * s, 0.35 + 0.25 * s, 'lowpass', 1400, 60, 0.7);
        this._osc('sine', 110, 30, t, 0.3 + 0.4 * s, 0.5 * s + 0.2);
        break;
      }
      case 'break':
        this._noise(t, 1.4, 0.6, 'lowpass', 2000, 50, 0.6);
        this._osc('sine', 90, 25, t, 1.0, 0.8);
        this._osc('sawtooth', 420, 60, t + 0.05, 0.9, 0.12);
        break;
      case 'warn':
        if (!this._throttle(name, 0.15)) return;
        this._osc('square', 880, 880, t, 0.08, 0.06);
        this._osc('square', 880, 880, t + 0.13, 0.08, 0.06);
        break;
      case 'dash':
        this._noise(t, 0.3, 0.2, 'highpass', 600, 4000, 0.8);
        break;
      case 'jet':
        if (!this._throttle(name, 0.12)) return;
        this._noise(t, 0.16, 0.05, 'bandpass', 900, 700, 0.8);
        break;
      case 'hurt':
        this._osc('sawtooth', 240, 70, t, 0.25, 0.2);
        this._noise(t, 0.2, 0.25, 'lowpass', 2500, 300);
        break;
      case 'latch':
        this._osc('triangle', 300, 280, t, 0.1, 0.25);
        this._osc('triangle', 220, 200, t + 0.08, 0.15, 0.25);
        break;
      case 'pile':
        this._osc('sine', 120, 30, t, 0.45, 0.9);
        this._noise(t, 0.12, 0.5, 'bandpass', 3000, 800, 1);
        this._osc('square', 330, 160, t, 0.3, 0.12);
        break;
      case 'radio':
        this._osc('sine', 1250, 1250, t, 0.04, 0.05);
        this._osc('sine', 1650, 1650, t + 0.06, 0.04, 0.04);
        break;
      case 'beam':
        this._osc('sawtooth', 95, 80, t, 0.9 * p, 0.12, this.sfx, 0.05);
        this._noise(t, 0.9 * p, 0.08, 'bandpass', 1800, 1200, 3);
        break;
      case 'slash':
        this._noise(t, 0.3, 0.35, 'bandpass', 5000, 400, 1.5);
        break;
      case 'stomp':
        this._osc('sine', 70, 22, t, 0.9, 0.9);
        this._noise(t, 0.7, 0.4, 'lowpass', 500, 40);
        break;
      case 'pickup':
        this._osc('triangle', 660, 660, t, 0.08, 0.12);
        this._osc('triangle', 990, 990, t + 0.08, 0.12, 0.12);
        break;
      case 'down':
        this._osc('sawtooth', 300, 40, t, 1.4, 0.2);
        break;
      case 'win':
        [60, 64, 67, 72].forEach((m, i) => this._osc('triangle', mtof(m), mtof(m), t + i * 0.12, 0.5, 0.15));
        break;
      case 'lose':
        [57, 53, 50, 45].forEach((m, i) => this._osc('triangle', mtof(m), mtof(m), t + i * 0.2, 0.6, 0.15));
        break;
      case 'ui':
        this._osc('triangle', 1000, 1000, t, 0.05, 0.08);
        break;
      case 'lock':
        if (!this._throttle(name, 0.1)) return;
        this._osc('square', 1400, 1400, t, 0.03, 0.04);
        this._osc('square', 2100, 2100, t + 0.05, 0.04, 0.04);
        break;
      case 'blade':
        if (!this._throttle(name, 0.08)) return;
        this._noise(t, 0.18, 0.3, 'bandpass', 3800 * r, 900, 2);
        this._osc('sawtooth', 900 * r, 300, t, 0.12, 0.05);
        break;
    }
  }

  // --- 曲 ---
  startMusic(name) {
    if (!this.ctx) return;
    this.stopMusic();
    const th = THEMES[name];
    if (!th) return;
    this.seq = { th, step: 0, bar: 0, next: this.ctx.currentTime + 0.15 };
    this.timer = setInterval(() => this._schedule(), 25);
  }
  stopMusic() {
    clearInterval(this.timer);
    this.timer = null;
    this.seq = null;
  }
  _schedule() {
    const s = this.seq;
    if (!s || !this.ctx) return;
    const stepDur = 60 / s.th.bpm / 4;
    while (s.next < this.ctx.currentTime + 0.12) {
      this._step(s, s.step, s.next, stepDur);
      s.next += stepDur;
      s.step = (s.step + 1) % s.th.steps;
      if (s.step === 0) s.bar++;
    }
  }
  _step(s, i, t, sd) {
    const th = s.th, M = this.music;
    const b = th.bass[i];
    if (b != null) this._osc('sawtooth', mtof(b), mtof(b), t, sd * 1.6, 0.16, M, 0.01);
    if (th.kick[i] === 'x') this._osc('sine', 120, 35, t, 0.22, 0.6, M);
    if (th.snare[i] === 'x') this._noise(t, 0.14, 0.22, 'bandpass', 1800, 900, 0.8, M);
    if (th.hat[i] === 'x') this._noise(t, 0.03, 0.07, 'highpass', 7000, 6000, 1, M);
    const lead = (th.leadAlt && s.bar % 2 === 1) ? th.leadAlt : th.lead;
    const l = lead[i];
    if (l != null) {
      const ctx = this.ctx;
      const o = ctx.createOscillator(); o.type = th.leadType;
      o.frequency.value = mtof(l);
      const f = ctx.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = th.leadCut;
      const g = ctx.createGain(); this._env(g, t, 0.01, th.leadGain, sd * 1.8);
      o.connect(f).connect(g).connect(M);
      o.start(t); o.stop(t + sd * 2);
    }
  }
}
