"""FURNISH THE EMPTY ROOM (SaW Short) - stylized miniature cut-away diorama room, built only with code (Blender 4.3.2 Cycles).
blender -b -P dream.py -- choice OUT.png   empty room, chibi in the corner looking up at 5 floating sofas (warm day beam)
blender -b -P dream.py -- night  OUT.png   finished room at night, chibi asleep on the cloud sofa, mushroom lamp, moonlight
env: RX RY SAMP + look knobs (see E(...) calls)"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, Euler, Quaternion, noise
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "..", "ug")          # CC0 Poly Haven wood textures already in the repo
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["choice"]
MODE = argv[0]; ARG = argv[1] if len(argv) > 1 else ""
SAMP = int(os.environ.get("SAMP", "64")); RX, RY = int(os.environ.get("RX", "540")), int(os.environ.get("RY", "960"))
def E(k, d): return float(os.environ.get(k, d))
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
exec(open(os.path.join(TEX, "helpers_from_cabin.py")).read())
M = {}
def rnd(a, b): return random.uniform(a, b)
def basis(X, Y, Z): return Matrix((X, Y, Z)).transposed().to_4x4()
def nodes(m): return m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
def sgn(x): return 1.0 if x >= 0 else -1.0

# ====================================================================== GEOMETRY HELPERS
def _catmull(pts, n_per=6):
    P = [Vector(p) for p in pts]
    if len(P) < 3: return [P[0].lerp(P[-1], i / (n_per * 2)) for i in range(n_per * 2 + 1)]
    Q = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for k in range(n_per):
            t = k / n_per; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1]); return out
def bm_tube(bm, pts, radii, mi=0, seg=12, n_per=6, cap=True, closed=False):
    """smooth swept tube along a Catmull-Rom path, rounded caps (or a closed ring)"""
    if closed:
        P = [Vector(p) for p in pts]; path = _catmull(P[-2:] + P + P[:2], n_per)[2 * n_per:-2 * n_per]
    else: path = _catmull(pts, n_per)
    n = len(path)
    if callable(radii): rf = radii
    else:
        R_ = list(radii) if isinstance(radii, (list, tuple)) else [radii, radii]
        def rf(t, R_=R_):
            x = t * (len(R_) - 1); i = min(int(x), len(R_) - 2); f = x - i; return R_[i] * (1 - f) + R_[i + 1] * f
    if closed: T = [(path[(i + 1) % n] - path[i - 1]).normalized() for i in range(n)]
    else: T = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
    up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    X = up.cross(T[0]).normalized(); frames = []
    for i in range(n):
        if i:
            X = X - T[i] * X.dot(T[i]); X = X.normalized() if X.length > 1e-6 else frames[-1][0]
        frames.append((X, T[i].cross(X).normalized()))
    def ring(c, X_, Y_, r): return [bm.verts.new(c + (X_ * math.cos(a) + Y_ * math.sin(a)) * r) for a in [j / seg * 6.283185 for j in range(seg)]]
    def stitch(ra, rb):
        for j in range(seg):
            f = bm.faces.new((ra[j], ra[(j + 1) % seg], rb[(j + 1) % seg], rb[j])); f.material_index = mi; f.smooth = True
    rings = [ring(path[i], *frames[i], max(1e-4, rf(i / max(1, n - 1)))) for i in range(n)]
    for ra, rb in zip(rings, rings[1:]): stitch(ra, rb)
    if closed: stitch(rings[-1], rings[0]); return
    for i, s in ((0, -1), (n - 1, 1)):
        X_, Y_ = frames[i]; r0 = max(1e-4, rf(i / max(1, n - 1))); chain = [rings[i]]
        if cap:
            for k in (1, 2, 3):
                a = k / 4 * math.pi / 2; chain.append(ring(path[i] + T[i] * s * r0 * math.sin(a), X_, Y_, r0 * math.cos(a)))
        for ra, rb in zip(chain, chain[1:]):
            if s > 0: stitch(ra, rb)
            else: stitch(rb, ra)
        tip = bm.verts.new(path[i] + T[i] * s * (r0 if cap else 0)); last = chain[-1]
        for j in range(seg):
            f = bm.faces.new((last[j], last[(j + 1) % seg], tip) if s > 0 else (last[(j + 1) % seg], last[j], tip)); f.material_index = mi; f.smooth = True
_TPL = {}
def _tpl(sub):
    if sub not in _TPL:
        b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1.0); b.verts.index_update()
        _TPL[sub] = ([v.co.copy() for v in b.verts], [[v.index for v in f.verts] for f in b.faces]); b.free()
    return _TPL[sub]
def fsphere(bm, c, r, mi=0, sub=3, sc_=(1, 1, 1), rot=None, warp=None):
    co, fs = _tpl(sub); c = Vector(c); vs = []
    R = rot.to_matrix() if rot is not None else None
    for p in co:
        q = Vector((p.x * sc_[0], p.y * sc_[1], p.z * sc_[2])) * r
        if warp: q = warp(q)
        if R is not None: q = R @ q
        vs.append(bm.verts.new(c + q))
    for f in fs:
        ff = bm.faces.new([vs[i] for i in f]); ff.smooth = True; ff.material_index = mi
    return vs
_RB = {}
def _rbt(cuts):
    if cuts not in _RB:
        b = bmesh.new(); bmesh.ops.create_cube(b, size=2.0)
        bmesh.ops.subdivide_edges(b, edges=b.edges[:], cuts=cuts, use_grid_fill=True); b.verts.index_update()
        _RB[cuts] = ([v.co.normalized() for v in b.verts], [[v.index for v in f.verts] for f in b.faces]); b.free()
    return _RB[cuts]
def rbox(bm, c, size, r, mi=0, rot=None, cuts=6, puff=0.0):
    """rounded box (cube-sphere corners), size = full extents"""
    co, fs = _rbt(cuts); h = Vector(size) * 0.5; r = min(r, min(h) * 0.98); c = Vector(c)
    R = rot.to_matrix() if rot is not None else None; vs = []
    for d in co:
        p = d * r + Vector((sgn(d.x) * (h.x - r), sgn(d.y) * (h.y - r), sgn(d.z) * (h.z - r)))
        if R is not None: p = R @ p
        vs.append(bm.verts.new(c + p))
    for f in fs:
        ff = bm.faces.new([vs[i] for i in f]); ff.smooth = True; ff.material_index = mi
    return vs
def bm_obox(bm, a, b, w, h, mi=0):
    a, b = Vector(a), Vector(b); Z = b - a; Lz = Z.length; Z.normalize()
    up = Vector((0, 0, 1)) if abs(Z.z) < 0.95 else Vector((1, 0, 0))
    X = up.cross(Z).normalized(); Y = Z.cross(X)
    rr = bmesh.ops.create_cube(bm, size=1.0); vs = rr["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ basis(X, Y, Z) @ Matrix.Diagonal((w, h, Lz, 1)), verts=vs)
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi
    return vs
def box_uv(o, scale=1.0):
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            co = lp.vert.co
            lp[uv].uv = (co.x * scale, co.y * scale) if ax == 2 else ((co.x * scale, co.z * scale) if ax == 1 else (co.y * scale, co.z * scale))
    bm.to_mesh(me); bm.free()
def mk(name, bm, mats, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    o = new_obj(name, mesh_from_bm(name, bm, mats)); o.location = Vector(loc); o.rotation_euler = Euler(rot)
    if parent: o.parent = parent
    return o
def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = Vector(loc); o.rotation_euler = Euler(rot)
    if parent: o.parent = parent
    return o
def mball(name, elems, mats, res=0.035, thresh=0.6):
    """elems: (center, radius) soft blobs -> one smooth mesh"""
    mb = bpy.data.metaballs.new(name + "MB"); mb.resolution = res; mb.render_resolution = res; mb.threshold = thresh
    for c, r in elems:
        e = mb.elements.new(); e.type = 'BALL'; e.co = Vector(c); e.radius = r; e.stiffness = 2.0
    o = bpy.data.objects.new("tmp" + name, mb); sc.collection.objects.link(o); bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o); bpy.data.metaballs.remove(mb); me.name = name
    for p in me.polygons: p.use_smooth = True
    for m in mats: me.materials.append(m)
    return new_obj(name, me)

# ====================================================================== MATERIALS
def fabric(name, hexc, rough=0.8, sheen=0.9, bump=0.15, scale=60.0, coat=0.0, sss=0.0):
    m = flat(name, hexc, rough, coat=coat); N, L, b = nodes(m)
    b.inputs["Sheen Weight"].default_value = sheen; b.inputs["Sheen Roughness"].default_value = 0.35; b.inputs["Sheen Tint"].default_value = (1, 1, 1, 1)
    if sss: b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Radius"].default_value = (1.0, 0.8, 0.7); b.inputs["Subsurface Scale"].default_value = 0.05
    if bump:
        tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 4
        L.new(tc.outputs["Object"], nz.inputs["Vector"]); bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.01
        L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
def emit_mat(name, hexc, strength, base=None):
    m = flat(name, base or hexc, 0.5); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*srgb(hexc), 1); b.inputs["Emission Strength"].default_value = strength; return m
def mat_noise(name, cols, scale=4.0, rough=0.9, bump=0.0, coords="Object"):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 3.0
    L.new(tc.outputs[coords], nz.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.3; e[0].color = (*srgb(cols[0]), 1); e[1].position = 0.7; e[1].color = (*srgb(cols[-1]), 1)
    for i, c in enumerate(cols[1:-1]): e.new(0.3 + 0.4 * (i + 1) / (len(cols) - 1)).color = (*srgb(c), 1)
    L.new(nz.outputs["Fac"], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough
    if bump:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
def camonly(o):
    for a in ("visible_diffuse", "visible_glossy", "visible_shadow", "visible_transmission", "visible_volume_scatter"): setattr(o, a, False)
    return o

M["wall"] = mat_noise("wall", ["eddcc6", "f3e6d2", "efdfca"], scale=3.0, rough=0.85)
M["trim"] = flat("trim", "f8f3ea", 0.45)
M["base"] = flat("platform", "f4ede2", 0.5)
M["floor"] = pbr("floor_wood", "fine_grained_wood", uvscale=0.35, tint="f8d6a8", rough_mul=0.7, rnd_attr="rnd", var=0.12, hsv=(0.5, E("FLSAT", "0.8"), E("FLVAL", "2.1")))
M["table"] = pbr("table_wood", "fine_grained_wood", uvscale=0.12, tint="b8763f", rough_mul=0.7)
_tn = M["table"].node_tree; _tb = _tn.nodes["Principled BSDF"]; _src = _tb.inputs["Base Color"].links[0].from_socket
_tc = _tn.nodes.new("ShaderNodeTexCoord"); _vl = _tn.nodes.new("ShaderNodeVectorMath"); _vl.operation = 'LENGTH'; _tn.links.new(_tc.outputs["Object"], _vl.inputs[0])
_mr = _tn.nodes.new("ShaderNodeMapRange"); _mr.inputs["From Min"].default_value = E("TFADE0", "5.5"); _mr.inputs["From Max"].default_value = E("TFADE1", "13"); _mr.inputs["To Min"].default_value = 1.0; _mr.inputs["To Max"].default_value = 0.03
_tn.links.new(_vl.outputs["Value"], _mr.inputs["Value"])
_mx = _tn.nodes.new("ShaderNodeMix"); _mx.data_type = 'RGBA'; _mx.blend_type = 'MULTIPLY'; _mx.inputs[0].default_value = 1.0
_tn.links.new(_src, _mx.inputs[6]); _tn.links.new(_mr.outputs[0], _mx.inputs[7]); _tn.links.new(_mx.outputs[2], _tb.inputs["Base Color"])
M["pink"] = fabric("velvet_pink", "e48aa6", 0.75, 1.0)
M["mint"] = fabric("velvet_mint", "93d6b8", 0.75, 0.9)
M["leather"] = flat("leather", "8a4a26", 0.36, coat=0.35); _lb = M["leather"].node_tree.nodes["Principled BSDF"]
M["leather_d"] = flat("leather_btn", "4e2814", 0.4, coat=0.4)
M["cloud"] = fabric("cloud", "fbf8f4", 0.85, 1.0, bump=0.35, scale=25, sss=0.25)
_cb = M["cloud"].node_tree.nodes["Principled BSDF"]; _cb.inputs["Emission Color"].default_value = (*srgb("ffe6b8"), 1); _cb.inputs["Emission Strength"].default_value = E("CGLOW", "0.35") if MODE == "choice" else 0.0
M["yellow"] = fabric("fabric_yellow", "f0bd3e", 0.8, 0.6, bump=0.25, scale=90)
M["yellow_d"] = flat("yellow_btn", "c98f1c", 0.5)
M["wood_leg"] = flat("leg_wood", "9b6236", 0.45, coat=0.2)
M["gold"] = flat("gold", "e2b45c", 0.25, metal=1.0)
M["skin"] = flat("skin", "f6cdb6", 0.45); _sb = M["skin"].node_tree.nodes["Principled BSDF"]
_sb.inputs["Subsurface Weight"].default_value = 0.2; _sb.inputs["Subsurface Radius"].default_value = (1.0, 0.4, 0.25); _sb.inputs["Subsurface Scale"].default_value = 0.06
M["blush"] = flat("blush", "f39a9a", 0.5)
M["hoodie"] = fabric("hoodie", "f1e4c8", 0.85, 0.5, bump=0.2, scale=120)
M["hoodie_d"] = fabric("hoodie_dark", "e2d1ae", 0.85, 0.4, bump=0.2, scale=120)
M["pants"] = flat("pants", "3d2b24", 0.7)
M["shoe"] = flat("shoe", "f5f1ea", 0.5)
M["dark"] = flat("mouth", "7a2c2c", 0.4)
M["brow"] = flat("brow", "8a5a3a", 0.6)
M["lash"] = flat("lash", "2a1810", 0.5)
M["glint"] = emit_mat("glint", "ffffff", E("EGLINT", "6"))
M["spark"] = emit_mat("spark", "fff0c8", E("SPARK", "18"))
M["tweezer"] = flat("tweezer", "f39ab8", 0.22, metal=0.6, coat=0.6)
def eye_mat(name, ew, eh):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sp.inputs[0])
    dx = N.new("ShaderNodeMath"); dx.operation = 'DIVIDE'; L.new(sp.outputs["X"], dx.inputs[0]); dx.inputs[1].default_value = ew
    dz = N.new("ShaderNodeMath"); dz.operation = 'DIVIDE'; L.new(sp.outputs["Z"], dz.inputs[0]); dz.inputs[1].default_value = eh
    dz2 = N.new("ShaderNodeMath"); dz2.operation = 'ADD'; L.new(dz.outputs[0], dz2.inputs[0]); dz2.inputs[1].default_value = 0.1
    cx = N.new("ShaderNodeCombineXYZ"); L.new(dx.outputs[0], cx.inputs["X"]); L.new(dz2.outputs[0], cx.inputs["Y"])
    ln = N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; L.new(cx.outputs[0], ln.inputs[0])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.0; e[0].color = (*srgb("060303"), 1); e[1].position = 0.97; e[1].color = (*srgb("140906"), 1)
    e.new(0.34).color = (*srgb("080404"), 1); e.new(0.42).color = (*srgb("5a3216"), 1); e.new(0.62).color = (*srgb("a8702e"), 1); e.new(0.8).color = (*srgb("2a160a"), 1)
    L.new(ln.outputs["Value"], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.1; b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.02; b.inputs["Specular IOR Level"].default_value = 0.7
    return m

# ====================================================================== ROOM DIORAMA
S = 2.5            # half size of the floor (inner)
WT = 0.22          # wall thickness
WH = E("WH", "4.2")
WX0, WX1, WZ0, WZ1 = -0.1, 2.15, 0.85, 3.55     # window hole in the back wall (y=+S)
def build_room():
    # table
    bm = bmesh.new(); bm_box(bm, (0, 0, -0.55), (70, 70, 0.4)); o = mk("table", bm, [M["table"]]); box_uv(o, 1.0)
    # platform base
    bm = bmesh.new(); rbox(bm, (0.0, 0.0, -0.2), (2 * S + 2 * WT + 0.16, 2 * S + 2 * WT + 0.16, 0.3), 0.04); mk("platform", bm, [M["base"]])
    # floor planks (run along x), tiny gaps
    bm = bmesh.new(); pw = 0.5; n = int(2 * S / pw); rv = []
    for i in range(n):
        y0 = -S + i * pw; xs = [-S]; x = -S + rnd(0.8, 2.6)
        while x < S - 0.5: xs.append(x); x += rnd(1.8, 3.2)
        xs.append(S)
        for a, b_ in zip(xs, xs[1:]):
            vs = bm_box(bm, ((a + b_) / 2, y0 + pw / 2, -0.03), (b_ - a - 0.012, pw - 0.014, 0.06)); r_ = random.random(); rv += [r_] * len(vs)
    o = mk("floor", bm, [M["floor"]]); box_uv(o, 1.0)
    a_ = o.data.attributes.new("rnd", 'FLOAT', 'POINT'); a_.data.foreach_set("value", rv)
    # walls
    bm = bmesh.new()
    bm_box(bm, (-S - WT / 2, 0, WH / 2), (WT, 2 * S + 2 * WT, WH))                        # left wall (x=-S)
    yb = S + WT / 2
    bm_box(bm, ((-S + WX0) / 2, yb, WH / 2), (WX0 + S, WT, WH))                          # back wall pieces around the window
    bm_box(bm, ((WX1 + S + WT) / 2, yb, WH / 2), (S + WT - WX1, WT, WH))
    bm_box(bm, ((WX0 + WX1) / 2, yb, WZ0 / 2), (WX1 - WX0, WT, WZ0))
    bm_box(bm, ((WX0 + WX1) / 2, yb, (WZ1 + WH) / 2), (WX1 - WX0, WT, WH - WZ1))
    mk("walls", bm, [M["wall"]])
    # trims: baseboards, top caps, window frame + mullions + sill
    bm = bmesh.new()
    bm_box(bm, (-S + 0.02, 0, 0.09), (0.05, 2 * S, 0.18)); bm_box(bm, (0, S - 0.02, 0.09), (2 * S, 0.05, 0.18))
    bm_box(bm, (-S - WT / 2, 0, WH + 0.03), (WT + 0.06, 2 * S + 2 * WT + 0.06, 0.06)); bm_box(bm, (0, yb, WH + 0.03), (2 * S + 2 * WT + 0.06, WT + 0.06, 0.06))
    fw = 0.09
    for x in (WX0 + fw / 2, WX1 - fw / 2, (WX0 + WX1) / 2): bm_box(bm, (x, yb, (WZ0 + WZ1) / 2), (fw if x != (WX0 + WX1) / 2 else 0.06, WT + 0.06, WZ1 - WZ0))
    for z in (WZ0 + fw / 2, WZ1 - fw / 2): bm_box(bm, ((WX0 + WX1) / 2, yb, z), (WX1 - WX0, WT + 0.06, fw))
    for x in ((WX0 + (WX0 + WX1) / 2) / 2, ((WX0 + WX1) / 2 + WX1) / 2): bm_box(bm, (x, yb, (WZ0 + WZ1) / 2), (0.035, 0.05, WZ1 - WZ0))
    for k in (1, 2, 3): bm_box(bm, ((WX0 + WX1) / 2, yb, WZ0 + (WZ1 - WZ0) * k / 4), (WX1 - WX0, 0.05, 0.035))
    bm_box(bm, ((WX0 + WX1) / 2, S - 0.06, WZ0 - 0.03), (WX1 - WX0 + 0.25, 0.2, 0.06))
    mk("trims", bm, [M["trim"]])

def window_card(cols, strength, moon=False):
    """what you see through the window: soft gradient card (camera only, does not light the scene)"""
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in ((-1.6, 3.0, -0.4), (2.6, 3.0, -0.4), (2.6, 3.0, 4.1), (-1.6, 3.0, 4.1))]; bm.faces.new(vs)
    m = bpy.data.materials.new("window_card"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; N.remove(N["Principled BSDF"])
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], sp.inputs[0])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = cols[0][0]; e[0].color = (*srgb(cols[0][1]), 1); e[1].position = cols[-1][0]; e[1].color = (*srgb(cols[-1][1]), 1)
    for p_, h_ in cols[1:-1]: e.new(p_).color = (*srgb(h_), 1)
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; L.new(tc.outputs["Generated"], nz.inputs["Vector"])
    ad = N.new("ShaderNodeMath"); ad.operation = 'MULTIPLY_ADD'; L.new(nz.outputs["Fac"], ad.inputs[0]); ad.inputs[1].default_value = 0.12; L.new(sp.outputs["Z"], ad.inputs[2])
    L.new(ad.outputs[0], cr.inputs[0]); em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = strength
    L.new(cr.outputs[0], em.inputs["Color"]); L.new(em.outputs[0], N["Material Output"].inputs["Surface"])
    camonly(mk("window_card", bm, [m]))
    if moon:
        bm = bmesh.new(); fsphere(bm, (0, 0, 0), 0.32, sub=3, sc_=(1, 0.05, 1)); camonly(mk("moon", bm, [emit_mat("moon", "fff4d8", E("MOONE", "8"))], loc=(E("MOONX", "0.55"), 2.97, E("MOONZ", "2.85"))))

def backdrop(cols, strength, az=45.0):
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in ((-70, 0, -12), (70, 0, -12), (70, 0, 60), (-70, 0, 60))]; bm.faces.new(vs)
    m = bpy.data.materials.new("backdrop"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; N.remove(N["Principled BSDF"])
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], sp.inputs[0])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = cols[0][0]; e[0].color = (*srgb(cols[0][1]), 1); e[1].position = cols[-1][0]; e[1].color = (*srgb(cols[-1][1]), 1)
    for p_, h_ in cols[1:-1]: e.new(p_).color = (*srgb(h_), 1)
    L.new(sp.outputs["Z"], cr.inputs[0]); em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = strength
    L.new(cr.outputs[0], em.inputs["Color"]); L.new(em.outputs[0], N["Material Output"].inputs["Surface"])
    a = math.radians(az); d = Vector((-math.sin(a), math.cos(a), 0)) * 45
    camonly(mk("backdrop", bm, [m], loc=d, rot=(0, 0, a)))

def haze(density, col="fff3e0"):
    bm = bmesh.new(); bm_box(bm, (0, 0, WH / 2), (2 * S - 0.02, 2 * S - 0.02, WH - 0.02))
    m = bpy.data.materials.new("haze"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; N.remove(N["Principled BSDF"])
    v = N.new("ShaderNodeVolumePrincipled"); v.inputs["Density"].default_value = density; v.inputs["Color"].default_value = (*srgb(col), 1)
    v.inputs["Anisotropy"].default_value = E("ANISO", "0.45"); L.new(v.outputs[0], N["Material Output"].inputs["Volume"])
    o = mk("haze", bm, [m]); o.visible_shadow = False
    return o

# ====================================================================== SOFAS (origin = floor contact, front faces -y)
def legs(bm, pts, h, r, mi, splay=0.0, r2=None):
    for (x, y) in pts:
        top = Vector((x, y, h)); bot = Vector((x + sgn(x) * splay, y + sgn(y) * splay, 0.0))
        bm_tube(bm, [bot, (bot + top) / 2, top], [r2 or r * 0.6, r * 0.8, r], mi, seg=10, n_per=2)
def sofa_pink():
    bm = bmesh.new(); W = 1.45
    rbox(bm, (0, 0, 0.3), (W, 0.78, 0.26), 0.11, 0, puff=0.15)                   # base
    rbox(bm, (0, -0.04, 0.47), (W - 0.12, 0.66, 0.16), 0.08, 0, puff=0.4)        # seat cushion
    nl = 5
    for i in range(nl):                                                           # scalloped shell back
        t = (i - (nl - 1) / 2) / ((nl - 1) / 2); x = t * (W / 2 - 0.2)
        y = 0.3 - 0.06 * t * t; h = 0.42 * (1 - 0.18 * t * t)
        fsphere(bm, (x, y, 0.62 + h * 0.5), 1.0, 0, sub=3, sc_=(0.165, 0.11, h * 0.62), rot=Euler((math.radians(-12), math.radians(-t * 14), 0)))
    for sx in (-1, 1):                                                            # rolled shell arms
        fsphere(bm, (sx * (W / 2 - 0.05), -0.02, 0.56), 1.0, 0, sub=3, sc_=(0.13, 0.38, 0.17))
    legs(bm, [(sx * (W / 2 - 0.15), sy * 0.27) for sx in (-1, 1) for sy in (-1, 1)], 0.2, 0.035, 1, splay=0.03)
    return bm, [M["pink"], M["gold"]]
def sofa_mint():
    bm = bmesh.new(); R = 0.66
    fsphere(bm, (0, 0, 0.3), 1.0, 0, sub=4, sc_=(R, R * 0.86, 0.17))              # base
    fsphere(bm, (0, -0.05, 0.45), 1.0, 0, sub=4, sc_=(R * 0.86, R * 0.72, 0.12))  # cushion
    pts = []
    for k in range(13):                                                           # round back roll (horseshoe)
        a = math.radians(-20 + k * 220 / 12) ; a = math.radians(-20) + k * math.radians(220) / 12
        pts.append(Vector((math.cos(a) * R * 0.86, math.sin(a) * R * 0.74, 0.55 + 0.17 * math.sin(a) ** 2 * (1 if math.sin(a) > 0 else 0))))
    bm_tube(bm, pts, [0.15, 0.2, 0.23, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.23, 0.2, 0.15], 0, seg=20, n_per=4)
    legs(bm, [(math.cos(a) * 0.4, math.sin(a) * 0.32) for a in (0.6, 2.54, 4.71)], 0.16, 0.035, 1, splay=0.02)
    return bm, [M["mint"], M["gold"]]
def sofa_chester():
    bm = bmesh.new(); W = 1.55
    rbox(bm, (0, 0, 0.3), (W - 0.3, 0.8, 0.3), 0.05, 0)                          # body
    rbox(bm, (0, 0.3, 0.68), (W - 0.2, 0.22, 0.5), 0.07, 0)                       # back
    for sx in (-1, 1):                                                            # rolled arms
        rbox(bm, (sx * (W / 2 - 0.13), 0, 0.38), (0.26, 0.8, 0.46), 0.07, 0)
        bm_tube(bm, [(sx * (W / 2 - 0.12), -0.42, 0.66), (sx * (W / 2 - 0.12), 0.0, 0.68), (sx * (W / 2 - 0.12), 0.4, 0.66)], 0.15, 0, seg=18, n_per=3)
    bm_tube(bm, [(-W / 2 + 0.12, 0.38, 0.94), (0, 0.39, 0.95), (W / 2 - 0.12, 0.38, 0.94)], 0.12, 0, seg=18, n_per=4)   # rolled top rail
    for sx in (-1, 1): rbox(bm, (sx * 0.3, -0.06, 0.5), (0.58, 0.64, 0.14), 0.06, 0, puff=0.35)   # seat cushions
    for row, z in enumerate((0.6, 0.76, 0.9)):                                    # tufting buttons
        nx = 6 if row % 2 == 0 else 5
        for i in range(nx):
            x = (i - (nx - 1) / 2) * 0.21
            fsphere(bm, (x, 0.185, z), 0.022, 1, sub=2)
    legs(bm, [(sx * (W / 2 - 0.15), sy * 0.3) for sx in (-1, 1) for sy in (-1, 1)], 0.15, 0.04, 2)
    return bm, [M["leather"], M["leather_d"], M["wood_leg"]]
def sofa_cloud():
    """overlapping soft puffs (reads as a cloud, with creases between puffs)"""
    P = []
    for i in range(5): P.append(((-0.5 + i * 0.25, -0.04, 0.2), 0.23))                 # bottom
    for i in range(4): P.append(((-0.42 + i * 0.28, -0.2, 0.38), 0.24))                # seat front row
    for i in range(4): P.append(((-0.42 + i * 0.28, 0.06, 0.4), 0.26))                 # seat back row
    for i in range(5): P.append(((-0.58 + i * 0.29, 0.3, 0.66 + 0.06 * math.cos(i * 1.3)), 0.29))   # puffy back
    for i in range(3): P.append(((-0.3 + i * 0.3, 0.36, 0.92), 0.22))                  # top puffs
    for sx in (-1, 1):                                                                 # arms
        P.append(((sx * 0.72, -0.2, 0.5), 0.23)); P.append(((sx * 0.74, 0.08, 0.58), 0.26)); P.append(((sx * 0.62, 0.3, 0.78), 0.22))
    return P
def sofa_yellow():
    bm = bmesh.new(); W = 1.45
    rbox(bm, (0, 0, 0.3), (W, 0.74, 0.14), 0.04, 0)                              # frame
    for sx in (-1, 1):
        rbox(bm, (sx * 0.31, -0.05, 0.44), (0.6, 0.58, 0.16), 0.06, 0, puff=0.3)            # seat cushions
        rbox(bm, (sx * 0.31, 0.25, 0.72), (0.6, 0.15, 0.42), 0.06, 0, rot=Euler((math.radians(-10), 0, 0)), puff=0.3)  # back cushions
        rbox(bm, (sx * (W / 2 - 0.05), 0, 0.5), (0.1, 0.74, 0.32), 0.04, 0)                # thin arms
        for z in (0.66, 0.82): fsphere(bm, (sx * 0.31, 0.17 - (z - 0.66) * 0.18, z), 0.022, 1, sub=2)
    rbox(bm, (0, 0.34, 0.66), (W, 0.07, 0.6), 0.03, 0)
    legs(bm, [(sx * (W / 2 - 0.12), sy * 0.26) for sx in (-1, 1) for sy in (-1, 1)], 0.23, 0.035, 2, splay=0.07, r2=0.015)
    return bm, [M["yellow"], M["yellow_d"], M["wood_leg"]]
def place_sofa(name, kind, loc, rot):
    if kind == "cloud":
        bm = bmesh.new(); random.seed(17)
        for c, r_ in sofa_cloud():
            sd = Vector((rnd(0, 9), rnd(0, 9), rnd(0, 9)))
            fsphere(bm, c, r_, 0, sub=4, warp=lambda q, sd=sd: q * (1 + 0.05 * noise.noise(q * 6 + sd)))
        return mk(name, bm, [M["cloud"]], loc, rot)
    bm, mats = {"pink": sofa_pink, "mint": sofa_mint, "chester": sofa_chester, "yellow": sofa_yellow}[kind]()
    return mk(name, bm, mats, loc, rot)

# ====================================================================== CHIBI (local: feet at z=0, faces -y), built from primitives
def chibi(loc, rot, scale=0.8, pose="stand", head_rot=(0, 0, 0)):
    root = empty("chibi_root", loc, rot); root.scale = (scale,) * 3
    HC = Vector((0, -0.02, 1.25)); HR = 0.43
    if pose == "stand":
        legs_ = [[(sx * 0.11, 0.0, 0.42), (sx * 0.115, -0.01, 0.24), (sx * 0.12, -0.02, 0.1)] for sx in (-1, 1)]
        feet = [(sx * 0.12, -0.06, 0.06) for sx in (-1, 1)]
        armR = [(0.24, 0.0, 0.8), (0.33, -0.08, 0.64), (0.22, -0.26, 0.74), (0.12, -0.36, 0.92)]
        armL = [(-0.24, 0.0, 0.8), (-0.31, -0.02, 0.64), (-0.33, -0.05, 0.5)]
        handR, handL = (0.1, -0.38, 0.95), (-0.33, -0.06, 0.44)
    else:   # curled asleep (later laid on its side)
        legs_ = [[(sx * 0.11, 0.0, 0.42), (sx * 0.12, -0.2, 0.34), (sx * 0.12, -0.3, 0.2)] for sx in (-1, 1)]
        feet = [(sx * 0.12, -0.25, 0.1) for sx in (-1, 1)]
        armR = [(0.24, 0.0, 0.8), (0.24, -0.22, 0.72), (0.08, -0.3, 0.86)]
        armL = [(-0.24, 0.0, 0.8), (-0.22, -0.22, 0.74), (-0.06, -0.3, 0.9)]
        handR, handL = (0.04, -0.32, 0.9), (-0.03, -0.31, 0.95)
    bm = bmesh.new()
    for lg in legs_: bm_tube(bm, lg, [0.09, 0.085, 0.08], 2, seg=14, n_per=3)                 # pants
    for f in feet: rbox(bm, f, (0.16, 0.24, 0.12), 0.06, 3, rot=Euler((0, 0, 0)))              # shoes
    fsphere(bm, (0, 0, 0.62), 1.0, 0, sub=4, sc_=(0.28, 0.23, 0.3))                          # hoodie body
    fsphere(bm, (0, 0.0, 0.4), 1.0, 1, sub=3, sc_=(0.26, 0.21, 0.07))                        # hem band
    rbox(bm, (0, -0.205, 0.52), (0.3, 0.06, 0.14), 0.05, 1, rot=Euler((math.radians(-8), 0, 0)))   # pocket
    hood = [Vector((math.cos(a) * 0.2, 0.06 + math.sin(a) * 0.15, 0.9 + 0.06 * math.sin(a))) for a in [k * 6.283 / 12 for k in range(12)]]
    bm_tube(bm, hood, 0.075, 1, seg=14, n_per=3, closed=True)                                  # hood roll around the neck
    for sx in (-1, 1): bm_tube(bm, [(sx * 0.06, -0.19, 0.86), (sx * 0.065, -0.235, 0.76), (sx * 0.07, -0.24, 0.68)], 0.012, 4, seg=6, n_per=2)   # drawstrings
    bm_tube(bm, armR, [0.085, 0.078, 0.075, 0.08], 0, seg=14, n_per=4)
    bm_tube(bm, armL, [0.085, 0.078, 0.08], 0, seg=14, n_per=4)
    fsphere(bm, handR, 0.07, 5, sub=3); fsphere(bm, handL, 0.07, 5, sub=3)
    mk("chibi_body", bm, [M["hoodie"], M["hoodie_d"], M["pants"], M["shoe"], M["trim"], M["skin"]], parent=root)
    # ---- head (pivot at the neck)
    hp = empty("chibi_head", (0, 0, 0.88), head_rot, parent=root); hc = HC - Vector((0, 0, 0.88))
    bm = bmesh.new(); fsphere(bm, hc, HR, 0, sub=4, sc_=(1.0, 0.96, 0.95))
    for sx in (-1, 1): fsphere(bm, hc + Vector((sx * 0.41, 0.03, -0.03)), 0.085, 0, sub=3, sc_=(0.6, 1, 1))  # ears
    fsphere(bm, hc + Vector((0.02, 0.05, HR * 0.93)), 0.06, 0, sub=2, sc_=(1, 1, 0.6))                  # tiny crown bump
    mk("chibi_head_m", bm, [M["skin"]], parent=hp)
    def surf(dx, dz, push=0.0):
        d = Vector((dx, -1.0, dz)).normalized(); dd = Vector((d.x, d.y / 0.96, d.z / 0.95)).normalized()
        return hc + Vector((dd.x * HR * 1.0, dd.y * HR * 0.96, dd.z * HR * 0.95)) + dd * push, dd
    EW, EH, ED = 0.105, 0.13, 0.05
    em = eye_mat("eye", EW, EH)
    bm_face = bmesh.new()
    for sx in (-1, 1):
        p, n = surf(sx * 0.4, -0.1)
        fwd = n; X_ = Vector((0, 0, 1)).cross(fwd).normalized(); Z_ = fwd.cross(X_).normalized()
        Rm = Matrix((X_, -fwd, Z_)).transposed()
        if pose == "stand":
            bm = bmesh.new(); fsphere(bm, (0, 0, 0), 1.0, 0, sub=4, sc_=(EW, ED, EH))
            for gx, gz, gr in ((-0.32, 0.3, 0.032), (0.3, -0.3, 0.016)):
                ly = -ED * math.sqrt(max(0.0, 1 - gx * gx - gz * gz)) - 0.004
                fsphere(bm, (gx * EW, ly, gz * EH), 1.0, 1, sub=2, sc_=(gr, gr * 0.3, gr))
            lash = [Vector((EW * 1.05 * math.cos(a), -ED * 0.55 * math.sin(a) - 0.01, EH * 1.0 * math.sin(a))) for a in [math.radians(20 + k * 140 / 8) for k in range(9)]]
            bm_tube(bm, lash, lambda t: 0.011 * (0.5 + 0.5 * math.sin(math.pi * t)), 2, seg=8, n_per=2)
            o = mk("chibi_eye", bm, [em, M["glint"], M["lash"]], parent=hp)
            o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Rm.to_quaternion(); o.location = p - n * 0.025
            # brows
            bp_ = [surf(sx * (0.27 + k * 0.1), 0.2 + 0.02 * math.sin(k * math.pi / 2), 0.006)[0] for k in range(3)]
            bm_tube(bm_face, bp_, [0.011, 0.014, 0.01], 1, seg=8, n_per=3)
        else:
            cl = [surf(sx * (0.3 + 0.2 * k / 6), -0.14 - 0.035 * math.sin(math.pi * k / 6), 0.005)[0] for k in range(7)]
            bm_tube(bm_face, cl, lambda t: 0.012 * (0.55 + 0.45 * math.sin(math.pi * t)), 2, seg=8, n_per=2)
        bp, bn = surf(sx * 0.62, -0.38, -0.004)
        X_ = Vector((0, 0, 1)).cross(bn).normalized(); Z_ = bn.cross(X_).normalized()
        fsphere(bm_face, bp, 1.0, 3, sub=3, sc_=(0.075, 0.012, 0.045), rot=Matrix((X_, -bn, Z_)).transposed().to_quaternion())   # blush
    if pose == "stand":
        mp, mn = surf(0.0, -0.4, -0.006)
        X_ = Vector((0, 0, 1)).cross(mn).normalized(); Z_ = mn.cross(X_).normalized()
        fsphere(bm_face, mp, 1.0, 0, sub=3, sc_=(0.042, 0.016, 0.034), rot=Matrix((X_, -mn, Z_)).transposed().to_quaternion(), warp=lambda q: Vector((q.x, q.y, q.z if q.z < 0 else q.z * 0.3)))
    else:
        ml = [surf(-0.05 + 0.1 * k / 4, -0.42 - 0.012 * math.sin(math.pi * k / 4), 0.004)[0] for k in range(5)]
        bm_tube(bm_face, ml, 0.008, 0, seg=6, n_per=2)
    mk("chibi_face", bm_face, [M["dark"], M["brow"], M["lash"], M["blush"]], parent=hp)
    return root

def tweezers(tip, up_dir, gap=0.07, L=1.5):
    up_dir = Vector(up_dir).normalized(); tip = Vector(tip); top = tip + up_dir * L
    sv = Vector((0.7071, 0.7071, 0)); side = (sv - up_dir * sv.dot(up_dir)).normalized()
    bm = bmesh.new()
    for s in (-1, 1):
        a = tip + side * s * gap / 2; m_ = tip + up_dir * L * 0.55 + side * s * gap * 1.6; b = top + side * s * 0.015
        bm_tube(bm, [a, m_, b], [0.012, 0.026, 0.022], 0, seg=10, n_per=6)
    fsphere(bm, top, 0.035, 0, sub=2)
    return mk("tweezers", bm, [M["tweezer"]])

def sparkles(center, radii, n, seed, rmin=0.01, rmax=0.035, mat=None, stars=4):
    random.seed(seed); bm = bmesh.new(); c = Vector(center)
    for i in range(n):
        while True:
            d = Vector((rnd(-1, 1), rnd(-1, 1), rnd(-1, 1)))
            if d.length <= 1: break
        p = c + Vector((d.x * radii[0], d.y * radii[1], d.z * radii[2]))
        fsphere(bm, p, rnd(rmin, rmax) * (1 if random.random() > 0.15 else 1.8), 0, sub=1)
    a45 = Quaternion((0, 0, 1), math.radians(45))
    for i in range(stars):                                   # little 4-point stars facing the camera
        d = Vector((rnd(-1, 1), rnd(-1, 1), rnd(-1, 1))); p = c + Vector((d.x * radii[0], d.y * radii[1], d.z * radii[2])) * 0.8
        s_ = rnd(0.06, 0.11); vs = []
        for k in range(8):
            a = k * math.pi / 4; rr = s_ if k % 2 == 0 else s_ * 0.22
            vs.append(bm.verts.new(p + a45 @ Vector((math.cos(a) * rr, 0, math.sin(a) * rr))))
        cv = bm.verts.new(p)
        for k in range(8): bm.faces.new((cv, vs[k], vs[(k + 1) % 8]))
    o = mk("sparkles", bm, [mat or M["spark"]]); o.visible_shadow = False; return o

# ====================================================================== NIGHT PROPS
def rug(c, rx, ry):
    m = fabric("rug", "f7f3ee", 0.95, 1.0, bump=0.6, scale=40, sss=0.1)
    bm = bmesh.new(); fsphere(bm, (0, 0, 0.03), 1.0, 0, sub=4, sc_=(rx, ry, 0.05))
    random.seed(5)
    for k in range(70):
        a = k / 70 * 6.283 + rnd(-0.03, 0.03); fsphere(bm, (math.cos(a) * rx * 0.97, math.sin(a) * ry * 0.97, 0.04), rnd(0.06, 0.085), 0, sub=2, sc_=(1, 1, 0.7))
    return mk("rug", bm, [m], loc=c)
def mushroom_lamp(c, h=0.85):
    bm = bmesh.new(); c = Vector(c)
    bm_tube(bm, [(0, 0, 0.02), (0, 0, h * 0.5), (0, 0, h)], [0.1, 0.075, 0.085], 0, seg=16, n_per=3)
    fsphere(bm, (0, 0, 0.03), 1.0, 0, sub=3, sc_=(0.17, 0.17, 0.04))
    fsphere(bm, (0, 0, h + 0.05), 1.0, 1, sub=4, sc_=(0.34, 0.34, 0.22), warp=lambda q: Vector((q.x, q.y, q.z if q.z > 0 else q.z * 0.25)))
    random.seed(3)
    for k in range(7):
        a = k * 2.4; rr = 0.12 + 0.12 * (k % 3) / 2
        d = Vector((math.cos(a) * rr / 0.34, math.sin(a) * rr / 0.34, 0)); z = math.sqrt(max(0.05, 1 - d.length_squared))
        n = Vector((d.x / 0.34, d.y / 0.34, z / 0.22)).normalized()
        p = Vector((d.x * 0.34, d.y * 0.34, z * 0.22 + h + 0.05))
        X_ = Vector((0, 0, 1)).cross(n).normalized() if abs(n.z) < 0.99 else Vector((1, 0, 0)); Z_ = n.cross(X_).normalized()
        fsphere(bm, p, 1.0, 2, sub=2, sc_=(0.035, 0.008, 0.035), rot=Matrix((X_, -n, Z_)).transposed().to_quaternion())
    mats = [flat("lamp_stem", "f3e8d4", 0.5), emit_mat("lamp_cap", "ff9a45", E("LAMPE", "4.0"), base="f7a35c"), emit_mat("lamp_dot", "fff0dc", 3.0)]
    mk("mushroom_lamp", bm, mats, loc=c)
    d = bpy.data.lights.new("L_lamp", 'POINT'); d.energy = E("LAMPW", "90"); d.color = (1.0, 0.55, 0.25); d.shadow_soft_size = 0.18
    o = new_obj("L_lamp", d); o.location = c + Vector((0.05, -0.2, h - 0.03))
    d2 = bpy.data.lights.new("L_lamp_up", 'POINT'); d2.energy = E("LAMPW2", "25"); d2.color = (1.0, 0.6, 0.3); d2.shadow_soft_size = 0.4
    o2 = new_obj("L_lamp_up", d2); o2.location = c + Vector((0.0, -0.45, h + 0.1))
def plant(c):
    bm = bmesh.new(); c = Vector(c)
    bm_tube(bm, [(0, 0, 0.0), (0, 0, 0.2), (0, 0, 0.4)], [0.17, 0.2, 0.23], 0, seg=24, n_per=2)
    fsphere(bm, (0, 0, 0.38), 1.0, 1, sub=3, sc_=(0.21, 0.21, 0.03))
    random.seed(9)
    for k in range(11):
        a = k * 2.39996; hh = 0.55 + 0.6 * random.random(); out = Vector((math.cos(a), math.sin(a), 0))
        top = Vector((0, 0, 0.38)) + out * (0.12 + 0.18 * random.random()) + Vector((0, 0, hh))
        bm_tube(bm, [(0, 0, 0.36), Vector((0, 0, 0.36)).lerp(top, 0.5) + out * 0.03, top], 0.012, 2, seg=6, n_per=3)
        n_ = (out * 0.8 + Vector((0, 0, 0.6))).normalized(); X_ = Vector((0, 0, 1)).cross(n_).normalized(); Z_ = n_.cross(X_).normalized()
        fsphere(bm, top + n_ * 0.12, 1.0, 3, sub=3, sc_=(0.1, 0.02, 0.17), rot=Matrix((X_, Z_, n_)).transposed().to_quaternion())
    mats = [flat("pot", "f1ebe2", 0.4), flat("soil", "3a2618", 0.9), flat("stem", "4f7a3a", 0.6), fabric("leaf", "5c9e4c", 0.45, 0.2, bump=0.0)]
    mk("plant", bm, mats, loc=c)
def painting(c):
    bm = bmesh.new(); rbox(bm, (0, 0, 0), (0.05, 0.9, 0.7), 0.015, 0)
    vs = [bm.verts.new(p) for p in ((0.028, -0.38, -0.29), (0.028, 0.38, -0.29), (0.028, 0.38, 0.29), (0.028, -0.38, 0.29))]; f = bm.faces.new(vs); f.material_index = 1
    canv = mat_noise("canvas", ["f2b8a8", "f6dca8", "a8d4c8", "9ab8e0"], scale=2.2, rough=0.8)
    mk("painting", bm, [M["gold"], canv], loc=c)

# ====================================================================== LIGHT / CAMERA TOOLS
wd = bpy.data.worlds.new("world"); sc.world = wd; wd.use_nodes = True; bg = wd.node_tree.nodes["Background"]
cam_d = bpy.data.cameras.new("cam"); cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24; cam_d.clip_start = 0.05; cam_d.clip_end = 400
cam_d.dof.use_dof = True; cam_d.dof.aperture_blades = 7
cam = new_obj("camera", cam_d); sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = RX, RY
def look(pos, target, lens):
    cam.location = Vector(pos); d = Vector(target) - Vector(pos); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam_d.lens = lens
def orbit(target, az, el, dist, lens):
    a, e = math.radians(az), math.radians(el); t = Vector(target)
    look(t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist, t, lens)
def aim(o, t): o.rotation_euler = (Vector(t) - o.location).to_track_quat('-Z', 'Y').to_euler()
def spot_at(name, pos, target, energy, col, size=30, blend=0.5, radius=0.3):
    d = bpy.data.lights.new(name, 'SPOT'); d.energy = energy; d.color = col; d.spot_size = math.radians(size); d.spot_blend = blend; d.shadow_soft_size = radius
    o = new_obj(name, d); o.location = Vector(pos); aim(o, target); return o
def area(name, target, az, el, dist, energy, col, size=6):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.color = col; d.size = size
    o = new_obj(name, d); a, e = math.radians(az), math.radians(el); t = Vector(target)
    o.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist; aim(o, t); return o
def point(name, pos, energy, col, radius=0.3):
    d = bpy.data.lights.new(name, 'POINT'); d.energy = energy; d.color = col; d.shadow_soft_size = radius
    o = new_obj(name, d); o.location = Vector(pos); return o
def uw(u, w):            # screen-ish coords for a camera at az 45: u = left/right, w = depth (far +)
    return (u - w) * 0.7071, (u + w) * 0.7071

build_room()
WIN_C = Vector(((WX0 + WX1) / 2, S, (WZ0 + WZ1) / 2))
FACE_CAM = math.radians(45)
if MODE == "choice":
    window_card([(0.0, "fbe7c0"), (0.35, "f6dcae"), (0.6, "cfe0d8"), (1.0, "a9c8de")], E("CARD", "1.6"))
    backdrop([(0.0, "2a1810"), (0.15, "1a1016"), (0.45, "08090f")], E("BACK", "1.0"))
    haze(E("HAZE", "0.06"))
    bg.inputs[0].default_value = (*srgb("0b0d18"), 1); bg.inputs[1].default_value = E("WORLD", "0.25")
    cx, cy = uw(E("CHU", "-1.45"), E("CHW", "-0.2"))
    chibi((cx, cy, 0.0), (0, 0, math.radians(E("CHROT", "50"))), scale=E("CHS", "1.1"), pose="stand", head_rot=(math.radians(-E("LOOKUP", "24")), 0, math.radians(E("HYAW", "8"))))
    SOF = [("pink", -1.5, 0.7, 3.55, 8, -6), ("mint", -0.1, 1.5, 4.25, -6, 4), ("chester", 1.35, 1.0, 3.6, 5, 7), ("yellow", 2.0, 0.2, 2.35, -7, -5), ("cloud", 0.45, -0.2, 2.05, 3, 0)]
    for kind, u, w, z, tx, ty in SOF:
        x, y = uw(u, w); o = place_sofa("sofa_" + kind, kind, (x, y, z), (math.radians(tx), math.radians(ty), FACE_CAM + math.radians(rnd(-12, 12))))
        if kind == "cloud": CLOUD = Vector((x, y, z))
    point("L_cloudglow", CLOUD + Vector((0, 0, -0.35)), E("CGLW", "60"), (1.0, 0.85, 0.6), radius=0.6)
    point("L_cloudglow2", CLOUD + Vector((0.3, -0.7, 0.6)), E("CGLW2", "25"), (1.0, 0.85, 0.6), radius=0.6)
    if E("TWZ", "0") > 0: tweezers(CLOUD + Vector((-0.15, 0.15, 0.95)), (-0.15, 0.25, 1.0), gap=0.09, L=1.25)
    sparkles((0.2, 0.4, 3.1), (2.6, 1.6, 1.7), int(E("NSPARK", "70")), 4)
    sparkles(CLOUD + Vector((0, 0, 0.3)), (1.0, 0.6, 0.6), 25, 8, stars=3)
    # light: warm beam through the window (back light), warm front key, cool fill, warm rim from the open side
    spot_at("L_window", WIN_C + Vector((E("WSX", "0.6"), 6.5, 4.2)), (E("WTX", "0.2"), E("WTY", "-0.6"), 0.0), E("WIN", "18000"), (1.0, 0.76, 0.46), size=E("WSZ", "24"), blend=0.35, radius=0.25)
    area("L_key", (0, 0, 1.5), E("KAZ", "-5"), E("KEL", "38"), 12, E("KEY", "900"), (1.0, 0.82, 0.62), size=5)
    area("L_rim", (0.5, 0, 1.8), E("RAZ", "105"), 22, 12, E("RIM", "1800"), (1.0, 0.62, 0.42), size=4)
    area("L_fill", (0, 0, 1.5), 50, 12, 15, E("FILL", "200"), (0.6, 0.7, 1.0), size=10)
    tgt = Vector((E("CTX", "0.0"), E("CTY", "0.0"), E("CTZ", "2.3")))
    orbit(tgt, E("CAZ", "45"), E("CEL", "11"), E("CD", "17.5"), E("LENS", "40"))
    cam_d.shift_y = E("SHY", "0.0")
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (Vector((cx, cy, 1.0)) - cam.location).length * E("FOCK", "1.0"); cam_d.dof.aperture_fstop = E("FSTOP", "0.28")
    sc.view_settings.exposure = E("EXPO", "0.0")
elif MODE == "night":
    window_card([(0.0, "0c1530"), (0.5, "142250"), (1.0, "0a1028")], E("CARD", "0.9"), moon=True)
    backdrop([(0.0, "121a33"), (0.18, "0b0f22"), (0.45, "04050b")], E("BACK", "0.8"))
    haze(E("HAZE", "0.03"), col="dfe8ff")
    bg.inputs[0].default_value = (*srgb("0a1024"), 1); bg.inputs[1].default_value = E("WORLD", "0.25")
    sx_, sy_ = -1.2, 1.72; srot = math.radians(E("SROT", "12"))
    place_sofa("sofa_cloud", "cloud", (sx_, sy_, 0.0), (0, 0, srot))
    seat_top = 0.62
    # chibi curled on its side on the seat, head toward the left arm (toward the lamp)
    R = Euler((0, 0, srot)).to_matrix()
    cpos = Vector((sx_, sy_, 0)) + R @ Vector((E("CSX", "0.42"), E("CSY", "-0.08"), seat_top + 0.24))
    ch = chibi(cpos, (0, 0, 0), scale=E("CHS", "0.82"), pose="sleep", head_rot=(math.radians(12), 0, math.radians(-8)))
    ch.rotation_mode = 'QUATERNION'
    ch.rotation_quaternion = Euler((0, 0, srot)).to_quaternion() @ Quaternion((0, 1, 0), math.radians(-E("LIE", "84")))
    rug((-0.75, 0.35, 0.0), 1.45, 0.95)
    mushroom_lamp((-2.12, 0.82, 0.0), h=E("LAMPH", "0.9"))
    plant((E("PLX", "0.3"), 2.1, 0.0))
    painting((-S + 0.03, 0.15, 2.25))
    sparkles((-1.6, 0.9, 1.3), (0.9, 0.9, 0.7), 18, 21, rmin=0.006, rmax=0.016, mat=emit_mat("firefly", "ffcf8a", 10), stars=0)
    spot_at("L_moon", WIN_C + Vector((E("WSX", "0.4"), 6.5, 4.6)), (E("WTX", "-0.3"), E("WTY", "-0.5"), 0.0), E("MOON", "11000"), (0.52, 0.66, 1.0), size=E("WSZ", "25"), blend=0.35, radius=0.25)
    area("L_rim", (0, 0, 1.4), E("RAZ", "100"), 20, 12, E("RIM", "700"), (0.5, 0.62, 1.0), size=4)
    area("L_fill", (0, 0, 1.0), 40, 25, 14, E("FILL", "180"), (0.55, 0.65, 1.0), size=10)
    tgt = Vector((E("CTX", "-0.75"), E("CTY", "0.75"), E("CTZ", "1.2")))
    orbit(tgt, E("CAZ", "40"), E("CEL", "15"), E("CD", "14.0"), E("LENS", "50"))
    cam_d.shift_y = E("SHY", "0.0")
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (cpos - cam.location).length; cam_d.dof.aperture_fstop = E("FSTOP", "0.3")
    sc.view_settings.exposure = E("EXPO", "0.0")
print("CAM", tuple(round(c, 2) for c in cam.location), cam_d.lens)

# ====================================================================== RENDER
r = sc.render; r.resolution_percentage = 100; r.engine = 'CYCLES'; cy = sc.cycles; cy.samples = SAMP; cy.device = 'CPU'; cy.seed = 3
cy.use_adaptive_sampling = True; cy.adaptive_threshold = E("ADTH", "0.02"); cy.adaptive_min_samples = 16
cy.max_bounces = 8; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 4; cy.transparent_max_bounces = 8; cy.volume_bounces = 0
cy.sample_clamp_indirect = 3.0; cy.blur_glossy = 0.5; cy.caustics_reflective = False; cy.caustics_refractive = False
cy.volume_step_rate = E("VSTEP", "2.0")
cy.use_denoising = True
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
r.threads_mode = 'AUTO'; sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = "AgX - Medium High Contrast"
except Exception: pass
r.image_settings.file_format = 'PNG'
if os.environ.get("SAVEBLEND") == "1": bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "dream_%s.blend" % MODE))
if not os.environ.get("NORENDER"):
    r.filepath = os.path.abspath(ARG or (MODE + ".png")); bpy.ops.render.render(write_still=True)
print("DONE")
