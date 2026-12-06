# post: bloom, vignette, eyelids, flash, fade, grain, impact chroma shift.  usage: python3 pov_post.py in_dir out_dir
import sys, os, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pov_motion as M

def process(img, f):
    t = f / M.FPS; e = M.fx(t)
    a = np.asarray(img).astype(np.float32) / 255.0
    H, W = a.shape[:2]
    # bloom from bright areas (multi scale on a small copy)
    lum = a.max(2)
    br = a * np.clip((lum - 0.62) / 0.38, 0, 1)[..., None]
    s = 4
    sm = br[::s, ::s]
    bl = np.zeros_like(sm)
    for sig, w in ((2, 0.55), (6, 0.45), (16, 0.35), (40, 0.25)):
        bl += w * np.stack([gaussian_filter(sm[..., c], sig * W / 1920 * 4 / s) for c in range(3)], 2)
    bl = zoom(bl, (H / bl.shape[0], W / bl.shape[1], 1), order=1)[:H, :W]
    bl *= np.array([0.75, 0.95, 1.0])
    a = 1 - (1 - a) * (1 - np.clip(bl * 1.25, 0, 1))
    # chroma shift on impact
    sh = int(round(2 + 10 * e['flash'] + 3 * min(e['shake'], 1.0)))
    if sh > 0:
        a[..., 0] = np.roll(a[..., 0], sh, 1); a[..., 2] = np.roll(a[..., 2], -sh, 1)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx / W - 0.5) * 2; ny = (yy / H - 0.5) * 2
    # vignette
    r2 = nx * nx * 0.8 + ny * ny
    vig = np.clip(1 - 0.38 * r2 ** 1.3, 0.25, 1)
    a *= vig[..., None]
    # flash
    fl = min(1.0, e['flash'] * 0.9)
    a = a + (1 - a) * fl * np.array([0.8, 0.95, 1.0])
    # eyelids: curved lids closing from top and bottom
    c = e['lids']
    if c > 0.005:
        top = -1.15 + 1.15 * c + 0.18 * nx * nx  # lid edge in ny coords
        bot = 1.15 - 1.15 * c - 0.12 * nx * nx
        soft = 0.10 + 0.25 * c
        m = np.clip((ny - top) / soft, 0, 1) * np.clip((bot - ny) / soft, 0, 1)
        a *= m[..., None]
    # fade
    a *= e['fade']
    # grain
    rng = np.random.RandomState(f)
    a += (rng.rand(H, W, 1).astype(np.float32) - 0.5) * 0.025
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))

if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]; os.makedirs(dst, exist_ok=True)
    for fn in sorted(os.listdir(src)):
        if not fn.endswith('.png') or not fn[:4].isdigit(): continue
        f = int(fn[:4])
        process(Image.open(os.path.join(src, fn)).convert('RGB'), f).save(os.path.join(dst, fn))
        print('post', fn, flush=True)
