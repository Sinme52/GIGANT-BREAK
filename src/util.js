import * as THREE from 'three';

export const TAU = Math.PI * 2;
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const rand = (a, b) => a + Math.random() * (b - a);
export const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
export const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);

// 角度差を -PI..PI で返す
export function angleDiff(a, b) {
  let d = (b - a) % TAU;
  if (d > Math.PI) d -= TAU;
  if (d < -Math.PI) d += TAU;
  return d;
}
export function approachAngle(cur, target, maxStep) {
  return cur + clamp(angleDiff(cur, target), -maxStep, maxStep);
}
// フレームレートに依存しない指数減衰の補間
export function damp(cur, target, lambda, dt) {
  return lerp(cur, target, 1 - Math.exp(-lambda * dt));
}
// 向き（ヨー）: 0 で +Z を向く
export const yawTo = (from, to) => Math.atan2(to.x - from.x, to.z - from.z);
export const fwd = (yaw, out = new THREE.Vector3()) => out.set(Math.sin(yaw), 0, Math.cos(yaw));
export const hdist = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);

const _d = new THREE.Vector3();
const _m = new THREE.Vector3();
// 線分 p0→p1 と球の最初の交点の割合 t（0..1）。当たらなければ -1。
// 速い弾のすり抜け（tunneling）を防ぐため、毎フレームの移動を線分で調べる。
export function segSphere(p0, p1, c, r) {
  _d.subVectors(p1, p0);
  _m.subVectors(p0, c);
  const a = _d.dot(_d);
  const b = _m.dot(_d);
  const cc = _m.dot(_m) - r * r;
  if (cc <= 0) return 0;
  if (a < 1e-9) return -1;
  const disc = b * b - a * cc;
  if (disc < 0) return -1;
  const t = (-b - Math.sqrt(disc)) / a;
  return t >= 0 && t <= 1 ? t : -1;
}
// 点と線分の距離
export function distPointSeg(p, a, b) {
  _d.subVectors(b, a);
  _m.subVectors(p, a);
  const len2 = _d.dot(_d);
  const t = len2 > 0 ? clamp(_m.dot(_d) / len2, 0, 1) : 0;
  return Math.hypot(_m.x - _d.x * t, _m.y - _d.y * t, _m.z - _d.z * t);
}

// --- 形を組み立てるための小さな道具 ---
const matCache = new Map();
export function mat(color, opts = {}) {
  const key = color + JSON.stringify(opts);
  if (!opts.unique && matCache.has(key)) return matCache.get(key);
  const m = new THREE.MeshStandardMaterial({
    color,
    roughness: opts.roughness ?? 0.7,
    metalness: opts.metalness ?? 0.35,
    flatShading: true,
    emissive: opts.emissive ?? 0x000000,
    emissiveIntensity: opts.emissiveIntensity ?? 1,
    transparent: !!opts.transparent,
    opacity: opts.opacity ?? 1,
    side: opts.side ?? THREE.FrontSide,
    depthWrite: opts.depthWrite ?? true,
  });
  if (!opts.unique) matCache.set(key, m);
  return m;
}
// 光るものの色。光の滲み（ブルーム）が出るよう、明るさを 1 より上げておく
export const GLOW_GAIN = 3;
export function hot(color, gain = GLOW_GAIN) { return new THREE.Color(color).multiplyScalar(gain); }
export function glow(color, opacity = 1, gain = GLOW_GAIN) {
  return new THREE.MeshBasicMaterial({ color: hot(color, gain), transparent: opacity < 1, opacity, toneMapped: false });
}

function finish(mesh, parent, x, y, z, rx, ry, rz) {
  mesh.position.set(x, y, z);
  mesh.rotation.set(rx, ry, rz);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  if (parent) parent.add(mesh);
  return mesh;
}
export function box(parent, w, h, d, material, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
  return finish(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material), parent, x, y, z, rx, ry, rz);
}
export function cyl(parent, rt, rb, h, material, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, seg = 10) {
  return finish(new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), material), parent, x, y, z, rx, ry, rz);
}
export function sphere(parent, r, material, x = 0, y = 0, z = 0, seg = 12) {
  return finish(new THREE.Mesh(new THREE.SphereGeometry(r, seg, Math.max(6, seg >> 1)), material), parent, x, y, z, 0, 0, 0);
}
export function group(parent, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
  const g = new THREE.Group();
  g.position.set(x, y, z);
  g.rotation.set(rx, ry, rz);
  if (parent) parent.add(g);
  return g;
}

// 丸いぼかしのテクスチャ（火花・煙・光に使う）
let _glowTex = null;
export function glowTexture() {
  if (_glowTex) return _glowTex;
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grd.addColorStop(0, 'rgba(255,255,255,1)');
  grd.addColorStop(0.35, 'rgba(255,255,255,0.6)');
  grd.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 64, 64);
  _glowTex = new THREE.CanvasTexture(c);
  return _glowTex;
}
