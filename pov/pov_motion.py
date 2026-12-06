# Pure-numpy motion for the POV clip. Used by Blender (pov_render.py) and local previews.
import numpy as np

FPS = 24
NF = 720
TB = 23.35          # burst time (s)

# ---------------------------------------------------------------- math
def nrm(v):
    v = np.asarray(v, float); n = np.linalg.norm(v); return v / n if n > 1e-12 else v

def qaxis(axis, deg):
    a = np.radians(deg) / 2; ax = nrm(axis)
    return np.array([np.cos(a), *(np.sin(a) * ax)])

def qmul(a, b):
    w1, x1, y1, z1 = a; w2, x2, y2, z2 = b
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])

def qmat(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])

def rx(d):
    t = np.radians(d); c, s = np.cos(t), np.sin(t); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(d):
    t = np.radians(d); c, s = np.cos(t), np.sin(t); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(d):
    t = np.radians(d); c, s = np.cos(t), np.sin(t); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

def M4(R=np.eye(3), t=(0, 0, 0)):
    M = np.eye(4); M[:3, :3] = R; M[:3, 3] = t; return M

def ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

# smooth value noise (deterministic)
class Noise:
    def __init__(self, seed):
        r = np.random.RandomState(seed); self.v = r.uniform(-1, 1, 4096); self.ph = r.uniform(0, 100)
    def __call__(self, t, freq):
        x = t * freq + self.ph; i = int(np.floor(x)); f = x - i
        a, b, c, d = (self.v[(i + k) % 4096] for k in (-1, 0, 1, 2))
        # catmull-rom
        return 0.5 * ((2 * b) + (-a + c) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (-a + 3 * b - 3 * c + d) * f ** 3)

def fbm(n, t, freq, oct=3):
    s = 0; a = 1; tot = 0
    for o in range(oct):
        s += a * n(t + o * 13.7, freq * (2 ** o)); tot += a; a *= 0.5
    return s / tot

# monotone cubic (PCHIP) track
class Track:
    def __init__(self, keys):
        keys = sorted(keys); self.t = np.array([k[0] for k in keys], float); self.v = np.array([k[1] for k in keys], float)
        n = len(self.t); h = np.diff(self.t); d = np.diff(self.v) / np.maximum(h, 1e-9)
        m = np.zeros(n)
        if n > 1:
            m[0] = 0; m[-1] = 0
            for k in range(1, n - 1):
                if d[k - 1] * d[k] <= 0: m[k] = 0
                else:
                    w1 = 2 * h[k] + h[k - 1]; w2 = h[k] + 2 * h[k - 1]
                    m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
        self.m = m
    def __call__(self, t):
        T = self.t
        if t <= T[0]: return self.v[0]
        if t >= T[-1]: return self.v[-1]
        k = np.searchsorted(T, t) - 1; h = T[k + 1] - T[k]; s = (t - T[k]) / h
        h00 = 2 * s ** 3 - 3 * s ** 2 + 1; h10 = s ** 3 - 2 * s ** 2 + s; h01 = -2 * s ** 3 + 3 * s ** 2; h11 = s ** 3 - s ** 2
        return h00 * self.v[k] + h10 * h * self.m[k] + h01 * self.v[k + 1] + h11 * h * self.m[k + 1]

def tracks_from(keyposes):
    """keyposes: list of (t, dict). each param gets a Track from the keys defining it."""
    acc = {}
    for t, d in keyposes:
        for k, v in d.items(): acc.setdefault(k, []).append((t, v))
    return {k: Track(v) for k, v in acc.items()}

# ---------------------------------------------------------------- world layout (m)
HIP = np.array([0.18, -0.30, 0.56])
BED = dict(x0=-0.34, x1=0.78, y0=-1.18, y1=0.86, top=0.50)
DESK = dict(x0=-1.30, x1=-0.48, y0=-0.20, y1=1.05, top=0.76)
CUP0 = np.array([-0.56, 0.24, DESK['top']])
BOOKS0 = [np.array([-0.95, 0.62, DESK['top']]), np.array([-0.93, 0.66, DESK['top'] + 0.032]), np.array([-0.80, 0.18, DESK['top']])]
PHONE0 = np.array([0.98, -0.95, 0.62])
NIGHT = dict(x0=0.84, x1=1.26, y0=-1.18, y1=-0.74, top=0.60)
LAMP0 = np.array([-1.08, 0.88, DESK['top']])
WIN_Y = 2.05

# ---------------------------------------------------------------- body / head
BODY = tracks_from([
    (0.0, dict(pitch=82, yaw=0)), (1.35, dict(pitch=80)), (2.6, dict(pitch=6)), (3.1, dict(pitch=-2)),
    (9.0, dict(pitch=-6)), (12.0, dict(pitch=-14, yaw=12)), (15.0, dict(pitch=-8, yaw=8)), (16.5, dict(pitch=2, yaw=0)),
    (22.0, dict(pitch=3)), (22.9, dict(pitch=7)), (23.35, dict(pitch=-8)), (23.8, dict(pitch=10)), (26.0, dict(pitch=2)), (30, dict(pitch=1)),
])
HEAD = tracks_from([
    (0.0, dict(yaw=-64, pitch=-2, roll=0)), (1.0, dict(yaw=-70, pitch=-3, roll=0)), (1.6, dict(yaw=-72, pitch=-5, roll=-2)),
    (2.3, dict(yaw=-30, pitch=-22, roll=-3)), (3.0, dict(yaw=-2, pitch=-22, roll=0)),
    (4.4, dict(yaw=-2, pitch=-27, roll=1)), (6.2, dict(yaw=4, pitch=-24, roll=-2)), (8.2, dict(yaw=-3, pitch=-26, roll=1.5)),
    (9.3, dict(yaw=10, pitch=-28, roll=0)), (10.2, dict(yaw=34, pitch=-30, roll=3)), (12.5, dict(yaw=38, pitch=-22, roll=4)),
    (14.2, dict(yaw=33, pitch=-18, roll=2)), (14.7, dict(yaw=28, pitch=-14, roll=-1)), (16.0, dict(yaw=16, pitch=-20, roll=0)),
    (17.0, dict(yaw=0, pitch=-28, roll=-2)), (19.0, dict(yaw=-5, pitch=-27, roll=3)), (21.0, dict(yaw=3, pitch=-28, roll=-3)),
    (22.0, dict(yaw=0, pitch=-30, roll=0)), (22.9, dict(yaw=0, pitch=-38, roll=-1)), (23.35, dict(yaw=0, pitch=-17, roll=2)),
    (24.2, dict(yaw=-2, pitch=-16, roll=-2)), (26.0, dict(yaw=1, pitch=-27, roll=1)), (30.0, dict(yaw=0, pitch=-28, roll=0)),
])
nH = [Noise(11), Noise(12), Noise(13), Noise(14), Noise(15)]

def breath(t):
    """returns (phase value -1..1, amplitude scale)"""
    rate = np.interp(t, [0, 3, 9, 16, 20, 22, 23.4, 26, 30], [0.22, 0.30, 0.26, 0.28, 0.42, 0.5, 0.6, 0.55, 0.36])
    amp = np.interp(t, [0, 3, 16, 20, 22, 23.4, 24, 30], [0.5, 0.7, 0.8, 1.2, 1.5, 0.6, 2.2, 1.5])
    # integrate rate for phase
    ts = np.linspace(0, t, 200) if t > 0 else np.array([0.0])
    yv = np.interp(ts, [0, 3, 9, 16, 20, 22, 23.4, 26, 30], [0.22, 0.30, 0.26, 0.28, 0.42, 0.5, 0.6, 0.55, 0.36])
    ph = float(np.sum((yv[1:] + yv[:-1]) * 0.5 * np.diff(ts))) if t > 0 else 0
    return np.sin(2 * np.pi * ph), amp

def shake(t):
    a = 0.0
    a += 1.0 * np.exp(-max(t - TB, 0) * 2.2) * (t >= TB - 0.02)
    a += 0.12 * ss(16, 22, t) * (t < TB)
    a += 0.25 * ss(22.4, 23.2, t) * (t < TB)
    return a

def body_matrix(t):
    p = BODY['pitch'](t); y = BODY['yaw'](t)
    b, ba = breath(t)
    R = rz(y) @ rx(p)
    pos = HIP + R @ np.array([0, 0, 0.52]) + R @ np.array([0, 0.004 * b * ba, 0.006 * b * ba])
    # recoil push back on burst
    rec = 0.06 * ss(TB, TB + 0.12, t) * (1 - ss(TB + 0.4, TB + 1.6, t))
    pos = pos + R @ np.array([0, -rec, 0])
    return M4(R, pos)

def head_local(t):
    yw = HEAD['yaw'](t); pt = HEAD['pitch'](t); rl = HEAD['roll'](t)
    hh = 1.0 + 1.6 * ss(15.5, 21, t) * (1 - ss(23.2, 23.4, t))
    yw += 1.1 * hh * fbm(nH[0], t, 0.45); pt += 0.9 * hh * fbm(nH[1], t, 0.5); rl += 0.7 * hh * fbm(nH[2], t, 0.35)
    b, ba = breath(t); pt += 0.8 * b * ba
    sh = shake(t)
    yw += 2.2 * sh * nH[3](t, 18); pt += 2.2 * sh * nH[4](t, 21); rl += 1.4 * sh * nH[0](t + 50, 15)
    # surprise jolt when cup lifts
    j = np.exp(-((t - 11.6) / 0.12) ** 2); pt += 3.0 * j
    R = rz(yw) @ rx(pt) @ ry(rl)
    return M4(R, (0, 0.035, 0.13)) @ M4(np.eye(3), (0, 0.085, 0.08))

def camera_matrix(t):
    """world matrix for a Blender camera (looks -Z, up +Y)"""
    H = body_matrix(t) @ head_local(t)
    R = H[:3, :3]; C = np.stack([R[:, 0], R[:, 2], -R[:, 1]], 1)
    return M4(C, H[:3, 3])

# ---------------------------------------------------------------- arms
# pose params in mirrored-right space (body frame)
REL = dict(ci=0.12, cm=0.16, cr=0.2, cp=0.25, sp=0.25, th=0.2, tha=0.4, cl=0.0)
def P(**k):
    d = dict(k); return d

R_KEYS = [
    (0.0, P(wx=0.22, wy=0.18, wz=-0.42, tw=10, fl=-10, dv=0, ci=0.35, cm=0.4, cr=0.45, cp=0.5, sp=0.1, th=0.3, tha=0.3, cl=0)),
    (3.0, P(wx=0.22, wy=0.20, wz=-0.40, tw=20, fl=-12, ci=0.35, cm=0.4, cr=0.45, cp=0.5)),
    (4.3, P(wx=0.15, wy=0.33, wz=-0.13, tw=70, fl=-6, dv=-4, ci=0.3, cm=0.34, cr=0.40, cp=0.48, sp=0.15, th=0.3, tha=0.35)),
    (5.4, P(wx=0.085, wy=0.36, wz=-0.06, tw=86, fl=2, dv=-6, ci=0.14, cm=0.18, cr=0.22, cp=0.28, sp=0.35, th=0.2, tha=0.5)),
    (6.4, P(wx=0.108, wy=0.355, wz=-0.05, tw=84, fl=6, dv=-5, ci=0.05, cm=0.06, cr=0.1, cp=0.14, sp=0.65, th=0.1, tha=0.7)),
    (7.3, P(wx=0.085, wy=0.36, wz=-0.06, tw=40, fl=-8, dv=0, ci=0.45, cm=0.5, cr=0.55, cp=0.6, sp=0.2, th=0.5, tha=0.4)),
    (8.2, P(wx=0.09, wy=0.355, wz=-0.06, tw=-20, fl=-4, dv=4, ci=0.18, cm=0.2, cr=0.24, cp=0.3, sp=0.4, th=0.25, tha=0.5)),
    (9.2, P(wx=0.095, wy=0.35, wz=-0.07, tw=60, fl=0, dv=-2, ci=0.12, cm=0.15, cr=0.2, cp=0.26, sp=0.4, th=0.2, tha=0.55)),
    # 9-16 right hand drops lower while left reaches
    (10.4, P(wx=0.17, wy=0.30, wz=-0.20, tw=55, fl=-8, ci=0.3, cm=0.34, cr=0.38, cp=0.44, sp=0.2)),
    (14.6, P(wx=0.18, wy=0.29, wz=-0.22, tw=50, fl=-10, ci=0.32, cm=0.36, cr=0.4, cp=0.46)),
    # 16-22 both hands up, fear, energy builds
    (16.6, P(wx=0.095, wy=0.33, wz=-0.04, tw=80, fl=4, dv=-4, ci=0.2, cm=0.22, cr=0.26, cp=0.3, sp=0.45, th=0.25, tha=0.55, cl=0.1)),
    (18.5, P(wx=0.108, wy=0.31, wz=-0.04, tw=84, fl=10, dv=-6, ci=0.1, cm=0.12, cr=0.16, cp=0.2, sp=0.6, th=0.2, tha=0.6, cl=0.35)),
    (20.2, P(wx=0.103, wy=0.30, wz=-0.04, tw=78, fl=8, ci=0.15, cm=0.15, cr=0.2, cp=0.25, sp=0.75, cl=0.55)),
    (21.6, P(wx=0.108, wy=0.31, wz=-0.04, tw=84, fl=12, ci=0.12, cm=0.14, cr=0.18, cp=0.22, sp=0.85, cl=0.7)),
    # clench + pull back
    (22.35, P(wx=0.095, wy=0.30, wz=-0.07, tw=50, fl=-6, dv=0, ci=0.95, cm=1.0, cr=1.0, cp=1.0, sp=0.0, th=0.95, tha=0.2, cl=0.0)),
    (23.05, P(wx=0.15, wy=0.27, wz=-0.09, tw=35, fl=-14, ci=1.0, cm=1.0, cr=1.0, cp=1.0, th=1.0)),
    (23.2, P(wx=0.15, wy=0.265, wz=-0.09, tw=32, fl=-16)),
    # push palms out (fast)
    (23.36, P(wx=0.065, wy=0.52, wz=0.02, tw=-80, fl=62, dv=-8, ci=-0.12, cm=-0.12, cr=-0.1, cp=-0.08, sp=0.85, th=0.0, tha=0.9, cl=0.0)),
    (23.6, P(wx=0.07, wy=0.50, wz=0.03, tw=-78, fl=58, ci=0.0, cm=0.0, cr=0.02, cp=0.06, sp=0.8)),
    (25.2, P(wx=0.075, wy=0.46, wz=0.0, tw=-74, fl=50, ci=0.08, cm=0.1, cr=0.14, cp=0.18, sp=0.6, tha=0.7)),
    # turn back to look at glowing palms, hold
    (26.6, P(wx=0.09, wy=0.35, wz=-0.06, tw=82, fl=4, dv=-4, ci=0.2, cm=0.24, cr=0.28, cp=0.34, sp=0.5, th=0.2, tha=0.55, cl=0.15)),
    (28.2, P(wx=0.095, wy=0.345, wz=-0.07, tw=85, fl=2, ci=0.26, cm=0.3, cr=0.34, cp=0.4, sp=0.42, cl=0.1)),
    (30.0, P(wx=0.1, wy=0.34, wz=-0.09, tw=80, fl=-2, ci=0.34, cm=0.38, cr=0.42, cp=0.48, sp=0.35, cl=0.05)),
]
L_KEYS = [
    (0.0, P(wx=0.22, wy=0.18, wz=-0.42, tw=10, fl=-10, dv=0, ci=0.35, cm=0.4, cr=0.45, cp=0.5, sp=0.1, th=0.3, tha=0.3, cl=0)),
    (3.25, P(wx=0.22, wy=0.20, wz=-0.40, tw=18, fl=-12, ci=0.35, cm=0.4, cr=0.45, cp=0.5)),
    (4.6, P(wx=0.15, wy=0.33, wz=-0.12, tw=66, fl=-8, dv=-3, ci=0.32, cm=0.36, cr=0.42, cp=0.5, sp=0.15, th=0.3, tha=0.35)),
    (5.7, P(wx=0.09, wy=0.355, wz=-0.05, tw=84, fl=0, dv=-6, ci=0.16, cm=0.2, cr=0.24, cp=0.3, sp=0.32, th=0.22, tha=0.5)),
    (6.7, P(wx=0.113, wy=0.35, wz=-0.045, tw=86, fl=5, dv=-4, ci=0.06, cm=0.07, cr=0.11, cp=0.16, sp=0.6, th=0.12, tha=0.65)),
    (7.6, P(wx=0.09, wy=0.355, wz=-0.055, tw=60, fl=-4, ci=0.38, cm=0.44, cr=0.5, cp=0.55, sp=0.25, th=0.4)),
    (8.6, P(wx=0.095, wy=0.35, wz=-0.06, tw=10, fl=-2, dv=3, ci=0.2, cm=0.22, cr=0.26, cp=0.32, sp=0.4, th=0.25)),
    (9.3, P(wx=0.15, wy=0.36, wz=-0.06, tw=40, fl=0, ci=0.18, cm=0.2, cr=0.24, cp=0.3)),
    # reach toward cup (left side, forward-down)
    (10.6, P(wx=0.36, wy=0.40, wz=-0.14, tw=10, fl=-6, dv=6, ci=0.18, cm=0.2, cr=0.24, cp=0.3, sp=0.45, th=0.2, tha=0.6)),
    (11.5, P(wx=0.41, wy=0.41, wz=-0.15, tw=4, fl=-2, dv=8, ci=0.28, cm=0.32, cr=0.36, cp=0.4, sp=0.5, th=0.35, tha=0.6)),
    (12.6, P(wx=0.40, wy=0.42, wz=-0.12, tw=6, fl=8, ci=0.2, cm=0.22, cr=0.26, cp=0.3, sp=0.6)),
    (14.2, P(wx=0.39, wy=0.42, wz=-0.1, tw=4, fl=12, ci=0.16, cm=0.18, cr=0.22, cp=0.28, sp=0.7)),
    (14.75, P(wx=0.3, wy=0.44, wz=-0.12, tw=20, fl=-2, ci=0.4, cm=0.45, cr=0.5, cp=0.55, sp=0.3, th=0.4)),
    (16.6, P(wx=0.1, wy=0.335, wz=-0.04, tw=80, fl=3, dv=-4, ci=0.22, cm=0.24, cr=0.28, cp=0.32, sp=0.45, th=0.25, tha=0.55, cl=0.1)),
    (18.8, P(wx=0.113, wy=0.31, wz=-0.04, tw=83, fl=9, dv=-6, ci=0.12, cm=0.13, cr=0.18, cp=0.22, sp=0.6, th=0.2, tha=0.6, cl=0.4)),
    (20.4, P(wx=0.108, wy=0.30, wz=-0.04, tw=80, fl=7, ci=0.16, cm=0.16, cr=0.21, cp=0.26, sp=0.75, cl=0.6)),
    (21.7, P(wx=0.113, wy=0.31, wz=-0.04, tw=84, fl=11, ci=0.13, cm=0.15, cr=0.19, cp=0.23, sp=0.85, cl=0.7)),
    (22.42, P(wx=0.1, wy=0.30, wz=-0.07, tw=48, fl=-6, ci=0.95, cm=1.0, cr=1.0, cp=1.0, sp=0.0, th=0.95, tha=0.2, cl=0.0)),
    (23.07, P(wx=0.155, wy=0.27, wz=-0.09, tw=34, fl=-14, ci=1.0, cm=1.0, cr=1.0, cp=1.0, th=1.0)),
    (23.2, P(wx=0.155, wy=0.265, wz=-0.09, tw=31, fl=-16)),
    (23.36, P(wx=0.065, wy=0.52, wz=0.02, tw=-80, fl=62, dv=-8, ci=-0.12, cm=-0.12, cr=-0.1, cp=-0.08, sp=0.85, th=0.0, tha=0.9, cl=0.0)),
    (23.6, P(wx=0.07, wy=0.50, wz=0.03, tw=-78, fl=58, ci=0.0, cm=0.0, cr=0.02, cp=0.06, sp=0.8)),
    (25.3, P(wx=0.075, wy=0.46, wz=0.0, tw=-74, fl=50, ci=0.08, cm=0.1, cr=0.14, cp=0.18, sp=0.6, tha=0.7)),
    (26.75, P(wx=0.095, wy=0.35, wz=-0.065, tw=81, fl=3, dv=-4, ci=0.22, cm=0.26, cr=0.3, cp=0.36, sp=0.5, th=0.2, tha=0.55, cl=0.15)),
    (28.3, P(wx=0.1, wy=0.345, wz=-0.075, tw=84, fl=1, ci=0.28, cm=0.32, cr=0.36, cp=0.42, sp=0.42, cl=0.1)),
    (30.0, P(wx=0.105, wy=0.34, wz=-0.095, tw=79, fl=-3, ci=0.36, cm=0.4, cr=0.44, cp=0.5, sp=0.35, cl=0.05)),
]
TR = {'R': tracks_from(R_KEYS), 'L': tracks_from(L_KEYS)}
NZ = {s: [Noise(100 + 17 * i + (0 if s == 'R' else 500)) for i in range(16)] for s in 'RL'}

def tremor_amp(t):
    return (0.25 + 0.6 * ss(14.5, 15.2, t) * (1 - ss(15.6, 16.5, t)) + 1.3 * ss(16, 21.5, t) + 1.2 * ss(22.3, 23.1, t)) * (1 - 0.85 * ss(23.25, 23.4, t)) \
        + 0.9 * ss(23.6, 24.5, t) * (1 - ss(26, 29, t)) + 0.2

SHOULDER = np.array([0.175, -0.01, -0.05])
UPPER, FORE = 0.29, 0.26

def arm_params(side, t):
    tr = TR[side]; nz = NZ[side]
    p = {k: tr[k](t) for k in tr}
    # overlapping action: fingers lag the wrist; drag from wrist flex velocity
    lag = 0.07
    for k in ('ci', 'cm', 'cr', 'cp'):
        p[k] = 0.65 * tr[k](t - lag * (1 + 0.4 * 'icrp'.index(k[1]) if k[1] in 'icrp' else 1)) + 0.35 * p[k]
    dfl = (tr['fl'](t) - tr['fl'](t - 0.06)) / 0.06
    p['drag'] = np.clip(dfl / 300.0, -0.5, 0.5)
    A = tremor_amp(t)
    p['fl'] += 1.6 * A * nz[0](t, 7.5) + 2.0 * fbm(nz[1], t, 0.6)
    p['dv'] += 1.2 * A * nz[2](t, 8.3)
    p['tw'] += 2.5 * A * nz[3](t, 6.1) + 3.0 * fbm(nz[4], t, 0.4)
    for i, k in enumerate(('ci', 'cm', 'cr', 'cp')):
        p[k] += 0.035 * A * nz[5 + i](t, 9 + i) + 0.03 * fbm(nz[9 + i], t, 0.5)
    p['th'] += 0.03 * A * nz[13](t, 8)
    b, ba = breath(t)
    p['wz'] += 0.004 * b * ba + 0.0025 * A * nz[14](t, 7)
    p['wx'] += 0.002 * A * nz[15](t, 6.5) + 0.006 * fbm(nz[1], t + 7, 0.35)
    p['wy'] += 0.0025 * A * nz[0](t + 3, 6.9) + 0.006 * fbm(nz[2], t + 9, 0.3)
    return p

def solve_elbow(S, W):
    d = W - S; L = np.linalg.norm(d)
    L = min(L, UPPER + FORE - 1e-3); dn = d / np.linalg.norm(d)
    W = S + dn * L
    a = (UPPER ** 2 - FORE ** 2 + L ** 2) / (2 * L); h = np.sqrt(max(UPPER ** 2 - a ** 2, 0))
    pole = nrm(np.array([0.55, -0.15, -1.0]))
    pp = nrm(pole - dn * np.dot(pole, dn))
    return S + dn * a + pp * h, W

def arm_object_matrix(side, t, p):
    """returns (armature object matrix in BODY space (mirrored for L), elbow, shoulder, wrist)"""
    W = np.array([p['wx'], p['wy'], p['wz']])
    E, W = solve_elbow(SHOULDER, W)
    d = nrm(W - E)
    up0 = nrm(np.array([1.0, 0, 0]) - d * d[0])
    x = np.cross(d, up0)
    R = np.stack([x, d, up0], 1)
    Mx = np.diag([-1.0, 1, 1, 1]) if side == 'L' else np.eye(4)
    return Mx @ M4(R, W), Mx[:3, :3] @ E, Mx[:3, :3] @ SHOULDER, Mx[:3, :3] @ W

FINGERS = ('index', 'middle', 'ring', 'pinky')
SPREAD = dict(index=-9, middle=-2, ring=5, pinky=13)
CASC = dict(index=0.0, middle=0.03, ring=0.06, pinky=0.1)

def bone_rotations(p):
    """local quaternions (w,x,y,z) per bone name"""
    q = {}
    tw = p['tw']
    q['fa_a'] = qaxis((0, 1, 0), tw * 0.1)
    q['fa_b'] = qaxis((0, 1, 0), tw * 0.5)
    q['hand'] = qmul(qmul(qaxis((0, 1, 0), tw * 0.4), qaxis((1, 0, 0), p['fl'])), qaxis((0, 0, 1), -p['dv']))
    cl = max(p['cl'], 0)
    fist = np.clip(min(p['ci'], p['cm'], p['cr'], p['cp']), 0, 1)
    q['mc_r'] = qaxis((1, 0, 0), -6 * fist - 3 * p['cr'])
    q['mc_p'] = qmul(qaxis((1, 0, 0), -12 * fist - 5 * p['cp']), qaxis((0, 0, 1), -3 * p['sp']))
    drag = p.get('drag', 0)
    for f, k in zip(FINGERS, ('ci', 'cm', 'cr', 'cp')):
        c = p[k] + CASC[f] * (1 - p[k]) * 0.5
        c = np.clip(c, -0.25, 1.05)
        mcp = -c * 82 + cl * 18 - drag * 25 * (1 - c)
        pip = -max(c, 0) * 98 - cl * 62 + min(c, 0) * -4
        dip = -max(c, 0) * 62 - cl * 45 + min(c, 0) * -10
        spr = SPREAD[f] * p['sp'] * (1 - 0.7 * max(c, 0))
        q[f + '_1'] = qmul(qaxis((0, 0, 1), -spr), qaxis((1, 0, 0), mcp))
        q[f + '_2'] = qaxis((1, 0, 0), pip)
        q[f + '_3'] = qaxis((1, 0, 0), dip)
    th = np.clip(p['th'], -0.2, 1.1); ab = p['tha']
    # thumb: abduction away from palm (about local Z), flexion across palm (about local X)
    q['thumb_0'] = qmul(qaxis((0, 0, 1), 18 - 30 * ab + 18 * th), qaxis((1, 0, 0), -10 * th + 8 * ab))
    q['thumb_1'] = qaxis((1, 0, 0), -38 * th)
    q['thumb_2'] = qaxis((1, 0, 0), -58 * th + 10 * (1 - th) * ab)
    return q

# ---------------------------------------------------------------- props & fx
CUP = tracks_from([(0, dict(x=CUP0[0], y=CUP0[1], z=CUP0[2], rx=0, ry=0, rz=0)), (11.35, dict(x=CUP0[0], y=CUP0[1], z=CUP0[2], rx=0, ry=0)),
                   (11.8, dict(z=CUP0[2] + 0.05, rx=4, ry=-3)), (13.2, dict(x=-0.48, y=0.36, z=CUP0[2] + 0.22, rx=-6, ry=8, rz=40)),
                   (15.0, dict(x=-0.45, y=0.38, z=CUP0[2] + 0.27, rx=5, ry=-4, rz=80)),
                   (19.0, dict(x=-0.40, y=0.42, z=CUP0[2] + 0.34, rx=-14, ry=10, rz=150)),
                   (23.3, dict(x=-0.36, y=0.45, z=CUP0[2] + 0.38, rx=10, ry=-12, rz=230))])

def cup_state(t):
    if t < TB:
        s = {k: CUP[k](t) for k in CUP}
        lv = ss(11.35, 12.0, t)
        s['z'] += lv * 0.006 * np.sin(t * 5.1) + 0.012 * ss(16, 22, t) * np.sin(t * 13)
        s['x'] += 0.01 * ss(16, 22, t) * np.sin(t * 11.3)
        s['rx'] += 4 * lv * np.sin(t * 1.7); s['ry'] += 3 * lv * np.sin(t * 2.3)
        return s, 0.0
    # blown back: ballistic to the back-left wall, spinning
    u = t - TB; base = {k: CUP[k](TB) for k in CUP}
    v = np.array([-1.6, 1.9, 1.1]); g = 9.8
    pos = np.array([base['x'], base['y'], base['z']]) + v * u + np.array([0, 0, -0.5 * g * u * u])
    # clamp to wall/desk
    pos[0] = max(pos[0], -1.45); pos[1] = min(pos[1], 2.0); pos[2] = max(pos[2], DESK['top'] + 0.04)
    return dict(x=pos[0], y=pos[1], z=pos[2], rx=base['rx'] + 900 * u, ry=base['ry'] + 600 * u, rz=base['rz'] + 400 * u), min(u, 1)

def book_state(i, t):
    b0 = BOOKS0[i]
    ph = [0.0, 0.7, 1.4][i]
    lift = ss(12.2 + 0.4 * i, 14.0 + 0.4 * i, t)
    pos = b0 + np.array([0, 0, 0.06 + 0.05 * i]) * lift + np.array([0.01 * np.sin(1.3 * t + ph), 0.01 * np.sin(1.1 * t + ph), 0.01 * np.sin(1.9 * t + ph)]) * lift
    pos = pos + np.array([0, 0, 0.12 + 0.05 * i]) * ss(16, 21, t) * (t < TB)
    rot = np.array([6 * np.sin(1.4 * t + ph), 5 * np.sin(1.2 * t + ph * 2), 20 * i + 30 * lift * np.sin(0.4 * t + ph)]) * (0.3 + 0.7 * lift)
    flap = lift * (20 + 25 * (0.5 + 0.5 * np.sin(t * (7 + 3 * i) + ph))) + 40 * ss(16, 22, t) * abs(np.sin(t * 14 + ph))
    if t >= TB:
        u = t - TB; v = np.array([-1.2 - 0.3 * i, 1.6 + 0.4 * i, 0.9]); pp = pos + v * u - np.array([0, 0, 4.9 * u * u])
        pp[0] = max(pp[0], -1.48); pp[1] = min(pp[1], 2.0); pp[2] = max(pp[2], DESK['top'] + 0.02)
        pos = pp; rot = rot + np.array([500, 300, 700]) * min(u, 0.9); flap = 70 * np.exp(-u * 1.5) * abs(np.sin(u * 30)) + 30
    return pos, rot, flap

def fx(t):
    """global fx parameters"""
    e = {}
    e['phone'] = (0.25 + 0.75 * ss(0.15, 0.5, t)) * (1 - 0.65 * ss(3.2, 4.5, t))
    e['phone_buzz'] = 1.0 if t < 2.9 else 0.0
    vein = 0.0 + 0.35 * ss(3.6, 6.0, t) + 0.25 * ss(6, 9, t) + 0.15 * ss(11.2, 12, t) + 0.9 * ss(16, 21.8, t) + 1.2 * ss(22.3, 23.3, t)
    vein += 2.5 * np.exp(-max(t - TB, 0) * 1.5) * (t >= TB)
    vein = vein if t < TB else max(vein, 1.2)
    pulse = 0.65 + 0.35 * np.sin(t * (3.0 + 4 * ss(16, 23, t)) * 2 * np.pi * 0.5)
    e['vein'] = vein * (0.75 + 0.25 * pulse)
    e['grow'] = ss(3.5, 8.5, t) * 0.75 + 0.25 * ss(16, 21, t)
    e['glow'] = 0.15 * ss(3.6, 7, t) + 0.25 * ss(11.2, 12.2, t) + 0.8 * ss(16, 22, t) + 1.5 * ss(22.3, 23.3, t) + 6 * np.exp(-max(t - TB, 0) * 3.5) * (t >= TB)
    if t >= TB: e['glow'] = max(e['glow'], 1.1)
    e['time'] = t
    # lamp flicker (energy interference)
    fl = 0.0
    if 16.3 < t < TB:
        r = np.random.RandomState(int(t * 12)); fl = (r.rand() > 0.45) * r.uniform(0.4, 1.0) * ss(16.3, 17, t)
    if TB <= t < TB + 0.25: fl = 1.5
    e['lamp'] = fl
    e['spark_n'] = int(30 * ss(4, 8, t) + 60 * ss(11, 13, t) * (1 - ss(14, 16, t)) + 220 * ss(16, 22.5, t) + 400 * (t >= TB) * np.exp(-max(t - TB, 0) * 0.4))
    e['arcs'] = 0 if t < 6.5 else (1 if t < 16 else (2 + int(4 * ss(16, 22, t))))
    e['arc_on'] = (np.sin(t * 9.7) > 0.55 and t > 6.5) or t > 18.5
    e['shock'] = (t - TB) if t >= TB else -1.0
    e['flash'] = np.exp(-max(t - TB, 0) * 9.0) * (t >= TB) * 1.0 + 0.6 * ss(22.95, 23.3, t) * (t < TB)
    e['crack'] = ss(TB + 0.05, TB + 0.35, t)
    e['bolts'] = (t >= TB - 0.04) and (t < TB + 2.2)
    e['bolt_amt'] = np.exp(-max(t - TB, 0) * 1.4)
    e['lids'] = lids(t)
    e['fade'] = 1 - ss(28.2, 29.9, t)
    e['fade'] *= ss(0.0, 0.25, t)
    e['focus'] = focus(t)
    e['fstop'] = np.interp(t, [0, 1.5, 3, 30], [0.9, 1.2, 2.0, 2.2])
    e['outside_lightning'] = 1.0 if (abs(t - 18.3) < 0.06 or abs(t - 18.5) < 0.04 or abs(t - 20.9) < 0.05) else 0.0
    e['shake'] = shake(t)
    return e

def lids(t):
    """eyelid closure 0 open .. 1 closed"""
    c = 1 - ss(0.35, 0.9, t)
    c = max(c, 0.85 * np.exp(-((t - 1.25) / 0.07) ** 2))
    c = max(c, 0.6 * np.exp(-((t - 1.5) / 0.06) ** 2))
    for tb_ in (5.1, 9.6, 14.9, 19.4, 26.2, 28.9):
        c = max(c, 0.95 * np.exp(-((t - tb_) / 0.055) ** 2))
    c = max(c, 0.7 * ss(TB - 0.05, TB + 0.02, t) * (1 - ss(TB + 0.05, TB + 0.2, t)))
    return float(c)

def focus(t):
    # wrong focus at wake up, then on hands (~0.38 m), on cup when reaching
    f = np.interp(t, [0, 1.0, 2.2, 3.0, 4.2, 9.5, 10.6, 15, 16.5, 30], [0.08, 0.15, 2.0, 1.6, 0.40, 0.40, 0.75, 0.70, 0.38, 0.38])
    return float(f)
