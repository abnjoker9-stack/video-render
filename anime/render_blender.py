"""Blender 4.3 cutout rig render: textured alpha planes parented to an empty hierarchy,
posed per frame from anim.py. Run: blender -b -noaudio -P anime/render_blender.py
env: FRAMES=0,12,24  SAMP=16 RX=1920 RY=1080 OUTDIR=frames"""
import bpy, os, sys, math, time
from mathutils import Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import anim as A

SAMP = int(os.environ.get("SAMP", "16")); RX = int(os.environ.get("RX", "1920")); RY = int(os.environ.get("RY", "1080"))
OUTDIR = os.path.abspath(os.environ.get("OUTDIR", "frames")); os.makedirs(OUTDIR, exist_ok=True)
FR = os.environ.get("FRAMES", "")
FRAMES = [int(x) for x in FR.split(",") if x.strip()] if FR else list(range(A.NFRAMES))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMP
sc.cycles.use_denoising = False
sc.cycles.use_adaptive_sampling = False
sc.cycles.max_bounces = 1; sc.cycles.diffuse_bounces = 0; sc.cycles.glossy_bounces = 0
sc.cycles.transmission_bounces = 0; sc.cycles.volume_bounces = 0
sc.cycles.transparent_max_bounces = 48
sc.cycles.filter_width = 1.0
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = RX, RY, 100
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
sc.render.film_transparent = False
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)

def embed(M):
    return Matrix(((M[0][0], 0, M[0][1], M[0][2]), (0, 1, 0, 0), (M[1][0], 0, M[1][1], M[1][2]), (0, 0, 0, 1)))

def tex_mat(name, path, strength=1.0):
    img = bpy.data.images.load(path); img.alpha_mode = "STRAIGHT"
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; t.interpolation = "Linear"; t.extension = "CLIP"
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs[1].default_value = strength
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mx = nt.nodes.new("ShaderNodeMixShader")
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(t.outputs[0], e.inputs[0]); nt.links.new(t.outputs[1], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(e.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs[0])
    return m, img

def plane(name, w, h, ox, oy, depth, mat, parent):
    verts = [(ox, depth, oy), (ox + w, depth, oy), (ox + w, depth, oy + h), (ox, depth, oy + h)]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], [(0, 1, 2, 3)]); me.update()
    uv = me.uv_layers.new(); 
    for li, (u, v) in zip(range(4), [(0, 1), (1, 1), (1, 0), (0, 0)]):
        uv.data[li].uv = (u, v)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    ob.parent = parent; ob.matrix_parent_inverse = Matrix.Identity(4)
    return ob

# --- frame-space root: px (x, y down) -> blender (x*0.01, z=-y*0.01)
FRAME = bpy.data.objects.new("FRAME", None); sc.collection.objects.link(FRAME)
FRAME.matrix_basis = Matrix(((0.01, 0, 0, 0), (0, 1, 0, 0), (0, 0, -0.01, 0), (0, 0, 0, 1)))

# --- joints as an empty hierarchy
EMP = {}
for k in A.ORDER:
    e = bpy.data.objects.new("J_" + k, None); e.empty_display_size = 20; sc.collection.objects.link(e)
    par = A.JOINTS[k][0]
    e.parent = FRAME if par is None else EMP[par]; e.matrix_parent_inverse = Matrix.Identity(4)
    EMP[k] = e

# --- parts
PART_OB = {}
for name, (jn, z) in A.PARTS.items():
    info = A.RIG["parts"][name]
    mat, img = tex_mat("M_" + name, os.path.join(HERE, "parts", info["file"]))
    w, h = info["size"]; ox, oy = info["off"]
    PART_OB[name] = plane("P_" + name, w, h, ox, oy, -0.05 * z, mat, EMP[jn])

# --- background (slightly oversized for camera shake) and contact shadow
bgm, _ = tex_mat("M_bg", os.path.join(HERE, "bg.png"))
plane("BG", 1920 * 1.06, 1080 * 1.06, -1920 * 0.03, -1080 * 0.03, 6.0, bgm, FRAME)
shm, _ = tex_mat("M_shadow", os.path.join(HERE, "shadow.png"))
SHADOW = plane("SHADOW", 1.0, 1.0, -0.5, -0.5, 4.0, shm, FRAME)
SHADOW.parent = None
SH_E = bpy.data.objects.new("SH_E", None); sc.collection.objects.link(SH_E); SH_E.parent = FRAME
SHADOW.parent = SH_E; SHADOW.matrix_parent_inverse = Matrix.Identity(4)

# --- lightning materials (color attribute 'it' carries intensity)
def bolt_mat(name, color, strength, alpha):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "it"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = color
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = strength
    mula = nt.nodes.new("ShaderNodeMath"); mula.operation = "MULTIPLY"; mula.inputs[1].default_value = alpha; mula.use_clamp = True
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mx = nt.nodes.new("ShaderNodeMixShader"); o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(at.outputs[0], sep.inputs[0]); nt.links.new(sep.outputs[0], mul.inputs[0]); nt.links.new(mul.outputs[0], e.inputs[1])
    nt.links.new(sep.outputs[0], mula.inputs[0]); nt.links.new(mula.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(e.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs[0])
    return m
M_GLOW = bolt_mat("M_glow", (1.0, 0.62, 0.08, 1), 3.0, 0.65)
M_CORE = bolt_mat("M_core", (1.0, 0.97, 0.80, 1), 9.0, 1.0)
M_SPARK = bolt_mat("M_spark", (1.0, 0.85, 0.35, 1), 6.0, 1.0)
BOLT_OB = {}
for nm, mat, d in (("GLOW", M_GLOW, -3.0), ("CORE", M_CORE, -3.2), ("SPARK", M_SPARK, -3.4)):
    me = bpy.data.meshes.new(nm); me.materials.append(mat)
    ob = bpy.data.objects.new(nm, me); sc.collection.objects.link(ob); ob.parent = FRAME
    ob.matrix_parent_inverse = Matrix.Identity(4); BOLT_OB[nm] = (ob, d)

def ribbon_mesh(nm, strips):
    ob, depth = BOLT_OB[nm]
    verts, faces, its = [], [], []
    for pts, w, it in strips:
        if len(pts) < 2 or w <= 0 or it <= 0: continue
        n = len(pts); base = len(verts)
        for i in range(n):
            a = pts[max(0, i - 1)]; b = pts[min(n - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L * w / 2, dx / L * w / 2
            taper = 1.0 if i < n - 1 else 0.35
            verts += [(pts[i][0] + nx * taper, depth, pts[i][1] + ny * taper), (pts[i][0] - nx * taper, depth, pts[i][1] - ny * taper)]
            its += [it, it]
        for i in range(n - 1):
            faces.append((base + 2 * i, base + 2 * i + 1, base + 2 * i + 3, base + 2 * i + 2))
    old = ob.data
    me = bpy.data.meshes.new(nm); me.from_pydata(verts, [], faces); me.update(); me.materials.append(old.materials[0])
    ca = me.color_attributes.new("it", "FLOAT_COLOR", "POINT")
    for i, v in enumerate(its):
        ca.data[i].color = (v, v, v, 1)
    ob.data = me; bpy.data.meshes.remove(old)

# --- white flash overlay
fm = bpy.data.materials.new("M_flash"); fm.use_nodes = True; nt = fm.node_tree; nt.nodes.clear()
fe = nt.nodes.new("ShaderNodeEmission"); fe.inputs[0].default_value = (1, 1, 0.94, 1); fe.inputs[1].default_value = 1.0
ftr = nt.nodes.new("ShaderNodeBsdfTransparent"); fmx = nt.nodes.new("ShaderNodeMixShader"); fo = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(ftr.outputs[0], fmx.inputs[1]); nt.links.new(fe.outputs[0], fmx.inputs[2]); nt.links.new(fmx.outputs[0], fo.inputs[0])
FLASH_FAC = fmx.inputs[0]
me = bpy.data.meshes.new("FLASH"); me.from_pydata([(-200, -8, -200), (2120, -8, -200), (2120, -8, 1280), (-200, -8, 1280)], [], [(0, 1, 2, 3)]); me.materials.append(fm)
FL = bpy.data.objects.new("FLASH", me); sc.collection.objects.link(FL); FL.parent = FRAME; FL.matrix_parent_inverse = Matrix.Identity(4)

# --- camera
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = 19.2; cd.clip_start = 0.1; cd.clip_end = 100
CAM = bpy.data.objects.new("cam", cd); sc.collection.objects.link(CAM); sc.camera = CAM
CAM.rotation_euler = (math.radians(90), 0, 0)

# --- compositor glow (only HDR lightning exceeds the threshold)
sc.use_nodes = True; ct = sc.node_tree; ct.nodes.clear()
rl = ct.nodes.new("CompositorNodeRLayers"); gl = ct.nodes.new("CompositorNodeGlare")
gl.glare_type = "FOG_GLOW"; gl.quality = "HIGH"; gl.threshold = 1.3; gl.size = 9; gl.mix = 0.15
comp = ct.nodes.new("CompositorNodeComposite")
ct.links.new(rl.outputs["Image"], gl.inputs["Image"]); ct.links.new(gl.outputs["Image"], comp.inputs["Image"])

# --- per-frame posing
def set_frame(f):
    J, ex = A.pose(f)
    loc = A.local_mats(J, ex)
    for k in A.ORDER:
        EMP[k].matrix_basis = embed(loc[k])
    for name, ob in PART_OB.items():
        ob.hide_render = not A.visible(name, ex)
    M = A.joint_mats(J, ex)
    bolts, sparks = A.effects(f, J, ex, M)
    ribbon_mesh("GLOW", [(p, w * 3.4, it) for p, w, it in bolts])
    ribbon_mesh("CORE", [(p, max(1.6, w), it) for p, w, it in bolts])
    ribbon_mesh("SPARK", [([p, q], 3.0, it) for p, q, it in sparks])
    FLASH_FAC.default_value = min(1.0, ex["flash"]) * 0.9
    FL.hide_render = ex["flash"] <= 0.001
    rt = ex["root"]; s = rt["scale"] / 0.6
    SH_E.matrix_basis = embed(A.mul(A.T(rt["x"], rt["ground"]), A.S(440 * s, 70 * s)))
    sx, sy = ex["shake"]
    CAM.location = (9.6 + sx * 0.01, -20.0, -5.4 - sy * 0.01)

t0 = time.time()
for f in FRAMES:
    set_frame(f)
    sc.frame_set(f)
    sc.render.filepath = os.path.join(OUTDIR, "%04d.png" % f)
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print("FRAME %d %.1fs" % (f, time.time() - t1), flush=True)
print("DONE %d frames %.1fs" % (len(FRAMES), time.time() - t0))
