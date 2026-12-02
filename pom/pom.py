"""POMEGRANATE REGROWS (SaW Short) - stylized miniature diorama, built only with code (Blender 4.3.2 Cycles).
blender -b -P pom.py -- hook  OUT.png   frame 0: cracked pomegranate on the soil, red arils spilling (golden light)
blender -b -P pom.py -- night OUT.png   grown little pomegranate tree with glowing red fruit at dusk/night
env: RX RY SAMP + many look knobs (see E(...) calls)"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, Euler, Quaternion, noise
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "..", "ug")          # CC0 Poly Haven wood textures already in the repo
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["hook"]
MODE = argv[0]; ARG = argv[1] if len(argv) > 1 else ""
SAMP = int(os.environ.get("SAMP", "48")); RX, RY = int(os.environ.get("RX", "540")), int(os.environ.get("RY", "960"))
def E(k, d): return float(os.environ.get(k, d))
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
exec(open(os.path.join(TEX, "helpers_from_cabin.py")).read())
C = {}
for cn in ("00_set", "01_table", "02_base", "03_ground", "04_fruit", "05_tree", "06_fx"):
    c_ = bpy.data.collections.new(cn); sc.collection.children.link(c_); C[cn] = c_
M = {}
def rnd(a, b): return random.uniform(a, b)
def basis(X, Y, Z): return Matrix((X, Y, Z)).transposed().to_4x4()
def nodes(m): return m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
def _catmull(pts, n_per=6):
    """smooth Catmull-Rom resample of a polyline (keeps end points)"""
    P = [Vector(p) for p in pts]
    if len(P) < 3: return [P[0].lerp(P[-1], i / (n_per * 2)) for i in range(n_per * 2 + 1)]
    Q = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for k in range(n_per):
            t = k / n_per; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1]); return out
def bm_tube(bm, pts, radii, mi=0, seg=12, n_per=6, cap0=True, cap1=True, smooth=True):
    """one continuous smooth swept tube (no beaded joints): Catmull-Rom path, parallel-transport frames, rounded end caps.
    radii: one per control point (interpolated) or a function r(t)."""
    path = _catmull(pts, n_per); n = len(path)
    if callable(radii): rf = radii
    else:
        R_ = list(radii)
        def rf(t, R_=R_):
            x = t * (len(R_) - 1); i = min(int(x), len(R_) - 2); f = x - i; return R_[i] * (1 - f) + R_[i + 1] * f
    T = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
    up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    X = up.cross(T[0]).normalized(); frames = []
    for i in range(n):
        if i:
            X = X - T[i] * X.dot(T[i]); X = X.normalized() if X.length > 1e-6 else frames[-1][0]
        frames.append((X, T[i].cross(X).normalized()))
    rings = []; vs_all = []
    def ring(c, X_, Y_, r):
        rr = [bm.verts.new(c + (X_ * math.cos(a) + Y_ * math.sin(a)) * r) for a in [j / seg * 6.283185 for j in range(seg)]]
        vs_all.extend(rr); return rr
    def capring(i, sgn):
        X_, Y_ = frames[i]; r0 = rf(i / (n - 1)); out = []
        for k in (1, 2, 3):
            a = k / 4 * math.pi / 2; out.append(ring(path[i] + T[i] * sgn * r0 * math.sin(a), X_, Y_, r0 * math.cos(a)))
        tip = bm.verts.new(path[i] + T[i] * sgn * r0); vs_all.append(tip); return out, tip
    for i in range(n): X_, Y_ = frames[i]; rings.append(ring(path[i], X_, Y_, max(1e-4, rf(i / (n - 1)))))
    def stitch(ra, rb):
        for j in range(seg):
            f = bm.faces.new((ra[j], ra[(j + 1) % seg], rb[(j + 1) % seg], rb[j])); f.material_index = mi; f.smooth = smooth
    for ra, rb in zip(rings, rings[1:]): stitch(ra, rb)
    for flag, i, sgn in ((cap0, 0, -1), (cap1, n - 1, 1)):
        if not flag:
            f = bm.faces.new(rings[i][::-1] if sgn < 0 else rings[i]); f.material_index = mi; continue
        cr, tip = capring(i, sgn); chain = [rings[i]] + cr
        for ra, rb in zip(chain, chain[1:]):
            if sgn > 0: stitch(ra, rb)
            else: stitch(rb, ra)
        last = chain[-1]
        for j in range(seg):
            f = bm.faces.new((last[j], last[(j + 1) % seg], tip) if sgn > 0 else (last[(j + 1) % seg], last[j], tip)); f.material_index = mi; f.smooth = smooth
    return vs_all
def box_uv(o, scale=1.0):
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            co = lp.vert.co
            lp[uv].uv = (co.x * scale, co.y * scale) if ax == 2 else ((co.x * scale, co.z * scale) if ax == 1 else (co.y * scale, co.z * scale))
    bm.to_mesh(me); bm.free()
def add_attr(me, name, vals, kind='FLOAT'):
    a = me.attributes.new(name, kind, 'POINT')
    if kind == 'FLOAT_COLOR': a.data.foreach_set("color", [x for c in vals for x in (*c, 1.0)])
    else: a.data.foreach_set("value", vals)
def bevel(o, w=0.015, seg=2):
    b = o.modifiers.new("bv", 'BEVEL'); b.width = w; b.segments = seg; b.limit_method = 'ANGLE'; return b
def obj(name, bm, mats, coll, smooth=False):
    o = new_obj(name, mesh_from_bm(name, bm, mats), C[coll])
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    return o
def bm_beam(bm, a, b, r, mi=0, seg=8):
    a, b = Vector(a), Vector(b); Z = (b - a); Lz = Z.length; Z.normalize()
    up = Vector((0, 0, 1)) if abs(Z.z) < 0.95 else Vector((1, 0, 0))
    X = up.cross(Z).normalized(); Y = Z.cross(X)
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=1.0); vs = res["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ basis(X, Y, Z) @ Matrix.Diagonal((1, 1, Lz, 1)), verts=vs)
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi; f.smooth = True
    return vs
def bm_obox(bm, a, b, w, h, mi=0):
    """box from point a to b (long axis), width w (horizontal), height h"""
    a, b = Vector(a), Vector(b); Z = b - a; Lz = Z.length; Z.normalize()
    up = Vector((0, 0, 1)) if abs(Z.z) < 0.95 else Vector((1, 0, 0))
    X = up.cross(Z).normalized(); Y = Z.cross(X)
    r = bmesh.ops.create_cube(bm, size=1.0); vs = r["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ basis(X, Y, Z) @ Matrix.Diagonal((w, h, Lz, 1)), verts=vs)
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi
    return vs
def rock_blob(bm, c, r, flat_=0.6, seed=0.0, sub=2, mi=0):
    res = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0); vs = res["verts"]
    sy = rnd(0.75, 1.1)
    for v in vs:
        d = v.co.normalized(); k = 1 + 0.2 * noise.noise(d * 1.7 + Vector((seed, seed * 1.3, 0))) + 0.05 * noise.noise(d * 5 + Vector((seed, 0, 2)))
        v.co = Vector((d.x * r * k, d.y * r * k * sy, d.z * r * k * flat_)) + Vector(c)
    for f in {f for v in vs for f in v.link_faces}: f.smooth = True; f.material_index = mi
    return vs
def mat_noise(name, cols, scale=4.0, rough=0.9, bump=0.3, detail=8.0, coords="Object"):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = detail
    nz.inputs["Roughness"].default_value = 0.6; L.new(tc.outputs[coords], nz.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.3; e[0].color = (*srgb(cols[0]), 1); e[1].position = 0.7; e[1].color = (*srgb(cols[-1]), 1)
    for i, c in enumerate(cols[1:-1]): e.new(0.3 + 0.4 * (i + 1) / (len(cols) - 1)).color = (*srgb(c), 1)
    L.new(nz.outputs["Fac"], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough
    if bump:
        n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = scale * 6; n2.inputs["Detail"].default_value = 10; L.new(tc.outputs[coords], n2.inputs["Vector"])
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.02
        L.new(n2.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
def grass_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "col"; L.new(at.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.42; b.inputs["Specular IOR Level"].default_value = 0.45
    tr = N.new("ShaderNodeBsdfTranslucent"); hs = N.new("ShaderNodeHueSaturation"); hs.inputs["Value"].default_value = 1.3; hs.inputs["Saturation"].default_value = 1.15
    L.new(at.outputs["Color"], hs.inputs["Color"]); L.new(hs.outputs[0], tr.inputs["Color"])
    mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.32; L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m
M["grass"] = grass_mat("grass")
def pebble_mat():
    m = bpy.data.materials.new("pebble"); m.use_nodes = True; N, L, b = nodes(m)
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "rnd"
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements; cr.color_ramp.interpolation = 'CONSTANT'
    e[0].position = 0.0; e[0].color = (*srgb("8a8275"), 1); e[1].position = 0.86; e[1].color = (*srgb("a59c8c"), 1)
    for p_, h_ in ((0.14, "6f675c"), (0.3, "9c9384"), (0.45, "7d7466"), (0.6, "b3aa9a"), (0.74, "5f5850")): e.new(p_).color = (*srgb(h_), 1)
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 14; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 0.35
    L.new(at.outputs["Fac"], cr.inputs[0]); L.new(cr.outputs[0], mx.inputs[6]); L.new(nz.outputs["Color"], mx.inputs[7]); L.new(mx.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.62
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.2; L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
M["pebble"] = pebble_mat()

def blade(bm, cols, p, h, w, seed):
    a = rnd(0, 6.283); lean = rnd(0.05, 0.45) + 0.25 * random.random() ** 3
    d = Vector((math.cos(a), math.sin(a), 0)); side = Vector((-math.sin(a), math.cos(a), 0)) * w
    tw_ = rnd(-0.6, 0.6); dry = random.random() < 0.07
    c0 = random.choice(GRASS_DRY if dry else GRASS_PAL); c1 = random.choice(GRASS_DRY if dry else GRASS_TIP)
    segs = 4; prev = None
    for s in range(segs + 1):
        t = s / segs; q = Vector(p) + d * (lean * h * t * t) + Vector((0, 0, h * t * (1 - 0.18 * lean * t)))
        sd = side.copy(); sd.rotate(Matrix.Rotation(tw_ * t, 3, 'Z'))
        ww = (1 - t) ** 0.7 + 0.04
        vl = bm.verts.new(q - sd * ww); vr = bm.verts.new(q + sd * ww)
        k = t ** 1.3; c = tuple(c0[i] * (1 - k) * (0.55 + 0.45 * t) / 0.55 * 0.55 + c1[i] * k for i in range(3))
        cols.extend([c, c])
        if prev: f = bm.faces.new((prev[0], prev[1], vr, vl)); f.smooth = True
        prev = (vl, vr)


# fast primitives: copy a cached template (bmesh ops on a huge bmesh are O(N) per call)
_TPL = {}
def _tpl(sub):
    if sub not in _TPL:
        b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1.0)
        _TPL[sub] = ([v.co.copy() for v in b.verts], [[v.index for v in f.verts] for f in (b.verts.index_update() or b.faces)]); b.free()
    return _TPL[sub]
def fsphere(bm, c, r, sub=2, sc_=(1, 1, 1), rotq=None, warp=None):
    co, fs = _tpl(sub); c = Vector(c); vs = []
    for p in co:
        q = Vector((p.x * sc_[0], p.y * sc_[1], p.z * sc_[2])) * r
        if warp: q = warp(q)
        if rotq is not None: q = rotq @ q
        vs.append(bm.verts.new(c + q))
    for f in fs: bm.faces.new([vs[i] for i in f]).smooth = True
    return vs

# ====================================================================== MATERIALS (procedural + CC0 wood)
M["soil"] = mat_noise("soil", ["241509", "3a2414", "4f321c", "2e1c0f"], scale=6.0, rough=0.95, bump=0.7)
M["soil_dark"] = mat_noise("soil_dark", ["1c1008", "2e1c10"], scale=8.0, rough=0.9, bump=0.5)
M["table"] = pbr("table_wood", "fine_grained_wood", uvscale=1.0, tint="e0a068", rough_mul=0.8)
_tn = M["table"].node_tree; _tb = _tn.nodes["Principled BSDF"]; _src = _tb.inputs["Base Color"].links[0].from_socket
_tc = _tn.nodes.new("ShaderNodeTexCoord"); _vl = _tn.nodes.new("ShaderNodeVectorMath"); _vl.operation = 'LENGTH'; _tn.links.new(_tc.outputs["Object"], _vl.inputs[0])
_mr = _tn.nodes.new("ShaderNodeMapRange"); _mr.inputs["From Min"].default_value = E("TFADE0", "4.6"); _mr.inputs["From Max"].default_value = E("TFADE1", "10"); _mr.inputs["To Min"].default_value = 1.0; _mr.inputs["To Max"].default_value = E("TFADEK", "0.08")
_tn.links.new(_vl.outputs["Value"], _mr.inputs["Value"])
_mx = _tn.nodes.new("ShaderNodeMix"); _mx.data_type = 'RGBA'; _mx.blend_type = 'MULTIPLY'; _mx.inputs[0].default_value = 1.0
_tn.links.new(_src, _mx.inputs[6]); _tn.links.new(_mr.outputs[0], _mx.inputs[7]); _tn.links.new(_mx.outputs[2], _tb.inputs["Base Color"])   # table fades to dark away from the diorama
M["base"] = flat("base_slab", "17120f", 0.45, coat=0.3)
M["leaf_dry"] = mat_noise("dry_leaf", ["6a3a1a", "9a5e2a", "b8803e"], scale=3, rough=0.7)
M["bark"] = mat_noise("bark", ["3e2616", "5c3a22", "70482a", "4a2e1a"], scale=5.0, rough=0.85, bump=0.8, detail=10)
M["stem"] = flat("stem", "4a3018", 0.7)
def vmat(name, rough=0.55, trans=0.0, bump=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "col"; L.new(at.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if coat: b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.15
    if bump:
        tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 40; L.new(tc.outputs["Object"], nz.inputs["Vector"])
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    if trans:
        tr = N.new("ShaderNodeBsdfTranslucent"); L.new(at.outputs["Color"], tr.inputs["Color"])
        mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = trans; L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
        L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m
M["moss"] = vmat("moss", rough=0.8, bump=0.6)
M["leaf"] = vmat("leaf", rough=0.35, trans=E("LEAFTR", "0.3"), coat=0.3)
def rind_mat(name, glow=0.0):
    m = mat_noise(name, ["6e0a10", "a8141c", "c92a26", "d8452c"], scale=2.5, rough=0.32, bump=0.08)
    N, L, b = nodes(m); b.inputs["Coat Weight"].default_value = 0.6; b.inputs["Coat Roughness"].default_value = 0.12
    b.inputs["Subsurface Weight"].default_value = 0.15; b.inputs["Subsurface Radius"].default_value = (0.6, 0.1, 0.08)
    if glow:
        b.inputs["Emission Color"].default_value = (*srgb("e8180e"), 1); b.inputs["Emission Strength"].default_value = glow
    return m
M["rind"] = rind_mat("rind", E("RGLOW", "0.0") if MODE == "hook" else E("RGLOWN", "0.35"))
M["pith"] = mat_noise("pith", ["e2a67e", "f0c49a", "d98a6a"], scale=9, rough=0.55, bump=0.25)
M["aril"] = flat("aril", "a3001a", 0.1, coat=1.0)
_ab = M["aril"].node_tree.nodes["Principled BSDF"]
_ab.inputs["Subsurface Weight"].default_value = E("ARSSS", "0.5"); _ab.inputs["Subsurface Radius"].default_value = (1.0, 0.05, 0.08); _ab.inputs["Subsurface Scale"].default_value = 0.08
_ab.inputs["Emission Color"].default_value = (*srgb("ff1030"), 1); _ab.inputs["Emission Strength"].default_value = E("AREM", "0.05")
M["juice"] = flat("juice", "5e0010", 0.08, coat=1.0)
M["fly"] = light_mat("firefly", "ffe27a", "ffcc33", strength=E("FLY", "7"))

# ====================================================================== LAYOUT (1 unit ~ 2.5 cm of the miniature)
S = 4.0; BH = 0.7                       # half size of the square base, slab height
IMP = Vector((0.15, 0.0))               # where the fruit lands (hook)
TRK = Vector((0.0, 0.3))                # trunk position (night)
CEN = IMP if MODE == "hook" else TRK
PATCH = E("PATCH", "1.9") if MODE == "hook" else E("PATCHN", "1.25")
def gz(x, y):
    p = Vector((x, y)); r = p.length
    h = BH + 0.24 + 0.07 * noise.noise(Vector((x * 0.6, y * 0.6, 2.0))) + 0.03 * noise.noise(Vector((x * 2.0, y * 2.0, 5.0)))
    h += 0.16 * math.exp(-(r / 2.6) ** 2)
    e = min(S - abs(x), S - abs(y)); h = BH + 0.12 + (h - BH - 0.12) * min(1.0, max(0.0, e / 0.35))
    if MODE == "hook":
        d = (p - IMP).length; h += -0.13 * math.exp(-(d / 0.95) ** 2) + 0.07 * math.exp(-((d - 1.35) / 0.28) ** 2)
    return h
def in_patch(x, y, pad=0.0):
    p = Vector((x, y)) - CEN; a = math.atan2(p.y, p.x)
    rr = PATCH * (1 + 0.12 * math.sin(a * 3 + 1.0) + 0.07 * math.sin(a * 7 + 2.0)) + pad
    return p.length < rr
def on_base(x, y, m=0.06): return abs(x) < S - m and abs(y) < S - m
def keep_green(x, y): return on_base(x, y) and not in_patch(x, y)

# ====================================================================== TABLE + BASE
bm = bmesh.new(); r_ = bmesh.ops.create_grid(bm, x_segments=4, y_segments=4, size=110)
o = obj("01_table", bm, [M["table"]], "01_table"); o.rotation_euler = (0, 0, math.radians(8)); box_uv(o, 0.09)
bm = bmesh.new(); bm_box(bm, (0, 0, BH / 2), (2 * S + 0.16, 2 * S + 0.16, BH))
o = obj("02_base", bm, [M["base"]], "02_base"); bevel(o, 0.05, 3)
# ground: heightfield grid + skirt down to the slab
def ground():
    bm = bmesh.new(); n = int(2 * S / E("GSTEP", "0.07")); V = []
    for j in range(n + 1):
        row = []
        for i in range(n + 1):
            x = -S + 2 * S * i / n; y = -S + 2 * S * j / n; row.append(bm.verts.new((x, y, gz(x, y))))
        V.append(row)
    for j in range(n):
        for i in range(n): bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i])).smooth = True
    bnd = [e for e in bm.edges if e.is_boundary]
    ex = bmesh.ops.extrude_edge_only(bm, edges=bnd)
    for v in [g for g in ex["geom"] if isinstance(g, bmesh.types.BMVert)]: v.co.z = BH - 0.02
    return obj("03_ground", bm, [M["soil"]], "03_ground")
ground()

# moss clumps (stylized cushions of little balls)
MOSS = [srgb(h) for h in ("5c6e1c", "75862a", "8f9a30", "4a5e18", "a2a63c", "687a22", "3e5216")]
def moss(n, seed):
    random.seed(seed); bm = bmesh.new(); cols = []; k = 0; t = 0
    while k < n and t < n * 30:
        t += 1; x = rnd(-S, S); y = rnd(-S, S)
        if not keep_green(x, y): continue
        if noise.noise(Vector((x * 0.7, y * 0.7, 9.0))) < -0.35 and random.random() < 0.7: continue
        k += 1; base = random.choice(MOSS); r0 = rnd(0.12, 0.3)
        for b_ in range(random.randint(4, 9)):
            a = rnd(0, 6.283); d = r0 * random.random() ** 0.5
            px, py = x + math.cos(a) * d, y + math.sin(a) * d
            if not on_base(px, py, 0.04) or in_patch(px, py): continue
            rr = rnd(0.06, 0.13) * (1.2 - d / r0 * 0.4)
            vs = fsphere(bm, (px, py, gz(px, py) + rr * 0.25), rr, 2, (1, 1, rnd(0.55, 0.85)))
            jit = rnd(0.85, 1.15); c = tuple(min(1, ch * jit) for ch in base); cols.extend([c] * len(vs))
    me = mesh_from_bm("03_moss", bm, [M["moss"]]); add_attr(me, "col", cols, 'FLOAT_COLOR'); return new_obj("03_moss", me, C["03_ground"])
moss(int(E("MOSSN", "900")), 5)

# grass tufts
GRASS_PAL = [srgb(h) for h in ("4f7a1e", "5e8a24", "6f9a2c", "7fa834", "8aa63a", "5a7d24")]
GRASS_TIP = [srgb(h) for h in ("a8c84e", "c2c86a", "b4cf5a", "d0c070")]
GRASS_DRY = [srgb(h) for h in ("a08a4a", "b89c5a", "c6aa6a")]
M["grass"] = grass_mat("grass")
def tufts(n, seed):
    random.seed(seed); bm = bmesh.new(); cols = []; k = 0
    while k < n:
        x = rnd(-S, S); y = rnd(-S, S)
        if not keep_green(x, y) or in_patch(x, y, 0.15): continue
        k += 1; h0 = rnd(0.25, 0.6)
        for b_ in range(random.randint(6, 14)):
            px, py = x + rnd(-0.1, 0.1), y + rnd(-0.1, 0.1)
            if not on_base(px, py, 0.03): continue
            blade(bm, cols, (px, py, gz(px, py) - 0.02), h0 * rnd(0.6, 1.2), rnd(0.018, 0.03), b_)
    me = mesh_from_bm("03_grass", bm, [M["grass"]]); add_attr(me, "col", cols, 'FLOAT_COLOR'); return new_obj("03_grass", me, C["03_ground"])
tufts(int(E("TUFTN", "160")), 6)

# pebbles + a few fallen leaves
def pebbles(n, seed, near=False):
    random.seed(seed); bm = bmesh.new(); rv = []; k = 0; t = 0
    while k < n and t < n * 40:
        t += 1; x = rnd(-S, S); y = rnd(-S, S)
        if not on_base(x, y, 0.15): continue
        if near and not (in_patch(x, y, 0.35) and not in_patch(x, y, -0.25)): continue
        r = rnd(0.05, 0.2) if near else rnd(0.07, 0.28)
        vs = rock_blob(bm, (x, y, gz(x, y) + r * 0.15), r, rnd(0.45, 0.7), seed=k * 1.7 + seed); rr = random.random(); rv.extend([rr] * len(vs)); k += 1
    me = mesh_from_bm("03_peb%d" % seed, bm, [M["pebble"]]); add_attr(me, "rnd", rv); return new_obj("03_peb%d" % seed, me, C["03_ground"])
pebbles(22, 12); pebbles(16, 13, near=True)
def leaf_shape(bm, c, X, Y, Lg, W, curl=0.06, mi=0, nseg=8):
    """lanceolate pomegranate leaf: two rows of verts along X, width W, slight midrib fold"""
    Z = X.cross(Y).normalized(); prev = None
    for i in range(nseg + 1):
        t = i / nseg; w = W * math.sin(math.pi * min(1, t * 1.05)) ** 0.8 * (1 - 0.3 * t)
        p = c + X * (Lg * t) + Z * (curl * math.sin(math.pi * t))
        a = bm.verts.new(p - Y * w + Z * w * 0.25); m = bm.verts.new(p); b = bm.verts.new(p + Y * w + Z * w * 0.25)
        if prev:
            f1 = bm.faces.new((prev[0], prev[1], m, a)); f2 = bm.faces.new((prev[1], prev[2], b, m)); f1.smooth = f2.smooth = True
            f1.material_index = f2.material_index = mi
        prev = (a, m, b)
def ground_leaves(n, seed):
    random.seed(seed); bm = bmesh.new(); cols = []
    k = 0
    while k < n:
        x = rnd(-S + 0.4, S - 0.4); y = rnd(-S + 0.4, S - 0.4)
        if in_patch(x, y, -0.2) and random.random() < 0.6: continue
        k += 1; a = rnd(0, 6.283); X = Vector((math.cos(a), math.sin(a), 0.03)); Y = Vector((-math.sin(a), math.cos(a), 0))
        nv0 = len(bm.verts); leaf_shape(bm, Vector((x, y, gz(x, y) + 0.06)), X, Y, rnd(0.4, 0.6), rnd(0.12, 0.16), curl=0.04)
        c = random.choice([srgb("b8742e"), srgb("9a5a22"), srgb("c9963e"), srgb("6e8a2a")]); cols.extend([c] * (len(bm.verts) - nv0))
    me = mesh_from_bm("03_leaves", bm, [M["leaf"]]); add_attr(me, "col", cols, 'FLOAT_COLOR'); o = new_obj("03_leaves", me, C["03_ground"])
    o.modifiers.new("s", 'SOLIDIFY').thickness = 0.012; return o
ground_leaves(int(E("GLEAF", "9")), 14)

# ====================================================================== POMEGRANATE BUILDERS
def fruit_bm(bm, R, crown=True, mi=0):
    """lightly hexagonal, slightly flattened pomegranate body + calyx crown (on +Z)"""
    res = bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0); vs = res["verts"]
    for v in vs:
        d = v.co.normalized(); ph = math.atan2(d.y, d.x)
        k = 1 + 0.035 * math.cos(6 * ph) * (1 - d.z * d.z) + 0.02 * noise.noise(d * 2.2)
        v.co = Vector((d.x * R * k, d.y * R * k, d.z * R * 0.9 * (1 + 0.06 * max(0, -d.z))))
    for f in {f for v in vs for f in v.link_faces}: f.smooth = True; f.material_index = mi
    if crown:
        top = Vector((0, 0, R * 0.88))
        bm_cyl(bm, top + Vector((0, 0, R * 0.1)), R * 0.2, R * 0.24, mi, seg=16, r2=R * 0.17)
        for j in range(6):
            a = j / 6 * 6.283 + 0.2; d = Vector((math.cos(a), math.sin(a), 0))
            b0 = top + Vector((0, 0, R * 0.2)) + d * R * 0.14
            tip = b0 + d * R * 0.2 + Vector((0, 0, R * 0.17))
            vs2 = bm_cyl(bm, Vector((0, 0, 0)), R * 0.07, R * 0.26, mi, seg=6, r2=0.0)
            q = Vector((0, 0, 1)).rotation_difference((tip - b0).normalized())
            bmesh.ops.transform(bm, matrix=Matrix.Translation((b0 + tip) / 2) @ q.to_matrix().to_4x4(), verts=vs2)
    return bm
def aril(bm, c, r, axis, cols=None):
    q = Vector((0, 0, 1)).rotation_difference(axis.normalized())
    def warp(p): return Vector((p.x + 0.25 * r * (p.z / (r * 1.25)) ** 2, p.y, p.z))
    return fsphere(bm, c, r, 2, (0.92, 0.92, 1.12), rotq=q, warp=warp)

def build_cracked():
    R = E("FR", "1.0")
    n = Vector((E("CNX", "0.1"), E("CNY", "-0.35"), E("CNZ", "0.93"))).normalized()   # crack plane normal (faces camera/up)
    pc = Vector((0, 0, E("CPZ", "0.05")))
    parts = []
    for which in ("bowl", "cap"):
        bm = bmesh.new(); fruit_bm(bm, R, crown=(which == "cap"))
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        r_ = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=pc, plane_no=n, clear_outer=(which == "bowl"), clear_inner=(which == "cap"))
        cut_e = [e for e in r_["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        # jagged crack edge: push cut-ring verts in/out of the plane
        cut_v = {v for e in cut_e for v in e.verts}
        u = n.orthogonal().normalized(); w = n.cross(u)
        for v in cut_v:
            dv = v.co - pc; a = math.atan2(dv.dot(w), dv.dot(u))
            v.co += n * (0.07 * R * math.sin(a * 9.0) * (1 if which == "bowl" else 1) + 0.03 * R * math.sin(a * 23))
        try: cap_faces = bmesh.ops.edgeloop_fill(bm, edges=cut_e)["faces"]
        except Exception as ex:
            print("edgeloop_fill failed", ex); cap_faces = bmesh.ops.holes_fill(bm, edges=cut_e, sides=0)["faces"]
        for f in cap_faces: f.material_index = 1; f.smooth = False
        bmesh.ops.triangulate(bm, faces=cap_faces)
        # arils packed on the cut face (bulging out of it)
        out = n if which == "bowl" else -n
        rr = math.sqrt(max(0.01, R * R - pc.dot(n) ** 2)) * E("ARCOV", "0.93")
        bma = bmesh.new(); random.seed(41 if which == "bowl" else 42)
        step = E("ARSTEP", "0.12") * R; ix = int(rr / step) + 1
        for i in range(-ix, ix + 1):
            for j in range(-ix, ix + 1):
                x_ = (i + 0.5 * (j % 2)) * step + rnd(-0.03, 0.03); y_ = j * step * 0.88 + rnd(-0.03, 0.03)
                if x_ * x_ + y_ * y_ > rr * rr: continue
                if random.random() < E("ARGAP", "0.05"): continue        # little gaps show the pale pith
                p = pc + u * x_ + w * y_ + out * rnd(0.03, 0.08) * R
                ax = (out * 1.0 + u * rnd(-0.5, 0.5) + w * rnd(-0.5, 0.5))
                aril(bma, p, R * rnd(0.065, 0.08), ax)
                if random.random() < E("AR2", "0.55"): aril(bma, p + out * 0.09 * R + u * rnd(-0.06, 0.06) + w * rnd(-0.06, 0.06), R * rnd(0.06, 0.078), ax + u * rnd(-0.6, 0.6))
        o = obj("04_" + which, bm, [M["rind"], M["pith"], M["aril"]], "04_fruit")
        oa = obj("04_" + which + "_arils", bma, [M["aril"]], "04_fruit"); oa.parent = o
        parts.append((o, out))
    bowl, cap = parts[0][0], parts[1][0]
    # bowl: sits in the little crater, cut face up toward the camera
    bowl.location = (IMP.x, IMP.y, 0); bowl.rotation_euler = (math.radians(E("BRX", "8")), math.radians(E("BRY", "-10")), 0)
    # cap: tipped over to the right-back, its red inside facing the camera
    tgt = Vector((E("CTX", "0.6"), E("CTY", "-0.3"), E("CTZ", "-0.75"))).normalized()
    q = (-n).rotation_difference(tgt); cap.rotation_mode = 'QUATERNION'; cap.rotation_quaternion = q
    cap.location = (IMP.x + E("CAPX", "1.75"), IMP.y + E("CAPY", "0.55"), 0)
    bpy.context.view_layer.update()
    for o in (bowl, cap):   # rest on the ground (slightly sunk)
        mw = o.matrix_world; zs = [(mw @ v.co).z for v in o.data.vertices]; c = mw.translation
        o.location.z += gz(c.x, c.y) - min(zs) - E("SINK", "0.12")
    # spilled arils + juice drops + thrown soil crumbs
    random.seed(77); bm = bmesh.new(); bmj = bmesh.new(); bmc = bmesh.new()
    spill_dir = Vector((E("SPX", "-0.25"), E("SPY", "-1.0"))).normalized()
    for k in range(int(E("SPILL", "110"))):
        d = 0.9 + 1.5 * random.random() ** 1.6; a = rnd(-0.9, 0.9)
        v2 = Vector((spill_dir.x * math.cos(a) - spill_dir.y * math.sin(a), spill_dir.x * math.sin(a) + spill_dir.y * math.cos(a))) * d
        x, y = IMP.x + v2.x, IMP.y + v2.y
        if not on_base(x, y, 0.2): continue
        r = R * rnd(0.075, 0.095); ax = Vector((rnd(-1, 1), rnd(-1, 1), rnd(-0.2, 0.3)))
        aril(bm, (x, y, gz(x, y) + r * 0.55), r, ax)
    for k in range(int(E("SPILL2", "18"))):        # some arils around the cap too
        a = rnd(0, 6.283); d = rnd(0.6, 1.2); x = cap.location.x + math.cos(a) * d; y = cap.location.y - abs(math.sin(a)) * d
        r = R * rnd(0.075, 0.09); aril(bm, (x, y, gz(x, y) + r * 0.55), r, Vector((rnd(-1, 1), rnd(-1, 1), 0.2)))
    for k in range(14):
        a = rnd(-1.2, 1.2); d = rnd(0.9, 2.0); v2 = spill_dir * d; v2.rotate(Matrix.Rotation(a, 2))
        x, y = IMP.x + v2.x, IMP.y + v2.y; rr_ = rnd(0.05, 0.13)
        fsphere(bmj, (x, y, gz(x, y) + 0.005), rr_, 2, (1, rnd(0.6, 1.0), 0.12))
    for k in range(60):
        a = rnd(0, 6.283); d = rnd(1.1, 1.9); x = IMP.x + math.cos(a) * d; y = IMP.y + math.sin(a) * d
        rr_ = rnd(0.03, 0.08); rock_blob(bmc, (x, y, gz(x, y) + rr_ * 0.3), rr_, 0.6, seed=k * 0.7)
    obj("04_spill", bm, [M["aril"]], "04_fruit", smooth=True)
    obj("04_juice", bmj, [M["juice"]], "04_fruit", smooth=True)
    obj("04_crumbs", bmc, [M["soil_dark"]], "04_fruit", smooth=True)
    return bowl, cap

def build_tree():
    random.seed(91); bm = bmesh.new()
    z0 = gz(TRK.x, TRK.y) - 0.05; TH = E("TH", "3.0")
    trunk = [Vector((TRK.x, TRK.y, z0)), Vector((TRK.x + 0.1, TRK.y, z0 + TH * 0.35)), Vector((TRK.x - 0.08, TRK.y + 0.05, z0 + TH * 0.7)), Vector((TRK.x + 0.05, TRK.y, z0 + TH))]
    bm_tube(bm, trunk, [0.42, 0.26, 0.22, 0.18], seg=14, n_per=6)
    for j in range(5):                                       # root flare
        a = j / 5 * 6.283 + 0.4; d = Vector((math.cos(a), math.sin(a), 0))
        p0 = trunk[0] + Vector((0, 0, 0.45)); p1 = trunk[0] + d * 0.55 + Vector((0, 0, 0.08)); p2 = trunk[0] + d * 1.0 + Vector((0, 0, -0.06))
        bm_tube(bm, [p0, p1, p2], [0.16, 0.1, 0.03], seg=8, n_per=5)
    tips = []
    for j in range(int(E("NBR", "6"))):
        a = j / 6 * 6.283 + rnd(-0.3, 0.3); d = Vector((math.cos(a), math.sin(a), 0))
        zb = z0 + TH * rnd(0.6, 0.95); p0 = Vector((TRK.x, TRK.y, zb))
        L = rnd(1.4, 2.1); up = rnd(0.9, 1.4)
        p1 = p0 + d * L * 0.45 + Vector((0, 0, up * 0.5)); p2 = p0 + d * L + Vector((0, 0, up))
        bm_tube(bm, [p0, p1, p2], [0.14, 0.09, 0.04], seg=8, n_per=5); tips.append(p2)
    tips.append(Vector((TRK.x, TRK.y, z0 + TH + 1.1)))
    bm_tube(bm, [trunk[-1], Vector((TRK.x, TRK.y, z0 + TH + 1.1))], [0.17, 0.06], seg=10)
    obj("05_trunk", bm, [M["bark"]], "05_tree")
    # canopy: puffy cartoon blobs + leaf cards on their surface
    LEAFC = [srgb(h) for h in ("2f6a1e", "3e7f24", "4f912a", "62a032", "7aae3a", "558a2a")]
    bmb = bmesh.new(); blobs = []
    for i, t in enumerate(tips):
        for k in range(2 if i < len(tips) - 1 else 3):
            c = t + Vector((rnd(-0.5, 0.5), rnd(-0.5, 0.5), rnd(-0.1, 0.6))); r = rnd(0.85, 1.2)
            vs = bm_sphere(bmb, (0, 0, 0), 1.0, 0, sub=3)
            for v in vs:
                d = v.co.normalized(); kk = 1 + 0.12 * noise.noise(d * 2.0 + c) ; v.co = c + Vector((d.x * r * kk, d.y * r * kk, d.z * r * kk * 0.82))
            blobs.append((c, r))
    M["canopy"] = flat("canopy", "1d3f14", 0.95); new_obj("05_canopy", mesh_from_bm("05_canopy", bmb, [M["canopy"]]), C["05_tree"])
    bml = bmesh.new(); cols = []
    for k in range(int(E("NLEAF", "4200"))):
        c, r = random.choice(blobs); d = Vector((rnd(-1, 1), rnd(-1, 1), rnd(-0.7, 1))).normalized()
        p = c + Vector((d.x * r, d.y * r, d.z * r * 0.82)) * rnd(0.97, 1.08)
        X = (d + Vector((rnd(-0.6, 0.6), rnd(-0.6, 0.6), rnd(-0.3, 0.5)))).normalized(); Y = X.cross(d).normalized()
        if Y.length < 0.1: continue
        nv0 = len(bml.verts); leaf_shape(bml, p - X * 0.1, X, Y, rnd(0.38, 0.55), rnd(0.07, 0.1), curl=0.05, nseg=5)
        base = random.choice(LEAFC); lift = 1.0 + 0.25 * max(0, d.z); cols.extend([tuple(min(1, ch * lift) for ch in base)] * (len(bml.verts) - nv0))
    me = mesh_from_bm("05_leaves", bml, [M["leaf"]]); add_attr(me, "col", cols, 'FLOAT_COLOR'); new_obj("05_leaves", me, C["05_tree"])
    # hanging glowing pomegranates
    random.seed(5); bmf = bmesh.new(); bms = bmesh.new(); fruits = []
    cand = sorted(blobs, key=lambda b: -(Vector((b[0].x, b[0].y)) - TRK).length)
    NF = int(E("NFRUIT", "11"))
    def inside(p, m=0.0):
        return any(((p.x - c.x) / (r + m)) ** 2 + ((p.y - c.y) / (r + m)) ** 2 + ((p.z - c.z) / ((r + m) * 0.82)) ** 2 < 1.0 for c, r in blobs)
    zlo = min(c.z - r * 0.82 for c, r in blobs); zhi = max(c.z for c, r in blobs)
    for k in range(400):
        if len(fruits) >= NF: break
        a = math.radians(rnd(-175, -5) if k % 4 else rnd(-180, 180))       # mostly the camera (front) side
        z = rnd(zlo + 0.2, zlo + (zhi - zlo) * 0.8); R = rnd(0.3, 0.4)
        p = Vector((TRK.x, TRK.y, z)); dr = Vector((math.cos(a), math.sin(a), 0))
        for i in range(80):
            if not inside(p, E("FOUTM", "0.2")): break
            p += dr * 0.08
        if (Vector((p.x, p.y)) - TRK).length > E("FMAXR", "3.6"): continue
        p += dr * R * 0.55; d = dr
        if any((p - q).length < 0.85 for q in fruits): continue
        fruits.append(p)
        b2 = bmesh.new(); fruit_bm(b2, R, crown=True)
        vs_ = b2.verts[:]; tilt = Euler((rnd(-0.4, 0.4), rnd(-0.4, 0.4) + math.pi, rnd(0, 6.28))).to_matrix().to_4x4()
        bmesh.ops.transform(b2, matrix=Matrix.Translation(p) @ tilt, verts=vs_)
        me_ = bpy.data.meshes.new("tmp"); b2.to_mesh(me_); b2.free(); bmf.from_mesh(me_); bpy.data.meshes.remove(me_)
        bm_beam(bms, p + Vector((0, 0, R * 0.8)), p + Vector((0, 0, R * 0.8)) - d * 0.35 + Vector((0, 0, 0.35)), 0.025, seg=6)
    o = obj("05_fruits", bmf, [M["rind"]], "05_tree"); obj("05_stems", bms, [M["stem"]], "05_tree")
    for i, p in enumerate(fruits):   # each fruit throws a soft red glow on the leaves
        d = bpy.data.lights.new("L_fruit%d" % i, 'POINT'); d.energy = E("FGLOW", "25"); d.color = (1.0, 0.28, 0.14); d.shadow_soft_size = 0.3
        lo = new_obj("L_fruit%d" % i, d, C["05_tree"]); lo.location = p + (p - Vector((TRK.x, TRK.y, p.z))).normalized() * 0.5 + Vector((0, 0, -0.25))
    # a couple of fallen fruit / arils near the trunk to hint the loop, fireflies
    bmp = bmesh.new(); fruit_bm(bmp, 0.38, crown=True); o = obj("05_fallen", bmp, [M["rind"]], "05_tree")
    fx, fy = TRK.x + E("FFX", "1.5"), TRK.y + E("FFY", "-1.3"); o.location = (fx, fy, gz(fx, fy) + 0.28); o.rotation_euler = (1.2, 0.3, 0.6)
    random.seed(3); bmy = bmesh.new()
    for k in range(int(E("NFLY", "22"))):
        a = rnd(0, 6.283); d = rnd(2.2, 3.6); p = Vector((TRK.x + math.cos(a) * d, TRK.y + math.sin(a) * d * 0.8, gz(0, 0) + rnd(0.6, 5.5)))
        fsphere(bmy, p, rnd(0.03, 0.05), 1)
    o = obj("06_fireflies", bmy, [M["fly"]], "06_fx"); o["light"] = 1.0
    return fruits

# ====================================================================== LIGHT / WORLD / CAMERA
wd = bpy.data.worlds.new("world"); sc.world = wd; wd.use_nodes = True; bg = wd.node_tree.nodes["Background"]
cam_d = bpy.data.cameras.new("cam"); cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24; cam_d.clip_start = 0.05; cam_d.clip_end = 400
cam_d.dof.use_dof = True; cam_d.dof.aperture_blades = 7
cam = new_obj("camera", cam_d, C["00_set"]); sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = RX, RY
def look(pos, target, lens):
    cam.location = Vector(pos); d = Vector(target) - Vector(pos); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam_d.lens = lens
def orbit(target, az, el, dist, lens):
    a, e = math.radians(az), math.radians(el); t = Vector(target)
    look(t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist, t, lens)
def spot(name, target, az, el, dist, energy, col, size=45, blend=0.8, radius=1.5):
    d = bpy.data.lights.new(name, 'SPOT'); d.energy = energy; d.color = col; d.spot_size = math.radians(size); d.spot_blend = blend; d.shadow_soft_size = radius
    o = new_obj(name, d, C["00_set"]); a, e = math.radians(az), math.radians(el); t = Vector(target)
    o.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    o.rotation_euler = (t - o.location).to_track_quat('-Z', 'Y').to_euler(); return o
def area(name, target, az, el, dist, energy, col, size=6):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.color = col; d.size = size
    o = new_obj(name, d, C["00_set"]); a, e = math.radians(az), math.radians(el); t = Vector(target)
    o.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    o.rotation_euler = (t - o.location).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o


def backdrop(cols, strength):
    """soft gradient sky card far behind the table (camera-only, out of focus)"""
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in ((-90, 48, -2), (90, 48, -2), (90, 48, 70), (-90, 48, 70))]; bm.faces.new(vs)
    m = bpy.data.materials.new("backdrop"); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; N.remove(N["Principled BSDF"])
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], sp.inputs[0])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = cols[0][0]; e[0].color = (*srgb(cols[0][1]), 1); e[1].position = cols[-1][0]; e[1].color = (*srgb(cols[-1][1]), 1)
    for p_, h_ in cols[1:-1]: e.new(p_).color = (*srgb(h_), 1)
    L.new(sp.outputs["Z"], cr.inputs[0]); em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = strength
    L.new(cr.outputs[0], em.inputs["Color"]); L.new(em.outputs[0], N["Material Output"].inputs["Surface"])
    o = obj("00_backdrop", bm, [m], "00_set")
    for a in ("visible_diffuse", "visible_glossy", "visible_shadow", "visible_transmission", "visible_volume_scatter"): setattr(o, a, False)
    return o

if MODE == "hook":
    build_cracked()
    backdrop([(0.0, "2a160c"), (0.12, "1a1018"), (0.4, "070912")], E("HBACK", "1.0"))
    g0 = gz(IMP.x, IMP.y)
    bg.inputs[0].default_value = (*srgb("0b0f1c"), 1); bg.inputs[1].default_value = E("HWORLD", "0.2")
    spot("L_key", (IMP.x, IMP.y, g0), E("HKAZ", "-35"), E("HKEL", "32"), 26, E("HKEY", "42000"), (1.0, 0.72, 0.45), size=E("HKSZ", "24"), blend=0.9, radius=2.5)
    area("L_rim", (IMP.x, IMP.y, g0 + 0.5), E("HRAZ", "150"), 25, 14, E("HRIM", "2500"), (1.0, 0.55, 0.3), size=5)
    area("L_fill", (IMP.x, IMP.y, g0), 20, 40, 16, E("HFILL", "500"), (0.6, 0.7, 1.0), size=10)
    tgt = Vector((IMP.x + E("HCTX", "0.8"), IMP.y + E("HCTY", "0.25"), g0 + E("HCTZ", "0.2")))
    orbit(tgt, E("HCAZ", "10"), E("HCEL", "48"), E("HCD", "15.5"), E("HLENS", "50"))
    cam_d.shift_y = E("HSHY", "0.0")
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (Vector((IMP.x + 0.5, IMP.y - 0.3, g0 + 0.5)) - cam.location).length; cam_d.dof.aperture_fstop = E("HFSTOP", "0.5")
    sc.view_settings.exposure = E("HEXPO", "0.0")
elif MODE == "night":
    build_tree()
    backdrop([(0.0, "6a2e2a"), (0.1, "3a2240"), (0.3, "141a3a"), (0.6, "05070f")], E("NBACK", "0.32"))
    g0 = gz(TRK.x, TRK.y)
    bg.inputs[0].default_value = (*srgb("0d1630"), 1); bg.inputs[1].default_value = E("NWORLD", "0.4")
    area("L_moon", (0, 0, g0 + 3), E("NMAZ", "160"), 40, 20, E("NMOON", "9000"), (0.55, 0.68, 1.0), size=10)
    area("L_bluefill", (0, 0, g0 + 2), -25, 25, 20, E("NFILL", "1200"), (0.5, 0.62, 1.0), size=14)
    spot("L_dusk", (0, 0, g0 + 1), E("NDAZ", "-60"), 12, 28, E("NDUSK", "14000"), (1.0, 0.5, 0.25), size=40, blend=0.9, radius=3)
    tgt = Vector((E("NCTX", "0.3"), E("NCTY", "0.0"), g0 + E("NCTZ", "3.1")))
    orbit(tgt, E("NCAZ", "18"), E("NCEL", "16"), E("NCD", "23.5"), E("NLENS", "50"))
    cam_d.shift_y = E("NSHY", "0.0")
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (Vector((TRK.x, TRK.y - 1.0, g0 + 2.0)) - cam.location).length; cam_d.dof.aperture_fstop = E("NFSTOP", "0.3")
    sc.view_settings.exposure = E("NEXPO", "0.3")
print("CAM", tuple(round(c, 2) for c in cam.location), cam_d.lens)

# ====================================================================== RENDER
r = sc.render; r.resolution_percentage = 100; r.engine = 'CYCLES'; cy = sc.cycles; cy.samples = SAMP; cy.device = 'CPU'; cy.seed = 3
cy.use_adaptive_sampling = True; cy.adaptive_threshold = E("ADTH", "0.02"); cy.adaptive_min_samples = 16
cy.max_bounces = 8; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 6; cy.transparent_max_bounces = 8; cy.volume_bounces = 1
cy.sample_clamp_indirect = 3.0; cy.blur_glossy = 0.5; cy.caustics_reflective = False; cy.caustics_refractive = False
cy.use_denoising = True
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
r.threads_mode = 'AUTO'; sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = "AgX - Medium High Contrast"
except Exception: pass
r.image_settings.file_format = 'PNG'
if os.environ.get("SAVEBLEND") == "1": bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "pom_%s.blend" % MODE))
if not os.environ.get("NORENDER"):
    r.filepath = os.path.abspath(ARG or (MODE + ".png")); bpy.ops.render.render(write_still=True)
print("DONE")
