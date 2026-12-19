# "DON'T LOOK AWAY" ep1 - Phase 1 preview stills (unofficial Maizen fan animation, wordless POV short).
# JJ's dark wooden living room on Christmas Eve, POV = the girl's eyes (1.6 m). R-G MC Rig v1.0 (MIT, Ra-gu) for JJ & Mikey.
# blender -b -P scene_ep1.py -- [--shots 1,2,..] [--samples N] [--res P] [--out DIR] [--check]
import bpy, bmesh, math, os, sys, time, random
from mathutils import Vector, Matrix, Euler, Quaternion

D = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(D, "rig_lib.py")).read())
END = 10
OUT = arg("--out", default=os.path.join(D, "out"))
SHOT_SEL = [int(x) for x in arg("--shots", default="1,2,3,4,5,6,7,8").split(",")]
SAMPLES = int(arg("--samples", default="24"))
RES = int(arg("--res", default="100"))
sc.frame_start = 1; sc.frame_end = END

# stills: set values directly, no keyframes
def key(ob, f, loc=None, rot=None, scale=None, hide=None):
    if loc is not None: ob.location = loc
    if rot is not None: ob.rotation_euler = rot
    if scale is not None: ob.scale = scale if hasattr(scale, "__len__") else (scale,)*3
    if hide is not None: ob.hide_render = hide; ob.hide_viewport = hide
def pkey(pb, f, rot=None, loc=None, scale=None):
    if rot is not None: pb.rotation_euler = rot
    if loc is not None: pb.location = loc
    if scale is not None: pb.scale = scale
def hide_tree(o, h):
    o.hide_render = h; o.hide_viewport = h
    for ch in o.children: hide_tree(ch, h)

# ---------------- emissive / light registry (for power cut etc.) ----------------
GLOWS = {}    # group -> [(socket, base)]
LIGHTS = {}   # group -> [(light, base)]
def emat(name, hexcol, strength, group, alpha=1.0):
    m = flat_mat(name, srgb(hexcol), emit=strength, alpha=alpha)
    b = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    GLOWS.setdefault(group, []).append((b, strength)); return m
def light(kind, loc, energy, col, group, r=0.2, shadow=True, rot=None):
    bpy.ops.object.light_add(type=kind, location=loc); L = bpy.context.object
    L.data.energy = energy; L.data.color = srgb(col); L.data.use_shadow = shadow
    if kind in ("POINT", "SPOT"): L.data.shadow_soft_size = r
    if rot is not None: L.rotation_euler = rot
    LIGHTS.setdefault(group, []).append((L, energy)); return L
def set_group(group, k):
    for s, b in GLOWS.get(group, []): s.default_value = b*k
    for L, e in LIGHTS.get(group, []): L.data.energy = e*k
def halo_mat(name, hexcol, strength, power=2.5, group=None):
    """soft camera-facing glow for a sphere: bright in the middle, fades to the rim, blended"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; n = nt.nodes; l = nt.links
    for x in list(n):
        if x.type != "OUTPUT_MATERIAL": n.remove(x)
    out = [x for x in n if x.type == "OUTPUT_MATERIAL"][0]
    lw = n.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
    inv = n.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0; l.new(lw.outputs["Facing"], inv.inputs[1])
    pw = n.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = power; l.new(inv.outputs[0], pw.inputs[0])
    em = n.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*srgb(hexcol), 1); em.inputs["Strength"].default_value = strength
    tr = n.new("ShaderNodeBsdfTransparent")
    mx = n.new("ShaderNodeMixShader"); l.new(pw.outputs[0], mx.inputs[0]); l.new(tr.outputs[0], mx.inputs[1]); l.new(em.outputs[0], mx.inputs[2])
    l.new(mx.outputs[0], out.inputs["Surface"])
    try: m.surface_render_method = "BLENDED"
    except Exception: m.blend_method = "BLEND"
    if group: GLOWS.setdefault(group, []).append((em.inputs["Strength"], strength))
    return m
def sphere(name, loc, r, mat, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg//2)
    o = bpy.context.object; o.name = name; o.data.materials.append(mat)
    bpy.ops.object.shade_smooth(); o.visible_shadow = False
    return o

# ---------------- world: night ----------------
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (*srgb("0b1328"), 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
WORLD_BG = w.node_tree.nodes["Background"].inputs["Strength"]

# ---------------- room (inside x -4..4, y -4..4, z 0..4) ----------------
RH = 4.0
floor = tbox("floor", (0, 0, -0.1), (8.6, 8.6, 0.2), "spruce_planks.png")
tbox("ceiling", (0, 0, RH + 0.1), (8.6, 8.6, 0.2), "dark_oak_planks.png")
for x in (-2.5, 0.0, 2.5): tbox("beam", (x, 0, RH - 0.15), (0.3, 8.0, 0.3), "spruce_log.png")
WX0, WX1, WZ0, WZ1 = -3.3, -1.9, 1.0, 2.4          # window hole in the back wall
def wall_y(y, t, holes=()):
    tbox("wall_b", ((-4.3 + WX0)/2, y, RH/2), (WX0 + 4.3, t, RH), "dark_oak_planks.png")
    tbox("wall_b", ((WX1 + 4.3)/2, y, RH/2), (4.3 - WX1, t, RH), "dark_oak_planks.png")
    tbox("wall_b", ((WX0 + WX1)/2, y, WZ0/2), (WX1 - WX0, t, WZ0), "dark_oak_planks.png")
    tbox("wall_b", ((WX0 + WX1)/2, y, (WZ1 + RH)/2), (WX1 - WX0, t, RH - WZ1), "dark_oak_planks.png")
wall_y(4.15, 0.3)
tbox("wall_f", (0, -4.15, RH/2), (8.6, 0.3, RH), "dark_oak_planks.png")
tbox("wall_l", (-4.15, 0, RH/2), (0.3, 8.6, RH), "dark_oak_planks.png")
tbox("wall_r", (4.15, 0, RH/2), (0.3, 8.6, RH), "dark_oak_planks.png")
for cx in (-3.85, 3.85):
    for cy in (-3.85, 3.85): tbox("pillar", (cx, cy, RH/2), (0.3, 0.3, RH), "spruce_log.png")
# skirting + window frame
for x0, x1 in ((-4, WX0), (WX1, 4)): tbox("skirt", ((x0 + x1)/2, 3.97, 0.08), (x1 - x0, 0.06, 0.16), "spruce_log.png")
FR = "spruce_log.png"
tbox("wframe", ((WX0 + WX1)/2, 4.0, WZ0 - 0.05), (WX1 - WX0 + 0.3, 0.36, 0.12), FR)
tbox("wframe", ((WX0 + WX1)/2, 4.0, WZ1 + 0.05), (WX1 - WX0 + 0.3, 0.36, 0.12), FR)
tbox("wframe", (WX0 - 0.06, 4.0, (WZ0 + WZ1)/2), (0.12, 0.36, WZ1 - WZ0), FR)
tbox("wframe", (WX1 + 0.06, 4.0, (WZ0 + WZ1)/2), (0.12, 0.36, WZ1 - WZ0), FR)
tbox("wframe", ((WX0 + WX1)/2, 4.05, (WZ0 + WZ1)/2), (0.06, 0.06, WZ1 - WZ0), FR)
tbox("wframe", ((WX0 + WX1)/2, 4.05, (WZ0 + WZ1)/2), (WX1 - WX0, 0.06, 0.06), FR)
box("wsill_snow", ((WX0 + WX1)/2, 4.25, WZ0 + 0.03), (WX1 - WX0, 0.12, 0.05), flat_mat("sillsnow", srgb("f4f8ff")))
# rug
box("rug_border", (0, 0.4, 0.012), (3.6, 2.8, 0.02), blockmat("white_wool.png_tile", os.path.join(T, "white_wool.png")))
tbox("rug", (0, 0.4, 0.02), (3.3, 2.5, 0.02), "red_wool.png")

# ---------------- outside: snowstorm ----------------
snow_m = flat_mat("snow_out", srgb("f2f6ff"), rough=0.8)
box("snow_ground", (0, 30, -0.05), (120, 50, 0.1), snow_m)
sky_m = emat("sky", "0e1a3a", 1.0, "sky")
box("sky", (0, 45, 10), (160, 0.2, 60), sky_m)
rr = random.Random(3)
for i in range(18):
    x = rr.uniform(-14, 10); y = rr.uniform(9, 26); h = rr.choice([3, 4, 5])
    for k in range(h):
        s = max(1, (h - k))*0.5
        box("out_spruce", (x, y, 0.6 + k*0.8), (s*1.6, s*1.6, 0.8), flat_mat("sprucedark", srgb("1e3a2a")))
        box("out_spruce_snow", (x, y, 1.02 + k*0.8), (s*1.5, s*1.5, 0.06), snow_m)
box("far_house", (-6.5, 22, 1.5), (4, 3, 3), flat_mat("farhouse", srgb("2a1f18")))
box("far_win", (-6.5, 20.48, 1.6), (0.8, 0.05, 0.7), emat("farwin", "ffb050", 4.0, "outside"))
flake_me = bpy.data.meshes.new("flake"); bm_ = bmesh.new(); bmesh.ops.create_cube(bm_, size=1.0); bm_.to_mesh(flake_me); bm_.free()
flake_me.materials.append(flat_mat("flake", srgb("ffffff"), emit=1.2))
for i in range(1400):
    p = (rr.uniform(-7, 2.5), rr.uniform(4.5, 14), rr.uniform(0, 5.5))
    o = bpy.data.objects.new("flake", flake_me); sc.collection.objects.link(o)
    s = rr.uniform(0.025, 0.05); o.scale = (s, s, s*rr.uniform(3, 6)); o.location = p
    o.rotation_euler = (R(rr.uniform(-10, 10)), R(rr.uniform(25, 40)), 0); o.visible_shadow = False

# ---------------- fireplace (back wall centre) ----------------
FPY = 3.7
COB = "cobblestone.png"
tbox("fp_jamb", (-0.9, FPY, 0.75), (0.6, 0.6, 1.5), COB)
tbox("fp_jamb", (0.9, FPY, 0.75), (0.6, 0.6, 1.5), COB)
tbox("fp_lintel", (0, FPY, 1.85), (2.4, 0.6, 0.7), COB)
tbox("fp_hearth", (0, 3.35, 0.06), (2.6, 1.3, 0.12), "stone_bricks.png")
tbox("fp_breast", (0, 3.8, 3.1), (1.8, 0.4, 1.8), COB)
box("fp_back", (0, 3.98, 0.8), (1.2, 0.04, 1.4), flat_mat("soot", srgb("0d0b0a")))
for x in (-0.58, 0.58): box("fp_side", (x, 3.7, 0.8), (0.04, 0.6, 1.4), flat_mat("soot", srgb("0d0b0a")))
tbox("mantle", (0, 3.55, 2.27), (2.8, 0.55, 0.14), "dark_oak_planks.png")
for x in (-0.25, 0.25): block(x - 0.15, 3.55 - 0.3, 0.12, "spruce_log_top.png", "spruce_log.png", name="fp_log", size=0.3)
block(-0.2, 3.62, 0.38, "spruce_log_top.png", "spruce_log.png", name="fp_log", size=0.26)
FIRE_M = {c: emat("fire" + c, c, 6.0, "fire") for c in ("ff7a1a", "ffb02e", "ffe070")}
rr2 = random.Random(5)
FIRE = []
for i in range(14):
    c = rr2.choice(list(FIRE_M)); h = rr2.uniform(0.12, 0.42); x = rr2.uniform(-0.38, 0.38)
    FIRE.append(box("flame", (x, rr2.uniform(3.5, 3.85), 0.42 + h/2), (0.1, 0.1, h), FIRE_M[c]))
fire_tex_m, _t = tex_mat("firetex", os.path.join(T, "fire_tile.png"), alpha=True, emit=4.0)
GLOWS.setdefault("fire", []).append((fire_tex_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"], 4.0))
for x in (-0.2, 0.2):
    bpy.ops.mesh.primitive_plane_add(size=0.5, location=(x, 3.6, 0.65)); fp = bpy.context.object; fp.rotation_euler = (R(90), 0, 0)
    fp.data.materials.append(fire_tex_m); fp.visible_shadow = False
def punch(key, contrast, bright, bump=0.35):
    """stronger texture contrast + pixel relief on a tiled block material"""
    m = mats.get(key)
    if m is None: return
    nt = m.node_tree; t = [x for x in nt.nodes if x.type == "TEX_IMAGE"][0]; b = nt.nodes["Principled BSDF"]
    bc = nt.nodes.new("ShaderNodeBrightContrast"); bc.inputs["Bright"].default_value = bright; bc.inputs["Contrast"].default_value = contrast
    nt.links.new(t.outputs["Color"], bc.inputs["Color"]); nt.links.new(bc.outputs["Color"], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.02
    nt.links.new(t.outputs["Color"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.75
punch("cobblestone.png_tile", 0.45, -0.08, 0.45); punch("stone_bricks.png_tile", 0.35, -0.06, 0.3)
light("POINT", (0, 3.62, 0.62), 150, "ff7a20", "fire", r=0.35)
light("POINT", (0, 2.9, 0.45), 55, "ff8a30", "fire", r=0.6, shadow=False)
# stockings + wreath + mantle lanterns/candles
stk_r = flat_mat("stk_r", srgb("c81e2e")); stk_w = flat_mat("stk_w", srgb("f2f2f2")); stk_g = flat_mat("stk_g", srgb("2e8a44"))
for x, m_ in ((-0.75, stk_r), (0.0, stk_g), (0.75, stk_r)):
    box("stocking", (x, 3.36, 1.82), (0.2, 0.08, 0.42), m_); box("stocking_toe", (x + 0.07, 3.36, 1.63), (0.32, 0.08, 0.14), m_)
    box("stocking_top", (x, 3.355, 2.06), (0.24, 0.09, 0.1), stk_w)
WR = flat_mat("wreath", srgb("2c6e34"))
for i in range(16):
    a = 2*math.pi*i/16
    box("wreath", (0.42*math.cos(a), 3.58, 3.05 + 0.42*math.sin(a)), (0.2, 0.12, 0.2), WR)
box("wreath_bow", (0, 3.55, 2.66), (0.22, 0.1, 0.14), stk_r)
BULB_C = ["ff3b3b", "3bff6a", "ffd23b", "3b9bff", "ff6ad5"]
LANT_M = emat("lantern_core", "ffb84a", 5.0, "lantern")
lantern_frame = flat_mat("lantern_fr", srgb("2b2b31"))
def lantern(name, loc, group="lantern", s=1.0):
    g = empty(name, loc)
    box(name + "_core", (0, 0, 0.14*s), (0.16*s, 0.16*s, 0.2*s), LANT_M, g)
    for zc in (0.02*s, 0.26*s): box(name + "_cap", (0, 0, zc), (0.24*s, 0.24*s, 0.05*s), lantern_frame, g)
    box(name + "_hook", (0, 0, 0.31*s), (0.05*s, 0.05*s, 0.06*s), lantern_frame, g)
    for c in g.children: c.visible_shadow = False
    L = light("POINT", (loc[0], loc[1], loc[2] + 0.18*s), 45, "ffb060", group, r=0.1)
    return g, L
lantern("lant_mantle", (-1.1, 3.5, 2.34)); lantern("lant_mantle2", (1.1, 3.5, 2.34))

# ---------------- Christmas tree (back right corner, half-size blocks) ----------------
TRX, TRY, BS = 2.55, 2.55, 0.5
TREE_L = [2, 2, 1, 1, 1, 0]
TREE = []
for z in range(1): TREE.append(block(TRX - BS/2, TRY - BS/2, z*BS, "spruce_log_top.png", "spruce_log.png", name="tree_log", size=BS))
for k, rad in enumerate(TREE_L):
    for a in range(-rad, rad + 1):
        for b in range(-rad, rad + 1):
            if abs(a) + abs(b) > rad + (1 if rad >= 2 else 0): continue
            TREE.append(block(TRX - BS/2 + a*BS, TRY - BS/2 + b*BS, BS*(1 + k), "spruce_leaves_soft.png", "spruce_leaves_soft.png", name="tree_leaf", alpha=False, size=BS))
STAR = empty("star", (TRX, TRY, BS*(1 + len(TREE_L)) + 0.22))
star_m = emat("star", "ffd84a", 8.0, "tree")
for ang in (0, 45):
    s_ = box("star_arm", (0, 0, 0), (0.42, 0.08, 0.08), star_m, STAR); s_.rotation_euler = (0, R(ang), 0)
    s_ = box("star_arm", (0, 0, 0), (0.08, 0.08, 0.42), star_m, STAR); s_.rotation_euler = (0, R(ang), 0)
BULB_M = {c: emat("bulb" + c, c, 4.5, "tree") for c in BULB_C}
TREE_BULBS = []
rr3 = random.Random(11)
for k, rad in enumerate(TREE_L):
    if rad == 0: continue
    n = 6*rad
    for i in range(n):
        a = 2*math.pi*i/n + rr3.uniform(-0.15, 0.15); r_ = (rad + 0.55)*BS
        TREE_BULBS.append(box("tree_bulb", (TRX + r_*math.cos(a)*0.95, TRY + r_*math.sin(a)*0.95, BS*(1 + k) + rr3.uniform(0.1, 0.4)), (0.07, 0.07, 0.07), BULB_M[BULB_C[(i + k) % 5]]))
for o in TREE_BULBS: o.visible_shadow = False
light("POINT", (TRX - 1.0, TRY - 1.0, 1.4), 70, "ffd6a0", "tree", r=0.8, shadow=False)
light("POINT", (TRX - 0.6, TRY - 0.9, 2.4), 25, "ff6ad5", "tree", r=0.5, shadow=False)
light("POINT", (TRX - 0.9, TRY - 0.5, 0.8), 25, "3b9bff", "tree", r=0.5, shadow=False)
# presents under the tree (wrapped, reuses the jj-mikey-hd wrap textures)
RIB_M = {c: flat_mat("rib" + c, srgb(c), rough=0.5) for c in ("ffd23b", "ffffff", "d62839", "2e9e4f")}
def wrap_mat(name):
    k = "wrapm_" + name
    if k not in mats:
        m, t = tex_mat(k, os.path.join(A, name))
        nt = m.node_tree; tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (2.2, 2.2, 2.2)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        mats[k] = m
    return mats[k]
def gift(name, loc, size, paper, rib, yaw=0.0):
    g = empty(name, loc); g.rotation_euler = (0, 0, R(yaw)); sx, sy, sz = size
    box(name + "_box", (0, 0, sz/2), (sx, sy, sz), wrap_mat(paper), g)
    rm = RIB_M[rib]; w_ = 0.09*max(sx, sy)
    box(name + "_ribx", (0, 0, sz/2), (sx + 0.012, w_, sz + 0.012), rm, g)
    box(name + "_riby", (0, 0, sz/2), (w_, sy + 0.012, sz + 0.012), rm, g)
    box(name + "_knot", (0, 0, sz + 0.03), (w_*1.6, w_*1.6, w_), rm, g)
    return g
for i, (dx, dy, dz, sz, pp, rb, yw) in enumerate([
        (-1.1, -0.9, 0, (0.5, 0.5, 0.4), "wrap_red.png", "ffd23b", 12), (-0.4, -1.25, 0, (0.4, 0.34, 0.34), "wrap_blue.png", "ffffff", 30),
        (0.35, -1.2, 0, (0.55, 0.45, 0.32), "wrap_gold.png", "d62839", -8), (-1.2, -0.25, 0, (0.38, 0.38, 0.46), "wrap_green.png", "ffffff", 40),
        (-1.1, -0.9, 0.4, (0.3, 0.3, 0.26), "wrap_green.png", "d62839", -20), (0.9, -0.9, 0, (0.36, 0.4, 0.3), "wrap_red.png", "2e9e4f", 10)]):
    gift("present%d" % i, (TRX + dx, TRY + dy, dz), sz, pp, rb, yw)

# ---------------- couch, coffee table, bookshelf ----------------
WOOL_R = "red_wool.png"
tbox("couch_seat", (-3.5, 1.0, 0.25), (0.9, 2.4, 0.5), WOOL_R)
tbox("couch_back", (-3.88, 1.0, 0.75), (0.24, 2.4, 0.6), WOOL_R)
for y in (-0.3, 2.3): tbox("couch_arm", (-3.5, y, 0.4), (0.9, 0.22, 0.8), WOOL_R)
box("couch_pillow", (-3.6, 0.3, 0.62), (0.18, 0.42, 0.36), flat_mat("pillow_w", srgb("eeeae0")))
box("couch_pillow", (-3.6, 1.7, 0.62), (0.18, 0.42, 0.36), flat_mat("pillow_g", srgb("2e8a44")))
CT = (-2.2, 1.0)
tbox("ctable_top", (CT[0], CT[1], 0.46), (0.9, 1.4, 0.1), "spruce_planks.png")
for dx in (-0.36, 0.36):
    for dy in (-0.6, 0.6): tbox("ctable_leg", (CT[0] + dx, CT[1] + dy, 0.2), (0.1, 0.1, 0.4), "spruce_log.png")
box("plate", (CT[0] + 0.1, CT[1] - 0.25, 0.52), (0.36, 0.36, 0.02), flat_mat("plate", srgb("f0f0f0")))
for i, (dx, dy) in enumerate(((0.0, 0.0), (0.09, 0.08), (-0.08, 0.07))):
    c_ = block(0, 0, 0, "cookie.png", "cookie.png", name="plate_cookie", size=0.14, center=True, alpha=True)
    c_.scale = (1, 1, 0.22); c_.location = (CT[0] + 0.1 + dx, CT[1] - 0.25 + dy, 0.545 + 0.012*i)
box("mug", (CT[0] - 0.15, CT[1] + 0.35, 0.58), (0.12, 0.12, 0.14), flat_mat("mug", srgb("b02030")))
lantern("lant_table", (CT[0] - 0.1, CT[1] + 0.05, 0.51), s=0.9)
for z in range(2):
    for y in (-1.6, -0.6): block(3.5, y, z, "oak_planks.png", "bookshelf.png", name="bookshelf")

# ---------------- the black gift ----------------
PUR = "b347ff"
blk_m = flat_mat("giftblack", srgb("050407"), rough=0.42)
blk_m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.5
rib_m = emat("purple_rib", "8f2bff", 5.0, "gift")
tag_m = flat_mat("tag", srgb("efe4cc")); sym_m = emat("tag_sym", "9b30ff", 2.0, "gift"); sym_in = flat_mat("tag_sym_in", srgb("2a1040"))
str_m = flat_mat("string", srgb("c9b9a0"))
GS = 0.6; GH = 0.56      # body width / body height; the lid adds ~0.09 -> about 0.6 x 0.6 x 0.65 m
GIFT = empty("blackgift", (0, 0.6, 0))
BODY = empty("gift_body", (0, 0, 0), GIFT)
WT = 0.04
box("gb_bottom", (0, 0, WT/2), (GS, GS, WT), blk_m, BODY)
for sg in (-1, 1):
    box("gb_wall", (0, sg*(GS - WT)/2, GH/2), (GS, WT, GH), blk_m, BODY)
    box("gb_wall", (sg*(GS - WT)/2, 0, GH/2), (WT, GS - 2*WT, GH), blk_m, BODY)
    box("gb_rib", (0, sg*(GS/2 + 0.004), GH/2), (0.07, 0.008, GH), rib_m, BODY)
    box("gb_rib", (sg*(GS/2 + 0.004), 0, GH/2), (0.008, 0.07, GH), rib_m, BODY)
box("gb_rib", (0, 0, -0.003), (0.07, GS, 0.006), rib_m, BODY); box("gb_rib", (0, 0, -0.003), (GS, 0.07, 0.006), rib_m, BODY)
INNER = box("gb_inside", (0, 0, GH - 0.2), (GS - 2*WT - 0.004, GS - 2*WT - 0.004, 0.02), emat("gift_inside", "b45cff", 5.0, "gift"), BODY)
LID = empty("gift_lid", (0, 0, GH), GIFT)
box("gl_box", (0, 0, 0.02), (GS + 0.05, GS + 0.05, 0.14), blk_m, LID)
box("gl_ribx", (0, 0, 0.02), (GS + 0.062, 0.075, 0.144), rib_m, LID)
box("gl_riby", (0, 0, 0.02), (0.075, GS + 0.062, 0.144), rib_m, LID)
for sg in (-1, 1):
    lp = box("gl_bow", (0, 0, 0), (0.19, 0.07, 0.11), rib_m, LID); lp.location = (sg*0.095, 0, 0.13); lp.rotation_euler = (0, R(-sg*22), 0)
box("gl_knot", (0, 0, 0.115), (0.08, 0.08, 0.07), rib_m, LID)
# hanging tag on the front (-Y) side: string from the knot, card with a purple square symbol
st_ = box("tag_string", (0, 0, 0), (0.012, 0.012, 0.2), str_m, LID); st_.location = (0.05, -0.23, 0.05); st_.rotation_euler = (R(-40), 0, R(10))
TAG_STR = st_
TAG = empty("tag", (0.09, -GS/2 - 0.045, -0.11), LID); TAG.rotation_euler = (R(8), 0, R(-12))
TAG_REST = (TAG.location.copy(), TAG.rotation_euler.copy())
box("tag_card", (0, 0, 0), (0.2, 0.012, 0.13), tag_m, TAG)
box("tag_sym", (0, -0.008, 0), (0.075, 0.006, 0.075), sym_m, TAG)
box("tag_sym_in", (0, -0.011, 0), (0.035, 0.004, 0.035), sym_in, TAG)
box("tag_hole", (-0.075, -0.008, 0.035), (0.02, 0.004, 0.02), str_m, TAG)
GIFT_HALO = empty("gift_halo_none", (0, 0, 0), GIFT)
GIFT_L = light("POINT", (0, 0, 0), 45, "9a3cff", "gift", r=0.2)
GIFT_L.parent = GIFT; GIFT_L.location = (0, 0, 0.9)
GIFT_L2 = light("POINT", (0, 0, 0), 22, "9a3cff", "gift", r=0.3, shadow=False)
GIFT_L2.parent = GIFT; GIFT_L2.location = (0, -0.55, 0.12)
for _L in (GIFT_L, GIFT_L2):
    try: _L.data.use_custom_distance = True; _L.data.cutoff_distance = 1.7
    except Exception as ex: print("cutoff n/a", ex)
for o in GIFT.children_recursive:
    if o.type == "MESH" and o.name.startswith(("gb_", "gl_")): o.visible_shadow = True
# purple puff / burst particles (static), toggled per shot
puff_m = emat("puff", "a64dff", 4.0, "gift")
PUFF = empty("puff", (0, 0, 0))
rr4 = random.Random(21)
for i in range(16):
    a = rr4.uniform(0, 2*math.pi); d = rr4.uniform(0.36, 0.6); s = rr4.uniform(0.015, 0.032)
    o = box("puff_p", (0, 0, 0), (s, s, s), puff_m, PUFF); o.location = (d*math.cos(a), d*math.sin(a), rr4.uniform(0.02, 0.35)); o.rotation_euler = (a, a*0.5, 0)
    o.visible_shadow = False
BURST = empty("burst", (0, 0, 0))
for i in range(40):
    a = rr4.uniform(0, 2*math.pi); el = rr4.uniform(R(10), R(80)); d = rr4.uniform(0.3, 1.1); s = rr4.uniform(0.03, 0.08)
    o = box("burst_p", (0, 0, 0), (s, s, s), puff_m, BURST)
    o.location = (d*math.cos(a)*math.cos(el), d*math.sin(a)*math.cos(el), d*math.sin(el)); o.visible_shadow = False
ray_m = halo_mat("ray", "c98cff", 3.0, 1.2, "gift")
for i in range(9):
    a = 2*math.pi*i/9
    r_ = box("burst_ray", (0, 0, 0), (0.05, 0.05, 1.6), ray_m, BURST); r_.location = (0.35*math.cos(a), 0.35*math.sin(a), 0.8)
    r_.rotation_euler = (R(-28)*math.sin(a), R(28)*math.cos(a), 0)

# cookie for Mikey + a falling copy
def cookie(name):
    c_ = block(0, 0, 0, "cookie.png", "cookie.png", name=name, size=0.2, center=True, alpha=True); c_.scale = (1, 0.25, 1); return c_
COOKIE = cookie("cookie_held"); COOKIE_F = cookie("cookie_fall")
# idea bulb (pixel light bulb above JJ)
BULB = empty("idea_bulb", (0, 0, -20))
bulb_y = emat("idea_y", "ffe14a", 6.0, "fx")
for (x, z, s) in ((0, 0.08, 0.16), (0, 0.17, 0.12), (0, -0.02, 0.1)): box("bulb_g", (x, 0, z), (s, s, s), bulb_y, BULB)
box("bulb_base", (0, 0, -0.1), (0.08, 0.08, 0.07), flat_mat("bulbbase", srgb("9a9aa2")), BULB)
for a in range(0, 360, 45):
    rb = box("bulb_ray", (0, 0, 0), (0.025, 0.025, 0.08), bulb_y, BULB); rb.location = (0.24*math.sin(R(a)), 0, 0.08 + 0.24*math.cos(R(a))); rb.rotation_euler = (0, R(a), 0)
for o in BULB.children: o.visible_shadow = False

# snow globe (tiny JJ house inside)
GLOBE = empty("globe", (0, 0, -20))
tbox("globe_base", (0, 0, 0.035), (0.2, 0.2, 0.07), "dark_oak_planks.png", GLOBE)
box("globe_snowbase", (0, 0, 0.078), (0.17, 0.17, 0.016), flat_mat("gsnow", srgb("aeb6c6")), GLOBE)
box("globe_house", (0, 0, 0.115), (0.07, 0.06, 0.06), blockmat("spruce_planks.png_tile", os.path.join(T, "spruce_planks.png")), GLOBE)
box("globe_roof", (0, 0, 0.153), (0.085, 0.075, 0.022), flat_mat("groof", srgb("c9d2e2")), GLOBE)
box("globe_win", (0, -0.031, 0.115), (0.022, 0.004, 0.022), emat("gwin", "ffbe55", 2.5, "globe"), GLOBE)
box("globe_tree", (0.05, 0.03, 0.12), (0.03, 0.03, 0.07), flat_mat("gtree", srgb("2e7a3e")), GLOBE)
glass = bpy.data.materials.new("glass"); glass.use_nodes = True
gb = glass.node_tree.nodes["Principled BSDF"]; gb.inputs["Base Color"].default_value = (0.9, 0.95, 1, 1); gb.inputs["Roughness"].default_value = 0.05
gb.inputs["Alpha"].default_value = 0.12; gb.inputs["Specular IOR Level"].default_value = 0.6
try: glass.surface_render_method = "BLENDED"
except Exception: pass
GS_ = sphere("globe_glass", (0, 0, 0.14), 0.1, glass, 32); GS_.parent = GLOBE; GS_.location = (0, 0, 0.14)
gfl = flat_mat("gflake", srgb("e8eeff"), emit=0.15)
rr5 = random.Random(8)
for i in range(30):
    a = rr5.uniform(0, 6.28); d = rr5.uniform(0, 0.08); o = box("globe_flake", (0, 0, 0), (0.008, 0.008, 0.008), gfl, GLOBE)
    o.location = (d*math.cos(a), d*math.sin(a), rr5.uniform(0.1, 0.22)); o.visible_shadow = False
GLOBE_L = light("POINT", (0, 0, 0), 1.5, "ffc070", "globe", r=0.05, shadow=False); GLOBE_L.parent = GLOBE; GLOBE_L.location = (0, -0.3, 0.2)

# ---------------- moonlight + ambience ----------------
MOON_DIR = Vector((0.32, -1.0, -0.62)).normalized()
MOON = light("SUN", (0, 0, 10), 2.0, "a9c2ff", "moon", rot=MOON_DIR.to_track_quat("-Z", "Y").to_euler())
MOON.data.angle = R(2)
_spill = light("POINT", ((WX0 + WX1)/2, 3.2, 1.8), 40, "8fb0ff", "moon", r=0.8, shadow=False)        # cold spill from the window
_f1 = light("POINT", (0.0, -2.5, 3.2), 35, "ffc890", "room", r=1.5, shadow=False)                  # very soft warm fill
_f2 = light("POINT", (-2.0, 0.5, 2.6), 25, "9fb4ff", "room", r=1.5, shadow=False)                  # cool fill (silhouettes)
for _L in (MOON, _spill, _f1, _f2):
    try: _L.data.volume_factor = 0.0          # fills light surfaces only, so they don't grey out the air
    except Exception as ex: print("volume_factor n/a", ex)
# soft visible moonbeams: a spot outside the window shining in along the moon direction; the window frame cuts it into shafts
WC = Vector(((WX0 + WX1)/2, 4.15, (WZ0 + WZ1)/2))
BEAM = light("SPOT", tuple(WC - MOON_DIR*3.4), 1100, "a8c0ff", "beam", r=0.08, rot=MOON_DIR.to_track_quat("-Z", "Y").to_euler())
BEAM.data.spot_size = R(36); BEAM.data.spot_blend = 0.35
try: BEAM.data.volume_factor = 10.0
except Exception as ex: print("volume_factor n/a", ex)
SCARE_L = light("POINT", (0, 0, -20), 0, "ffb060", "scare", r=0.2)                            # her lantern in the jump scare
FLASH_L = light("POINT", (0, 0, -20), 0, "b050ff", "flash", r=0.3)

# soft volumetric haze in the room: light shafts from the window, glow around the gift and the fire
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, RH/2)); VOL = bpy.context.object; VOL.name = "room_haze"; VOL.scale = (7.9, 7.9, RH - 0.02)
vm = bpy.data.materials.new("haze"); vm.use_nodes = True; vnt = vm.node_tree
for x in list(vnt.nodes):
    if x.type != "OUTPUT_MATERIAL": vnt.nodes.remove(x)
pv_ = vnt.nodes.new("ShaderNodeVolumePrincipled"); pv_.inputs["Density"].default_value = 0.016; pv_.inputs["Anisotropy"].default_value = 0.35
pv_.inputs["Color"].default_value = (1, 1, 1, 1)
vnt.links.new(pv_.outputs[0], [x for x in vnt.nodes if x.type == "OUTPUT_MATERIAL"][0].inputs["Volume"])
VOL.data.materials.append(vm); VOL.visible_shadow = False
HAZE = pv_.inputs["Density"]
# per-shot soft key light (motivated by fire / lantern) so faces read clearly
bpy.ops.object.light_add(type="AREA"); KEY = bpy.context.object; KEY.data.shape = "DISK"; KEY.data.size = 1.6
KEY.data.color = srgb("ffc994"); KEY.data.energy = 0
try: KEY.data.volume_factor = 0.0
except Exception: pass
def set_key(target, frm=None, energy=0, col="ffc994", size=1.6):
    if target is None: KEY.data.energy = 0; KEY.location = (0, 0, -30); return
    KEY.location = frm; KEY.data.energy = energy; KEY.data.color = srgb(col); KEY.data.size = size
    KEY.rotation_mode = "QUATERNION"; KEY.rotation_quaternion = (Vector(target) - Vector(frm)).to_track_quat("-Z", "Y")
def brows(c, rdz=0.0, rrot=None, ldz=0.0, lrot=None):
    """asymmetric brow tweak on top of face(): R/L = character's right/left"""
    if MOCK: return
    for sd, dz, rot in (("R", rdz, rrot), ("L", ldz, lrot)):
        b = c.brow[sd]; b.location.z += dz
        if rot is not None: b.rotation_euler.y = R(rot)
def head_pt(c, z=1.72):
    t = c.root.location; return (t[0], t[1], t[2] + z)

# ---------------- characters ----------------
JJ = Char("JJ", os.path.join(A, "jj_skin_noeyes.png"), iris=srgb("2f9fe0"), sclera=srgb("f4f4ff"), eye_h=2.0, eye_dy=0.5, brow="3b2119", pup=(0.8, 0.62), lipb=(0.55, 0.6), mouth=srgb("6b3a2e"))
MK = Char("Mikey", os.path.join(A, "mikey_skin_noface.png"), iris=srgb("101010"), sclera=srgb("ffffff"), eye_h=1.0, eye_dy=0.0, mouth=srgb("3a0d08"), brow="1f5a12", pup=(0.75, 0.75), lipb=(0.9, 1.0))
CHARS = (JJ, MK)
EXPR.update({
    "huh":    ((1.18, 1.08), 0.85, (-0.25, 0), 0.0, (0.9, 1.0, 0.22), (0.05, -10), 0),
    "idea":   ((1.12, 1.05), 1.0, (0.0, 0), 0.08, (0.9, 2.2, 0.0), (0.05, -6), 0),
    "curious": ((1.05, 1.0), 1.0, (0.1, 0), 0.05, (0.7, 1.3, 0.05), (0.03, -6), 0),
    "scared": ((1.3, 1.15), 0.55, (-0.5, 0), 0.0, (1.6, 1.2, 0.28), (0.04, -16), 0),
})
def bone_attach(c, bone, ob, off=(0, 0, 0)):
    if MOCK:
        ob.parent = c.root; ob.matrix_parent_inverse = Matrix.Identity(4); ob.location = (0.31 + off[0], off[1], 0.75 + off[2]); return
    bpy.context.view_layer.update()
    pt = c.arm.matrix_world @ c.P[bone].tail
    pv = bpy.data.objects.new(ob.name + "_pv", None); sc.collection.objects.link(pv)
    pv.parent = c.arm; pv.parent_type = "BONE"; pv.parent_bone = bone
    bpy.context.view_layer.update(); pv.matrix_world = Matrix.Translation(pt + Vector(off))
    ob.parent = pv; ob.matrix_parent_inverse = Matrix.Identity(4); ob.location = (0, 0, 0)
bone_attach(MK, "L_Arm_Bottom", COOKIE, (0, -0.08, 0.02))
# head-bone markers (built in rest pose, follow the head): eye centres of JJ, used to measure hand-vs-eye in code
EYE_MK = {}
if not MOCK:
    _mkm = flat_mat("mk", (1, 0, 1))
    for _s, _x in (("R", -0.115), ("L", 0.115)):
        _o = JJ._headbox(f"JJ_eye{_s}_mk", (_x, -0.25, 1.678 - 0.061*JJ.eye_dy), (0.001, 0.001, 0.001), _mkm); _o.hide_render = True; EYE_MK[_s] = _o
    try:
        _lw = JJ.arm.matrix_world @ JJ.P["Lip"].head; print("LIP_BONE_REST", tuple(round(v, 3) for v in _lw))
    except Exception as ex: print("lip n/a", ex)
# JJ's big open happy smile (D-shaped: teeth row, dark mouth, tongue, corners curling up), drawn on the face like the brows
SMILE = []
if not MOCK:
    _md = flat_mat("smile_dark", srgb("3a1410")); _mt = flat_mat("smile_teeth", srgb("f6f3ea")); _mg = flat_mat("smile_tongue", srgb("e0566a"))
    for _n, _c, _sz, _m in (("teeth", (0, -0.2626, 1.553), (0.19, 0.004, 0.022), _mt),
                            ("mid", (0, -0.2624, 1.528), (0.19, 0.004, 0.030), _md),
                            ("low", (0, -0.2624, 1.502), (0.13, 0.004, 0.024), _md),
                            ("tongue", (0, -0.2630, 1.504), (0.075, 0.004, 0.017), _mg),
                            ("cornR", (-0.104, -0.2626, 1.566), (0.026, 0.004, 0.014), _md),
                            ("cornL", (0.104, -0.2626, 1.566), (0.026, 0.004, 0.014), _md)):
        _o = JJ._headbox("JJ_smile_" + _n, _c, _sz, _m); _o.hide_render = True; _o.hide_viewport = True; SMILE.append(_o)
def show_smile(on):
    for o in SMILE: o.hide_render = not on; o.hide_viewport = not on
    if on and not MOCK: JJ.P["Lip"].scale = (0.15, 1, 0.15)      # hide the rig mouth behind the drawn smile

# ---------------- arm solver: measure the hand against a target in code (grid search over shoulder/elbow angles) ----------------
def _set_arm(c, side, a0, a1, e):
    c.P[side + "_Arm"].rotation_euler = (R(-a0), 0, R(a1 if side == "R" else -a1))
    c.P[side + "_Arm_Bottom"].rotation_euler = (R(-max(0.2, e)), 0, 0)
def _arm_pts(c, side):
    bpy.context.view_layer.update(); W = c.arm.matrix_world
    sh = W @ c.P[side + "_Arm"].head; el = W @ c.P[side + "_Arm_Bottom"].head; hd = W @ c.P[side + "_Arm_Bottom"].tail
    return sh, el, hd
def head_frame(c):
    bpy.context.view_layer.update()
    M = c.arm.matrix_world @ c.P["head"].matrix; R3 = M.to_3x3().normalized()
    up = R3.col[1].normalized(); ax, sg = c.fwd_axis; fwd = (R3.col[ax]*sg).normalized(); side = up.cross(fwd).normalized()   # side = character's left
    return M.translation + up*0.244, up, fwd, side
def _arm_penalty(c, side, hf):
    hc, up, fwd, sd = hf; sh, el, hd = _arm_pts(c, side); pen = 0.0
    for p in [sh.lerp(el, 0.5), el, el.lerp(hd, 0.33), el.lerp(hd, 0.66), hd]:
        d = p - hc; x, y, z = d.dot(sd), d.dot(fwd), d.dot(up)
        if abs(x) < 0.355 and abs(y) < 0.355 and abs(z) < 0.355: pen += 1.0            # arm inside the head
        if y > 0.15 and abs(x) < 0.37 and -0.33 < z < 0.33: pen += 1.0                  # arm in front of the face
    return pen, sh, el, hd
def solve_arm(c, side, score, e_rng=(0, 151), a0_rng=(-30, 200), a1_rng=(-90, 91)):
    hf = head_frame(c); best = None
    def ev(a0, a1, e):
        _set_arm(c, side, a0, a1, e); pen, sh, el, hd = _arm_penalty(c, side, hf)
        return score(sh, el, hd) + pen
    for a0 in range(a0_rng[0], a0_rng[1], 15):
        for a1 in range(a1_rng[0], a1_rng[1], 15):
            for e in range(e_rng[0], e_rng[1], 15):
                v = ev(a0, a1, e)
                if best is None or v < best[0]: best = (v, a0, a1, e)
    for st in (5, 2):
        b0 = best
        for da in (-2, -1, 0, 1, 2):
            for db in (-2, -1, 0, 1, 2):
                for de in (-2, -1, 0, 1, 2):
                    e = min(max(b0[3] + de*st, e_rng[0]), e_rng[1] - 1)
                    v = ev(b0[1] + da*st, b0[2] + db*st, e)
                    if v < best[0]: best = (v, b0[1] + da*st, b0[2] + db*st, e)
    _set_arm(c, side, best[1], best[2], best[3]); bpy.context.view_layer.update()
    print(f"SOLVE {c.name} {side}: a0={best[1]} a1={best[2]} elb={best[3]} score={best[0]:.4f}", flush=True)
    return best

# ---------------- camera + POV arms ----------------
cd = bpy.data.cameras.new("pov"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36; cd.clip_start = 0.03; cd.clip_end = 300
CAM = bpy.data.objects.new("pov", cd); sc.collection.objects.link(CAM); sc.camera = CAM
sleeve_m = flat_mat("sleeve", srgb("1d1d23"), rough=0.45); sleeve_m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.5; cuff_m = flat_mat("cuff", srgb("8a2be2")); patch_m = flat_mat("patch", srgb("9b3cf0"))
patch_in = flat_mat("patch_in", srgb("2a1040")); skin_m = flat_mat("hand", srgb("dcb48a"), rough=0.8)
_sb = skin_m.node_tree.nodes["Principled BSDF"]; _sb.inputs["Emission Color"].default_value = (*srgb("dcb48a"), 1); _sb.inputs["Emission Strength"].default_value = 0.07
_sb = sleeve_m.node_tree.nodes["Principled BSDF"]; _sb.inputs["Emission Color"].default_value = (*srgb("2a2a34"), 1); _sb.inputs["Emission Strength"].default_value = 0.04
def pov_arm(name):
    g = empty(name, (0, 0, 0)); g.parent = CAM
    L = 0.75; W = 0.11          # arm drawn in camera space: its local -Z runs from the shoulder to the hand
    box(name + "_sleeve", (0, 0, -L/2), (W, W, L), sleeve_m, g)
    box(name + "_seam", (0, 0, -L*0.35), (W + 0.004, W + 0.004, 0.012), flat_mat("seam", srgb("2a2a30")), g)
    box(name + "_patch", (0, W/2 + 0.002, -L*0.45), (0.055, 0.004, 0.055), patch_m, g)
    box(name + "_patch_in", (0, W/2 + 0.004, -L*0.45), (0.025, 0.003, 0.025), patch_in, g)
    box(name + "_cuff", (0, 0, -L + 0.02), (W + 0.012, W + 0.012, 0.045), cuff_m, g)
    box(name + "_hand", (0, 0, -L - 0.055), (W*0.95, W*0.95, 0.11), skin_m, g)
    for c in g.children: c.visible_shadow = False
    return g
ARM_R = pov_arm("arm_R"); ARM_L = pov_arm("arm_L")
ARM_COL = bpy.data.collections.new("pov_arms"); sc.collection.children.link(ARM_COL)
for _a in (ARM_R, ARM_L):
    for _c in _a.children: ARM_COL.objects.link(_c)
HAND_FILL = []
for _loc, _e, _col in (((0.05, 0.12, -0.15), 9.0, "ffe4c8"), ((-0.25, -0.05, -0.35), 4.0, "c8d4ff")):
    _L = light("POINT", (0, 0, 0), _e, _col, "handfill", r=0.25, shadow=False); _L.parent = CAM; _L.location = _loc
    try: _L.data.volume_factor = 0.0
    except Exception: pass
    try: _L.data.use_custom_distance = True; _L.data.cutoff_distance = 1.3
    except Exception: pass
    try: _L.light_linking.receiver_collection = ARM_COL; print("HANDFILL linked")
    except Exception as ex: print("HANDFILL no linking", repr(ex))
    HAND_FILL.append(_L)
def arm_to_screen(arm, anchor, sx, sy, depth, roll=0.0):
    """put the hand centre at screen (sx, sy) [0..1, y up] at `depth` m in front of the lens; the arm comes from `anchor` (camera space)"""
    hw = 36.0/cd.lens; hh = hw*9/16
    arm_to_point(arm, anchor, ((sx - 0.5)*hw*depth, (sy - 0.5)*hh*depth, -depth), roll)
def arm_to_point(arm, anchor, pt, roll=0.0):
    """hand centre exactly at camera-space point pt, arm direction from anchor"""
    tgt = Vector(pt); d = (tgt - Vector(anchor)).normalized(); sh = tgt - d*0.805
    place_arm(arm, tuple(sh), tuple(tgt), roll=roll)
def hand_report(n):
    for nm, a in (("R", ARM_R), ("L", ARM_L)):
        if a.hide_render: continue
        bpy.context.view_layer.update()
        from bpy_extras.object_utils import world_to_camera_view as w2c
        p = a.matrix_world @ Vector((0, 0, -0.805)); q = w2c(sc, CAM, p)
        print(f"POVHAND shot{n} {nm}: scr=({q.x:.2f},{q.y:.2f}) depth={q.z:.2f} focus={cd.dof.focus_distance if cd.dof.use_dof else 'off'} f/{cd.dof.aperture_fstop if cd.dof.use_dof else '-'}", flush=True)
def place_arm(arm, shoulder, hand, roll=0.0):
    """shoulder/hand in camera space (x right, y up, -z forward); arm length is fixed, so hand sets direction"""
    if shoulder is None: hide_tree(arm, True); return
    hide_tree(arm, False)
    d = (Vector(hand) - Vector(shoulder)).normalized()
    q = d.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), R(roll))
    arm.matrix_parent_inverse = Matrix.Identity(4); arm.location = shoulder; arm.rotation_mode = "QUATERNION"; arm.rotation_quaternion = q
def set_cam(loc, tgt, lens, roll=0.0, fstop=None, focus=None):
    CAM.location = loc
    d = Vector(tgt) - Vector(loc)
    q = d.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), R(roll))
    CAM.rotation_mode = "QUATERNION"; CAM.rotation_quaternion = q; cd.lens = lens
    if fstop:
        cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop; cd.dof.focus_distance = focus if focus else d.length
    else: cd.dof.use_dof = False

# ---------------- render settings ----------------
r = sc.render
r.resolution_x = 1280; r.resolution_y = 720; r.resolution_percentage = RES
try: r.image_settings.media_type = "IMAGE"
except Exception: pass
r.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "Standard"
try: sc.view_settings.look = "Medium High Contrast"
except Exception: print("look not set")
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try: r.engine = eng; break
    except Exception: pass
e = sc.eevee; e.taa_render_samples = SAMPLES
for a, v in (("use_shadows", True), ("use_raytracing", False), ("shadow_ray_count", 2), ("shadow_step_count", 8), ("use_gtao", True),
             ("use_volumetric_shadows", True), ("volumetric_tile_size", "4"), ("volumetric_samples", 48), ("volumetric_end", 30.0), ("volumetric_light_clamp", 0.0)):
    try: setattr(e, a, v)
    except Exception: pass
# bloom via compositor glare (Blender 5 node-group compositor); the halo spheres still glow if this fails
def setup_bloom():
    try:
        ng = bpy.data.node_groups.new("comp", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers"); out = ng.nodes.new("NodeGroupOutput")
        gl = ng.nodes.new("CompositorNodeGlare")
        if hasattr(gl, "glare_type"):
            gl.glare_type = "BLOOM" if "BLOOM" in [i.identifier for i in gl.bl_rna.properties["glare_type"].enum_items] else "FOG_GLOW"
        elif "Type" in gl.inputs: gl.inputs["Type"].default_value = "Bloom"
        for nm, val in (("Threshold", 1.0), ("Strength", 0.35), ("Size", 0.55), ("Saturation", 1.0)):
            if nm in gl.inputs:
                try: gl.inputs[nm].default_value = val
                except Exception: pass
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"]); ng.links.new(gl.outputs["Image"], out.inputs[0])
        sc.compositing_node_group = ng; r.use_compositing = True
        print("BLOOM_OK", [i.name for i in gl.inputs])
    except Exception as ex:
        print("BLOOM_FAIL", repr(ex))
        try: sc.compositing_node_group = None
        except Exception: pass
setup_bloom()

# ---------------- shots ----------------
def yaw_face(p, cam): return yaw_to(p, cam)
def reset():
    for g in ("fire", "tree", "lantern", "moon", "room", "gift", "outside", "sky", "globe", "fx", "beam", "handfill"): set_group(g, 1.0)
    show_smile(False); TAG.parent = LID; TAG.matrix_parent_inverse = Matrix.Identity(4)
    TAG.location, TAG.rotation_euler = TAG_REST[0].copy(), TAG_REST[1].copy(); hide_tree(TAG_STR, False)
    set_group("scare", 0); set_group("flash", 0); WORLD_BG.default_value = 0.35
    hide_tree(PUFF, True); hide_tree(BURST, True); hide_tree(BULB, True); hide_tree(GLOBE, True)
    hide_tree(COOKIE, False); hide_tree(COOKIE_F, True); COOKIE_F.location = (0, 0, -20)
    GIFT.parent = None; GIFT.location = (0, 0.6, 0); GIFT.rotation_euler = (0, 0, 0); GIFT.scale = (1, 1, 1)
    LID.parent = GIFT; LID.matrix_parent_inverse = Matrix.Identity(4)
    LID.location = (0, 0, GH); LID.rotation_euler = (0, 0, 0); hide_tree(GIFT, False); hide_tree(LID, False)
    for o in sc.objects:
        if o.name.startswith(("plate", "mug", "lant_table")): hide_tree(o, False)
    GLOBE.parent = None; GLOBE.location = (0, 0, -20); GLOBE.scale = (1, 1, 1); BURST.scale = (1, 1, 1)
    place_arm(ARM_R, None, None); place_arm(ARM_L, None, None)
    set_key(None)
    for _L in (GIFT_L, GIFT_L2): _L.data.cutoff_distance = 1.7
    for c in CHARS:
        face(c, "neutral", 1); look(c, 1); eyes(c, 1, False)
    SCARE_L.location = (0, 0, -20); FLASH_L.location = (0, 0, -20)
def place_char(c, p, cam, z=0.0, yaw_off=0.0, **kw):
    Pz(c, 1, (p[0], p[1], z), yaw_face(p, cam) + yaw_off, **kw)
def hide_char(c):
    c.root.location = (60, -60, 0)
def gift_at(x, y, cam, yaw_off=0.0, z=0.0):
    GIFT.location = (x, y, z); GIFT.rotation_euler = (0, 0, R(yaw_face((x, y), cam) + yaw_off))

JJP = (1.15, 1.45); MKP = (-1.45, 2.0)
SHOTS = {}
def shot(n, desc):
    def deco(fn): SHOTS[n] = (desc, fn); return fn
    return deco

@shot(1, "hook: gift in the middle of the floor, tag, purple glow, her shaking hand reaching")
def s1():
    cam = (0.25, -2.55, 1.6)
    hide_char(JJ); hide_char(MK)
    gift_at(0.0, 0.55, cam, yaw_off=-8)
    hide_tree(PUFF, False); PUFF.location = GIFT.location
    set_cam(cam, (0.0, 0.75, 0.52), 40, roll=-3, fstop=16.0, focus=1.3)     # deep focus: hand sharp, gift crisp, background only slightly soft
    arm_to_screen(ARM_R, (0.36, -0.52, 0.16), 0.655, 0.27, 0.92, roll=9)    # reaching in from the lower right toward the gift, a slightly tilted, nervous hand
    return cam

@shot(2, "JJ by the tree, 'Huh?', surprised, looking into the lens")
def s2():
    cam = (0.2, -1.5, 1.6)
    gift_at(0.0, 0.55, cam); hide_char(MK)
    place_char(JJ, JJP, cam, rarm=(18, 28), larm=(18, 28), relb=45, lelb=45, head=(-4, 0, 10))
    face(JJ, "huh", 1); brows(JJ, rdz=-0.012, rrot=12, ldz=0.03, lrot=-14)
    set_cam(cam, (JJP[0], JJP[1], 1.57), 50, fstop=2.2, focus=(Vector(head_pt(JJ)) - Vector(cam)).length)
    set_key(head_pt(JJ), (-0.6, -0.6, 2.1), 70)
    return cam

@shot(3, "Mikey with a cookie pointing at the lens")
def s3():
    cam = (-0.15, -1.3, 1.6)
    gift_at(0.0, 0.55, cam); hide_char(JJ)
    place_char(MK, MKP, cam, yaw_off=40, rarm=(86, 14), relb=6, larm=(58, 8), lelb=75, head=(-3, -38, -6), lean=4)
    face(MK, "curious", 1); brows(MK, ldz=0.02, lrot=-10)
    set_cam(cam, (MKP[0], MKP[1], 1.45), 45, fstop=2.2, focus=(Vector(head_pt(MK)) - Vector(cam)).length)
    set_key(head_pt(MK), (0.6, -0.4, 2.1), 70)
    return cam

@shot(4, "after the whip pan: gift one block closer (wide), Mikey drops his cookie")
def s4():
    cam = (0.0, -3.1, 1.6)
    gift_at(0.0, -0.45, cam, yaw_off=6)
    place_char(JJ, JJP, cam, **POSES_SHOCK)
    place_char(MK, MKP, cam, rarm=(70, 60), relb=50, larm=(62, 30), lelb=20, lean=-6)
    face(JJ, "shock", 1); face(MK, "shock", 1)
    hide_tree(COOKIE, True); hide_tree(COOKIE_F, False)
    COOKIE_F.location = (MKP[0] + 0.4, MKP[1] - 0.35, 0.62); COOKIE_F.rotation_euler = (R(40), R(30), R(20))
    set_cam(cam, (0.0, 0.6, 1.02), 30, fstop=5.6, focus=4.6)
    set_key((0, 1.7, 1.6), (0.0, -2.2, 2.6), 90, size=2.5)
    return cam
POSES_SHOCK = dict(rarm=(70, 65), larm=(70, 65), relb=50, lelb=50, lean=-8)

@shot(5, "JJ idea face, pointing at his eyes (bulb)")
def s5():
    cam = (0.5, -1.15, 1.6)
    gift_at(0.0, -0.45, cam); hide_char(MK)
    place_char(JJ, JJP, cam, head=(-4, 0, -4))
    face(JJ, "idea", 1); brows(JJ, ldz=0.03, lrot=-14, rdz=0.008, rrot=-4)
    if not MOCK:
        pkey(JJ.P["Lip"], 1, scale=(1.05, 1, 1.9))
        # LEFT hand right beside his LEFT eye ("watch it" / eyes gesture), measured in code against the eye marker
        hc, up, fwd, sd = head_frame(JJ); eye = EYE_MK["L"].matrix_world.translation.copy()
        tgt = eye + sd*0.275 + fwd*0.06 + up*0.03
        solve_arm(JJ, "L", lambda sh, el, hd: (hd - tgt).length + (0.3 if hd.z - el.z < 0.12 else 0.0))
        # RIGHT arm straight, aimed at the gift (lower left, out of frame)
        gp = Vector((GIFT.location.x, GIFT.location.y, GH*0.8))
        solve_arm(JJ, "R", lambda sh, el, hd: (hd - sh).normalized().angle(gp - sh), e_rng=(4, 6))
        _, _, hd = _arm_pts(JJ, "L"); _, _, rh = _arm_pts(JJ, "R")
        from bpy_extras.object_utils import world_to_camera_view as w2c
        set_cam(cam, (JJP[0] + 0.05, JJP[1], 1.66), 42, fstop=2.8, focus=(hc - Vector(cam)).length)
        bpy.context.view_layer.update()
        es, hs = w2c(sc, CAM, eye), w2c(sc, CAM, hd); d_ = (hd - eye)
        print(f"IDEA hand-eye: dist={d_.length:.3f} side={d_.dot(sd):.3f} up={d_.dot(up):.3f} fwd={d_.dot(fwd):.3f} | eye_scr=({es.x:.2f},{es.y:.2f}) hand_scr=({hs.x:.2f},{hs.y:.2f}) | Rhand->gift angle={math.degrees((rh - _arm_pts(JJ, 'R')[0]).angle(gp - _arm_pts(JJ, 'R')[0])):.1f}deg", flush=True)
        BULB.location = hc + up*0.2 - sd*0.6; BULB.scale = (0.85, 0.85, 0.85)                                  # bulb above his other (right) side, clear of the hand
    else: BULB.location = (JJP[0] - 0.4, JJP[1] - 0.05, 2.1)
    hide_tree(BULB, False)
    if not MOCK: set_key(head_pt(JJ), (-0.5, -0.5, 2.1), 75); return cam
    set_cam(cam, (JJP[0] + 0.05, JJP[1], 1.66), 42, fstop=2.8, focus=(Vector(head_pt(JJ)) - Vector(cam)).length)
    set_key(head_pt(JJ), (-0.5, -0.5, 2.1), 75)
    return cam

@shot(6, "power out: only the purple glow + faint silhouettes, her shaking hands")
def s6():
    cam = (-0.3, -2.0, 1.6)
    for o in sc.objects:
        if o.name.startswith(("plate", "mug", "lant_table")): hide_tree(o, True)
    GIFT.location = (CT[0], CT[1], 0.51); GIFT.rotation_euler = (0, 0, R(yaw_face((CT[0], CT[1]), cam) - 6))
    for g in ("fire", "tree", "lantern", "room", "outside", "fx"): set_group(g, 0.0)
    set_group("fire", 0.03); set_group("moon", 0.18); set_group("sky", 0.4); WORLD_BG.default_value = 0.04
    set_group("gift", 1.25)
    for _L in (GIFT_L, GIFT_L2): _L.data.cutoff_distance = 5.0
    jp = (-1.05, 2.55); mp = (-2.75, 2.65)
    place_char(JJ, jp, cam, rarm=(70, 30), larm=(70, 30), relb=110, lelb=110, lean=-6)
    place_char(MK, mp, cam, rarm=(118, 18), larm=(118, 18), relb=125, lelb=125)
    face(JJ, "scared", 1); face(MK, "scared", 1)
    set_cam(cam, (CT[0] + 0.05, CT[1] + 0.4, 1.05), 38, roll=4)
    set_group("beam", 0.45); set_group("handfill", 0.6)
    arm_to_screen(ARM_R, (0.38, -0.55, 0.12), 0.81, 0.18, 0.92, roll=-9)   # both shaking hands raised low in front of her, tan hands lit softly
    arm_to_screen(ARM_L, (-0.38, -0.55, 0.12), 0.17, 0.2, 0.92, roll=11)
    return cam

@shot(7, "JUMPSCARE: gift right in front of the lens, lid bursting open, purple flash")
def s7():
    cam = (0.2, -2.6, 0.9)                # she is crouched; the gift sits ~1.4 m away (front face ~1.1 m), whole box in frame
    hide_char(JJ); hide_char(MK)
    GIFT.location = (0.05, -1.32, 0.0); GIFT.rotation_euler = (0, 0, R(yaw_face((0.05, -1.32), cam) + 8))
    LID.location = (-0.2, 0.02, GH + 0.42); LID.rotation_euler = (R(26), R(-16), R(12))       # lid bursting upward, top + bow tilted to her
    TAG.parent = None; TAG.matrix_parent_inverse = Matrix.Identity(4)                              # tag torn off, flying toward her
    TAG.location = (0.44, -1.62, 0.92); TAG.rotation_euler = (R(18), R(-32), R(22)); hide_tree(TAG_STR, True)
    hide_tree(BURST, False); BURST.location = (0.05, -1.32, GH); BURST.scale = (0.8, 0.8, 0.85)
    hide_tree(PUFF, False); PUFF.location = (0.05, -1.32, 0.0)
    set_group("gift", 1.5); set_group("beam", 0.5)
    FLASH_L.location = (0.05, -1.32, GH + 0.12); FLASH_L.data.energy = 110
    SCARE_L.location = (-0.55, -2.5, 1.0); SCARE_L.data.energy = 45                         # her lantern: warm key on the black box front
    for g in ("tree", "room"): set_group(g, 0.2)
    set_group("fire", 0.25); set_group("lantern", 0.3)
    set_cam(cam, (0.05, -1.32, 0.5), 21, roll=12)
    _gc = Vector((0.05, -1.32, 0.33)); print(f"SCARE gift centre dist={(_gc - Vector(cam)).length:.2f} m, front face dist={(Vector((0.05, -1.62, 0.33)) - Vector(cam)).length:.2f} m", flush=True)
    return cam

@shot(8, "payoff: open box with a snow globe of a tiny house, warm light, JJ and Mikey happy")
def s8():
    cam = (0.0, -1.45, 1.3)
    gift_at(-0.3, 0.85, cam)
    LID.parent = None; LID.location = (0.35, 0.45, 0.0); LID.rotation_euler = (0, 0, R(25))
    set_group("gift", 0.3); set_group("fire", 1.3); set_group("tree", 1.3); set_group("lantern", 1.3); set_group("room", 1.6)
    kneel = dict(rleg=0, lleg=0, rknee=92, lknee=92)
    jp = (0.84, 1.45); mp = (-0.95, 1.5)
    place_char(JJ, jp, cam, z=-0.33, larm=(20, 10), lelb=30, head=(-3, 0, 0), **kneel)
    place_char(MK, mp, cam, z=-0.33, rarm=(75, 12), relb=95, larm=(10, 8), lelb=20, head=(-2, 0, -6), **kneel)
    face(JJ, "joy", 1); face(MK, "joy", 1)
    if not MOCK:
        brows(JJ, rdz=0.012, rrot=0, ldz=0.012, lrot=0)                        # brows high and level-arched = happy surprise
        show_smile(True)
        hc, up, fwd, sd = head_frame(JJ)
        tgt = hc - sd*0.43 + up*0.2 + fwd*0.08                                   # cheering fist raised beside his head (screen-left side), face clear
        solve_arm(JJ, "R", lambda sh, el, hd: (hd - tgt).length + (0.3 if hd.z - el.z < 0.1 else 0.0))
    hide_tree(GLOBE, False); GLOBE.scale = (0.85, 0.85, 0.85); GLOBE.parent = CAM; GLOBE.matrix_parent_inverse = Matrix.Identity(4)
    GLOBE.location = (0.02, -0.13, -0.9); GLOBE.rotation_euler = (R(-80), 0, R(-8))
    set_cam(cam, (0.0, 0.95, 1.09), 35, fstop=16.0, focus=1.4)                  # deep focus: her hand + globe and both faces read
    arm_to_point(ARM_R, (0.62, -0.5, 0.0), (0.03, -0.19, -0.9), roll=-4)       # her tan hand under the globe base, holding it up
    set_key((0, 1.5, 1.4), (1.3, 0.1, 2.6), 150, size=2.2)
    return cam

# ---------------- framing check (skill: head top y <= 0.92, face >= 70% in frame, face angle <= 45 deg) ----------------
def framing(cam_loc):
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    rep = []
    for c in CHARS:
        if (c.root.matrix_world.translation - Vector((60, -60, 0))).length < 5: continue
        M = c.arm.matrix_world @ c.P["head"].matrix; R3 = M.to_3x3().normalized()
        up = R3.col[1].normalized(); ax, sg = c.fwd_axis; fwd = (R3.col[ax]*sg).normalized(); side = up.cross(fwd).normalized()
        hc = M.translation + up*0.244
        pts = [world_to_camera_view(sc, CAM, hc + up*a*0.25 + side*b*0.25 + fwd*0.25) for a in (-1, 1) for b in (-1, 1)]
        tops = [world_to_camera_view(sc, CAM, hc + up*0.25 + side*b*0.25 + fwd*k*0.25) for b in (-1, 1) for k in (-1, 1)]
        pc = world_to_camera_view(sc, CAM, hc)
        if pc.z <= 0: rep.append(f"{c.name}: behind camera"); continue
        x0 = min(p.x for p in pts); x1 = max(p.x for p in pts); y0 = min(p.y for p in pts); y1 = max(p.y for p in pts)
        if x1 < 0 or x0 > 1 or y1 < 0 or y0 > 1: rep.append(f"{c.name}: out of frame"); continue
        area = max(1e-6, (x1 - x0)*(y1 - y0)); inside = max(0, min(1, x1) - max(0, x0))*max(0, min(1, y1) - max(0, y0))/area
        top = max(p.y for p in tops)
        ang = math.degrees(math.acos(max(-1, min(1, fwd.dot((Vector(cam_loc) - hc).normalized())))))
        ok = top <= 0.92 and inside >= 0.7 and ang <= 45
        hp = c.arm.matrix_world @ c.P["R_Arm_Bottom"].tail
        hs = world_to_camera_view(sc, CAM, hp)
        rep.append(f"{c.name}: hand_scr=({hs.x:.2f},{hs.y:.2f}) head_scr=({pc.x:.2f},{pc.y:.2f}) top={top:.3f} inside={inside:.2f} faceAng={ang:.0f} headH={y1 - y0:.2f} {'OK' if ok else 'REJECT'}")
    return rep

os.makedirs(OUT, exist_ok=True)
for n in ([] if globals().get("ANIM_MODE") else SHOT_SEL):
    desc, fn = SHOTS[n]
    reset(); cam = fn(); bpy.context.view_layer.update()
    for line in framing(cam): print(f"FRAMING shot{n} {line}", flush=True)
    hand_report(n)
    if arg("--check"): continue
    r.filepath = os.path.join(OUT, f"still_{n:02d}.png")
    t = time.time(); bpy.ops.render.render(write_still=True)
    print(f"STILL_TIME shot{n} sec={time.time()-t:.1f} :: {desc}", flush=True)
if not globals().get("ANIM_MODE"): print("SCENE_DONE")
