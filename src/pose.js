// 自機の姿勢: 足を地面に置く脚の計算、ブレードの振りの型、刃の軌跡
import * as THREE from 'three';
import { clamp, hot } from './util.js';

const THIGH = 1.109, SHIN = 1.789;   // 股から膝、膝から足首（blender/player.py の関節と同じ）
const vD = new THREE.Vector3(), vU = new THREE.Vector3(), vX = new THREE.Vector3(), vZ = new THREE.Vector3();
const vPole = new THREE.Vector3(), mB = new THREE.Matrix4(), qB = new THREE.Quaternion(), qR = new THREE.Quaternion();
const qInv = new THREE.Quaternion(), qFoot = new THREE.Quaternion(), eFoot = new THREE.Euler();
const X_AXIS = new THREE.Vector3(1, 0, 0);

// 足首を ankleRoot（機体の座標。体の傾きを含まない）へ置くように、股と膝を曲げる。
// 膝は前と少し外へ曲がる。足は pitch（つま先を下げる角度）と yaw（つま先を開く角度）の向きに保つ
export function placeLeg(leg, body, ankleRoot, pitch, yaw) {
  qInv.copy(body.quaternion).invert();
  vD.copy(ankleRoot).sub(body.position).applyQuaternion(qInv).sub(leg.hip.position);
  const L = clamp(vD.length(), 0.9, (THIGH + SHIN) * 0.995);
  vD.normalize();
  const flex = Math.PI - Math.acos(clamp((THIGH * THIGH + SHIN * SHIN - L * L) / (2 * THIGH * SHIN), -1, 1));
  vPole.set(leg.side * 0.35, 0, 1);
  vU.copy(vD).negate();
  vX.crossVectors(vU, vPole).normalize();
  vZ.crossVectors(vX, vU);
  qB.setFromRotationMatrix(mB.makeBasis(vX, vU, vZ));
  qR.setFromAxisAngle(X_AXIS, -Math.atan2(SHIN * Math.sin(flex), THIGH + SHIN * Math.cos(flex)));
  leg.hip.quaternion.copy(qB).multiply(qR);
  leg.knee.rotation.set(flex, 0, 0);
  // 足は体の傾きも打ち消して、地面に平らに置く
  qFoot.setFromEuler(eFoot.set(pitch, yaw, 0, 'YXZ'));
  leg.ankle.quaternion.copy(body.quaternion).multiply(leg.hip.quaternion).multiply(leg.knee.quaternion).invert().multiply(qFoot);
}

// 腕の向き: 上腕を dir へ向け、肘を bend の側へ曲げる（胴の座標。x が左、z が前）
export function armQuat(out, dir, bend) {
  vU.copy(dir).normalize().negate();
  vX.crossVectors(vU, bend).normalize();
  vZ.crossVectors(vX, vU);
  return out.setFromRotationMatrix(mB.makeBasis(vX, vU, vZ));
}

const key = (dir, bend, elbow, yaw, pitch) => ({
  q: armQuat(new THREE.Quaternion(), new THREE.Vector3(...dir), new THREE.Vector3(...bend)), elbow, yaw, pitch,
});
// 戦闘中の構え（左腕を胴から離し、刃を斜め前の外へ向ける）と、近接の間合いの構え
export const GUARD = key([0.72, -0.72, 0.05], [-0.1, 0.1, 1], -0.75, 0, 0);
export const READY = key([0.80, -0.45, 0.10], [0.1, 0.5, 1], -1.05, 0.18, 0);
// 取りつき中: 肘を引いた形と、突き刺した形
export const STAB_BACK = key([0.55, -0.35, -0.6], [0, 0.2, 1], -1.75, 0.45, 0.05);
export const STAB_IN = key([-0.12, -0.12, 1], [0, 1, 0.1], -0.05, -0.45, 0.25);

// 三つの型を順に振る。振りかぶり a → 正面 b → 振り抜き c。yaw と pitch は胴のひねりと前傾
export const SWINGS = [
  { // 左上から右下へ
    a: key([0.80, 0.42, -0.48], [0.05, 0.9, 0.35], -1.0, 0.75, -0.05),
    b: key([0.30, 0.02, 0.95], [-0.85, 0.35, 0.2], -0.12, 0.0, 0.12),
    c: key([-0.55, -0.42, 0.72], [-0.8, -0.3, -0.5], -0.45, -0.7, 0.2),
  },
  { // 右下から左上へ返す
    a: key([-0.42, -0.50, 0.75], [-0.9, 0.0, -0.35], -1.0, -0.75, 0.15),
    b: key([0.25, 0.0, 0.97], [-0.9, 0.35, 0.2], -0.1, -0.05, 0.1),
    c: key([0.93, 0.36, 0.05], [-0.1, 0.5, 0.85], -0.15, 0.7, 0.0),
  },
  { // 頭の上から真下へ
    a: key([0.42, 0.88, -0.22], [0.0, 0.25, -1], -0.9, 0.35, -0.2),
    b: key([0.12, 0.30, 0.95], [0.0, 1, -0.3], -0.1, 0.05, 0.12),
    c: key([-0.10, -0.80, 0.60], [0.0, 0.6, 0.8], -0.1, -0.35, 0.38),
  },
];
export const SWING = { WINDUP: 0.14, CUT: 0.13, HOLD: 0.15, BACK: 0.22 };
SWING.HIT = SWING.WINDUP + SWING.CUT * 0.5;                                   // 刃が正面を通る時刻に当たる
SWING.TOTAL = SWING.WINDUP + SWING.CUT + SWING.HOLD + SWING.BACK;

export const makePose = () => ({ q: new THREE.Quaternion(), elbow: 0, yaw: 0, pitch: 0 });
export function mixPose(out, a, b, k) {
  out.q.slerpQuaternions(a.q, b.q, k);
  out.elbow = a.elbow + (b.elbow - a.elbow) * k;
  out.yaw = a.yaw + (b.yaw - a.yaw) * k;
  out.pitch = a.pitch + (b.pitch - a.pitch) * k;
  return out;
}
const p1 = makePose(), p2 = makePose();
const ease = (k) => k * k * (3 - 2 * k);

// 振り始めから t 秒の姿勢。from は振り始めたときの姿勢（連続して振ると、前の振り抜きから次の振りかぶりへつながる）
export function swingPose(out, swing, from, rest, t) {
  if (t < SWING.WINDUP) return mixPose(out, from, swing.a, ease(t / SWING.WINDUP));
  t -= SWING.WINDUP;
  if (t < SWING.CUT) {
    // a と b と c を通るなめらかな弧（つなぎ目で折れないように、二つの補間をさらに混ぜる）
    const k = t / SWING.CUT;
    return mixPose(out, mixPose(p1, swing.a, swing.b, k * 2), mixPose(p2, swing.b, swing.c, k * 2 - 1), k);
  }
  t -= SWING.CUT;
  if (t < SWING.HOLD) return mixPose(out, swing.c, swing.c, 0);
  return mixPose(out, swing.c, rest, ease(clamp((t - SWING.HOLD) / SWING.BACK, 0, 1)));
}

// 刃が通った跡の光の帯。機体の座標で、刃の根元と先を順に記録してつなぐ
const TRAIL_N = 48, TRAIL_LIFE = 0.13;
export class BladeTrail {
  constructor(parent) {
    this.samples = [];
    const g = this.geo = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(TRAIL_N * 9), 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(TRAIL_N * 9), 3).setUsage(THREE.DynamicDrawUsage));
    const idx = [];
    for (let i = 0; i < TRAIL_N - 1; i++) for (let j = 0; j < 2; j++) {
      const a = i * 3 + j, b = a + 3;
      idx.push(a, a + 1, b, a + 1, b + 1, b);
    }
    g.setIndex(idx);
    this.mesh = new THREE.Mesh(g, new THREE.MeshBasicMaterial({
      vertexColors: true, transparent: true, side: THREE.DoubleSide, depthWrite: false, toneMapped: false, blending: THREE.AdditiveBlending,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.visible = false;
    parent.add(this.mesh);
    this.edge = hot(0x90ecff, 1.5);
    this.body = hot(0x2090d0, 0.4);
  }
  add(base, tip, age = 0) {
    this.samples.push({ base: base.clone(), tip: tip.clone(), age });
    if (this.samples.length > TRAIL_N) this.samples.shift();
  }
  update(dt) {
    for (const s of this.samples) s.age += dt;
    while (this.samples.length && this.samples[0].age > TRAIL_LIFE) this.samples.shift();
    const n = this.samples.length;
    this.mesh.visible = n > 1;
    if (n < 2) return;
    const p = this.geo.attributes.position, c = this.geo.attributes.color;
    this.samples.forEach((s, i) => {
      const f = (1 - s.age / TRAIL_LIFE) ** 1.5;
      p.setXYZ(i * 3, s.base.x, s.base.y, s.base.z);
      vD.lerpVectors(s.base, s.tip, 0.86);
      p.setXYZ(i * 3 + 1, vD.x, vD.y, vD.z);
      p.setXYZ(i * 3 + 2, s.tip.x, s.tip.y, s.tip.z);
      c.setXYZ(i * 3, 0, 0, 0);
      c.setXYZ(i * 3 + 1, this.body.r * f, this.body.g * f, this.body.b * f);
      c.setXYZ(i * 3 + 2, this.edge.r * f, this.edge.g * f, this.edge.b * f);
    });
    p.needsUpdate = c.needsUpdate = true;
    this.geo.setDrawRange(0, (n - 1) * 12);
  }
}
