# speed variants for the ep1 render (steady-state seconds per frame, 960x540, 8 samples)
import os, sys, time
ANIM_MODE = True
D = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(D, "scene_ep1.py")).read())
V = int(arg("--job", default="0"))
r.resolution_x = 1920; r.resolution_y = 1080; r.resolution_percentage = 50
r.image_settings.file_format = "JPEG"; r.image_settings.quality = 90
e.taa_render_samples = 8
try: e.volumetric_samples = 16; e.volumetric_tile_size = "8"
except Exception: pass
KEEP = {MOON.name, BEAM.name, KEY.name, GIFT_L.name, SCARE_L.name}
if V >= 1: e.use_volumetric_shadows = False
if V >= 2: e.volumetric_tile_size = "16"; e.volumetric_samples = 12
if V >= 3:
    for o in sc.objects:
        if o.type == "LIGHT" and o.name not in KEEP and not o.name.startswith("Point"): pass
    n = 0
    for o in sc.objects:
        if o.type == "LIGHT" and o.name not in KEEP:
            if o.data.use_shadow: o.data.use_shadow = False; n += 1
    print("BENCH shadows off on", n, "lights")
if V >= 4:
    for a_ in ("use_gtao",):
        try: setattr(e, a_, False)
        except Exception: pass
    try: e.shadow_ray_count = 1; e.shadow_step_count = 4
    except Exception: pass
if V == 5:
    hide_tree(VOL, True)
print("BENCH lights:", sum(1 for o in sc.objects if o.type == "LIGHT"), "with shadow:", sum(1 for o in sc.objects if o.type == "LIGHT" and o.data.use_shadow))
for n in (4, 8):
    reset(); SHOTS[n][1](); bpy.context.view_layer.update()
    for rep in range(2):
        r.filepath = os.path.join(OUT, f"v{V}_s{n}_{rep}.jpg"); t = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"BENCH v{V} shot{n} rep{rep} sec={time.time()-t:.1f}", flush=True)
print("BENCH_DONE")
