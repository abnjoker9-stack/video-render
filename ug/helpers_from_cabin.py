# ------------------------------------------------------------------ helpers
def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)
def link(o, coll=None): (coll or sc.collection).objects.link(o); return o
def new_obj(name, me, coll=None): return link(bpy.data.objects.new(name, me), coll)
def mesh_from_bm(name, bm, mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    return me
def bm_box(bm, c, s, mi=0, rot=None):
    r = bmesh.ops.create_cube(bm, size=1.0); vs = r["verts"]
    M_ = Matrix.Translation(Vector(c))
    if rot is not None: M_ = M_ @ rot.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M_ @ Matrix.Diagonal((s[0], s[1], s[2], 1)), verts=vs)
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi
    return vs
def bm_cyl(bm, c, r, h, mi=0, seg=16, r2=None, rot=None, smooth=True):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    vs = res["verts"]; M_ = Matrix.Translation(Vector(c))
    if rot is not None: M_ = M_ @ rot.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M_, verts=vs)
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi; f.smooth = smooth
    return vs
def bm_sphere(bm, c, r, mi=0, sub=1, sc_=(1, 1, 1)):
    res = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r); vs = res["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(c)) @ Matrix.Diagonal((*sc_, 1)), verts=vs)
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi; f.smooth = True
    return vs
def smooth_all(me):
    for p in me.polygons: p.use_smooth = True
    return me

def img(name, colorspace="sRGB"):
    p = os.path.join(TEX, name); im = bpy.data.images.load(p, check_existing=True)
    im.colorspace_settings.name = colorspace; return im
def pbr(name, tex, uvscale=1.0, tint=None, rough_mul=1.0, bump=1.0, rnd_attr=None, var=0.0, hsv=None, nrm_str=1.0):
    """image-texture PBR material (Poly Haven 1k diff/nor_gl/rough). Optional per-piece variation via attribute."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (uvscale, uvscale, 1)
    L.new(tc.outputs["UV"], mp.inputs["Vector"])
    d = N.new("ShaderNodeTexImage"); d.image = img(tex + "_diff_1k.jpg"); L.new(mp.outputs[0], d.inputs[0])
    col = d.outputs["Color"]
    if hsv:
        hn = N.new("ShaderNodeHueSaturation"); hn.inputs["Hue"].default_value, hn.inputs["Saturation"].default_value, hn.inputs["Value"].default_value = hsv
        L.new(col, hn.inputs["Color"]); col = hn.outputs[0]
    if tint:
        mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1.0
        L.new(col, mx.inputs[6]); mx.inputs[7].default_value = (*srgb(tint), 1); col = mx.outputs[2]
    if rnd_attr:
        at = N.new("ShaderNodeAttribute"); at.attribute_name = rnd_attr
        mr = N.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 1 - var; mr.inputs["To Max"].default_value = 1 + var
        L.new(at.outputs["Fac"], mr.inputs["Value"])
        mx2 = N.new("ShaderNodeMix"); mx2.data_type = 'RGBA'; mx2.blend_type = 'MULTIPLY'; mx2.inputs[0].default_value = 1.0
        cmb = N.new("ShaderNodeCombineXYZ"); L.new(mr.outputs[0], cmb.inputs[0]); L.new(mr.outputs[0], cmb.inputs[1]); L.new(mr.outputs[0], cmb.inputs[2])
        L.new(col, mx2.inputs[6]); L.new(cmb.outputs[0], mx2.inputs[7]); col = mx2.outputs[2]
    L.new(col, b.inputs["Base Color"])
    r = N.new("ShaderNodeTexImage"); r.image = img(tex + "_rough_1k.jpg", "Non-Color"); L.new(mp.outputs[0], r.inputs[0])
    rm = N.new("ShaderNodeMath"); rm.operation = 'MULTIPLY'; rm.inputs[1].default_value = rough_mul; rm.use_clamp = True
    L.new(r.outputs["Color"], rm.inputs[0]); L.new(rm.outputs[0], b.inputs["Roughness"])
    n = N.new("ShaderNodeTexImage"); n.image = img(tex + "_nor_gl_1k.jpg", "Non-Color"); L.new(mp.outputs[0], n.inputs[0])
    nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = nrm_str
    L.new(n.outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs[0], b.inputs["Normal"])
    return m
def flat(name, hexc, rough=0.5, metal=0.0, coat=0.0, emit=None, trans=0.0, ior=1.45, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*srgb(hexc), 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat: b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.08
    if trans: b.inputs["Transmission Weight"].default_value = trans; b.inputs["IOR"].default_value = ior
    if alpha < 1: b.inputs["Alpha"].default_value = alpha
    return m
def vcol_mat(name, rough=0.6, sss=0.0):
    """colour from per-point attribute 'col' (flowers/bushes)"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "col"; nt.links.new(at.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if sss: b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Radius"].default_value = (0.3, 0.2, 0.1)
    return m
def light_mat(name, base, emc, strength=6.0):
    """emission scaled by OBJECT custom property 'light' (0..1) - keyframe obj['light'] in Stage 3"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]; b.inputs["Base Color"].default_value = (*srgb(base), 1); b.inputs["Roughness"].default_value = 0.7
    b.inputs["Emission Color"].default_value = (*srgb(emc), 1)
    at = N.new("ShaderNodeAttribute"); at.attribute_type = 'OBJECT'; at.attribute_name = "light"
    mm = N.new("ShaderNodeMath"); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = strength
    L.new(at.outputs["Fac"], mm.inputs[0]); L.new(mm.outputs[0], b.inputs["Emission Strength"])
    return m

# ------------------------------------------------------------------ Geometry Nodes: BuildReveal
def make_reveal_group():
    g = bpy.data.node_groups.new("BuildReveal", 'GeometryNodeTree')
    it = g.interface
    it.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    s_p = it.new_socket("Placed", in_out='INPUT', socket_type='NodeSocketFloat'); s_p.default_value = 1e6
    s_r = it.new_socket("Ramp", in_out='INPUT', socket_type='NodeSocketFloat'); s_r.default_value = 1.0
    s_d = it.new_socket("Drop", in_out='INPUT', socket_type='NodeSocketFloat'); s_d.default_value = 0.6
    s_s = it.new_socket("Scale From", in_out='INPUT', socket_type='NodeSocketFloat'); s_s.default_value = 0.85
    it.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = g.nodes; L = g.links
    gi = N.new("NodeGroupInput"); go = N.new("NodeGroupOutput")
    ordn = N.new("GeometryNodeInputNamedAttribute"); ordn.data_type = 'FLOAT'; ordn.inputs["Name"].default_value = "order"
    piv = N.new("GeometryNodeInputNamedAttribute"); piv.data_type = 'FLOAT_VECTOR'; piv.inputs["Name"].default_value = "piv"
    k = N.new("ShaderNodeMath"); k.operation = 'SUBTRACT'; L.new(gi.outputs["Placed"], k.inputs[0]); L.new(ordn.outputs["Attribute"], k.inputs[1])
    cmp = N.new("FunctionNodeCompare"); cmp.data_type = 'FLOAT'; cmp.operation = 'LESS_EQUAL'
    L.new(k.outputs[0], cmp.inputs[0]); cmp.inputs[1].default_value = 0.0
    dele = N.new("GeometryNodeDeleteGeometry"); dele.domain = 'POINT'
    L.new(gi.outputs["Geometry"], dele.inputs["Geometry"]); L.new(cmp.outputs[0], dele.inputs["Selection"])
    f = N.new("ShaderNodeMath"); f.operation = 'DIVIDE'; f.use_clamp = True; L.new(k.outputs[0], f.inputs[0]); L.new(gi.outputs["Ramp"], f.inputs[1])
    e = N.new("ShaderNodeMapRange"); e.interpolation_type = 'SMOOTHERSTEP'; L.new(f.outputs[0], e.inputs["Value"])
    # scale = lerp(ScaleFrom, 1, e)
    sm = N.new("ShaderNodeMapRange"); L.new(e.outputs[0], sm.inputs["Value"]); L.new(gi.outputs["Scale From"], sm.inputs["To Min"])
    pos = N.new("GeometryNodeInputPosition")
    rel = N.new("ShaderNodeVectorMath"); rel.operation = 'SUBTRACT'; L.new(pos.outputs[0], rel.inputs[0]); L.new(piv.outputs["Attribute"], rel.inputs[1])
    rs = N.new("ShaderNodeVectorMath"); rs.operation = 'SCALE'; L.new(rel.outputs[0], rs.inputs[0]); L.new(sm.outputs[0], rs.inputs["Scale"])
    inv = N.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(e.outputs[0], inv.inputs[1])
    dz = N.new("ShaderNodeMath"); dz.operation = 'MULTIPLY'; L.new(inv.outputs[0], dz.inputs[0]); L.new(gi.outputs["Drop"], dz.inputs[1])
    cz = N.new("ShaderNodeCombineXYZ"); L.new(dz.outputs[0], cz.inputs["Z"])
    a1 = N.new("ShaderNodeVectorMath"); a1.operation = 'ADD'; L.new(piv.outputs["Attribute"], a1.inputs[0]); L.new(rs.outputs[0], a1.inputs[1])
    a2 = N.new("ShaderNodeVectorMath"); a2.operation = 'ADD'; L.new(a1.outputs[0], a2.inputs[0]); L.new(cz.outputs[0], a2.inputs[1])
    sp = N.new("GeometryNodeSetPosition"); L.new(dele.outputs[0], sp.inputs["Geometry"]); L.new(a2.outputs[0], sp.inputs["Position"])
    L.new(sp.outputs[0], go.inputs["Geometry"])
    return g
REVEAL = make_reveal_group()
SOCK = {it.name: it.identifier for it in REVEAL.interface.items_tree if getattr(it, "in_out", "") == 'INPUT'}
META = {"objects": {}}
def add_reveal(o, pieces, rows, ramp=1.0, drop=0.6, scale_from=0.85):
    md = o.modifiers.new("Reveal", 'NODES'); md.node_group = REVEAL
    md[SOCK["Ramp"]] = ramp; md[SOCK["Drop"]] = drop; md[SOCK["Scale From"]] = scale_from; md[SOCK["Placed"]] = 1e6
    o["pieces"] = len(pieces)
    META["objects"][o.name] = dict(pieces=len(pieces), rows=rows, socket_placed=SOCK["Placed"],
                                   centers=[[round(c, 3) for c in p["c"]] + [round(p.get("yaw", 0), 3), p["order"]] for p in pieces])  # x,y,z,yaw,order
def set_placed(o, n): o.modifiers["Reveal"][SOCK["Placed"]] = float(n)
def set_row_progress(o, rp):
    """rp = rows completed as float (2.5 = two rows + half of row 3)"""
    rows = META["objects"][o.name]["rows"]
    if rp <= 0: set_placed(o, -1); return
    i = min(int(rp), len(rows) - 1) if rp < len(rows) else len(rows) - 1
    if rp >= len(rows): set_placed(o, 1e6); return
    a, b = rows[i][1], rows[i][2]; set_placed(o, a + (b - a) * (rp - int(rp)))

class Pieces:
    """loose pieces, each built in its own temp bmesh (keeps vertex order exact), with point attrs:
    order, row, idx, piv, rnd (+ optional col)"""
    def __init__(s): s.attr = {}; s.pieces = []; s.rows = {}; s.V = []; s.F = []; s.FM = []; s.FS = []; s.FUV = []; s.bm = None
    def start(s): s.bm = bmesh.new(); s.uv = s.bm.loops.layers.uv.new("UVMap")
    def finish(s, order, row, center, yaw=0.0, col=None, rnd=None):
        bm = s.bm; bm.verts.index_update(); base = len(s.V); nv = len(bm.verts)
        s.V.extend(v.co[:] for v in bm.verts)
        for f in bm.faces:
            s.F.append([base + v.index for v in f.verts]); s.FM.append(f.material_index); s.FS.append(f.smooth)
            s.FUV.extend(l[s.uv].uv[:] for l in f.loops)
        bm.free(); s.bm = None
        idx = len(s.pieces); rv = random.random() if rnd is None else rnd
        A = s.attr
        A.setdefault("order", []).extend([order] * nv); A.setdefault("row", []).extend([row] * nv)
        A.setdefault("idx", []).extend([idx] * nv); A.setdefault("piv", []).extend([tuple(center)] * nv)
        A.setdefault("rnd", []).extend([rv] * nv)
        if col is not None: A.setdefault("col", []).extend([tuple(col) + (1.0,)] * nv)
        s.pieces.append(dict(order=order, row=row, c=tuple(center), yaw=yaw))
        r = s.rows.setdefault(row, [row, order, order + 1]); r[1] = min(r[1], order); r[2] = max(r[2], order + 1)
    def build(s, name, mats, coll=None, smooth=False):
        me = bpy.data.meshes.new(name); me.from_pydata(s.V, [], s.F)
        me.polygons.foreach_set("material_index", s.FM); me.polygons.foreach_set("use_smooth", [True] * len(s.FS) if smooth else s.FS)
        uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", [x for t in s.FUV for x in t])
        for m in mats: me.materials.append(m)
        for k, v in s.attr.items():
            if k == "piv": a = me.attributes.new(k, 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set("vector", [x for t in v for x in t])
            elif k == "col": a = me.attributes.new(k, 'FLOAT_COLOR', 'POINT'); a.data.foreach_set("color", [x for t in v for x in t])
            elif k in ("row", "idx"): a = me.attributes.new(k, 'INT', 'POINT'); a.data.foreach_set("value", v)
            else: a = me.attributes.new(k, 'FLOAT', 'POINT'); a.data.foreach_set("value", v)
        me.validate(); me.update()
        return new_obj(name, me, coll)
    def rowlist(s): return [s.rows[k] for k in sorted(s.rows)]

