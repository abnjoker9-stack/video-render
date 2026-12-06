# Procedural right hand + forearm mesh (cm), skin weights and attributes.
# Rest pose: wrist at origin, fingers +Y, back of hand +Z, thumb on -X side.
import numpy as np
from skimage import measure
from scipy import sparse
from scipy.spatial import cKDTree

def nrm(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)

def round_cone(P, a, b, r1, r2, zs=1.0, frame_up=(0, 0, 1)):
    """distance to round cone a->b, optional flatten along up axis (zs>1 = thinner)"""
    a = np.asarray(a, float); b = np.asarray(b, float)
    d = b - a; L = np.linalg.norm(d); y = d / L
    up = np.asarray(frame_up, float); z = up - y * np.dot(up, y); z /= np.linalg.norm(z); x = np.cross(y, z)
    Q = P - a
    lx = Q @ x; ly = Q @ y; lz = (Q @ z) * zs
    # iq round cone in 2D (radial, axial)
    q = np.sqrt(lx * lx + lz * lz)
    b_ = (r1 - r2) / L; a_ = np.sqrt(max(1 - b_ * b_, 1e-6))
    k = -q * b_ + ly * a_  # dot(q2,(-b,a))
    res = np.empty_like(q)
    m1 = k < 0; m2 = k > a_ * L
    m3 = ~(m1 | m2)
    res[m1] = np.sqrt(q[m1] ** 2 + ly[m1] ** 2) - r1
    res[m2] = np.sqrt(q[m2] ** 2 + (ly[m2] - L) ** 2) - r2
    res[m3] = (q[m3] * a_ + ly[m3] * b_) - r1
    return res

def ellipsoid(P, c, r, rot=None):
    Q = P - np.asarray(c, float)
    if rot is not None: Q = Q @ rot
    r = np.asarray(r, float)
    k0 = np.linalg.norm(Q / r, axis=-1); k1 = np.linalg.norm(Q / (r * r), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)

def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)

def rotz(deg):
    t = np.radians(deg); c, s = np.cos(t), np.sin(t)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

# ---------------- skeleton -----------------
FING = {  # mcp, fan deg (toward +x), lengths, radii(prox base..tip)
    'index': ((-2.75, 9.15, 0.15), -7.0, (4.0, 2.45, 1.95), (0.93, 0.84, 0.80, 0.73, 0.70, 0.62)),
    'middle': ((-0.85, 9.6, 0.2), -1.5, (4.5, 2.85, 2.05), (0.96, 0.87, 0.83, 0.75, 0.72, 0.63)),
    'ring': ((1.0, 9.25, 0.15), 4.0, (4.2, 2.7, 1.95), (0.91, 0.82, 0.79, 0.72, 0.69, 0.60)),
    'pinky': ((2.65, 8.1, 0.05), 10.5, (3.35, 2.05, 1.8), (0.80, 0.72, 0.69, 0.63, 0.61, 0.54)),
}
bones = []  # name, head, tail, up, parent
def addb(n, h, t, up, p): bones.append((n, np.array(h, float), np.array(t, float), nrm(up), p))
addb('fa_a', (0, -26, 0), (0, -13, 0), (0, 0, 1), None)
addb('fa_b', (0, -13, 0), (0, -0.0, 0), (0, 0, 1), 'fa_a')
addb('hand', (0, 0, 0), (-0.6, 7.6, 0.1), (0, 0, 1), 'fa_b')
addb('mc_r', (0.55, 0.9, 0), FING['ring'][0], (0, 0, 1), 'hand')
addb('mc_p', (1.35, 1.0, 0), FING['pinky'][0], (0, 0, 1), 'hand')
seg_prims = []  # (bone, a, b, r1, r2, zs)
for f, (mcp, fan, Ls, rs) in FING.items():
    d = rotz(-fan) @ np.array([0, 1, 0.0])  # rotate toward +x
    # slight droop so fingers have a relaxed arc in rest
    p = np.array(mcp, float); par = 'hand' if f in ('index', 'middle') else ('mc_r' if f == 'ring' else 'mc_p')
    names = [f + '_1', f + '_2', f + '_3']
    for i in range(3):
        q = p + d * Ls[i]
        addb(names[i], p, q, (0, 0, 1), par)
        seg_prims.append((names[i], p.copy(), q.copy(), rs[2 * i], rs[2 * i + 1], 1.12))
        par = names[i]; p = q
TH_CMC = np.array([-1.55, 1.3, -0.85])
th_up = nrm((-0.78, 0.05, 0.62))
d1 = nrm((-0.60, 0.74, -0.30)); m = TH_CMC + d1 * 4.3
d2 = nrm((-0.40, 0.89, -0.22)); p2 = m + d2 * 3.05
d3 = nrm((-0.27, 0.95, -0.16)); p3 = p2 + d3 * 2.55
addb('thumb_0', TH_CMC, m, th_up, 'hand')
addb('thumb_1', m, p2, th_up, 'thumb_0')
addb('thumb_2', p2, p3, th_up, 'thumb_1')
seg_prims.append(('thumb_0', TH_CMC, m, 1.35, 1.12, 1.0))
seg_prims.append(('thumb_1', m, p2, 1.08, 0.96, 1.15))
seg_prims.append(('thumb_2', p2, p3, 0.95, 0.76, 1.2))

# ---------------- SDF -----------------
h = 0.14
xs = np.arange(-8.6, 7.6, h); ys = np.arange(-27.5, 20.0, h); zs_ = np.arange(-4.6, 4.6, h)
X, Y, Z = np.meshgrid(xs, ys, zs_, indexing='ij')
P = np.stack([X, Y, Z], -1).reshape(-1, 3)
print('grid', X.shape, len(P))

labels = []
def prim(name, d):
    labels.append(name); return d

D = []
# forearm: elliptic tapered (elbow wide) -> wrist
fa = round_cone(P * np.array([1.0, 1, 1.0]), (0, -27.0, 0.25), (0, -12, 0.15), 3.3, 2.75, zs=1.18)
fa2 = round_cone(P, (0, -12, 0.15), (0, -0.6, 0.0), 2.75, 2.15, zs=1.30)
forearm = smin(fa, fa2, 1.5)
# flatten wrist sideways a bit: ellipse via scaling x
wrist = ellipsoid(P, (0, -0.6, -0.05), (2.85, 2.2, 1.75))
forearm = smin(forearm, wrist, 1.2)
D.append(prim('forearm', forearm))
# palm metacarpals
mcs = [((-1.3, 0.8, 0.0), (-2.7, 8.9, 0.05), 1.25, 1.02), ((-0.25, 0.9, 0.1), (-0.85, 9.3, 0.15), 1.25, 1.05),
       ((0.75, 1.0, 0.05), (1.0, 8.95, 0.05), 1.2, 1.0), ((1.65, 1.1, -0.05), (2.6, 7.9, -0.05), 1.15, 0.92)]
palm = None
for a, b, r1, r2 in mcs:
    d = round_cone(P, a, b, r1, r2, zs=1.35)
    palm = d if palm is None else smin(palm, d, 1.1)
then = ellipsoid(P, (-1.85, 2.9, -0.85), (1.75, 2.7, 1.35), rotz(28))
hypo = ellipsoid(P, (2.15, 3.4, -0.55), (1.25, 3.1, 1.05), rotz(-6))
pad = ellipsoid(P, (-0.1, 8.1, -0.45), (3.9, 1.15, 0.95), rotz(4))
palm = smin(palm, then, 0.9); palm = smin(palm, hypo, 0.9); palm = smin(palm, pad, 0.6)
D.append(prim('palm', palm))
for (bn, a, b, r1, r2, zz) in seg_prims:
    up = th_up if bn.startswith('thumb') else (0, 0, 1)
    D.append(prim(bn, round_cone(P, a, b, r1, r2, zs=zz, frame_up=up)))
# knuckle bumps (on back of hand) belong to palm
kn = None
for f in FING:
    c = np.array(FING[f][0]) + np.array([0, -0.15, 0.45])
    d = ellipsoid(P, c, (0.75, 0.8, 0.65))
    kn = d if kn is None else np.minimum(kn, d)
Dst = np.stack(D, 0)
lab = np.argmin(Dst, 0)
# combine: forearm+palm smooth, fingers smooth into palm, thumb_0 smooth large
total = smin(forearm, palm, 1.2)
total = smin(total, kn, 0.35)
for i, (bn, *_r) in enumerate(seg_prims):
    d = D[2 + i]
    k = 0.55 if bn.endswith('_1') else (0.9 if bn == 'thumb_0' else 0.18)
    total = smin(total, d, k)
total = total.reshape(X.shape)
verts, faces, normals, _ = measure.marching_cubes(total, 0.0, spacing=(h, h, h), allow_degenerate=False)
verts += np.array([xs[0], ys[0], zs_[0]])
print('mesh', verts.shape, faces.shape)
# winding from skimage is outward already

# ---- clean: keep largest component
n = len(verts)
A = sparse.coo_matrix((np.ones(len(faces) * 3), (np.repeat(faces, 3, 0).ravel()[:0] if False else faces[:, [0, 1, 2]].ravel(), faces[:, [1, 2, 0]].ravel())), shape=(n, n)).tocsr()
A = ((A + A.T) > 0).astype(np.float32)
from scipy.sparse.csgraph import connected_components
nc, comp = connected_components(A)
big = np.bincount(comp).argmax()
keep = comp == big
remap = -np.ones(n, int); remap[keep] = np.arange(keep.sum())
faces = remap[faces]; faces = faces[(faces >= 0).all(1)]
verts = verts[keep]; n = len(verts)
A = A[keep][:, keep]
deg = np.asarray(A.sum(1)).ravel()
# taubin smoothing for nicer surface
Dinv = sparse.diags(1.0 / np.maximum(deg, 1))
Lm = Dinv @ A
for it in range(6):
    verts = verts + 0.5 * (Lm @ verts - verts)
    verts = verts - 0.53 * (Lm @ verts - verts)

# ---- labels per vertex (nearest primitive), evaluated at vertex positions
names_all = ['forearm', 'palm'] + [s[0] for s in seg_prims]
DV = [smin(round_cone(verts, (0, -27.0, 0.25), (0, -12, 0.15), 3.3, 2.75, zs=1.18), round_cone(verts, (0, -12, 0.15), (0, -0.6, 0.0), 2.75, 2.15, zs=1.30), 1.5)]
DV[0] = smin(DV[0], ellipsoid(verts, (0, -0.6, -0.05), (2.85, 2.2, 1.75)), 1.2)
pv = None
mcl = []
for a, b, r1, r2 in mcs:
    d = round_cone(verts, a, b, r1, r2, zs=1.35); mcl.append(d)
    pv = d if pv is None else smin(pv, d, 1.1)
pv = smin(pv, ellipsoid(verts, (-1.85, 2.9, -0.85), (1.75, 2.7, 1.35), rotz(28)), 0.9)
pv = smin(pv, ellipsoid(verts, (2.15, 3.4, -0.55), (1.25, 3.1, 1.05), rotz(-6)), 0.9)
pv = smin(pv, ellipsoid(verts, (-0.1, 8.1, -0.45), (3.9, 1.15, 0.95), rotz(4)), 0.6)
DV.append(pv)
for (bn, a, b, r1, r2, zz) in seg_prims:
    up = th_up if bn.startswith('thumb') else (0, 0, 1)
    DV.append(round_cone(verts, a, b, r1, r2, zs=zz, frame_up=up))
DV = np.stack(DV, 0); vl = np.argmin(DV, 0)

bnames = [b[0] for b in bones]; bi = {n_: i for i, n_ in enumerate(bnames)}
NB = len(bones)
W = np.zeros((n, NB), np.float32)
y = verts[:, 1]; x = verts[:, 0]
def ss(e0, e1, v):
    t = np.clip((v - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)
for li, ln in enumerate(names_all):
    m_ = vl == li
    if ln == 'forearm' or ln == 'palm':
        # forearm twist chain by y, palm = hand + metacarpal flex
        t_hand = ss(-1.8, 1.2, y[m_])
        t_b = ss(-19.0, -8.0, y[m_]) * (1 - t_hand)
        t_a = (1 - t_hand) - t_b
        W[m_, bi['fa_a']] += t_a; W[m_, bi['fa_b']] += t_b
        wp = ss(0.2, 1.9, x[m_]) * ss(1.5, 7.5, y[m_])
        wr = (1 - ss(1.7, 2.4, x[m_])) * wp * 0.9; wpk = ss(1.7, 2.4, x[m_]) * wp * 0.9
        W[m_, bi['mc_r']] += t_hand * wr; W[m_, bi['mc_p']] += t_hand * wpk
        # thenar follows thumb metacarpal partially
        dth = np.linalg.norm(verts[m_] - (TH_CMC + d1 * 2.0), axis=1)
        wt = np.clip(1 - dth / 2.2, 0, 1) * 0.75 * t_hand
        W[m_, bi['thumb_0']] += wt
        W[m_, bi['hand']] += t_hand * (1 - wr - wpk) - wt
    else:
        W[m_, bi[ln]] += 1.0
# diffuse finger/thumb weights along the surface for smooth joints
Wd = W.copy()
for it in range(28):
    Wd = 0.5 * Wd + 0.5 * (Lm @ Wd)
# keep the broad forearm functions exact on forearm
fm = vl == 0
Wd[fm] = W[fm] * 0.0 + Wd[fm]
W = Wd
W[W < 0] = 0
idx = np.argsort(-W, 1)[:, :4]
val = np.take_along_axis(W, idx, 1); val /= val.sum(1, keepdims=True)

# ---- attributes
# normals (area weighted)
fn = np.cross(verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]])
vn = np.zeros_like(verts)
for k in range(3): np.add.at(vn, faces[:, k], fn)
vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-9
nail = np.zeros(n, np.float32)
for (bn, a, b, r1, r2, zz) in seg_prims:
    if not bn.endswith('_3') and bn != 'thumb_2': continue
    li = names_all.index(bn); m_ = vl == li
    up = th_up if bn.startswith('thumb') else np.array([0, 0, 1.0])
    dd = nrm(b - a); upp = nrm(up - dd * np.dot(up, dd)); side = np.cross(dd, upp)
    Q = verts[m_] - a
    t = (Q @ dd) / np.linalg.norm(b - a); lat = Q @ side; hz = Q @ upp
    w = 0.55 * r2 / 0.62 if not bn.startswith('thumb') else 0.66
    v_ = ss(0.30, 0.42, t) * (1 - ss(w * 0.82, w * 1.0, np.abs(lat))) * ss(0.15, 0.35, hz / r2)
    nail[m_] = v_
# vein mask: forearm upper part, palm, back, fingers fading toward tips
along = y.copy()
vmask = ss(-22, -12, y)
# growth param 0 at forearm -> 1 fingertips
grow = np.clip((y + 22) / 42.0, 0, 1)
side_palm = (-vn[:, 2]).astype(np.float32)  # >0 palm side in rest
np.savez_compressed('hand.npz', V=verts.astype(np.float32), F=faces.astype(np.int32), Widx=idx.astype(np.int16), Wval=val.astype(np.float32),
                    bnames=np.array(bnames), bhead=np.array([b[1] for b in bones], np.float32), btail=np.array([b[2] for b in bones], np.float32),
                    bup=np.array([b[3] for b in bones], np.float32), bpar=np.array([b[4] or '' for b in bones]),
                    nail=nail, vmask=vmask.astype(np.float32), grow=grow.astype(np.float32), palmside=side_palm)
print('saved', n, len(faces))
