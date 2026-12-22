// 使い方: node pack.mjs in.glb out.glb  （形の点・法線・UV を meshopt で圧縮。部品の位置や名前は変えない）
// 準備: mkdir -p /tmp/gt && cd /tmp/gt && npm install @gltf-transform/core@4 @gltf-transform/extensions@4 @gltf-transform/functions@4 meshoptimizer && cp <repo>/games/gigant-break/tools/pack.mjs /tmp/gt/
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression, KHRMeshQuantization, ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { quantize, reorder } from '@gltf-transform/functions';
import { MeshoptEncoder } from 'meshoptimizer';
const [src, dst] = process.argv.slice(2);
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(src);
// 位置は浮動小数のまま（量子化すると節点に拡大縮小が入り、models.js が位置を 0 に戻すのと合わない）
await doc.transform(
  reorder({ encoder: MeshoptEncoder, target: 'size' }),
  quantize({ pattern: /^(NORMAL|TEXCOORD_\d+|TANGENT)$/, quantizeNormal: 8, quantizeTexcoord: 14 }),
);
doc.createExtension(KHRMeshQuantization).setRequired(true);
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
await io.write(dst, doc);
