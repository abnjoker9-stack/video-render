"""Fast PIL renderer of the same rig/timeline (used locally to check the rig before Blender)."""
import sys, os, math
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import anim as A

HERE = A.HERE
SC = float(os.environ.get("PSC", "0.5"))
W, H = int(A.FW * SC), int(A.FH * SC)
BG = Image.open(os.path.join(HERE, "bg.png")).convert("RGBA")
IM = {n: Image.open(os.path.join(HERE, "parts", A.RIG["parts"][n]["file"])).convert("RGBA") for n in A.PARTS}

def inv(M):
    a, b, c = M[0]; d, e, f = M[1]
    det = a * e - b * d
    return (e / det, -b / det, (b * f - c * e) / det, -d / det, a / det, (c * d - a * f) / det)

def render(f):
    J, ex = A.pose(f)
    pm, M = A.part_mats(J, ex)
    sx, sy = ex["shake"]
    cam = A.mul(A.S(SC, SC), A.T(-sx, -sy))
    bgM = A.mul(A.mul(cam, A.T(960, 540)), A.mul(A.S(1.04, 1.04), A.T(-960, -540)))
    out = BG.transform((W, H), Image.AFFINE, inv(bgM), Image.BILINEAR)
    # contact shadow
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
    gx, gy = A.apply(cam, (ex["root"]["x"], ex["root"]["ground"]))
    rw = 210 * ex["root"]["scale"] / 0.6 * SC
    d.ellipse([gx - rw, gy - rw * 0.12, gx + rw, gy + rw * 0.12], fill=(10, 5, 25, 110))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6 * SC)))
    for name, (Mp, z) in sorted(pm.items(), key=lambda kv: kv[1][1]):
        if not A.visible(name, ex): continue
        layer = IM[name].transform((W, H), Image.AFFINE, inv(A.mul(cam, Mp)), Image.BILINEAR)
        out.alpha_composite(layer)
    bolts, sparks = A.effects(f, J, ex, M)
    if bolts or sparks:
        glow = Image.new("RGB", (W, H)); core = Image.new("RGB", (W, H))
        dg, dc = ImageDraw.Draw(glow), ImageDraw.Draw(core)
        for pts, w, it in bolts:
            P = [A.apply(cam, p) for p in pts]
            k = max(0.0, min(1.0, it))
            dg.line(P, fill=(int(255 * k), int(190 * k), int(30 * k)), width=max(1, int(w * 3.2 * SC)))
            dc.line(P, fill=(int(255 * k), int(250 * k), int(215 * k)), width=max(1, int(w * SC)))
        for p, q, it in sparks:
            dc.line([A.apply(cam, p), A.apply(cam, q)], fill=(int(255 * it), int(225 * it), int(120 * it)), width=max(1, int(3 * SC)))
        g = ImageChops.add(glow.filter(ImageFilter.GaussianBlur(14 * SC)), glow.filter(ImageFilter.GaussianBlur(40 * SC)))
        o = out.convert("RGB")
        o = ImageChops.add(o, g); o = ImageChops.add(o, glow.filter(ImageFilter.GaussianBlur(3 * SC))); o = ImageChops.lighter(o, core)
        out = o.convert("RGBA")
    if ex["flash"] > 0:
        out = Image.blend(out, Image.new("RGBA", (W, H), (255, 255, 240, 255)), min(1, ex["flash"]) * 0.9)
    return out.convert("RGB")

if __name__ == "__main__":
    outdir = sys.argv[1]; os.makedirs(outdir, exist_ok=True)
    frames = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else range(A.NFRAMES)
    for f in frames:
        render(f).save(os.path.join(outdir, "%04d.png" % f))
