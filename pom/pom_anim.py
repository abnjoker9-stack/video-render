"""POMEGRANATE REGROWS - ANIMATION (SaW Short). blender -b -P pom_anim.py ; env FRAMES=0,20,.. RX RY SAMP
(was: POMEGRANATE REGROWS (SaW Short) - stylized miniature diorama, built only with code (Blender 4.3.2 Cycles).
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


# ====================================================================== POM ANIM (12 fps timelapse, cutaway soil)
FPS = 12; NF = int(E("NFRAMES", "288"))
def clamp(x, a=0.0, b=1.0): return a if x < a else (b if x > b else x)
def ss(x): x = clamp(x); return x * x * (3 - 2 * x)
def sst(x): x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10)
def ph(f, rng): return clamp((f - rng[0]) / float(rng[1] - rng[0]))
def lerp(a, b, t): return a + (b - a) * t
def vlerp(a, b, t): return Vector(a).lerp(Vector(b), t)

# ---------------------------------------------------------------- materials
M["soil"] = mat_noise("soil", ["241509", "3a2414", "4f321c", "2e1c0f"], scale=6.0, rough=0.95, bump=0.7)
M["soil_dark"] = mat_noise("soil_dark", ["1c1008", "2e1c10"], scale=8.0, rough=0.9, bump=0.5)
M["table"] = pbr("table_wood", "fine_grained_wood", uvscale=1.0, tint="e0a068", rough_mul=0.8)
_tn = M["table"].node_tree; _tb = _tn.nodes["Principled BSDF"]; _src = _tb.inputs["Base Color"].links[0].from_socket
_tc = _tn.nodes.new("ShaderNodeTexCoord"); _vl = _tn.nodes.new("ShaderNodeVectorMath"); _vl.operation = 'LENGTH'; _tn.links.new(_tc.outputs["Object"], _vl.inputs[0])
_mr = _tn.nodes.new("ShaderNodeMapRange"); _mr.inputs["From Min"].default_value = E("TFADE0", "4.5"); _mr.inputs["From Max"].default_value = E("TFADE1", "11"); _mr.inputs["To Min"].default_value = 1.0; _mr.inputs["To Max"].default_value = 0.0
_tn.links.new(_vl.outputs["Value"], _mr.inputs["Value"])
_mx = _tn.nodes.new("ShaderNodeMix"); _mx.data_type = 'RGBA'; _mx.blend_type = 'MULTIPLY'; _mx.inputs[0].default_value = 1.0
_tn.links.new(_src, _mx.inputs[6]); _tn.links.new(_mr.outputs[0], _mx.inputs[7]); _tn.links.new(_mx.outputs[2], _tb.inputs["Base Color"])
_rr = _tn.nodes.new("ShaderNodeMath"); _rr.operation = 'MAXIMUM'; _rr.inputs[1].default_value = 0.0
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
M["leaf"] = vmat("leaf", rough=0.45, trans=E("LEAFTR", "0.35"), coat=0.15)

ROTV = {}       # material name -> Value node driving decay (0 fresh .. 1 rotten)
def add_rot(m, brown, key):
    """mix the material's base colour toward a rotten brown by a Value node set per frame"""
    N, L, b = nodes(m)
    lk = b.inputs["Base Color"].links
    src = lk[0].from_socket if lk else None
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MIX'
    if src is not None: L.new(src, mx.inputs[6])
    else: mx.inputs[6].default_value = b.inputs["Base Color"].default_value[:]
    mx.inputs[7].default_value = (*srgb(brown), 1)
    v = N.new("ShaderNodeValue"); v.outputs[0].default_value = 0.0; L.new(v.outputs[0], mx.inputs[0])
    L.new(mx.outputs[2], b.inputs["Base Color"]); ROTV[key] = v
def skin_mat(name, glow=False):
    """matte leathery pomegranate skin: deep red with yellow-pink blush, fine leather bump"""
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord")
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 2.2; n1.inputs["Detail"].default_value = 6; L.new(tc.outputs["Object"], n1.inputs["Vector"])
    c1 = N.new("ShaderNodeValToRGB"); e = c1.color_ramp.elements
    e[0].position = 0.35; e[0].color = (*srgb("6c0c12"), 1); e[1].position = 0.7; e[1].color = (*srgb("b3261f"), 1); e.new(0.52).color = (*srgb("951a1a"), 1)
    L.new(n1.outputs["Fac"], c1.inputs[0])
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 1.3; n2.inputs["Detail"].default_value = 3; L.new(tc.outputs["Object"], n2.inputs["Vector"])
    c2 = N.new("ShaderNodeValToRGB"); e2 = c2.color_ramp.elements; e2[0].position = 0.55; e2[0].color = (0, 0, 0, 1); e2[1].position = 0.72; e2[1].color = (1, 1, 1, 1)
    L.new(n2.outputs["Fac"], c2.inputs[0])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; L.new(c2.outputs[0], mx.inputs[0]); L.new(c1.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (*srgb("c9733f"), 1)
    L.new(mx.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = E("SKROUGH", "0.58"); b.inputs["Coat Weight"].default_value = 0.12; b.inputs["Coat Roughness"].default_value = 0.4
    n3 = N.new("ShaderNodeTexNoise"); n3.inputs["Scale"].default_value = 70; n3.inputs["Detail"].default_value = 4; L.new(tc.outputs["Object"], n3.inputs["Vector"])
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 28; L.new(tc.outputs["Object"], vo.inputs["Vector"])
    ad = N.new("ShaderNodeMath"); ad.operation = 'ADD'; L.new(n3.outputs["Fac"], ad.inputs[0]); L.new(vo.outputs["Distance"], ad.inputs[1])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.18; bp.inputs["Distance"].default_value = 0.01
    L.new(ad.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    if glow:
        b.inputs["Emission Color"].default_value = (*srgb("e8180e"), 1); b.inputs["Emission Strength"].default_value = 0.0
    return m
M["skin"] = skin_mat("skin"); add_rot(M["skin"], "3a2414", "skin")
M["skin_tree"] = skin_mat("skin_tree", glow=True)
M["pith"] = mat_noise("pith", ["e8d3a6", "f2e4c0", "dcc08e"], scale=9, rough=0.5, bump=0.15); add_rot(M["pith"], "4a3420", "pith")
_pb = M["pith"].node_tree.nodes["Principled BSDF"]; _pb.inputs["Subsurface Weight"].default_value = 0.2; _pb.inputs["Subsurface Radius"].default_value = (0.5, 0.4, 0.2); _pb.inputs["Subsurface Scale"].default_value = 0.05
M["membrane"] = flat("membrane", "f4e7c2", 0.45); add_rot(M["membrane"], "4a3420", "membrane")
_mb = M["membrane"].node_tree.nodes["Principled BSDF"]; _mb.inputs["Subsurface Weight"].default_value = 0.3; _mb.inputs["Subsurface Radius"].default_value = (0.5, 0.4, 0.3); _mb.inputs["Subsurface Scale"].default_value = 0.03
def aril_mat(name):
    m = flat(name, "a10c26", 0.08, coat=0.6, trans=E("ARTR", "0.55"), ior=1.38)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Subsurface Weight"].default_value = 0.3; b.inputs["Subsurface Radius"].default_value = (1.0, 0.08, 0.1); b.inputs["Subsurface Scale"].default_value = 0.05
    b.inputs["Emission Color"].default_value = (*srgb("ff1a30"), 1); b.inputs["Emission Strength"].default_value = E("AREM", "0.04")
    return m
M["aril"] = aril_mat("aril"); add_rot(M["aril"], "3a1a12", "aril")
M["seed"] = aril_mat("seed"); add_rot(M["seed"], "d9c49a", "seed")        # hero seed: red aril flesh rots away -> cream seed
M["juice"] = flat("juice", "5e0010", 0.08, coat=1.0)
M["fly"] = light_mat("firefly", "ffe27a", "ffcc33", strength=E("FLY", "7"))
M["root"] = flat("root", "f3ecdc", 0.5)
_rb = M["root"].node_tree.nodes["Principled BSDF"]; _rb.inputs["Subsurface Weight"].default_value = 0.35; _rb.inputs["Subsurface Radius"].default_value = (0.6, 0.5, 0.35); _rb.inputs["Subsurface Scale"].default_value = 0.04
M["sprout"] = flat("sprout", "79b23e", 0.42); _sb = M["sprout"].node_tree.nodes["Principled BSDF"]; _sb.inputs["Subsurface Weight"].default_value = 0.2; _sb.inputs["Subsurface Radius"].default_value = (0.3, 0.6, 0.2)
M["stem_pale"] = flat("stem_pale", "d8d8a8", 0.5)
M["stem_red"] = flat("stem_red", "8a3a2a", 0.5)

def section_mat():
    """layered soil seen through the cut (strata by height + mottling)"""
    m = bpy.data.materials.new("section"); m.use_nodes = True; N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sp.inputs[0])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 6; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mm = N.new("ShaderNodeMath"); mm.operation = 'MULTIPLY_ADD'; L.new(nz.outputs["Fac"], mm.inputs[0]); mm.inputs[1].default_value = 0.35; L.new(sp.outputs["Z"], mm.inputs[2])
    dv = N.new("ShaderNodeMath"); dv.operation = 'DIVIDE'; L.new(mm.outputs[0], dv.inputs[0]); dv.inputs[1].default_value = BH + 0.45
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.08; e[0].color = (*srgb("5a3a22"), 1); e[1].position = 0.95; e[1].color = (*srgb("1e1209"), 1)
    for p_, h_ in ((0.25, "6b4a2c"), (0.38, "4a2f1a"), (0.55, "5a3b20"), (0.72, "3a2412"), (0.85, "2a190c")): e.new(p_).color = (*srgb(h_), 1)
    L.new(dv.outputs[0], cr.inputs[0])
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 22; n2.inputs["Detail"].default_value = 8; L.new(tc.outputs["Object"], n2.inputs["Vector"])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 0.45
    L.new(cr.outputs[0], mx.inputs[6]); L.new(n2.outputs["Color"], mx.inputs[7])
    hs = N.new("ShaderNodeHueSaturation"); hs.inputs["Value"].default_value = 1.6; L.new(mx.outputs[2], hs.inputs["Color"]); L.new(hs.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.03
    L.new(n2.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
S = E("S", "3.6"); BH = E("BH", "2.2")
M["section"] = section_mat()

# ====================================================================== LAYOUT
FACE_Y = -(S + 0.08)                     # front cut face of the soil block
TRK = Vector((E("TRKX", "0.35"), -S + 0.14))  # trunk / sprout position
IMP = Vector((TRK.x, -S + 1.05))         # where the first fruit lands
CEN = Vector((TRK.x, -S + 0.6)); PATCH = E("PATCH", "1.5")
def gz(x, y):
    p = Vector((x, y)); r = p.length
    h = BH + 0.24 + 0.07 * noise.noise(Vector((x * 0.6, y * 0.6, 2.0))) + 0.03 * noise.noise(Vector((x * 2.0, y * 2.0, 5.0)))
    h += 0.16 * math.exp(-(r / 2.6) ** 2)
    e = min(S - abs(x), S - abs(y)); h = BH + 0.12 + (h - BH - 0.12) * min(1.0, max(0.0, e / 0.35))
    return h
def in_patch(x, y, pad=0.0):
    p = Vector((x, y)) - CEN; a = math.atan2(p.y, p.x)
    rr = PATCH * (1 + 0.12 * math.sin(a * 3 + 1.0) + 0.07 * math.sin(a * 7 + 2.0)) + pad
    return p.length < rr
def on_base(x, y, m=0.06): return abs(x) < S - m and abs(y) < S - m
def keep_green(x, y): return on_base(x, y) and not in_patch(x, y)
GTOP = BH + 0.12                          # ground height at the front edge

# ---------------------------------------------------------------- table + soil block (cutaway front)
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=4, y_segments=4, size=110)
o = obj("01_table", bm, [M["table"]], "01_table"); o.rotation_euler = (0, 0, math.radians(8)); box_uv(o, 0.09)
bm = bmesh.new(); bm_box(bm, (0, 0, (BH + 0.1) / 2), (2 * S + 0.16, 2 * S + 0.16, BH + 0.1))
o = obj("02_block", bm, [M["section"]], "02_base"); bevel(o, 0.03, 2)
bm = bmesh.new(); bm_box(bm, (0, 0, 0.06), (2 * S + 0.3, 2 * S + 0.3, 0.12))
M["tray"] = flat("tray", "2a1a10", 0.5, coat=0.3); o = obj("02_tray", bm, [M["tray"]], "02_base"); bevel(o, 0.03, 2)
def ground():
    bm = bmesh.new(); n = int(2 * S / E("GSTEP", "0.08")); V = []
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
# stones + specks pressed into the cut face
random.seed(21); bm = bmesh.new(); rv = []
for k in range(int(E("FSTONE", "34"))):
    x = rnd(-S + 0.15, S - 0.15); z = rnd(0.25, BH - 0.15)
    if abs(x - TRK.x) < 0.5 and z > BH - 0.9: continue
    r = rnd(0.04, 0.14); vs = rock_blob(bm, (x, FACE_Y + r * 0.2, z), r, 0.7, seed=k * 1.3); rr = random.random(); rv.extend([rr] * len(vs))
    for v in vs: v.co.y = FACE_Y + (v.co.y - FACE_Y) * 0.6
me = mesh_from_bm("02_facestones", bm, [M["pebble"]]); add_attr(me, "rnd", rv); new_obj("02_facestones", me, C["02_base"])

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
moss(int(E("MOSSN", "800")), 5)
GRASS_PAL = [srgb(h) for h in ("4f7a1e", "5e8a24", "6f9a2c", "7fa834", "8aa63a", "5a7d24")]
GRASS_TIP = [srgb(h) for h in ("a8c84e", "c2c86a", "b4cf5a", "d0c070")]
GRASS_DRY = [srgb(h) for h in ("a08a4a", "b89c5a", "c6aa6a")]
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
tufts(int(E("TUFTN", "140")), 6)
def pebbles(n, seed, near=False):
    random.seed(seed); bm = bmesh.new(); rv = []; k = 0; t = 0
    while k < n and t < n * 40:
        t += 1; x = rnd(-S, S); y = rnd(-S, S)
        if not on_base(x, y, 0.15): continue
        if near and not (in_patch(x, y, 0.35) and not in_patch(x, y, -0.25)): continue
        if (Vector((x, y)) - IMP).length < 1.0 or (Vector((x, y)) - TRK).length < 0.5: continue
        r = rnd(0.05, 0.2) if near else rnd(0.07, 0.28)
        vs = rock_blob(bm, (x, y, gz(x, y) + r * 0.15), r, rnd(0.45, 0.7), seed=k * 1.7 + seed); rr = random.random(); rv.extend([rr] * len(vs)); k += 1
    me = mesh_from_bm("03_peb%d" % seed, bm, [M["pebble"]]); add_attr(me, "rnd", rv); return new_obj("03_peb%d" % seed, me, C["03_ground"])
pebbles(20, 12); pebbles(12, 13, near=True)
def leaf_shape(bm, c, X, Y, Lg, W, curl=0.06, mi=0, nseg=8, round_=False):
    Z = X.cross(Y).normalized(); prev = None
    for i in range(nseg + 1):
        t = i / nseg
        w = W * (math.sin(math.pi * t) ** 0.6 if round_ else math.sin(math.pi * min(1, t * 1.05)) ** 0.8 * (1 - 0.3 * t))
        p = c + X * (Lg * t) + Z * (curl * math.sin(math.pi * t))
        a = bm.verts.new(p - Y * w + Z * w * 0.25); m = bm.verts.new(p); b = bm.verts.new(p + Y * w + Z * w * 0.25)
        if prev:
            f1 = bm.faces.new((prev[0], prev[1], m, a)); f2 = bm.faces.new((prev[1], prev[2], b, m)); f1.smooth = f2.smooth = True
            f1.material_index = f2.material_index = mi
        prev = (a, m, b)
def ground_leaves(n, seed):
    random.seed(seed); bm = bmesh.new(); cols = []; k = 0
    while k < n:
        x = rnd(-S + 0.4, S - 0.4); y = rnd(-S + 0.4, S - 0.4)
        if in_patch(x, y, 0.0): continue
        k += 1; a = rnd(0, 6.283); X = Vector((math.cos(a), math.sin(a), 0.03)); Y = Vector((-math.sin(a), math.cos(a), 0))
        nv0 = len(bm.verts); leaf_shape(bm, Vector((x, y, gz(x, y) + 0.06)), X, Y, rnd(0.4, 0.6), rnd(0.12, 0.16), curl=0.04)
        c = random.choice([srgb("b8742e"), srgb("9a5a22"), srgb("c9963e"), srgb("6e8a2a")]); cols.extend([c] * (len(bm.verts) - nv0))
    me = mesh_from_bm("03_leaves", bm, [M["leaf"]]); add_attr(me, "col", cols, 'FLOAT_COLOR'); o = new_obj("03_leaves", me, C["03_ground"])
    o.modifiers.new("s", 'SOLIDIFY').thickness = 0.012; return o
ground_leaves(int(E("GLEAF", "8")), 14)

# ====================================================================== POMEGRANATE
def fruit_bm(bm, R, crown=True, mi=0):
    """slightly six-sided, flattened pomegranate body + thick calyx crown with 6 pointed sepals (+Z)"""
    res = bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0); vs = res["verts"]
    for v in vs:
        d = v.co.normalized(); ph_ = math.atan2(d.y, d.x)
        k = 1 + 0.045 * math.cos(6 * ph_) * (1 - d.z * d.z) + 0.025 * noise.noise(d * 2.2)
        sh = 1 + 0.07 * max(0, d.z) * (1 - d.z)                     # little shoulders under the crown
        v.co = Vector((d.x * R * k * sh, d.y * R * k * sh, d.z * R * 0.88 * (1 + 0.06 * max(0, -d.z))))
    for f in {f for v in vs for f in v.link_faces}: f.smooth = True; f.material_index = mi
    if crown:
        top = Vector((0, 0, R * 0.84))
        bm_cyl(bm, top + Vector((0, 0, R * 0.12)), R * 0.17, R * 0.3, mi, seg=18, r2=R * 0.2)
        for j in range(6):
            a = j / 6 * 6.283 + 0.2; d = Vector((math.cos(a), math.sin(a), 0))
            b0 = top + Vector((0, 0, R * 0.25)) + d * R * 0.15
            tip = b0 + d * R * 0.17 + Vector((0, 0, R * 0.16))
            vs2 = bm_cyl(bm, Vector((0, 0, 0)), R * 0.075, R * 0.22, mi, seg=8, r2=0.004)
            q = Vector((0, 0, 1)).rotation_difference((tip - b0).normalized())
            bmesh.ops.transform(bm, matrix=Matrix.Translation((b0 + tip) / 2) @ q.to_matrix().to_4x4(), verts=vs2)
    return bm
_ATPL = None
def aril(bm, c, r, axis, mi=0):
    """faceted, jewel-like aril: low-poly flat-shaded kernel, pointed at the outer end, irregular facets"""
    global _ATPL
    co, fs = _tpl(1 if E("ARSUB", "2") < 1.5 else 2)
    q = Vector((0, 0, 1)).rotation_difference(axis.normalized()); c = Vector(c); vs = []
    jx = rnd(0.8, 0.95); jy = rnd(0.72, 0.9)
    for p in co:
        z = p.z; sx = jx * (1 - 0.35 * max(0, z) ** 1.5); sy = jy * (1 - 0.35 * max(0, z) ** 1.5)
        qv = Vector((p.x * sx, p.y * sy, z * 1.25)) * r * (1 + rnd(-0.08, 0.08))
        vs.append(bm.verts.new(c + q @ qv))
    for f in fs:
        fa = bm.faces.new([vs[i] for i in f]); fa.smooth = False; fa.material_index = mi
    return vs
def build_fruit():
    """cracked pomegranate as two halves (bowl + cap) that fit together = whole fruit while falling"""
    R = E("FR", "0.8")
    n = Vector((E("CNX", "0.1"), E("CNY", "-0.45"), E("CNZ", "0.89"))).normalized()
    pc = Vector((0, 0, E("CPZ", "0.05")))
    parts = []
    for which in ("bowl", "cap"):
        bm = bmesh.new(); fruit_bm(bm, R, crown=(which == "cap"))
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        r_ = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=pc, plane_no=n, clear_outer=(which == "bowl"), clear_inner=(which == "cap"))
        cut_e = [e for e in r_["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        cut_v = {v for e in cut_e for v in e.verts}
        u = n.orthogonal().normalized(); w = n.cross(u)
        for v in cut_v:
            dv = v.co - pc; a = math.atan2(dv.dot(w), dv.dot(u))
            v.co += n * (0.07 * R * math.sin(a * 9.0) + 0.03 * R * math.sin(a * 23))
        try: cap_faces = bmesh.ops.edgeloop_fill(bm, edges=cut_e)["faces"]
        except Exception as ex:
            print("edgeloop_fill failed", ex); cap_faces = bmesh.ops.holes_fill(bm, edges=cut_e, sides=0)["faces"]
        for f in cap_faces: f.material_index = 1; f.smooth = False
        bmesh.ops.triangulate(bm, faces=cap_faces)
        out = n if which == "bowl" else -n
        rr = math.sqrt(max(0.01, R * R - pc.dot(n) ** 2)) * 0.95
        # pale membrane walls dividing the cut face into chambers
        bmm = bmesh.new(); random.seed(31 if which == "bowl" else 32); walls = []
        NW = 6; a0 = rnd(0, 1)
        for j in range(NW):
            a = a0 + j / NW * 6.283 + rnd(-0.2, 0.2); pts = []
            for k in range(6):
                t = k / 5; rad = rr * (0.12 + 0.86 * t); aa = a + 0.35 * math.sin(t * 2.5 + j)
                pts.append(pc + (u * math.cos(aa) + w * math.sin(aa)) * rad + out * 0.04 * R)
            walls.append(pts); bm_tube(bmm, pts, [0.03 * R, 0.022 * R], seg=6, n_per=3)
        ring = [pc + (u * math.cos(k / 24 * 6.283) + w * math.sin(k / 24 * 6.283)) * rr * 0.98 + out * 0.035 * R for k in range(25)]
        bm_tube(bmm, ring, [0.035 * R, 0.035 * R], seg=6, n_per=2)
        bm_tube(bmm, [pc - u * 0.1 * R + out * 0.04 * R, pc + u * 0.1 * R + out * 0.04 * R], [0.06 * R, 0.06 * R], seg=8)
        wpts = [q for wl in walls for i in range(len(wl) - 1) for q in (wl[i].lerp(wl[i + 1], s / 3) for s in range(3))]
        bma = bmesh.new(); random.seed(41 if which == "bowl" else 42)
        step = E("ARSTEP", "0.11") * R; ix = int(rr / step) + 1
        for i in range(-ix, ix + 1):
            for j in range(-ix, ix + 1):
                x_ = (i + 0.5 * (j % 2)) * step + rnd(-0.02, 0.02); y_ = j * step * 0.88 + rnd(-0.02, 0.02)
                if x_ * x_ + y_ * y_ > (rr * 0.93) ** 2: continue
                p = pc + u * x_ + w * y_
                if min((p - q).length for q in wpts) < 0.07 * R: continue
                p = p + out * rnd(0.03, 0.06) * R
                ax = (out * 1.0 + u * rnd(-0.6, 0.6) + w * rnd(-0.6, 0.6))
                aril(bma, p, R * rnd(0.06, 0.072), ax)
                if random.random() < E("AR2", "0.4"): aril(bma, p + out * 0.08 * R + u * rnd(-0.05, 0.05) + w * rnd(-0.05, 0.05), R * rnd(0.055, 0.07), ax + u * rnd(-0.6, 0.6))
        o = obj("04_" + which, bm, [M["skin"], M["pith"]], "04_fruit")
        oa = obj("04_" + which + "_arils", bma, [M["aril"]], "04_fruit"); oa.parent = o
        om = obj("04_" + which + "_memb", bmm, [M["membrane"]], "04_fruit", smooth=True); om.parent = o
        parts.append(o)
    bowl, cap = parts
    bowl.location = (IMP.x, IMP.y, 0); bowl.rotation_euler = (math.radians(E("BRX", "6")), math.radians(E("BRY", "-8")), 0)
    bpy.context.view_layer.update()
    mw = bowl.matrix_world; zs = [(mw @ v.co).z for v in bowl.data.vertices]
    bowl.location.z += gz(IMP.x, IMP.y) - min(zs) - E("SINK", "0.1")
    bpy.context.view_layer.update()
    M_rest = bowl.matrix_world.copy()
    # cap final pose: tipped over to the right, red inside showing
    tgt = Vector((E("CTX", "0.7"), E("CTY", "-0.5"), E("CTZ", "-0.5"))).normalized()
    qf = (-n).rotation_difference(tgt); cap.rotation_mode = 'QUATERNION'; cap.rotation_quaternion = qf
    cap.location = (IMP.x + E("CAPX", "1.2"), IMP.y + E("CAPY", "0.75"), 0); bpy.context.view_layer.update()
    mw = cap.matrix_world; zs = [(mw @ v.co).z for v in cap.data.vertices]; c = mw.translation
    cap.location.z += gz(c.x, c.y) - min(zs) - 0.06; bpy.context.view_layer.update()
    M_capf = cap.matrix_world.copy()
    # spilled arils, juice, crumbs (appear at impact)
    random.seed(77); bm = bmesh.new(); bmj = bmesh.new(); bmc = bmesh.new()
    for k in range(int(E("SPILL", "55"))):
        a = rnd(-2.6, 0.6); d = R * 1.05 + 1.2 * random.random() ** 1.6
        x, y = IMP.x + math.cos(a) * d, IMP.y + math.sin(a) * d * 0.8
        if not on_base(x, y, 0.15): continue
        r = R * rnd(0.075, 0.09); aril(bm, (x, y, gz(x, y) + r * 0.5), r, Vector((rnd(-1, 1), rnd(-1, 1), rnd(-0.2, 0.3))))
    for k in range(10):
        a = rnd(-2.6, 0.4); d = rnd(0.9, 1.6); x, y = IMP.x + math.cos(a) * d, IMP.y + math.sin(a) * d * 0.8
        fsphere(bmj, (x, y, gz(x, y) + 0.005), rnd(0.05, 0.12), 2, (1, rnd(0.6, 1.0), 0.12))
    for k in range(50):
        a = rnd(0, 6.283); d = rnd(0.95, 1.7); x = IMP.x + math.cos(a) * d; y = IMP.y + math.sin(a) * d
        if not on_base(x, y, 0.1): continue
        rr_ = rnd(0.03, 0.07); rock_blob(bmc, (x, y, gz(x, y) + rr_ * 0.3), rr_, 0.6, seed=k * 0.7)
    sp = obj("04_spill", bm, [M["aril"]], "04_fruit")
    ju = obj("04_juice", bmj, [M["juice"]], "04_fruit", smooth=True)
    cr = obj("04_crumbs", bmc, [M["soil_dark"]], "04_fruit", smooth=True)
    for o in (sp, ju, cr):    # origin at the impact point so they can burst out of it
        o.data.transform(Matrix.Translation(-Vector((IMP.x, IMP.y, GTOP)))); o.location = (IMP.x, IMP.y, GTOP)
    return bowl, cap, M_rest, M_capf, sp, ju, cr
BOWL, CAP, M_REST, M_CAPF, SPILL, JUICE, CRUMBS = build_fruit()

# hero seed (one aril that sinks against the glass), two halves so it can crack
SEED = Vector((TRK.x, FACE_Y + 0.03, BH - 0.45))
SEED0 = Vector((TRK.x + 0.35, -S + 0.35, gz(TRK.x + 0.35, -S + 0.35) + 0.06))
random.seed(5); SEEDS = []
for side in (-1, 1):
    bm = bmesh.new(); aril(bm, (0, 0, 0), E("SEEDR", "0.105"), Vector((0.2, 0, 1)))
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    r_ = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_outer=(side < 0), clear_inner=(side > 0))
    ce = [e for e in r_["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    try: bmesh.ops.edgeloop_fill(bm, edges=ce)
    except Exception: bmesh.ops.holes_fill(bm, edges=ce, sides=0)
    SEEDS.append(obj("04_seed%d" % side, bm, [M["seed"]], "04_fruit"))

# ====================================================================== ROOTS (rebuilt per frame, grow along the glass)
random.seed(int(E("RSEED", "8")))
ROOTS = []   # dict(path=[Vector dense], L, t0, dur, r0)
def dense(pts):
    P = _catmull(pts, 6); cum = [0.0]
    for a, b in zip(P, P[1:]): cum.append(cum[-1] + (b - a).length)
    return P, cum
def add_root(start, ang, length, lvl, t0, dur, r0):
    pts = [Vector(start)]; a = ang; p = Vector(start); nseg = 5
    for k in range(nseg):
        a += rnd(-0.35, 0.35) + 0.12 * (-math.pi / 2 - a)            # gravitropism: bend toward straight down
        st = length / nseg; p = p + Vector((math.cos(a) * st, 0, math.sin(a) * st))
        p.x = clamp(p.x, -S + 0.25, S - 0.25); p.z = max(0.3, p.z); p.y = FACE_Y + 0.012 + 0.004 * lvl; pts.append(p.copy())
    P, cum = dense(pts); ROOTS.append(dict(path=P, cum=cum, t0=t0, dur=dur, r0=r0, lvl=lvl))
    if lvl < 2:
        nk = int(E("NK0", "7")) if lvl == 0 else 3
        for i in range(nk):
            fr = (0.18 + 0.75 * (i + rnd(0, 0.5)) / nk); idx = min(len(P) - 2, int(fr * (len(P) - 1)))
            side = 1 if (i % 2 == 0) else -1
            ca = -math.pi / 2 + side * rnd(0.9, 1.3); cl = length * (rnd(0.6, 0.95) if lvl == 0 else rnd(0.4, 0.6))
            ct0 = t0 + dur * fr + rnd(3, 10); cdur = dur * (0.75 if lvl == 0 else 0.6)
            if ct0 < E("RLAST", "262"): add_root(P[idx], ca, cl, lvl + 1, ct0, cdur, r0 * 0.62)
RT0 = 92
add_root(SEED + Vector((0, 0, -0.05)), -math.pi / 2 + 0.1, E("RLEN", "1.75"), 0, RT0, E("RDUR", "85"), E("R0", "0.062"))
OROOT = new_obj("09_roots", bpy.data.meshes.new("09_roots"), C["06_fx"])
def set_mesh(o, bm, mats):
    old = o.data; o.data = mesh_from_bm(o.name, bm, mats); bpy.data.meshes.remove(old)
def roots_at(f):
    bm = bmesh.new(); thick = 1 + E("RTHK", "1.3") * ss(ph(f, (190, 280)))
    for R_ in ROOTS:
        p = sst(clamp((f - R_["t0"]) / R_["dur"])) if f > R_["t0"] else 0.0
        p = 1 - (1 - clamp((f - R_["t0"]) / R_["dur"])) ** 1.6 if f > R_["t0"] else 0.0
        if p <= 0.01: continue
        P, cum = R_["path"], R_["cum"]; Lc = p * cum[-1]; pts = [P[0]]
        for i in range(1, len(P)):
            if cum[i] < Lc: pts.append(P[i])
            else:
                seg = cum[i] - cum[i - 1]; t = (Lc - cum[i - 1]) / seg if seg > 1e-6 else 0; pts.append(P[i - 1].lerp(P[i], t)); break
        if len(pts) < 2 or (pts[-1] - pts[0]).length < 0.01: continue
        r0 = R_["r0"] * thick * (0.6 + 0.4 * p); rt = max(0.008, r0 * 0.35)
        bm_tube(bm, pts, lambda t, r0=r0, rt=rt: r0 + (rt - r0) * t, seg=8, n_per=1)
        # fine root hairs near the growing tip
        if R_["lvl"] < 2 and len(pts) > 4:
            for h in range(4):
                i = max(1, len(pts) - 2 - h * 2); q = pts[i]; d = (pts[i] - pts[i - 1]).normalized()
                nrm = Vector((-d.z, 0, d.x)) * (1 if h % 2 else -1)
                bm_tube(bm, [q, q + nrm * 0.07 + d * 0.02], [0.006, 0.003], seg=4, n_per=1)
    set_mesh(OROOT, bm, [M["root"]])

# ====================================================================== SPROUT (rebuilt per frame)
OSPR = new_obj("09_sprout", bpy.data.meshes.new("09_sprout"), C["06_fx"])
ZG = GTOP + 0.02
def sprout_at(f):
    bm = bmesh.new()
    pe = ss(ph(f, (112, 140)))                 # pushing up through the soil
    H = E("SPH", "0.85") * ss(ph(f, (138, 200)))
    hook = 1 - ss(ph(f, (148, 166)))           # emerging hook straightens
    if pe <= 0.01: set_mesh(OSPR, bm, [M["sprout"], M["stem_pale"]]); return
    base = SEED + Vector((0, 0, 0.05)); zt = lerp(base.z, ZG, pe)
    soil_pts = [base, Vector((base.x + 0.03, base.y, lerp(base.z, zt, 0.5))), Vector((base.x, base.y, zt))]
    bm_tube(bm, soil_pts, [0.022, 0.024, 0.026], mi=1, seg=8, n_per=4, cap1=(H < 0.02))
    if H < 0.02: set_mesh(OSPR, bm, [M["sprout"], M["stem_pale"]]); return
    y0 = base.y; yt = lerp(y0, TRK.y - 0.05, ss(H / 0.4))
    pts = [Vector((base.x, base.y, zt - 0.02)), Vector((base.x, lerp(y0, yt, 0.5), ZG + H * 0.4)), Vector((base.x, yt, ZG + H * 0.75)), Vector((base.x, yt, ZG + H))]
    top = pts[-1].copy(); tipdir = Vector((0, 0, 1))
    if hook > 0.01:                            # arch: the top bends back down
        hb = 0.14 * hook
        pts.append(top + Vector((hb, 0, hb * 0.5))); pts.append(top + Vector((hb * 1.8, 0, -hb * 0.6)))
        tipdir = (pts[-1] - pts[-2]).normalized(); top = pts[-1]
    bm_tube(bm, pts, [0.026, 0.024, 0.022, 0.02] + [0.019] * (len(pts) - 4), mi=0, seg=8, n_per=4)
    # cotyledons: open from folded (hanging) to spread
    op = ss(ph(f, (150, 172))); cs = 0.12 + 0.06 * ss(ph(f, (150, 190)))
    for s_ in (-1, 1):
        ang = lerp(-1.3, 0.25, op); X = Vector((s_ * math.cos(ang), 0.15, math.sin(ang))).normalized(); Y = Vector((0, 1, 0)).cross(X).normalized()
        if hook > 0.01: X = (tipdir * (1 - op) + X * op).normalized(); Y = Vector((0, 1, 0)) if abs(X.y) < 0.9 else Vector((1, 0, 0))
        leaf_shape(bm, top, X, Y, cs * 1.4, cs * 0.55, curl=0.02, mi=0, nseg=6, round_=True)
    # true leaves: opposite pairs at the tip
    for k, (a0, a1) in enumerate(((166, 186), (180, 200), (192, 205))):
        g = ss(ph(f, (a0, a1)))
        if g <= 0.01: continue
        zz = ZG + H + 0.02 + 0.08 * k * g
        if k == 0: zz = ZG + H * 0.92
        c = Vector((TRK.x, yt, min(zz, ZG + H + 0.12)))
        for s_ in (-1, 1):
            rot = math.radians(90 * k + 20)
            X = Vector((s_ * math.cos(rot), s_ * math.sin(rot), lerp(1.2, 0.35, g))).normalized(); Y = Vector((0, 0, 1)).cross(X).normalized()
            leaf_shape(bm, c, X, Y, 0.34 * g, 0.075 * g, curl=0.03, mi=0, nseg=6)
    set_mesh(OSPR, bm, [M["sprout"], M["stem_pale"]])

# ====================================================================== TREE (built once, grows by scale)
def build_tree():
    random.seed(91); bm = bmesh.new()
    TH = E("TH", "4.4")
    trunk = [Vector((0, 0, -0.1)), Vector((0.1, 0, TH * 0.35)), Vector((-0.08, 0.04, TH * 0.7)), Vector((0.05, 0, TH))]
    bm_tube(bm, trunk, [0.2, 0.15, 0.13, 0.11], seg=12, n_per=6)
    tips = []
    NB = int(E("NBR", "7"))
    for j in range(NB):
        a = j / NB * 6.283 + rnd(-0.3, 0.3); d = Vector((math.cos(a), math.sin(a) * 0.8, 0))
        zb = TH * rnd(0.55, 0.95); p0 = Vector((0, 0, zb))
        L = rnd(1.2, 1.8); up = rnd(1.1, 1.8)
        p1 = p0 + d * L * 0.45 + Vector((0, 0, up * 0.5)); p2 = p0 + d * L + Vector((0, 0, up))
        bm_tube(bm, [p0, p1, p2], [0.08, 0.055, 0.03], seg=8, n_per=5); tips.append(p2)
    tips.append(Vector((0, 0, TH + 1.2)))
    bm_tube(bm, [trunk[-1], Vector((0, 0, TH + 1.2))], [0.1, 0.04], seg=8)
    ot = obj("05_trunk", bm, [M["bark"]], "05_tree")
    top = Vector((0, 0, TH * 0.75))
    # canopy: one soft rounded crown made of many overlapping puffs, leaves dense on the surface
    LEAFC = [srgb(h) for h in ("2f6a1e", "3e7f24", "4f912a", "62a032", "7aae3a", "558a2a", "86b440")]
    bmb = bmesh.new(); blobs = []
    for i, t in enumerate(tips):
        for k in range(3):
            c = t + Vector((rnd(-0.45, 0.45), rnd(-0.45, 0.45) * 0.8, rnd(-0.2, 0.5))); r = rnd(0.95, 1.25)
            c.x = clamp(c.x, -E("CANX", "2.4"), E("CANX", "2.4")); blobs.append((c, r))
            vs = bm_sphere(bmb, (0, 0, 0), 1.0, 0, sub=2)
            for v in vs:
                d = v.co.normalized(); kk = 1 + 0.1 * noise.noise(d * 2.0 + c); v.co = c + Vector((d.x * r * kk, d.y * r * kk, d.z * r * kk * 0.85)) * 0.93
    M["canopy"] = flat("canopy", "1f4416", 0.95)
    oc = new_obj("05_canopy", mesh_from_bm("05_canopy", bmb, [M["canopy"]]), C["05_tree"])
    def inside(p, m=0.0):
        return any(((p.x - c.x) / (r + m)) ** 2 + ((p.y - c.y) / (r + m)) ** 2 + ((p.z - c.z) / ((r + m) * 0.85)) ** 2 < 1.0 for c, r in blobs)
    bml = bmesh.new(); cols = []; k = 0; tries = 0
    while k < int(E("NLEAF", "5200")) and tries < 60000:
        tries += 1; c, r = random.choice(blobs); d = Vector((rnd(-1, 1), rnd(-1, 1), rnd(-0.8, 1))).normalized()
        p = c + Vector((d.x * r, d.y * r, d.z * r * 0.85)) * rnd(0.95, 1.06)
        if inside(p, -0.12): continue                      # only on the outer surface of the crown
        k += 1
        X = (d + Vector((rnd(-0.7, 0.7), rnd(-0.7, 0.7), rnd(-0.4, 0.4)))).normalized(); Y = X.cross(d).normalized()
        if Y.length < 0.1: continue
        nv0 = len(bml.verts); leaf_shape(bml, p - X * 0.08, X, Y, rnd(0.3, 0.42), rnd(0.055, 0.08), curl=0.05, nseg=4)
        base = random.choice(LEAFC); lift = 0.85 + 0.35 * max(0, d.z); cols.extend([tuple(min(1, ch * lift) for ch in base)] * (len(bml.verts) - nv0))
    me = mesh_from_bm("05_leaves", bml, [M["leaf"]]); add_attr(me, "col", cols, 'FLOAT_COLOR'); ol = new_obj("05_leaves", me, C["05_tree"])
    for o in (oc, ol):        # crown pivots at the trunk top
        o.data.transform(Matrix.Translation(-top)); o.location = top; o.parent = ot
    # fruits: individual objects hanging just outside the crown, mostly front side
    random.seed(5); fr_objs = []; pos = []; lights = []
    zlo = min(c.z - r * 0.85 for c, r in blobs); zhi = max(c.z for c, r in blobs)
    for k in range(600):
        if len(pos) >= int(E("NFRUIT", "9")): break
        a = math.radians(rnd(-170, -10)); z = rnd(zlo + 0.4, zlo + (zhi - zlo) * 0.85); R = rnd(0.28, 0.34)
        p = Vector((0, 0, z)); dr = Vector((math.cos(a), math.sin(a), 0))
        for i in range(80):
            if not inside(p, 0.1): break
            p += dr * 0.08
        if abs(p.x) > 2.9: continue
        p += dr * R * 0.3 + Vector((0, 0, -R * 0.4))
        if any((p - q).length < 0.8 for q in pos): continue
        pos.append(p.copy())
        b2 = bmesh.new(); fruit_bm(b2, R, crown=True)
        bmesh.ops.transform(b2, matrix=Euler((rnd(-0.3, 0.3), math.pi + rnd(-0.3, 0.3), rnd(0, 6.28))).to_matrix().to_4x4(), verts=b2.verts[:])
        bm_beam(b2, Vector((0, 0, R * 0.8)), Vector((0, 0, R * 0.8)) - dr * 0.25 + Vector((0, 0, 0.32)), 0.022, seg=6, mi=1)
        o = obj("05_fruit%d" % k, b2, [M["skin_tree"], M["stem"]], "05_tree"); o.location = p; o.parent = ot; fr_objs.append(o)
        d_ = bpy.data.lights.new("L_fruit%d" % k, 'POINT'); d_.energy = 0; d_.color = (1.0, 0.28, 0.14); d_.shadow_soft_size = 0.3
        lo = new_obj("L_fruit%d" % k, d_, C["05_tree"]); lo.location = p + dr * 0.45 + Vector((0, 0, -0.2)); lo.parent = ot; lights.append(lo)
    ot.location = (TRK.x, TRK.y, gz(TRK.x, TRK.y) - 0.05)
    return ot, oc, ol, fr_objs, top, lights
TREE, CANOPY, TLEAVES, TFRUITS, TTOP, TLIGHTS = build_tree()
# the fruit that falls at the end: lowest fruit on the camera side
FALLI = min(range(len(TFRUITS)), key=lambda i: TFRUITS[i].location.z - 0.3 * abs(TFRUITS[i].location.x)) if TFRUITS else -1
LAND = Vector((TRK.x + E("LANDX", "1.25"), -S + 0.95)); LANDZ = gz(LAND.x, LAND.y) + 0.26
random.seed(3); bmy = bmesh.new()
for k in range(int(E("NFLY", "22"))):
    a = rnd(0, 6.283); d = rnd(1.8, 3.2); p = Vector((TRK.x + math.cos(a) * d, TRK.y + 1.5 + math.sin(a) * d * 0.6, GTOP + rnd(0.6, 8.0)))
    fsphere(bmy, p, rnd(0.03, 0.05), 1)
FLIES = obj("06_fireflies", bmy, [M["fly"]], "06_fx"); FLIES["light"] = 0.0

# ====================================================================== LIGHT / WORLD / CAMERA
wd = bpy.data.worlds.new("world"); sc.world = wd; wd.use_nodes = True; bg = wd.node_tree.nodes["Background"]
cam_d = bpy.data.cameras.new("cam"); cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24; cam_d.clip_start = 0.05; cam_d.clip_end = 400
cam_d.dof.use_dof = True; cam_d.dof.aperture_blades = 7
cam = new_obj("camera", cam_d, C["00_set"]); sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = RX, RY
def look(pos, target, lens):
    cam.location = Vector(pos); d = Vector(target) - Vector(pos); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam_d.lens = lens
def orbit(target, az, el, dist, lens=50):
    a, e = math.radians(az), math.radians(el); t = Vector(target)
    look(t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist, t, lens)
def place(o, target, az, el, dist):
    a, e = math.radians(az), math.radians(el); t = Vector(target)
    o.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    o.rotation_euler = (t - o.location).to_track_quat('-Z', 'Y').to_euler()
def spot(name, target, az, el, dist, col, size=45, blend=0.8, radius=1.5):
    d = bpy.data.lights.new(name, 'SPOT'); d.energy = 0; d.color = col; d.spot_size = math.radians(size); d.spot_blend = blend; d.shadow_soft_size = radius
    o = new_obj(name, d, C["00_set"]); place(o, target, az, el, dist); return d
def area(name, target, az, el, dist, col, size=6):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = 0; d.color = col; d.size = size
    o = new_obj(name, d, C["00_set"]); place(o, target, az, el, dist); o.visible_camera = False; return d
CT = (TRK.x, -S, GTOP)
L_KEY = spot("L_key", (TRK.x, -S + 1, GTOP + 1.5), -35, 32, 30, (1.0, 0.74, 0.48), size=40, blend=0.9, radius=2.5)
L_RIM = area("L_rim", (TRK.x, 0, GTOP + 2), 150, 25, 16, (1.0, 0.55, 0.3), size=6)
L_FILL = area("L_fill", (TRK.x, -S, GTOP), 10, 22, 18, (0.65, 0.72, 1.0), size=12)
L_SECT = area("L_sect", (TRK.x, FACE_Y, BH - 0.8), 5, 8, 9, (1.0, 0.85, 0.7), size=5)      # soft light on the cut face
L_DUSK = spot("L_dusk", (0, 0, GTOP + 2), -65, 10, 30, (1.0, 0.45, 0.22), size=45, blend=0.9, radius=3)
L_MOON = area("L_moon", (0, 0, GTOP + 4), 160, 40, 22, (0.55, 0.68, 1.0), size=10)
L_BLUE = area("L_bluefill", (0, -S, GTOP + 2), -20, 20, 22, (0.5, 0.62, 1.0), size=14)

# backdrop: gradient card, day/dusk/night mix; its bottom is as dark as the far table so there is no seam
bmk = bmesh.new(); vs = [bmk.verts.new(p) for p in ((-120, 60, -4), (120, 60, -4), (120, 60, 90), (-120, 60, 90))]; bmk.faces.new(vs)
mbk = bpy.data.materials.new("backdrop"); mbk.use_nodes = True; N = mbk.node_tree.nodes; Lk = mbk.node_tree.links; N.remove(N["Principled BSDF"])
tc = N.new("ShaderNodeTexCoord"); sp_ = N.new("ShaderNodeSeparateXYZ"); Lk.new(tc.outputs["Generated"], sp_.inputs[0])
def ramp(stops):
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = stops[0][0]; e[0].color = (*srgb(stops[0][1]), 1); e[1].position = stops[-1][0]; e[1].color = (*srgb(stops[-1][1]), 1)
    for p_, h_ in stops[1:-1]: e.new(p_).color = (*srgb(h_), 1)
    Lk.new(sp_.outputs["Z"], cr.inputs[0]); return cr
r_day = ramp([(0.0, "020203"), (0.05, "0c0806"), (0.16, "2a1a10"), (0.3, "16121a"), (0.6, "07080e")])
r_dusk = ramp([(0.0, "020203"), (0.05, "120806"), (0.15, "5a2620"), (0.26, "34203e"), (0.6, "0a0c1c")])
r_ngt = ramp([(0.0, "010102"), (0.05, "04050a"), (0.16, "0e1630"), (0.35, "0a1028"), (0.7, "030409")])
m1 = N.new("ShaderNodeMix"); m1.data_type = 'RGBA'; Lk.new(r_day.outputs[0], m1.inputs[6]); Lk.new(r_dusk.outputs[0], m1.inputs[7])
m2 = N.new("ShaderNodeMix"); m2.data_type = 'RGBA'; Lk.new(m1.outputs[2], m2.inputs[6]); Lk.new(r_ngt.outputs[0], m2.inputs[7])
em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.0
Lk.new(m2.outputs[2], em.inputs["Color"]); Lk.new(em.outputs[0], N["Material Output"].inputs["Surface"])
ob = obj("00_backdrop", bmk, [mbk], "00_set")
for a_ in ("visible_diffuse", "visible_glossy", "visible_shadow", "visible_transmission", "visible_volume_scatter"): setattr(ob, a_, False)
TREE_FR_B = [o.data.materials[0].node_tree.nodes["Principled BSDF"] for o in TFRUITS[:1]]
SKT = M["skin_tree"].node_tree.nodes["Principled BSDF"]

# ====================================================================== PER-FRAME STATE
# timeline @12 fps (288 frames = 24 s)
T_LAND = 4                 # frame of impact
def cam_at(f):
    # key shots: (frame, target, az, el, dist)
    gl = Vector((IMP.x + E("HTX", "0.45"), IMP.y - 0.4, GTOP + E("HTZ", "0.9")))
    K = [(0, gl, 6, E("HEL", "21"), 12.5),
         (30, gl + Vector((0, 0, -0.3)), 4, 17, 12.0),
         (62, Vector((TRK.x, FACE_Y, BH - 0.15)), 2, 7, 10.5),
         (92, Vector((TRK.x, FACE_Y, BH - 0.55)), 0, 5, 10.0),
         (150, Vector((TRK.x, FACE_Y, BH - 0.45)), 0, 6, 11.5),
         (196, Vector((TRK.x * 0.5, FACE_Y + 1, GTOP + 0.6)), 2, 8, 18.0),
         (246, Vector((TRK.x * 0.4, -0.5, E("WCZ", "6.0"))), 3, 7, E("WCD", "27.0")),
         (266, Vector((TRK.x * 0.4, -0.5, E("WCZ", "6.0"))), 3, 7, E("WCD", "27.0")),
         (284, Vector((LAND.x + 0.1, LAND.y - 0.4, GTOP + 0.4)), 6, 16, 12.5),
         (NF, Vector((LAND.x + 0.1, LAND.y - 0.4, GTOP + 0.4)), 6, 16, 12.5)]
    for (f0, t0, a0, e0, d0), (f1, t1, a1, e1, d1) in zip(K, K[1:]):
        if f0 <= f <= f1:
            u = sst((f - f0) / float(f1 - f0)); return vlerp(t0, t1, u), lerp(a0, a1, u), lerp(e0, e1, u), lerp(d0, d1, u)
    return K[-1][1], K[-1][2], K[-1][3], K[-1][4]
def fall_z(f, fa, fl, h):
    """height above rest for a fall starting at frame fa landing at fl (gravity), small bounce after"""
    if f < fa: return h
    if f <= fl: t = (f - fa) / float(fl - fa); return h * (1 - t * t)
    t = f - fl; return max(0.0, 0.12 * math.sin(min(t, 3) / 3 * math.pi)) if t < 3 else 0.0
def state(f):
    # ---- fruit fall, crack open, rot
    hz = fall_z(f, -3, T_LAND, E("DROPH", "3.2"))
    op = sst(ph(f, (T_LAND, T_LAND + 4)))
    rot = ss(ph(f, (36, 92))); gone = ss(ph(f, (60, 104)))
    for k in ("skin", "pith", "membrane", "aril"): ROTV[k].outputs[0].default_value = rot * (0.9 if k != "aril" else 1.0)
    sq = 1.0
    if T_LAND <= f < T_LAND + 2: sq = 0.86
    Mr = Matrix.Translation((0, 0, hz)) @ M_REST
    s_ = max(0.001, 1 - gone); flat_ = max(0.001, 1 - 1.15 * gone)
    def shrink(Mw):
        loc, q, sc_ = Mw.decompose(); g = gz(loc.x, loc.y)
        loc = Vector((loc.x, loc.y, g + (loc.z - g) * flat_ - 0.25 * gone))
        return Matrix.LocRotScale(loc, q, Vector((s_, s_, s_ * flat_ * sq)) * sc_.x)
    BOWL.matrix_world = shrink(Mr)
    l0, q0, _ = Mr.decompose(); l1, q1, s1 = M_CAPF.decompose()
    qc = q0.slerp(q1, op); lc = l0.lerp(l1, op) + Vector((0, 0, 0.5 * math.sin(op * math.pi)))
    CAP.matrix_world = shrink(Matrix.LocRotScale(lc, qc, s1))
    for o in (BOWL, CAP):
        o.hide_render = gone > 0.985
        for ch in o.children: ch.hide_render = gone > 0.985
    burst = sst(ph(f, (T_LAND, T_LAND + 3))); sink = ss(ph(f, (40, 80)))
    for o in (SPILL, JUICE, CRUMBS):
        o.hide_render = f < T_LAND; k = max(0.001, burst)
        o.scale = (k, k, k)
    SPILL.location.z = GTOP - 0.25 * sink; JUICE.scale = (max(0.001, burst * (1 - sink)),) * 3
    SPILL.hide_render = f < T_LAND or sink > 0.97; JUICE.hide_render = f < T_LAND or sink > 0.95
    # ---- hero seed: lies on the soil, sinks down behind the glass, swells, cracks
    sd = ss(ph(f, (40, 78))); ROTV["seed"].outputs[0].default_value = ss(ph(f, (55, 90)))
    pos = vlerp(SEED0, Vector((SEED.x, SEED.y, SEED0.z - 0.05)), ss(clamp(sd / 0.3))).lerp(SEED, ss(clamp((sd - 0.25) / 0.75)))
    sw = 1 + 0.5 * ss(ph(f, (78, 92))) + 0.15 * ss(ph(f, (110, 150)))
    crk = ss(ph(f, (88, 98))) * (1 - 0.3 * ss(ph(f, (180, 230))))
    for i, o in enumerate(SEEDS):
        sgn = -1 if i == 0 else 1
        o.location = pos + Vector((sgn * 0.022 * crk * sw, 0, 0.01 * crk)); o.rotation_euler = (0, sgn * 0.35 * crk, 0)
        fade = 1 - ss(ph(f, (150, 188))); sw *= max(0.001, fade)
        o.scale = (sw, sw * 0.8, sw); o.hide_render = f < T_LAND + 2 or fade < 0.03
    # ---- roots + sprout
    roots_at(f); sprout_at(f)
    OSPR.hide_render = f >= E("SPHIDE", "206")
    # ---- tree grows, crown unfolds, fruits ripen
    g = sst(ph(f, (196, 252))); TREE.hide_render = f < 196
    st = lerp(0.2, 1.0, g); TREE.scale = (st, st, st)
    gc = sst(ph(f, (198, 250))); kc = max(0.001, gc)
    for o in (CANOPY, TLEAVES): o.scale = (kc, kc, kc); o.hide_render = f < 198
    night = ss(ph(f, (226, 256))); dusk = ss(ph(f, (196, 222))) * (1 - ss(ph(f, (232, 256)))); day = 1 - ss(ph(f, (196, 232)))
    for i, o in enumerate(TFRUITS):
        a0 = 222 + 3 * i; kf = sst(ph(f, (a0, a0 + 14))); o.scale = (max(0.001, kf),) * 3; o.hide_render = kf < 0.02
    SKT.inputs["Emission Strength"].default_value = E("FEM", "0.45") * night
    for i, lo in enumerate(TLIGHTS):
        lo.data.energy = E("FGLOW", "22") * night * (1 if not TFRUITS[i].hide_render else 0)
    # falling fruit at the end
    if FALLI >= 0:
        fo = TFRUITS[FALLI]
        if f >= 268:
            if fo.parent is not None:
                mw = fo.matrix_world.copy(); fo.parent = None; fo.matrix_world = mw; fo["p0"] = list(mw.translation)
            p0 = Vector(fo["p0"]); t = ph(f, (268, NF - 1))
            fo.location = Vector((lerp(p0.x, LAND.x, t), lerp(p0.y, LAND.y, t), lerp(LANDZ, p0.z, 1 - t * t)))
            fo.rotation_euler = (0.25 * t, 0.4 * t, 0); fo.scale = (1, 1, 1); TLIGHTS[FALLI].data.energy = 0
    # ---- lights + sky
    L_KEY.energy = E("KEY", "50000") * day; L_RIM.energy = E("RIM", "2600") * (day + 0.6 * dusk); L_FILL.energy = 500 * day + 150 * dusk
    L_SECT.energy = E("SECT", "180") * (day + dusk) + 60 * night
    L_DUSK.energy = E("DUSK", "16000") * dusk; L_MOON.energy = E("MOON", "9000") * night; L_BLUE.energy = 1400 * night
    m1.inputs[0].default_value = clamp(dusk + night); m2.inputs[0].default_value = night
    em.inputs["Strength"].default_value = 1.0 - 0.2 * night
    bg.inputs[0].default_value = (*srgb("0b0f1c"), 1); bg.inputs[1].default_value = 0.2 + 0.25 * night
    FLIES["light"] = night; FLIES.hide_render = night < 0.05
    sc.view_settings.exposure = E("EXPO", "0.0") + 0.25 * night
    # ---- camera
    t, az, el, dist = cam_at(f); orbit(t, az, el, dist, 50)
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (Vector(t) - cam.location).length; cam_d.dof.aperture_fstop = E("FSTOP", "0.7") * dist / 12.0

# ====================================================================== RENDER
r = sc.render; r.resolution_percentage = 100; r.engine = 'CYCLES'; cy = sc.cycles; cy.samples = SAMP; cy.device = 'CPU'; cy.seed = 3
cy.use_adaptive_sampling = True; cy.adaptive_threshold = E("ADTH", "0.05"); cy.adaptive_min_samples = 4
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 4; cy.transparent_max_bounces = 6; cy.volume_bounces = 0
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
