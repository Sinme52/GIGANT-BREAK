"""07号機 手作り版（unit07-handmade/source/uv.py）と同じ UV の付け方。
面の向きが近いところをまとめて平らに投影し、島を詰める。ボルトなどの小さい金具・外から見えない面・黒い材質は、
材質ごとの色見本（アトラスの下の帯）を共用して、絵の面積を見える装甲に回す。
hm_geo.py から UV=planar のときに呼ぶ。SC は 1 単位あたりの三面図の画素数。"""
import bpy, bmesh, math, random, time
import numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

SWZ = .012   # 色見本 1 個の大きさ（UV の下の帯に並べる）


def planar(obs, SC, black=None, ang=52):
    t0 = time.time(); CT = math.cos(math.radians(ang)); tot = sw = 0; isl = 0; ar = 0
    _v, _p = [], []
    for o in obs:
        k = len(_v); _v += [v.co.copy() for v in o.data.vertices]; _p += [[i + k for i in p.vertices] for p in o.data.polygons]
    BV = BVHTree.FromPolygons(_v, _p); RR = random.Random(1); DIRS = []
    while len(DIRS) < 40:
        q = V([RR.uniform(-1, 1) for _ in range(3)])
        if .1 < q.length < 1:
            DIRS.append(q.normalized())
    eps = 1.0 / SC   # 1 画素

    def hidden(f):
        c = f.calc_center_median(); n = f.normal
        pts = [c] if f.calc_area() * SC ** 2 < 60 else [c] + [c.lerp(v.co, .85) for v in f.verts]
        k = max(.1 * eps, min(eps, math.sqrt(f.calc_area()) * .05))
        for p in pts:
            for w in (.1 * eps, k):
                for d in DIRS:
                    if d.dot(n) <= .05:
                        continue
                    if BV.ray_cast(p + n * w, d)[0] is None:
                        return False
        return True
    # 材質の番号（全部品で通し）: 色見本の位置に使う
    allm = sorted({m.name for o in obs for m in o.data.materials if m})
    for o in obs:
        b = bmesh.new(); b.from_mesh(o.data); b.faces.ensure_lookup_table()
        L = b.loops.layers.uv.get('atlas') or b.loops.layers.uv.new('atlas')
        S = b.faces.layers.int.get('sw') or b.faces.layers.int.new('sw')
        mname = [m.name if m else '' for m in o.data.materials]
        isblack = [(mname[f.material_index] in black) if black else mname[f.material_index].endswith('_black') for f in b.faces]
        N = len(b.faces); comp = [-1] * N; small = []
        for f in b.faces:
            if comp[f.index] >= 0:
                continue
            c = len(small); st = [f]; comp[f.index] = c; lo = V((1e9,) * 3); hi = -lo
            while st:
                g = st.pop()
                for v in g.verts:
                    lo = V(map(min, lo, v.co)); hi = V(map(max, hi, v.co))
                for e in g.edges:
                    for h in e.link_faces:
                        if comp[h.index] < 0:
                            comp[h.index] = c; st.append(h)
            d = sorted((hi - lo)[:]); small.append(d[1] * SC < 6.5 or d[2] * SC < 8)
        hid = [(not small[comp[f.index]]) and not isblack[f.index] and hidden(f) for f in b.faces]
        grp = [-1] * N; n = 0
        for f in sorted(b.faces, key=lambda f: -f.calc_area()):
            a = f.calc_area(); tot += a
            if small[comp[f.index]] or isblack[f.index] or hid[f.index]:
                f[S] = 1; sw += a; continue
            if grp[f.index] >= 0:
                continue
            nn = f.normal.copy(); st = [f]; grp[f.index] = n
            x = max(f.edges, key=lambda e: e.calc_length()); x = (x.verts[1].co - x.verts[0].co); x = (x - nn * x.dot(nn)).normalized(); y = nn.cross(x)
            off = V((n % 97, n // 97)) * 40
            while st:
                g = st.pop(); g[S] = 0
                for l in g.loops:
                    l[L].uv = (l.vert.co.dot(x) + off.x, l.vert.co.dot(y) + off.y)
                for e in g.edges:
                    for h in e.link_faces:
                        if grp[h.index] < 0 and not isblack[h.index] and not hid[h.index] and not small[comp[h.index]] and h.normal.dot(nn) > CT:
                            grp[h.index] = n; st.append(h)
            n += 1
        isl += n; ar += sum(f.calc_area() for f in b.faces if f[S] == 0)
        for e in b.edges:
            q = [grp[f.index] for f in e.link_faces]; e.seam = len(set(q)) > 1
        b.to_mesh(o.data); b.free()
    print('UV islands', isl, 'swatch share', round(sw / max(tot, 1e-9), 3), round(time.time() - t0), 's', flush=True)
    # 島を詰める（色見本の面は選ばない）
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.context.scene.tool_settings.use_uv_select_sync = False
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    for o in obs:
        b = bmesh.from_edit_mesh(o.data); S = b.faces.layers.int['sw']; L = b.loops.layers.uv['atlas']
        for f in b.faces:
            f.select_set(f[S] == 0)
            for l in f.loops:
                l[L].select = f[S] == 0; l[L].select_edge = f[S] == 0
        bmesh.update_edit_mesh(o.data)
    bpy.ops.uv.pack_islands(udim_source='CLOSEST_UDIM', rotate=True, rotate_method='ANY', scale=True, margin_method='FRACTION', margin=.0005, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    A = 0
    for o in obs:
        me = o.data; nl = len(me.loops); npoly = len(me.polygons)
        uv = np.empty(nl * 2, np.float32); me.uv_layers['atlas'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
        sf = np.empty(npoly, np.int32); me.attributes['sw'].data.foreach_get('value', sf)
        mi = np.empty(npoly, np.int32); me.polygons.foreach_get('material_index', mi)
        gm = np.array([allm.index(m.name) if m else 0 for m in me.materials] or [0], np.int32)[mi]
        st = np.empty(npoly, np.int32); me.polygons.foreach_get('loop_start', st); lt = np.empty(npoly, np.int32); me.polygons.foreach_get('loop_total', lt)
        uv *= np.array([1, 1 - SWZ]); uv[:, 1] += SWZ
        fl = np.repeat(np.arange(npoly), lt); k = sf[fl] == 1; j = np.arange(nl) - st[fl]; th = 2 * np.pi * j / lt[fl]
        uv[k, 0] = ((gm[fl][k] + .5) * SWZ * 1.2) + np.cos(th[k]) * SWZ * .25; uv[k, 1] = SWZ * .45 + np.sin(th[k]) * SWZ * .25
        x = uv[:, 0]; y = uv[:, 1]
        for p in np.unique(lt):
            ii = st[(lt == p) & (sf == 0)][:, None] + np.arange(p); X, Y = x[ii], y[ii]
            A += np.abs((X * np.roll(Y, -1, 1) - np.roll(X, -1, 1) * Y).sum(1) / 2).sum()
        me.uv_layers['atlas'].data.foreach_set('uv', uv.ravel())
    print('UV cover', round(A, 3), 'texel per drawing px at 4096', round(4096 * math.sqrt(A / (ar * SC ** 2)), 2), round(time.time() - t0), 's', flush=True)
