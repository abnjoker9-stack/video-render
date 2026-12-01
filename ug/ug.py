"""SECRET UNDERGROUND HOUSE with a pool under the grass (SaW Short) - built only with code (Blender 4.3.2).
blender -b -P ug.py -- hook  OUT.png    frame 0: tweezers lift the grass trapdoor, glowing pool + warm brick room below (golden light)
blender -b -P ug.py -- night OUT.png    finished cutaway at night, lights on, pool glowing
env: RX RY SAMP"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, Euler, noise
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex") if os.path.isdir(os.path.join(HERE, "tex")) else HERE
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["night"]
MODE = argv[0]; ARG = argv[1] if len(argv) > 1 else ""
SAMP = int(os.environ.get("SAMP", "32")); RX, RY = int(os.environ.get("RX", "540")), int(os.environ.get("RY", "960"))
def E(k, d): return float(os.environ.get(k, d))
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
exec(open(os.path.join(HERE, "helpers_from_cabin.py")).read())
def rnd(a, b): return random.uniform(a, b)
def basis(X, Y, Z): return Matrix((X, Y, Z)).transposed().to_4x4()
def nodes(m): return m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
C = {}
for cn in ("00_set", "01_ground", "02_bg", "03_walls", "04_pool", "05_floor", "06_stairs", "07_furniture", "08_lights", "09_lid", "10_front", "11_night", "30_tools"):
    c_ = bpy.data.collections.new(cn); sc.collection.children.link(c_); C[cn] = c_
M = {}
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

# ====================================================================== MATERIALS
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
M["soil"] = mat_noise("soil", ["2a1a10", "3e2817", "553a22", "4a3220"], scale=3.0, rough=0.95, bump=0.6)
M["soilcut"] = mat_noise("soil_cut", ["3a2616", "5a3c22", "76522e", "4a3220"], scale=2.2, rough=0.97, bump=0.9)
M["topsoil"] = mat_noise("topsoil", ["2f2414", "3d3418", "4a3b1c", "3a4a1a"], scale=1.2, rough=0.95, bump=0.5)
# grass blades: vertex colour + translucency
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
def brick_mat():
    m = bpy.data.materials.new("brick"); m.use_nodes = True; N, L, b = nodes(m)
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "rnd"
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.0; e[0].color = (*srgb("9c4a2c"), 1); e[1].position = 1.0; e[1].color = (*srgb("c9805a"), 1); e.new(0.5).color = (*srgb("b5603e"), 1)
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 9; nz.inputs["Detail"].default_value = 9; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'OVERLAY'; mx.inputs[0].default_value = 0.45
    L.new(at.outputs["Fac"], cr.inputs[0]); L.new(cr.outputs[0], mx.inputs[6]); L.new(nz.outputs["Color"], mx.inputs[7]); L.new(mx.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 40; n2.inputs["Detail"].default_value = 6; L.new(tc.outputs["Object"], n2.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.35; bp.inputs["Distance"].default_value = 0.01; L.new(n2.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
M["brick"] = brick_mat()
M["mortar"] = mat_noise("mortar", ["9a8c74", "b3a58c", "a6977e"], scale=12, rough=0.95, bump=0.4)
def tile_mat():
    m = bpy.data.materials.new("mosaic"); m.use_nodes = True; N, L, b = nodes(m)
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "col"; L.new(at.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.15; b.inputs["Coat Weight"].default_value = 0.25; b.inputs["Coat Roughness"].default_value = 0.05
    return m
M["tile"] = tile_mat()
M["grout"] = mat_noise("grout", ["dfe8e6", "f1f5f2"], scale=20, rough=0.8, bump=0.1)
def water_mat():
    m = bpy.data.materials.new("pool_water"); m.use_nodes = True; N, L, b = nodes(m)
    b.inputs["Base Color"].default_value = (*srgb("8ff0e6"), 1); b.inputs["Roughness"].default_value = 0.0
    b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 1.33
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.2; nz.inputs["Detail"].default_value = 3
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.18; bp.inputs["Distance"].default_value = 0.05; L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    va = N.new("ShaderNodeVolumeAbsorption"); va.inputs["Color"].default_value = (*srgb("40e0e0"), 1); va.inputs["Density"].default_value = E("WDENS", "0.5")
    L.new(va.outputs[0], N["Material Output"].inputs["Volume"])
    return m
M["water"] = water_mat()
M["wood"] = pbr("wood_floor", "fine_grained_wood", uvscale=0.35, tint="e8c49a", rnd_attr="rnd", var=0.18)
M["wood_dark"] = pbr("wood_dark", "weathered_brown_planks", uvscale=0.3, tint="b07850", rnd_attr="rnd", var=0.12)
M["wood_rail"] = pbr("wood_rail", "fine_grained_wood", uvscale=0.5, tint="c08a58")
M["coping"] = mat_noise("coping", ["d9cfbe", "efe7da", "e2d8c6"], scale=6, rough=0.55, bump=0.15)
M["base"] = flat("base_slab", "2a2018", 0.9)
M["fabric"] = mat_noise("sofa_fabric", ["d7c3a6", "e4d4ba"], scale=60, rough=0.9, bump=0.25)
for _m in (M["fabric"],): _b = _m.node_tree.nodes["Principled BSDF"]; _b.inputs["Sheen Weight"].default_value = 0.6
M["pillow_a"] = flat("pillow_sage", "8fa37c", 0.85); M["pillow_b"] = flat("pillow_terra", "c9744c", 0.85); M["pillow_c"] = flat("pillow_cream", "f0e6d2", 0.85)
M["rug"] = mat_noise("rug", ["c9a983", "e7d3b4", "b98d66"], scale=3, rough=0.95, bump=0.4)
M["brass"] = flat("brass", "c99a4a", 0.25, metal=1.0)
M["steel"] = flat("steel", "d8dde0", 0.15, metal=1.0)
M["lamp_shade"] = light_mat("lamp_shade", "f2e2c4", "ffb35c", strength=E("SHADE", "6"))
M["bulb"] = light_mat("bulb", "fff0d0", "ffc070", strength=E("BULB", "30"))
M["fairy"] = light_mat("fairy", "fff0c0", "ffcf7a", strength=E("FAIRY", "60"))
M["terracotta"] = mat_noise("terracotta", ["a9542e", "c46a3e"], scale=8, rough=0.8, bump=0.2)
M["leaf"] = mat_noise("leaf", ["2c5a1e", "4d8a2c", "6aa33a"], scale=5, rough=0.45, bump=0.2)
_lb = M["leaf"].node_tree.nodes["Principled BSDF"]; _lb.inputs["Subsurface Weight"].default_value = 0.15
M["fern"] = mat_noise("fern", ["1f3d16", "35612a"], scale=4, rough=0.5)
M["slide"] = flat("slide", "f3ead8", 0.18, coat=0.6)
M["towel"] = mat_noise("towel", ["ffffff", "f4f0e8"], scale=30, rough=0.95)
M["towel_b"] = flat("towel_blue", "5aa7c2", 0.95)
M["book"] = mat_noise("books", ["7a3a2a", "2f4a6a", "c9a35a", "4a6a3a"], scale=1.5, rough=0.7)
M["root"] = mat_noise("root", ["4a3322", "6b4a30"], scale=5, rough=0.9)
M["leaf_dry"] = mat_noise("dry_leaf", ["6a4a22", "9a6e32", "b88c46"], scale=3, rough=0.8)
M["clover"] = mat_noise("clover", ["3d6e24", "5c8f34"], scale=6, rough=0.5)

# ====================================================================== LAYOUT (1 unit ~ 1 cm of the miniature)
RW, RD, WT = 3.0, 2.0, 0.24          # inner half width (x), inner half depth (y), wall thickness
OX, OY = RW + WT, RD + WT            # outer half sizes = hole in the grass
FZ = -3.0                            # room floor
PX0, PX1, PY0, PY1 = -RW, -0.25, -RD, 1.05     # pool rectangle
PDP = 0.85; PZB = FZ - PDP           # pool depth / pool bottom
WZ = FZ - 0.13                       # water surface
BOT = -4.9                           # bottom of the cutaway block

def hgt(x, y):
    """ground height: 0 at the hole rim, gentle bumps further out"""
    dx = max(0.0, abs(x) - OX); dy = max(0.0, abs(y) - OY); d = math.hypot(dx, dy)
    f = min(1.0, d / 1.2)
    return f * (0.12 * noise.noise(Vector((x * 0.25, y * 0.25, 1.3))) + 0.05 * noise.noise(Vector((x * 0.9, y * 0.9, 4.1))))
def in_hole(x, y, pad=0.0): return abs(x) < OX + pad and abs(y) < OY + pad
GRAVEL = lambda x, y: (y > 3.0 + 1.2 * math.sin(x * 0.35) and x < -2.0 + 0.6 * math.sin(y * 0.5) and y < 30)

# ====================================================================== GROUND (with the hole)
def ground_patch(bm, x0, x1, y0, y1, step=0.25):
    nx = max(2, int((x1 - x0) / step)); ny = max(2, int((y1 - y0) / step)); V = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx; y = y0 + (y1 - y0) * j / ny; row.append(bm.verts.new((x, y, hgt(x, y))))
        V.append(row)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i])); f.smooth = True
FAR = 34.0
bm = bmesh.new(); ground_patch(bm, -FAR, FAR, OY, FAR, 0.3); ground_patch(bm, -FAR, -OX, -OY, OY, 0.3); ground_patch(bm, OX, FAR, -OY, OY, 0.3)
G_BACK = obj("01_ground_back", bm, [M["topsoil"]], "01_ground")
bm = bmesh.new(); ground_patch(bm, -FAR, FAR, -FAR, -OY, 0.3)
G_FRONT = obj("01_ground_front", bm, [M["topsoil"]], "10_front")

# grass blades
GRASS_PAL = [srgb(h) for h in ("2f5e18", "3f7420", "4f8a26", "5e9a2c", "6fa834", "7fae3a", "8ca63e", "5a7d24")]
GRASS_TIP = [srgb(h) for h in ("9cc24a", "b4cf5a", "a8c84e", "c2c86a")]
GRASS_DRY = [srgb(h) for h in ("a08a4a", "b89c5a", "8a7440", "c6aa6a")]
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
def scatter_grass(name, coll, area, density, hfun, keep, seed, zfun=hgt, parent=None, local=None):
    random.seed(seed); bm = bmesh.new(); cols = []
    (x0, x1), (y0, y1) = area; n = int((x1 - x0) * (y1 - y0) * density); k = 0
    for i in range(n):
        x = rnd(x0, x1); y = rnd(y0, y1)
        if not keep(x, y): continue
        h = hfun(x, y) * rnd(0.55, 1.25)
        blade(bm, cols, (x, y, zfun(x, y) - 0.03), h, rnd(0.022, 0.04) * (0.7 + 0.3 * h), i); k += 1
    me = mesh_from_bm(name, bm, [M["grass"]]); add_attr(me, "col", cols, 'FLOAT_COLOR')
    o = new_obj(name, me, C[coll]); print("grass", name, k)
    return o
def grass_h(x, y):
    n_ = noise.noise(Vector((x * 0.3, y * 0.3, 7.0)))
    return max(0.2, E("GH", "0.5") + 0.3 * n_)
DENS = E("GRASSD", "190")
def keep_back(x, y): return not in_hole(x, y, 0.05) and not GRAVEL(x, y) and (y > -OY)
def keep_front(x, y): return not in_hole(x, y, 0.05) and not GRAVEL(x, y) and (y <= -OY)
scatter_grass("01_grass_back", "01_ground", ((-11, 11), (-OY, 14)), DENS, grass_h, keep_back, 3)
scatter_grass("01_grass_front", "10_front", ((-11, 11), (-12, -OY)), DENS, grass_h, keep_front, 4)
# far grass (sparser, blurred anyway)
scatter_grass("01_grass_far", "01_ground", ((-30, 30), (14, 32)), 18, lambda x, y: 1.1, lambda x, y: True, 5)

# pebbles / gravel path / dry leaves / clover
def scatter_rocks(name, coll, n, area, rmin, rmax, keep, seed, flat_=(0.45, 0.7), zfun=None):
    zfun = zfun or hgt
    random.seed(seed); bm = bmesh.new(); rv = []; k = 0; t_ = 0
    while k < n and t_ < n * 20:
        t_ += 1; x = rnd(*area[0]); y = rnd(*area[1])
        if not keep(x, y): continue
        r = rmin + (rmax - rmin) * random.random() ** 2.0
        vs = rock_blob(bm, (x, y, zfun(x, y) + r * 0.2), r, rnd(*flat_), seed=k * 1.37); rr = random.random(); rv.extend([rr] * len(vs)); k += 1
    me = mesh_from_bm(name, bm, [M["pebble"]]); add_attr(me, "rnd", rv); return new_obj(name, me, C[coll])
scatter_rocks("01_gravel", "01_ground", 1400, ((-14, 1), (2.5, 16)), 0.12, 0.32, lambda x, y: GRAVEL(x, y), 11)
scatter_rocks("01_pebbles_back", "01_ground", 90, ((-10, 10), (-OY, 12)), 0.08, 0.45, lambda x, y: keep_back(x, y) and not in_hole(x, y, 0.4), 12)
scatter_rocks("01_pebbles_front", "10_front", 70, ((-10, 10), (-10, -OY)), 0.08, 0.5, lambda x, y: keep_front(x, y) and not in_hole(x, y, 0.4), 13)
def dry_leaves(name, coll, n, area, keep, seed):
    random.seed(seed); bm = bmesh.new()
    for i in range(n * 4):
        if i // 4 >= n: break
        x = rnd(*area[0]); y = rnd(*area[1])
        if not keep(x, y): continue
        L_ = rnd(0.25, 0.5); a = rnd(0, 6.283); X = Vector((math.cos(a), math.sin(a), 0)); Y = Vector((-math.sin(a), math.cos(a), 0))
        c = Vector((x, y, hgt(x, y) + 0.03)); vs = []
        for j in range(10):
            t = j / 10 * 6.283; vs.append(bm.verts.new(c + X * L_ * math.cos(t) + Y * L_ * 0.4 * math.sin(t) + Vector((0, 0, 0.05 * math.sin(t * 2) + 0.06 * abs(math.cos(t))))))
        f = bm.faces.new(vs); f.smooth = True
    o = obj(name, bm, [M["leaf_dry"]], coll); o.modifiers.new("s", 'SOLIDIFY').thickness = 0.01; return o
dry_leaves("01_leaves_front", "10_front", 30, ((-8, 8), (-9, -OY - 0.5)), keep_front, 21)
dry_leaves("01_leaves_back", "01_ground", 20, ((-8, 8), (OY + 0.5, 10)), keep_back, 22)
def clover(name, coll, n, area, keep, seed):
    random.seed(seed); bm = bmesh.new(); k = 0
    while k < n:
        x = rnd(*area[0]); y = rnd(*area[1])
        if not keep(x, y): continue
        k += 1; c = Vector((x, y, hgt(x, y) + rnd(0.12, 0.3))); s = rnd(0.05, 0.08); a0 = rnd(0, 6.283)
        bm_beam(bm, (x, y, hgt(x, y)), c, 0.012, seg=4)
        for j in range(3):
            a = a0 + j * 2.094; d = Vector((math.cos(a), math.sin(a), 0.15)); cc = c + d * s
            bm_sphere(bm, cc, s, 0, sub=2, sc_=(1, 1, 0.08))
    return obj(name, bm, [M["clover"]], coll, smooth=True)
clover("01_clover_front", "10_front", 35, ((-7, 7), (-8, -OY - 0.3)), keep_front, 31)
clover("01_clover_back", "01_ground", 30, ((-7, 7), (OY + 0.3, 8)), keep_back, 32)

# ====================================================================== WALLS: real bricks + mortar
def brick_wall(name, coll, a, b, z0, z1, inward, seed):
    """wall along segment a->b (horizontal), bricks fill thickness WT on the 'outward' side of the inner face line"""
    random.seed(seed); bm = bmesh.new(); rv = []
    a, b = Vector((a[0], a[1], 0.0)), Vector((b[0], b[1], 0.0)); L_ = (b - a).length; T = (b - a).normalized(); Nn = Vector(inward)
    BL, BH, G = 0.42, 0.16, 0.026; rows = int((z1 - z0) / (BH + G))
    for r in range(rows):
        z = z0 + r * (BH + G) + BH / 2 + G
        off = (BL + G) / 2 if r % 2 else 0.0; s = -off
        while s < L_:
            s0 = max(0.0, s); s1 = min(L_, s + BL)
            if s1 - s0 > 0.06:
                c = a + T * ((s0 + s1) / 2) - Nn * (WT / 2) + Nn * rnd(-0.006, 0.012)
                vs = bm_box(bm, (c.x, c.y, z + rnd(-0.004, 0.004)), (1, 1, 1))
                # orient
                X = T; Y = -Nn; Z = Vector((0, 0, 1)); Mx = basis(X, Y, Z)
                for v in vs: v.co = c + Vector((0, 0, z - c.z)) + (Mx.to_3x3() @ Vector((v.co.x - c.x, v.co.y - c.y, v.co.z - z))) if False else v.co
                rr = random.random(); rv.extend([rr] * len(vs))
                ext = ((s1 - s0 - G), WT * 0.98, BH)
                for v in vs:
                    lv = v.co - Vector((c.x, c.y, z))
                    v.co = Vector((c.x, c.y, z)) + T * (math.copysign(ext[0] / 2, lv.dot(T)) if abs(lv.dot(T)) > 1e-6 else 0) \
                        + (-Nn) * (math.copysign(ext[1] / 2, lv.dot(-Nn)) if abs(lv.dot(-Nn)) > 1e-6 else 0) + Vector((0, 0, math.copysign(BH / 2, lv.z)))
            s += BL + G
    me = mesh_from_bm(name, bm, [M["brick"]]); add_attr(me, "rnd", rv); o = new_obj(name, me, C[coll]); bevel(o, 0.012, 2)
    # mortar backing (recessed)
    bm = bmesh.new(); c = (a + b) / 2 - Nn * (WT / 2 + 0.03)
    vs = bm_box(bm, (c.x, c.y, (z0 + z1) / 2), (1, 1, 1))
    for v in vs:
        lv = v.co - Vector((c.x, c.y, (z0 + z1) / 2))
        v.co = Vector((c.x, c.y, (z0 + z1) / 2)) + T * math.copysign(L_ / 2 - 0.04, lv.dot(T)) + (-Nn) * math.copysign(WT / 2 - 0.02, lv.dot(-Nn)) + Vector((0, 0, math.copysign((z1 - z0) / 2, lv.z)))
    obj(name + "_mortar", bm, [M["mortar"]], coll)
    return o
brick_wall("03_wall_back", "03_walls", (-OX, RD), (OX, RD), FZ, 0.0, (0, -1, 0), 41)
brick_wall("03_wall_left", "03_walls", (-RW, -OY), (-RW, OY), FZ, 0.0, (1, 0, 0), 42)
brick_wall("03_wall_right", "03_walls", (RW, -OY), (RW, OY), FZ, 0.0, (-1, 0, 0), 43)
brick_wall("10_wall_front", "10_front", (-OX, -RD), (OX, -RD), FZ, 0.0, (0, 1, 0), 44)
# wooden rim around the opening (top of walls)
bm = bmesh.new()
for (a, b, w) in (((-OX - 0.05, OY - WT / 2), (OX + 0.05, OY - WT / 2), WT + 0.1), ((-OX - 0.05, -OY + WT / 2), (OX + 0.05, -OY + WT / 2), WT + 0.1)):
    bm_obox(bm, (a[0], a[1], -0.05), (b[0], b[1], -0.05), w, 0.14)
for x in (-OX + WT / 2, OX - WT / 2):
    bm_obox(bm, (x, -OY + WT, -0.05), (x, OY - WT, -0.05), WT + 0.1, 0.14)
o = obj("03_rim", bm, [M["wood_dark"]], "03_walls"); add_attr(o.data, "rnd", [0.5] * len(o.data.vertices)); box_uv(o, 1.0); bevel(o, 0.02)

# ====================================================================== FLOOR + POOL
bm = bmesh.new(); bm_box(bm, ((PX1 + RW) / 2, 0, FZ - 0.08), (RW - PX1, 2 * RD, 0.16)); bm_box(bm, ((PX0 + PX1) / 2, (PY1 + RD) / 2, FZ - 0.08), (PX1 - PX0, RD - PY1, 0.16))
obj("05_floor_base", bm, [M["base"]], "05_floor")
def planks(x0, x1, y0, y1, seed):
    random.seed(seed); bm = bmesh.new(); rv = []; W = 0.24; G = 0.012; y = y0
    while y < y1 - 0.02:
        yy = min(y1, y + W); x = x0 - rnd(0, 0.8)
        while x < x1:
            L_ = rnd(0.9, 1.8); xa = max(x0, x); xb = min(x1, x + L_)
            if xb - xa > 0.1:
                vs = bm_box(bm, ((xa + xb) / 2, (y + yy) / 2, FZ - 0.02 + rnd(0, 0.006)), (xb - xa - G, yy - y - G, 0.05)); rr = random.random(); rv.extend([rr] * len(vs))
            x += L_
        y += W
    return bm, rv
bmA, rvA = planks(PX1 + 0.32, RW, -RD, RD, 51); bmB, rvB = planks(-RW, PX1 + 0.32, PY1 + 0.32, RD, 52)
for nm, b_, r_ in (("05_floor_a", bmA, rvA), ("05_floor_b", bmB, rvB)):
    o = obj(nm, b_, [M["wood"]], "05_floor"); add_attr(o.data, "rnd", r_); box_uv(o, 1.0); bevel(o, 0.008, 1)
# coping stones around the pool (right + back edges)
random.seed(53); bm = bmesh.new()
y = PY0
while y < PY1 + 0.3:
    bm_box(bm, (PX1 + 0.14, y + 0.2, FZ - 0.005), (0.36, 0.38, 0.07)); y += 0.41
x = PX0
while x < PX1 + 0.3:
    bm_box(bm, (x + 0.2, PY1 + 0.14, FZ - 0.003), (0.38, 0.36, 0.07)); x += 0.41
o = obj("04_coping", bm, [M["coping"]], "04_pool"); bevel(o, 0.02, 2)
# pool shell (grout) + mosaic tiles (pieces kept separate for the build animation)
bm = bmesh.new()
bm_box(bm, ((PX0 + PX1) / 2, (PY0 + PY1) / 2, PZB - 0.05), (PX1 - PX0, PY1 - PY0, 0.1))
bm_box(bm, (PX1 + 0.05, (PY0 + PY1) / 2, (FZ + PZB) / 2 - 0.05), (0.1, PY1 - PY0, PDP + 0.1))
bm_box(bm, ((PX0 + PX1) / 2, PY1 + 0.05, (FZ + PZB) / 2 - 0.05), (PX1 - PX0 + 0.2, 0.1, PDP + 0.1))
bm_box(bm, (PX0 - 0.05, (PY0 + PY1) / 2, (FZ + PZB) / 2 - 0.05), (0.1, PY1 - PY0, PDP + 0.1))
obj("04_shell", bm, [M["grout"]], "04_pool")
bm = bmesh.new(); bm_box(bm, ((PX0 + PX1) / 2, PY0 - 0.05, (FZ + PZB) / 2 - 0.05), (PX1 - PX0 + 0.2, 0.1, PDP + 0.1)); obj("10_shell_front", bm, [M["grout"]], "10_front")
TILE_PAL = [srgb(h) for h in ("0fa8c0", "1cbcd0", "2ccad6", "0a8fb0", "3fd3dc", "1597c0", "55dde0", "0c7fa8", "22b0d6")]
TILE_DARK = [srgb(h) for h in ("0e5f88", "12709a", "0b4f78")]
def tiles(name, coll, origin, u, v, nu, nv, normal, seed, band_top=False):
    random.seed(seed); bm = bmesh.new(); cols = []; S_ = 0.16; G = 0.022
    O = Vector(origin); U = Vector(u); V = Vector(v); Nn = Vector(normal)
    for j in range(nv):
        for i in range(nu):
            c = O + U * ((i + 0.5) * (S_ + G)) + V * ((j + 0.5) * (S_ + G)) + Nn * (0.018 + rnd(0, 0.004))
            vs = bm_box(bm, c, (1, 1, 1))
            for vv in vs:
                lv = vv.co - c
                vv.co = c + U * math.copysign(S_ / 2, lv.dot(U)) + V * math.copysign(S_ / 2, lv.dot(V)) + Nn * math.copysign(0.016, lv.dot(Nn))
            col = random.choice(TILE_DARK) if (band_top and j == nv - 1) else random.choice(TILE_PAL)
            cols.extend([col] * len(vs))
    me = mesh_from_bm(name, bm, [M["tile"]]); add_attr(me, "col", cols, 'FLOAT_COLOR'); o = new_obj(name, me, C[coll]); bevel(o, 0.006, 1); return o
TS = 0.182
nu = int((PX1 - PX0) / TS); nv = int((PY1 - PY0) / TS); nz = int(PDP / TS)
tiles("04_tiles_floor", "04_pool", (PX0 + ((PX1 - PX0) - nu * TS) / 2, PY0 + ((PY1 - PY0) - nv * TS) / 2, PZB), (1, 0, 0), (0, 1, 0), nu, nv, (0, 0, 1), 61)
tiles("04_tiles_right", "04_pool", (PX1, PY0 + ((PY1 - PY0) - nv * TS) / 2, PZB + (PDP - nz * TS)), (0, 1, 0), (0, 0, 1), nv, nz, (-1, 0, 0), 62, True)
tiles("04_tiles_back", "04_pool", (PX0 + ((PX1 - PX0) - nu * TS) / 2, PY1, PZB + (PDP - nz * TS)), (1, 0, 0), (0, 0, 1), nu, nz, (0, -1, 0), 63, True)
tiles("04_tiles_left", "04_pool", (PX0, PY0 + ((PY1 - PY0) - nv * TS) / 2, PZB + (PDP - nz * TS)), (0, 1, 0), (0, 0, 1), nv, nz, (1, 0, 0), 64, True)
tiles("10_tiles_front", "10_front", (PX0 + ((PX1 - PX0) - nu * TS) / 2, PY0, PZB + (PDP - nz * TS)), (1, 0, 0), (0, 0, 1), nu, nz, (0, 1, 0), 65, True)
# water
bm = bmesh.new(); bm_box(bm, ((PX0 + PX1) / 2, (PY0 + PY1) / 2 + 0.0005, (WZ + PZB) / 2 + 0.005), (PX1 - PX0 - 0.004, PY1 - PY0 - 0.002, WZ - PZB - 0.01))
WATER = obj("04_water", bm, [M["water"]], "04_pool")
# pool ladder (steel)
bm = bmesh.new()
for dx in (-0.22, 0.22):
    x = -1.3 + dx
    bm_tube(bm, [(x, PY1 + 0.32, FZ + 0.0), (x, PY1 + 0.25, FZ + 0.38), (x, PY1 + 0.05, FZ + 0.42), (x, PY1 - 0.08, FZ + 0.2), (x, PY1 - 0.1, FZ - 0.6)], [0.028] * 5, seg=8)
for k in range(3): bm_beam(bm, (-1.52, PY1 - 0.1, FZ - 0.15 - k * 0.22), (-1.08, PY1 - 0.1, FZ - 0.15 - k * 0.22), 0.022, seg=6)
obj("04_ladder", bm, [M["steel"]], "04_pool", smooth=True)

# ====================================================================== STAIRS (back right, from the grass down to the floor)
NST = 10; RISE = -FZ / NST; RUN = 0.25; SY0, SY1 = RD - 0.82, RD - 0.02; SX0 = RW - NST * RUN
random.seed(71); bm = bmesh.new(); rv = []
for k in range(1, NST):
    xa = SX0 + (k - 1) * RUN; z = FZ + RISE * k
    vs = bm_box(bm, (xa + RUN / 2 + 0.01, (SY0 + SY1) / 2, z - 0.035), (RUN + 0.05, SY1 - SY0, 0.07)); rr = random.random(); rv.extend([rr] * len(vs))
    vs = bm_box(bm, (xa + RUN / 2, (SY0 + SY1) / 2 + 0.03, (FZ + z - 0.07) / 2), (RUN, SY1 - SY0 - 0.06, z - 0.07 - FZ)); rv.extend([0.2] * len(vs))
o = obj("06_stairs", bm, [M["wood"]], "06_stairs"); add_attr(o.data, "rnd", rv); box_uv(o, 1.0); bevel(o, 0.012, 2)
bm = bmesh.new(); RY_ = SY0 - 0.04
for k in range(1, NST, 2):
    xa = SX0 + (k - 0.5) * RUN; z = FZ + RISE * k; bm_beam(bm, (xa, RY_, z), (xa, RY_, z + 0.72), 0.035, seg=8)
bm_tube(bm, [(SX0 + 0.5 * RUN, RY_, FZ + RISE + 0.74), (SX0 + 0.5 * RUN + (NST - 2) * RUN, RY_, FZ + RISE * (NST - 1) + 0.74)], [0.04, 0.04], seg=10)
o = obj("06_railing", bm, [M["wood_rail"]], "06_stairs", smooth=True); box_uv(o, 1.0)

# ====================================================================== FURNITURE
def rbox(name, coll, c, s, mat, w=0.06, seg=3):
    bm = bmesh.new(); bm_box(bm, c, s); o = obj(name, bm, [mat], coll); bevel(o, w, seg)
    for p in o.data.polygons: p.use_smooth = True
    o.modifiers["bv"].harden_normals = False; return o
# sofa against the right wall
SX, SYc = RW - 0.42, -0.55
rbox("07_sofa_base", "07_furniture", (SX, SYc, FZ + 0.17), (0.75, 1.75, 0.3), M["fabric"], 0.07)
rbox("07_sofa_seat_a", "07_furniture", (SX - 0.04, SYc - 0.42, FZ + 0.38), (0.62, 0.82, 0.14), M["fabric"], 0.06)
rbox("07_sofa_seat_b", "07_furniture", (SX - 0.04, SYc + 0.42, FZ + 0.38), (0.62, 0.82, 0.14), M["fabric"], 0.06)
rbox("07_sofa_back", "07_furniture", (SX + 0.3, SYc, FZ + 0.62), (0.2, 1.75, 0.6), M["fabric"], 0.08)
rbox("07_sofa_arm_a", "07_furniture", (SX, SYc - 0.95, FZ + 0.4), (0.75, 0.18, 0.42), M["fabric"], 0.08)
rbox("07_sofa_arm_b", "07_furniture", (SX, SYc + 0.95, FZ + 0.4), (0.75, 0.18, 0.42), M["fabric"], 0.08)
for k, (dy, m_) in enumerate(((-0.5, M["pillow_a"]), (0.05, M["pillow_c"]), (0.5, M["pillow_b"]))):
    o = rbox("07_pillow_%d" % k, "07_furniture", (SX + 0.12, SYc + dy, FZ + 0.62), (0.12, 0.38, 0.34), m_, 0.08, 4); o.rotation_euler = (math.radians(rnd(-8, 8)), math.radians(-15), 0)
# coffee table
bm = bmesh.new(); TX, TYc = 1.25, -0.5
bm_box(bm, (TX, TYc, FZ + 0.36), (0.6, 0.95, 0.06))
for sx in (-1, 1):
    for sy in (-1, 1): bm_box(bm, (TX + sx * 0.24, TYc + sy * 0.4, FZ + 0.17), (0.05, 0.05, 0.33))
bm_box(bm, (TX, TYc, FZ + 0.1), (0.5, 0.85, 0.03))
o = obj("07_table", bm, [M["wood_dark"]], "07_furniture"); add_attr(o.data, "rnd", [0.6] * len(o.data.vertices)); box_uv(o, 1.0); bevel(o, 0.012)
bm = bmesh.new()
for k in range(3): bm_box(bm, (TX + 0.05, TYc - 0.2, FZ + 0.42 + k * 0.035), (0.26 - k * 0.03, 0.34 - k * 0.02, 0.032), 0)
bm_cyl(bm, (TX - 0.1, TYc + 0.22, FZ + 0.44), 0.05, 0.1, 0, seg=12)
o = obj("07_books", bm, [M["book"]], "07_furniture"); bevel(o, 0.006)
# rug
bm = bmesh.new(); bm_box(bm, (1.55, -0.5, FZ + 0.012), (1.9, 2.0, 0.018)); o = obj("07_rug", bm, [M["rug"]], "07_furniture"); bevel(o, 0.008)
# lounger + striped towel behind the pool
bm = bmesh.new(); LX = -1.75
bm_box(bm, (LX, PY1 + 0.5, FZ + 0.17), (1.35, 0.5, 0.06))
bm_box(bm, (LX - 0.62, PY1 + 0.5, FZ + 0.33), (0.36, 0.5, 0.05), rot=Euler((0, math.radians(-38), 0)))
for sx in (-0.55, 0.5):
    for sy in (-0.2, 0.2): bm_box(bm, (LX + sx, PY1 + 0.5 + sy, FZ + 0.07), (0.05, 0.05, 0.14))
o = obj("07_lounger", bm, [M["wood"]], "07_furniture"); add_attr(o.data, "rnd", [0.3] * len(o.data.vertices)); box_uv(o, 1.0); bevel(o, 0.01)
bm = bmesh.new()
for k in range(7): bm_box(bm, (LX + 0.1 - 0.5 + k * 0.16, PY1 + 0.5, FZ + 0.215), (0.08, 0.46, 0.03), 0 if k % 2 else 1)
o = obj("07_towel", bm, [M["towel"], M["towel_b"]], "07_furniture"); bevel(o, 0.01)
# plants
def plant(name, c, pot_r, h, seed, n=22, leaf=0.32):
    bm = bmesh.new(); bm_cyl(bm, (c[0], c[1], FZ + pot_r * 0.9), pot_r, pot_r * 1.8, 0, seg=16, r2=pot_r * 1.25)
    bm_cyl(bm, (c[0], c[1], FZ + pot_r * 1.75), pot_r * 1.15, 0.03, 1, seg=16)
    random.seed(seed)
    for i in range(n):
        a = rnd(0, 6.283); el = rnd(0.25, 1.2); top = Vector((c[0] + math.cos(a) * h * 0.35 * math.cos(el), c[1] + math.sin(a) * h * 0.35 * math.cos(el), FZ + pot_r * 1.8 + h * (0.35 + 0.6 * math.sin(el) * rnd(0.6, 1))))
        base = Vector((c[0], c[1], FZ + pot_r * 1.7)); bm_beam(bm, base, top, 0.012, 2, seg=4)
        d = (top - base).normalized(); X = d.cross(Vector((0, 0, 1))).normalized(); Y = X.cross(d).normalized(); L_ = leaf * rnd(0.7, 1.2); vs = []
        for j in range(12):
            t = j / 12 * 6.283; vs.append(bm.verts.new(top + d * L_ * 0.5 * (1 + math.cos(t)) + X * L_ * 0.32 * math.sin(t) + Y * 0.04 * math.sin(t) ** 2))
        f = bm.faces.new(vs); f.material_index = 2; f.smooth = True
    o = obj(name, bm, [M["terracotta"], M["topsoil"], M["leaf"]], "07_furniture"); o.modifiers.new("s", 'SOLIDIFY').thickness = 0.008; return o
plant("07_plant_a", (0.55, 1.0), 0.17, 0.9, 81)
plant("07_plant_b", (RW - 0.3, -RD + 0.3), 0.2, 1.25, 82, n=26, leaf=0.4)
plant("07_plant_c", (-0.05, PY1 + 0.55), 0.12, 0.55, 83, n=14, leaf=0.22)
# slide into the pool (U channel swept along a curve) + little ladder
def sweep_u(bm, pts, r, th, mi=0, n_per=8):
    P = [Vector(p) for p in pts]; path = []
    for i in range(len(P) - 1):
        for k in range(n_per): path.append(P[i].lerp(P[i + 1], k / n_per))
    path.append(P[-1]); prof = []
    for j in range(13):
        a = math.pi * j / 12; prof.append((math.cos(a) * r, -math.sin(a) * r))
    for j in range(12, -1, -1):
        a = math.pi * j / 12; prof.append((math.cos(a) * (r + th), -math.sin(a) * (r + th)))
    rings = []
    for i, p in enumerate(path):
        T = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); X = T.cross(Vector((0, 0, 1))).normalized(); Z = X.cross(T).normalized()
        rings.append([bm.verts.new(p + X * u + Z * v) for u, v in prof])
    m = len(prof)
    for ra, rb in zip(rings, rings[1:]):
        for j in range(m):
            f = bm.faces.new((ra[j], ra[(j + 1) % m], rb[(j + 1) % m], rb[j])); f.smooth = True; f.material_index = mi
    for rr in (rings[0], rings[-1]): f = bm.faces.new(rr); f.material_index = mi
SL = [(0.55, -1.55, FZ + 1.05), (0.15, -1.45, FZ + 0.8), (-0.3, -1.2, FZ + 0.42), (-0.7, -0.95, FZ + 0.12), (-1.0, -0.85, WZ + 0.05)]
bm = bmesh.new(); sweep_u(bm, SL, 0.17, 0.035)
obj("07_slide", bm, [M["slide"]], "07_furniture")
bm = bmesh.new()
for dy in (-0.16, 0.16): bm_beam(bm, (0.75, -1.55 + dy, FZ), (0.62, -1.55 + dy, FZ + 1.12), 0.025, seg=6)
for k in range(4): bm_beam(bm, (0.74 - k * 0.03, -1.71, FZ + 0.22 + k * 0.25), (0.74 - k * 0.03, -1.39, FZ + 0.22 + k * 0.25), 0.02, seg=6)
bm_box(bm, (0.6, -1.55, FZ + 1.06), (0.3, 0.42, 0.04))
obj("07_slide_ladder", bm, [M["steel"]], "07_furniture", smooth=False)

# ====================================================================== LAMPS (all warm lights are keyable via obj['light'] + light energy)
LIGHTS = []
def point(name, loc, energy, col=(1.0, 0.72, 0.42), r=0.05):
    d = bpy.data.lights.new(name, 'POINT'); d.energy = energy; d.color = col; d.shadow_soft_size = r
    o = new_obj(name, d, C["08_lights"]); o.location = loc; o.visible_camera = False; LIGHTS.append(o); return o
# floor lamp by the sofa
bm = bmesh.new(); LX2, LY2 = RW - 0.35, 0.75
bm_cyl(bm, (LX2, LY2, FZ + 0.02), 0.15, 0.04, 0, seg=20); bm_beam(bm, (LX2, LY2, FZ), (LX2, LY2, FZ + 1.25), 0.018, 0, seg=8)
obj("08_floorlamp", bm, [M["brass"]], "08_lights", smooth=True)
bm = bmesh.new(); bm_cyl(bm, (LX2, LY2, FZ + 1.32), 0.22, 0.28, 0, seg=24, r2=0.13); bm.normal_update(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.normal.z) > 0.9], context='FACES')
o = obj("08_floorlamp_shade", bm, [M["lamp_shade"]], "08_lights", smooth=True); o["light"] = 1.0; o.modifiers.new("s", 'SOLIDIFY').thickness = 0.01
point("L_floorlamp", (LX2, LY2, FZ + 1.28), E("LAMPW", "45"))
# wall sconces (brass arm + glass globe)
for k, (p, nrm) in enumerate((((-2.2, RD, -1.15), (0, -1, 0)), ((-0.85, RD, -1.15), (0, -1, 0)), ((RW, -1.55, -1.25), (-1, 0, 0)), ((-RW, -0.4, -1.4), (1, 0, 0)))):
    p = Vector(p); n_ = Vector(nrm); bm = bmesh.new()
    bm_cyl(bm, p + n_ * 0.02, 0.07, 0.04, 0, seg=12, rot=Euler((math.pi / 2, 0, 0)) if abs(n_.y) > 0.5 else Euler((0, math.pi / 2, 0)))
    bm_beam(bm, p + n_ * 0.02, p + n_ * 0.2 + Vector((0, 0, 0.06)), 0.015, 0, seg=6)
    obj("08_sconce_%d" % k, bm, [M["brass"]], "08_lights", smooth=True)
    bm = bmesh.new(); bm_sphere(bm, p + n_ * 0.22 + Vector((0, 0, 0.13)), 0.085, 0, sub=3)
    o = obj("08_sconce_globe_%d" % k, bm, [M["bulb"]], "08_lights", smooth=True); o["light"] = 1.0; o.visible_shadow = False
    point("L_sconce_%d" % k, p + n_ * 0.22 + Vector((0, 0, 0.13)), E("SCONCEW", "14"))
# pool lights (under water, turquoise) + glow above the water
for k, y in enumerate((-1.2, 0.3)):
    d = bpy.data.lights.new("L_pool_%d" % k, 'POINT'); d.energy = E("POOLW", "130"); d.color = (0.35, 0.95, 1.0); d.shadow_soft_size = 0.3
    o = new_obj("L_pool_%d" % k, d, C["08_lights"]); o.location = (PX0 + 0.3 if k == 0 else (PX0 + PX1) / 2, y, PZB + 0.35); o.visible_camera = False; o.visible_transmission = False; o.visible_glossy = False; LIGHTS.append(o)
d = bpy.data.lights.new("L_pool_glow", 'AREA'); d.shape = 'RECTANGLE'; d.size = PX1 - PX0; d.size_y = PY1 - PY0; d.energy = E("GLOWW", "160"); d.color = (0.3, 0.9, 1.0)
o = new_obj("L_pool_glow", d, C["08_lights"]); o.location = ((PX0 + PX1) / 2, (PY0 + PY1) / 2, WZ + 0.06); o.rotation_euler = (math.pi, 0, 0); LIGHTS.append(o)
o.visible_glossy = False; o.visible_camera = False; o.visible_transmission = False
# soft fill inside the room (warm bounce)
d = bpy.data.lights.new("L_room_fill", 'AREA'); d.size = 4.0; d.size_y = 2.5; d.shape = 'RECTANGLE'; d.energy = E("ROOMW", "90"); d.color = (1.0, 0.74, 0.5)
o = new_obj("L_room_fill", d, C["08_lights"]); o.location = (0.8, -0.2, -0.25); o.rotation_euler = (0, 0, 0); o.visible_camera = False; o.visible_glossy = False; LIGHTS.append(o)

# ====================================================================== SOIL LINERS (behind the bricks) + DIRT FILL for the dig
bm = bmesh.new(); LT = 0.12; LZ0 = PZB - 0.3
bm_box(bm, (0, OY + LT / 2, (LZ0) / 2), (2 * OX + 2 * LT, LT, -LZ0))
bm_box(bm, (-OX - LT / 2, 0, LZ0 / 2), (LT, 2 * OY, -LZ0)); bm_box(bm, (OX + LT / 2, 0, LZ0 / 2), (LT, 2 * OY, -LZ0))
obj("02_liner", bm, [M["soilcut"]], "02_bg")
bm = bmesh.new(); bm_box(bm, (0, -OY - LT / 2, LZ0 / 2), (2 * OX + 2 * LT, LT, -LZ0)); obj("10_liner_front", bm, [M["soilcut"]], "10_front")
bm = bmesh.new(); zt = FZ - 0.16; zb = PZB - 0.12
bm_box(bm, ((PX1 + 0.1 + OX) / 2, 0, (zt + zb) / 2), (OX - PX1 - 0.1, 2 * OY, zt - zb))
bm_box(bm, ((-OX + PX1 + 0.1) / 2, (PY1 + 0.1 + OY) / 2, (zt + zb) / 2), (PX1 + 0.1 + OX, OY - PY1 - 0.1, zt - zb))
bm_box(bm, (0, 0, zb - 0.1), (2 * OX, 2 * OY, 0.2))
obj("02_pitfloor", bm, [M["soilcut"]], "02_bg")
C["02_dirt"] = bpy.data.collections.new("02_dirt"); sc.collection.children.link(C["02_dirt"])
DZR = FZ - 0.16; DZP = PZB - 0.12
bm = bmesh.new(); bm_box(bm, (0, 0, DZR / 2), (2 * OX - 0.01, 2 * OY - 0.01, -DZR))
DIRT_R = obj("02_dirt_room", bm, [M["soilcut"]], "02_dirt")
bm = bmesh.new(); bm_box(bm, ((PX0 + PX1) / 2, (PY0 + PY1) / 2, DZP / 2), (PX1 - PX0 + 0.19, PY1 - PY0 + 0.19, -DZP))
DIRT_P = obj("02_dirt_pool", bm, [M["soilcut"]], "02_dirt")
for _o in (DIRT_R, DIRT_P):
    _d = _o.modifiers.new("sub", 'SUBSURF'); _d.levels = _d.render_levels = 3; _d.subdivision_type = 'SIMPLE'
    _d = _o.modifiers.new("disp", 'DISPLACE'); _t = bpy.data.textures.new("dirtn", 'CLOUDS'); _t.noise_scale = 0.3; _d.texture = _t; _d.strength = 0.08

# ====================================================================== LID (grass trapdoor, hinged on the back edge)
LIDT = 0.38
LID = bpy.data.objects.new("09_lid", None); C["09_lid"].objects.link(LID); LID.location = (0, OY, 0)
bm = bmesh.new(); bm_box(bm, (0, -OY, -LIDT / 2), (2 * OX - 0.04, 2 * OY - 0.04, LIDT))
for v in bm.verts:
    if v.co.z > -0.01: v.co.z += 0.03 * noise.noise(Vector((v.co.x * 2, v.co.y * 2, 0.5)))
o = obj("09_lid_soil", bm, [M["soilcut"]], "09_lid"); o.parent = LID
d_ = o.modifiers.new("sub", 'SUBSURF'); d_.levels = 2; d_.render_levels = 2; d_.subdivision_type = 'SIMPLE'
dd = o.modifiers.new("disp", 'DISPLACE'); t_ = bpy.data.textures.new("lidn", 'CLOUDS'); t_.noise_scale = 0.25; dd.texture = t_; dd.strength = 0.06
# underside wood boards + frame
bm = bmesh.new(); rv = []
for k in range(int(2 * OX / 0.3)):
    x = -OX + 0.17 + k * 0.3; vs = bm_box(bm, (x, -OY, -LIDT - 0.03), (0.28, 2 * OY - 0.12, 0.06)); rv.extend([random.random()] * len(vs))
vs = bm_box(bm, (0, -2 * OY + 0.2, -LIDT - 0.08), (2 * OX - 0.3, 0.12, 0.06)); rv.extend([0.5] * len(vs))
vs = bm_box(bm, (0, -0.2, -LIDT - 0.08), (2 * OX - 0.3, 0.12, 0.06)); rv.extend([0.5] * len(vs))
o = obj("09_lid_boards", bm, [M["wood_dark"]], "09_lid"); add_attr(o.data, "rnd", rv); box_uv(o, 1.0); bevel(o, 0.01); o.parent = LID
# roots hanging from the lid soil edge
random.seed(91); bm = bmesh.new()
for k in range(26):
    side = random.choice(("f", "l", "r")); s = rnd(-0.9, 0.9)
    if side == "f": p = Vector((s * OX, -2 * OY + 0.02, -rnd(0.05, LIDT)))
    elif side == "l": p = Vector((-OX + 0.02, -OY + s * OY, -rnd(0.05, LIDT)))
    else: p = Vector((OX - 0.02, -OY + s * OY, -rnd(0.05, LIDT)))
    L_ = rnd(0.1, 0.35); pts = [p, p + Vector((rnd(-0.05, 0.05), rnd(-0.05, 0.05), -L_ * 0.5)), p + Vector((rnd(-0.08, 0.08), rnd(-0.08, 0.08), -L_))]
    bm_tube(bm, pts, [0.012, 0.007, 0.002], seg=5, n_per=3)
o = obj("09_lid_roots", bm, [M["root"]], "09_lid", smooth=True); o.parent = LID
# grass on the lid (local coords)
def keep_lid(x, y): return abs(x) < OX - 0.08 and -2 * OY + 0.1 < y < -0.08
g = scatter_grass("09_lid_grass", "09_lid", ((-OX, OX), (-2 * OY, 0)), DENS * 1.15, grass_h, keep_lid, 92, zfun=lambda x, y: 0.02)
g.parent = LID
o = scatter_rocks("09_lid_pebbles", "09_lid", 7, ((-OX + 0.3, OX - 0.3), (-2 * OY + 0.3, -0.3)), 0.07, 0.16, lambda x, y: True, 93, zfun=lambda x, y: 0.0); o.parent = LID
def set_lid(deg): LID.rotation_euler = (math.radians(-deg), 0, 0)

# ====================================================================== NIGHT-ONLY: cutaway soil face, lower ground, forest, fairy lights, fireflies
bm = bmesh.new(); YC = -OY - 0.002
def quad(bm, a, b, c, d, mi=0):
    f = bm.faces.new([bm.verts.new(p) for p in (a, b, c, d)]); f.material_index = mi
CX = 9.0
quad(bm, (-CX, YC, BOT), (-OX, YC, BOT), (-OX, YC, 0.0), (-CX, YC, 0.0))
quad(bm, (OX, YC, BOT), (CX, YC, BOT), (CX, YC, 0.0), (OX, YC, 0.0))
quad(bm, (-OX, YC, BOT), (OX, YC, BOT), (OX, YC, PZB - 0.12), (-OX, YC, PZB - 0.12))
o = obj("11_cut_face", bm, [M["soilcut"]], "11_night")
dd = o.modifiers.new("sub", 'SUBSURF'); dd.levels = dd.render_levels = 4; dd.subdivision_type = 'SIMPLE'
dd = o.modifiers.new("disp", 'DISPLACE'); t_ = bpy.data.textures.new("cutn", 'CLOUDS'); t_.noise_scale = 0.4; dd.texture = t_; dd.strength = 0.12; dd.direction = 'Y'
# side faces of the block (left/right) + floor slab ends (pool/room bottom cut)
bm = bmesh.new()
quad(bm, (-CX, YC, BOT), (-CX, YC, 0), (-CX, 14, 0), (-CX, 14, BOT)); quad(bm, (CX, YC, BOT), (CX, 14, BOT), (CX, 14, 0), (CX, YC, 0))
quad(bm, (-OX, YC, PZB - 0.12), (OX, YC, PZB - 0.12), (OX, YC, FZ - 0.16), (-OX, YC, FZ - 0.16))
obj("11_block_sides", bm, [M["soilcut"]], "11_night")
# embedded stones + roots on the cut face
random.seed(101); bm = bmesh.new(); rv = []
for k in range(70):
    x = rnd(-CX + 0.3, CX - 0.3); z = rnd(BOT + 0.2, -0.3)
    if abs(x) < OX + 0.15 and z > PZB - 0.3: continue
    r = rnd(0.07, 0.28); vs = rock_blob(bm, (x, YC + r * 0.15, z), r, 0.8, seed=k); rr = random.random(); rv.extend([rr] * len(vs))
me = mesh_from_bm("11_cut_stones", bm, [M["pebble"]]); add_attr(me, "rnd", rv); new_obj("11_cut_stones", me, C["11_night"])
bm = bmesh.new()
for k in range(34):
    x0 = rnd(-CX + 0.5, CX - 0.5); z0 = rnd(-0.6, -0.05)
    if abs(x0) < OX + 0.1: x0 = math.copysign(OX + rnd(0.15, 1.5), x0)
    pts = [Vector((x0, YC - 0.02, z0))]
    for j in range(4): pts.append(pts[-1] + Vector((rnd(-0.35, 0.35), 0, -rnd(0.2, 0.55))))
    for p in pts: p.y = YC - 0.025
    bm_tube(bm, pts, [0.03, 0.022, 0.014, 0.008, 0.003], seg=6, n_per=4)
obj("11_cut_roots", bm, [M["root"]], "11_night", smooth=True)
# lower forest floor in front of the block
bm = bmesh.new(); nx_, ny_ = 60, 40; V = []
for j in range(ny_ + 1):
    row = []
    for i in range(nx_ + 1):
        x = -25 + 50 * i / nx_; y = -30 + (YC - 0.05 + 30) * j / ny_; row.append(bm.verts.new((x, y, BOT + 0.15 * noise.noise(Vector((x * 0.3, y * 0.3, 2.0))))))
    V.append(row)
for j in range(ny_):
    for i in range(nx_): f = bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i])); f.smooth = True
obj("11_low_ground", bm, [M["soil"]], "11_night")
random.seed(111); bm = bmesh.new(); rv = []
for k in range(160):
    x = rnd(-12, 12); y = rnd(-12, YC - 0.2); r = rnd(0.08, 0.4) * (1.0 if random.random() < 0.85 else 1.8)
    vs = rock_blob(bm, (x, y, BOT + r * 0.25), r, rnd(0.5, 0.75), seed=k * 0.7); rr = random.random(); rv.extend([rr] * len(vs))
me = mesh_from_bm("11_low_pebbles", bm, [M["pebble"]]); add_attr(me, "rnd", rv); new_obj("11_low_pebbles", me, C["11_night"])
def fern(bm, base, h, a, seed):
    random.seed(seed); d = Vector((math.cos(a), math.sin(a), 0)); side = Vector((-math.sin(a), math.cos(a), 0))
    pts = [base + d * (h * 0.6 * t * t) + Vector((0, 0, h * math.sin(t * 1.6) * 0.8)) for t in [i / 10 for i in range(11)]]
    for i in range(1, 10):
        p = pts[i]; L_ = h * 0.28 * math.sin(math.pi * i / 10)
        for sg in (-1, 1):
            tip = p + side * sg * L_ + Vector((0, 0, -L_ * 0.25)) + d * L_ * 0.2
            vs = [bm.verts.new(p), bm.verts.new(p.lerp(tip, 0.5) + d * L_ * 0.12), bm.verts.new(tip), bm.verts.new(p.lerp(tip, 0.5) - d * L_ * 0.12)]
            f = bm.faces.new(vs); f.smooth = True
    for i in range(10): bm_beam(bm, pts[i], pts[i + 1], 0.012, seg=4)
bm = bmesh.new()
for k, (x, y, h) in enumerate(((-6.5, -5.5, 2.4), (6.8, -4.5, 2.6), (-8.5, -2.8, 2.0), (8.8, -3.3, 2.2), (-4.0, -8.0, 2.8), (5.0, -8.6, 3.0), (-9.0, 1.5, 2.0), (7.8, 2.5, 2.2))):
    zb = BOT if y < YC else hgt(x, y)
    for j in range(7): fern(bm, Vector((x, y, zb)), h * rnd(0.7, 1.1), j * 0.9 + rnd(-0.3, 0.3), k * 10 + j)
o = obj("11_ferns", bm, [M["fern"]], "11_night"); o.modifiers.new("s", 'SOLIDIFY').thickness = 0.01
scatter_grass("11_low_grass", "11_night", ((-14, 14), (-14, YC - 0.1)), 14, lambda x, y: 0.9, lambda x, y: abs(x) > 2.5 or y < -6, 113, zfun=lambda x, y: BOT)
# forest silhouettes far behind (blurred)
bm = bmesh.new()
for k in range(16):
    x = rnd(-40, 40); y = rnd(30, 60); r = rnd(0.8, 2.2); bm_cyl(bm, (x, y, 10), r, 30, 0, seg=10)
M["trunk"] = flat("trunk", "141a20", 0.9); obj("11_trunks", bm, [M["trunk"]], "11_night")
bm = bmesh.new()
for k in range(30): bm_sphere(bm, (rnd(-45, 45), rnd(26, 55), rnd(4, 22)), rnd(3, 7), 0, sub=2)
M["canopy"] = flat("canopy", "0f1d17", 0.8); obj("11_canopy", bm, [M["canopy"]], "11_night", smooth=True)
# fairy lights: a sagging string around the hole on the grass + bokeh fireflies
bm = bmesh.new(); bm2 = bmesh.new()
path = [(-OX - 0.5, OY + 0.4), (-OX - 0.8, OY + 2.6), (0.0, OY + 3.4), (OX + 1.1, OY + 2.2), (OX + 0.7, OY + 0.4)]
prev = None
for i in range(len(path) - 1):
    a, b = Vector((*path[i], 0)), Vector((*path[i + 1], 0))
    for k in range(7):
        t = k / 7; p = a.lerp(b, t); p.z = hgt(p.x, p.y) + 0.55 + 0.35 * abs(math.sin(math.pi * t))
        if prev is not None: bm_beam(bm2, prev, p, 0.008, seg=4)
        bm_sphere(bm, p - Vector((0, 0, 0.05)), 0.05, 0, sub=2); prev = p
o = obj("11_fairy", bm, [M["fairy"]], "11_night", smooth=True); o["light"] = 1.0
M["wire"] = flat("wire", "202018", 0.6); obj("11_fairy_wire", bm2, [M["wire"]], "11_night")
bm = bmesh.new(); random.seed(121)
for k in range(26): bm_sphere(bm, (rnd(-8, 8), rnd(-6, 10), rnd(0.4, 4.5)), rnd(0.025, 0.045), 0, sub=1)
M["firefly"] = light_mat("firefly", "fff6b0", "e8ff7a", strength=E("FLY", "40"))
o = obj("11_fireflies", bm, [M["firefly"]], "11_night", smooth=True); o["light"] = 1.0

# ====================================================================== PINK TWEEZERS (same kit as our other Shorts)
TWL = 5.2; TWS = 0.2
M["tweez"] = flat("tweez", "ff8fc4", 0.35); _tb = M["tweez"].node_tree.nodes["Principled BSDF"]; _tb.inputs["Coat Weight"].default_value = 0.15; _tb.inputs["Coat Roughness"].default_value = 0.2
tw = bpy.data.objects.new("30_tweezers", None); C["30_tools"].objects.link(tw); tw_arms = []
for sg in (1, -1):
    bm = bmesh.new(); prof = [(0.0, 0.16), (-0.35, 0.18), (-TWL * 0.55, 0.15), (-TWL * 0.9, 0.08), (-TWL, 0.045)]; vs = []
    for z, w in prof:
        t_ = -z / TWL; w *= 0.5 * (1.0 - 0.35 * t_ * t_) * E("TWW", "1.0"); th_ = 0.045
        vs.append([bm.verts.new((x, y, z)) for x, y in ((-w, -th_), (w, -th_), (w, th_), (-w, th_))])
    for a, b in zip(vs, vs[1:]):
        for k in range(4): bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(vs[0][::-1]); bm.faces.new(vs[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = new_obj("30_tweezers_arm_" + ("a" if sg > 0 else "b"), mesh_from_bm("twarm", bm, [M["tweez"]]), C["30_tools"])
    bv = o.modifiers.new("bv", 'BEVEL'); bv.width = 0.02; bv.segments = 2
    o.parent = tw; o.location = (0, sg * TWS, TWL); tw_arms.append((o, sg))
bm = bmesh.new(); bm_box(bm, (0, 0, TWL + 0.12), (0.24 * 0.7 * E("TWW", "1.0"), 2 * TWS + 0.06, 0.26))
jb = new_obj("30_tweezers_joint", mesh_from_bm("twj", bm, [M["tweez"]]), C["30_tools"]); jb.parent = tw; jb.modifiers.new("bv", 'BEVEL').width = 0.06
def pose_tweez(tip, handle_dir, view_dir, g, scale=1.0, ang=22):
    th = math.asin(max(-0.5, min(0.5, (g / 2 / scale - TWS) / TWL)))
    for o, sg in tw_arms: o.rotation_euler = (sg * th, 0, 0)
    Z = handle_dir.normalized(); Yp = Z.cross(view_dir).normalized(); Yc = (-view_dir + Z * view_dir.dot(Z)).normalized()
    a_ = math.radians(ang); Y = (Yp * math.cos(a_) + Yc * math.sin(a_)).normalized(); X = Y.cross(Z)
    tw.matrix_world = Matrix.Translation(tip) @ Matrix((X, Y, Z)).transposed().to_4x4() @ Matrix.Diagonal((scale, scale, scale, 1))

# ====================================================================== LIGHT / WORLD / CAMERA
sun_d = bpy.data.lights.new("sun", 'SUN'); sun = new_obj("sun", sun_d, C["00_set"])
wd = bpy.data.worlds.new("world"); sc.world = wd; wd.use_nodes = True; bg = wd.node_tree.nodes["Background"]
cam_d = bpy.data.cameras.new("cam"); cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24; cam_d.clip_start = 0.05; cam_d.clip_end = 300
cam_d.dof.use_dof = True; cam_d.dof.aperture_blades = 7
cam = new_obj("camera", cam_d, C["00_set"]); sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = RX, RY
def look(pos, target, lens):
    cam.location = Vector(pos); d = Vector(target) - Vector(pos); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam_d.lens = lens
def orbit(target, az, el, dist, lens):
    a, e = math.radians(az), math.radians(el); t = Vector(target)
    look(t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist, t, lens)
def set_sun(el, az, energy, col, ang=2.0):
    sun_d.energy = energy; sun_d.color = col; sun_d.angle = math.radians(ang); sun.rotation_euler = Euler((math.radians(90 - el), 0, math.radians(az)))
def show_coll(name, on):
    for o_ in C[name].all_objects: o_.hide_render = not on; o_.hide_viewport = not on
def set_lights(k):
    for o_ in LIGHTS:
        base = o_.get("base", None)
        if base is None: o_["base"] = o_.data.energy; base = o_.data.energy
        o_.data.energy = base * k

if MODE == "hook":
    show_coll("11_night", False); set_lid(E("HLID", "48"))
    set_sun(E("HSUNEL", "22"), E("HSUNAZ", "130"), E("HSUN", "6.0"), (1.0, 0.74, 0.48), 2.0)
    bg.inputs[0].default_value = (*srgb("f0d2a8"), 1); bg.inputs[1].default_value = E("HWORLD", "0.7")
    set_lights(E("HLIGHTS", "1.0"))
    tgt = Vector((E("HCTX", "0.2"), E("HCTY", "-0.2"), E("HCTZ", "-0.9")))
    orbit(tgt, E("HCAZ", "16"), E("HCEL", "63"), E("HCD", "15"), E("HLENS", "30"))
    cam_d.shift_y = E("HSHY", "0.0")
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (Vector((0, -0.5, -1.4)) - cam.location).length; cam_d.dof.aperture_fstop = E("HFSTOP", "0.35")
    # tweezers gripping the front edge of the lifted grass lid
    a = math.radians(E("HLID", "48")); edge = Vector((E("HTWX", "1.3"), OY - 2 * OY * math.cos(a) + 0.0, 2 * OY * math.sin(a) - 0.12))
    vdir = (edge - cam.location).normalized(); hd = Vector((E("HTWHX", "0.35"), E("HTWHY", "-0.3"), 1.0)).normalized()
    pose_tweez(edge, hd, vdir, 0.45, scale=E("TWSC", "1.45"))
    sc.view_settings.exposure = E("HEXPO", "0.35")
elif MODE == "night":
    show_coll("10_front", False); show_coll("30_tools", False); set_lid(E("NLID", "14"))
    set_sun(E("NSUNEL", "40"), E("NSUNAZ", "150"), E("NSUN", "0.25"), (0.55, 0.65, 1.0), 3.0)
    bg.inputs[0].default_value = (*srgb("1a2a4a"), 1); bg.inputs[1].default_value = E("NWORLD", "0.25")
    set_lights(E("NLIGHTS", "1.6"))
    tgt = Vector((E("NCTX", "0.0"), E("NCTY", "0.0"), E("NCTZ", "-1.0")))
    orbit(tgt, E("NCAZ", "12"), E("NCEL", "22"), E("NCD", "19.5"), E("NLENS", "36"))
    cam_d.shift_y = E("NSHY", "0.0")
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (Vector((0, -1.0, -1.8)) - cam.location).length; cam_d.dof.aperture_fstop = E("NFSTOP", "0.6")
    sc.view_settings.exposure = E("NEXPO", "0.5")
    d = bpy.data.lights.new("L_moon_fill", 'AREA'); d.size = 14; d.energy = E("NFILL", "4000"); d.color = (0.55, 0.68, 1.0)
    o = new_obj("L_moon_fill", d, C["00_set"]); o.location = cam.location + Vector((-6, 4, 6)); o.rotation_euler = (Vector((0, -2.5, -2.5)) - o.location).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False
    # warm light leaking out of the half-open lid
    d = bpy.data.lights.new("L_lid_leak", 'AREA'); d.size = 2 * OX - 0.5; d.size_y = 1.0; d.shape = 'RECTANGLE'; d.energy = E("LEAKW", "40"); d.color = (1.0, 0.7, 0.4)
    o = new_obj("L_lid_leak", d, C["08_lights"]); o.location = (0, 0.6, -0.5); o.rotation_euler = (math.radians(180), 0, 0); o.visible_camera = False
print("CAM", tuple(round(c, 2) for c in cam.location), cam_d.lens)

# ====================================================================== RENDER
r = sc.render; r.resolution_percentage = 100; r.engine = 'CYCLES'; cy = sc.cycles; cy.samples = SAMP; cy.device = 'CPU'; cy.seed = 3
cy.use_adaptive_sampling = True; cy.adaptive_threshold = E("ADTH", "0.02"); cy.adaptive_min_samples = 16
cy.max_bounces = 8; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 8; cy.transparent_max_bounces = 8; cy.volume_bounces = 1
cy.sample_clamp_indirect = 3.0; cy.sample_clamp_direct = 0.0; cy.blur_glossy = 0.5; cy.caustics_reflective = False; cy.caustics_refractive = False
cy.use_denoising = True
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
r.threads_mode = 'AUTO'; sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = "AgX - Medium High Contrast"
except Exception: pass
r.image_settings.file_format = 'PNG'
if os.environ.get("SAVEBLEND") == "1": bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "ug_%s.blend" % MODE))
if MODE in ("hook", "night") and not os.environ.get("NORENDER"):
    r.filepath = os.path.abspath(ARG or (MODE + ".png")); bpy.ops.render.render(write_still=True)
if MODE == "frames":
    exec(open(os.path.join(HERE, "ug_anim.py")).read())
print("DONE")
