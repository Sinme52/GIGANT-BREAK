"""描き込んだアトラスを貼って、ゲームの部品（関節が原点）に戻して models/<name>.glb を書き出す。
blender -b -P hm_export.py -- <name> <作業フォルダ> <アトラスの png> <手組みの glb> [絵の大きさ=2048]"""
import bpy, sys, os, numpy as np
from mathutils import Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import lib
from common import KEEP
a = sys.argv[sys.argv.index('--') + 1:]
NAME, WORK, TEX, PROXY = a[:4]; SZ = int(a[4]) if len(a) > 4 else 2048
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.abspath(WORK), 'geo.blend'))
obs = [o for o in bpy.data.objects if o.type == 'MESH']
def is_glow(m):
    b = m.node_tree.nodes.get('Principled BSDF') if m and m.use_nodes else None
    return bool(b) and b.inputs['Emission Strength'].default_value > 0 and max(b.inputs['Emission Color'].default_value[:3]) > 0.05
img = bpy.data.images.load(os.path.abspath(TEX))
if img.size[0] > SZ: img.scale(SZ, SZ)
U = bpy.data.materials.new(NAME + '_hm'); U.use_nodes = True; T = U.node_tree; B = T.nodes['Principled BSDF']
tx = T.nodes.new('ShaderNodeTexImage'); tx.image = img; T.links.new(tx.outputs[0], B.inputs['Base Color'])
B.inputs['Roughness'].default_value = 0.72; B.inputs['Metallic'].default_value = 0.15
count = {}
for o in obs: count[o['piece']] = count.get(o['piece'], 0) + 1
out = []
for o in obs:
    me = o.data
    for i, m in enumerate(me.materials):
        if not is_glow(m): me.materials[i] = U
    if 'orig' in me.uv_layers: me.uv_layers.remove(me.uv_layers['orig'])
    if 'sw' in me.attributes:   # 色見本を使う面は UV を 1 点にまとめる（頂点が分かれず、ファイルが小さくなる。hm_uv.py を参照）
        sw = np.empty(len(me.polygons), np.int32); me.attributes['sw'].data.foreach_get('value', sw)
        lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', lt)
        uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers['atlas'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
        k = np.repeat(sw, lt) == 1; w = .012 * 1.2   # 色見本の間隔（hm_uv.py の SWZ * 1.2）
        uv[k, 0] = (np.floor(uv[k, 0] / w) + .5) * w; uv[k, 1] = .012 * .45
        me.uv_layers['atlas'].data.foreach_set('uv', uv.ravel())
    m = Matrix([o['mat'][r * 4:(r + 1) * 4] for r in range(4)])
    W = lib.G2B @ m @ lib.G2B.inverted()
    me.transform(W.inverted())
    if W.determinant() < 0: me.flip_normals()
    pn, i = o['piece'], o['inst']
    o.name = pn if i == 0 else '%s~%d' % (pn, i)
    if count[pn] > 1:
        t = m.to_translation(); o['gpos'] = [round(t.x, 4), round(t.y, 4), round(t.z, 4)]
    for k in ('piece', 'inst', 'mat'): del o[k]
    out.append(o)
# 手組みのまま残す部品
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=PROXY)
for o in [o for o in bpy.data.objects if o not in before]:
    if o.type == 'MESH' and o.name in KEEP[NAME]:
        o.parent = None; out.append(o)
bpy.ops.object.select_all(action='DESELECT')
for o in out:
    o.matrix_world = Matrix.Identity(4); o.select_set(True)
dst = os.environ.get('HM_OUT') or os.path.join(ROOT, 'models', NAME + '.glb')   # HM_OUT で書き出し先を変えられる
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True, export_yup=True, export_image_format='JPEG',
                          export_jpeg_quality=88, export_animations=False, export_extras=True)
print('WROTE', dst, os.path.getsize(dst), 'objects', len(out))
