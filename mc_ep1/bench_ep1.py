# timing benchmark for the ep1 animation render: steady-state seconds per frame at several settings
import os, sys, time
ANIM_MODE = True
D = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(D, "scene_ep1.py")).read())
r.resolution_x = 1920; r.resolution_y = 1080
r.image_settings.file_format = "JPEG"; r.image_settings.quality = 92
os.makedirs(OUT, exist_ok=True)
for n in (4, 8):
    reset(); cam = SHOTS[n][1](); bpy.context.view_layer.update()
    for tag, pct, smp, vs in (("540_s8", 50, 8, 16), ("540_s8b", 50, 8, 16), ("540_s8_mb", 50, 8, 16), ("1080_s16", 100, 16, 32), ("1080_s24", 100, 24, 48)):
        r.resolution_percentage = pct; e.taa_render_samples = smp
        try: e.volumetric_samples = vs
        except Exception: pass
        r.use_motion_blur = tag.endswith("_mb")
        r.filepath = os.path.join(OUT, f"b{n}_{tag}.jpg"); t = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"BENCH shot{n} {tag} sec={time.time()-t:.1f}", flush=True)
print("BENCH_DONE")
