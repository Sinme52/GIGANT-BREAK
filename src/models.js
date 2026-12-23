import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

// Blender で作ったモデル（models/*.glb）を読み込み、部品ごとに取り出せるようにする。
// 部品の原点はゲーム側の関節（Group）の位置に合わせてあるので、関節に add するだけで組み上がる。
// 作り方は blender/README.md を参照。

const FILES = ['player', 'borg', 'vesper', 'maestro', 'dredge', 'raptor'];
// 置き場所によっては .glb を配れないので、中身を JSON にした glTF（.json）も読めるようにしてある
const EXT = document.documentElement.dataset.modelExt || '.glb';
const pieces = new Map();
const variants = new Map(); // 部品名 -> 位置ごとの形（最初が元の部品）
let ready = false;

export function modelsReady() { return ready; }

// JSON にした glTF（形のデータを data: で埋め込んだもの）を読む。
// Artifact のページでは fetch で data: を読めないので、base64 を自分でほどいて glb に組み直してから渡す。
async function loadJsonGltf(loader, base, name) {
  const res = await fetch(base + name + '.json');
  if (!res.ok) throw new Error('model ' + name + ': ' + res.status);
  const js = await res.json();
  const uri = js.buffers[0].uri;
  const raw = atob(uri.slice(uri.indexOf(',') + 1));
  delete js.buffers[0].uri;
  const jt = new TextEncoder().encode(JSON.stringify(js));
  const jl = (jt.length + 3) & ~3;
  const bl = (raw.length + 3) & ~3;
  const ab = new ArrayBuffer(28 + jl + bl);
  const dv = new DataView(ab);
  const u8 = new Uint8Array(ab);
  dv.setUint32(0, 0x46546c67, true); // 'glTF'
  dv.setUint32(4, 2, true);
  dv.setUint32(8, ab.byteLength, true);
  dv.setUint32(12, jl, true);
  dv.setUint32(16, 0x4e4f534a, true); // 'JSON'
  u8.set(jt, 20);
  u8.fill(0x20, 20 + jt.length, 20 + jl);
  dv.setUint32(20 + jl, bl, true);
  dv.setUint32(24 + jl, 0x004e4942, true); // 'BIN'
  const bin = u8.subarray(28 + jl, 28 + jl + raw.length);
  for (let i = 0; i < raw.length; i++) bin[i] = raw.charCodeAt(i);
  return loader.parseAsync(ab, base);
}

// ?models=meshy で、Meshy で作った前の版（models-meshy/）を読む（見比べ用）
const ALT = new URLSearchParams(location.search).get('models');

export async function loadModels(base = './models/', onProgress = () => {}) {
  if (ALT === 'meshy') base = base.replace(/models\/$/, 'models-meshy/');
  const loader = new GLTFLoader();
  loader.setMeshoptDecoder(MeshoptDecoder);   // 形のデータを圧縮した機体（tools/pack.mjs）を読む
  const texLoader = new THREE.TextureLoader();
  let done = 0;
  await Promise.all(FILES.map(async (name) => {
    const [gltf, ao] = await Promise.all([
      EXT === '.json' ? loadJsonGltf(loader, base, name) : loader.loadAsync(base + name + EXT),
      texLoader.loadAsync(base + name + '_ao.png').catch(() => null),
    ]);
    if (ao) { ao.flipY = false; ao.colorSpace = THREE.NoColorSpace; }
    gltf.scene.traverse((o) => {
      if (!o.isMesh) return;
      const m = o.material;
      if (m.name.endsWith('_mx')) {
        // Meshy で作った機体の材質（色・法線・金属・粗さを焼いた絵と、光る部分の絵）。焼いた陰は使わない
        if (m.emissiveMap) m.emissiveIntensity = 1.6;
        // 金属の絵がそのままだと空の映り込みだけで黒く沈むので控えめにし、
        // 夕方や逆光で影側が暗くならないよう、空の映り込みと地の色を強める
        m.metalness = 0.45;
        m.envMapIntensity = 3.0;
        m.color.setScalar(1.25);
      } else if (m.name.endsWith('_hm')) {
        // 手描きで仕上げた機体の材質（描き込んだ絵に陰も入っているので、焼いた陰は使わない）。
        // 逆光で影の側が沈まないよう、空の映り込みを強める
        m.envMapIntensity = 3.0;
        m.metalness = 0.3;
        m.roughness = 0.62;
        // 影の側も絵が読めるように、絵そのものを少し光らせる（補助の明かりの代わり）
        if (m.map) { m.emissiveMap = m.map; m.emissive.setRGB(1, 1, 1); m.emissiveIntensity = 0.28; }
      } else if (m.emissive.getHex() === 0) {
        if (ao) { m.aoMap = ao; m.aoMapIntensity = 0.7; } // 色にも陰を焼き込んであるので控えめに
        // 金属の面が空の映り込みだけで暗く沈まないように
        m.metalness *= 0.8;
        m.envMapIntensity = 1.4;
      }
      if (m.map) m.map.anisotropy = 4;
      o.castShadow = true;
      o.receiveShadow = true;
    });
    for (const child of gltf.scene.children) {
      child.position.set(0, 0, 0);
      child.rotation.set(0, 0, 0);
      child.scale.set(1, 1, 1);
      pieces.set(child.name, child);
    }
    // 左右などで同じ部品を使う所は、位置ごとに形が違う（<部品>~<番号>）。pickVariants() で選ぶ
    for (const child of gltf.scene.children) {
      const k = child.name.indexOf('~');
      const baseName = k < 0 ? child.name : child.name.slice(0, k);
      const base = pieces.get(baseName);
      if (!base || !child.userData.gpos) continue;
      if (!variants.has(baseName)) variants.set(baseName, [base]);
      variants.get(baseName).push(child);
    }
    onProgress(++done / FILES.length);
  }));
  ready = true;
}

export function hasPiece(name) { return pieces.has(name); }

// 部品の複製を parent に付ける。位置・回転を足すこともできる（左右で同じ部品を使うとき用）。
export function attach(parent, name, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
  const src = pieces.get(name);
  if (!src) throw new Error('model piece not found: ' + name);
  const o = src.clone();
  if (variants.has(name)) o.userData.variantOf = name;
  o.position.set(x, y, z);
  o.rotation.set(rx, ry, rz);
  parent.add(o);
  return o;
}

// 部品（メッシュ、または材質ごとのメッシュをまとめた Group）の形を、別の部品の形に差し替える
function swapGeometry(dst, src) {
  if (dst.isMesh && src.isMesh) { dst.geometry = src.geometry; return; }
  dst.children.forEach((c, i) => { if (src.children[i]) swapGeometry(c, src.children[i]); });
}

// 組み上げた機体（root）の中で、左右などで同じ部品を使っている所を、その位置の形に差し替える。
// 機体が最初の姿勢のとき（作った直後）に呼ぶ。位置は root の座標で比べる。
export function pickVariants(root) {
  root.updateMatrixWorld(true);
  const p = new THREE.Vector3();
  root.traverse((o) => {
    const name = o.userData.variantOf;
    if (!name) return;
    root.worldToLocal(o.getWorldPosition(p));
    const list = variants.get(name);
    let best = list[0], bd = Infinity;
    for (const v of list) {
      const g = v.userData.gpos;
      if (!g) continue;
      const d = p.distanceToSquared(new THREE.Vector3(g[0], g[1], g[2]));
      if (d < bd) { bd = d; best = v; }
    }
    if (best !== list[0]) swapGeometry(o, best);
    delete o.userData.variantOf;
  });
}

// 部品の中の、名前に word を含む材質を持つメッシュ（光る刃など）を探す
export function findMesh(root, test) {
  let found = null;
  root.traverse((o) => { if (!found && o.isMesh && test(o)) found = o; });
  return found;
}
