# executed inside ug.py (MODE == "frames"): per-frame state + render of frames START..END into ./frames/NNNN.png
import bisect, sys
sys.path.insert(0, HERE)
import ug_timing as T
OB = bpy.data.objects
def clamp(x, a=0.0, b=1.0): return a if x < a else (b if x > b else x)
def ss(x): x = clamp(x); return x * x * (3 - 2 * x)
def sst(x): x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10)
def ph(f, rng): return clamp((f - rng[0]) / float(rng[1] - rng[0]))
def lerp(a, b, t): return a + (b - a) * t
def vlerp(a, b, t): return Vector(a).lerp(Vector(b), t)

# ---------------------------------------------------------------- reveal groups (piece by piece)
def move_first(o, mname):
    try: o.modifiers.move(len(o.modifiers) - 1, 0)
    except Exception:
        with bpy.context.temp_override(object=o): bpy.ops.object.modifier_move_to_index(modifier=mname, index=0)
def reveal_boxes(o, nper, keyfun, ramp, drop, sfrom=0.88):
    me = o.data; n = len(me.vertices); K = n // nper; co = [v.co.copy() for v in me.vertices]; out = []
    order = [0.0] * n; piv = [0.0] * (3 * n)
    for k in range(K):
        c = sum(co[k * nper:(k + 1) * nper], Vector()) / nper
        hz = max(v.z for v in co[k * nper:(k + 1) * nper]) - c.z
        od = keyfun(c, k); out.append((od, c, hz))
        for i in range(k * nper, (k + 1) * nper): order[i] = od; piv[3 * i:3 * i + 3] = c[:]
    a = me.attributes.new("order", 'FLOAT', 'POINT'); a.data.foreach_set("value", order)
    a = me.attributes.new("piv", 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set("vector", piv)
    md = o.modifiers.new("Reveal", 'NODES'); md.node_group = REVEAL
    md[SOCK["Ramp"]] = ramp; md[SOCK["Drop"]] = drop; md[SOCK["Scale From"]] = sfrom; md[SOCK["Placed"]] = 1e6
    move_first(o, "Reveal")
    return out
def placed(o, P): o.modifiers["Reveal"][SOCK["Placed"]] = float(P); o.update_tag()
class Group:
    def __init__(s, objs, items, ramp, drop): s.objs = objs; s.items = sorted(items, key=lambda t: t[0]); s.keys = [t[0] for t in s.items]; s.ramp = ramp; s.drop = drop
    def set(s, P):
        for o in s.objs: placed(o, P)
    def tip(s, P):
        i = bisect.bisect_right(s.keys, P) - 1
        if i < 0: i = 0
        od, c, hz = s.items[i]; e = sst((P - od) / s.ramp)
        return c + Vector((0, 0, hz + s.drop * (1 - e) + 0.02)), e

BH_G = 0.186
WALLS_DEF = {"03_wall_back": ((-OX, RD), (1, 0), 2 * OX), "03_wall_left": ((-RW, -OY), (0, 1), 2 * OY),
             "03_wall_right": ((RW, -OY), (0, 1), 2 * OY), "10_wall_front": ((-OX, -RD), (1, 0), 2 * OX)}
NROWS = int((0.0 - FZ) / BH_G)
bitems = []; bobjs = []
for nm, (a, t, L_) in WALLS_DEF.items():
    o = OB[nm]
    def kf(c, k, a=a, t=t, L_=L_):
        row = round((c.z - FZ - 0.026 - 0.08) / BH_G); s_ = (c.x - a[0]) * t[0] + (c.y - a[1]) * t[1]
        return row + clamp(s_ / L_, 0, 0.999)
    it = reveal_boxes(o, 8, kf, 1.3, 0.45)
    bobjs.append(o)
    if nm == "03_wall_back": bitems = it
G_BRICK = Group(bobjs, bitems, 1.3, 0.45)

tobjs = ["04_tiles_floor", "04_tiles_back", "04_tiles_left", "04_tiles_right", "10_tiles_front"]; base = 0; titems = []
for nm in tobjs:
    o = OB[nm]; me = o.data; K = len(me.vertices) // 8
    cs = [sum((me.vertices[i].co for i in range(k * 8, k * 8 + 8)), Vector()) / 8 for k in range(K)]
    if nm == "04_tiles_floor": rank_src = sorted(range(K), key=lambda k: (-round(cs[k].y, 2), cs[k].x))
    elif nm in ("04_tiles_left", "04_tiles_right"): rank_src = sorted(range(K), key=lambda k: (round(cs[k].z, 2), -cs[k].y))
    else: rank_src = sorted(range(K), key=lambda k: (round(cs[k].z, 2), cs[k].x))
    rank = {k: base + i for i, k in enumerate(rank_src)}
    it = reveal_boxes(o, 8, lambda c, k, rank=rank: float(rank[k]), 3.0, 0.32)
    if nm != "10_tiles_front": titems += it
    base += K
NTILES = base
G_TILE = Group([OB[n] for n in tobjs], titems, 3.0, 0.32)

pitems = []; base = 0
for nm in ("05_floor_b", "05_floor_a"):
    o = OB[nm]; me = o.data; K = len(me.vertices) // 8
    cs = [sum((me.vertices[i].co for i in range(k * 8, k * 8 + 8)), Vector()) / 8 for k in range(K)]
    rs = sorted(range(K), key=lambda k: (-round(cs[k].y, 2), cs[k].x)); rank = {k: base + i for i, k in enumerate(rs)}
    pitems += reveal_boxes(o, 8, lambda c, k, rank=rank: float(rank[k]), 2.0, 0.4); base += K
NPLANKS = base
G_PLANK = Group([OB["05_floor_b"], OB["05_floor_a"]], pitems, 2.0, 0.4)

o = OB["04_coping"]; me = o.data; K = len(me.vertices) // 8
cs = [sum((me.vertices[i].co for i in range(k * 8, k * 8 + 8)), Vector()) / 8 for k in range(K)]
rs = sorted(range(K), key=lambda k: (cs[k].x - cs[k].y)); rank = {k: i for i, k in enumerate(rs)}
G_COPE = Group([o], reveal_boxes(o, 8, lambda c, k: float(rank[k]), 2.0, 0.35), 2.0, 0.35); NCOPE = K
o = OB["06_stairs"]; K = len(o.data.vertices) // 16
G_STAIR = Group([o], reveal_boxes(o, 16, lambda c, k: float(k), 1.5, 0.5), 1.5, 0.5); NSTAIR = K

# ---------------------------------------------------------------- drop-in objects
for o in OB:
    if o.type in ('MESH', 'EMPTY'): o["bz"] = o.location.z
DROPS = dict(T.FURN)
for k in range(4): DROPS["08_sconce_globe_%d" % k] = DROPS["08_sconce_%d" % k]
DROPS["03_rim"] = T.RIM; DROPS["04_shell"] = T.SHELL; DROPS["10_shell_front"] = T.SHELL; DROPS["05_floor_base"] = T.PLANKS[0]; DROPS["06_railing"] = T.RAIL
def bbox_top(o):
    ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector((sum(v.x for v in ws) / 8, sum(v.y for v in ws) / 8, max(v.z for v in ws)))
def drop_state(nm, f, full):
    o = OB[nm]
    if full: o.hide_render = False; o.location.z = o["bz"]; return None
    t0 = DROPS[nm]
    if f < t0: o.hide_render = True; return None
    o.hide_render = False; e = sst((f - t0) / 8.0); o.location.z = o["bz"] + 0.9 * (1 - e)
    return e
def grow(o, s, zb):
    s = clamp(s, 0.0, 1.0); o.hide_render = s <= 0.002; o.scale.z = max(s, 0.002); o.location.z = zb * (1 - max(s, 0.002))

MORTARS = [OB[n + "_mortar"] for n in WALLS_DEF]
LEAK_D = bpy.data.lights.new("L_lid_leak", 'AREA'); LEAK_D.size = 2 * OX - 0.5; LEAK_D.size_y = 1.0; LEAK_D.shape = 'RECTANGLE'; LEAK_D.color = (1.0, 0.7, 0.4)
o = new_obj("L_lid_leak", LEAK_D, C["08_lights"]); o.location = (0, 0.6, -0.5); o.rotation_euler = (math.radians(180), 0, 0); o.visible_camera = False
MOON_D = bpy.data.lights.new("L_moon_fill", 'AREA'); MOON_D.size = 14; MOON_D.color = (0.55, 0.68, 1.0)
MOON = new_obj("L_moon_fill", MOON_D, C["00_set"]); MOON.visible_camera = False
EMIT = [o for o in OB if "light" in o.keys()]
NIGHT_EMIT = [OB["11_fairy"], OB["11_fireflies"]]
for o in LIGHTS: o["base"] = o.data.energy
def lights(k_room, k_fairy):
    for o in LIGHTS: o.data.energy = o["base"] * k_room
    for o in EMIT:
        o["light"] = k_fairy if o in NIGHT_EMIT else k_room; o.update_tag()

# ---------------------------------------------------------------- camera presets
def cam_day(d): orbit(Vector((0.2, -0.2, -0.9)), 16, 63, d, 30); cam_d.dof.aperture_fstop = 0.35
def cam_night(d): orbit(Vector((0.0, 0.0, -1.0)), 12, 22, d, 36); cam_d.dof.aperture_fstop = 0.6
DAY = dict(sun=(22, 130, 6.0, (1.0, 0.74, 0.48), 2.0), world=("f0d2a8", 0.7), expo=0.35)
NGT = dict(sun=(40, 150, 0.25, (0.55, 0.65, 1.0), 3.0), world=("1a2a4a", 0.25), expo=0.5)
def light_env(P, Q, t):
    a, b = P["sun"], Q["sun"]
    set_sun(lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t), tuple(lerp(a[3][i], b[3][i], t) for i in range(3)), lerp(a[4], b[4], t))
    ca, cb = srgb(P["world"][0]), srgb(Q["world"][0])
    bg.inputs[0].default_value = (*[lerp(ca[i], cb[i], t) for i in range(3)], 1); bg.inputs[1].default_value = lerp(P["world"][1], Q["world"][1], t)
    sc.view_settings.exposure = lerp(P["expo"], Q["expo"], t)
def lid_edge(deg, x=1.3):
    a = math.radians(deg); return Vector((x, OY - 2 * OY * math.cos(a), 2 * OY * math.sin(a) - 0.12))
HD = Vector((0.35, -0.3, 1.0)).normalized()
HDB = Vector((0.75, 0.2, 1.0)).normalized()
def tweez_at(tip, gap=0.3, sc_=1.45, hd=HD):
    show_coll("30_tools", True); bpy.context.view_layer.update()
    pose_tweez(tip, hd, (tip - cam.location).normalized(), gap, scale=sc_)
TW_OFF = Vector((3.5, -6.0, 9.0))

# ---------------------------------------------------------------- per-frame state
def state(f):
    full = f < T.HOOK[1] or f >= T.NIGHT[0]
    LID.location = (0, OY, 0)
    for c_ in LID.children: c_.hide_render = False
    night = T.NIGHT[0] <= f < T.NIGHT[1]
    show_coll("11_night", night); show_coll("10_front", not night)
    # --- built pieces
    if full:
        for g in (G_BRICK, G_TILE, G_PLANK, G_COPE, G_STAIR): g.set(1e6)
        for m in MORTARS: grow(m, 1.0, FZ)
        for nm in DROPS: drop_state(nm, f, True)
        grow(WATER, 1.0, PZB); show_coll("02_dirt", False)
    else:
        tb = ph(f, T.WALLS); PB = NROWS * (tb ** 1.5) if f >= T.WALLS[0] else -1; G_BRICK.set(PB if tb < 1 else 1e6)
        for m in MORTARS: grow(m, (PB + 0.3) / NROWS if PB > 0 else 0.0, FZ)
        tt = ph(f, T.TILES); PT = (NTILES + 3) * (tt ** 2.2) if f >= T.TILES[0] else -1; G_TILE.set(PT if tt < 1 else 1e6)
        tc = ph(f, T.COPING); PC = (NCOPE + 2) * tc if f >= T.COPING[0] else -1; G_COPE.set(PC if tc < 1 else 1e6)
        tp = ph(f, T.PLANKS); PP = (NPLANKS + 2) * (tp ** 1.4) if f >= T.PLANKS[0] else -1; G_PLANK.set(PP if tp < 1 else 1e6)
        ts = ph(f, T.STAIRS); PS = (NSTAIR + 1.5) * ts if f >= T.STAIRS[0] else -1; G_STAIR.set(PS if ts < 1 else 1e6)
        es = {nm: drop_state(nm, f, False) for nm in DROPS}
        tw_ = ss(ph(f, T.WATER)); grow(WATER, tw_, PZB)
        show_coll("02_dirt", True)
        if f < T.DIG_R[0]: grow(DIRT_R, 1.0, DZR); grow(DIRT_P, 1.0, DZP)
        else:
            lev = lerp(0.0, DZR, ss(ph(f, T.DIG_R)))           # room dirt top
            grow(DIRT_R, (lev - DZR) / (-DZR), DZR)
            levp = lerp(DZR, DZP, ss(ph(f, T.DIG_P))) if f >= T.DIG_P[0] else lev
            grow(DIRT_P, (levp - DZP) / (-DZP), DZP)
    if night: show_coll("10_front", False)
    bpy.context.view_layer.update()
    # --- lid, camera, light, tweezers
    tip = None; gap = 0.3
    if f < T.HOOK[1]:
        deg = lerp(T.LID_CLOSED_LINE, T.LID_HOOK_END, ss(ph(f, T.HOOK))); set_lid(deg); tip = lid_edge(deg); gap = 0.45
        cam_day(15.0 - 0.5 * ph(f, T.HOOK)); light_env(DAY, DAY, 0); lights(1.0, 0.0); LEAK_D.energy = 0; MOON_D.energy = 0
    elif f < T.NIGHT[0]:
        cam_day(15.5 - 1.3 * ph(f, (T.GRAB[0], T.NIGHT[0]))); light_env(DAY, DAY, 0); MOON_D.energy = 0; LEAK_D.energy = 0
        lk = 0.6 * ss(ph(f, (T.WATER[1] - 6, T.NIGHT[0]))); lights(lk, 0.0)
        if f < T.LIFT[0]:
            set_lid(0.0); e = ss(ph(f, T.GRAB)); tip = vlerp(TW_OFF, lid_edge(0.0) + Vector((0, 0, 0.05)), e); gap = lerp(0.9, 0.45, e)
        elif f < T.LIFT[1]:
            deg = T.LID_OPEN * sst(ph(f, T.LIFT)); set_lid(deg); tip = lid_edge(deg); gap = 0.45
        elif f < T.CARRY[1]:
            e = sst(ph(f, T.CARRY)); set_lid(T.LID_OPEN); LID.location = (11.0 * e, OY + 1.0 * e, 1.5 * e); LID.hide_render = False
            bpy.context.view_layer.update(); tip = LID.matrix_world @ Vector((1.3, -2 * OY, -0.12)); gap = 0.45
        else:
            set_lid(T.LID_OPEN); LID.location = (11.0, OY + 1.0, 1.5)
            for c_ in LID.children: c_.hide_render = True
            if f < T.DIG_P[1] + 4:
                lev = lerp(0.0, DZR, ss(ph(f, T.DIG_R)))
                if f >= T.DIG_P[0] - 2:
                    lev = lerp(DZR, DZP, ss(ph(f, T.DIG_P))); x = lerp(PX0 + 0.6, PX1 - 0.4, 0.5 + 0.45 * math.sin(f * 0.21)); y = lerp(PY0 + 0.5, PY1 - 0.4, 0.5 + 0.45 * math.cos(f * 0.17))
                else:
                    x = 1.9 * math.sin(f * 0.13) + 0.3; y = -0.3 + 1.2 * math.cos(f * 0.19)
                tip = Vector((x, y, lev + 0.1 + 0.35 * abs(math.sin(f * math.pi / 6)))); gap = 0.15 + 0.2 * abs(math.cos(f * math.pi / 6))
            elif f < T.WALLS[1] + 4: tip, _ = G_BRICK.tip(max(0.0, PB)); gap = 0.5
            elif f < T.TILES[0]: tip = bbox_top(OB["04_shell"]) + Vector((0, 0, 0.05)) if f >= T.SHELL else G_BRICK.tip(NROWS - 0.01)[0]
            elif f < T.TILES[1] + 2: tip, _ = G_TILE.tip(max(0.0, PT)); gap = 0.25
            elif f < T.COPING[1]: tip, _ = G_COPE.tip(max(0.0, PC)); gap = 0.42
            elif f < T.PLANKS[1] + 2: tip, _ = G_PLANK.tip(max(0.0, PP)); gap = 0.3
            elif f < T.STAIRS[1] + 1: tip, _ = G_STAIR.tip(max(0.0, PS)); gap = 0.35
            elif f < 424:
                act = [(t0, nm) for nm, t0 in T.FURN if t0 <= f]; t0, nm = max(act) if act else (T.RAIL, "06_railing")
                tip = bbox_top(OB[nm]) + Vector((0, 0, 0.03)); gap = 0.4
            else:
                e = ss((f - 424) / 8.0); tip = vlerp(bbox_top(OB["04_ladder"]), TW_OFF, e)
    elif night:
        set_lid(14.0); cam_night(21.0 - 2.5 * ss(ph(f, T.NIGHT))); light_env(NGT, NGT, 0)
        k = ss(ph(f, (T.NIGHT[0], T.NIGHT[0] + 18))); lights(0.6 + 1.0 * k, 1.0 * ss(ph(f, (T.NIGHT[0] + 6, T.NIGHT[0] + 30))))
        LEAK_D.energy = 40 * k; MOON_D.energy = 2500
        MOON.location = cam.location + Vector((-6, 4, 6)); MOON.rotation_euler = (Vector((0, -2.5, -2.5)) - MOON.location).to_track_quat('-Z', 'Y').to_euler()
    else:
        t = ph(f, T.CLOSE); deg = lerp(70.0, T.LID_CLOSED_LINE, sst(clamp(t / 0.85))); set_lid(deg); tip = lid_edge(deg); gap = 0.45
        cam_day(14.5 + 0.5 * t); light_env(NGT, DAY, ss(clamp(t / 0.6))); lights(lerp(1.6, 1.0, t), lerp(1.0, 0.0, ss(t))); LEAK_D.energy = 0; MOON_D.energy = 0
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (Vector((0, -0.5, -1.4)) - cam.location).length if not night else (Vector((0, -1.0, -1.8)) - cam.location).length
    if tip is None or night: show_coll("30_tools", False)
    else: tweez_at(tip, gap, hd=HD if (f < T.LIFT[0] or f >= T.CLOSE[0]) else HDB)

r.use_persistent_data = True
if os.environ.get("CHECK"):
    for f in [int(x) for x in os.environ["CHECK"].split(",")]:
        sc.frame_set(f); state(f); bpy.context.view_layer.update()
        r.filepath = os.path.abspath("frames/c%04d.png" % f); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get("FRAMES"): FL = [int(x) for x in os.environ["FRAMES"].split(",") if x.strip()]
    else: FL = list(range(int(os.environ.get("START", "0")), int(os.environ.get("END", str(T.END - 1))) + 1))
    for f in FL:
        sc.frame_set(f); state(f); bpy.context.view_layer.update()
        r.filepath = os.path.abspath("frames/%04d.png" % f); bpy.ops.render.render(write_still=True); print("FRAME", f, flush=True)
