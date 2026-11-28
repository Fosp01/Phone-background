"""Render review views of main_island_v2.blend:  python render_v2.py <root> [view ...] [--anim]"""
import bpy, math, os, sys
from mathutils import Vector
ROOT = os.path.abspath(sys.argv[1])
args = sys.argv[2:]
ANIM = "--anim" in args
ONLY = {a for a in args if not a.startswith("--")}
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "blender", "main_island_v2.blend"))
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 24
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 3
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
cam = sc.camera
OUTD = os.path.join(ROOT, "renders_v2")


def aim(loc, target, lens=40, ortho=None):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO" if ortho else "PERSP"
    if ortho:
        cam.data.ortho_scale = ortho
    cam.data.lens = lens


VIEWS = {
    "01_overview": dict(loc=(300, -390, 300), target=(0, 0, 0), lens=42),
    "02_top_down": dict(loc=(0, -0.01, 1200), target=(0, 0, 0), ortho=420),
    "03_world_8_islands": dict(loc=(0, -0.01, 2500), target=(0, 0, 0), ortho=860),
    "04_skyline": dict(loc=(120, -170, 22), target=(-10, 10, 18), lens=30),
    "05_destroyed_towers": dict(loc=(10, -60, 55), target=(-30, 15, 15), lens=32),
    "06_street_scale": dict(loc=(4, -44, 7), target=(0, -14, 8), lens=26),
    "07_canal_bridges": dict(loc=(-70, 50, 38), target=(-100, 96, 2), lens=35),
    "08_frontline": dict(loc=(40, -110, 48), target=(-6, -48, 2), lens=35),
    "09_harbor": dict(loc=(60, -250, 60), target=(0, -160, 2), lens=35),
    "10_player_island": dict(loc=(75, 255, 80), target=(0, 335, 2), lens=35),
}
for name, v in VIEWS.items():
    if ONLY and name not in ONLY:
        continue
    aim(v["loc"], v["target"], v.get("lens", 40), v.get("ortho"))
    sc.render.filepath = os.path.join(OUTD, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("rendered", name, flush=True)

if ANIM:   # short clip of burning towers to show the fire/smoke animation
    os.makedirs(os.path.join(OUTD, "anim"), exist_ok=True)
    aim((15, -40, 48), (-34, 25, 22), lens=30)
    sc.render.resolution_x, sc.render.resolution_y = 720, 405
    sc.cycles.samples = 10
    for i, f in enumerate(range(1, 97, 2)):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(OUTD, "anim", f"f{i:03d}.png")
        bpy.ops.render.render(write_still=True)
    print("rendered anim", flush=True)
