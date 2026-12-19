# Downloads the block/item textures used by ep1 from Mojang's official client jar at build time (not stored in the repo).
import json, urllib.request, zipfile, io, os
from PIL import Image
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex"); os.makedirs(D, exist_ok=True)
m = json.load(urllib.request.urlopen("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"))
rel = m["latest"]["release"]; v = [x for x in m["versions"] if x["id"] == rel][0]
vj = json.load(urllib.request.urlopen(v["url"]))
z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(vj["downloads"]["client"]["url"]).read()))
WANT = ["block/spruce_planks", "block/dark_oak_planks", "block/oak_planks", "block/spruce_log", "block/spruce_log_top",
        "block/dark_oak_log", "block/spruce_leaves", "block/cobblestone", "block/stone_bricks", "block/snow",
        "block/red_wool", "block/white_wool", "block/gray_wool", "block/bookshelf", "item/cookie", "block/fire_0",
        "block/smooth_stone", "block/glass"]
for w in WANT:
    out = os.path.join(D, w.split("/")[1] + ".png")
    try:
        open(out, "wb").write(z.read("assets/minecraft/textures/" + w + ".png"))
    except KeyError:
        print("missing texture", w); Image.new("RGBA", (16, 16), (128, 128, 128, 255)).save(out)
for n, t in [("spruce_leaves", (97, 153, 97))]:
    im = Image.open(os.path.join(D, n + ".png")).convert("RGBA"); px = im.load()
    for x in range(im.width):
        for y in range(im.height):
            r, g, b, a = px[x, y]; px[x, y] = (r*t[0]//255, g*t[1]//255, b*t[2]//255, a)
    im.save(os.path.join(D, n + "_t.png"))
# calmer tree leaves: 8x8 (bigger pixels), opaque, contrast pulled 45% toward the mean, no bright speckles
im = Image.open(os.path.join(D, "spruce_leaves_t.png")).convert("RGBA"); px = im.load(); W, H = im.size
op = [px[x, y][:3] for x in range(W) for y in range(H) if px[x, y][3] > 0]
mean = tuple(sum(c[i] for c in op)//len(op) for i in range(3))
sm = Image.new("RGBA", (8, 8)); sp = sm.load()
for X in range(8):
    for Y in range(8):
        cs = [px[2*X + dx, 2*Y + dy] for dx in (0, 1) for dy in (0, 1)]
        cs = [c[:3] if c[3] > 0 else tuple(int(v*0.55) for v in mean) for c in cs]
        avg = [sum(c[i] for c in cs)/4 for i in range(3)]
        sp[X, Y] = tuple(int(min(255, mean[i] + (avg[i] - mean[i])*0.85)*1.0) for i in range(3)) + (255,)
sm.save(os.path.join(D, "spruce_leaves_soft.png"))
f = Image.open(os.path.join(D, "fire_0.png")).convert("RGBA"); f.crop((0, 0, 16, 16)).save(os.path.join(D, "fire_tile.png"))
print("textures ok", rel)
