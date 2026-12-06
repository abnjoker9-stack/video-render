"""Shared pose + effects timeline for the cutout rapper test (pure python, no numpy).
Frame space: 1920x1080 px, y down. Source space: rap_apose.png pixels.
Angles in degrees, positive = clockwise on screen."""
import math, random, json, os

FPS = 24
NFRAMES = 240
FW, FH = 1920, 1080

HERE = os.path.dirname(os.path.abspath(__file__))
RIG = json.load(open(os.path.join(HERE, "parts", "rig.json")))
PV = {k: tuple(v) for k, v in RIG["pivots"].items()}

# joint: parent, pivot (in parent space), anchor (own space), z (draw order, higher = front)
JOINTS = {
    "root":    (None,      PV["root"],    PV["root"]),
    "torso":   ("root",    PV["torso"],   PV["torso"]),
    "head":    ("torso",   PV["head"],    PV["head"]),
    "uarm_L":  ("torso",   PV["uarm_L"],  PV["uarm_L"]),
    "farm_L":  ("uarm_L",  PV["farm_L"],  PV["farm_L"]),
    "mic":     ("farm_L",  (226, 712),    (108, 470)),
    "uarm_R":  ("torso",   PV["uarm_R"],  PV["uarm_R"]),
    "farm_R":  ("uarm_R",  PV["farm_R"],  PV["farm_R"]),
    "thigh_L": ("root",    PV["thigh_L"], PV["thigh_L"]),
    "shin_L":  ("thigh_L", PV["shin_L"],  PV["shin_L"]),
    "thigh_R": ("root",    PV["thigh_R"], PV["thigh_R"]),
    "shin_R":  ("thigh_R", PV["shin_R"],  PV["shin_R"]),
}
ORDER = ["root", "torso", "head", "uarm_L", "farm_L", "mic", "uarm_R", "farm_R",
         "thigh_L", "shin_L", "thigh_R", "shin_R"]
# part -> (joint, z order)
PARTS = {
    "shin_L": ("shin_L", 1), "shin_R": ("shin_R", 2),
    "thigh_L": ("thigh_L", 3), "thigh_R": ("thigh_R", 4),
    "pelvis": ("root", 5), "torso": ("torso", 6),
    "head": ("head", 7), "head_grin": ("head", 8),
    "farm_R": ("farm_R", 9), "uarm_R": ("uarm_R", 10),
    "farm_L": ("farm_L", 11), "uarm_L": ("uarm_L", 12),
    "mic": ("mic", 13),
}
FOOT = {"L": ("shin_L", (262, 1186)), "R": ("shin_R", (636, 1186))}
FIST = ("farm_R", (676, 712))
MICTOP = ("mic", (108, 70))

# ---------- small 2D affine helpers (3x3 as tuples of rows)
def mul(A, B):
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3))
def T(x, y): return ((1, 0, x), (0, 1, y), (0, 0, 1))
def R(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return ((c, -s, 0), (s, c, 0), (0, 0, 1))
def S(sx, sy): return ((sx, 0, 0), (0, sy, 0), (0, 0, 1))
def apply(M, p): return (M[0][0] * p[0] + M[0][1] * p[1] + M[0][2], M[1][0] * p[0] + M[1][1] * p[1] + M[1][2])

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lin(f, a, b): return clamp((f - a) / float(b - a))
def ease(t): return t * t * (3 - 2 * t)
def eout(t): return 1 - (1 - t) ** 3
def ein(t): return t ** 3
def back(t, k=1.7): return 1 + (k + 1) * (t - 1) ** 3 + k * (t - 1) ** 2
def mix(a, b, t): return a + (b - a) * t

# ---------- timeline
T_TURN0, T_TURN1, T_GRIN = 34, 52, 50
T_WALK0, T_WALK1 = 58, 130
T_MIC0, T_MIC1 = 136, 148
T_CR0, T_CR1 = 150, 162
T_JUMP0, T_BLAST = 170, 178
T_FADE = 214

def pose(f):
    """Return dict joint -> dict(a, sx, sy, dx, dy) plus extras."""
    J = {k: dict(a=0.0, sx=1.0, sy=1.0, dx=0.0, dy=0.0) for k in JOINTS}
    t = f / FPS
    ex = dict(grin=f >= T_GRIN, mic_s=0.0, flash=0.0, shake=(0.0, 0.0), power=0.0, charge=0.0)
    breath = math.sin(t * 2 * math.pi * 0.45)
    # root placement
    w = ease(lin(f, T_WALK0, T_WALK1))
    scale = mix(0.56, 0.68, w)
    x = mix(770, 960, w)
    ground = mix(985, 1030, w)
    J["torso"]["sy"] = 1 + 0.010 * breath
    J["torso"]["sx"] = 1 + 0.004 * breath
    # idle arms
    J["uarm_L"]["a"] = 2 + 1.5 * breath; J["uarm_R"]["a"] = -2 - 1.5 * breath
    J["farm_L"]["a"] = -3; J["farm_R"]["a"] = 3
    # head: looking off to his right, then turning to camera
    turn = ease(lin(f, T_TURN0, T_TURN1))
    J["head"]["a"] = mix(-7, 0, turn) + 1.2 * breath
    J["head"]["sx"] = mix(0.9, 1.0, turn)
    J["head"]["dx"] = mix(-14, 0, turn)
    nod = math.sin(math.pi * lin(f, T_GRIN - 2, T_GRIN + 8))
    J["head"]["a"] += 3 * nod
    # ---- walk toward camera (4 steps)
    bob = 0.0
    if T_WALK0 <= f < T_WALK1 + 6:
        k = clamp((f - T_WALK0) / 18.0, 0, 4.3)
        env = clamp(min(lin(f, T_WALK0, T_WALK0 + 6), 1 - lin(f, T_WALK1 - 4, T_WALK1 + 6)))
        ph = k * math.pi  # one step per pi
        lL = max(0.0, math.sin(ph)) * env
        lR = max(0.0, -math.sin(ph)) * env
        for side, l, sg in (("L", lL, 1), ("R", lR, -1)):
            J["thigh_" + side]["sy"] = 1 - 0.20 * l
            J["thigh_" + side]["a"] = sg * 5 * l
            J["shin_" + side]["sy"] = 1 - 0.12 * l
            J["shin_" + side]["a"] = -sg * 9 * l
        # arms swing opposite (foreshortening + small angle)
        sw = math.sin(ph) * env
        J["uarm_L"]["a"] += 6 * sw; J["uarm_L"]["sy"] = 1 - 0.10 * max(0, -sw)
        J["uarm_R"]["a"] += 6 * sw; J["uarm_R"]["sy"] = 1 - 0.10 * max(0, sw)
        J["farm_L"]["a"] += -10 * max(0, -sw); J["farm_R"]["a"] += 10 * max(0, sw)
        J["torso"]["a"] = 2.5 * sw
        J["head"]["a"] += -2.0 * sw
        bob = -abs(math.sin(ph)) * 10 * env
        J["root"]["a"] = -1.0 * sw
    # ---- mic summon (pops into the left hand)
    m = lin(f, T_MIC0, T_MIC1)
    ex["mic_s"] = back(m) if m > 0 else 0.0
    J["mic"]["a"] = -22
    if T_MIC0 - 4 <= f < T_CR0:
        r = ease(lin(f, T_MIC0 - 4, T_MIC0 + 4))
        J["uarm_L"]["a"] += 14 * r; J["farm_L"]["a"] += -38 * r
    # ---- crouch + charge
    c = eout(lin(f, T_CR0, T_CR1))
    c_rel = ein(lin(f, T_JUMP0, T_BLAST))
    crouch = c * (1 - c_rel) - 0.08 * c_rel * (1 - lin(f, T_BLAST + 4, T_BLAST + 16))
    if f >= T_CR0:
        cr = max(0.0, crouch)
        J["thigh_L"]["a"] = 30 * cr; J["shin_L"]["a"] = -52 * cr
        J["thigh_R"]["a"] = -30 * cr; J["shin_R"]["a"] = 52 * cr
        J["thigh_L"]["sy"] = J["thigh_R"]["sy"] = 1 - 0.10 * cr
        J["torso"]["a"] = -4 * cr
        J["head"]["a"] = 5 * cr
        # arms: mic arm forward/out, right fist pulled down & back
        J["uarm_L"]["a"] = mix(16, 26, cr); J["farm_L"]["a"] = mix(-41, -70, cr)
        J["uarm_R"]["a"] = mix(-2, 22, cr); J["farm_R"]["a"] = mix(3, -35, cr)
        J["uarm_R"]["sy"] = 1 - 0.12 * cr
        ex["charge"] = lin(f, T_CR0 + 4, T_BLAST)
    # ---- blast pose: right arm up, mic arm out
    b = back(lin(f, T_JUMP0 + 2, T_BLAST + 2), 1.2)
    if f >= T_JUMP0 + 2:
        J["uarm_R"]["a"] = mix(22, -158, b); J["farm_R"]["a"] = mix(-35, -8, b)
        J["uarm_R"]["sy"] = mix(0.88, 1.0, clamp(b))
        J["uarm_L"]["a"] = mix(26, 72, b); J["farm_L"]["a"] = mix(-70, -32, b)
        J["mic"]["a"] = mix(-22, -10, clamp(b))
        J["head"]["a"] = mix(5, -6, clamp(b)); J["head"]["dy"] = -4 * clamp(b)
        J["torso"]["a"] = mix(-4, 3, clamp(b))
        # settle breathing in the power pose
        J["uarm_R"]["a"] += 1.5 * breath; J["uarm_L"]["a"] += 1.5 * breath
    if f >= T_BLAST:
        p = 1.0 - 0.75 * ease(lin(f, T_FADE, NFRAMES - 1))
        ex["power"] = p
        ex["flash"] = max(0.0, 1 - (f - T_BLAST) / 5.0) ** 1.5
        sh = max(0.0, 1 - (f - T_BLAST) / 26.0) ** 2
        rnd = random.Random(f * 7 + 3)
        ex["shake"] = ((rnd.random() - 0.5) * 46 * sh, (rnd.random() - 0.5) * 34 * sh)
    elif ex["charge"] > 0:
        rnd = random.Random(f * 7 + 3); q = ex["charge"] * 4
        ex["shake"] = ((rnd.random() - 0.5) * q, (rnd.random() - 0.5) * q)
    ex["root"] = dict(x=x, ground=ground, scale=scale, bob=bob)
    return J, ex

# ---------- forward kinematics
def joint_mats(J, ex, ground_fix=True, want_local=False):
    rt = ex["root"]
    def build(rooty):
        M = {}; LOC.clear()
        for k in ORDER:
            par, piv, anc = JOINTS[k]
            j = J[k]
            if k == "mic":
                s = 0.40 * ex["mic_s"]
                L = mul(mul(mul(T(piv[0] + j["dx"], piv[1] + j["dy"]), R(j["a"])), S(s, s)), T(-anc[0], -anc[1]))
            else:
                L = mul(mul(mul(T(piv[0] + j["dx"], piv[1] + j["dy"]), R(j["a"])), S(j["sx"], j["sy"])), T(-anc[0], -anc[1]))
            if par is None:
                sc = rt["scale"]
                L = mul(mul(mul(mul(T(rt["x"], rooty), R(j["a"])), S(sc * j["sx"], sc * j["sy"])), T(-anc[0], -anc[1])), ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
                M[k] = L
            else:
                M[k] = mul(M[par], L)
            LOC[k] = L
        return M
    M = build(0.0)
    feet = [apply(M[jn], p)[1] for jn, p in FOOT.values()]
    dy = rt["ground"] - max(feet) + rt["bob"]
    return build(dy)

LOC = {}
def local_mats(J, ex):
    """Local (parent-relative) 2D matrices per joint; root's is in frame space."""
    joint_mats(J, ex)
    return dict(LOC)

def part_mats(J, ex):
    M = joint_mats(J, ex)
    out = {}
    for name, (jn, z) in PARTS.items():
        off = RIG["parts"][name]["off"]
        out[name] = (mul(M[jn], T(off[0], off[1])), z)
    return out, M

def visible(name, ex):
    if name == "head": return not ex["grin"]
    if name == "head_grin": return ex["grin"]
    if name == "mic": return ex["mic_s"] > 0.01
    return True

# ---------- lightning
def bolt(rnd, a, b, rough=0.22, depth=6):
    pts = [a, b]
    disp = math.hypot(b[0] - a[0], b[1] - a[1]) * rough
    for _ in range(depth):
        new = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy) or 1
            o = (rnd.random() - 0.5) * 2 * disp
            new += [(mx - dy / L * o, my + dx / L * o), q]
        pts = new; disp *= 0.55
    return pts

def bolt_tree(rnd, a, b, w, inten, out, rough=0.22, branches=3):
    pts = bolt(rnd, a, b, rough)
    out.append((pts, w, inten))
    for _ in range(branches):
        i = rnd.randrange(len(pts) // 5, max(len(pts) // 5 + 1, len(pts) - 2))
        p = pts[i]; L = math.hypot(b[0] - a[0], b[1] - a[1]) * rnd.uniform(0.15, 0.4)
        ang = math.atan2(b[1] - a[1], b[0] - a[0]) + rnd.uniform(-1.1, 1.1)
        q = (p[0] + math.cos(ang) * L, p[1] + math.sin(ang) * L)
        out.append((bolt(rnd, p, q, 0.3, 4), w * 0.5, inten * 0.8))

def effects(f, J, ex, M):
    """Return list of (polyline frame-px points, width px, intensity 0..1) and spark streaks."""
    bolts = []; sparks = []
    seed = (f // 2) * 131 + 17          # anime-style: new shape every 2 frames
    rnd = random.Random(seed)
    fist = apply(M[FIST[0]], FIST[1]); mict = apply(M[MICTOP[0]], MICTOP[1])
    hipc = apply(M["root"], (450, 600))
    sc = ex["root"]["scale"]
    # summon sparks at the hand
    if T_MIC0 - 2 <= f < T_MIC1 + 4:
        k = 1 - lin(f, T_MIC0, T_MIC1 + 4)
        hand = apply(M["farm_L"], (224, 712))
        for i in range(4):
            ang = rnd.uniform(0, 2 * math.pi); L = rnd.uniform(40, 90) * sc / 0.6
            bolts.append((bolt(rnd, hand, (hand[0] + math.cos(ang) * L, hand[1] + math.sin(ang) * L), 0.35, 4), 3, 0.9 * k))
    ch = ex["charge"]
    if ch > 0 and f < T_BLAST:
        n = 1 + int(ch * 6)
        for i in range(n):
            c = mict if i % 2 == 0 else fist
            ang = rnd.uniform(0, 2 * math.pi); L = rnd.uniform(30, 70 + 90 * ch)
            bolts.append((bolt(rnd, c, (c[0] + math.cos(ang) * L, c[1] + math.sin(ang) * L), 0.35, 4), 2 + 2 * ch, 0.7 + 0.3 * ch))
        for i in range(int(ch * 4)):  # crackles over the body
            p = (hipc[0] + rnd.uniform(-160, 160) * sc / 0.6, hipc[1] + rnd.uniform(-330, 260) * sc / 0.6)
            ang = rnd.uniform(0, 2 * math.pi); L = rnd.uniform(30, 70)
            bolts.append((bolt(rnd, p, (p[0] + math.cos(ang) * L, p[1] + math.sin(ang) * L), 0.4, 3), 2, 0.8))
    pw = ex["power"]
    if pw > 0:
        big = f < T_FADE + 8
        # fist -> sky
        for i in range(3 if big else 1):
            tx = fist[0] + rnd.uniform(-380, 380); bolt_tree(rnd, fist, (tx, -60), (9 if i == 0 else 5) * pw, pw, bolts, 0.2, 3)
        # mic -> outward left/up
        for i in range(2 if big else 1):
            tgt = (mict[0] - rnd.uniform(380, 700), mict[1] + rnd.uniform(-420, 120))
            bolt_tree(rnd, mict, tgt, 6 * pw, pw, bolts, 0.22, 2)
        # arc fist <-> mic over the head
        if big and f % 4 < 3:
            ht = apply(M["head"], (450, 20)); top = (ht[0] + rnd.uniform(-40, 40), ht[1] - 110 * sc / 0.6)
            bolt_tree(rnd, fist, top, 4 * pw, 0.9 * pw, bolts, 0.15, 1)
            bolt_tree(rnd, top, mict, 4 * pw, 0.9 * pw, bolts, 0.15, 1)
        # body crackles
        for i in range(6 if big else 3):
            p = (hipc[0] + rnd.uniform(-170, 170) * sc / 0.6, hipc[1] + rnd.uniform(-360, 300) * sc / 0.6)
            ang = rnd.uniform(0, 2 * math.pi); L = rnd.uniform(40, 110)
            bolts.append((bolt(rnd, p, (p[0] + math.cos(ang) * L, p[1] + math.sin(ang) * L), 0.4, 3), 2.5, 0.9 * pw))
        # ground arcs from feet
        if big:
            for side in ("L", "R"):
                ft = apply(M[FOOT[side][0]], FOOT[side][1]); sg = -1 if side == "L" else 1
                bolts.append((bolt(rnd, ft, (ft[0] + sg * rnd.uniform(150, 320), ft[1] + rnd.uniform(-10, 25)), 0.15, 5), 4 * pw, pw))
        # spark particles (deterministic, born at the blast)
        prnd = random.Random(99)
        tt = (f - T_BLAST) / FPS
        for i in range(70):
            src = fist if i % 2 else mict
            ang = prnd.uniform(0, 2 * math.pi); v = prnd.uniform(300, 1100); life = prnd.uniform(0.4, 1.3)
            if tt > life: continue
            x = src[0] + math.cos(ang) * v * tt; y = src[1] + math.sin(ang) * v * tt + 700 * tt * tt
            x2 = x - math.cos(ang) * 0.03 * v; y2 = y - (math.sin(ang) * v + 1400 * tt) * 0.03
            sparks.append(((x2, y2), (x, y), 1 - tt / life))
    return bolts, sparks
