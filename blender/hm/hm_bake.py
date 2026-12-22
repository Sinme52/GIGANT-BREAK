"""アトラスへ焼く: 位置・向き・光る所・下塗りの色。 blender -b -P hm_bake.py -- <作業フォルダ> [大きさ=4096]
→ maps/pos.npy（xyz と使っているか）, maps/nrm.npy, maps/glow.npy, maps/base.npy"""
import bpy, sys, os, numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
WORK = os.path.abspath(a[0]); S = int(a[1]) if len(a) > 1 else 4096
KINDS = a[2].split(',') if len(a) > 2 else ['pos', 'nrm', 'glow', 'base']
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, 'geo.blend'))
sc = bpy.context.scene; os.makedirs(os.path.join(WORK, 'maps'), exist_ok=True)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 1
obs = [o for o in bpy.data.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in obs: o.select_set(True)
bpy.context.view_layer.objects.active = obs[0]
def is_glow(m):
    b = m.node_tree.nodes.get('Principled BSDF') if m.use_nodes else None
    if not b: return False
    c = b.inputs['Emission Color'].default_value; s = b.inputs['Emission Strength'].default_value
    return s > 0 and max(c[:3]) > 0.05 or bool(b.inputs['Emission Color'].links) and s > 0
MATS = {m for o in obs for m in o.data.materials if m}
GLOW = {m.name for m in MATS if is_glow(m)}
print('glow materials', sorted(GLOW))
def target(kind):
    im = bpy.data.images.new(kind, S, S, float_buffer=True, alpha=True); im.generated_color = (0, 0, 0, 0); im.colorspace_settings.name = 'Non-Color'
    for m in MATS:
        nt = m.node_tree; n = nt.nodes.new('ShaderNodeTexImage'); n.image = im; nt.nodes.active = n
        out = nt.nodes['Material Output']; SAVED.setdefault(m.name, [l.from_socket for l in out.inputs[0].links])
        if kind != 'base':
            e = nt.nodes.new('ShaderNodeEmission'); g = nt.nodes.new('ShaderNodeNewGeometry')
            if kind == 'pos': nt.links.new(g.outputs['Position'], e.inputs[0])
            elif kind == 'nrm': nt.links.new(g.outputs['Normal'], e.inputs[0])
            else: v = 1.0 if m.name in GLOW else 0.0; e.inputs[0].default_value = (v, v, v, 1)
            nt.links.new(e.outputs[0], out.inputs[0])
    return im
SAVED = {}
for kind in KINDS:
    im = target(kind)
    if kind == 'base':
        sc.render.bake.use_pass_direct = False; sc.render.bake.use_pass_indirect = False; sc.render.bake.use_pass_color = True
        bpy.ops.object.bake(type='DIFFUSE', margin=4, use_clear=True, uv_layer='atlas')
    else:
        bpy.ops.object.bake(type='EMIT', margin=0 if kind == 'glow' else 2, use_clear=True, uv_layer='atlas')
    px = np.empty(S * S * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(S, S, 4)
    if kind == 'pos': np.save(os.path.join(WORK, 'maps/pos.npy'), px)
    elif kind == 'nrm': np.save(os.path.join(WORK, 'maps/nrm.npy'), px[..., :3].astype(np.float16))
    elif kind == 'glow': np.save(os.path.join(WORK, 'maps/glow.npy'), (px[..., 0] > 0.5))
    else:
        rgb = np.clip(px[::-1, :, :3], 0, 1) ** (1 / 2.2)
        np.save(os.path.join(WORK, 'maps/base.npy'), (rgb * 255).astype(np.uint8))  # 上が上の向き、sRGB
    print(kind, 'cover', float((px[..., 3] > 0).mean()), flush=True)
    # 元に戻す（次の焼き込みのため）
    for m in MATS:
        nt = m.node_tree
        for n in [n for n in nt.nodes if n.type in ('EMISSION', 'NEW_GEOMETRY')]: nt.nodes.remove(n)
        for n in [n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image == im]: nt.nodes.remove(n)
        for sock in SAVED.get(m.name, []): nt.links.new(sock, nt.nodes['Material Output'].inputs[0])
    bpy.data.images.remove(im)
