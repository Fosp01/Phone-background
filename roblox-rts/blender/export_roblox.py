"""
Export main_island_v2.blend for Roblox Studio:   python export_roblox.py <root>

Writes <root>/roblox_import/:
  MainIsland.fbx        city, terrain mesh, roads, props (no FX, no nav boxes) + 3 alignment markers
  PlayerIslands.fbx     the 8 player islands + the same markers
  data/WarFXData.lua    fire / smoke / embers (Roblox coordinates)
  data/NavBlockersData.lua   troop-only blocker boxes
  data/NavGridData.lua  1-stud troop cost grid (JSON string)
  data/IslandsData.lua  8 player islands (centre, radius, build zone, colour, spawn)

Axis mapping Blender -> Roblox: (x, y, z) -> (x, z, -y). 1 Blender unit = 1 stud.
"""
import bpy
import bmesh
import json
import math
import os
import sys

ROOT = os.path.abspath(sys.argv[1])
OUTD = os.path.join(ROOT, "roblox_import")
DATA = os.path.join(OUTD, "data")
os.makedirs(DATA, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "blender", "main_island_v2.blend"))
sc = bpy.context.scene
MAX_TRIS = 19000


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def rbx(x, y, z):
    return (x, z, -y)


def v3(p):
    return f"Vector3.new({p[0]:.2f}, {p[1]:.2f}, {p[2]:.2f})"


def collect(col):
    out = []
    for o in col.all_objects:
        if o.type == "MESH" and o.data.name != "FX_emitter" and not o.name.startswith("NAV_"):
            out.append(o)
    return out


def split_large(ob, n=4):
    """Split a big flat mesh (roads, ground decals) into n x n tiles under the Roblox triangle limit."""
    if tris(ob) <= MAX_TRIS:
        return [ob]
    me = ob.data
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    x0, x1, y0, y1 = min(xs), max(xs) + 1e-3, min(ys), max(ys) + 1e-3
    pieces = []
    for i in range(n):
        for j in range(n):
            bm = bmesh.new()
            bm.from_mesh(me)
            kill = [f for f in bm.faces
                    if not (x0 + (x1 - x0) * i / n <= f.calc_center_median().x < x0 + (x1 - x0) * (i + 1) / n and
                            y0 + (y1 - y0) * j / n <= f.calc_center_median().y < y0 + (y1 - y0) * (j + 1) / n)]
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            if not bm.faces:
                bm.free()
                continue
            m2 = bpy.data.meshes.new(f"{me.name}_{i}{j}")
            bm.to_mesh(m2)
            bm.free()
            for mat in me.materials:
                m2.materials.append(mat)
            o2 = bpy.data.objects.new(f"{ob.name}_{i}{j}", m2)
            o2.matrix_world = ob.matrix_world.copy()
            for c in ob.users_collection:
                c.objects.link(o2)
            pieces.append(o2)
    bpy.data.objects.remove(ob)
    return [p for p in pieces for _ in [0]] if all(tris(p) <= MAX_TRIS for p in pieces) else \
        [q for p in pieces for q in split_large(p, 2)]


def add_markers(col):
    """Three tiny cubes: origin, +10 X, +10 Y (Blender). The Studio setup script uses them to fix offset/scale/axes."""
    made = []
    for name, loc in (("ALIGN_Origin", (0, 0, 0)), ("ALIGN_X10", (10, 0, 0)), ("ALIGN_Y10", (0, 10, 0))):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=0.4)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(bpy.data.materials["Kit"])
        o = bpy.data.objects.new(name, me)
        o.location = loc
        col.objects.link(o)
        made.append(o)
    return made


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, global_scale=1.0,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", axis_forward="-Z", axis_up="Y",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, path_mode="COPY", embed_textures=True,
                             bake_space_transform=False, use_triangles=True)
    print(f"exported {os.path.basename(path)}: {len(objs)} objects, {sum(tris(o) for o in objs)} tris, "
          f"{os.path.getsize(path) / 1e6:.1f} MB", flush=True)


main_col = bpy.data.collections["MAIN_ISLAND"]
isl_col = bpy.data.collections["PLAYER_ISLANDS"]
# make every collection visible for selection
for lc in bpy.context.view_layer.layer_collection.children:
    lc.hide_viewport = False
    for c in lc.children:
        c.hide_viewport = False

main_objs = []
for o in collect(main_col):
    main_objs += split_large(o)
main_objs += add_markers(main_col)
too_big = [o.name for o in main_objs if tris(o) > MAX_TRIS]
assert not too_big, too_big
export(main_objs, os.path.join(OUTD, "MainIsland.fbx"))
isl_objs = collect(isl_col) + add_markers(isl_col)
export(isl_objs, os.path.join(OUTD, "PlayerIslands.fbx"))

# ---------------- data modules ----------------
L = json.load(open(os.path.join(ROOT, "exports_v2", "layout.json")))
GROUND = 2.0
lines = ["-- Generated by export_roblox.py from the Blender scene. Roblox coordinates (studs).", "return {", "\tFire = {"]
lines += [f"\t\t{{ Position = {v3(rbx(*f['pos']))}, Size = {f['size']} }}," for f in L["fx"]["fire"]]
lines += ["\t},", "\tSmoke = {"]
lines += [f"\t\t{{ Position = {v3(rbx(*f['pos']))}, Height = {f['height']}, Heavy = {str(f['heavy']).lower()} }},"
          for f in L["fx"]["smoke"]]
lines += ["\t},", "\tEmbers = {"]
lines += [f"\t\t{{ Position = {v3(rbx(*f['pos']))}, Size = {f['size']} }}," for f in L["fx"]["embers"]]
lines += ["\t},", "}", ""]
open(os.path.join(DATA, "WarFXData.lua"), "w").write("\n".join(lines))

nav_lines = ["-- Troop-only blockers: { Position, Size, RotY (degrees), Kind }. Players never collide with these.", "return {"]
count = 0
for o in bpy.data.objects:
    if not o.name.startswith("NAV_") or o.type != "MESH" or o.data.name != "NAV_unit_cube":
        continue
    sx, sy, sz = o.scale
    pos = rbx(o.location.x, o.location.y, o.location.z + sz / 2)
    kind = o.name.split(".")[0][4:]
    nav_lines.append(f"\t{{ Position = {v3(pos)}, Size = Vector3.new({sx:.2f}, {sz:.2f}, {sy:.2f}), "
                     f"RotY = {math.degrees(o.rotation_euler.z):.1f}, Kind = \"{kind}\" }},")
    count += 1
nav_lines += ["}", ""]
open(os.path.join(DATA, "NavBlockersData.lua"), "w").write("\n".join(nav_lines))

grid = open(os.path.join(ROOT, "exports_v2", "nav_grid.json")).read()
open(os.path.join(DATA, "NavGridData.lua"), "w").write(
    "-- 1-stud troop navigation cost grid. Row r = Blender Y (origin + r) = Roblox Z -(origin + r); column = X.\n"
    "-- Costs: 10 road, 12 paved, 15 ground, 30 rubble (slow), 254 water, 255 blocked.\n"
    "return [==[" + grid + "]==]\n")

isl = ["-- The 8 player islands (Roblox coordinates).", "return {"]
for i in L["player_islands"]:
    cx, cy = i["center"]
    c = i["color"]
    pier = (i["pier_dir"][0], 0, -i["pier_dir"][1])
    isl.append(f"\t{{ Id = {i['id']}, Center = {v3(rbx(cx, cy, GROUND))}, Radius = {i['radius']}, "
               f"BuildZoneHalf = {i['build_zone_half']}, BoundaryRadius = {i['boundary_radius']}, "
               f"Color = Color3.fromRGB({c[0]}, {c[1]}, {c[2]}), Spawn = {v3(rbx(cx, cy, GROUND + 0.2))}, "
               f"PierDirection = {v3(pier)} }},")
isl += ["}", ""]
open(os.path.join(DATA, "IslandsData.lua"), "w").write("\n".join(isl))
print(f"data: {len(L['fx']['fire'])} fires, {len(L['fx']['smoke'])} smoke, {count} nav blockers, 8 islands", flush=True)
