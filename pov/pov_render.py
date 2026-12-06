# Blender 4.3 scene + per-frame render for the POV "glowing hands" clip.
# run: blender -b -noaudio -P pov/pov_render.py   (env: FRAMES, SAMP, RX, RY)
import bpy, os, sys, math
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pov_motion as M

SAMP = int(os.environ.get('SAMP', '24'))
RX = int(os.environ.get('RX', '1920')); RY = int(os.environ.get('RY', '1080'))
FRAMES = [int(x) for x in os.environ.get('FRAMES', '150').split(',') if x.strip()]
OUT = os.environ.get('OUTDIR', os.path.join(os.getcwd(), 'frames'))
EXPO = float(os.environ.get('EXPO', '0.0'))
os.makedirs(OUT, exist_ok=True)

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c)

# ------------------------------------------------------------------ reset
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
cy = sc.cycles; cy.device = 'CPU'; cy.samples = SAMP; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02
cy.max_bounces = 1; cy.diffuse_bounces = 0; cy.glossy_bounces = 0; cy.transmission_bounces = 0; cy.volume_bounces = 0
cy.transparent_max_bounces = 16; cy.use_denoising = True
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
cy.seed = 7; cy.caustics_reflective = False; cy.caustics_refractive = False
sc.render.resolution_x = RX; sc.render.resolution_y = RY; sc.render.resolution_percentage = 100
sc.render.fps = M.FPS
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'; sc.view_settings.exposure = EXPO
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'
sc.render.film_transparent = False
world = bpy.data.worlds.new('W'); sc.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.002, 0.003, 0.006, 1)

# ------------------------------------------------------------------ node helpers
def node(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items(): setattr(n, k, v)
    return n

def link(nt, a, b): nt.links.new(a, b)

def _in(nt, n, i, v):
    if v is None: return
    if isinstance(v, (int, float)): n.inputs[i].default_value = v
    elif isinstance(v, tuple): n.inputs[i].default_value = v
    else: nt.links.new(v, n.inputs[i])

def mth(nt, op, a, b=None, c=None, clamp=False):
    n = node(nt, 'ShaderNodeMath', operation=op, use_clamp=clamp)
    _in(nt, n, 0, a); _in(nt, n, 1, b); _in(nt, n, 2, c)
    return n.outputs[0]

def vm(nt, op, a, b=None, out=0):
    n = node(nt, 'ShaderNodeVectorMath', operation=op)
    _in(nt, n, 0, a); _in(nt, n, 1, b)
    return n.outputs[out]

def vscale(nt, a, s):
    n = node(nt, 'ShaderNodeVectorMath', operation='SCALE'); _in(nt, n, 0, a); _in(nt, n, 3, s); return n.outputs[0]

def comb(nt, x, y, z):
    n = node(nt, 'ShaderNodeCombineXYZ'); _in(nt, n, 0, x); _in(nt, n, 1, y); _in(nt, n, 2, z); return n.outputs[0]

def sep(nt, v):
    n = node(nt, 'ShaderNodeSeparateXYZ'); link(nt, v, n.inputs[0]); return n.outputs[0], n.outputs[1], n.outputs[2]

def val(nt, name, v=0.0):
    n = node(nt, 'ShaderNodeValue', name=name, label=name); n.outputs[0].default_value = v; return n.outputs[0]

def gt(nt, a, e): return mth(nt, 'GREATER_THAN', a, e)

# ------------------------------------------------------------------ empties for point lights
def empty(name, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = loc; return o
E = {k: empty('E_' + k) for k in ('glowR', 'glowL', 'phone', 'lamp', 'burst')}
E['phone'].location = Vector(M.PHONE0) + Vector((-0.04, 0.02, 0.08))
E['lamp'].location = Vector(M.LAMP0) + Vector((0.14, -0.1, 0.36))

# ------------------------------------------------------------------ shared lighting group
LG = bpy.data.node_groups.new('ToonLight', 'ShaderNodeTree')
LG.interface.new_socket('Base', in_out='INPUT', socket_type='NodeSocketColor')
LG.interface.new_socket('Rim', in_out='INPUT', socket_type='NodeSocketFloat')
LG.interface.new_socket('Fill', in_out='INPUT', socket_type='NodeSocketFloat')
LG.interface.new_socket('Emit', in_out='INPUT', socket_type='NodeSocketColor')
LG.interface.new_socket('Color', in_out='OUTPUT', socket_type='NodeSocketColor')
def build_light_group():
    nt = LG
    gi = node(nt, 'NodeGroupInput'); go = node(nt, 'NodeGroupOutput')
    geo = node(nt, 'ShaderNodeNewGeometry')
    Nn = geo.outputs['Normal']; Pp = geo.outputs['Position']; Ii = geo.outputs['Incoming']
    T = val(nt, 'T', 0.0)
    acc = None
    def add(c):
        nonlocal acc
        acc = c if acc is None else vm(nt, 'ADD', acc, c)
    # ambient * AO
    ao = node(nt, 'ShaderNodeAmbientOcclusion', samples=8); ao.inputs['Distance'].default_value = 0.35
    aof = mth(nt, 'ADD', 0.35, mth(nt, 'MULTIPLY', ao.outputs['AO'], 0.65))
    add(vscale(nt, (0.06, 0.07, 0.12), mth(nt, 'MULTIPLY', aof, val(nt, 'I_amb', 1.0))))
    # camera fill (soft front light), stepped
    ndv = vm(nt, 'DOT_PRODUCT', Nn, Ii, out=1)
    tone = mth(nt, 'ADD', mth(nt, 'MULTIPLY', gt(nt, ndv, 0.15), 0.55), mth(nt, 'MULTIPLY', gt(nt, ndv, 0.55), 0.45))
    add(vscale(nt, (0.12, 0.13, 0.18), mth(nt, 'MULTIPLY', mth(nt, 'MULTIPLY', tone, gi.outputs['Fill']), mth(nt, 'MULTIPLY', aof, val(nt, 'I_fill', 1.0)))))
    # moonlight through the window with mullion shadows and moving rain shadows
    l = Vector((0.12, 1.0, 0.62)).normalized()
    px, py, pz = sep(nt, Pp)
    s = mth(nt, 'DIVIDE', mth(nt, 'SUBTRACT', M.WIN_Y, py), l.y)
    hx = mth(nt, 'ADD', px, mth(nt, 'MULTIPLY', s, l.x)); hz = mth(nt, 'ADD', pz, mth(nt, 'MULTIPLY', s, l.z))
    ax = mth(nt, 'ABSOLUTE', hx); az = mth(nt, 'ABSOLUTE', mth(nt, 'SUBTRACT', hz, 1.55))
    inside = mth(nt, 'MULTIPLY', mth(nt, 'LESS_THAN', ax, 0.74), mth(nt, 'LESS_THAN', az, 0.60))
    inside = mth(nt, 'MULTIPLY', inside, gt(nt, ax, 0.035))
    inside = mth(nt, 'MULTIPLY', inside, gt(nt, mth(nt, 'ABSOLUTE', mth(nt, 'SUBTRACT', hz, 1.86)), 0.03))
    inside = mth(nt, 'MULTIPLY', inside, mth(nt, 'LESS_THAN', py, M.WIN_Y - 0.08))
    nz = node(nt, 'ShaderNodeTexNoise', noise_dimensions='3D'); nz.inputs['Scale'].default_value = 3.0; nz.inputs['Detail'].default_value = 3
    link(nt, comb(nt, mth(nt, 'MULTIPLY', hx, 6.0), mth(nt, 'ADD', mth(nt, 'MULTIPLY', hz, 1.2), mth(nt, 'MULTIPLY', T, 0.9)), mth(nt, 'MULTIPLY', T, 0.2)), nz.inputs['Vector'])
    rainf = mth(nt, 'ADD', 0.55, mth(nt, 'MULTIPLY', nz.outputs['Fac'], 0.75))
    ndl = vm(nt, 'DOT_PRODUCT', Nn, tuple(l), out=1)
    mtone = mth(nt, 'ADD', mth(nt, 'MULTIPLY', gt(nt, ndl, 0.0), 0.6), mth(nt, 'MULTIPLY', gt(nt, ndl, 0.4), 0.4))
    mi = mth(nt, 'MULTIPLY', mth(nt, 'MULTIPLY', inside, mtone), mth(nt, 'MULTIPLY', rainf, val(nt, 'I_moon', 1.0)))
    add(vscale(nt, (0.35, 0.5, 0.8), mi))
    # general soft moon from window direction (no shadow) so forms read everywhere
    add(vscale(nt, (0.06, 0.09, 0.15), mth(nt, 'MULTIPLY', mtone, val(nt, 'I_moon2', 1.0))))
    # point lights
    def plight(key, col, radius, wrap=0.2):
        tc = node(nt, 'ShaderNodeTexCoord'); tc.object = E[key]
        D = tc.outputs['Object']
        dist = vm(nt, 'LENGTH', D, out=1)
        Ld = vscale(nt, vm(nt, 'NORMALIZE', D), -1.0)
        nd = vm(nt, 'DOT_PRODUCT', Nn, Ld, out=1)
        tn = mth(nt, 'ADD', wrap, mth(nt, 'ADD', mth(nt, 'MULTIPLY', gt(nt, nd, -0.1), 0.45 - wrap * 0.5), mth(nt, 'MULTIPLY', gt(nt, nd, 0.45), 0.55 - wrap * 0.5)))
        q = mth(nt, 'DIVIDE', dist, radius)
        att = mth(nt, 'DIVIDE', 1.0, mth(nt, 'ADD', 1.0, mth(nt, 'MULTIPLY', q, q)))
        k = mth(nt, 'MULTIPLY', mth(nt, 'MULTIPLY', tn, att), val(nt, 'I_' + key, 0.0))
        add(vscale(nt, col, k))
    plight('glowR', (0.25, 0.85, 1.0), 0.16)
    plight('glowL', (0.25, 0.85, 1.0), 0.16)
    plight('phone', (0.45, 0.65, 1.0), 0.30, wrap=0.1)
    plight('lamp', (1.0, 0.62, 0.32), 0.55, wrap=0.1)
    plight('burst', (0.55, 0.9, 1.0), 0.9, wrap=0.3)
    add(vscale(nt, (0.5, 0.8, 1.0), val(nt, 'I_flash', 0.0)))
    lit = vm(nt, 'MULTIPLY', gi.outputs['Base'], acc)
    # rim
    lw = node(nt, 'ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
    rim = mth(nt, 'MULTIPLY', gt(nt, lw.outputs['Facing'], 0.70), mth(nt, 'MULTIPLY', gi.outputs['Rim'], val(nt, 'I_rim', 0.2)))
    out = vm(nt, 'ADD', lit, vscale(nt, (0.3, 0.85, 1.0), rim))
    out = vm(nt, 'ADD', out, gi.outputs['Emit'])
    link(nt, out, go.inputs['Color'])
build_light_group()

def setL(name, v):
    LG.nodes[name].outputs[0].default_value = v

def toon(name, base=(0.5, 0.5, 0.5), rim=0.4, fill=1.0, emit=(0, 0, 0), base_fn=None, emit_fn=None, alpha_fn=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    g = node(nt, 'ShaderNodeGroup'); g.node_tree = LG
    if base_fn: link(nt, base_fn(nt), g.inputs['Base'])
    else: g.inputs['Base'].default_value = (*base, 1)
    g.inputs['Rim'].default_value = rim; g.inputs['Fill'].default_value = fill
    if emit_fn: link(nt, emit_fn(nt), g.inputs['Emit'])
    else: g.inputs['Emit'].default_value = (*emit, 1)
    em = node(nt, 'ShaderNodeEmission'); link(nt, g.outputs['Color'], em.inputs['Color'])
    o = node(nt, 'ShaderNodeOutputMaterial')
    if alpha_fn:
        tr = node(nt, 'ShaderNodeBsdfTransparent'); mx = node(nt, 'ShaderNodeMixShader')
        link(nt, alpha_fn(nt), mx.inputs[0]); link(nt, tr.outputs[0], mx.inputs[1]); link(nt, em.outputs[0], mx.inputs[2])
        link(nt, mx.outputs[0], o.inputs['Surface'])
    else:
        link(nt, em.outputs[0], o.inputs['Surface'])
    return m

def flat_emit(name, col, strength=1.0, alpha_fn=None, col_fn=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    em = node(nt, 'ShaderNodeEmission'); em.inputs['Strength'].default_value = strength
    if col_fn: link(nt, col_fn(nt), em.inputs['Color'])
    else: em.inputs['Color'].default_value = (*col, 1)
    o = node(nt, 'ShaderNodeOutputMaterial')
    if alpha_fn:
        tr = node(nt, 'ShaderNodeBsdfTransparent'); mx = node(nt, 'ShaderNodeMixShader')
        link(nt, alpha_fn(nt), mx.inputs[0]); link(nt, tr.outputs[0], mx.inputs[1]); link(nt, em.outputs[0], mx.inputs[2])
        link(nt, mx.outputs[0], o.inputs['Surface'])
    else: link(nt, em.outputs[0], o.inputs['Surface'])
    return m

# outline (inverted hull) material
OUTL = bpy.data.materials.new('outline'); OUTL.use_nodes = True
def _outline():
    nt = OUTL.node_tree; nt.nodes.clear()
    geo = node(nt, 'ShaderNodeNewGeometry'); em = node(nt, 'ShaderNodeEmission'); em.inputs['Color'].default_value = (0.006, 0.008, 0.018, 1)
    tr = node(nt, 'ShaderNodeBsdfTransparent'); mx = node(nt, 'ShaderNodeMixShader'); o = node(nt, 'ShaderNodeOutputMaterial')
    link(nt, geo.outputs['Backfacing'], mx.inputs[0]); link(nt, em.outputs[0], mx.inputs[1]); link(nt, tr.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], o.inputs['Surface'])
_outline()

def add_outline(obj, thick):
    obj.data.materials.append(OUTL)
    md = obj.modifiers.new('outline', 'SOLIDIFY'); md.thickness = thick; md.offset = 1.0; md.use_flip_normals = True
    md.use_rim = False; md.material_offset = len(obj.data.materials) - 1
    md.use_even_offset = False

# ------------------------------------------------------------------ mesh helpers
def mesh_obj(name, V, F, mat=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F]); me.update()
    if smooth: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o

def box(name, x0, x1, y0, y1, z0, z1, mat, outline=0.0, bevel=0.0):
    V = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = mesh_obj(name, V, F, mat)
    if bevel > 0:
        b = o.modifiers.new('bev', 'BEVEL'); b.width = bevel; b.segments = 2
    if outline > 0: add_outline(o, outline)
    return o

def lathe(name, prof, mat, n=40, smooth=True):
    """prof: list of (r,z); returns object around local z"""
    V = []; F = []
    for (r, z) in prof:
        for k in range(n):
            a = 2 * math.pi * k / n; V.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(len(prof) - 1):
        for k in range(n):
            a = i * n + k; b = i * n + (k + 1) % n; F.append((a, b, b + n, a + n))
    return mesh_obj(name, V, F, mat, smooth)

def grid_obj(name, nx, ny, fn, mat, smooth=True):
    V = []; F = []
    for j in range(ny + 1):
        for i in range(nx + 1): V.append(fn(i / nx, j / ny))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i; F.append((a, a + 1, a + nx + 2, a + nx + 1))
    return mesh_obj(name, V, F, mat, smooth)

# ------------------------------------------------------------------ materials
def wood_fn(c1, c2, scale=6.0, vec_scale=(1, 1, 1)):
    def f(nt):
        tc = node(nt, 'ShaderNodeTexCoord')
        mp = node(nt, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = vec_scale; link(nt, tc.outputs['Object'], mp.inputs['Vector'])
        w = node(nt, 'ShaderNodeTexWave', wave_type='BANDS', bands_direction='X'); w.inputs['Scale'].default_value = scale
        w.inputs['Distortion'].default_value = 6.0; w.inputs['Detail'].default_value = 3
        link(nt, mp.outputs['Vector'], w.inputs['Vector'])
        r = node(nt, 'ShaderNodeValToRGB'); r.color_ramp.interpolation = 'CONSTANT'
        r.color_ramp.elements[0].color = (*c1, 1); r.color_ramp.elements[1].position = 0.6; r.color_ramp.elements[1].color = (*c2, 1)
        link(nt, w.outputs['Fac'], r.inputs['Fac']); return r.outputs['Color']
    return f

def noise_tint(c1, c2, scale=4.0):
    def f(nt):
        nz = node(nt, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 4
        tc = node(nt, 'ShaderNodeTexCoord'); link(nt, tc.outputs['Object'], nz.inputs['Vector'])
        r = node(nt, 'ShaderNodeValToRGB'); r.color_ramp.elements[0].position = 0.35; r.color_ramp.elements[0].color = (*c1, 1)
        r.color_ramp.elements[1].position = 0.65; r.color_ramp.elements[1].color = (*c2, 1)
        link(nt, nz.outputs['Fac'], r.inputs['Fac']); return r.outputs['Color']
    return f

MAT = {}
MAT['wall'] = toon('wall', base_fn=noise_tint(lin('#3c5560'), lin('#33495a'), 2.5), rim=0.0)
MAT['ceil'] = toon('ceil', base=lin('#2c3a48'), rim=0.0)
MAT['floor'] = toon('floor', base_fn=wood_fn(lin('#4a3426'), lin('#3c2a20'), 3.0, (1, 0.15, 1)), rim=0.0)
MAT['wood'] = toon('wood', base_fn=wood_fn(lin('#7a5a3e'), lin('#664a33'), 4.0, (1, 0.2, 1)), rim=0.3)
MAT['wood_d'] = toon('wood_d', base_fn=wood_fn(lin('#5a3f2c'), lin('#4c3424'), 4.0, (0.2, 1, 1)), rim=0.2)
MAT['sheet'] = toon('sheet', base=lin('#c9ccd8'), rim=0.2)
MAT['blanket'] = toon('blanket', base_fn=noise_tint(lin('#6e6450'), lin('#5d5444'), 9.0), rim=0.3)
MAT['pillow'] = toon('pillow', base=lin('#d5d6e0'), rim=0.3)
MAT['sleeve'] = toon('sleeve', base=lin('#3a4260'), rim=0.7, fill=1.6)
MAT['cup'] = toon('cup', base=lin('#dfe3ea'), rim=0.8, fill=1.3)
MAT['tea'] = toon('tea', base=lin('#4a2a18'), rim=0.0)
MAT['paper'] = toon('paper', base=lin('#d9d4c4'), rim=0.3)
MAT['lampm'] = toon('lampm', base=lin('#2f3a44'), rim=0.5)
MAT['phone'] = toon('phone', base=lin('#15181f'), rim=0.6)
MAT['metal'] = toon('metal', base=lin('#8a919c'), rim=0.5)
BOOKC = [lin('#3d7a78'), lin('#7a3d48'), lin('#3e5a8a'), lin('#8a7a3e'), lin('#4f7a3d'), lin('#6a4a8a')]
MAT['books'] = [toon('book%d' % i, base=c, rim=0.5, fill=1.2) for i, c in enumerate(BOOKC)]

# ------------------------------------------------------------------ room
B = M.BED; D = M.DESK; WY = M.WIN_Y
box('floor', -1.55, 1.45, -1.35, WY + 0.1, -0.05, 0.0, MAT['floor'])
box('ceil', -1.55, 1.45, -1.35, WY + 0.1, 2.6, 2.65, MAT['ceil'])
box('wallL', -1.6, -1.55, -1.35, WY, 0, 2.6, MAT['wall'])
box('wallR', 1.45, 1.5, -1.35, WY, 0, 2.6, MAT['wall'])
box('wallB', -1.55, 1.45, -1.4, -1.35, 0, 2.6, MAT['wall'])
# window wall with opening x -0.8..0.8, z 0.92..2.2
for nm, a in (('wwL', (-1.55, -0.8, 0, 2.6)), ('wwR', (0.8, 1.45, 0, 2.6)), ('wwB', (-0.8, 0.8, 0, 0.92)), ('wwT', (-0.8, 0.8, 2.2, 2.6))):
    box(nm, a[0], a[1], WY, WY + 0.12, a[2], a[3], MAT['wall'])
box('skirt', -1.55, 1.45, WY - 0.015, WY, 0, 0.09, MAT['wood_d'])
# window frame (wood) & mullions
fw = 0.05
for nm, a in (('fL', (-0.8, -0.8 + fw, 0.92, 2.2)), ('fR', (0.8 - fw, 0.8, 0.92, 2.2)), ('fB', (-0.8, 0.8, 0.92, 0.92 + fw)), ('fT', (-0.8, 0.8, 2.2 - fw, 2.2)),
              ('fM', (-0.028, 0.028, 0.92, 2.2)), ('fH', (-0.8, 0.8, 1.83, 1.89))):
    box(nm, a[0], a[1], WY + 0.02, WY + 0.08, a[2], a[3], MAT['wood_d'], outline=0.004)
box('sill', -0.88, 0.88, WY - 0.09, WY + 0.02, 0.88, 0.92, MAT['wood_d'], outline=0.004)
box('handle', -0.07, -0.045, WY + 0.0, WY + 0.02, 1.45, 1.6, MAT['metal'])

# glass with rain + cracks
def glass_material():
    m = bpy.data.materials.new('glass'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    tc = node(nt, 'ShaderNodeTexCoord'); T = val(nt, 'T', 0.0); CR = val(nt, 'CRACK', 0.0); LF = val(nt, 'LFLASH', 0.0)
    x, y, z = sep(nt, tc.outputs['Object'])
    # static droplets
    v1 = node(nt, 'ShaderNodeTexVoronoi', voronoi_dimensions='2D'); v1.inputs['Scale'].default_value = 55
    link(nt, comb(nt, x, z, 0), v1.inputs['Vector'])
    drop = mth(nt, 'LESS_THAN', v1.outputs['Distance'], 0.16)
    # running streaks (moving down)
    v2 = node(nt, 'ShaderNodeTexVoronoi', voronoi_dimensions='2D'); v2.inputs['Scale'].default_value = 9
    link(nt, comb(nt, mth(nt, 'MULTIPLY', x, 3.0), mth(nt, 'ADD', mth(nt, 'MULTIPLY', z, 0.35), mth(nt, 'MULTIPLY', T, 0.25)), 0), v2.inputs['Vector'])
    streak = mth(nt, 'LESS_THAN', v2.outputs['Distance'], 0.07)
    rain = mth(nt, 'ADD', mth(nt, 'MULTIPLY', drop, 0.18), mth(nt, 'MULTIPLY', streak, 0.32))
    # cracks from impact point (0.15, 1.55)
    v3 = node(nt, 'ShaderNodeTexVoronoi', voronoi_dimensions='2D', feature='DISTANCE_TO_EDGE'); v3.inputs['Scale'].default_value = 7
    nz = node(nt, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 6
    link(nt, tc.outputs['Object'], nz.inputs['Vector'])
    dv = vm(nt, 'ADD', comb(nt, x, z, 0), vscale(nt, nz.outputs['Color'], 0.08))
    link(nt, dv, v3.inputs['Vector'])
    dx = mth(nt, 'SUBTRACT', x, 0.12); dz = mth(nt, 'SUBTRACT', z, 1.55)
    rr = mth(nt, 'SQRT', mth(nt, 'ADD', mth(nt, 'MULTIPLY', dx, dx), mth(nt, 'MULTIPLY', dz, dz)))
    reveal = mth(nt, 'LESS_THAN', rr, mth(nt, 'MULTIPLY', CR, 1.1))
    line = mth(nt, 'LESS_THAN', v3.outputs['Distance'], mth(nt, 'ADD', 0.006, mth(nt, 'MULTIPLY', mth(nt, 'SUBTRACT', 1.0, mth(nt, 'MINIMUM', mth(nt, 'MULTIPLY', rr, 1.6), 1.0)), 0.02)))
    # radial cracks
    ang = mth(nt, 'ARCTAN2', dz, dx)
    rad = mth(nt, 'LESS_THAN', mth(nt, 'ABSOLUTE', mth(nt, 'SINE', mth(nt, 'MULTIPLY', ang, 7.0))), mth(nt, 'MULTIPLY', 0.05, mth(nt, 'SUBTRACT', 1.3, rr)))
    crack = mth(nt, 'MULTIPLY', reveal, mth(nt, 'MAXIMUM', line, rad))
    a = mth(nt, 'ADD', mth(nt, 'ADD', 0.06, rain), mth(nt, 'MULTIPLY', crack, 0.9), clamp=True)
    col = vm(nt, 'ADD', vscale(nt, (0.35, 0.5, 0.7), mth(nt, 'ADD', 1.0, mth(nt, 'MULTIPLY', LF, 3.0))), vscale(nt, (0.6, 0.9, 1.0), mth(nt, 'MULTIPLY', crack, 1.5)))
    em = node(nt, 'ShaderNodeEmission'); link(nt, col, em.inputs['Color'])
    tr = node(nt, 'ShaderNodeBsdfTransparent'); mx = node(nt, 'ShaderNodeMixShader'); o = node(nt, 'ShaderNodeOutputMaterial')
    link(nt, a, mx.inputs[0]); link(nt, tr.outputs[0], mx.inputs[1]); link(nt, em.outputs[0], mx.inputs[2]); link(nt, mx.outputs[0], o.inputs['Surface'])
    return m
MAT['glass'] = glass_material()
glass = box('glass', -0.78, 0.78, WY + 0.045, WY + 0.05, 0.93, 2.19, MAT['glass'])

# city backdrop (procedural image, float so lights bokeh)
def city_image(W=1024, H=512, seed=4):
    r = np.random.RandomState(seed)
    img = np.zeros((H, W, 3), np.float32)
    yy = np.linspace(0, 1, H)[:, None]
    sky = np.array([0.006, 0.010, 0.03]) * (1 - yy) + np.array([0.03, 0.045, 0.09]) * yy
    img[:] = sky[:, None, :] if sky.ndim == 2 else sky
    img[:] = (np.array([0.008, 0.012, 0.035])[None, None, :] * (1 - yy[:, :, None]) + np.array([0.04, 0.06, 0.11])[None, None, :] * yy[:, :, None])
    # rows: y=0 is bottom in blender images
    for layer, (base, hmin, hmax, col, dens) in enumerate([(0.0, 0.25, 0.65, (0.025, 0.035, 0.06), 0.05), (0.0, 0.1, 0.45, (0.014, 0.02, 0.035), 0.09)]):
        x = 0
        while x < W:
            w = r.randint(40, 120); h = int(H * r.uniform(hmin, hmax))
            img[:h, x:x + w] = col
            # windows
            for wy in range(12, h - 8, 14):
                for wx in range(x + 6, x + w - 6, 12):
                    if r.rand() < dens * 3:
                        c = [(2.2, 1.4, 0.6), (1.8, 1.6, 1.1), (0.6, 1.4, 2.0)][r.randint(0, 3)]
                        img[wy:wy + 6, wx:wx + 5] = np.array(c) * r.uniform(0.4, 1.2)
            x += w + r.randint(-10, 8)
    # street lights
    for i in range(40):
        cx = r.randint(0, W); cy = r.randint(5, 80); rad = r.randint(2, 4)
        img[max(cy - rad, 0):cy + rad, max(cx - rad, 0):cx + rad] = np.array([3.0, 2.0, 0.9]) * r.uniform(0.5, 1.2)
    # soft blur
    for _ in range(3):
        img = (img + np.roll(img, 1, 0) + np.roll(img, -1, 0) + np.roll(img, 1, 1) + np.roll(img, -1, 1)) / 5
    rgba = np.concatenate([img, np.ones((H, W, 1), np.float32)], 2)
    im = bpy.data.images.new('city', W, H, alpha=False, float_buffer=True)
    im.pixels.foreach_set(rgba.ravel())
    return im
CITY = city_image()
def city_mat():
    m = bpy.data.materials.new('city'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    tc = node(nt, 'ShaderNodeTexCoord'); ti = node(nt, 'ShaderNodeTexImage'); ti.image = CITY; ti.extension = 'EXTEND'
    link(nt, tc.outputs['UV'], ti.inputs['Vector'])
    LF = val(nt, 'LFLASH', 0.0)
    em = node(nt, 'ShaderNodeEmission'); link(nt, vm(nt, 'ADD', ti.outputs['Color'], vscale(nt, (0.25, 0.35, 0.6), LF)), em.inputs['Color'])
    o = node(nt, 'ShaderNodeOutputMaterial'); link(nt, em.outputs[0], o.inputs['Surface']); return m
MAT['city'] = city_mat()
cme = bpy.data.meshes.new('cityp'); cme.from_pydata([(-6, 0, -2.5), (6, 0, -2.5), (6, 0, 4.5), (-6, 0, 4.5)], [], [(0, 1, 2, 3)])
cme.uv_layers.new(); uv = cme.uv_layers[0].data
for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv[i].uv = c
city = bpy.data.objects.new('city', cme); sc.collection.objects.link(city); cme.materials.append(MAT['city']); city.location = (0, WY + 6.0, 0)
# falling rain outside
def rain_mat():
    m = bpy.data.materials.new('rainout'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    tc = node(nt, 'ShaderNodeTexCoord'); T = val(nt, 'T', 0.0); x, y, z = sep(nt, tc.outputs['Object'])
    v = node(nt, 'ShaderNodeTexVoronoi', voronoi_dimensions='2D'); v.inputs['Scale'].default_value = 14
    link(nt, comb(nt, mth(nt, 'MULTIPLY', x, 6.0), mth(nt, 'ADD', mth(nt, 'MULTIPLY', z, 0.25), mth(nt, 'MULTIPLY', T, 2.2)), 0), v.inputs['Vector'])
    a = mth(nt, 'MULTIPLY', mth(nt, 'LESS_THAN', v.outputs['Distance'], 0.05), 0.35)
    em = node(nt, 'ShaderNodeEmission'); em.inputs['Color'].default_value = (0.35, 0.45, 0.6, 1)
    tr = node(nt, 'ShaderNodeBsdfTransparent'); mx = node(nt, 'ShaderNodeMixShader'); o = node(nt, 'ShaderNodeOutputMaterial')
    link(nt, a, mx.inputs[0]); link(nt, tr.outputs[0], mx.inputs[1]); link(nt, em.outputs[0], mx.inputs[2]); link(nt, mx.outputs[0], o.inputs['Surface'])
    return m
MAT['rainout'] = rain_mat()
for k, dy in enumerate((0.4, 1.3)):
    rme = bpy.data.meshes.new('rain%d' % k); rme.from_pydata([(-2, 0, -0.5), (2, 0, -0.5), (2, 0, 3.5), (-2, 0, 3.5)], [], [(0, 1, 2, 3)])
    ro = bpy.data.objects.new('rain%d' % k, rme); sc.collection.objects.link(ro); rme.materials.append(MAT['rainout']); ro.location = (0.3 * k, WY + dy, 0)

# bed
box('bedframe', B['x0'] - 0.04, B['x1'] + 0.04, B['y0'] - 0.04, B['y1'] + 0.04, 0.12, 0.32, MAT['wood_d'], outline=0.004)
box('mattress', B['x0'], B['x1'], B['y0'], B['y1'], 0.32, B['top'], MAT['sheet'], bevel=0.03)
box('headboard', B['x0'] - 0.05, B['x1'] + 0.05, B['y0'] - 0.07, B['y0'] - 0.03, 0.12, 1.0, MAT['wood_d'], outline=0.004)
box('footboard', B['x0'] - 0.05, B['x1'] + 0.05, B['y1'] + 0.03, B['y1'] + 0.07, 0.12, 0.66, MAT['wood_d'], outline=0.004)
pl = box('pillow', -0.18, 0.56, B['y0'] + 0.02, B['y0'] + 0.38, B['top'], B['top'] + 0.14, MAT['pillow'])
sub = pl.modifiers.new('s', 'SUBSURF'); sub.levels = 3; sub.render_levels = 3
def blanket_fn(u, v):
    x = B['x0'] - 0.06 + u * (B['x1'] - B['x0'] + 0.12); y = -0.32 + v * (B['y1'] + 0.32 + 0.02)
    leg = 0.10 * math.exp(-((x - 0.09) / 0.09) ** 2) + 0.10 * math.exp(-((x - 0.31) / 0.09) ** 2)
    leg *= min(1.0, (B['y1'] - y) / 0.15 + 0.2) if y < B['y1'] else 0
    fold = 0.012 * math.sin(x * 23 + y * 7) + 0.008 * math.sin(y * 31 - x * 5) + 0.015 * math.sin(x * 9 - y * 13)
    z = B['top'] + 0.03 + leg + fold
    edge = 0.0
    if x < B['x0'] + 0.02: edge = (B['x0'] + 0.02 - x) / 0.06
    if x > B['x1'] - 0.02: edge = (x - B['x1'] + 0.02) / 0.06
    z -= edge * 0.25
    hip = 0.08 * math.exp(-((y + 0.25) / 0.1) ** 2) * math.exp(-((x - 0.2) / 0.25) ** 2)
    return (x, y, z + hip)
bl = grid_obj('blanket', 70, 60, blanket_fn, MAT['blanket'])
bl.modifiers.new('sol', 'SOLIDIFY').thickness = 0.02
add_outline(bl, 0.004)
# nightstand + phone
NS = M.NIGHT
box('nightstand', NS['x0'], NS['x1'], NS['y0'], NS['y1'], 0.0, NS['top'], MAT['wood'], outline=0.004)
# desk
box('desktop', D['x0'], D['x1'], D['y0'], D['y1'], D['top'] - 0.035, D['top'], MAT['wood'], outline=0.004)
for lx, ly in ((D['x0'] + 0.04, D['y0'] + 0.04), (D['x1'] - 0.04, D['y0'] + 0.04), (D['x0'] + 0.04, D['y1'] - 0.04), (D['x1'] - 0.04, D['y1'] - 0.04)):
    box('leg', lx - 0.025, lx + 0.025, ly - 0.025, ly + 0.025, 0, D['top'] - 0.035, MAT['wood_d'], outline=0.003)
box('drawer', D['x1'] - 0.42, D['x1'] - 0.02, D['y0'] + 0.02, D['y0'] + 0.5, D['top'] - 0.2, D['top'] - 0.035, MAT['wood_d'], outline=0.003)
# static stuff on desk + shelf
box('stack1', -1.2, -1.02, 0.80, 1.0, D['top'], D['top'] + 0.035, MAT['books'][3], outline=0.003)
box('stack2', -1.19, -1.03, 0.81, 0.99, D['top'] + 0.035, D['top'] + 0.065, MAT['books'][4], outline=0.003)
box('paper1', -0.95, -0.72, -0.12, 0.10, D['top'], D['top'] + 0.002, MAT['paper'])
pc = lathe('pencup', [(0.0, 0), (0.035, 0), (0.035, 0.1), (0.031, 0.1), (0.031, 0.005)], MAT['metal'], 24); pc.location = (-1.18, -0.05, D['top'])
for k in range(4):
    pen = box('pen%d' % k, -0.004, 0.004, -0.004, 0.004, 0, 0.16, MAT['books'][k], outline=0.0)
    pen.location = (-1.18 + 0.01 * math.cos(k * 1.7), -0.05 + 0.01 * math.sin(k * 1.7), D['top'] + 0.01); pen.rotation_euler = (0.15 * math.cos(k * 2.1), 0.15 * math.sin(k * 2.1), 0)
box('shelf', -1.55, -1.33, 0.1, 1.0, 1.35, 1.38, MAT['wood_d'], outline=0.004)
x0 = 0.12
for k in range(9):
    w = 0.025 + 0.015 * ((k * 7) % 3); h = 0.18 + 0.04 * ((k * 5) % 3)
    box('sb%d' % k, -1.53, -1.36, x0, x0 + w, 1.38, 1.38 + h, MAT['books'][k % 6], outline=0.003); x0 += w + 0.004
for k, (yy, zz, w, h) in enumerate(((0.0, 1.65, 0.25, 0.33), (0.4, 1.75, 0.2, 0.26), (-0.5, 1.5, 0.3, 0.22))):
    box('poster%d' % k, -1.55, -1.545, yy, yy + w, zz, zz + h, MAT['paper'])
# lamp (desk)
lb = lathe('lampbase', [(0, 0), (0.07, 0), (0.07, 0.015), (0.02, 0.025), (0, 0.025)], MAT['lampm'], 24); lb.location = M.LAMP0
la = box('lamparm', -0.008, 0.008, -0.008, 0.008, 0, 0.36, MAT['lampm']); la.location = Vector(M.LAMP0) + Vector((0, 0, 0.02)); la.rotation_euler = (0.25, 0.25, 0)
shade = lathe('lampshade', [(0.02, 0.0), (0.05, -0.02), (0.085, -0.1), (0.082, -0.1), (0.047, -0.02), (0.018, 0.0)], MAT['lampm'], 32)
shade.location = Vector(M.LAMP0) + Vector((0.09, -0.09, 0.39)); shade.rotation_euler = (0.35, -0.35, 0)
MAT['bulb'] = flat_emit('bulb', (1.0, 0.75, 0.45), 0.05)
bulb = lathe('bulb', [(0.0, -0.06), (0.03, -0.055), (0.035, -0.03), (0.02, -0.01), (0, -0.005)], MAT['bulb'], 16)
bulb.location = shade.location; bulb.rotation_euler = shade.rotation_euler

# phone with 03:00 seven segment digits (diegetic clock)
phone = box('phone', -0.038, 0.038, -0.078, 0.078, 0, 0.008, MAT['phone'], outline=0.0015)
MAT['screen'] = flat_emit('screen', (0.1, 0.25, 0.55), 1.0)
scr = box('screen', -0.034, 0.034, -0.072, 0.072, 0.008, 0.0085, MAT['screen']); scr.parent = phone
MAT['digits'] = flat_emit('digits', (0.75, 0.9, 1.0), 6.0)
SEG = {'0': 'abcdef', '3': 'abcdg'}
def seg_rects(ch, ox, oy, w=0.009, h=0.016, t=0.0018):
    rs = []
    pos = {'a': (ox, oy + h, w, t), 'g': (ox, oy + h / 2, w, t), 'd': (ox, oy, w, t),
           'f': (ox - w / 2, oy + 3 * h / 4, t, h / 2), 'b': (ox + w / 2, oy + 3 * h / 4, t, h / 2),
           'e': (ox - w / 2, oy + h / 4, t, h / 2), 'c': (ox + w / 2, oy + h / 4, t, h / 2)}
    for s in SEG[ch]: rs.append(pos[s])
    return rs
rects = []
for i, ch in enumerate('0300'):
    ox = -0.022 + i * 0.013 + (0.004 if i >= 2 else 0)
    rects += seg_rects(ch, ox, 0.01)
rects += [(0.0, 0.016, 0.0022, 0.0022), (0.0, 0.022, 0.0022, 0.0022)]
DV = []; DF = []
for (cx, cyy, w, h) in rects:
    b = len(DV); DV += [(cx - w / 2, cyy - h / 2, 0.0088), (cx + w / 2, cyy - h / 2, 0.0088), (cx + w / 2, cyy + h / 2, 0.0088), (cx - w / 2, cyy + h / 2, 0.0088)]
    DF.append((b, b + 1, b + 2, b + 3))
dig = mesh_obj('digits', DV, DF, MAT['digits']); dig.parent = phone
phone.location = M.PHONE0; phone.rotation_euler = (math.radians(-35), 0, math.radians(110))

# cup (levitates)
cup = lathe('cup', [(0.0, 0.0), (0.036, 0.0), (0.04, 0.005), (0.043, 0.095), (0.039, 0.095), (0.036, 0.01), (0.0, 0.01)], MAT['cup'], 40)
add_outline(cup, 0.0025)
tea = lathe('tea', [(0.0, 0.075), (0.038, 0.075), (0.0, 0.0751)], MAT['tea'], 30); tea.parent = cup
hV = []; hF = []
for i in range(13):
    a = math.pi * (i / 12) - math.pi / 2
    c = Vector((0.043 + 0.022 * math.cos(a), 0, 0.05 + 0.026 * math.sin(a)))
    for k in range(8):
        b = 2 * math.pi * k / 8; hV.append(tuple(c + Vector((0.006 * math.cos(b) * math.cos(a), 0.006 * math.sin(b), 0.006 * math.cos(b) * math.sin(a)))))
for i in range(12):
    for k in range(8): hF.append((i * 8 + k, i * 8 + (k + 1) % 8, (i + 1) * 8 + (k + 1) % 8, (i + 1) * 8 + k))
hdl = mesh_obj('cuphandle', hV, hF, MAT['cup'], True); hdl.parent = cup

# books (hinged, can flutter): pivot at spine
BOOKS = []
for i in range(3):
    piv = bpy.data.objects.new('book%d' % i, None); sc.collection.objects.link(piv)
    W_, Lb, Tk = 0.15, 0.22, 0.03
    halves = []
    for side in (-1, 1):
        h = bpy.data.objects.new('bh%d%d' % (i, side), None); sc.collection.objects.link(h); h.parent = piv
        cov = box('cov%d%d' % (i, side), 0, W_ * 0.5 * 2, -Lb / 2, Lb / 2, 0, 0.004, MAT['books'][i], outline=0.002)
        pg = box('pg%d%d' % (i, side), 0.004, W_ - 0.006, -Lb / 2 + 0.005, Lb / 2 - 0.005, 0.004, Tk / 2, MAT['paper'], outline=0.0015)
        for o in (cov, pg):
            o.parent = h
            if side < 0: o.scale = (-1, 1, 1)
        halves.append(h)
    pages = []
    for k in range(3):
        pgo = box('pf%d%d' % (i, k), 0.0, W_ - 0.01, -Lb / 2 + 0.008, Lb / 2 - 0.008, 0, 0.001, MAT['paper'], outline=0.001)
        pgo.parent = piv; pages.append(pgo)
    BOOKS.append((piv, halves, pages))

# ------------------------------------------------------------------ arms
HD = np.load(os.path.join(HERE, 'hand.npz'))
def build_arm(name):
    V = HD['V'].astype(float) * 0.01; F = HD['F']
    me = bpy.data.meshes.new(name + '_mesh'); me.from_pydata(V.tolist(), [], F.tolist()); me.update()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    for an in ('nail', 'vmask', 'grow'):
        at = me.attributes.new(an, 'FLOAT', 'POINT'); at.data.foreach_set('value', HD[an].astype(np.float32))
    at = me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', HD['V'].astype(np.float32).ravel())
    ad = bpy.data.armatures.new(name + '_arm'); arm = bpy.data.objects.new(name + '_rig', ad); sc.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm; arm.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    names = [str(x) for x in HD['bnames']]; pars = [str(x) for x in HD['bpar']]
    for n, h, t, u in zip(names, HD['bhead'], HD['btail'], HD['bup']):
        eb = ad.edit_bones.new(n); eb.head = Vector(h * 0.01); eb.tail = Vector(t * 0.01); eb.align_roll(Vector(u))
    for n, p in zip(names, pars):
        if p: ad.edit_bones[n].parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); ob.parent = arm
    idx = HD['Widx'].astype(int); wv = HD['Wval']
    vgs = {n: ob.vertex_groups.new(name=n) for n in names}
    q = np.round(wv * 50) / 50
    for k in range(4):
        for bi in np.unique(idx[:, k]):
            sel = idx[:, k] == bi
            for wq in np.unique(q[sel, k]):
                if wq <= 0: continue
                ids = np.nonzero(sel & (q[:, k] == wq))[0].tolist()
                vgs[names[bi]].add(ids, float(wq), 'ADD')
    md = ob.modifiers.new('arm', 'ARMATURE'); md.object = arm; md.use_deform_preserve_volume = True
    ob.data.materials.append(SKIN)
    add_outline(ob, 0.0011)
    return arm, ob

def skin_material():
    m = bpy.data.materials.new('skin'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    g = node(nt, 'ShaderNodeGroup'); g.node_tree = LG
    VEIN = val(nt, 'VEIN', 0.0); GROW = val(nt, 'GROW', 0.0); T = val(nt, 'T', 0.0); GLOW = val(nt, 'GLOWSKIN', 0.0)
    nail = node(nt, 'ShaderNodeAttribute', attribute_name='nail'); rest = node(nt, 'ShaderNodeAttribute', attribute_name='rest')
    vmask = node(nt, 'ShaderNodeAttribute', attribute_name='vmask'); grow = node(nt, 'ShaderNodeAttribute', attribute_name='grow')
    oi = node(nt, 'ShaderNodeObjectInfo')
    rc = vm(nt, 'ADD', rest.outputs['Vector'], vscale(nt, (1, 1, 1), mth(nt, 'MULTIPLY', oi.outputs['Random'], 30.0)))
    # skin base + nail
    skin = lin('#efc9b4'); nailc = lin('#f3c4c4')
    nm = mth(nt, 'GREATER_THAN', nail.outputs['Fac'], 0.45)
    mx = node(nt, 'ShaderNodeMixRGB'); link(nt, nm, mx.inputs['Fac'])
    mx.inputs['Color1'].default_value = (*skin, 1); mx.inputs['Color2'].default_value = (*nailc, 1)
    # veins: stretched voronoi edges, distorted by noise
    mp = node(nt, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 0.33, 1.0); link(nt, rc, mp.inputs['Vector'])
    nz = node(nt, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.6; nz.inputs['Detail'].default_value = 4
    link(nt, rc, nz.inputs['Vector'])
    dv = vm(nt, 'ADD', mp.outputs['Vector'], vscale(nt, vm(nt, 'SUBTRACT', nz.outputs['Color'], (0.5, 0.5, 0.5)), 1.1))
    vo = node(nt, 'ShaderNodeTexVoronoi', voronoi_dimensions='3D', feature='DISTANCE_TO_EDGE'); vo.inputs['Scale'].default_value = 0.85
    link(nt, dv, vo.inputs['Vector'])
    vo2 = node(nt, 'ShaderNodeTexVoronoi', voronoi_dimensions='3D', feature='DISTANCE_TO_EDGE'); vo2.inputs['Scale'].default_value = 2.1
    link(nt, dv, vo2.inputs['Vector'])
    d = vo.outputs['Distance']; d2 = vo2.outputs['Distance']
    line = mth(nt, 'LESS_THAN', d, 0.022)
    line2 = mth(nt, 'MULTIPLY', mth(nt, 'LESS_THAN', d2, 0.03), 0.6)
    halo = mth(nt, 'SUBTRACT', 1.0, mth(nt, 'MULTIPLY', mth(nt, 'MINIMUM', d, d2), 9.0), clamp=True)
    # grow front: veins appear from forearm to fingertips
    gm = mth(nt, 'LESS_THAN', grow.outputs['Fac'], mth(nt, 'ADD', GROW, mth(nt, 'MULTIPLY', nz.outputs['Fac'], 0.08)))
    # traveling pulse along the arm
    pulse = mth(nt, 'ADD', 0.55, mth(nt, 'MULTIPLY', mth(nt, 'SINE', mth(nt, 'SUBTRACT', mth(nt, 'MULTIPLY', grow.outputs['Fac'], 18.0), mth(nt, 'MULTIPLY', T, 7.0))), 0.45))
    msk = mth(nt, 'MULTIPLY', mth(nt, 'MULTIPLY', vmask.outputs['Fac'], gm), mth(nt, 'MULTIPLY', pulse, VEIN))
    vl = mth(nt, 'MULTIPLY', mth(nt, 'MAXIMUM', line, line2), msk)
    vh = mth(nt, 'MULTIPLY', halo, msk)
    emit = vm(nt, 'ADD', vscale(nt, (0.55, 2.4, 3.2), vl), vscale(nt, (0.04, 0.22, 0.32), vh))
    emit = vm(nt, 'ADD', emit, vscale(nt, (0.02, 0.10, 0.14), GLOW))
    # base tinted toward cyan around veins (skin glows from inside)
    base = vm(nt, 'ADD', mx.outputs['Color'], vscale(nt, (0.05, 0.35, 0.45), mth(nt, 'MULTIPLY', vh, 0.5)))
    link(nt, base, g.inputs['Base']); link(nt, emit, g.inputs['Emit'])
    g.inputs['Rim'].default_value = 1.0; g.inputs['Fill'].default_value = 2.6
    em = node(nt, 'ShaderNodeEmission'); link(nt, g.outputs['Color'], em.inputs['Color'])
    o = node(nt, 'ShaderNodeOutputMaterial'); link(nt, em.outputs[0], o.inputs['Surface'])
    return m
SKIN = skin_material()
ARM_R, MESH_R = build_arm('armR')
ARM_L, MESH_L = build_arm('armL')
# sleeves (upper arm + cuff), unit cylinder along z
def cyl(name, mat, n=24, r0=1.0, r1=1.0):
    V = []; F = []
    for j, (rr, z) in enumerate(((r0, 0.0), (r1, 1.0))):
        for k in range(n): a = 2 * math.pi * k / n; V.append((rr * math.cos(a), rr * math.sin(a), z))
    for k in range(n): F.append((k, (k + 1) % n, n + (k + 1) % n, n + k))
    o = mesh_obj(name, V, F, mat, True); return o
SLV = {}
for s in 'RL':
    up = cyl('slv_up' + s, MAT['sleeve'], r0=1.0, r1=0.85); cuff = cyl('slv_cuff' + s, MAT['sleeve'], r0=1.0, r1=0.95)
    for o in (up, cuff): add_outline(o, 0.002)
    SLV[s] = (up, cuff)

def place_cyl(o, a, b, r):
    a = Vector(a); b = Vector(b); d = b - a; L = d.length; z = d.normalized()
    x = z.cross(Vector((0, 0, 1)) if abs(z.z) < 0.9 else Vector((1, 0, 0))).normalized(); y = z.cross(x)
    Mt = Matrix(((x.x * r, y.x * r, z.x * L, a.x), (x.y * r, y.y * r, z.y * L, a.y), (x.z * r, y.z * r, z.z * L, a.z), (0, 0, 0, 1)))
    o.matrix_world = Mt

# ------------------------------------------------------------------ FX objects
MAT['bolt'] = flat_emit('bolt', (0.55, 0.9, 1.0), 14.0)
MAT['spark'] = flat_emit('spark', (0.5, 0.95, 1.0), 9.0)
def glowcard_mat(name, col, ring=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    tc = node(nt, 'ShaderNodeTexCoord'); A = val(nt, 'A', 1.0); S = val(nt, 'S', 1.0)
    r = vm(nt, 'LENGTH', tc.outputs['Object'], out=1)
    if ring:
        band = mth(nt, 'SUBTRACT', 1.0, mth(nt, 'MULTIPLY', mth(nt, 'ABSOLUTE', mth(nt, 'SUBTRACT', r, 0.85)), 9.0), clamp=True)
        inner = mth(nt, 'MULTIPLY', mth(nt, 'SUBTRACT', 1.0, mth(nt, 'DIVIDE', r, 0.85), clamp=True), 0.25)
        a = mth(nt, 'MULTIPLY', mth(nt, 'ADD', mth(nt, 'POWER', band, 2.0), inner), A, clamp=True)
    else:
        f = mth(nt, 'SUBTRACT', 1.0, r, clamp=True); a = mth(nt, 'MULTIPLY', mth(nt, 'POWER', f, 2.5), A, clamp=True)
    em = node(nt, 'ShaderNodeEmission'); em.inputs['Color'].default_value = (*col, 1); link(nt, S, em.inputs['Strength'])
    tr = node(nt, 'ShaderNodeBsdfTransparent'); mx = node(nt, 'ShaderNodeMixShader'); o = node(nt, 'ShaderNodeOutputMaterial')
    link(nt, a, mx.inputs[0]); link(nt, tr.outputs[0], mx.inputs[1]); link(nt, em.outputs[0], mx.inputs[2]); link(nt, mx.outputs[0], o.inputs['Surface'])
    return m
def card(name, mat):
    me = bpy.data.meshes.new(name); me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(mat); return o
MAT['orb'] = glowcard_mat('orb', (0.4, 0.9, 1.0))
MAT['ring'] = glowcard_mat('ring', (0.6, 0.95, 1.0), ring=True)
ORB = {s: card('orb' + s, MAT['orb']) for s in 'RL'}
RING = [card('ring%d' % k, MAT['ring']) for k in range(2)]
FXOBJ = []
CAM_D = bpy.data.cameras.new('cam'); CAM = bpy.data.objects.new('cam', CAM_D); sc.collection.objects.link(CAM); sc.camera = CAM
CAM_D.lens = 24; CAM_D.sensor_width = 36; CAM_D.clip_start = 0.01; CAM_D.clip_end = 50
CAM_D.dof.use_dof = True

def billboard(o, pos, size, cam_m):
    R = cam_m.to_3x3()
    o.matrix_world = Matrix.Translation(Vector(pos)) @ (R.to_4x4()) @ Matrix.Diagonal((size, size, size, 1))

def curve_obj(name, polylines, mat, bevel):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel; cu.bevel_resolution = 1; cu.fill_mode = 'FULL'
    for pts, rad in polylines:
        if len(pts) < 2: continue
        sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
        arr = np.c_[np.asarray(pts, float), np.ones(len(pts))]
        sp.points.foreach_set('co', arr.ravel().tolist()); sp.points.foreach_set('radius', np.asarray(rad, float).tolist())
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); cu.materials.append(mat); FXOBJ.append(o)
    return o

def bolt(a, b, rng, disp=0.22, levels=6, branch=0.0, r0=1.0):
    a = np.asarray(a, float); b = np.asarray(b, float)
    pts = [a, b]
    for l in range(levels):
        new = [pts[0]]
        for p, q in zip(pts[:-1], pts[1:]):
            d = q - p; L = np.linalg.norm(d) + 1e-9
            off = rng.normal(0, 1, 3); off -= d * np.dot(off, d) / (L * L)
            new += [(p + q) / 2 + off * disp * L, q]
        pts = new
    pts = np.array(pts); n = len(pts)
    rad = r0 * (1.0 - 0.6 * np.linspace(0, 1, n)) * (0.7 + 0.3 * rng.rand(n))
    out = [(pts, rad)]
    if branch > 0:
        for k in range(int(branch)):
            i = rng.randint(n // 6, n - 2); dirv = (pts[min(i + 3, n - 1)] - pts[i]); L = np.linalg.norm(b - a)
            tgt = pts[i] + (dirv / (np.linalg.norm(dirv) + 1e-9)) * L * rng.uniform(0.15, 0.4) + rng.normal(0, 1, 3) * L * 0.15
            out += bolt(pts[i], tgt, rng, disp, max(levels - 2, 2), 0, rad[i] * 0.45)
    return out

# ------------------------------------------------------------------ compositor
sc.use_nodes = True
ct = sc.node_tree; ct.nodes.clear()
rl = ct.nodes.new('CompositorNodeRLayers')
gl = ct.nodes.new('CompositorNodeGlare')
try: gl.glare_type = 'BLOOM'
except Exception: gl.glare_type = 'FOG_GLOW'
gl.quality = 'HIGH'; gl.threshold = 0.85; gl.size = 8; gl.mix = 0.0
try: gl.strength = 0.9
except Exception: pass
ct.links.new(rl.outputs['Image'], gl.inputs['Image'])
ld = ct.nodes.new('CompositorNodeLensdist'); ld.use_fit = True
ct.links.new(gl.outputs['Image'], ld.inputs['Image'])
# vignette
vg = ct.nodes.new('CompositorNodeEllipseMask'); vg.width = 1.15; vg.height = 1.05; vg.mask_type = 'ADD'; vg.inputs[1].default_value = 1.0
vb = ct.nodes.new('CompositorNodeBlur'); vb.filter_type = 'FAST_GAUSS'; vb.use_relative = True; vb.factor_x = 25; vb.factor_y = 25
ct.links.new(vg.outputs[0], vb.inputs['Image'])
vmix = ct.nodes.new('CompositorNodeMixRGB'); vmix.blend_type = 'MULTIPLY'; vmix.inputs[0].default_value = 0.55
ct.links.new(ld.outputs['Image'], vmix.inputs[1]); ct.links.new(vb.outputs[0], vmix.inputs[2])
# eyelids
lid = ct.nodes.new('CompositorNodeEllipseMask'); lid.width = 1.6; lid.height = 1.3; lid.mask_type = 'ADD'; lid.inputs[1].default_value = 1.0
lb_ = ct.nodes.new('CompositorNodeBlur'); lb_.filter_type = 'FAST_GAUSS'; lb_.use_relative = True; lb_.factor_x = 4; lb_.factor_y = 9
ct.links.new(lid.outputs[0], lb_.inputs['Image'])
lmix = ct.nodes.new('CompositorNodeMixRGB'); lmix.blend_type = 'MULTIPLY'; lmix.inputs[0].default_value = 1.0
ct.links.new(vmix.outputs[0], lmix.inputs[1]); ct.links.new(lb_.outputs[0], lmix.inputs[2])
# flash add
fmix = ct.nodes.new('CompositorNodeMixRGB'); fmix.blend_type = 'ADD'; fmix.inputs[0].default_value = 0.0; fmix.inputs[2].default_value = (0.75, 0.92, 1.0, 1)
ct.links.new(lmix.outputs[0], fmix.inputs[1])
# fade
fd = ct.nodes.new('CompositorNodeMixRGB'); fd.blend_type = 'MULTIPLY'; fd.inputs[0].default_value = 1.0; fd.inputs[2].default_value = (1, 1, 1, 1)
ct.links.new(fmix.outputs[0], fd.inputs[1])
co = ct.nodes.new('CompositorNodeComposite'); ct.links.new(fd.outputs[0], co.inputs['Image'])

# ------------------------------------------------------------------ per frame
def mat4(a): return Matrix([list(r) for r in a])

def set_all_value(name, v):
    for m in bpy.data.materials:
        if m.node_tree and name in m.node_tree.nodes: m.node_tree.nodes[name].outputs[0].default_value = v

def fingertip(arm, n):
    return arm.matrix_world @ arm.pose.bones[n].tail

def set_frame(f):
    t = f / M.FPS
    for o in FXOBJ:
        cu = o.data; bpy.data.objects.remove(o); bpy.data.curves.remove(cu)
    FXOBJ.clear()
    e = M.fx(t)
    Cm = mat4(M.camera_matrix(t)); CAM.matrix_world = Cm
    CAM_D.dof.focus_distance = e['focus']; CAM_D.dof.aperture_fstop = e['fstop']
    Bm = M.body_matrix(t)
    palms = {}
    for s, arm in (('R', ARM_R), ('L', ARM_L)):
        p = M.arm_params(s, t)
        A, El, Sh, Wr = M.arm_object_matrix(s, t, p)
        arm.matrix_world = mat4(Bm @ A)
        q = M.bone_rotations(p)
        for pb in arm.pose.bones: pb.rotation_quaternion = q.get(pb.name, (1, 0, 0, 0))
        bpy.context.view_layer.update()
        hb = arm.pose.bones['hand']
        Mh = arm.matrix_world @ hb.matrix
        palms[s] = Mh @ Vector((0.0, 0.05, -0.035))
        Ew = Bm @ np.r_[El, 1]; Sw = Bm @ np.r_[Sh, 1]; Ww = Bm @ np.r_[Wr, 1]
        dvec = (Ww[:3] - Ew[:3]); dvec /= np.linalg.norm(dvec)
        up, cuff = SLV[s]
        place_cyl(up, Sw[:3] - dvec * 0.0, Ew[:3] + dvec * 0.01, 0.052)
        place_cyl(cuff, Ew[:3] - dvec * 0.03, Ew[:3] + dvec * 0.075, 0.047)
    E['glowR'].location = palms['R']; E['glowL'].location = palms['L']
    mid = (palms['R'] + palms['L']) / 2
    E['burst'].location = mid + (Cm.to_3x3() @ Vector((0, 0, -0.15)))
    # light values
    setL('T', t); set_all_value('T', t)
    setL('I_glowR', 0.6 * e['glow']); setL('I_glowL', 0.6 * e['glow'])
    setL('I_phone', 1.4 * e['phone']); setL('I_lamp', 1.2 * e['lamp'])
    setL('I_burst', 4.0 * e['flash'] + 1.2 * e['glow'] * (t > M.TB))
    setL('I_flash', 0.25 * e['flash'])
    setL('I_moon', 1.0 + 3.0 * e['outside_lightning']); setL('I_moon2', 1.0 + 2.0 * e['outside_lightning'])
    setL('I_rim', 0.12 + 0.35 * min(e['glow'], 2.0))
    set_all_value('VEIN', e['vein']); set_all_value('GROW', e['grow']); set_all_value('GLOWSKIN', min(e['glow'], 3.0))
    set_all_value('CRACK', e['crack']); set_all_value('LFLASH', e['outside_lightning'])
    MAT['bulb'].node_tree.nodes['Emission'].inputs['Strength'].default_value = 0.05 + 6.0 * e['lamp']
    MAT['screen'].node_tree.nodes['Emission'].inputs['Strength'].default_value = 0.4 + 1.6 * e['phone']
    MAT['digits'].node_tree.nodes['Emission'].inputs['Strength'].default_value = 1.0 + 6.0 * e['phone']
    # phone buzz
    ph = Vector(M.PHONE0)
    if e['phone_buzz'] > 0 and (t % 1.0) < 0.55:
        ph = ph + Vector((0.0015 * math.sin(t * 190), 0.0015 * math.cos(t * 170), 0))
    phone.location = ph
    # props
    cs, _ = M.cup_state(t)
    cup.location = (cs['x'], cs['y'], cs['z']); cup.rotation_euler = (math.radians(cs['rx']), math.radians(cs['ry']), math.radians(cs['rz']))
    for i, (piv, halves, pages) in enumerate(BOOKS):
        pos, rot, flap = M.book_state(i, t)
        piv.location = Vector(pos); piv.rotation_euler = tuple(math.radians(r) for r in rot)
        a = math.radians(min(flap, 85))
        halves[0].rotation_euler = (0, a * 0.5, 0); halves[1].rotation_euler = (0, -a * 0.5, 0)
        halves[0].location = (0, 0, 0.0); halves[1].location = (0, 0, 0.0)
        for k, pg in enumerate(pages):
            ang = -a * 0.5 + a * ((k + 1) / 4) + math.radians(8 * math.sin(t * (17 + 5 * k) + i))
            pg.rotation_euler = (0, -ang + math.pi / 2 - math.pi / 2, 0); pg.location = (0, 0, Tk_ if False else 0.016)
            pg.hide_render = flap < 12
    # orbs at palms
    camR = Cm.to_3x3()
    orb_size = 0.02 + 0.03 * min(e['glow'], 2.5) + 0.25 * e['flash']
    for s in 'RL':
        billboard(ORB[s], palms[s] + camR @ Vector((0, 0, 0.02)), orb_size, Cm)
        MAT['orb'].node_tree.nodes['A'].outputs[0].default_value = min(0.25 + 0.3 * e['glow'], 1.0) if e['glow'] > 0.12 else 0.0
        MAT['orb'].node_tree.nodes['S'].outputs[0].default_value = 1.0 + 1.5 * min(e['glow'], 3)
    # shockwave rings
    for k, rg in enumerate(RING):
        u = e['shock'] - 0.06 * k
        if u < 0 or u > 1.2:
            rg.hide_render = True; continue
        rg.hide_render = False
        R = 0.05 + 2.8 * (1 - math.exp(-u * 4.5))
        billboard(rg, E['burst'].location + camR @ Vector((0, 0, -0.05 - 0.4 * u)), R, Cm)
        MAT['ring'].node_tree.nodes['A'].outputs[0].default_value = max(0.0, 1.0 - u / 0.9)
        MAT['ring'].node_tree.nodes['S'].outputs[0].default_value = 3.0 * max(0.0, 1.0 - u / 0.9) + 0.5
    # sparks (short streaks around hands)
    rng = np.random.RandomState(1234)
    lines = []
    ns = e['spark_n']
    for i in range(ns):
        s = 'R' if i % 2 == 0 else 'L'
        c = np.array(palms[s])
        ph0 = rng.uniform(0, 1); spd = rng.uniform(0.3, 1.0); rad0 = rng.uniform(0.04, 0.16)
        life = (t * spd * 0.6 + ph0) % 1.0
        ang = rng.uniform(0, 2 * np.pi) + t * rng.uniform(-2, 2)
        h = rng.uniform(-0.05, 0.05) + life * 0.12
        r_ = rad0 * (0.6 + 0.6 * life)
        if t >= M.TB:
            u = t - M.TB; r_ = r_ + u * rng.uniform(0.3, 1.6) * (i % 3 == 0); h = h - 0.2 * u * u
        pnt = c + np.array([np.cos(ang) * r_, np.sin(ang) * r_ * 0.6, h])
        tang = np.array([-np.sin(ang), np.cos(ang) * 0.6, 0.6]) * 0.008 * (1 + 2 * (t >= M.TB))
        if (1 - life) < 0.03: continue
        lines.append((np.array([pnt, pnt - tang]), np.array([1.0, 0.3]) * (1 - life)))
    if lines: curve_obj('sparks', lines, MAT['spark'], 0.0011)
    # crackling arcs between fingertips
    fs = int(f // 2)
    rb = np.random.RandomState(fs * 7 + 1)
    if e['arcs'] > 0 and e['arc_on'] and t < M.TB:
        arcs = []
        for k in range(e['arcs']):
            s = 'R' if rb.rand() < 0.5 else 'L'; arm = ARM_R if s == 'R' else ARM_L
            fa, fb = [str(x) for x in rb.choice(['index_3', 'middle_3', 'ring_3', 'pinky_3', 'thumb_2'], 2, replace=False)]
            a = np.array(fingertip(arm, fa)); b = np.array(fingertip(arm, fb))
            if rb.rand() < 0.35 and t > 17:
                b = np.array(fingertip(ARM_L if s == 'R' else ARM_R, str(rb.choice(['index_3', 'middle_3']))))
            arcs += bolt(a, b, rb, 0.28, 5, 1 if rb.rand() < 0.5 else 0, 0.6)
        curve_obj('arcs', arcs, MAT['bolt'], 0.0009)
    # burst lightning
    if e['bolts']:
        amt = e['bolt_amt']; bl_ = []
        nb = int(3 + 9 * amt)
        targets = []
        for k in range(nb):
            th = rb.uniform(0, 2 * np.pi); el = rb.uniform(-0.6, 0.9)
            dvec = np.array([np.cos(th) * np.cos(el), 0.6 + abs(np.sin(th)) * 0.4, np.sin(el)])
            dvec = np.array(camR @ Vector((dvec[0], np.sin(el) * 0.8, -abs(dvec[1])))); dvec /= np.linalg.norm(dvec)
            src = np.array(palms['R'] if k % 2 == 0 else palms['L'])
            bl_ += bolt(src, src + dvec * rb.uniform(0.8, 2.2), rb, 0.2, 6, 3, 2.2 * (0.4 + 0.6 * amt))
        if t < M.TB + 0.5:
            for k in range(3):
                a = np.array(palms['R']); b = np.array(palms['L']); bl_ += bolt(a, b, rb, 0.3, 5, 1, 1.2)
        curve_obj('bolts', bl_, MAT['bolt'], 0.0022)
    # compositor
    lid_c = e['lids']
    lid.height = max(0.0001, 1.3 * (1 - lid_c)); lid.width = 1.6 - 0.4 * lid_c
    fmix.inputs[0].default_value = min(0.9 * e['flash'], 0.95)
    fd.inputs[2].default_value = (e['fade'], e['fade'], e['fade'], 1)
    ld.inputs['Dispersion'].default_value = 0.004 + 0.05 * e['flash'] + 0.02 * min(e['shake'], 1)
    ld.inputs['Distort'].default_value = -0.02 - 0.06 * e['flash']

Tk_ = 0.016
t0 = __import__('time').time()
for f in FRAMES:
    set_frame(f)
    sc.render.filepath = os.path.join(OUT, '%04d.png' % f)
    bpy.ops.render.render(write_still=True)
    print('FRAME', f, 'done %.1fs' % (__import__('time').time() - t0), flush=True)
print('DONE')
