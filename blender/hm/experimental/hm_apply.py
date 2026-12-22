"""carve.py で作った形を geo.blend の部品と入れ替え、geo_hull.blend に保存する。
blender -b -P hm_apply.py -- <作業> [三角形の数=60000]
色は手組みの形の一番近い面から写して頂点の色にし（下塗り用）、光る材質は手組みの光る面の近くだけに残す。"""
import bpy, bmesh, sys, os, math, numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
a = sys.argv[sys.argv.index('--') + 1:]
WORK = os.path.abspath(a[0]); TRIS = int(a[1]) if len(a) > 1 else 60000
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, 'geo.blend'))
H = np.load(os.path.join(WORK, 'hull/meshes.npz'))
obs = [o for o in bpy.data.objects if o.type == 'MESH']
def is_glow(m):
    b = m.node_tree.nodes.get('Principled BSDF') if m and m.use_nodes else None
    return bool(b) and b.inputs['Emission Strength'].default_value > 0 and max(b.inputs['Emission Color'].default_value[:3]) > 0.05
# 材質ごとの色（絵があれば絵、なければ色）
IMG = {}
def mat_color(m):
    b = m.node_tree.nodes.get('Principled BSDF'); s = b.inputs['Base Color']
    if s.links and s.links[0].from_node.type == 'TEX_IMAGE':
        im = s.links[0].from_node.image
        if im.name not in IMG:
            w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); IMG[im.name] = px.reshape(h, w, 4)
        return IMG[im.name]
    return np.array(s.default_value[:])
VC = bpy.data.materials.new('vc'); VC.use_nodes = True; T = VC.node_tree; ca = T.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'col'
T.links.new(ca.outputs[0], T.nodes['Principled BSDF'].inputs['Base Color']); T.nodes['Principled BSDF'].inputs['Roughness'].default_value = .7
total = sum(len(H['f_' + o.name]) for o in obs if 'f_' + o.name in H.files)
ratio = min(1.0, TRIS / max(total, 1)); print('hull tris', total, 'ratio', round(ratio, 3))
vx = 0.03
for o in obs:
    if 'f_' + o.name not in H.files: continue
    old = o.data; old.calc_loop_triangles()
    # 元の形の面ごとの情報
    pv = [v.co.copy() for v in old.vertices]; tris = list(old.loop_triangles)
    bvh = BVHTree.FromPolygons(pv, [t.vertices[:] for t in tris])
    uvo = old.uv_layers.get('orig')
    me = bpy.data.meshes.new(o.name + '_hull'); vv = H['v_' + o.name]; ff = H['f_' + o.name]
    me.from_pydata(vv.tolist(), [], ff.tolist()); me.validate()
    tmp = bpy.data.objects.new('tmp', me); bpy.context.scene.collection.objects.link(tmp)
    if ratio < 1:
        d = tmp.modifiers.new('d', 'DECIMATE'); d.ratio = ratio; d.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = tmp; bpy.ops.object.modifier_apply(modifier='d')
    # 材質: 元の非発光の材質 → vc、発光はそのまま
    mats = list(old.materials); newm = []
    for m in mats:
        newm.append(m if is_glow(m) else VC)
    for m in dict.fromkeys(newm): me.materials.append(m)
    slot = {m.name: i for i, m in enumerate(me.materials)}
    col = me.color_attributes.new('col', 'BYTE_COLOR', 'CORNER')
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); cl = bm.loops.layers.color['col']
    for f in bm.faces:
        c = f.calc_center_median(); loc, nrm, ti, dist = bvh.find_nearest(c)
        t = tris[ti]; m = mats[old.polygons[t.polygon_index].material_index] if mats else None
        glow = m is not None and is_glow(m) and dist < 1.5 * vx
        if glow: f.material_index = slot[m.name]
        else: f.material_index = slot['vc']
        for l in f.loops:
            p = l.vert.co; lc, _, ti2, _ = bvh.find_nearest(p); t2 = tris[ti2]
            m2 = mats[old.polygons[t2.polygon_index].material_index] if mats else None
            if m2 is None or is_glow(m2):
                cc = (0.15, 0.15, 0.16, 1)
            else:
                src = mat_color(m2)
                if src.ndim == 1: cc = tuple(src[:3]) + (1,)
                elif uvo:
                    tv = [pv[i] for i in t2.vertices]; tu = [V((*uvo.data[li].uv, 0)) for li in t2.loops]
                    uv = barycentric_transform(lc, *tv, *tu); h, w = src.shape[:2]
                    px = src[min(h - 1, max(0, int(uv.y % 1 * h))), min(w - 1, max(0, int(uv.x % 1 * w)))]
                    cc = (px[0], px[1], px[2], 1)
                else: cc = (.5, .5, .5, 1)
            l[cl] = [x ** (1 / 2.2) if i < 3 else x for i, x in enumerate(cc)] if False else cc
    bm.to_mesh(me); bm.free()
    for poly in me.polygons: poly.use_smooth = True
    o.data = me; bpy.data.objects.remove(tmp)
    print(o.name, len(me.polygons), flush=True)
# アトラス UV
bpy.ops.object.select_all(action='DESELECT')
for o in obs:
    while o.data.uv_layers: o.data.uv_layers.remove(o.data.uv_layers[0])
    o.data.uv_layers.new(name='atlas'); o.select_set(True)
bpy.context.view_layer.objects.active = obs[0]
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0015, area_weight=0.0, scale_to_bounds=False)
bpy.ops.uv.pack_islands(margin=0.002, rotate=True); bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'geo_hull.blend'))
print('saved geo_hull')
