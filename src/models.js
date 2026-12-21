import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// Blender で作ったモデル（models/*.glb）を読み込み、部品ごとに取り出せるようにする。
// 部品の原点はゲーム側の関節（Group）の位置に合わせてあるので、関節に add するだけで組み上がる。
// 作り方は blender/README.md を参照。

const FILES = ['player', 'borg', 'vesper', 'maestro'];
// 置き場所によっては .glb を配れないので、中身を JSON にした glTF（.json）も読めるようにしてある
const EXT = document.documentElement.dataset.modelExt || '.glb';
const pieces = new Map();
let ready = false;

export function modelsReady() { return ready; }

export async function loadModels(base = './models/', onProgress = () => {}) {
  const loader = new GLTFLoader();
  const texLoader = new THREE.TextureLoader();
  let done = 0;
  await Promise.all(FILES.map(async (name) => {
    const [gltf, ao] = await Promise.all([
      loader.loadAsync(base + name + EXT),
      texLoader.loadAsync(base + name + '_ao.png').catch(() => null),
    ]);
    if (ao) { ao.flipY = false; ao.colorSpace = THREE.NoColorSpace; }
    gltf.scene.traverse((o) => {
      if (!o.isMesh) return;
      const m = o.material;
      if (m.emissive.getHex() === 0) {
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
    onProgress(++done / FILES.length);
  }));
  ready = true;
}

// 部品の複製を parent に付ける。位置・回転を足すこともできる（左右で同じ部品を使うとき用）。
export function attach(parent, name, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
  const src = pieces.get(name);
  if (!src) throw new Error('model piece not found: ' + name);
  const o = src.clone();
  o.position.set(x, y, z);
  o.rotation.set(rx, ry, rz);
  parent.add(o);
  return o;
}

// 部品の中の、名前に word を含む材質を持つメッシュ（光る刃など）を探す
export function findMesh(root, test) {
  let found = null;
  root.traverse((o) => { if (!found && o.isMesh && test(o)) found = o; });
  return found;
}
