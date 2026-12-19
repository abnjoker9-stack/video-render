# Shared helpers + R-G rig character class, adapted from jj-mikey-hd/scene_xmas_v4.py (same author's earlier project).
import bpy, bmesh, math, os, sys, time, random, json
from mathutils import Vector, Matrix, Euler, Quaternion

D = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(D, "assets"); T = os.path.join(D, "tex")
RIG = os.path.join(D, "rig/R-G_MC_Rig_v1.0/R-G_Rig_v1.0.blend")
MOCK = not os.path.exists(RIG)
argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
def arg(k, n=1, default=None):
    if k in argv:
        i = argv.index(k); v = argv[i+1:i+1+n]
        return v if n > 1 else v[0]
    return default
OUT = arg("--out", default=os.path.join(D, "frames"))
RES = int(arg("--res", default="100"))
SAMPLES = int(arg("--samples", default="8"))
ENGINE = arg("--engine", default="EEVEE")
FPS = 24; END = 2052
R = math.radians
WL = -1.125          # water surface (Minecraft water block = 14/16 high)
SWIM_Z = WL - 1.51   # root z of a swimming character (shoulders just at the surface)
SIT_Z = -0.61        # root z offset of a character sitting on a flat surface
random.seed(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = END

# ---------------- materials ----------------
def img(path): return bpy.data.images.load(path, check_existing=True)
def tex_mat(name, path, tint=None, alpha=False, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; n = nt.nodes; l = nt.links
    b = n["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.9
    b.inputs["Specular IOR Level"].default_value = 0.2
    t = n.new("ShaderNodeTexImage"); t.image = img(path); t.interpolation = "Closest"
    col = t.outputs["Color"]
    if tint:
        mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        l.new(col, mix.inputs[6]); mix.inputs[7].default_value = (*tint, 1)
        col = mix.outputs[2]
    l.new(col, b.inputs["Base Color"])
    if alpha: l.new(t.outputs["Alpha"], b.inputs["Alpha"])
    if emit:
        l.new(col, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = emit
    return m, t
def flat_mat(name, rgb, emit=0.0, alpha=1.0, rough=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = 0.0
    if emit: b.inputs["Emission Color"].default_value = (*rgb, 1); b.inputs["Emission Strength"].default_value = emit
    if alpha < 1: b.inputs["Alpha"].default_value = alpha
    return m
def srgb(h):
    c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(x/12.92 if x <= 0.04045 else ((x+0.055)/1.055)**2.4 for x in c)

mats = {}
def blockmat(key, path, tint=None, alpha=False):
    if key not in mats: mats[key] = tex_mat(key, path, tint, alpha)[0]
    return mats[key]
def block(x, y, z, top, side, bottom=None, name="blk", alpha=False, size=1.0, center=False):
    """Textured cube. (x,y,z) = min corner, or the centre if center=True."""
    me = bpy.data.meshes.new(name); bm = bmesh.new(); uvl = bm.loops.layers.uv.new()
    s = size; o = -s/2 if center else 0.0
    c = [(o, o, o), (o+s, o, o), (o+s, o+s, o), (o, o+s, o), (o, o, o+s), (o+s, o, o+s), (o+s, o+s, o+s), (o, o+s, o+s)]
    v = [bm.verts.new(p) for p in c]
    fs = [((4, 5, 6, 7), 0), ((3, 2, 1, 0), 2), ((0, 1, 5, 4), 1), ((1, 2, 6, 5), 1), ((2, 3, 7, 6), 1), ((3, 0, 4, 7), 1)]
    for idx, mi in fs:
        f = bm.faces.new([v[i] for i in idx]); f.material_index = mi
        for loop, u in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]): loop[uvl].uv = u
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); ob.location = (x, y, z)
    me.materials.append(blockmat(top, os.path.join(T, top), None, alpha))
    me.materials.append(blockmat(side, os.path.join(T, side), None, alpha))
    me.materials.append(blockmat(bottom or top, os.path.join(T, bottom or top), None, alpha))
    return ob
def box(name, center, size, mat, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if parent: o.parent = parent; o.matrix_parent_inverse = Matrix.Identity(4); o.location = Vector(center)
    return o
def tbox(name, center, size, tex, parent=None):
    """Box with a texture tiled 1 tile per unit (planks etc), UVs via cube projection."""
    o = box(name, center, size, blockmat(tex+"_tile", os.path.join(T, tex)), parent)
    me = o.data; uvl = me.uv_layers.new()
    for poly in me.polygons:
        nrm = poly.normal
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if abs(nrm.z) > 0.5: uv = (co.x, co.y)
            elif abs(nrm.x) > 0.5: uv = (co.y, co.z)
            else: uv = (co.x, co.z)
            uvl.data[li].uv = uv
    return o
def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e); e.location = loc
    if parent: e.parent = parent
    return e

# ---------------- keyframe helpers ----------------
def key(ob, f, loc=None, rot=None, scale=None, hide=None):
    if loc is not None: ob.location = loc; ob.keyframe_insert("location", frame=f)
    if rot is not None: ob.rotation_euler = rot; ob.keyframe_insert("rotation_euler", frame=f)
    if scale is not None: ob.scale = scale if hasattr(scale, "__len__") else (scale,)*3; ob.keyframe_insert("scale", frame=f)
    if hide is not None:
        ob.hide_render = hide; ob.keyframe_insert("hide_render", frame=f)
        ob.hide_viewport = hide; ob.keyframe_insert("hide_viewport", frame=f)
def show(ob, f0, f1=None):
    """visible from f0 to f1 (inclusive), hidden otherwise"""
    key(ob, 1, hide=True) if f0 > 1 else None
    key(ob, f0, hide=False)
    if f1 is not None and f1 < END: key(ob, f1+1, hide=True)
    if f0 > 1:
        key(ob, f0-1, hide=True)
def popin(ob, f, s=1.0):
    key(ob, f-1, scale=0.001); key(ob, f, scale=0.3*s); key(ob, f+2, scale=1.18*s); key(ob, f+4, scale=s)
def popout(ob, f):
    key(ob, 1, hide=False); key(ob, f-1, scale=1.0); key(ob, f+1, scale=1.25); key(ob, f+3, scale=0.001); key(ob, f+4, hide=True)
def ease(t): t = max(0.0, min(1.0, t)); return t*t*(3-2*t)
def lerp(a, b, t): return a + (b-a)*t
def vlerp(a, b, t): return tuple(vlerp(x, y, t) if hasattr(x, "__len__") else lerp(x, y, t) for x, y in zip(a, b))
def kf(keys, f):
    """piecewise eased interpolation of (frame, value) keys; value = number or tuple"""
    if f <= keys[0][0]: return keys[0][1]
    for (fa, va), (fb, vb) in zip(keys, keys[1:]):
        if fa <= f <= fb:
            t = ease((f-fa)/max(1, fb-fa))
            return vlerp(va, vb, t) if hasattr(va, "__len__") else lerp(va, vb, t)

# ---------------- characters: R-G rig ----------------
class Char:
    def __init__(self, name, skin, iris, sclera=(1, 1, 1), eye_h=1.0, eye_dy=0.0, mouth=None, brow="3a2016", pup=(1.0, 1.0), lipb=(1.0, 1.0), reflect=True, brow_dz=0.0, brow_w=0.12):
        self.name = name
        self.root = bpy.data.objects.new(name, None); sc.collection.objects.link(self.root)
        if MOCK:
            self._mock(name); return
        with bpy.data.libraries.load(RIG, link=False) as (src, dst):
            dst.collections = ["R-G MC Rig v1.0"]
        col = dst.collections[0]; col.name = name + "_rig"; sc.collection.children.link(col)
        for ch in col.children:
            if "カスタム" in ch.name: ch.hide_render = True
        obs = list(col.all_objects)
        import re
        base = lambda o: re.sub(r"\.\d{3}$", "", o.name)
        self.ob = {}
        for o in obs:
            b = base(o); self.ob.setdefault(b, o)
        for b, o in self.ob.items(): o.name = f"{name}~{b}"
        self.arm = self.ob["R-G MC Rig v1.0"]
        im = img(skin); im.name = name + "_skin"
        for o in obs:
            if o.type == 'MESH':
                for m in o.data.materials:
                    if m and m.node_tree:
                        for n in m.node_tree.nodes:
                            if n.type == 'TEX_IMAGE' and n.image and n.image.size[0] == 64:
                                n.image = im; n.interpolation = "Closest"
        self.arm.parent = self.root; self.arm.matrix_parent_inverse = Matrix.Identity(4)
        self.s0 = self.arm.scale.copy()
        self.P = self.arm.pose.bones
        for n in ("R_Arm", "L_Arm", "R_Arm_Bottom", "L_Arm_Bottom", "R_Leg", "L_Leg", "R_Leg_Bottom", "L_Leg_Bottom", "Chest", "Pelvis", "R_Upper_Eyelid", "L_Upper_Eyelid", "R_Lower_Eyelid", "L_Lower_Eyelid", "Lip", "head"):
            self.P[n].rotation_mode = "XYZ"
        for ib, sb in (("R_eye_edit.001", "R_eye_edit"), ("L_eye_edit", "L_eye_edit.001")):
            self.P[ib]["カラー"] = list(iris); self.P[sb]["カラー"] = list(sclera)
            if "反射光" in self.P[ib].keys(): self.P[ib]["反射光"] = reflect
        self.pup = pup; self.lipb = lipb
        if mouth: self.P["Mouse_edit"]["カラー"] = list(mouth)
        self.eye_h = eye_h; self.eye_dy = eye_dy
        bpy.context.view_layer.update()
        bm_ = flat_mat(name+"_brow", srgb(brow))
        tm_ = flat_mat(name+"_tear", srgb("4fb4ec"), emit=0.45)   # v2: dimmer wet streak so the moving drops read on top
        self.brow = {}; self.tear = {}
        for s, x in (("R", -0.115), ("L", 0.115)):
            self.brow[s] = self._headbox(f"{name}_brow{s}", (x, -0.2603, 1.678 + (0.061*eye_h)/2 + 0.018 - 0.061*eye_dy + brow_dz), (brow_w, 0.006, 0.022 if brow_dz == 0 else 0.016), bm_)
            self.tear[s] = self._headbox(f"{name}_tear{s}", (x*1.12, -0.2606, 1.535), (0.04, 0.006, 0.095), tm_)   # v3: cheek streak below the lower lid
            self.tear[s].scale = (1, 1, 0.001); self.tear[s].hide_render = True
        # v2: animated tear drops (3 per eye) that slide down the cheek and drip off the chin
        dm_ = flat_mat(name+"_tear_drop", srgb("9fe8ff"), emit=1.0); hm_ = flat_mat(name+"_tear_hi", srgb("ffffff"), emit=1.5)
        self.drops = {}
        for s, x in (("R", -0.115), ("L", 0.115)):
            self.drops[s] = []
            for i in range(3):
                d = self._headbox(f"{name}_tear_drop{s}{i}", (x*1.12, -0.272, 1.572), (0.04, 0.012, 0.046), dm_)   # v3: born at the lower lid (eye bottom ~1.587)
                hl = box(f"{name}_tear_drophi{s}{i}", (0, 0, 0), (0.013, 0.006, 0.016), hm_, d); hl.location = (-0.008, -0.008, 0.01); hl.visible_shadow = False
                d.scale = (0.001, 0.001, 0.001); d.hide_render = True
                self.drops[s].append(d)
        for s in ("R", "L"):
            pb = self.P[f"{s}_Eye"]; pb.scale = (eye_h, 1, 1); pb.location = (eye_dy, 0, 0)
        # which head-bone axis points out of the face (rest pose, character faces -Y)
        M = (self.arm.matrix_world @ self.P["head"].matrix).to_3x3().normalized()
        best = max(((i, s) for i in range(3) for s in (1, -1)), key=lambda a: (M.col[a[0]]*a[1]).dot(Vector((0, -1, 0))))
        self.fwd_axis = best

    def _mock(self, name):
        bpy.ops.object.armature_add(); self.arm = bpy.context.object; self.arm.name = name+"_arm"
        bpy.ops.object.mode_set(mode="EDIT")
        eb = self.arm.data.edit_bones; eb.remove(eb[0])
        names = ["R_Arm", "L_Arm", "R_Arm_Bottom", "L_Arm_Bottom", "R_Leg", "L_Leg", "R_Leg_Bottom", "L_Leg_Bottom", "Chest", "Pelvis", "R_Upper_Eyelid", "L_Upper_Eyelid", "R_Lower_Eyelid", "L_Lower_Eyelid", "Lip", "head", "R_Eye", "L_Eye", "Pupils_Position", "Eye_Open", "R_Arm_Item", "L_Arm_Item"]
        for n in names:
            b = eb.new(n); b.head = (0, 0, 1.5); b.tail = (0, 0, 1.8)
        bpy.ops.object.mode_set(mode="OBJECT")
        self.arm.parent = self.root; self.s0 = self.arm.scale.copy(); self.P = self.arm.pose.bones
        for pb in self.P: pb.rotation_mode = "XYZ"
        col = srgb("c03030") if name == "JJ" else srgb("40c040")
        box(name+"_proxy_body", (0, 0, 0.98), (0.49, 0.25, 1.46), flat_mat(name+"px", col), self.root)
        box(name+"_proxy_head", (0, 0, 1.71), (0.49, 0.49, 0.49), flat_mat(name+"ph", srgb("e0b090")), self.root)
        box(name+"_proxy_face", (0, -0.25, 1.71), (0.3, 0.02, 0.15), flat_mat(name+"pf", srgb("202020")), self.root)
        mb = flat_mat("pb", (1, 1, 1))
        self.brow = {s: box(f"{name}_brow{s}", (0, 0, 0), (0.01, 0.01, 0.01), mb) for s in "RL"}
        self.tear = {s: box(f"{name}_tear{s}", (0, 0, 0), (0.01, 0.01, 0.01), mb) for s in "RL"}
        self.drops = {s: [box(f"{name}_tear_drop{s}{i}", (0, 0, 0), (0.01, 0.01, 0.01), mb) for i in range(3)] for s in "RL"}
        self.eye_h = 1; self.eye_dy = 0; self.pup = (1, 1); self.lipb = (1, 1); self.fwd_axis = (0, 1)

    def _headbox(self, n, center_w, size, mat):
        pv = bpy.data.objects.new(n + "_pv", None); sc.collection.objects.link(pv)
        pv.parent = self.arm; pv.parent_type = "BONE"; pv.parent_bone = "head"
        bpy.context.view_layer.update()
        pv.matrix_world = Matrix.Translation(center_w)
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object; o.name = n; o.scale = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(mat)
        o.parent = pv; o.matrix_parent_inverse = Matrix.Identity(4); o.location = (0, 0, 0)
        o.visible_shadow = False
        return o

def pkey(pb, f, rot=None, loc=None, scale=None):
    if rot is not None: pb.rotation_euler = rot; pb.keyframe_insert("rotation_euler", frame=f)
    if loc is not None: pb.location = loc; pb.keyframe_insert("location", frame=f)
    if scale is not None: pb.scale = scale; pb.keyframe_insert("scale", frame=f)

def pose(c, f, loc, yaw, rarm=(0, 0), larm=(0, 0), relb=0, lelb=0, rleg=0, lleg=0, rknee=0, lknee=0,
         head=(0, 0, 0), lean=0, squash=1.0, root_rot=None):
    """Angles in degrees. arm=(forward raise, outward). leg: forward +. knee/elbow: bend +.
    head=(nod down, turn left, tilt). lean: chest forward. squash: <1 squashes (volume kept)."""
    key(c.root, f, loc=loc, rot=root_rot if root_rot is not None else (0, 0, R(yaw)))
    s = squash; k = 1/math.sqrt(s); key(c.arm, f, scale=(c.s0[0]*k, c.s0[1]*k, c.s0[2]*s))
    P = c.P
    pkey(P["R_Arm"], f, rot=(R(-rarm[0]), 0, R(rarm[1])))
    pkey(P["L_Arm"], f, rot=(R(-larm[0]), 0, R(-larm[1])))
    pkey(P["R_Arm_Bottom"], f, rot=(R(-max(0.2, relb)), 0, 0))
    pkey(P["L_Arm_Bottom"], f, rot=(R(-max(0.2, lelb)), 0, 0))
    pkey(P["R_Leg"], f, rot=(R(-rleg), 0, 0)); pkey(P["L_Leg"], f, rot=(R(-lleg), 0, 0))
    pkey(P["R_Leg_Bottom"], f, rot=(R(max(0.2, rknee)), 0, 0)); pkey(P["L_Leg_Bottom"], f, rot=(R(max(0.2, lknee)), 0, 0))
    pkey(P["head"], f, rot=(R(head[2]), R(head[1]), R(-head[0])))
    pkey(P["Chest"], f, rot=(0, 0, R(-lean)))

BASE = dict(rarm=(4, 6), larm=(4, 6), relb=12, lelb=12, rleg=0, lleg=0, rknee=0, lknee=0, head=(0, 0, 0), lean=0, squash=1.0, root_rot=None)
def Pz(c, f, loc, yaw=0, **kw):
    d = dict(BASE); d.update(kw); pose(c, f, loc, yaw, **d)
SITP = dict(rleg=88, lleg=88, rknee=84, lknee=84, rarm=(18, 2), larm=(18, 2), relb=30, lelb=30)       # sitting on an edge, shins hanging
BOATP = dict(rleg=110, lleg=110, rknee=60, lknee=60)                                                   # sitting on a floor, knees up
CHEER = dict(rarm=(155, -40), larm=(155, -40), relb=8, lelb=8)
FISTS = dict(rarm=(70, 30), larm=(70, 30), relb=95, lelb=95)
SHOCKA = dict(rarm=(70, 65), larm=(70, 65), relb=50, lelb=50)
def yaw_to(p, cpos, off=0.0):
    return math.degrees(math.atan2(cpos[0]-p[0], -(cpos[1]-p[1]))) + off
def orient(U, F):
    """root rotation so the body's up = U and the face points along F"""
    U = Vector(U).normalized(); F = Vector(F); F = (F - U*F.dot(U)).normalized()
    Y = -F; Z = U; X = Y.cross(Z)
    m = Matrix((X, Y, Z)).transposed()
    return m.to_euler("XYZ")
LYING = lambda headdir_yaw: (R(-90), 0, R(headdir_yaw))   # on the back, face up; head toward yaw dir (0 = +Y)

EXPR = {
    "neutral": ((1.0, 1.0), 1.0, (0.0, 0), 0.0, (1.0, 1.0, 0.0), (0.0, 0), 0),
    "happy":   ((1.0, 1.0), 1.0, (0.28, 0), 0.26, (0.9, 2.0, 0.0), (0.022, -8), 0),
    "shock":   ((1.25, 1.1), 0.5, (-0.5, 0), 0.0, (1.8, 1.1, 0.3), (0.035, 0), 0),
    "angry":   ((1.0, 1.0), 0.9, (0.45, 22), 0.2, (0.7, 1.4, 0.0), (-0.015, 24), 0),
    "smug":    ((1.0, 1.0), 1.0, (0.55, -6), 0.25, (0.7, 1.6, 0.0), (0.010, -14), 0),
    "cry":     ((1.0, 1.0), 1.1, (0.35, -20), 0.3, (1.6, 1.4, 0.3), (0.025, -22), 1),
    "hurt":    ((0.4, 1.2), 0.8, (0.6, 0), 0.6, (1.5, 1.2, 0.3), (0.0, 18), 0),
    "sad":     ((1.0, 1.0), 1.05, (0.3, -18), 0.15, (0.75, 1.0, 0.0), (0.028, -20), 0),
    "determined": ((1.0, 1.0), 0.95, (0.32, 14), 0.12, (0.7, 1.6, 0.0), (-0.008, 16), 0),
    "joy":     ((1.12, 1.05), 1.05, (0.0, 0), 0.1, (2.1, 2.4, 0.0), (0.045, 0), 0),   # wide open eyes, raised level brows, big open grin
    "joy_row": ((1.12, 1.05), 1.05, (0.0, 0), 0.1, (1.5, 2.3, 0.0), (0.045, 0), 0),   # v3: same open happy eyes/brows, calmer grin while rowing
    "tshock":  ((1.45, 1.25), 1.1, (-0.6, 0), 0.0, (3.0, 1.2, 0.35), (0.06, 0), 0),     # v3 thumbnail: very wide eyes with readable pupils, big O mouth
    "effort":  ((1.12, 1.05), 1.0, (0.0, 0), 0.1, (1.3, 2.4, 0.0), (0.03, 10), 0),     # v3: hard rowing: open eyes, slightly set brows, gritted wide grin
}
def face(c, kind, f):
    if MOCK: return
    es, pup, ul, ll, lip, brow, tears = EXPR[kind]
    P = c.P
    for s in ("R", "L"):
        sg = 1 if s == "R" else -1
        pkey(P[f"{s}_Eye"], f, scale=(c.eye_h*es[0], 1, es[1]), loc=(c.eye_dy, 0, 0))
        pkey(P[f"{s}_Upper_Eyelid"], f, loc=(ul[0], 0, 0), rot=(0, R(ul[1]), 0))
        pkey(P[f"{s}_Lower_Eyelid"], f, loc=(ll, 0, 0))
        b = c.brow[s]
        key(b, f, loc=(0, 0, brow[0] + 0.061*c.eye_h*(es[0]-1)/2), rot=(0, R(sg*brow[1]), 0))
        key(c.tear[s], f, scale=(1, 1, 1.0 if tears else 0.001), hide=not tears)
    pkey(P["Pupils_Position"], f, scale=(pup*c.pup[0], 1, pup*c.pup[1]))
    pkey(P["Lip"], f, scale=(lip[0]*c.lipb[0], 1, lip[1]*c.lipb[1]), loc=(lip[2], 0, 0))
def tear_stream(c, f0, f1, period=24):
    """looping tear drops: each slides from the lower eyelid down the cheek (accelerating), then drips off the chin"""
    for s in ("R", "L"):
        for i, d in enumerate(c.drops[s]):
            key(d, 1, hide=True, scale=0.001); key(d, f0-1, hide=True, scale=0.001); key(d, f0, hide=False)
            off = i*period//3 + (period//6 if s == "L" else 0)
            for f in range(f0, f1+1):
                u = ((f - f0 + off) % period)/period
                if u < 0.72:   # slide down the cheek
                    v = u/0.72; dz = -0.1*(v**1.5); dy = 0.0
                    sc_ = (1.0, 1.0, 0.85 + 0.35*v) if v > 0.06 else (0.5, 1.0, 0.5)
                else:          # drip off the chin and fall
                    v = (u-0.72)/0.28; dz = -0.1 - 0.32*v*v - 0.05*v; dy = -0.05*v
                    sc_ = (0.85*(1-0.5*v), 1.0, 1.0*(1-0.5*v))
                key(d, f, loc=(0, dy, dz), scale=sc_)
            key(d, f1+1, hide=True, scale=0.001)
def eyes(c, f, closed):
    pkey(c.P["Eye_Open"], f, loc=(2 if closed else 0, 0, 0))
def blink(c, f):
    pb = c.P["Eye_Open"]
    pkey(pb, f-1, loc=(0, 0, 0)); pkey(pb, f+1, loc=(2, 0, 0)); pkey(pb, f+2, loc=(2, 0, 0)); pkey(pb, f+4, loc=(0, 0, 0))
def blinks(c, start, end, every=(50, 84), seed=1, avoid=()):
    rnd = random.Random(seed); f = start + rnd.randint(12, 36)
    while f < end - 5:
        if not any(a-3 <= f <= b+3 for a, b in avoid): blink(c, f)
        f += rnd.randint(*every)
def look(c, f, x=0.0, z=0.0):  # pupils: x down+, z = character's right+
    pkey(c.P["Pupils_Position"], f, loc=(x, 0, z))

EXPR.update({
    "love":   ((1.15, 1.1), 1.35, (0.0, 0), 0.12, (1.4, 2.0, 0.0), (0.05, -6), 0),    # starry wide eyes, big pupils, soft open smile
    "shy":    ((1.0, 1.0), 1.1, (0.22, 0), 0.25, (0.7, 1.6, 0.0), (0.03, -10), 0),
    "oops":   ((1.05, 1.0), 0.9, (0.1, 0), 0.1, (0.6, 1.9, 0.0), (0.04, -12), 0),
    "giggle": ((1.0, 1.0), 1.0, (0.3, 0), 0.3, (1.3, 2.2, 0.0), (0.03, -8), 0),
})
