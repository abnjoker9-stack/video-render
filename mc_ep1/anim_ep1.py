# "DON'T LOOK AWAY" ep1 - full ~60 s animation (unofficial Maizen fan animation, wordless POV short).
# Builds on scene_ep1.py (room, lights, gift, rigs, POV arms). Every frame's state is computed from the shot table below.
# blender -b -P anim_ep1.py -- --job J --njobs N [--res 50] [--samples 8] [--out DIR] [--check] [--frames a-b] [--final]
import os, sys, time, math, random, json
ANIM_MODE = True
D = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(D, "scene_ep1.py")).read())
from bpy_extras.object_utils import world_to_camera_view as w2c

JOB = int(arg("--job", default="0")); NJOBS = int(arg("--njobs", default="1"))
CHECK = "--check" in argv; FINAL = "--final" in argv
NF = 1440
r.resolution_x = 1920; r.resolution_y = 1080; r.resolution_percentage = RES
r.image_settings.file_format = "JPEG"; r.image_settings.quality = 95 if FINAL else 90
e.taa_render_samples = SAMPLES
for a_, v_ in (("volumetric_samples", 32 if FINAL else 16), ("volumetric_tile_size", "8")):
    try: setattr(e, a_, v_)
    except Exception: pass
# speed (bench: same look, ~2x faster): shadows only on the key lights, no AO, cheaper shadow rays
_KEEP = {MOON.name, BEAM.name, KEY.name, GIFT_L.name, SCARE_L.name}
for _o in sc.objects:
    if _o.type == "LIGHT" and _o.name not in _KEEP: _o.data.use_shadow = False
for a_, v_ in (("use_gtao", False), ("shadow_ray_count", 1), ("shadow_step_count", 4)):
    try: setattr(e, a_, v_)
    except Exception: pass
try: e.motion_blur_steps = 1
except Exception: pass
r.motion_blur_shutter = 0.7

# ---------------- extra props for the animation ----------------
H = (0.2, -2.6)                    # where she stands
JJS = (1.75, -1.35)                # JJ at her right after the hook
MKS = (-1.35, 1.45)                # Mikey by the coffee table
JJT, MKT = (0.75, -0.75), (-0.65, -0.75)      # both sides of the gift (clever turn / payoff)
BULB_GROUPS = [[], [], []]
for i, o in enumerate(TREE_BULBS): BULB_GROUPS[i % 3].append(o)
TREE_L_BASE = list(LIGHTS["tree"])
POP_L = light("POINT", (TRX - 0.5, TRY - 0.6, 1.6), 0, "fff2d8", "popflash", r=0.3, shadow=False)
OPEN_L = light("POINT", (0, 0, -20), 0, "ffd28a", "openwarm", r=0.15, shadow=False)
try: OPEN_L.data.volume_factor = 0.0
except Exception: pass
# her lantern (held in the jump scare, then set on the floor); own core material so it stays lit when the room lanterns die
HL, HL_L = lantern("her_lant", (0, 0, -20), group="herlant", s=0.8)
LIGHTS["lantern"] = [x for x in LIGHTS["lantern"] if x[0] is not HL_L]
HL_L.parent = HL; HL_L.matrix_parent_inverse = Matrix.Identity(4); HL_L.location = (0, 0, 0.15)
hl_core = emat("herlant_core", "ffc060", 6.0, "herlant")
for ch in HL.children:
    if ch.type == "MESH" and ch.name.startswith("her_lant_core"): ch.data.materials[0] = hl_core
# flint sparks near her right hand
spark_m = emat("spark", "ffb347", 9.0, "spark")
SPARKS = []
rs = random.Random(4)
for i in range(9):
    o = box("spark", (0, 0, 0), (0.008, 0.008, 0.008), spark_m); o.parent = CAM; o.visible_shadow = False
    SPARKS.append((o, Vector((rs.uniform(-0.05, 0.08), rs.uniform(-0.03, 0.07), rs.uniform(-0.02, 0.03)))))
SPARK_L = light("POINT", (0, 0, 0), 0, "ffaa55", "spark", r=0.05, shadow=False); SPARK_L.parent = CAM
# globe snow (swirl when shaken)
GFLAKES = [(o, o.location.copy()) for o in GLOBE.children if o.name.startswith("globe_flake")]
# the twist: a second black gift under the tree with a green turtle tag
G2 = empty("gift2", (0, 0, -30))
s2, h2 = 0.5, 0.46
box("g2_body", (0, 0, h2/2), (s2, s2, h2), blk_m, G2)
for sg in (-1, 1):
    box("g2_rib", (0, sg*(s2/2 + 0.004), h2/2), (0.06, 0.008, h2), rib_m, G2)
    box("g2_rib", (sg*(s2/2 + 0.004), 0, h2/2), (0.008, 0.06, h2), rib_m, G2)
box("g2_lid", (0, 0, h2 + 0.04), (s2 + 0.04, s2 + 0.04, 0.1), blk_m, G2)
box("g2_lidrx", (0, 0, h2 + 0.04), (s2 + 0.052, 0.065, 0.104), rib_m, G2)
box("g2_lidry", (0, 0, h2 + 0.04), (0.065, s2 + 0.052, 0.104), rib_m, G2)
for sg in (-1, 1):
    b_ = box("g2_bow", (sg*0.08, 0, h2 + 0.13), (0.16, 0.06, 0.09), rib_m, G2); b_.rotation_euler = (0, R(-sg*22), 0)
g2tag = empty("g2_tag", (0.07, -s2/2 - 0.03, h2 - 0.1), G2); g2tag.rotation_euler = (R(6), 0, R(-8))
box("g2_tagcard", (0, 0, 0), (0.27, 0.012, 0.18), tag_m, g2tag)
turt_g = emat("turtle_sym", "2fbf4f", 0.9, "gift2"); turt_d = flat_mat("turtle_dk", srgb("0e4a1e"))
box("g2_sym", (0, -0.008, 0), (0.11, 0.006, 0.11), turt_g, g2tag)
for dx, dz in ((-0.022, 0.022), (0.022, -0.022), (0.022, 0.022), (-0.022, -0.022)):
    if (dx > 0) == (dz > 0): box("g2_shell", (dx, -0.012, dz), (0.03, 0.004, 0.03), turt_d, g2tag)
box("g2_tagstr", (-0.1, -0.008, 0.05), (0.02, 0.004, 0.02), str_m, g2tag)
G2_L = light("POINT", (0, 0, 0), 30, "9a3cff", "gift2", r=0.2, shadow=False); G2_L.parent = G2; G2_L.location = (0, -0.4, 0.5)
try: G2_L.data.use_custom_distance = True; G2_L.data.cutoff_distance = 1.6
except Exception: pass
for o in G2.children_recursive:
    if o.type == "MESH": o.visible_shadow = True
G2_POS = (2.0, 0.95)

EXPR.update({
    "scream": ((1.4, 1.25), 0.55, (-0.6, 0), 0.0, (2.8, 1.45, 0.4), (0.06, 0), 0),
    "stare":  ((1.25, 1.1), 0.55, (-0.5, 0), 0.0, (0.6, 1.0, 0.05), (0.04, 0), 0),
    "think":  ((1.0, 1.0), 0.9, (0.38, 10), 0.12, (0.6, 1.2, 0.0), (-0.008, 16), 0),
    "relief": ((1.0, 1.0), 1.0, (0.0, 0), 0.0, (1.1, 0.8, 0.15), (0.03, -12), 0),
    "sneeze": ((1.0, 1.0), 1.0, (0.55, 0), 0.3, (1.3, 1.1, 0.2), (0.045, -16), 0),
    "talk":   ((1.15, 1.05), 0.9, (-0.2, 0), 0.0, (1.5, 1.1, 0.25), (0.045, -8), 0),
})
BASE_NUM = {k: v for k, v in BASE.items() if k != "root_rot"}

# ---------------- small helpers ----------------
def lerpv(a, b, t): return tuple(x + (y - x)*t for x, y in zip(a, b))
def clamp01(t): return max(0.0, min(1.0, t))
def seg(lf, a, b): return ease((lf - a)/max(1, b - a))
def whip_t(lf, a, b):
    t = clamp01((lf - a)/max(1, b - a)); return t*t*t*(t*(6*t - 15) + 10)       # smootherstep: fast in the middle
def interp(a, b, t):
    if isinstance(a, (tuple, list)): return tuple(interp(x, y, t) for x, y in zip(a, b))
    return a + (b - a)*t
def pose_at(keys, lf):
    full = [(k, {**BASE_NUM, **d}) for k, d in keys]
    if lf <= full[0][0]: return full[0][1]
    for (a, da), (b, db) in zip(full, full[1:]):
        if a <= lf <= b:
            t = ease((lf - a)/max(1, b - a)); return {k: interp(da[k], db[k], t) for k in da}
    return full[-1][1]
def charp(c, lf, loc, yaw, keys, z=0.0):
    Pz(c, 1, (loc[0], loc[1], z), yaw, **pose_at(keys, lf))
def noise(f, seed=0):
    s = seed*1.7
    return (math.sin(f*1.31 + s) + 0.6*math.sin(f*2.73 + 2*s) + 0.35*math.sin(f*5.1 + 3*s))/1.95
def ang_dir(yaw, pitch):
    y, p = R(yaw), R(pitch); return Vector((math.sin(y)*math.cos(p), math.cos(y)*math.cos(p), math.sin(p)))
def yp_of(frm, tgt):
    d = Vector(tgt) - Vector(frm); return math.degrees(math.atan2(d.x, d.y)), math.degrees(math.atan2(d.z, math.hypot(d.x, d.y)))
def pov(f, loc, yaw, pitch, lens, roll=0.0, bob=1.0, shake=0.0, fstop=None, focus=None):
    """POV camera with a subtle breathing head bob and optional handheld shake (degrees + metres)"""
    loc = Vector(loc)
    loc += Vector((0.004*math.sin(f*2*math.pi/88), 0, 0.007*math.sin(f*2*math.pi/62)))*bob
    yaw += shake*noise(f, 1)*2.2; pitch += shake*noise(f, 2)*1.6; roll += shake*noise(f, 3)*1.2
    loc += Vector((noise(f, 4), 0, noise(f, 5)))*shake*0.004
    set_cam(tuple(loc), tuple(loc + ang_dir(yaw, pitch)), lens, roll=roll, fstop=fstop, focus=focus)
def pov_at(f, loc, tgt, lens, **kw):
    y, p = yp_of(loc, tgt); pov(f, loc, y, p, lens, **kw)
def head_c(c, z=0.0, dz=1.72): return (c[0], c[1], z + dz)
def tremor(f, a=0.006, s=0): return a*math.sin(f*1.9 + s) + a*0.6*math.sin(f*3.7 + 2*s)
AR, AL = (0.36, -0.52, 0.16), (-0.36, -0.52, 0.16)
def cam_space(p):
    bpy.context.view_layer.update(); return CAM.matrix_world.inverted() @ Vector(p)
def world_of_cam(p):
    bpy.context.view_layer.update(); return CAM.matrix_world @ Vector(p)
def lantern_at(world_pt):
    HL.parent = None; HL.matrix_world = Matrix.Translation(Vector(world_pt)); HL.rotation_euler = (0, 0, 0)

# ---------------- timeline: shot table ----------------
SHOTLIST = []   # (id, nframes, fn, desc)
def S(sid, n, desc):
    def deco(fn): SHOTLIST.append((sid, n, fn, desc)); return fn
    return deco
ST = {}
def F(sid, lf=0): return ST[sid] + lf

# lighting levels (per group) for the current frame; applied once at the end of apply()
LV = {}
def lv(**kw): LV.update(kw)

# ---- 01 hook
@S("01", 48, "HOOK wide POV: black gift in the middle of the floor shudders, purple puff")
def s01(f, lf, I):
    hide_char(JJ); hide_char(MK)
    if 6 <= lf <= 28:
        k = (1 - (lf - 6)/23)
        GIFT.rotation_euler.z += R(3.0*k*(1 if lf % 4 < 2 else -1)); GIFT.rotation_euler.x = R(1.2*k*(1 if lf % 3 == 0 else -1))
        GIFT.scale = (1, 1, 1 + 0.03*k*(1 if lf % 2 else -1))
    if 8 <= lf <= 44:
        t = (lf - 8)/36; hide_tree(PUFF, False); PUFF.location = GIFT.location + Vector((0, 0, 0.3*t)); PUFF.scale = (0.6 + 0.9*t,)*3
    t = seg(lf, 0, 47)
    pov_at(f, lerpv((0.25, -2.8, 1.6), (0.22, -2.4, 1.58), t), lerpv((0.0, 0.75, 0.52), (0.0, 0.7, 0.42), t), 40, roll=-3, shake=0.4)
    I["faces"] = []

# ---- 02 tag insert + shaking hand
@S("02", 48, "INSERT: the tag with her purple patch symbol; her shaking hand reaches in")
def s02(f, lf, I):
    hide_char(JJ); hide_char(MK)
    bpy.context.view_layer.update(); tg = TAG.matrix_world.translation.copy()
    t = seg(lf, 0, 47)
    pov_at(f, lerpv((0.2, -1.0, 1.15), (0.18, -0.85, 1.1), t), (tg.x, tg.y, tg.z + 0.08), 38, shake=0.5, fstop=16.0, focus=0.9)
    u = seg(lf, 4, 40)
    arm_to_screen(ARM_R, AR, lerp(0.86, 0.66, u) + tremor(f), lerp(0.12, 0.28, u) + tremor(f, 0.005, 1), lerp(0.78, 0.66, u), roll=9)

# ---- 03 JJ "Huh?"
@S("03", 42, "JJ close-up by the tree: 'Huh?'")
def s03(f, lf, I):
    hide_char(MK); cam = (0.2, -1.5, 1.6)
    keys = [(0, dict(rarm=(6, 8), larm=(6, 8), relb=15, lelb=15)), (8, dict(rarm=(18, 28), larm=(18, 28), relb=45, lelb=45, head=(-4, 0, 10)))]
    charp(JJ, lf, JJP, yaw_to(JJP, cam), keys)
    face(JJ, "neutral" if lf < 5 else ("talk" if lf < 16 else "huh"), 1)
    if lf >= 5: brows(JJ, rdz=-0.012, rrot=12, ldz=0.03, lrot=-14)
    hc = Vector(head_c(JJP))
    pov_at(f, cam, (JJP[0], JJP[1], 1.57), lerp(50, 54, seg(lf, 0, 41)), fstop=2.2, focus=(hc - Vector(cam)).length)
    set_key(tuple(hc), (-0.6, -0.6, 2.1), 70)
    I["faces"] = [JJ]; I["blink"] = {JJ: [30]}

# ---- 04 Mikey leans to the tag, then points at her
@S("04", 54, "Mikey with a cookie leans toward the tag, then points at her (lens)")
def s04(f, lf, I):
    hide_char(JJ); cam = (-0.15, -1.3, 1.6)
    yaw = yaw_to(MKP, cam) + 40
    keys = [(0, dict(rarm=(8, 6), relb=10, larm=(58, 8), lelb=75, head=(22, 10, 0), lean=14)), (18, dict(rarm=(8, 6), relb=10, larm=(58, 8), lelb=75, head=(24, 6, 4), lean=16)),
            (24, dict(rarm=(86, 14), relb=6, larm=(58, 8), lelb=75, head=(-3, -38, -6), lean=4))]
    charp(MK, lf, MKP, yaw, keys)
    face(MK, "curious" if lf < 22 else ("talk" if lf < 32 else "huh"), 1)
    if lf < 22: look(MK, 1, 0.35, 0)
    brows(MK, ldz=0.02, lrot=-10)
    hc = Vector(head_c(MKP))
    pov_at(f, cam, (MKP[0], MKP[1], lerp(1.4, 1.45, seg(lf, 18, 26))), 45, fstop=2.2, focus=(hc - Vector(cam)).length, shake=0.3 if 22 <= lf <= 28 else 0)
    set_key(tuple(hc), (0.6, -0.4, 2.1), 70)
    I["faces"] = [MK] if lf >= 26 else []; I["blink"] = {MK: [10, 44]}

# ---- 05 her hand reaches toward the gift
@S("05", 48, "POV: her shaking hand reaches toward the gift, hesitates")
def s05(f, lf, I):
    place_char(MK, MKP, (0.2, -2.6), rarm=(10, 10), relb=20, larm=(55, 8), lelb=75, head=(10, 0, 0)); face(MK, "curious", 1); look(MK, 1, 0.2, 0)
    Pz(JJ, 1, (JJS[0], JJS[1], 0), yaw_to(JJS, GIFT.location)); face(JJ, "curious", 1)
    t = seg(lf, 0, 47)
    pov_at(f, (0.2, lerp(-2.6, -2.45, t), 1.6), (0.0, 0.55, 0.32), 35, shake=0.35)
    u = seg(lf, 2, 30); v = seg(lf, 34, 44)
    arm_to_screen(ARM_R, AR, lerp(0.85, 0.6, u) + 0.06*v + tremor(f, 0.008), lerp(0.1, 0.3, u) - 0.05*v + tremor(f, 0.006, 2), lerp(0.85, 0.95, u) - 0.1*v, roll=8)
    I["blink"] = {MK: [20]}

# ---- 06 look-away test 1: whip to JJ, whip back -> gift closer
@S("06", 78, "LOOK-AWAY 1: whip pan to JJ ('Hm?'), whip back: the gift is closer; she recoils")
def s06(f, lf, I):
    hide_char(MK)
    eye = (0.2, -2.6, 1.6)
    keys = [(0, dict()), (10, dict(rarm=(25, 40), larm=(25, 40), relb=60, lelb=60, head=(-3, 0, 8))), (26, dict(rarm=(25, 40), larm=(25, 40), relb=60, lelb=60, head=(-3, 0, 8)))]
    charp(JJ, lf, JJS, yaw_to(JJS, eye), keys)
    face(JJ, "curious" if lf < 10 else ("talk" if lf < 18 else "huh"), 1)
    gy, gp = yp_of(eye, (GIFT.location.x, GIFT.location.y, 0.32))
    jy, jp = yp_of(eye, head_c(JJS, dz=1.8))
    if 4 <= lf <= 32: set_key(head_c(JJS), (0.6, -2.3, 2.1), 80)
    if lf < 36:
        g0y, g0p = yp_of(eye, (0.0, 0.55, 0.32)); g1y, g1p = yp_of(eye, (0.05, -0.2, 0.32))
        a = whip_t(lf, 0, 8); b = whip_t(lf, 28, 36)
        y = lerp(lerp(g0y, jy, a), g1y, b); p = lerp(lerp(g0p, jp, a), g1p, b)
        pov(f, eye, y, p, 36)
        I["mblur"] = (0 < lf < 9) or (27 < lf < 37)
    else:
        k = seg(lf, 36, 42)
        pov(f, (eye[0], eye[1] - 0.12*k, eye[2] + 0.03*k), gy, gp + 3*k, 36 - 4*math.exp(-(lf - 36)/3.0), shake=1.2*math.exp(-(lf - 36)/10.0) + 0.3)
        u = seg(lf, 37, 41)
        arm_to_screen(ARM_R, AR, lerp(0.95, 0.72, u) + tremor(f, 0.01), lerp(-0.1, 0.22, u) + tremor(f, 0.008, 1), 0.7, roll=14)
    I["faces"] = [JJ] if 9 <= lf <= 27 else []; I["blink"] = {JJ: [22]}

# ---- 07 Mikey drops the cookie
COOKIE_DROP = {}
@S("07", 48, "Mikey shocked, 'What?!', drops his cookie")
def s07(f, lf, I):
    hide_char(JJ); cam = (-0.1, -2.4, 1.6)
    keys = [(0, dict(rarm=(10, 10), relb=20, larm=(55, 8), lelb=75)), (5, dict(**SHOCKA, lean=-8, head=(-6, 0, 0)))]
    charp(MK, lf, MKP, yaw_to(MKP, cam), keys, z=0.06*math.sin(math.pi*clamp01((lf - 4)/6)) if 4 <= lf <= 10 else 0.0)
    face(MK, "neutral" if lf < 4 else ("scream" if lf < 18 else "shock"), 1)
    if lf >= 8:
        hide_tree(COOKIE, True); hide_tree(COOKIE_F, False)
        if "p0" not in COOKIE_DROP:
            bpy.context.view_layer.update(); COOKIE_DROP["p0"] = (MK.arm.matrix_world @ MK.P["L_Arm_Bottom"].tail).copy() if not MOCK else Vector((MKP[0], MKP[1], 1.2))
        p0 = COOKIE_DROP["p0"]; t = (lf - 8)/24.0
        z = max(0.03, p0.z - 4.9*t*t); COOKIE_F.location = (p0.x + 0.15*t, p0.y - 0.3*t, z)
        COOKIE_F.rotation_euler = (R(40 + 400*t), R(30 + 200*t), R(20))
    hc = Vector(head_c(MKP))
    zp = 3*math.exp(-max(0, lf - 5)/3.0) if lf >= 5 else 0
    pov_at(f, cam, (MKP[0], MKP[1], 1.5), 75 + zp, fstop=2.8, focus=(hc - Vector(cam)).length, shake=0.8 if 5 <= lf <= 12 else 0.15)
    set_key(tuple(hc), (-0.3, 0.4, 2.3), 80)
    I["faces"] = [MK]

# ---- 08 look-away test 2: whip to the window, whip back -> closer again
@S("08", 60, "LOOK-AWAY 2 (test): whip pan to the snowy window, whip back: closer again")
def s08(f, lf, I):
    eye = (0.2, -2.6, 1.6)
    Pz(JJ, 1, (JJS[0], JJS[1], 0), yaw_to(JJS, (WC.x, WC.y)) + 10)
    Pz(MK, 1, (MKP[0], MKP[1], 0), yaw_to(MKP, (WC.x, WC.y)), head=(-5, 0, 0)); face(MK, "curious", 1)
    wy, wp = yp_of(eye, (WC.x, WC.y, 1.75))
    g1y, g1p = yp_of(eye, (0.05, -0.2, 0.32)); g2y, g2p = yp_of(eye, (0.1, -0.95, 0.32))
    if lf < 34:
        a = whip_t(lf, 0, 8); b = whip_t(lf, 26, 34)
        pov(f, eye, lerp(lerp(g1y, wy, a), g2y, b), lerp(lerp(g1p, wp, a), g2p, b), 38)
        I["mblur"] = (0 < lf < 9) or (25 < lf < 35)
    else:
        k = seg(lf, 34, 40)
        pov(f, (eye[0], eye[1] - 0.1*k, eye[2]), g2y, g2p + 2*k, 38 - 5*math.exp(-(lf - 34)/3.0), shake=1.4*math.exp(-(lf - 34)/10.0) + 0.3)
        u = seg(lf, 35, 40)
        arm_to_screen(ARM_R, AR, lerp(0.95, 0.74, u) + tremor(f, 0.01), lerp(-0.1, 0.25, u) + tremor(f, 0.008), 0.7, roll=14)
        arm_to_screen(ARM_L, AL, lerp(0.05, 0.26, u) + tremor(f, 0.01, 3), lerp(-0.1, 0.22, u) + tremor(f, 0.008, 4), 0.72, roll=-12)
    I["faces"] = []

# ---- 09 JJ shock -> thinking
@S("09", 36, "JJ close-up: shock, then thinking")
def s09(f, lf, I):
    hide_char(MK); cam = (0.55, -2.9, 1.6)
    keys = [(0, dict(**SHOCKA, lean=-6)), (14, dict(rarm=(10, 6), larm=(40, 20), relb=20, lelb=110, head=(4, 0, -6)))]
    charp(JJ, lf, JJS, yaw_to(JJS, cam), keys)
    face(JJ, "shock" if lf < 13 else "think", 1)
    if lf >= 13: look(JJ, 1, 0.0, -0.25)
    hc = Vector(head_c(JJS))
    pov_at(f, cam, (JJS[0], JJS[1], 1.66), 36, fstop=2.4, focus=(hc - Vector(cam)).length, shake=0.6 if lf < 8 else 0.1)
    set_key(tuple(hc), (0.2, -2.2, 2.2), 70)
    I["faces"] = [JJ]; I["blink"] = {JJ: [24]}

# ---- 10 JJ's idea
IDEA = {}
@S("10", 72, "JJ's idea: bulb, fist by his eye ('watch it'), then points at the gift")
def s10(f, lf, I):
    hide_char(MK); cam = (0.5, -2.95, 1.55)
    yaw = yaw_to(JJS, cam); hd = (-4, 0, -4)
    if not IDEA and not MOCK:
        Pz(JJ, 1, (JJS[0], JJS[1], 0), yaw, head=hd); face(JJ, "idea", 1)
        hc, up, fwd, sd = head_frame(JJ); eye = EYE_MK["L"].matrix_world.translation.copy()
        tgt = eye + sd*0.275 + fwd*0.06 + up*0.03
        bl = solve_arm(JJ, "L", lambda sh, el, hd_: (hd_ - tgt).length + (0.3 if hd_.z - el.z < 0.12 else 0.0))
        gp = Vector((0.1, -0.95, GH*0.8))
        br = solve_arm(JJ, "R", lambda sh, el, hd_: (hd_ - sh).normalized().angle(gp - sh), e_rng=(4, 6))
        IDEA.update(L=bl, R=br, bulb=(hc + up*0.2 - sd*0.6).copy())
    if MOCK and not IDEA: IDEA.update(L=(0, 88, -7, 74), R=(0, 60, 18, 4), bulb=Vector((JJS[0] - 0.4, JJS[1], 2.1)))
    L_, R_ = IDEA["L"], IDEA["R"]
    keys = [(0, dict(head=(0, 0, 0))), (6, dict(head=hd)), (10, dict(head=hd)),
            (20, dict(head=hd, larm=(L_[1], L_[2]), lelb=L_[3])), (40, dict(head=hd, larm=(L_[1], L_[2]), lelb=L_[3])),
            (50, dict(head=hd, larm=(L_[1], L_[2]), lelb=L_[3], rarm=(R_[1], R_[2]), relb=R_[3])), (71, dict(head=hd, larm=(L_[1], L_[2]), lelb=L_[3], rarm=(R_[1], R_[2]), relb=R_[3]))]
    charp(JJ, lf, JJS, yaw, keys)
    face(JJ, "think" if lf < 4 else "idea", 1)
    if lf >= 4:
        brows(JJ, ldz=0.03, lrot=-14, rdz=0.008, rrot=-4)
        if not MOCK: JJ.P["Lip"].scale = (1.05*JJ.lipb[0], 1, 1.9*JJ.lipb[1])
    if 4 <= lf <= 62:
        hide_tree(BULB, False); BULB.location = IDEA["bulb"]
        k = 0.85*(0.3 if lf == 4 else (1.18 if lf in (5, 6) else 1.0)); BULB.scale = (k, k, k)
    hc = Vector(head_c(JJS))
    _ty, _tp = yp_of(cam, (JJS[0], JJS[1], 1.8)); _gy, _ = yp_of(cam, (0.1, -0.95, 0.4))
    pov(f, cam, lerp(_ty, _gy, 0.32), _tp, lerp(28, 31, seg(lf, 0, 71)), bob=0.6, fstop=2.8, focus=(hc - Vector(cam)).length)
    set_key(tuple(hc), (0.4, -2.0, 2.1), 75)
    I["faces"] = [JJ]; I["caption_clear"] = True; I["blink"] = {JJ: [30]}

# ---- 11 Mikey sneezes -> her blink (black)
@S("11", 36, "Mikey: 'Ah... ah... CHOO!' (eyes shut) - she flinches: 4 black frames")
def s11(f, lf, I):
    hide_char(JJ); cam = (-0.1, -2.3, 1.6)
    yaw = yaw_to(MKS, cam)
    keys = [(0, dict(head=(0, 0, 0))), (18, dict(head=(-16, 0, 4), lean=-8, rarm=(20, 10), larm=(20, 10), relb=40, lelb=40)),
            (24, dict(head=(22, 0, -2), lean=16, rarm=(30, 10), larm=(30, 10), relb=70, lelb=70)), (31, dict(head=(16, 0, 0), lean=10, rarm=(30, 10), larm=(30, 10), relb=70, lelb=70))]
    charp(MK, lf, MKS, yaw, keys)
    face(MK, "curious" if lf < 6 else ("sneeze" if lf < 22 else "scream"), 1)
    if lf >= 22: eyes(MK, 1, True)
    hc = Vector(head_c(MKS))
    pov_at(f, cam, (MKS[0], MKS[1], 1.52), lerp(58, 62, seg(lf, 0, 22)), fstop=2.8, focus=(hc - Vector(cam)).length, shake=1.3 if lf >= 23 else 0.1)
    set_key(tuple(hc), (-0.1, -0.8, 2.2), 70)
    if lf >= 32: I["black"] = True
    I["faces"] = [MK] if lf < 20 else []; I["noblink"] = [MK]

# ---- 12 wide: gift on the coffee table, Mikey jumps back
@S("12", 42, "WIDE: the gift is now on the coffee table; Mikey jumps back screaming")
def s12(f, lf, I):
    hide_char(JJ)
    t = seg(lf, 4, 14)
    loc = lerpv(MKS, (-0.85, 1.85), t)
    z = 0.28*math.sin(math.pi*clamp01((lf - 4)/10)) if 4 <= lf <= 14 else 0
    keys = [(0, dict(head=(10, 0, 0))), (6, dict(**SHOCKA, lean=-10, rleg=20, lleg=-10)), (14, dict(**SHOCKA, lean=-6))]
    charp(MK, lf, loc, yaw_to(MKS, (0.2, -2.6)) + 15, keys, z=z)
    face(MK, "shock" if lf < 4 else "scream", 1)
    pov_at(f, (0.2, -2.6, 1.6), (-1.6, 1.15, 0.88), 28, shake=0.6 if lf < 12 else 0.25)
    arm_to_screen(ARM_R, AR, 0.8 + tremor(f, 0.01), 0.14 + tremor(f, 0.008), 0.75, roll=12)
    I["faces"] = []

# ---- 13 tree lights pop, gift steps closer each time
POPS = []   # absolute frames, filled after the table is built
@S("13", 54, "Tree lights pop off one by one - the gift is a step closer after each pop")
def s13(f, lf, I):
    Pz(JJ, 1, (JJS[0], JJS[1], 0), yaw_to(JJS, (0.2, -2.6)))
    Pz(MK, 1, (-0.85, 1.85, 0), yaw_to((-0.85, 1.85), (0.2, -2.6)) + 10, **SHOCKA, lean=-6); face(MK, "scared", 1)
    t = seg(lf, 0, 53)
    pov(f, (0.2, -2.6 + 0.1*t, 1.6), -6, -13, lerp(24, 26, t), shake=0.35)
    arm_to_screen(ARM_L, AL, 0.2 + tremor(f, 0.012), 0.12 + tremor(f, 0.01), 0.75, roll=-12)
    I["faces"] = []

# ---- 14 JJ + Mikey huddle, last pop
@S("14", 48, "JJ and Mikey huddle, trembling; the last lights and the star pop")
def s14(f, lf, I):
    cam = (-0.3, -2.95, 1.6); jp, mp = (1.75, -0.94), (2.15, -1.5)
    tr = 0.006*math.sin(f*2.9)
    Pz(JJ, 1, (jp[0] + tr, jp[1], 0), yaw_to(jp, cam) - 8, rarm=(60, -20), relb=60, larm=(30, 10), lelb=40, head=(-4, 6, 6), lean=-4)
    Pz(MK, 1, (mp[0] - tr, mp[1], 0), yaw_to(mp, cam) + 10, rarm=(35, 20), larm=(35, 20), relb=70, lelb=70, head=(-2, -8, -8), lean=-4)
    face(JJ, "scared", 1); face(MK, "scared" if not (16 <= lf <= 28) else "cry", 1)
    pov_at(f, cam, (1.95, -1.22, 1.74), 38, shake=0.3, fstop=4.0, focus=2.6)
    set_key((1.95, -1.22, 1.7), (0.9, -2.2, 2.2), 55)
    I["faces"] = [JJ, MK]; I["blink"] = {JJ: [8], MK: [38]}

# ---- 15 power cut
@S("15", 48, "POWER OUT: fire, lanterns, everything dies; only the purple glow; her shaking hands")
def s15(f, lf, I):
    jp, mp = (1.75, -0.94), (2.15, -1.5)
    Pz(JJ, 1, (jp[0], jp[1], 0), yaw_to(jp, (0.2, -2.6)), rarm=(70, 30), larm=(70, 30), relb=110, lelb=110, lean=-6)
    Pz(MK, 1, (mp[0], mp[1], 0), yaw_to(mp, (0.2, -2.6)), rarm=(118, 18), larm=(118, 18), relb=125, lelb=125)
    face(JJ, "scared", 1); face(MK, "scared", 1)
    pov(f, (0.2, -2.6, 1.6), 3, -20, 30, roll=3, shake=0.5)
    arm_to_screen(ARM_R, (0.38, -0.55, 0.12), 0.8 + tremor(f, 0.012), 0.17 + tremor(f, 0.01), 0.9, roll=-9)
    arm_to_screen(ARM_L, (-0.38, -0.55, 0.12), 0.19 + tremor(f, 0.012, 2), 0.2 + tremor(f, 0.01, 3), 0.9, roll=11)
    I["faces"] = []; I["noblink"] = [JJ, MK]

# ---- 16 darkness: glow steps closer, she crouches, then 1.2 s of black silence
@S("16", 73, "DARK: she crouches; the glow blinks out and comes back closer; then 1.2 s black silence")
def s16(f, lf, I):
    jp, mp = (1.75, -0.94), (2.15, -1.5)
    Pz(JJ, 1, (jp[0], jp[1], 0), yaw_to(jp, (0.2, -2.6)), rarm=(70, 30), larm=(70, 30), relb=110, lelb=110, lean=-6)
    Pz(MK, 1, (mp[0], mp[1], 0), yaw_to(mp, (0.2, -2.6)), rarm=(118, 18), larm=(118, 18), relb=125, lelb=125)
    face(JJ, "scared", 1); face(MK, "scared", 1)
    c = seg(lf, 2, 30)
    pov(f, (0.2, -2.6, lerp(1.6, 0.95, c)), lerp(3, 2, c), lerp(-20, -24, c), lerp(30, 26, c), roll=3, shake=0.7)
    arm_to_screen(ARM_R, (0.38, -0.55, 0.12), 0.78 + tremor(f, 0.015), 0.18 + tremor(f, 0.012), 0.85, roll=-9)
    arm_to_screen(ARM_L, (-0.38, -0.55, 0.12), 0.22 + tremor(f, 0.015, 2), 0.2 + tremor(f, 0.012, 3), 0.85, roll=11)
    if lf >= 44: I["black"] = True
    I["faces"] = []; I["noblink"] = [JJ, MK]

# ---- 17 JUMPSCARE
@S("17", 54, "JUMPSCARE: flint sparks, her lantern flares - gift 1.4 m away, lid bursts, tag flies, purple rays")
def s17(f, lf, I):
    hide_char(JJ); hide_char(MK)
    cam = (0.2, -2.6, 0.9); tgt = (0.05, -1.32, 0.45)
    hit = lf >= 8
    if not hit:
        pov_at(f, cam, tgt, 24, roll=3, shake=0.5, bob=0.5)
    else:
        k = lf - 8
        punch = -5*math.exp(-k/2.5)*(1 if k > 0 else 0.6)
        sh = 3.0*math.exp(-k/3.0) if k <= 8 else 0.4
        pov_at(f, cam, tgt, 19 + punch, roll=12, shake=sh, bob=0.5)
        I["mblur"] = k <= 7
    # hands: right hand strikes flint (lower right), left holds her lantern (lower left)
    arm_to_screen(ARM_R, AR, 0.74 + tremor(f, 0.01), 0.16 + (0.03 if lf in (1, 4, 6) else 0), 0.7, roll=10)
    arm_to_screen(ARM_L, AL, 0.24 + tremor(f, 0.008, 2), 0.24, 0.72, roll=-10)
    bpy.context.view_layer.update()
    hw = 36.0/cd.lens; hh = hw*9/16
    lp = Vector(((0.24 - 0.5)*hw*0.72, (0.24 - 0.5)*hh*0.72 - 0.27, -0.72))
    lantern_at(world_of_cam(lp))
    if lf < 8:
        on = lf in (1, 2, 4, 5, 6)
        sp = Vector(((0.74 - 0.5)*hw*0.7, (0.22 - 0.5)*hh*0.7 + 0.03, -0.66))
        for o, off in SPARKS:
            hide_tree(o, not on); o.location = sp + off*(1 + 0.6*(lf % 3))
        SPARK_L.location = sp; SPARK_L.data.energy = 18 if on else 0
        LV["herlant"] = 0.0
    else:
        LV["herlant"] = 1.6*math.exp(-(lf - 8)/2.0) + 1.0
    # lid bursts up, tag flies at her, purple rays
    if hit:
        u = clamp01((lf - 8)/7.0); u = 1 - (1 - u)**3; d = max(0, lf - 15)/38.0
        LID.location = lerpv((0, 0, GH), (-0.16, 0.02, GH + 0.27 + 0.04*d), u); LID.rotation_euler = lerpv((0, 0, 0), (R(26 + 6*d), R(-16), R(12 + 8*d)), u)
        bpy.context.view_layer.update()
        if "tag0" not in IDEA: IDEA["tag0"] = TAG.matrix_world.translation.copy()
        TAG.parent = None; TAG.matrix_parent_inverse = Matrix.Identity(4)
        TAG.location = lerpv(tuple(IDEA["tag0"]), (0.44, -1.62 - 0.15*d, 0.92 + 0.05*d), u); TAG.rotation_euler = lerpv((R(8), 0, R(-12)), (R(18 + 30*d), R(-32), R(22 + 40*d)), u); hide_tree(TAG_STR, True)
        hide_tree(BURST, False); BURST.location = (GIFT.location.x, GIFT.location.y, GH); s_ = lerp(0.25, 0.8, u) + 0.1*d; BURST.scale = (s_, s_, s_*1.06)
        hide_tree(PUFF, False); PUFF.location = GIFT.location; PUFF.scale = (1 + 0.6*u,)*3
        FLASH_L.location = (GIFT.location.x, GIFT.location.y, GH + 0.12); FLASH_L.data.energy = 40 + 140*math.exp(-(lf - 8)/4.0)
        SCARE_L.location = (-0.55, -2.5, 1.0); SCARE_L.data.energy = 45
    I["faces"] = []

# ---- 18 clever turn: she gestures, JJ + Mikey take both sides and stare
@S("18", 48, "CLEVER TURN: her hand points at JJ, at Mikey, at the gift - they stand on both sides and stare")
def s18(f, lf, I):
    cam = (0.2, -3.6, 1.05)
    st = lf >= 32
    for c, p, s_ in ((JJ, JJT, -1), (MK, MKT, 1)):
        yc = yaw_to(p, cam); yg = yaw_to(p, (GIFT.location.x, GIFT.location.y))
        Pz(c, 1, (p[0], p[1], 0), lerp(yc, yg, seg(lf, 30, 36)), head=(lerp(0, 24, seg(lf, 30, 36)), 0, 0), lean=lerp(0, 8, seg(lf, 30, 36)),
           rarm=(10, 8), larm=(10, 8), relb=20, lelb=20)
        face(c, "stare" if st else "curious", 1)
        if st: look(c, 1, 0.25, 0)
    pov_at(f, cam, (0.1, -1.0, 1.05), 19, shake=0.15)
    set_key((0.05, -0.75, 1.6), (0.3, -2.4, 0.5), 90, col="ffb060", size=2.0)
    # pointing hand: JJ -> Mikey -> gift
    bpy.context.view_layer.update()
    pts = [w2c(sc, CAM, Vector(head_c(JJT, dz=1.25))), w2c(sc, CAM, Vector(head_c(MKT, dz=1.25))), w2c(sc, CAM, Vector((GIFT.location.x, GIFT.location.y, 0.4)))]
    a = seg(lf, 4, 12); b = seg(lf, 16, 24); c_ = seg(lf, 26, 32)
    sx = lerp(lerp(lerp(0.9, pts[0].x, a), pts[1].x, b), pts[2].x, c_); sy = lerp(lerp(lerp(0.05, pts[0].y, a), pts[1].y, b), pts[2].y, c_)
    sx = 0.5 + (sx - 0.5)*0.75; sy = 0.12 + (sy - 0.12)*0.5
    arm_to_screen(ARM_R, AR, sx, sy, 0.8, roll=6)
    lantern_at((0.6, -2.55, 0.0))
    I["faces"] = [JJ, MK] if lf < 30 else []; I["noblink"] = [JJ, MK] if st else []

# ---- 19 JJ stares
@S("19", 40, "JJ close-up (low angle): staring at the gift without blinking")
def s19(f, lf, I):
    cam = (0.3, -2.4, 0.95)
    Pz(JJ, 1, (JJT[0], JJT[1], 0), yaw_to(JJT, (GIFT.location.x, GIFT.location.y)) + 12, head=(22, 0, 0), lean=8, rarm=(20, 15), larm=(20, 15), relb=40, lelb=40)
    face(JJ, "stare", 1); look(JJ, 1, 0.1, 0.0)
    Pz(MK, 1, (MKT[0], MKT[1], 0), yaw_to(MKT, (GIFT.location.x, GIFT.location.y)), head=(22, 0, 0), lean=8, rarm=(10, 8), larm=(10, 8), relb=20, lelb=20); face(MK, "stare", 1)
    hc = Vector(head_c(JJT, dz=1.68))
    pov_at(f, cam, (JJT[0], JJT[1], 1.86), lerp(27, 30, seg(lf, 0, 39)), fstop=2.8, focus=(hc - Vector(cam)).length)
    set_key(tuple(hc), (0.5, -2.0, 0.7), 55, col="ffc080")
    lantern_at((0.6, -2.55, 0.0))
    I["faces"] = [JJ]; I["noblink"] = [JJ, MK]

# ---- 20 Mikey stares (comic hold, eyelid twitch)
@S("20", 56, "Mikey close-up: staring, eyelid trembling, refusing to blink (comic hold)")
def s20(f, lf, I):
    cam = (0.05, -2.4, 0.95)
    Pz(MK, 1, (MKT[0], MKT[1], 0), yaw_to(MKT, (GIFT.location.x, GIFT.location.y)) - 12, head=(22, 0, 0), lean=8, rarm=(20, 15), larm=(20, 15), relb=40, lelb=40)
    face(MK, "stare", 1); look(MK, 1, 0.1, 0)
    Pz(JJ, 1, (JJT[0], JJT[1], 0), yaw_to(JJT, (GIFT.location.x, GIFT.location.y)), head=(22, 0, 0), lean=8, rarm=(10, 8), larm=(10, 8), relb=20, lelb=20); face(JJ, "stare", 1)
    if 18 <= lf <= 42 and not MOCK:
        tw = 0.18 + 0.16*math.sin(lf*2.6)
        for s_ in ("R", "L"): MK.P[f"{s_}_Upper_Eyelid"].location.x = tw
    hc = Vector(head_c(MKT, dz=1.68))
    pov_at(f, cam, (MKT[0], MKT[1], 1.86), lerp(27, 31, seg(lf, 0, 55)), fstop=2.8, focus=(hc - Vector(cam)).length)
    set_key(tuple(hc), (-0.1, -2.0, 0.7), 55, col="ffc080")
    lantern_at((0.6, -2.55, 0.0))
    I["faces"] = [MK]; I["noblink"] = [JJ, MK]

# ---- 21 she kneels and opens it
@S("21", 48, "She kneels and lifts the lid with both hands - warm light inside")
def s21(f, lf, I):
    Pz(JJ, 1, (JJT[0], JJT[1], 0), yaw_to(JJT, (GIFT.location.x, GIFT.location.y)), head=(22, 0, 0))
    Pz(MK, 1, (MKT[0], MKT[1], 0), yaw_to(MKT, (GIFT.location.x, GIFT.location.y)), head=(22, 0, 0))
    t = seg(lf, 0, 14)
    pov_at(f, lerpv((0.2, -2.75, 1.05), (0.15, -2.5, 0.98), t), (0.05, -1.32, lerp(0.42, 0.55, seg(lf, 14, 40))), 30, shake=0.2)
    u = seg(lf, 14, 34)
    LID.location = (0.0, -0.04*u, GH + 0.5*u); LID.rotation_euler = (R(-14*u), 0, 0)
    bpy.context.view_layer.update()
    for arm, anc, sx_ in ((ARM_R, AR, 1), (ARM_L, AL, -1)):
        side = LID.matrix_world @ Vector((sx_*(GS/2 + 0.08), -0.05, 0.03))
        cp = cam_space(side)
        reach = seg(lf, 2, 12)
        rest = Vector((sx_*0.3, -0.35, -0.6))
        arm_to_point(arm, anc, tuple(rest.lerp(cp, reach)), roll=-sx_*6)
    if lf >= 16:
        hide_tree(GLOBE, False); GLOBE.parent = None; GLOBE.location = (GIFT.location.x, GIFT.location.y, GH - 0.19); GLOBE.scale = (1.1, 1.1, 1.1)
        GLOBE.rotation_euler = (0, 0, R(yaw_to((GIFT.location.x, GIFT.location.y), H)))
        OPEN_L.location = (GIFT.location.x, GIFT.location.y, GH + 0.05); OPEN_L.data.energy = 35*seg(lf, 16, 30)
    lantern_at((0.6, -2.55, 0.0))
    I["faces"] = []

# ---- 22 the snow globe
@S("22", 66, "PAYOFF: a snow globe of JJ's house; she shakes it, snow falls, warm light returns")
def s22(f, lf, I):
    cam = (0.2, -2.85, 1.2)
    LID.parent = None; LID.location = (0.62, -1.45, 0.0); LID.rotation_euler = (0, 0, R(25))
    happy = lf >= 26
    for c, p in ((JJ, JJT), (MK, MKT)):
        Pz(c, 1, (p[0], p[1], -0.33), yaw_to(p, cam), rleg=0, lleg=0, rknee=92, lknee=92, head=(4, 0, 0), rarm=(20, 10), larm=(20, 10), relb=30, lelb=30)
        face(c, "joy" if happy else "curious", 1); look(c, 1, 0.2, 0)
    if happy and not MOCK: brows(JJ, rdz=0.012, rrot=0, ldz=0.012, lrot=0); show_smile(True)
    pov_at(f, cam, (0.1, -0.85, 1.27), 30, fstop=16.0, focus=1.4)
    sh = 0.035*math.sin(lf*1.6) if 6 <= lf <= 22 else 0.0
    hide_tree(GLOBE, False); GLOBE.scale = (0.85, 0.85, 0.85); GLOBE.parent = CAM; GLOBE.matrix_parent_inverse = Matrix.Identity(4)
    GLOBE.location = (0.02 + sh, -0.13 + abs(sh)*0.5, -0.9); GLOBE.rotation_euler = (R(-80), 0, R(-8 + 300*sh))
    arm_to_point(ARM_R, (0.62, -0.5, 0.0), (0.03 + sh, -0.19 + abs(sh)*0.5, -0.9), roll=-4)
    if lf >= 6:
        k = clamp01((lf - 6)/16.0)
        for i, (o, p0) in enumerate(GFLAKES):
            a = (lf - 6)*0.35 + i; rad = math.hypot(p0.x, p0.y)
            fall = max(0.0, (lf - 22)/44.0)
            z = 0.22 - ((0.22 - p0.z)*(1 - k) + (i % 7)*0.018*k) - 0.05*fall*(1 + i % 3) if lf > 22 else 0.1 + 0.12*k*((i*37) % 10)/10
            o.location = (rad*math.cos(a), rad*math.sin(a), max(0.09, min(0.22, z)))
    set_key((0.05, -0.75, 1.4), (1.3, -2.0, 2.6), 120, size=2.2)
    I["faces"] = [JJ, MK]; I["blink"] = {JJ: [50], MK: [12]}

# ---- 23 JJ "Phew" -> big smile
@S("23", 42, "JJ close-up: 'Phew' (relief), then his big smile")
def s23(f, lf, I):
    cam = (0.25, -2.6, 1.2)
    keys = [(0, dict(rleg=0, lleg=0, rknee=92, lknee=92, head=(-8, 0, 0), rarm=(20, 10), larm=(20, 10), relb=30, lelb=30)),
            (14, dict(rleg=0, lleg=0, rknee=92, lknee=92, head=(-2, 0, 6), rarm=(40, 20), larm=(40, 20), relb=80, lelb=80))]
    charp(JJ, lf, JJT, yaw_to(JJT, cam), keys, z=-0.33)
    hide_char(MK)
    if lf < 13: face(JJ, "relief", 1); eyes(JJ, 1, True)
    else:
        face(JJ, "joy", 1)
        if not MOCK: brows(JJ, rdz=0.012, rrot=0, ldz=0.012, lrot=0); show_smile(True)
    hc = Vector(head_c(JJT, z=-0.33))
    pov_at(f, cam, (JJT[0], JJT[1], 1.38), 34, fstop=2.8, focus=(hc - Vector(cam)).length)
    set_key(tuple(hc), (-0.4, -2.0, 2.0), 90)
    I["faces"] = [JJ]; I["noblink"] = [JJ]; I["blink"] = {JJ: [32]}

# ---- 24 Mikey "Wow" cheering
@S("24", 36, "Mikey close-up: 'Wow!' cheering, bouncing on his knees")
def s24(f, lf, I):
    cam = (0.15, -2.6, 1.2)
    b = 0.04*abs(math.sin(lf*0.5)) if lf >= 6 else 0
    keys = [(0, dict(rleg=0, lleg=0, rknee=92, lknee=92, rarm=(30, 10), larm=(30, 10), relb=40, lelb=40)), (6, dict(rleg=0, lleg=0, rknee=92, lknee=92, **CHEER))]
    charp(MK, lf, MKT, yaw_to(MKT, cam), keys, z=-0.33 + b)
    hide_char(JJ)
    face(MK, "talk" if 2 <= lf <= 14 else "joy", 1)
    hc = Vector(head_c(MKT, z=-0.33))
    pov_at(f, cam, (MKT[0], MKT[1], 1.42), 30, fstop=4.0, focus=(hc - Vector(cam)).length)
    set_key(tuple(hc), (0.6, -2.0, 2.0), 90)
    I["faces"] = [MK]

# ---- 25 group hug
@S("25", 48, "Group hug: JJ and Mikey lean in to her from both sides")
def s25(f, lf, I):
    cam = (0.2, -2.65, 1.2)
    t = seg(lf, 2, 16)
    for c, p in ((JJ, (0.58, -1.35)), (MK, (-0.18, -1.35))):
        q = (p[0], lerp(p[1], -1.5, t))
        Pz(c, 1, (q[0], q[1], -0.33), yaw_to(q, cam), rleg=0, lleg=0, rknee=92, lknee=92, lean=lerp(0, 10, t),
           rarm=(lerp(20, 68, t), lerp(10, -22, t)), larm=(lerp(20, 68, t), lerp(10, -22, t)), relb=lerp(30, 15, t), lelb=lerp(30, 15, t), head=(lerp(0, -4, t), 0, 0))
        face(c, "joy", 1)
    if not MOCK: show_smile(True)
    bump = 0.04*math.sin(math.pi*clamp01((lf - 14)/10)) if 14 <= lf <= 24 else 0
    pov_at(f, (cam[0], cam[1] - bump, cam[2]), (0.2, -1.2, 1.42), 22, roll=2*bump/0.04)
    set_key((0.2, -1.45, 1.35), (0.2, -2.3, 2.0), 110, size=2.4)
    hide_tree(GLOBE, False); GLOBE.scale = (0.8, 0.8, 0.8); GLOBE.parent = CAM; GLOBE.matrix_parent_inverse = Matrix.Identity(4)
    GLOBE.location = (0.05, -0.3, -0.75); GLOBE.rotation_euler = (R(-75), 0, R(-6))
    arm_to_point(ARM_R, (0.62, -0.5, 0.0), (0.06, -0.36, -0.75), roll=-4)
    I["faces"] = [JJ, MK]; I["blink"] = {JJ: [40], MK: [30]}

# ---- 26 the twist: she blinks, the globe is gone; new gift under the tree
@S("26", 78, "TWIST: she blinks (4 black frames) - the globe is gone from her hand; whip to the tree: a new black gift with a green turtle tag")
def s26(f, lf, I):
    cam = (0.2, -2.65, 1.2)
    Pz(JJ, 1, (1.6, -2.4, -0.33), yaw_to((1.6, -2.4), cam), rleg=0, lleg=0, rknee=92, lknee=92); face(JJ, "joy", 1)
    Pz(MK, 1, (-0.7, -1.75, -0.33), yaw_to((-0.7, -1.75), cam), rleg=0, lleg=0, rknee=92, lknee=92); face(MK, "joy", 1)
    hy, hp = 2.0, -30.0
    gy, gp = yp_of(cam, (G2_POS[0], G2_POS[1], 0.32))
    a = whip_t(lf, 38, 46)
    if lf < 38: pov(f, cam, hy, hp, 35, shake=0.2 if lf < 16 else 0.5)
    elif lf <= 46: pov(f, cam, lerp(hy, gy, a), lerp(hp, gp, a), 35); I["mblur"] = True
    else:
        t = seg(lf, 46, 77); pov(f, cam, gy, gp, lerp(35, 62, t), shake=0.25)
    if lf < 38:
        hand = (0.0, -0.1, -0.55)
        if lf < 12:
            hide_tree(GLOBE, False); GLOBE.scale = (0.8, 0.8, 0.8); GLOBE.parent = CAM; GLOBE.matrix_parent_inverse = Matrix.Identity(4)
            GLOBE.location = (0.0, -0.04, -0.55); GLOBE.rotation_euler = (R(-62), 0, R(-6))
        tm = tremor(f, 0.006) if lf >= 16 else 0
        arm_to_point(ARM_R, (0.5, -0.55, 0.0), (hand[0] + tm, hand[1] - 0.04, hand[2]), roll=-4)
    if 12 <= lf <= 15: I["black"] = True
    I["faces"] = []

# ---- 27 Mikey horrified
@S("27", 42, "Mikey's horrified close-up - DON'T BLINK")
def s27(f, lf, I):
    cam = (0.2, -2.65, 1.2); mp = (-0.7, -1.75)
    hide_char(JJ)
    keys = [(0, dict(rleg=0, lleg=0, rknee=92, lknee=92, rarm=(20, 10), larm=(20, 10), relb=30, lelb=30)), (4, dict(rleg=0, lleg=0, rknee=92, lknee=92, **SHOCKA, lean=-8))]
    charp(MK, lf, mp, yaw_to(mp, cam), keys, z=-0.33)
    face(MK, "scream" if lf >= 2 else "shock", 1)
    k = max(0, lf - 2)
    pov_at(f, cam, (mp[0], mp[1], 1.47), 28 + 4*math.exp(-k/3.0)*(1 if lf >= 2 else 0), roll=10 if lf >= 2 else 0, shake=2.0*math.exp(-k/4.0) + 0.2, fstop=5.6, focus=(Vector(head_c(mp, z=-0.33)) - Vector(cam)).length)
    set_key(head_c(mp, z=-0.33), (0.6, -2.4, 1.0), 70, col="d6c2ff")
    I["faces"] = [MK]; I["noblink"] = [MK]; I["caption_clear"] = True; I["mblur"] = 2 <= lf <= 7

# ---- 28 end card
@S("28", 47, "Black: PART 2?")
def s28(f, lf, I):
    I["black"] = True

# ---------------- absolute frame table ----------------
fcur = 1
for sid, n, fn, desc in SHOTLIST: ST[sid] = fcur; fcur += n
assert fcur - 1 == NF, ("frames", fcur - 1)
SHOT_OF = {}
for sid, n, fn, desc in SHOTLIST:
    for k in range(n): SHOT_OF[ST[sid] + k] = (sid, k, fn)
POPS[:] = [F("13", 12), F("13", 36), F("14", 30)]
F_DROP = F("07", 8)
F_CUT = F("15", 4)
F_GLOWOFF = [(F("15", 30), 4), (F("16", 14), 4), (F("16", 32), 4)]
F_SCARE = F("17", 0); F_TURN = F("18", 0); F_REST = F("22", 18); F_BLINK = F("26", 13)
GIFT_TL = [(1, (0.0, 0.55, 0.0)), (F("06", 17), (0.05, -0.2, 0.0)), (F("08", 17), (0.1, -0.95, 0.0)), (F("11", 33), (CT[0], CT[1], 0.51)),
           (POPS[0] + 2, (0.6, 0.9, 0.0)), (POPS[1] + 2, (0.4, 0.3, 0.0)), (POPS[2] + 2, (0.5, -0.5, 0.0)),
           (F_GLOWOFF[0][0] + 1, (0.35, -0.8, 0.0)), (F_GLOWOFF[1][0] + 1, (0.2, -1.05, 0.0)), (F("16", 50), (0.05, -1.32, 0.0))]

def gift_state(f):
    pos = GIFT_TL[0][1]
    for fr, p in GIFT_TL:
        if f >= fr: pos = p
    GIFT.location = pos; GIFT.rotation_euler = (0, 0, R(yaw_to(pos[:2], H)))
    on_table = f >= GIFT_TL[3][0]
    for o in sc.objects:
        if o.name.startswith(("plate", "mug", "lant_table")): hide_tree(o, on_table)
    if f >= F_DROP: hide_tree(COOKIE, True)
    if F_SCARE + 8 <= f:
        TAG.parent = None; TAG.matrix_parent_inverse = Matrix.Identity(4); TAG.location = (0.42, -1.85, 0.008); TAG.rotation_euler = (R(90), 0, R(30)); hide_tree(TAG_STR, True)
    if f >= ST["22"]:
        LID.parent = None; LID.location = (0.62, -1.45, 0.0); LID.rotation_euler = (0, 0, R(25))
    if f >= F_BLINK: G2.location = (G2_POS[0], G2_POS[1], 0.0); G2.rotation_euler = (0, 0, R(yaw_to(G2_POS, (0.2, -2.65))))
    else: G2.location = (0, 0, -30)
    return pos

GROUPS = ("fire", "tree", "lantern", "moon", "room", "gift", "outside", "sky", "globe", "fx", "beam", "handfill", "herlant", "gift2")
def light_state(f, I):
    LV.clear(); LV.update({g: 1.0 for g in GROUPS}); LV["herlant"] = 0.0; LV["gift2"] = 1.0
    world = 0.35; dim = 1.0
    # tree bulbs: groups pop off at POPS; all back at F_REST
    n_off = sum(1 for p in POPS if f >= p + 1) if f < F_REST else 0
    for gi, grp in enumerate(BULB_GROUPS):
        for o in grp: o.hide_render = gi < n_off; o.hide_viewport = gi < n_off
    hide_tree(STAR, n_off >= 3)
    tree_frac = 1 - n_off/3.0
    for p in POPS:
        if f == p: POP_L.data.energy = 900; I["pop"] = True
        if p + 1 <= f <= p + 2: dim = 0.05; I["dip"] = True
    if f not in POPS: POP_L.data.energy = 0
    # power cut / darkness
    dark = F_CUT <= f < F_REST
    if dark:
        k = f - F_CUT
        lv(fire=0.03 if k >= 0 else 1, lantern=0 if k >= 4 else 1, room=0 if k >= 8 else 1, outside=0 if k >= 8 else 1, fx=0)
        if k >= 8: lv(moon=0.12, sky=0.4, gift=1.25, beam=0.4, handfill=0.55); world = 0.04
        for _L in (GIFT_L, GIFT_L2): _L.data.cutoff_distance = 5.0
        tree_frac = 0.0
        for g0, n in F_GLOWOFF:
            if g0 <= f < g0 + n: LV["gift"] = 0.0; LV["handfill"] = 0.08; I["glowoff"] = True
        if f >= F_SCARE:
            k2 = f - F_SCARE
            if k2 < 8: lv(gift=0.0, moon=0.08, handfill=0.35)
            else: lv(gift=1.5, room=0.2, fire=0.25, beam=0.5, handfill=0.9, moon=0.2)
        if f >= F_TURN:
            lv(gift=0.75, room=0.35, fire=0.15, moon=0.3, beam=0.5, handfill=0.8, herlant=1.2); world = 0.06
            SCARE_L.location = (0.6, -2.55, 0.4); SCARE_L.data.energy = 30
    if f >= F_TURN: LV["herlant"] = max(LV["herlant"], 1.2 if f < F_REST + 30 else 0.0)
    if f >= F_REST - 18 and f < F_REST:
        lv(gift=0.75, room=0.35, fire=0.15, moon=0.3, beam=0.5, handfill=0.8, herlant=1.2)
    if f >= F_REST:
        u = ease((f - F_REST)/24.0)
        lv(fire=lerp(0.15, 1.3, u), lantern=lerp(0, 1.3, u), room=lerp(0.35, 1.6, u), moon=lerp(0.3, 1.0, u), gift=lerp(0.75, 0.3, u), outside=u, beam=lerp(0.5, 1.0, u), fx=1, herlant=lerp(1.2, 0.0, u))
        world = lerp(0.06, 0.35, u); tree_frac = lerp(0.0, 1.3, u)
        SCARE_L.location = (0.6, -2.55, 0.4); SCARE_L.data.energy = 30*(1 - u)
        if f >= F("22", 0) + 66 + 42 + 36: lv(gift=0.0)          # from the hug on the open box is just a box
    LV["tree"] = 1.0
    for L, en in TREE_L_BASE: L.data.energy = en*tree_frac*dim
    # gift glow breathes slowly (never moves)
    if LV["gift"] > 0: LV["gift"] *= 1.0 + 0.12*math.sin(f*0.21)
    I["dark"] = dark; I["dim"] = dim; I["world"] = world
def apply_lights(I):
    for g in GROUPS:
        if g == "tree": continue
        set_group(g, LV[g]*I["dim"])
    WORLD_BG.default_value = I["world"]*I["dim"]

# blink schedules (every 2-4 s)
BLINKS = {}
for c, sd in ((JJ, 3), (MK, 9)):
    rb = random.Random(sd); fr = rb.randint(20, 50); BLINKS[c] = []
    while fr < NF: BLINKS[c].append(fr); fr += rb.randint(48, 96)

def apply(f):
    I = {"black": False, "mblur": False, "faces": [], "noblink": [], "blink": {}}
    reset()
    hide_tree(SPARKS[0][0], True)
    for o, _ in SPARKS: hide_tree(o, True)
    SPARK_L.data.energy = 0; OPEN_L.data.energy = 0; OPEN_L.location = (0, 0, -20)
    HL.parent = None; HL.location = (0, 0, -20)
    for o, p0 in GFLAKES: o.location = p0
    sid, lf, fn = SHOT_OF[f]
    gift_state(f)
    light_state(f, I)
    fn(f, lf, I)
    apply_lights(I)
    # blinks
    for c in CHARS:
        if c in I["noblink"]: continue
        loc_bl = [ST[sid] + x for x in I["blink"].get(c, [])] if c in I["blink"] else BLINKS[c]
        if any(b <= f <= b + 2 for b in loc_bl): eyes(c, 1, True)
    if I["black"]:
        for g in GROUPS: set_group(g, 0.0)
    return I

def gift_seen(I):
    if I["black"] or I.get("dip") or I.get("glowoff"): return False
    if I.get("dark") and f_scare_dark(I): return False
    bpy.context.view_layer.update()
    pts = [GIFT.matrix_world @ Vector((x, y, z)) for x in (-0.3, 0.3) for y in (-0.3, 0.3) for z in (0.0, 0.6)]
    for p in pts:
        q = w2c(sc, CAM, p)
        if q.z > 0 and 0 <= q.x <= 1 and 0 <= q.y <= 1: return True
    return False
def f_scare_dark(I): return False

# ---------------- precompute every frame: camera keys, rule check, framing check ----------------
fr_arg = arg("--frames")
F0, F1 = (int(x) for x in fr_arg.split("-")) if fr_arg else (1, NF)
LOG = JOB == 0
INFO = {}
CAMK = []
prev_q = None; prev_pos = None; prev_seen = None
CHECK_AT = {}
for sid, n, fn, desc in SHOTLIST: CHECK_AT[ST[sid] + n//2] = sid; CHECK_AT[ST[sid] + n - 3] = sid
t0 = time.time()
for f in range(1, NF + 1):
    I = apply(f); INFO[f] = {k: v for k, v in I.items() if k in ("black", "mblur")}
    bpy.context.view_layer.update()
    q = CAM.rotation_quaternion.copy()
    if prev_q is not None and q.dot(prev_q) < 0: q.negate()
    prev_q = q; CAMK.append((f, CAM.location.copy(), q.copy(), cd.lens))
    pos = tuple(round(v, 4) for v in GIFT.location); seen = gift_seen(I)
    if LOG and prev_pos is not None and pos != prev_pos:
        ok = (not seen) and (not prev_seen)
        print(f"RULE f{f} ({SHOT_OF[f][0]}+{SHOT_OF[f][1]}) gift {prev_pos} -> {pos}: seen_before={prev_seen} seen_after={seen} {'OK' if ok else 'VIOLATION'}", flush=True)
    prev_pos, prev_seen = pos, seen
    if LOG and f in CHECK_AT and not I["black"]:
        for line in framing(CAM.location):
            nm = line.split(":")[0]; need = any(c.name == nm for c in I["faces"])
            extra = ""
            if need and I.get("caption_clear"):
                try:
                    top = float(line.split("top=")[1].split()[0]); extra = " CAPTION_OK" if top <= 0.84 else " CAPTION_OVERLAP"
                except Exception: pass
            print(f"FRAMING f{f} shot{CHECK_AT[f]} {'[face]' if need else '[bg]'} {line}{extra}", flush=True)
try: bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
except Exception as ex: print("interp pref n/a", repr(ex))
for f, l_, q_, ln in CAMK:
    CAM.location = l_; CAM.rotation_quaternion = q_; cd.lens = ln
    CAM.keyframe_insert("location", frame=f); CAM.keyframe_insert("rotation_quaternion", frame=f); cd.keyframe_insert("lens", frame=f)
for fc in (CAM.animation_data.action.fcurves if CAM.animation_data and CAM.animation_data.action and hasattr(CAM.animation_data.action, "fcurves") else []):
    for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
try:
    for fc in cd.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
except Exception as ex: print("lens interp n/a", repr(ex))
print(f"PRECOMPUTE_DONE sec={time.time() - t0:.1f}", flush=True)
if LOG:
    for sid, n, fn, desc in SHOTLIST:
        print(f"SHOT {sid} f{ST[sid]}-{ST[sid] + n - 1} t={(ST[sid] - 1)/24:.2f}-{(ST[sid] + n - 1)/24:.2f}s :: {desc}", flush=True)
os.makedirs(OUT, exist_ok=True)
if LOG:
    json.dump({"shots": [(sid, ST[sid], ST[sid] + n - 1, desc) for sid, n, fn, desc in SHOTLIST], "black": [f for f in INFO if INFO[f]["black"]]},
              open(os.path.join(OUT, "timeline.json"), "w"))
if CHECK:
    print("ANIM_CHECK_DONE"); sys.exit(0)

# ---------------- render this job's frames (interleaved for balance; black frames are added at assembly) ----------------
mine = [f for f in range(F0, F1 + 1) if (f - 1) % NJOBS == JOB and not INFO[f]["black"]]
print(f"JOB {JOB}/{NJOBS}: {len(mine)} frames", flush=True)
DEBUG = "--debug" in argv
def dbg(tag):
    if not DEBUG: return
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    for c in CHARS:
        ev = c.root.evaluated_get(dg); hv = c.arm.evaluated_get(dg)
        hw = (hv.matrix_world @ hv.pose.bones["head"].matrix).translation if not MOCK else None
        print(f"DBG {tag} {c.name}: root={tuple(round(v, 3) for v in c.root.location)} root_ev={tuple(round(v, 3) for v in ev.matrix_world.translation)} head_ev={tuple(round(v, 3) for v in hw) if hw else None} "
              f"rootanim={bool(c.root.animation_data)} armanim={bool(c.arm.animation_data and c.arm.animation_data.action)} armloc={tuple(round(v, 3) for v in c.arm.location)} armscale={tuple(round(v, 3) for v in c.arm.scale)}", flush=True)
    cv = CAM.evaluated_get(dg)
    print(f"DBG {tag} CAM loc={tuple(round(v, 3) for v in CAM.location)} ev={tuple(round(v, 3) for v in cv.matrix_world.translation)} q={tuple(round(v, 3) for v in cv.matrix_world.to_quaternion())} lens={cd.lens:.1f}", flush=True)
for i, f in enumerate(mine):
    if DEBUG:
        I = apply(f); dbg(f"pre-frameset f{f}")
        sc.frame_set(f); dbg(f"after-frameset f{f}")
    sc.frame_set(f); I = apply(f); dbg(f"after-apply f{f}")
    r.use_motion_blur = bool(I["mblur"])
    r.filepath = os.path.join(OUT, f"{f:04d}.jpg"); t = time.time()
    bpy.ops.render.render(write_still=True)
    dbg(f"after-render f{f}")
    print(f"FRAME {f} ({SHOT_OF[f][0]}) {i + 1}/{len(mine)} sec={time.time() - t:.1f} mb={int(I['mblur'])}", flush=True)
print("ANIM_DONE")
