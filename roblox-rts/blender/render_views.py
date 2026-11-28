"""Render preview views of main_island.blend:  python render_views.py <root_dir> [view ...]"""
import bpy
import math
import os
import sys
from mathutils import Vector

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
ONLY = set(sys.argv[2:])
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "blender", "main_island.blend"))
scene = bpy.context.scene

engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
try:
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
except Exception as e:
    print("cycles unavailable:", e, engines)
    scene.render.engine = engines[0]
print("engine:", scene.render.engine)
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.film_transparent = False
scene.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in [
    i.identifier for i in scene.view_settings.bl_rna.properties["look"].enum_items] else "None"

cam = scene.camera


def aim(loc, target, lens=50, ortho=None):
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO" if ortho else "PERSP"
    if ortho:
        cam.data.ortho_scale = ortho
    cam.data.lens = lens


VIEWS = {
    "01_overview": dict(loc=(520, -760, 620), target=(0, -10, 0), lens=50),
    "02_world_layout": dict(loc=(0, -0.01, 2600), target=(0, 0, 0), ortho=1500),
    "03_downtown_rts": dict(loc=(70, -95, 85), target=(10, -5, 0), lens=40),
    "04_street_scale": dict(loc=(2, 20, 14), target=(-1, 47, 3), lens=30),
    "05_frontline": dict(loc=(110, -150, 70), target=(45, -80, 2), lens=40),
    "06_harbor": dict(loc=(40, -350, 60), target=(0, -255, 2), lens=40),
}
os.makedirs(os.path.join(ROOT, "renders"), exist_ok=True)
for name, v in VIEWS.items():
    if ONLY and name not in ONLY:
        continue
    aim(v["loc"], v["target"], v.get("lens", 50), v.get("ortho"))
    scene.render.filepath = os.path.join(ROOT, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)
    print("rendered", name, flush=True)
