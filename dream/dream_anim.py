"""FURNISH THE EMPTY ROOM - ANIMATION (SaW Short). blender -b -P dream_anim.py -- anim ; env FRAMES=0,20,.. RX RY SAMP NFRAMES
Scene builders copied from dream.py (stills); per-frame state() drives all motion (object-level only)."""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, Euler, Quaternion, noise
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "..", "ug")          # CC0 Poly Haven wood textures already in the repo
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["anim"]
MODE = argv[0]; ARG = argv[1] if len(argv) > 1 else ""
SAMP = int(os.environ.get("SAMP", "12")); RX, RY = int(os.environ.get("RX", "540")), int(os.environ.get("RY", "960"))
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
    d2 = bpy.data.lights.new("L_lamp_up", 'POINT'); d2.energy = E("LAMPW2", "12"); d2.color = (1.0, 0.6, 0.3); d2.shadow_soft_size = 0.4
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


# ====================================================================== ANIMATION (furnish the room, ~25 s)
FPS = int(E("FPS", "24")); NF = int(E("NFRAMES", "600"))
def clamp(x, a=0.0, b=1.0): return a if x < a else (b if x > b else x)
def ss(x): x = clamp(x); return x * x * (3 - 2 * x)
def sst(x): x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10)
def ph(f, rng): return clamp((f - rng[0]) / float(rng[1] - rng[0]))
def lerp(a, b, t): return a + (b - a) * t
def vlerp(a, b, t): return Vector(a).lerp(Vector(b), t)
def back_out(t):
    t = clamp(t); c1 = 2.2; c3 = c1 + 1; return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
def pop(f, f0, d=9):
    return 0.0 if f <= f0 else back_out((f - f0) / float(d))
def squash(f, fl, amp=0.28, decay=4.0, freq=0.9):
    if f < fl: return 0.0
    t = f - fl; return amp * math.exp(-t / decay) * math.cos(t * freq)
def sq_scale(s, base=1.0):
    return Vector((base * (1 + 0.55 * s), base * (1 + 0.55 * s), base * (1 - s)))

# ---------------------------------------------------------------- timeline (frames @24 fps); the audio script mirrors these
T = dict(WALK=(0, 40), SOFA_POP=[48, 60, 72, 84, 96], SOFA_SEL=146, SOFA_OUT=(152, 168), SOFA_FLY=(164, 192), HOP=(198, 222),
         RUG_POP=[224, 234, 244, 254], RUG_SEL=266, RUG_OUT=(270, 282), RUG_FLY=(270, 286), RUG_UNROLL=(288, 310),
         WALK2=(312, 338), LAMP_POP=[318, 328, 338, 348], LAMP_SEL=360, LAMP_OUT=(364, 376), LAMP_UP=(364, 374), LAMP_FALL=(374, 388), LAMP_B2=398,
         PLANT_POP=[408, 414, 420], PLANT_SEL=430, PLANT_OUT=(432, 440), PLANT_DROP=(434, 446),
         PAINT_POP=[452, 458, 464], PAINT_SEL=474, PAINT_OUT=(476, 484), PAINT_FLY=(478, 494),
         HOPSOFA=(500, 520), NIGHT=(512, 548), CAMBACK=(570, NF - 1))

# ---------------------------------------------------------------- materials that change over time
_cb.inputs["Emission Strength"].default_value = 0.0
def grad_mat(name, colsA, colsB, sA, sB, noise_amt=0.0):
    """camera-only emissive gradient (Generated Z), mixes A -> B by the 'mix' Value node"""
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; N.remove(N["Principled BSDF"])
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], sp.inputs[0]); src = sp.outputs["Z"]
    if noise_amt:
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; L.new(tc.outputs["Generated"], nz.inputs["Vector"])
        ad = N.new("ShaderNodeMath"); ad.operation = 'MULTIPLY_ADD'; L.new(nz.outputs["Fac"], ad.inputs[0]); ad.inputs[1].default_value = noise_amt; L.new(sp.outputs["Z"], ad.inputs[2]); src = ad.outputs[0]
    ems = []
    for cols, s_ in ((colsA, sA), (colsB, sB)):
        cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
        e[0].position = cols[0][0]; e[0].color = (*srgb(cols[0][1]), 1); e[1].position = cols[-1][0]; e[1].color = (*srgb(cols[-1][1]), 1)
        for p_, h_ in cols[1:-1]: e.new(p_).color = (*srgb(h_), 1)
        L.new(src, cr.inputs[0]); em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = s_; L.new(cr.outputs[0], em.inputs["Color"]); ems.append(em)
    mx = N.new("ShaderNodeMixShader"); v = N.new("ShaderNodeValue"); v.name = "mix"; v.outputs[0].default_value = 0.0
    L.new(v.outputs[0], mx.inputs[0]); L.new(ems[0].outputs[0], mx.inputs[1]); L.new(ems[1].outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m, v

build_room()
WIN_C = Vector(((WX0 + WX1) / 2, S, (WZ0 + WZ1) / 2))
FACE_CAM = math.radians(45)
# window view (day -> night) + moon
bm = bmesh.new(); vs = [bm.verts.new(p) for p in ((-1.6, 3.0, -0.4), (2.6, 3.0, -0.4), (2.6, 3.0, 4.1), (-1.6, 3.0, 4.1))]; bm.faces.new(vs)
M_CARD, V_CARD = grad_mat("window_card", [(0.0, "fbe7c0"), (0.35, "f6dcae"), (0.6, "cfe0d8"), (1.0, "a9c8de")], [(0.0, "0c1530"), (0.5, "142250"), (1.0, "0a1028")], E("CARD", "1.6"), E("CARDN", "0.9"), 0.12)
camonly(mk("window_card", bm, [M_CARD]))
bm = bmesh.new(); fsphere(bm, (0, 0, 0), 0.32, sub=3, sc_=(1, 0.05, 1)); MOON = camonly(mk("moon", bm, [emit_mat("moon", "fff4d8", E("MOONE", "8"))], loc=(E("MOONX", "0.55"), 2.97, E("MOONZ", "2.85"))))
# backdrop (day -> night)
bm = bmesh.new(); vs = [bm.verts.new(p) for p in ((-70, 0, -12), (70, 0, -12), (70, 0, 60), (-70, 0, 60))]; bm.faces.new(vs)
M_BACK, V_BACK = grad_mat("backdrop", [(0.0, "2a1810"), (0.15, "1a1016"), (0.45, "08090f")], [(0.0, "121a33"), (0.18, "0b0f22"), (0.45, "04050b")], E("BACK", "1.0"), E("BACKN", "0.8"))
_a = math.radians(45); camonly(mk("backdrop", bm, [M_BACK], loc=Vector((-math.sin(_a), math.cos(_a), 0)) * 45, rot=(0, 0, _a)))
if E("HAZE", "0") > 0: haze(E("HAZE", "0"))

# ---------------------------------------------------------------- light beam through the window (fake shaft: transparent + emissive gradient)
SUN = WIN_C + Vector((E("WSX", "0.6"), E("WSY", "4.5"), E("WSZ2", "6.5")))
def beam_mesh():
    fw = 0.09; cs = [(WX0 + fw, WZ0 + fw), (WX1 - fw, WZ0 + fw), (WX1 - fw, WZ1 - fw), (WX0 + fw, WZ1 - fw)]
    top = [Vector((x, S - 0.02, z)) for x, z in cs]; bot = []
    for p in top:
        t = SUN.z / (SUN.z - 0.0); d = p - SUN; t = (0.003 - SUN.z) / d.z; bot.append(SUN + d * t)
    bm = bmesh.new(); A = [bm.verts.new(p) for p in top]; B = [bm.verts.new(p) for p in bot]
    for i in range(4):
        j = (i + 1) % 4; bm.faces.new((A[i], A[j], B[j], B[i]))
    m = bpy.data.materials.new("beam"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; N.remove(N["Principled BSDF"])
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
    inv = N.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(lw.outputs["Facing"], inv.inputs[1])
    pw = N.new("ShaderNodeMath"); pw.operation = 'POWER'; L.new(inv.outputs[0], pw.inputs[0]); pw.inputs[1].default_value = E("BEAMPOW", "3.0")
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sp.inputs[0])
    gz_ = N.new("ShaderNodeMapRange"); gz_.inputs["From Min"].default_value = 0.0; gz_.inputs["From Max"].default_value = WZ1; gz_.inputs["To Min"].default_value = 0.25; gz_.inputs["To Max"].default_value = 1.0
    L.new(sp.outputs["Z"], gz_.inputs["Value"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.5; nz.inputs["Detail"].default_value = 2; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    nm = N.new("ShaderNodeMapRange"); nm.inputs["To Min"].default_value = 0.6; nm.inputs["To Max"].default_value = 1.3; L.new(nz.outputs["Fac"], nm.inputs["Value"])
    m1 = N.new("ShaderNodeMath"); m1.operation = 'MULTIPLY'; L.new(pw.outputs[0], m1.inputs[0]); L.new(gz_.outputs[0], m1.inputs[1])
    m2 = N.new("ShaderNodeMath"); m2.operation = 'MULTIPLY'; L.new(m1.outputs[0], m2.inputs[0]); L.new(nm.outputs[0], m2.inputs[1])
    st = N.new("ShaderNodeValue"); st.name = "strength"; st.outputs[0].default_value = E("BEAM", "0.42")
    m3 = N.new("ShaderNodeMath"); m3.operation = 'MULTIPLY'; L.new(m2.outputs[0], m3.inputs[0]); L.new(st.outputs[0], m3.inputs[1])
    em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (1.0, 0.8, 0.55, 1); L.new(m3.outputs[0], em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent"); ad = N.new("ShaderNodeAddShader"); L.new(tr.outputs[0], ad.inputs[0]); L.new(em.outputs[0], ad.inputs[1])
    L.new(ad.outputs[0], N["Material Output"].inputs["Surface"])
    o = camonly(mk("beam", bm, [m])); return o, st, em
BEAM, BEAM_ST, BEAM_EM = beam_mesh()
# dust motes inside the beam
random.seed(31); bm = bmesh.new(); _fw = 0.09
for k in range(int(E("NMOTE", "45"))):
    p = Vector((rnd(WX0 + 0.2, WX1 - 0.2), S - 0.02, rnd(WZ0 + 0.2, WZ1 - 0.2))); d = p - SUN; t = rnd(0.05, 0.85) * (0.003 - SUN.z) / d.z
    fsphere(bm, p + d * t, rnd(0.008, 0.018), 0, sub=1)
M_MOTE = emit_mat("mote", "fff0d0", E("MOTE", "6")); MOTES = mk("motes", bm, [M_MOTE]); MOTES.visible_shadow = False

# ---------------------------------------------------------------- props: helpers to grab objects made by the still builders
def grab(name): return bpy.data.objects[name]
def opt_slot(i, n, zc, spread=1.7, depth=0.4, lift=0.5):
    u = lerp(-spread, spread, i / float(n - 1)) if n > 1 else 0.0; k = (u / spread) ** 2 if spread else 0
    x, y = uw(u, depth + 0.5 * k); return Vector((x, y, zc + lift * (1 - k)))

# chibi (standing) + chibi (asleep)
CHS = E("CHS", "0.95")
CH = chibi((0, 0, 0), (0, 0, 0), scale=CHS, pose="stand")
CH_HEAD = [c for c in CH.children if c.type == 'EMPTY'][0]
SOFA_FINAL = Vector((-1.2, 1.72, 0.0)); SROT = math.radians(E("SROT", "12"))
_R = Euler((0, 0, SROT)).to_matrix(); SEAT = 0.62
CPOS = SOFA_FINAL + _R @ Vector((E("CSX", "0.42"), E("CSY", "-0.08"), SEAT + 0.24))
CHZ = chibi(CPOS, (0, 0, 0), scale=E("CHSZ", "0.82"), pose="sleep", head_rot=(math.radians(12), 0, math.radians(-8)))
CHZ.rotation_mode = 'QUATERNION'; CHZ_Q = Euler((0, 0, SROT)).to_quaternion() @ Quaternion((0, 1, 0), math.radians(-E("LIE", "84")))
CHZ.rotation_quaternion = CHZ_Q
def set_vis(root, vis):
    root.hide_render = not vis
    for c in root.children_recursive: c.hide_render = not vis

# keys (ring + two little keys)
M["keys"] = flat("keys", "e8c060", 0.25, metal=1.0)
bm = bmesh.new()
ring = [Vector((math.cos(a) * 0.07, math.sin(a) * 0.07, 0)) for a in [k * 6.283 / 14 for k in range(14)]]
bm_tube(bm, ring, 0.011, 0, seg=8, n_per=2, closed=True)
for a, ln in ((0.3, 0.2), (-0.5, 0.17)):
    d = Vector((math.cos(a), math.sin(a), 0)); p0 = d * 0.07
    fsphere(bm, p0 + d * 0.045, 1.0, 0, sub=2, sc_=(0.04, 0.04, 0.012))
    bm_obox(bm, p0 + d * 0.08, p0 + d * (0.08 + ln), 0.026, 0.012, 0)
    bm_obox(bm, p0 + d * (0.06 + ln), p0 + d * (0.06 + ln) + Vector((-d.y, d.x, 0)) * 0.04, 0.02, 0.012, 0)
KEYS = mk("keys", bm, [M["keys"]]); KEYS.scale = (E("KEYS", "1.6"),) * 3
KEY_POS = Vector((E("KEYX", "-1.4"), E("KEYY", "-1.0"), 0.0))

# sofas: 5 options, cloud in the middle slot
SOFA_KINDS = ["pink", "mint", "cloud", "chester", "yellow"]
SOFA_SLOTS = [(-1.35, 0.4, 2.5), (-0.7, 1.25, 3.3), (0.2, -0.1, 2.25), (0.95, 1.05, 3.25), (1.5, 0.3, 2.4)]
SOFAS = []
random.seed(41)
for kind, (u, w, z) in zip(SOFA_KINDS, SOFA_SLOTS):
    x, y = uw(u, w); o = place_sofa("sofa_" + kind, kind, (x, y, z), (0, 0, FACE_CAM)); SOFAS.append((o, Vector((x, y, z)), rnd(-0.15, 0.15)))
CLOUD_I = 2
L_CG = point("L_cloudglow", (0, 0, 0), 0.0, (1.0, 0.85, 0.6), radius=0.6)

# rugs: fluffy white (chosen) + 3 others
RUG_FINAL = Vector((-0.75, 0.35, 0.0)); RUG_RX, RUG_RY = 1.45, 0.95
RUG = rug((0, 0, 0), RUG_RX, RUG_RY)
bm = bmesh.new(); bm_cyl(bm, (0, 0, 0), 1.0, 1.0, 0, seg=20, rot=Euler((0, math.radians(90), 0)))
ROLL = mk("rug_roll", bm, [bpy.data.materials["rug"]])
def rug_striped():
    bm = bmesh.new(); cols = ["c8735a", "f2e3c6", "6f9c94", "f2e3c6", "e0a64a"]
    for i, r in enumerate((1.1, 0.88, 0.66, 0.44, 0.22)): fsphere(bm, (0, 0, 0.02 + 0.004 * i), 1.0, i, sub=3, sc_=(r, r * 0.8, 0.02))
    return mk("rug_striped", bm, [fabric("rs%d" % i, c, 0.9, 0.6, bump=0.3, scale=50) for i, c in enumerate(cols)])
def rug_rect():
    bm = bmesh.new(); rbox(bm, (0, 0, 0.02), (2.1, 1.4, 0.04), 0.02, 0); rbox(bm, (0, 0, 0.03), (1.75, 1.05, 0.04), 0.02, 1); rbox(bm, (0, 0, 0.035), (0.9, 0.5, 0.04), 0.02, 0)
    for sx in (-1, 1):
        for k in range(9): bm_obox(bm, (sx * 1.05, -0.6 + k * 0.15, 0.02), (sx * 1.17, -0.6 + k * 0.15, 0.02), 0.025, 0.012, 1)
    return mk("rug_rect", bm, [fabric("rr0", "b5543c", 0.9, 0.5, bump=0.3), fabric("rr1", "f0dcb4", 0.9, 0.5, bump=0.3)])
def rug_pink():
    bm = bmesh.new(); fsphere(bm, (0, 0, 0.02), 1.0, 0, sub=4, sc_=(1.15, 0.85, 0.035))
    for k in range(26): a = k / 26 * 6.283; fsphere(bm, (math.cos(a) * 1.12, math.sin(a) * 0.83, 0.025), 0.09, 0, sub=2, sc_=(1, 1, 0.4))
    return mk("rug_pink", bm, [fabric("rp", "f0a7b8", 0.9, 1.0, bump=0.4, scale=40)])
RUGS = [rug_striped(), RUG, rug_rect(), rug_pink()]; RUG_I = 1

# lamps: mushroom (chosen) + 3 others
LAMP_FINAL = Vector((-2.12, 0.82, 0.0)); LAMPH = E("LAMPH", "0.9")
mushroom_lamp((0, 0, 0), h=LAMPH); LAMP = grab("mushroom_lamp")
for nm_ in ("L_lamp", "L_lamp_up"):
    lo = grab(nm_); off = lo.location.copy(); lo.parent = LAMP; lo.location = off
L_LAMP, L_LAMPUP = grab("L_lamp"), grab("L_lamp_up")
M_LAMPCAP = bpy.data.materials["lamp_cap"].node_tree.nodes["Principled BSDF"]
def lamp_cone():
    bm = bmesh.new(); fsphere(bm, (0, 0, 0.03), 1.0, 0, sub=3, sc_=(0.18, 0.18, 0.035)); bm_tube(bm, [(0, 0, 0.03), (0, 0, 0.6), (0, 0, 1.15)], 0.022, 0, seg=8, n_per=2)
    bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.3, radius2=0.14, depth=0.32, matrix=Matrix.Translation((0, 0, 1.2)))
    for f in bm.faces:
        if f.material_index == 0 and all(v.co.z > 1.02 for v in f.verts): f.material_index = 1
    return mk("lamp_cone", bm, [flat("lc0", "2f2a28", 0.35, metal=0.8), emit_mat("lc1", "ffcf9a", 1.5, base="f4e3c8")])
def lamp_globe():
    bm = bmesh.new(); rbox(bm, (0, 0, 0.06), (0.26, 0.26, 0.12), 0.04, 0); bm_tube(bm, [(0, 0, 0.1), (0, 0, 0.3), (0, 0, 0.42)], 0.03, 0, seg=8, n_per=2)
    fsphere(bm, (0, 0, 0.66), 0.27, 1, sub=4)
    return mk("lamp_globe", bm, [flat("lg0", "c9a46a", 0.3, metal=1.0), emit_mat("lg1", "ffe2b0", 2.0, base="fff6e8")])
def lamp_lantern():
    bm = bmesh.new()
    for sx in (-1, 1):
        for sy in (-1, 1): bm_obox(bm, (sx * 0.15, sy * 0.15, 0.0), (sx * 0.15, sy * 0.15, 0.6), 0.04, 0.04, 0)
    rbox(bm, (0, 0, 0.62), (0.4, 0.4, 0.06), 0.02, 0); rbox(bm, (0, 0, 0.02), (0.4, 0.4, 0.05), 0.02, 0)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.28, radius2=0.02, depth=0.2, matrix=Matrix.Translation((0, 0, 0.75)) @ Matrix.Rotation(math.radians(45), 4, 'Z'))
    rbox(bm, (0, 0, 0.32), (0.24, 0.24, 0.5), 0.03, 1)
    return mk("lamp_lantern", bm, [flat("ll0", "3d6b5a", 0.4), emit_mat("ll1", "ffb862", 2.5, base="ffd9a0")])
LAMPS = [lamp_cone(), LAMP, lamp_globe(), lamp_lantern()]; LAMP_I = 1

# plants: leafy (chosen) + cactus + round bush
PLANT_FINAL = Vector((E("PLX", "0.3"), 2.1, 0.0))
plant((0, 0, 0)); PLANT = grab("plant")
def plant_cactus():
    bm = bmesh.new(); bm_tube(bm, [(0, 0, 0), (0, 0, 0.18), (0, 0, 0.34)], [0.16, 0.18, 0.2], 0, seg=20, n_per=2)
    fsphere(bm, (0, 0, 0.75), 1.0, 1, sub=3, sc_=(0.14, 0.14, 0.45)); fsphere(bm, (0.2, 0, 0.85), 1.0, 1, sub=3, sc_=(0.07, 0.07, 0.18)); fsphere(bm, (-0.18, 0, 0.7), 1.0, 1, sub=3, sc_=(0.06, 0.06, 0.14))
    fsphere(bm, (0, 0, 1.2), 0.05, 2, sub=2)
    return mk("plant_cactus", bm, [flat("cp0", "d9825b", 0.6), flat("cp1", "5f9a58", 0.5), flat("cp2", "f07aa0", 0.5)])
def plant_bush():
    bm = bmesh.new(); bm_tube(bm, [(0, 0, 0), (0, 0, 0.2), (0, 0, 0.32)], [0.2, 0.19, 0.2], 0, seg=20, n_per=2); random.seed(12)
    for k in range(9): fsphere(bm, (rnd(-0.2, 0.2), rnd(-0.2, 0.2), 0.55 + rnd(0, 0.35)), rnd(0.16, 0.24), 1, sub=3)
    return mk("plant_bush", bm, [flat("bp0", "5c7fa8", 0.4), fabric("bp1", "6faa52", 0.6, 0.4, bump=0.5, scale=30)])
PLANTS = [plant_cactus(), PLANT, plant_bush()]; PLANT_I = 1

# paintings: abstract (chosen) + round + tall
PAINT_FINAL = Vector((-S + 0.03, 0.15, 2.25))
painting((0, 0, 0)); PAINT = grab("painting")
def paint_round():
    bm = bmesh.new(); fsphere(bm, (0, 0, 0), 1.0, 0, sub=3, sc_=(0.03, 0.42, 0.42)); fsphere(bm, (0.025, 0, 0), 1.0, 1, sub=3, sc_=(0.012, 0.36, 0.36))
    return mk("paint_round", bm, [flat("pr0", "f3efe8", 0.4), mat_noise("pr1", ["f7d06a", "f29a6a", "e86a7a"], scale=1.6, rough=0.8)])
def paint_tall():
    bm = bmesh.new(); rbox(bm, (0, 0, 0), (0.05, 0.55, 0.85), 0.012, 0)
    vs = [bm.verts.new(p) for p in ((0.028, -0.23, -0.37), (0.028, 0.23, -0.37), (0.028, 0.23, 0.37), (0.028, -0.23, 0.37))]; bm.faces.new(vs).material_index = 1
    return mk("paint_tall", bm, [flat("pt0", "2d2a2a", 0.5), mat_noise("pt1", ["2f5a7a", "6aa0b8", "e8e0c8"], scale=2.5, rough=0.8)])
PAINTS = [paint_round(), PAINT, paint_tall()]; PAINT_I = 1

# sparkle bursts + ambient sparkle field + night fireflies
BURST_T = sparkles((0, 0, 0), (0.55, 0.45, 0.5), 14, 51, stars=3); BURST_T.hide_render = True
BURSTS = []
def burst_at(f0, pos):
    o = BURST_T.copy(); sc.collection.objects.link(o); BURSTS.append((o, f0, Vector(pos))); return o
FIELD = sparkles((0.2, 0.4, 2.7), (2.4, 1.5, 1.3), int(E("NSPARK", "34")), 4)
FIELD_C = Vector((0.2, 0.4, 2.7))
for o in [FIELD]:
    me = o.data
    for v in me.vertices: v.co -= FIELD_C
    o.location = FIELD_C
FLIES = sparkles((0, 0, 0), (0.9, 0.9, 0.7), 18, 21, rmin=0.006, rmax=0.016, mat=emit_mat("firefly", "ffcf8a", 10), stars=0)
FLIES_C = Vector((-1.6, 0.9, 1.3))

# option positions per category
def zc_float(i, n, zc): return opt_slot(i, n, zc)
RUG_SLOTS = [opt_slot(i, 4, 2.3, spread=1.75, depth=0.2, lift=0.45) for i in range(4)]
LAMP_SLOTS = [opt_slot(i, 4, 1.75, spread=1.6, depth=0.3, lift=0.45) for i in range(4)]
PLANT_SLOTS = [opt_slot(i, 3, 1.9, spread=1.3, depth=0.3, lift=0.35) for i in range(3)]
PAINT_SLOTS = [opt_slot(i, 3, 2.4, spread=1.3, depth=0.3, lift=0.35) for i in range(3)]
for i, (o, p, _) in enumerate(SOFAS): burst_at(T["SOFA_POP"][i], p + Vector((0, 0, 0.5)))
for i in range(4): burst_at(T["RUG_POP"][i], RUG_SLOTS[i])
for i in range(4): burst_at(T["LAMP_POP"][i], LAMP_SLOTS[i] + Vector((0, 0, 0.5)))
for i in range(3): burst_at(T["PLANT_POP"][i], PLANT_SLOTS[i] + Vector((0, 0, 0.5)))
for i in range(3): burst_at(T["PAINT_POP"][i], PAINT_SLOTS[i])
burst_at(T["SOFA_FLY"][1], SOFA_FINAL + Vector((0, 0, 0.4))); burst_at(T["RUG_UNROLL"][1] - 4, RUG_FINAL + Vector((0, 0, 0.2)))
burst_at(T["LAMP_FALL"][1], LAMP_FINAL + Vector((0, 0, 0.5))); burst_at(T["PLANT_DROP"][1], PLANT_FINAL + Vector((0, 0, 0.6))); burst_at(T["PAINT_FLY"][1], PAINT_FINAL + Vector((0.2, 0, 0)))

# ---------------------------------------------------------------- lights
L_WIN = spot_at("L_window", SUN, (E("WTX", "0.6"), E("WTY", "0.7"), 0.0), 1.0, (1.0, 0.76, 0.46), size=E("WSZ", "48"), blend=0.3, radius=0.2)
L_KEY = area("L_key", (0, 0, 1.5), E("KAZ", "-5"), E("KEL", "38"), 12, 1.0, (1.0, 0.82, 0.62), size=5)
L_RIM = area("L_rim", (0.5, 0, 1.8), E("RAZ", "105"), 22, 12, 1.0, (1.0, 0.62, 0.42), size=4)
L_FILL = area("L_fill", (0, 0, 1.5), 50, 12, 15, 1.0, (0.6, 0.7, 1.0), size=10)
L_RIMN = area("L_rim_n", (0, 0, 1.4), 100, 20, 12, 1.0, (0.5, 0.62, 1.0), size=4)
L_FILLN = area("L_fill_n", (0, 0, 1.0), 40, 25, 14, 1.0, (0.55, 0.65, 1.0), size=10)

# ---------------------------------------------------------------- camera path (frame, target, az, el, dist)
CAMK = [(0, (-1.3, -0.6, 1.05), 50, 19, 11.5),
        (44, (-0.8, -0.5, 1.3), 47, 18, 11.0),
        (64, (0.0, 0.2, 1.95), 46, 17, 14.6),
        (140, (0.05, 0.25, 1.95), 43, 17, 14.0),
        (196, (-0.7, 0.8, 1.2), 40, 20, 12.2),
        (222, (-0.4, 0.5, 1.5), 43, 19, 13.4),
        (310, (-0.6, 0.4, 1.3), 46, 22, 12.8),
        (356, (-0.9, 0.4, 1.4), 46, 18, 12.0),
        (400, (-1.6, 0.6, 1.05), 50, 16, 10.4),
        (420, (-0.4, 0.5, 1.6), 45, 18, 13.0),
        (500, (-0.4, 0.6, 1.6), 47, 18, 13.0),
        (548, (-0.45, 0.75, 1.35), 41, 16, 12.4),
        (570, (-0.45, 0.75, 1.35), 39, 16, 12.0),
        (NF - 1, (-1.3, -0.6, 1.05), 50, 19, 11.5)]
LENS = E("LENS", "42")
def cam_at(f):
    for (f0, t0, a0, e0, d0), (f1, t1, a1, e1, d1) in zip(CAMK, CAMK[1:]):
        if f0 <= f <= f1:
            u = sst((f - f0) / float(f1 - f0)); return vlerp(t0, t1, u), lerp(a0, a1, u), lerp(e0, e1, u), lerp(d0, d1, u)
    k = CAMK[-1]; return Vector(k[1]), k[2], k[3], k[4]

# ---------------------------------------------------------------- chibi path
CH_A = Vector((E("CHAX", "-2.15"), E("CHAY", "-0.5"))); CH_B = Vector((E("CHBX", "-0.95"), E("CHBY", "-1.0"))); CH_C = Vector((E("CHCX", "-1.45"), E("CHCY", "0.72")))
def rug_inside(x, y): return ((x - RUG_FINAL.x) / RUG_RX) ** 2 + ((y - RUG_FINAL.y) / RUG_RY) ** 2 < 1.0
def yaw_to(v): return math.atan2(v.x, -v.y)
def ang_lerp(a, b, t):
    d = (b - a + math.pi) % (2 * math.pi) - math.pi; return a + d * t
def walk(f, rng, A, B):
    """returns (pos2d, yaw, bob, roll, walking?)"""
    u = ph(f, rng); e = sst(u); p = A.lerp(B, e)
    walking = 0 < u < 1; nsteps = max(1, int((B - A).length / 0.28))
    phase = u * nsteps * math.pi
    bob = 0.06 * abs(math.sin(phase)) if walking else 0.0; roll = 0.09 * math.sin(phase) if walking else 0.0
    return p, yaw_to(B - A), bob, roll, walking

def chibi_state(f):
    face_cam = math.radians(45)
    head = Euler((0, 0, 0)); sq = 0.0; z = 0.0; roll = 0.0; lean = 0.0
    if f <= T["WALK"][1] + 8:
        p, yaw, bob, roll, w = walk(f, (T["WALK"][0] - 6, T["WALK"][1]), CH_A, CH_B)
        z = bob; yaw = ang_lerp(yaw, face_cam, ph(f, (T["WALK"][1] - 6, T["WALK"][1] + 8)))
        head = Euler((math.radians(-6), 0, math.radians(10 * math.sin(f * 0.15))))
    elif f < T["WALK2"][0]:
        p = CH_B.copy(); yaw = face_cam
        lu = ss(ph(f, (50, 66)))                                    # looks up at the sofas, head tilt (thinking)
        tilt = 10 * math.sin(f * 0.05) * lu
        head = Euler((math.radians(-26 * lu), math.radians(tilt), math.radians(6 * lu)))
        if f >= T["SOFA_SEL"]:                                     # follows the cloud down
            g = ss(ph(f, (T["SOFA_FLY"][0], T["SOFA_FLY"][1])))
            yaw = ang_lerp(face_cam, math.radians(15), g); head = Euler((math.radians(-26 + 20 * g), 0, math.radians(6)))
        hp = ph(f, T["HOP"])                                      # happy double hop
        if 0 < hp < 1:
            k = (hp * 2) % 1.0; z = 0.42 * math.sin(math.pi * k); yaw = face_cam + math.radians(18 * math.sin(hp * math.pi * 2))
            head = Euler((math.radians(-8), 0, 0))
        sq = squash(f, T["HOP"][0] + 6, 0.12, 2.5) + squash(f, T["HOP"][0] + 18, 0.18, 3.0)
        if f >= T["HOP"][1]:
            yaw = face_cam; ru = ss(ph(f, (T["RUG_POP"][0] - 4, T["RUG_POP"][0] + 10)))
            head = Euler((math.radians(-20 * ru), math.radians(8 * math.sin(f * 0.07) * ru), 0))
            if f >= T["RUG_SEL"]: head = Euler((math.radians(-10), 0, math.radians(-25 * ss(ph(f, (T["RUG_SEL"], T["RUG_FLY"][1]))))))
    else:
        p, yaw, bob, roll, w = walk(f, T["WALK2"], CH_B, CH_C); z = bob
        yaw = ang_lerp(yaw, face_cam, ph(f, (T["WALK2"][1] - 6, T["WALK2"][1] + 6)))
        lu = ss(ph(f, (T["LAMP_POP"][0] + 4, T["LAMP_POP"][0] + 18)))
        head = Euler((math.radians(-22 * lu), math.radians(8 * math.sin(f * 0.06) * lu), 0))
        if f >= T["LAMP_SEL"]:                                     # watches the lamp come down beside it
            g = ss(ph(f, (T["LAMP_SEL"], T["LAMP_FALL"][0])))
            head = Euler((math.radians(-30 * g - 22 * (1 - g)), 0, math.radians(35 * g)))
        bk = T["LAMP_FALL"][1]
        if f >= bk:                                               # FLINCH: jumps back + leans away
            fl = math.exp(-(f - bk) / 7.0) * min(1.0, (f - bk) / 2.0)
            away = (CH_C - LAMP_FINAL.to_2d()).normalized(); p = p + away * 0.28 * fl; z += 0.2 * fl * math.exp(-(f - bk) / 3.0)
            lean = -0.35 * fl; head = Euler((math.radians(10 * fl), math.radians(-20 * fl), math.radians(-30 * fl + 35 * (1 - fl))))
            sq = squash(f, bk, 0.22, 3.0)
            if f >= T["PLANT_POP"][0]:
                head = Euler((math.radians(-14), math.radians(6 * math.sin(f * 0.08)), math.radians(10)))
        if f >= T["HOPSOFA"][0]:                                   # hops onto the sofa
            u = ph(f, T["HOPSOFA"]); e = sst(u); tgt = CPOS.to_2d()
            p = CH_C.lerp(tgt, e); z = (0.075 * (1 - e) + (CPOS.z - 0.3) * e) + 0.9 * math.sin(math.pi * u)
            yaw = ang_lerp(face_cam, yaw_to(tgt - CH_C), ss(u * 3)); head = Euler((math.radians(-10), 0, 0))
    on_rug = f >= T["RUG_UNROLL"][1] and rug_inside(p.x, p.y)
    if f < T["HOPSOFA"][0]: z += 0.075 if on_rug else 0.0
    CH.location = Vector((p.x, p.y, z)); CH.rotation_euler = Euler((lean * math.cos(yaw) * 0 + 0, roll, yaw))
    if lean: CH.rotation_euler = (Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(lean, 3, 'X')).to_euler()
    CH.scale = sq_scale(sq, CHS); CH_HEAD.rotation_euler = head
    asleep = f >= T["HOPSOFA"][1]
    set_vis(CH, not asleep); set_vis(CHZ, asleep)
    if asleep:
        s2 = squash(f, T["HOPSOFA"][1], 0.2, 3.0); breathe = 0.015 * math.sin(f * 0.18)
        CHZ.scale = Vector((1 + 0.5 * s2, 1 + 0.5 * s2, 1 - s2 + breathe)) * E("CHSZ", "0.82")

# ---------------------------------------------------------------- generic option-set animation
def bob(f, i, amp=0.06): return Vector((0, 0, amp * math.sin(f * 2 * math.pi / 52.0 + i * 1.3)))
def option_set(f, objs, slots, pops, sel_f, out_rng, chosen, base_rot, fscale, chosen_done):
    """pops in with overshoot, bobs, the chosen one pulses, the others shrink away. returns True if chosen() handled the chosen object"""
    for i, o in enumerate(objs):
        if i == chosen and f >= sel_f and chosen_done is not None:
            chosen_done(f, o); continue
        s = pop(f, pops[i]) * fscale
        if i != chosen and f >= out_rng[0]:
            k = 1 - sst(ph(f, (out_rng[0] + 2 * (i % 2), out_rng[1]))); s *= k
            o.rotation_euler = Euler((base_rot[0], base_rot[1], base_rot[2] + 2.5 * (1 - k)))
        else:
            o.rotation_euler = Euler((base_rot[0], base_rot[1], base_rot[2] + 0.12 * math.sin(f * 0.05 + i)))
        o.location = slots[i] + bob(f, i)
        o.scale = (max(s, 1e-4),) * 3; o.hide_render = s < 0.01

def sel_pulse(f, sel_f):
    u = f - sel_f
    if u < 0: return 0.0
    return 0.18 * math.sin(min(u, 12) / 12.0 * math.pi)

def fly(f, o, start, end, rng, rot0, rot1, s0, s1, arc=0.8, land=None, amp=0.28):
    u = ph(f, rng); e = sst(u)
    p = vlerp(start, end, e) + Vector((0, 0, arc * math.sin(math.pi * u)))
    o.location = p; o.rotation_euler = Euler(tuple(lerp(a, b, e) for a, b in zip(rot0, rot1)))
    s = lerp(s0, s1, e); sq = squash(f, land if land is not None else rng[1], amp)
    o.scale = sq_scale(sq, s); o.hide_render = False

# ---------------------------------------------------------------- per-frame state
SOFA_FS = E("SOFAFS", "0.78"); RUG_FS = 0.42; LAMP_FS = 0.8; PLANT_FS = 0.85; PAINT_FS = 0.85
def state(f):
    # keys: in the air at frame 0, bounce, settle
    hops = [(-5, 5, 0.95), (5, 12, 0.24), (12, 16, 0.08), (16, 19, 0.025)]
    kz = 0.0
    for a, b, h in hops:
        if a <= f < b:
            t = (f - a) / float(b - a)
            kz = h * (1 - (2 * t - 1) ** 2) if a > 0 else h * (1 - t * t)
    sp = clamp((19 - f) / 24.0)
    KEYS.location = KEY_POS + Vector((-0.35 * sp, 0.25 * sp, kz + 0.02))
    KEYS.rotation_euler = Euler((1.2 * sp * math.sin(f * 0.9), 0.8 * sp, 0.6 + 2.5 * sp))
    chibi_state(f)

    # --- sofas
    def cloud_chosen(f, o):
        _, p0, _ = SOFAS[CLOUD_I]
        if f < T["SOFA_FLY"][0]:
            s = SOFA_FS * (1 + sel_pulse(f, T["SOFA_SEL"])); o.location = p0 + bob(f, CLOUD_I); o.scale = (s,) * 3
            o.rotation_euler = Euler((0, 0, FACE_CAM)); o.hide_render = False
        else:
            fly(f, o, p0 + bob(T["SOFA_FLY"][0], CLOUD_I), SOFA_FINAL, T["SOFA_FLY"], (0, 0, FACE_CAM), (0, 0, SROT), SOFA_FS, 1.0, arc=0.5, amp=0.3)
    option_set(f, [s[0] for s in SOFAS], [s[1] for s in SOFAS], T["SOFA_POP"], T["SOFA_SEL"], T["SOFA_OUT"], CLOUD_I, (0, 0, FACE_CAM), SOFA_FS, cloud_chosen)
    for i, (o, p0, tw) in enumerate(SOFAS):
        if f < T["SOFA_SEL"] and not o.hide_render: o.rotation_euler = Euler((tw * 0.3, 0, FACE_CAM + tw + 0.08 * math.sin(f * 0.05 + i)))
    g = sst(ph(f, (T["SOFA_SEL"] - 4, T["SOFA_SEL"] + 8))) * (1 - sst(ph(f, (T["SOFA_FLY"][1], T["SOFA_FLY"][1] + 30))))
    _cb.inputs["Emission Strength"].default_value = 0.12 * (f < T["SOFA_FLY"][1]) * (f >= T["SOFA_POP"][CLOUD_I]) + 1.1 * g
    L_CG.location = SOFAS[CLOUD_I][0].location + Vector((0.2, -0.6, 0.5)); L_CG.data.energy = 70 * g

    # --- rugs
    def rug_chosen(f, o):
        p0 = RUG_SLOTS[RUG_I]; back = RUG_FINAL + Vector((0, RUG_RY, 0))
        r0 = E("ROLLR", "0.17")
        if f < T["RUG_FLY"][0]:
            s = RUG_FS * (1 + sel_pulse(f, T["RUG_SEL"])); o.location = p0 + bob(f, RUG_I); o.scale = (s,) * 3; o.rotation_euler = Euler((math.radians(55), 0, FACE_CAM))
            ROLL.hide_render = True; o.hide_render = False; return
        if f < T["RUG_UNROLL"][0]:                     # rolls up while flying to the back edge of its spot
            u = ph(f, T["RUG_FLY"]); e = sst(u)
            o.location = vlerp(p0, back + Vector((0, -0.05, 0.05)), e) + Vector((0, 0, 0.5 * math.sin(math.pi * u)))
            o.rotation_euler = Euler((lerp(math.radians(55), 0, e), 0, lerp(FACE_CAM, 0, e)))
            o.scale = Vector((lerp(RUG_FS, 1.0, e), lerp(RUG_FS, 0.03, e), lerp(RUG_FS, 1.0, e)))
            ROLL.hide_render = e < 0.12; ROLL.location = o.location + Vector((0, 0, r0)); ROLL.rotation_euler = o.rotation_euler
            ROLL.scale = Vector((RUG_RX * 0.95 * max(0.3, e), r0 * e, r0 * e)); return
        u = sst(ph(f, T["RUG_UNROLL"])); u = max(u, 0.03)          # unrolls toward the camera
        o.rotation_euler = Euler((0, 0, 0)); o.scale = Vector((1, u, 1)); o.location = Vector((RUG_FINAL.x, RUG_FINAL.y + RUG_RY * (1 - u), 0))
        rr = r0 * (1 - u) ** 0.7 + 0.001; ROLL.location = Vector((RUG_FINAL.x, RUG_FINAL.y + RUG_RY - 2 * RUG_RY * u, rr))
        ROLL.rotation_euler = Euler((f * -0.6, 0, 0)); ROLL.scale = Vector((RUG_RX * 0.95 * (1 - 0.5 * u), rr, rr)); ROLL.hide_render = u > 0.985
        s2 = squash(f, T["RUG_UNROLL"][1], 0.12, 3.0); o.scale = Vector((1 + 0.3 * s2, u * (1 + 0.3 * s2), 1 - s2)); o.hide_render = False
    if f < T["RUG_POP"][0]:
        for o in RUGS: o.hide_render = True
        ROLL.hide_render = True
    else:
        option_set(f, RUGS, RUG_SLOTS, T["RUG_POP"], T["RUG_SEL"], T["RUG_OUT"], RUG_I, (math.radians(55), 0, FACE_CAM), RUG_FS, rug_chosen)

    # --- lamps
    def lamp_chosen(f, o):
        p0 = LAMP_SLOTS[LAMP_I]
        if f < T["LAMP_UP"][0]:
            s = LAMP_FS * (1 + sel_pulse(f, T["LAMP_SEL"])); o.location = p0 + bob(f, LAMP_I); o.scale = (s,) * 3; o.rotation_euler = Euler((0, 0, FACE_CAM)); o.hide_render = False; return
        top = Vector((LAMP_FINAL.x, LAMP_FINAL.y, 2.6))
        if f < T["LAMP_FALL"][0]:
            u = sst(ph(f, T["LAMP_UP"])); o.location = vlerp(p0, top, u); o.rotation_euler = Euler((0, 0, lerp(FACE_CAM, 6.283, u))); o.scale = (lerp(LAMP_FS, 1.0, u),) * 3; return
        bk, b2 = T["LAMP_FALL"][1], T["LAMP_B2"]
        if f < bk: t = ph(f, T["LAMP_FALL"]); z = top.z * (1 - t * t)
        elif f < b2: t = (f - bk) / float(b2 - bk); z = 0.45 * (1 - (2 * t - 1) ** 2)
        else: z = 0.0
        o.location = Vector((LAMP_FINAL.x, LAMP_FINAL.y, z))
        wob = math.radians(14) * math.exp(-max(0, f - bk) / 8.0) * math.sin(max(0, f - bk) * 0.8) if f >= bk else 0.0
        o.rotation_euler = Euler((wob, wob * 0.5, 0.0))
        s_ = squash(f, bk, 0.35, 2.5) + squash(f, b2, 0.18, 2.5); o.scale = sq_scale(s_, 1.0); o.hide_render = False
    if f < T["LAMP_POP"][0]:
        for o in LAMPS: o.hide_render = True
    else:
        option_set(f, LAMPS, LAMP_SLOTS, T["LAMP_POP"], T["LAMP_SEL"], T["LAMP_OUT"], LAMP_I, (0, 0, FACE_CAM), LAMP_FS, lamp_chosen)

    # --- plants
    def plant_chosen(f, o):
        p0 = PLANT_SLOTS[PLANT_I]
        if f < T["PLANT_DROP"][0]:
            s = PLANT_FS * (1 + sel_pulse(f, T["PLANT_SEL"])); o.location = p0 + bob(f, PLANT_I); o.scale = (s,) * 3; o.rotation_euler = Euler((0, 0, FACE_CAM)); o.hide_render = False; return
        fly(f, o, p0, PLANT_FINAL, T["PLANT_DROP"], (0, 0, FACE_CAM), (0, 0, 0.3), PLANT_FS, 1.0, arc=0.3, amp=0.3)
    if f < T["PLANT_POP"][0]:
        for o in PLANTS: o.hide_render = True
    else:
        option_set(f, PLANTS, PLANT_SLOTS, T["PLANT_POP"], T["PLANT_SEL"], T["PLANT_OUT"], PLANT_I, (0, 0, FACE_CAM), PLANT_FS, plant_chosen)

    # --- paintings (face normal +x; facing the camera = rotate z by -45 deg)
    def paint_chosen(f, o):
        p0 = PAINT_SLOTS[PAINT_I]
        if f < T["PAINT_FLY"][0]:
            s = PAINT_FS * (1 + sel_pulse(f, T["PAINT_SEL"])); o.location = p0 + bob(f, PAINT_I); o.scale = (s,) * 3; o.rotation_euler = Euler((0, 0, -FACE_CAM)); o.hide_render = False; return
        u = ph(f, T["PAINT_FLY"]); e = sst(u)
        o.location = vlerp(p0, PAINT_FINAL, e) + Vector((0.4 * math.sin(math.pi * u), 0, 0.2 * math.sin(math.pi * u)))
        wob = math.radians(8) * math.exp(-max(0, f - T["PAINT_FLY"][1]) / 6.0) * math.sin(max(0, f - T["PAINT_FLY"][1]) * 0.9) if f >= T["PAINT_FLY"][1] else 0.0
        o.rotation_euler = Euler((wob, 0, lerp(-FACE_CAM, 0, e))); s = lerp(PAINT_FS, 1.0, e); o.scale = (s,) * 3; o.hide_render = False
    if f < T["PAINT_POP"][0]:
        for o in PAINTS: o.hide_render = True
    else:
        option_set(f, PAINTS, PAINT_SLOTS, T["PAINT_POP"], T["PAINT_SEL"], T["PAINT_OUT"], PAINT_I, (0, 0, -FACE_CAM), PAINT_FS, paint_chosen)

    # --- sparkle bursts
    for o, f0, p in BURSTS:
        u = (f - f0) / 14.0
        if 0 <= u <= 1:
            o.hide_render = False; k = math.sin(math.pi * u) * (0.6 + 0.8 * u); o.location = p + Vector((0, 0, 0.25 * u)); o.scale = (max(k, 1e-3),) * 3; o.rotation_euler = (0, 0, u * 1.5)
        else: o.hide_render = True
    fk = sst(ph(f, (T["SOFA_POP"][0] - 6, T["SOFA_POP"][0] + 20))) * (1 - sst(ph(f, (T["NIGHT"][0] - 20, T["NIGHT"][0]))))
    FIELD.hide_render = fk < 0.02; FIELD.scale = (max(fk, 1e-3),) * 3; FIELD.rotation_euler = (0, 0, f * 0.004)
    FIELD.location = FIELD_C + Vector((0, 0, 0.08 * math.sin(f * 0.03)))

    # --- day -> night
    n = sst(ph(f, T["NIGHT"])); d = 1 - n
    L_WIN.data.energy = E("WIN", "36000") * d + E("MOON", "15000") * n
    L_WIN.data.color = tuple(lerp(a, b, n) for a, b in zip((1.0, 0.76, 0.46), (0.52, 0.66, 1.0)))
    L_KEY.data.energy = E("KEY", "900") * d; L_RIM.data.energy = E("RIM", "1800") * d; L_FILL.data.energy = E("FILL", "200") * d
    L_RIMN.data.energy = E("RIMN", "500") * n; L_FILLN.data.energy = E("FILLN", "140") * n
    lampon = 0.0 if f < T["LAMP_FALL"][1] else (0.25 + 0.75 * n)
    L_LAMP.data.energy = E("LAMPW", "90") * lampon; L_LAMPUP.data.energy = E("LAMPW2", "12") * lampon
    M_LAMPCAP.inputs["Emission Strength"].default_value = E("LAMPE", "4.0") * (0.35 + 0.65 * n) if f >= T["LAMP_FALL"][1] else 1.2
    V_CARD.outputs[0].default_value = n; V_BACK.outputs[0].default_value = n
    MOON.scale = (max(n, 1e-3),) * 3; MOON.hide_render = n < 0.02
    BEAM_ST.outputs[0].default_value = E("BEAM", "0.42") * d + E("BEAMN", "0.16") * n
    BEAM_EM.inputs["Color"].default_value = (*[lerp(a, b, n) for a, b in zip((1.0, 0.8, 0.55), (0.55, 0.68, 1.0))], 1)
    M_MOTE.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = E("MOTE", "6") * (d + 0.5 * n)
    MOTES.location = Vector((0.04 * math.sin(f * 0.02), 0.03 * math.cos(f * 0.017), 0.05 * math.sin(f * 0.013)))
    bg.inputs[0].default_value = (*[lerp(a, b, n) for a, b in zip(srgb("0b0d18"), srgb("0a1024"))], 1); bg.inputs[1].default_value = 0.25
    FLIES.hide_render = n < 0.05; FLIES.location = FLIES_C + Vector((0.05 * math.sin(f * 0.05), 0.05 * math.cos(f * 0.04), 0.06 * math.sin(f * 0.06)))
    FLIES.scale = (max(n, 1e-3),) * 3
    sc.view_settings.exposure = E("EXPO", "0.0")

    # --- camera (slow dolly/orbit, mild DOF)
    t, az, el, dist = cam_at(f)
    t = t + Vector((0.03 * math.sin(f * 0.021), 0.03 * math.cos(f * 0.017), 0.02 * math.sin(f * 0.013)))
    orbit(t, az, el, dist, LENS)
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (Vector(t) - cam.location).length; cam_d.dof.aperture_fstop = E("FSTOP", "0.55") * dist / 13.0

# ====================================================================== RENDER
r = sc.render; r.resolution_percentage = 100; r.engine = 'CYCLES'; cy = sc.cycles; cy.samples = SAMP; cy.device = 'CPU'; cy.seed = 3
cy.use_adaptive_sampling = True; cy.adaptive_threshold = E("ADTH", "0.05"); cy.adaptive_min_samples = 4
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 3; cy.transparent_max_bounces = 8; cy.volume_bounces = 0
cy.sample_clamp_indirect = 3.0; cy.blur_glossy = 0.5; cy.caustics_reflective = False; cy.caustics_refractive = False
cy.use_denoising = True
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
r.threads_mode = 'AUTO'; sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = "AgX - Medium High Contrast"
except Exception: pass
r.image_settings.file_format = 'PNG'
if os.environ.get("FRAMES"): FL = [int(x) for x in os.environ["FRAMES"].split(",") if x.strip()]
else: FL = list(range(int(os.environ.get("START", "0")), int(os.environ.get("END", str(NF - 1))) + 1))
os.makedirs("frames", exist_ok=True)
for f in sorted(FL):
    sc.frame_set(f); state(f); bpy.context.view_layer.update()
    r.filepath = os.path.abspath("frames/%04d.png" % f); bpy.ops.render.render(write_still=True); print("FRAME", f, flush=True)
print("DONE")
