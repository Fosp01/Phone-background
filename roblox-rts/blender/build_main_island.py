"""
Military RTS - Main Island generator (Blender, run headless with the `bpy` module)

    python build_main_island.py <output_dir>

Builds the destroyed modern-European city on the main island, the sea, placeholder
player islands, scale references and the troop navigation data, then writes:

    <out>/blender/main_island.blend      the Blender scene to inspect
    <out>/exports/main_island.glb        web-viewer export (GPU instanced)
    <out>/exports/layout.json            every kit instance + FX points (for Roblox later)
    <out>/exports/nav_grid.json          1-stud troop navigation cost grid (RLE)
    <out>/renders/nav_grid.png           colour preview of the nav grid

Units: 1 Blender unit = 1 Roblox stud. Z is up in Blender (Y is up in Roblox).
Style: flat-shaded blocky low-poly, one shared 64x64 palette texture (same look as the
military skin system: SmoothPlastic/Fabric blocks, tan/coyote military colours).
"""

import bpy
import math
import random
import json
import os
import sys
import time

import numpy as np
from mathutils import Vector, Matrix, Euler

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out")
for sub in ("blender", "exports", "renders"):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)

T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "NONE"  # 1 BU = 1 stud

# ---------------------------------------------------------------------------
# Palette (sRGB 0-255). Military colours are the same as the soldier skin.
# ---------------------------------------------------------------------------
PALETTE = {
    # buildings
    "concrete_l": (184, 182, 176), "concrete_p": (160, 162, 160), "concrete_d": (128, 130, 133),
    "interior": (170, 165, 155), "slab": (145, 143, 138),
    "roof_flat": (105, 105, 104), "roof_tile": (140, 64, 46), "roof_metal": (96, 102, 104),
    "plaster_cream": (220, 205, 170), "plaster_yellow": (216, 196, 132), "plaster_blue": (160, 176, 186),
    "plaster_salmon": (206, 156, 132), "brick": (140, 76, 56), "brick_dark": (110, 62, 48),
    "trim_white": (216, 214, 204), "office_grey": (128, 135, 142), "glass": (46, 60, 74),
    "stone": (176, 168, 150), "metal_green": (104, 118, 104), "metal_grey": (120, 124, 126),
    "window": (28, 32, 36), "shop_glass": (40, 52, 60), "door": (70, 52, 40),
    "burnt": (26, 24, 23), "scorch": (44, 40, 38), "fire_window": (255, 140, 40),
    "awning_red": (150, 50, 45), "awning_green": (60, 100, 70), "awning_blue": (60, 80, 120),
    "rebar": (80, 56, 44), "rubble": (150, 144, 134), "rubble_dark": (100, 96, 90),
    # ground / roads
    "asphalt": (52, 54, 57), "asphalt_patch": (40, 42, 44), "asphalt_crack": (28, 29, 30),
    "line_white": (210, 208, 196), "line_yellow": (200, 170, 70),
    "sidewalk": (140, 140, 136), "curb": (165, 165, 160), "courtyard": (98, 95, 88),
    "grass_dead": (108, 112, 74), "grass": (84, 104, 60), "plaza": (160, 152, 138), "industrial": (118, 118, 114),
    "ground": (116, 108, 86), "sand": (204, 188, 148), "seabed": (120, 110, 85), "quay": (130, 132, 132),
    "crater_dark": (30, 28, 26), "crater_mid": (62, 57, 51), "crater_rim": (96, 88, 76),
    # vehicles
    "car_red": (140, 50, 44), "car_blue": (54, 76, 110), "car_white": (196, 196, 190), "car_grey": (110, 112, 116),
    "car_green": (70, 90, 70), "glass_dark": (20, 24, 28), "tire": (22, 22, 22), "rust": (110, 58, 34),
    # military (soldier skin palette)
    "mil_tan": (214, 190, 125), "mil_khaki": (190, 165, 105), "mil_coyote": (120, 85, 55),
    "mil_coyote_d": (95, 70, 48), "mil_black": (30, 30, 32), "track": (40, 38, 36),
    "sandbag": (190, 170, 124), "sandbag_d": (170, 150, 108), "hesco": (184, 164, 118),
    "jersey": (178, 176, 168), "steel_dark": (36, 36, 38),
    # misc props
    "trunk": (78, 58, 40), "tree": (64, 90, 48), "tree_d": (48, 70, 38), "metal": (130, 132, 136), "lamp": (60, 62, 64),
    "container_red": (140, 60, 44), "container_blue": (50, 80, 110), "container_green": (70, 100, 76),
    "container_tan": (184, 160, 110), "crane": (196, 150, 50),
    # scale reference (classic Roblox default avatar colours)
    "rbx_yellow": (245, 205, 48), "rbx_blue": (13, 105, 172), "rbx_green": (164, 189, 71),
    # player island colours
    "p1": (196, 40, 28), "p2": (13, 105, 172), "p3": (40, 127, 71), "p4": (245, 205, 48),
    "p5": (218, 133, 65), "p6": (107, 50, 124), "p7": (18, 238, 212), "p8": (242, 243, 243),
}
PAL = {name: i for i, name in enumerate(PALETTE)}
assert len(PAL) <= 256


def pal_uv(idx):
    return ((idx % 16) + 0.5) / 16.0, ((idx // 16) + 0.5) / 16.0


def make_palette_image():
    size, cell = 64, 4
    img = bpy.data.images.new("Palette", size, size, alpha=False)
    px = np.ones((size, size, 4), dtype=np.float32)
    for name, idx in PAL.items():
        r, g, b = PALETTE[name]
        cx, cy = idx % 16, idx // 16
        px[cy * cell:(cy + 1) * cell, cx * cell:(cx + 1) * cell, :3] = (r / 255.0, g / 255.0, b / 255.0)
    img.pixels.foreach_set(px.ravel())
    path = os.path.join(OUT, "exports", "palette.png")
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def principled(mat):
    return mat.node_tree.nodes.get("Principled BSDF")


def mat_kit(img):
    m = bpy.data.materials.new("Kit")
    nt = m.node_tree
    bsdf = principled(m)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9
    return m


def mat_flat(name, rgb, rough=0.8, emit=None, alpha=None):
    m = bpy.data.materials.new(name)
    bsdf = principled(m)
    c = (rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, 1)
    bsdf.inputs["Base Color"].default_value = c
    bsdf.inputs["Roughness"].default_value = rough
    if emit:
        bsdf.inputs["Emission Color"].default_value = c
        bsdf.inputs["Emission Strength"].default_value = emit
    if alpha is not None:
        bsdf.inputs["Alpha"].default_value = alpha
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    m.diffuse_color = c
    return m


PAL_IMG = make_palette_image()
M_KIT = mat_kit(PAL_IMG)
M_FIRE = mat_flat("Fire", (255, 120, 20), emit=6.0)
M_FIRE2 = mat_flat("FireCore", (255, 210, 80), emit=9.0)
M_SMOKE_D = mat_flat("SmokeDark", (58, 56, 53), rough=1.0, alpha=0.82)
M_SMOKE_L = mat_flat("SmokeLight", (150, 147, 141), rough=1.0, alpha=0.55)
M_WATER = mat_flat("Water", (34, 62, 70), rough=0.12)
M_NAV = mat_flat("NavBlocker", (255, 40, 40), alpha=0.35)


# ---------------------------------------------------------------------------
# Mesh builder: flat-shaded polys, colour = palette cell UV
# ---------------------------------------------------------------------------
BOX_QUADS = {"bottom": (0, 3, 2, 1), "top": (4, 5, 6, 7), "s": (0, 1, 5, 4),
             "e": (1, 2, 6, 5), "n": (2, 3, 7, 6), "w": (3, 0, 4, 7)}
SIDES = {"s": ((0, -1, 0), (1, 0, 0)), "n": ((0, 1, 0), (-1, 0, 0)),
         "e": ((1, 0, 0), (0, 1, 0)), "w": ((-1, 0, 0), (0, -1, 0))}


class MB:
    def __init__(self):
        self.v, self.f, self.c, self.m = [], [], [], []

    def poly(self, pts, color, mat=0):
        i = len(self.v)
        self.v.extend(tuple(p) for p in pts)
        self.f.append(tuple(range(i, i + len(pts))))
        self.c.append(PAL[color])
        self.m.append(mat)

    def box(self, c, size, color, rot=None, skip=("bottom",), mat=0):
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        corners = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                   (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
        cv = Vector(c)
        if rot is not None:
            R = rot.to_matrix() if isinstance(rot, Euler) else rot
            pts = [R @ Vector(p) + cv for p in corners]
        else:
            pts = [Vector(p) + cv for p in corners]
        for name, q in BOX_QUADS.items():
            if name in skip:
                continue
            col = color.get(name, color.get("*")) if isinstance(color, dict) else color
            self.poly([pts[k] for k in q], col, mat)

    def rect(self, c, u, v, hw, hh, color, mat=0):
        c, u, v = Vector(c), Vector(u), Vector(v)
        self.poly([c - u * hw - v * hh, c + u * hw - v * hh, c + u * hw + v * hh, c - u * hw + v * hh], color, mat)

    def tri(self, a, b, cc, color, mat=0):
        self.poly([a, b, cc], color, mat)

    def cone(self, base, radius, height, sides, color, mat=0, tilt=None):
        b = Vector(base)
        tip = Vector((0, 0, height))
        if tilt:
            tip = tilt.to_matrix() @ tip
        ring = [b + Vector((math.cos(2 * math.pi * i / sides) * radius, math.sin(2 * math.pi * i / sides) * radius, 0))
                for i in range(sides)]
        for i in range(sides):
            self.tri(ring[i], ring[(i + 1) % sides], b + tip, color, mat)

    def ico(self, center, radius, color, mat=0, rot=None):
        t = (1 + 5 ** 0.5) / 2
        vs = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
              (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
        fs = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
              (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5),
              (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
        R = rot.to_matrix() if rot else Matrix.Identity(3)
        c = Vector(center)
        sc = radius / math.sqrt(1 + t * t)
        P = [R @ (Vector(v) * sc) + c for v in vs]
        for a, b, d in fs:
            self.tri(P[a], P[b], P[d], color, mat)

    def build(self, name, mats=(None,)):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        uv = me.uv_layers.new(name="UVMap")
        uvs = []
        for face, ci in zip(self.f, self.c):
            u, v = pal_uv(ci)
            uvs.extend((u, v) * len(face))
        uv.data.foreach_set("uv", uvs)
        me.polygons.foreach_set("material_index", self.m)
        for m in mats:
            me.materials.append(m or M_KIT)
        me.update()
        return me

    @property
    def tris(self):
        return sum(len(f) - 2 for f in self.f)


# ---------------------------------------------------------------------------
# Collections / instancing
# ---------------------------------------------------------------------------
def collection(name, parent=None, hide=False):
    col = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(col)
    if hide:
        col.hide_render = True
        col.hide_viewport = True
    return col


ROOT_EMPTIES = {}


def group_empty(col):
    """GPU-instanced glTF export needs instances to share an Empty parent."""
    if col.name not in ROOT_EMPTIES:
        e = bpy.data.objects.new(col.name + "_Root", None)
        col.objects.link(e)
        ROOT_EMPTIES[col.name] = e
    return ROOT_EMPTIES[col.name]


LAYOUT = {"units": "studs", "up": "Blender Z (Roblox Y)", "instances": [], "fx": {"fire": [], "smoke": []}}
BLOCKERS = []  # navigation shapes


def place(mesh, col, x, y, z=0.0, rz=0.0, rx=0.0, ry=0.0, scale=1.0, record=True, name=None):
    ob = bpy.data.objects.new(name or mesh.name, mesh)
    ob.location = (x, y, z)
    ob.rotation_euler = (rx, ry, rz)
    if scale != 1.0:
        ob.scale = (scale, scale, scale)
    col.objects.link(ob)
    ob.parent = group_empty(col)
    if record:
        LAYOUT["instances"].append({"kit": mesh.name, "group": col.name,
                                    "pos": [round(x, 3), round(y, 3), round(z, 3)],
                                    "rot": [round(math.degrees(rx), 2), round(math.degrees(ry), 2),
                                            round(math.degrees(rz), 2)], "scale": scale})
    return ob


def block_rect(kind, x, y, w, d, rz=0.0, inflate=0.4, cost=255, h=1.5):
    BLOCKERS.append({"shape": "rect", "kind": kind, "x": x, "y": y, "w": w + 2 * inflate, "d": d + 2 * inflate,
                     "rz": rz, "cost": cost, "h": h})


def block_circle(kind, x, y, r, cost=255, h=1.0):
    BLOCKERS.append({"shape": "circle", "kind": kind, "x": x, "y": y, "r": r, "cost": cost, "h": h})


# ---------------------------------------------------------------------------
# Building generator: buildings are grids of cells (column x depth x floor).
# Damage removes cells; exposed faces become raw interior/slab, rubble spills.
# ---------------------------------------------------------------------------
KINDS = {
    # cw/cd = cell width/depth, fh = floor height (studs). Troops are 1 stud tall.
    "plattenbau": dict(W=(6, 9), D=(2, 3), F=(6, 9), cw=1.6, cd=1.7, fh=1.0,
                       walls=["concrete_l", "concrete_p", "plaster_cream", "plaster_blue", "plaster_yellow"],
                       roof="roof_flat", win="window", balcony=True),
    "tower": dict(W=(4, 5), D=(4, 5), F=(11, 15), cw=1.6, cd=1.6, fh=1.0,
                  walls=["concrete_d", "concrete_p", "office_grey"], roof="roof_flat", win="window"),
    "townhouse": dict(W=(2, 3), D=(2, 3), F=(3, 4), cw=1.6, cd=1.8, fh=1.0,
                      walls=["plaster_cream", "plaster_yellow", "plaster_blue", "plaster_salmon"],
                      roof="roof_tile", win="window", pitched=True),
    "office": dict(W=(5, 6), D=(4, 5), F=(8, 12), cw=1.7, cd=1.7, fh=1.0,
                   walls=["office_grey", "concrete_d"], roof="roof_flat", win="glass"),
    "shop": dict(W=(3, 4), D=(3, 3), F=(2, 3), cw=1.6, cd=1.6, fh=1.0,
                 walls=["plaster_cream", "concrete_l", "brick"], roof="roof_flat", win="window", shop=True),
    "brick": dict(W=(4, 6), D=(2, 3), F=(4, 6), cw=1.6, cd=1.7, fh=1.0,
                  walls=["brick", "brick_dark"], roof="roof_tile", win="window", trim="trim_white", pitched=True),
    "warehouse": dict(W=(6, 8), D=(4, 5), F=(2, 2), cw=2.0, cd=2.0, fh=1.3,
                      walls=["metal_green", "metal_grey"], roof="roof_metal", win="band"),
    "garage": dict(W=(2, 4), D=(1, 1), F=(1, 1), cw=1.6, cd=2.0, fh=0.8,
                   walls=["concrete_p", "brick_dark", "metal_grey"], roof="roof_flat", win="garage"),
    "church": dict(W=(3, 3), D=(7, 7), F=(4, 4), cw=2.0, cd=1.8, fh=1.2,
                   walls=["stone"], roof="roof_tile", win="window", pitched=True),
    "belltower": dict(W=(2, 2), D=(2, 2), F=(10, 10), cw=1.5, cd=1.5, fh=1.1,
                      walls=["stone"], roof="roof_tile", win="window", spire=True),
}


def make_building(kind, damage, seed):
    K = KINDS[kind]
    r = random.Random(seed)
    W, D, F = r.randint(*K["W"]), r.randint(*K["D"]), r.randint(*K["F"])
    cw, cd, fh = K["cw"], K["cd"], K["fh"]
    wall = r.choice(K["walls"])
    g = np.ones((W, D, F), dtype=bool)
    ox, oy = -W * cw / 2, -D * cd / 2

    ext = [(x, y, z) for x in range(W) for y in range(D) for z in range(1, F)
           if x in (0, W - 1) or y in (0, D - 1)]
    for _ in range({0: r.randint(0, 2), 1: r.randint(2, 5), 2: r.randint(2, 4), 3: r.randint(1, 3)}[damage]):
        if not ext:
            break
        x, y, z = r.choice(ext)
        g[x, y, z] = False
        if r.random() < 0.4 and z + 1 < F:
            g[x, y, z + 1] = False
    if damage == 1:
        x0 = r.randint(0, W - 1)
        x1 = min(W, x0 + r.randint(1, max(1, W // 2)))
        g[x0:x1, :, F - 1] = False
        if F > 3 and r.random() < 0.5:
            g[x0:x0 + 1, :, F - 2] = False
    elif damage == 2:
        left = r.random() < 0.5
        rad = r.uniform(W * 0.5, W * 0.95)
        for x in range(W):
            dx = x if left else W - 1 - x
            if dx < rad:
                keep = int(F * dx / rad) + (1 if r.random() < 0.3 else 0)
                for y in range(D):
                    g[x, y, max(0, keep - (1 if r.random() < 0.3 else 0)):] = False
    elif damage == 3:
        for x in range(W):
            for y in range(D):
                h = r.randint(0, max(1, F - 1)) if r.random() < 0.85 else F
                if 0 < x < W - 1 and 0 < y < D - 1:
                    h = min(h, r.randint(0, 1))
                g[x, y, h:] = False
    for z in range(1, F):  # gravity: nothing floats
        g[:, :, z] &= g[:, :, z - 1]

    pitched = K.get("pitched") and g[:, :, F - 1].all()
    mb = MB()
    fire_pts = []
    lost = int(W * D * F - g.sum())
    # faces are collected first, then merged into long runs (greedy) to save triangles
    runs = {}

    def add_face(name, x, y, z, col):
        if name in ("e", "w"):
            key, idx = (name, x, z, col), y
        elif name in ("s", "n"):
            key, idx = (name, y, z, col), x
        else:
            key, idx = (name, y, z, col), x
        runs.setdefault(key, []).append(idx)

    for x, y, z in np.argwhere(g):
        x0, y0, z0 = ox + x * cw, oy + y * cd, z * fh
        x1, y1, z1 = x0 + cw, y0 + cd, z0 + fh
        for name, (dx, dy, dz) in (("w", (-1, 0, 0)), ("e", (1, 0, 0)), ("s", (0, -1, 0)), ("n", (0, 1, 0)),
                                   ("top", (0, 0, 1)), ("bottom", (0, 0, -1))):
            nx, ny, nz = x + dx, y + dy, z + dz
            inb = 0 <= nx < W and 0 <= ny < D and 0 <= nz < F
            if inb and g[nx, ny, nz]:
                continue
            if name == "bottom" and z == 0:
                continue
            exterior = not inb
            if name == "top":
                if exterior and pitched:
                    continue
                col = K["roof"] if exterior else "slab"
                if not exterior:
                    if r.random() < 0.3:
                        for _ in range(r.randint(1, 3)):
                            px, py = r.uniform(x0 + 0.1, x1 - 0.1), r.uniform(y0 + 0.1, y1 - 0.1)
                            L = r.uniform(0.3, 0.6)
                            mb.box((px, py, z1 + L / 2 - 0.02), (0.035, 0.035, L), "rebar",
                                   rot=Euler((r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), 0)))
                    if damage >= 2 and r.random() < 0.15:
                        fire_pts.append(((x0 + x1) / 2, (y0 + y1) / 2, z1))
            elif name == "bottom":
                col = "interior"
            else:
                col = wall if exterior else "interior"
            add_face(name, x, y, z, col)

            # facade details
            if exterior and name in SIDES:
                nrm, u = (Vector(t) for t in SIDES[name])
                v = Vector((0, 0, 1))
                if name in ("s", "n"):
                    fc = Vector(((x0 + x1) / 2, y0 if name == "s" else y1, (z0 + z1) / 2))
                    hw_cell = cw / 2
                else:
                    fc = Vector((x0 if name == "w" else x1, (y0 + y1) / 2, (z0 + z1) / 2))
                    hw_cell = cd / 2
                off = nrm * 0.012
                if K["win"] == "garage":
                    if name == "s":
                        mb.rect(fc + off - v * fh * 0.12, u, v, hw_cell * 0.8, fh * 0.36,
                                "burnt" if damage >= 2 else "metal_grey")
                    continue
                if K["win"] == "band":
                    if z == F - 1:
                        mb.rect(fc + off + v * fh * 0.22, u, v, hw_cell * 0.8, fh * 0.12, "window")
                    continue
                if z == 0 and name == "s" and K.get("shop"):
                    mb.rect(fc + off - v * fh * 0.08, u, v, hw_cell * 0.85, fh * 0.3, "shop_glass")
                    if damage < 2 or r.random() < 0.4:
                        aw = r.choice(["awning_red", "awning_green", "awning_blue"])
                        mb.box(fc + nrm * 0.18 + v * fh * 0.32, (abs(u.x) * cw * 0.9 + abs(u.y) * cd * 0.9 + 0.02,
                                                                 0.02 + 0.36 * abs(u.x), 0.05) if name in ("s", "n")
                               else (0.36, cd * 0.9, 0.05), aw)
                    continue
                if z == 0 and name == "s" and x == W // 2:
                    mb.rect(fc + off - v * fh * 0.17, u, v, hw_cell * 0.32, fh * 0.33, "door")
                    continue
                burnt = damage >= 1 and r.random() < 0.12 * damage
                if K["win"] == "glass":
                    mb.rect(fc + off, u, v, hw_cell * 0.88, fh * 0.32, "burnt" if burnt else "glass")
                else:
                    mb.rect(fc + off, u, v, hw_cell * 0.45, fh * 0.27,
                            "fire_window" if (damage >= 2 and r.random() < 0.04) else ("burnt" if burnt else K["win"]))
                if burnt:
                    mb.rect(fc + nrm * 0.008 + v * fh * 0.3, u, v, hw_cell * 0.6, fh * 0.22, "scorch")
                if K.get("balcony") and name == "s" and z >= 1 and x % 2 == 0:
                    mb.box(fc + nrm * 0.16 - v * fh * 0.47, (cw * 0.8, 0.32, 0.05), "concrete_d")
                    mb.box(fc + nrm * 0.31 - v * fh * 0.35, (cw * 0.8, 0.03, 0.22), "concrete_d")

        # parapets on intact roof edges
        if z == F - 1 and not pitched and K["roof"] != "roof_tile":
            for name, cond in (("s", y == 0), ("n", y == D - 1), ("w", x == 0), ("e", x == W - 1)):
                if not cond:
                    continue
                if name in ("s", "n"):
                    yy = y0 + 0.04 if name == "s" else y1 - 0.04
                    mb.box(((x0 + x1) / 2, yy, z1 + 0.06), (cw, 0.08, 0.12), wall)
                else:
                    xx = x0 + 0.04 if name == "w" else x1 - 0.04
                    mb.box((xx, (y0 + y1) / 2, z1 + 0.06), (0.08, cd, 0.12), wall)

    # emit merged face runs
    for (name, fixed, z, col), idxs in runs.items():
        idxs.sort()
        start = prev = idxs[0]
        for i in idxs[1:] + [None]:
            if i is not None and i == prev + 1:
                prev = i
                continue
            z0, z1 = z * fh, (z + 1) * fh
            if name in ("e", "w"):
                x0 = ox + fixed * cw
                xa, xb = x0, x0 + cw
                ya, yb = oy + start * cd, oy + (prev + 1) * cd
            else:
                y0 = oy + fixed * cd
                ya, yb = y0, y0 + cd
                xa, xb = ox + start * cw, ox + (prev + 1) * cw
            P = [Vector(p) for p in ((xa, ya, z0), (xb, ya, z0), (xb, yb, z0), (xa, yb, z0),
                                     (xa, ya, z1), (xb, ya, z1), (xb, yb, z1), (xa, yb, z1))]
            mb.poly([P[k] for k in BOX_QUADS[name]], col)
            if i is not None:
                start = prev = i

    top_z = F * fh
    # roof clutter
    if not pitched and K["roof"] != "roof_tile":
        tops = [(x, y) for x in range(W) for y in range(D) if g[x, y, F - 1]]
        for _ in range(min(len(tops), r.randint(0, 3))):
            x, y = r.choice(tops)
            s = r.uniform(0.25, 0.5)
            mb.box((ox + (x + 0.5) * cw, oy + (y + 0.5) * cd, top_z + s / 2), (s, s * 1.2, s * 0.7), "metal")
    if pitched:
        rh = 1.0 if kind != "church" else 1.6
        ov = 0.1
        xa, xb, ya, yb = ox - ov, -ox + ov, oy - ov, -oy + ov
        along_x = W * cw >= D * cd
        if along_x:
            ridge = [Vector((xa, 0, top_z + rh)), Vector((xb, 0, top_z + rh))]
            mb.poly([Vector((xa, ya, top_z)), Vector((xb, ya, top_z)), ridge[1], ridge[0]], K["roof"])
            mb.poly([Vector((xb, yb, top_z)), Vector((xa, yb, top_z)), ridge[0], ridge[1]], K["roof"])
            mb.tri(Vector((xa, yb, top_z)), Vector((xa, ya, top_z)), ridge[0], wall)
            mb.tri(Vector((xb, ya, top_z)), Vector((xb, yb, top_z)), ridge[1], wall)
        else:
            ridge = [Vector((0, ya, top_z + rh)), Vector((0, yb, top_z + rh))]
            mb.poly([Vector((xb, ya, top_z)), Vector((xb, yb, top_z)), ridge[1], ridge[0]], K["roof"])
            mb.poly([Vector((xa, yb, top_z)), Vector((xa, ya, top_z)), ridge[0], ridge[1]], K["roof"])
            mb.tri(Vector((xa, ya, top_z)), Vector((xb, ya, top_z)), ridge[0], wall)
            mb.tri(Vector((xb, yb, top_z)), Vector((xa, yb, top_z)), ridge[1], wall)
        top_z += rh
    if K.get("spire") and g[:, :, F - 1].all():
        mb.cone((0, 0, top_z), W * cw * 0.62, 2.0, 4, "roof_tile")
        top_z += 2.0

    # rubble spill
    spill = 0.0
    if damage >= 1 or lost > 0:
        cols = [(x, y) for x in range(W) for y in range(D) if not g[x, y, F - 1]]
        n = min(40, int(lost * 0.35) + (8 if damage >= 2 else 3))
        sc = cw / 1.2
        if cols:
            spill = 1.4 if damage >= 2 else 0.7
            for _ in range(n):
                x, y = r.choice(cols)
                px = ox + (x + r.random()) * cw
                py = oy + (y + r.random()) * cd
                if x == 0:
                    px -= r.random() * spill
                if x == W - 1:
                    px += r.random() * spill
                if y == 0:
                    py -= r.random() * spill
                if y == D - 1:
                    py += r.random() * spill
                sx, sy, sz = r.uniform(0.25, 0.75) * sc, r.uniform(0.25, 0.75) * sc, r.uniform(0.12, 0.4) * sc
                mb.box((px, py, sz * 0.3), (sx, sy, sz),
                       r.choice([wall, "rubble", "rubble", "rubble_dark", "interior"]),
                       rot=Euler((r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), r.uniform(0, math.pi))))
            if damage == 3:
                for _ in range(r.randint(2, 4)):
                    x, y = r.choice(cols)
                    s = r.uniform(0.6, 1.1) * sc * 1.4
                    mb.box((ox + (x + 0.5) * cw, oy + (y + 0.5) * cd, s * 0.25), (s, s * 0.8, s * 0.5),
                           r.choice(["rubble", wall, "rubble_dark"]),
                           rot=Euler((r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4), r.uniform(0, math.pi))))

    name = f"BLD_{kind}_d{damage}_{seed % 1000:03d}"
    me = mb.build(name)
    info = dict(kind=kind, damage=damage, w=W * cw, d=D * cd, h=top_z, spill=spill, fire=fire_pts, tris=mb.tris)
    return me, info


# ---------------------------------------------------------------------------
# Vehicles, barricades, props
# ---------------------------------------------------------------------------
def make_car(seed):
    r = random.Random(seed)
    mb = MB()
    burnt = r.random() < 0.55
    body = "burnt" if burnt else r.choice(["car_red", "car_blue", "car_white", "car_grey", "car_green"])
    W, L = 1.0, 2.3
    mb.box((0, 0, 0.32), (W, L, 0.36), {"*": body, "top": body if not burnt else "rust"})
    gl = "burnt" if burnt else "glass_dark"
    mb.box((0, 0.08, 0.64), (W * 0.86, L * 0.5, 0.3), {"*": gl, "top": body})
    for sx in (-1, 1):
        for sy in (-1, 1):
            if burnt and r.random() < 0.3:
                continue
            mb.box((sx * (W / 2 - 0.04), sy * L * 0.32, 0.18), (0.14, 0.4, 0.36), "tire")
    if r.random() < 0.5:
        mb.box((r.uniform(-0.2, 0.2), -L / 2 + 0.1, 0.45), (0.8, 0.35, 0.2), "rust",
               rot=Euler((0.4, 0, r.uniform(-0.3, 0.3))))
    return mb.build(f"VEH_car_{seed % 1000:03d}"), dict(w=W, d=L, h=0.8)


def make_bus(seed):
    r = random.Random(seed)
    mb = MB()
    W, L, H = 1.3, 6.0, 1.4
    mb.box((0, 0, 0.2 + H / 2), (W, L, H), {"*": "burnt", "top": "rust", "e": "burnt", "w": "burnt"})
    for sx, side in ((-1, "w"), (1, "e")):
        nrm, u = (Vector(t) for t in SIDES[side])
        for i in range(6):
            y = -L / 2 + 0.6 + i * 0.95
            mb.rect(Vector((sx * (W / 2 + 0.01), y, 0.2 + H * 0.68)), u, Vector((0, 0, 1)), 0.38, 0.22,
                    "glass_dark" if r.random() < 0.5 else "rust")
    for sy in (-L * 0.33, L * 0.33):
        for sx in (-1, 1):
            mb.box((sx * (W / 2 - 0.05), sy, 0.2), (0.16, 0.5, 0.4), "tire")
    return mb.build(f"VEH_bus_{seed % 1000:03d}"), dict(w=W, d=L, h=H + 0.2)


def make_tank(seed):
    r = random.Random(seed)
    mb = MB()
    burnt = r.random() < 0.6
    hull = "mil_tan"
    mb.box((0, 0, 0.5), (1.9, 3.6, 0.5), {"*": hull, "top": "burnt" if burnt else "mil_khaki"})
    for sx in (-1, 1):
        mb.box((sx * 0.85, 0, 0.27), (0.42, 3.8, 0.5), "track")
    blown = burnt and r.random() < 0.5
    if blown:
        tx, ty, rot = r.choice([-1, 1]) * 2.0, r.uniform(-1, 1), Euler((r.uniform(-0.5, 0.5), r.uniform(-0.6, 0.6), r.uniform(0, 6)))
        mb.box((tx, ty, 0.25), (1.3, 1.5, 0.45), {"*": "mil_tan", "top": "burnt"}, rot=rot)
        mb.box((tx + 0.4, ty - 1.0, 0.1), (0.12, 1.8, 0.12), "mil_coyote_d", rot=Euler((0, 0, rot.z)))
        h = 0.8
    else:
        tz = 0.97
        mb.box((0, 0.15, tz), (1.3, 1.5, 0.45), {"*": "mil_tan", "top": "burnt" if burnt else "mil_tan"})
        droop = r.uniform(-0.25, 0.0) if burnt else 0.0
        mb.box((0, -1.55, tz + 0.02), (0.12, 2.0, 0.12), "mil_coyote_d", rot=Euler((droop, 0, 0)))
        mb.box((0.35, 0.4, tz + 0.3), (0.3, 0.3, 0.15), "mil_coyote")
        h = 1.25
    return mb.build(f"VEH_tank_{seed % 1000:03d}"), dict(w=2.0, d=3.8, h=h)


def make_apc(seed):
    r = random.Random(seed)
    mb = MB()
    burnt = r.random() < 0.5
    mb.box((0, 0, 0.65), (1.6, 3.2, 0.8), {"*": "mil_tan", "top": "burnt" if burnt else "mil_khaki"})
    mb.box((0, -1.45, 0.55), (1.5, 0.5, 0.5), "mil_tan", rot=Euler((0.6, 0, 0)))
    for sy in (-1.1, -0.35, 0.4, 1.15):
        for sx in (-1, 1):
            mb.box((sx * 0.78, sy, 0.25), (0.18, 0.5, 0.5), "tire")
    mb.box((0, 0.2, 1.15), (0.6, 0.7, 0.25), "mil_coyote")
    mb.box((0, -0.55, 1.18), (0.08, 1.0, 0.08), "mil_black")
    return mb.build(f"VEH_apc_{seed % 1000:03d}"), dict(w=1.8, d=3.4, h=1.3)


def make_truck(seed):
    r = random.Random(seed)
    mb = MB()
    burnt = r.random() < 0.4
    mb.box((0, -1.3, 0.75), (1.2, 1.0, 0.9), {"*": "burnt" if burnt else "mil_tan", "s": "glass_dark"})
    mb.box((0, 0.5, 0.55), (1.2, 2.4, 0.3), "mil_coyote_d")
    if not burnt:
        mb.box((0, 0.5, 1.0), (1.15, 2.3, 0.6), "mil_coyote")
    for sy in (-1.3, 0.1, 1.1):
        for sx in (-1, 1):
            mb.box((sx * 0.58, sy, 0.22), (0.18, 0.44, 0.44), "tire")
    return mb.build(f"VEH_truck_{seed % 1000:03d}"), dict(w=1.3, d=3.4, h=1.3)


def make_sandbags(length=3.0, rows=3, name="BAR_sandbags"):
    mb = MB()
    bag_l, bag_w, bag_h = 0.48, 0.26, 0.17
    for row in range(rows):
        n = int(length / bag_l)
        off = (bag_l / 2) * (row % 2)
        for i in range(n - (row % 2)):
            x = -length / 2 + bag_l / 2 + i * bag_l + off
            mb.box((x, 0, bag_h / 2 + row * bag_h), (bag_l * 0.96, bag_w, bag_h), "sandbag" if (i + row) % 3 else "sandbag_d")
    return mb.build(name), dict(w=length, d=bag_w, h=rows * bag_h)


def make_jersey():
    mb = MB()
    mb.box((0, 0, 0.08), (1.8, 0.36, 0.16), "jersey")
    mb.box((0, 0, 0.32), (1.8, 0.18, 0.32), "jersey")
    return mb.build("BAR_jersey"), dict(w=1.8, d=0.36, h=0.48)


def make_hedgehog():
    mb = MB()
    for rot in (Euler((0, math.radians(45), 0)), Euler((0, math.radians(-45), math.radians(60))),
                Euler((math.radians(45), 0, math.radians(-30)))):
        mb.box((0, 0, 0.38), (1.0, 0.07, 0.07), "steel_dark", rot=rot, skip=())
    return mb.build("BAR_hedgehog"), dict(w=0.8, d=0.8, h=0.75)


def make_hesco():
    mb = MB()
    for i in range(3):
        mb.box((-0.95 + i * 0.95, 0, 0.42), (0.9, 0.9, 0.84), {"*": "hesco", "top": "sand"})
    return mb.build("BAR_hesco"), dict(w=2.8, d=0.9, h=0.84)


def make_tent():
    mb = MB()
    mb.box((0, 0, 0.3), (2.2, 3.0, 0.6), "mil_coyote")
    mb.poly([Vector((-1.1, -1.5, 0.6)), Vector((1.1, -1.5, 0.6)), Vector((1.1, 1.5, 0.6)), Vector((-1.1, 1.5, 0.6))], "mil_coyote_d")
    mb.poly([Vector((-1.15, -1.55, 0.6)), Vector((0, -1.55, 1.05)), Vector((0, 1.55, 1.05)), Vector((-1.15, 1.55, 0.6))], "mil_khaki")
    mb.poly([Vector((1.15, 1.55, 0.6)), Vector((0, 1.55, 1.05)), Vector((0, -1.55, 1.05)), Vector((1.15, -1.55, 0.6))], "mil_khaki")
    mb.tri(Vector((-1.1, -1.5, 0.6)), Vector((1.1, -1.5, 0.6)), Vector((0, -1.5, 1.05)), "mil_coyote")
    mb.tri(Vector((1.1, 1.5, 0.6)), Vector((-1.1, 1.5, 0.6)), Vector((0, 1.5, 1.05)), "mil_coyote")
    return mb.build("MIL_tent"), dict(w=2.2, d=3.0, h=1.05)


def make_crates():
    mb = MB()
    for (x, y, z, s) in ((0, 0, 0.2, 0.4), (0.45, 0.05, 0.2, 0.4), (0.2, 0.0, 0.6, 0.4), (-0.1, 0.5, 0.15, 0.3)):
        mb.box((x, y, z), (s, s * 0.7, s), "mil_coyote" if s > 0.35 else "mil_khaki")
    for (x, y) in ((0.9, 0.3), (1.2, 0.0), (1.0, -0.3)):
        mb.box((x, y, 0.22), (0.28, 0.28, 0.44), "metal_green")
    return mb.build("MIL_supplies"), dict(w=1.6, d=1.0, h=0.8)


def make_rubble_mound(seed, R):
    r = random.Random(seed)
    mb = MB()
    for _ in range(int(25 + R * 10)):
        a = r.uniform(0, 2 * math.pi)
        d = R * math.sqrt(r.random())
        hgt = (1 - d / R) * R * 0.35
        s = r.uniform(0.3, 0.9)
        mb.box((math.cos(a) * d, math.sin(a) * d, hgt * 0.7), (s, s * r.uniform(0.6, 1.2), s * 0.5),
               r.choice(["rubble", "rubble", "rubble_dark", "concrete_l", "brick", "interior"]),
               rot=Euler((r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4), r.uniform(0, math.pi))))
    for _ in range(int(R * 2)):
        a = r.uniform(0, 2 * math.pi)
        d = R * 0.6 * math.sqrt(r.random())
        mb.box((math.cos(a) * d, math.sin(a) * d, 0.3), (0.035, 0.035, 0.6), "rebar",
               rot=Euler((r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), 0)))
    return mb.build(f"DEB_mound_{seed % 1000:03d}"), dict(r=R, h=R * 0.4)


def make_crater(seed, R):
    r = random.Random(seed)
    mb = MB()
    n = 12
    ring = [Vector((math.cos(2 * math.pi * i / n) * R * r.uniform(0.85, 1.05),
                    math.sin(2 * math.pi * i / n) * R * r.uniform(0.85, 1.05), 0.03)) for i in range(n)]
    mb.poly(ring, "crater_mid")
    inner = [Vector((p.x * 0.55, p.y * 0.55, 0.035)) for p in ring]
    mb.poly(inner, "crater_dark")
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        s = R * r.uniform(0.35, 0.55)
        mb.box((math.cos(a) * R * 1.05, math.sin(a) * R * 1.05, 0.06), (s, R * 0.28, 0.16 + R * 0.03),
               r.choice(["crater_rim", "crater_rim", "asphalt", "rubble_dark"]),
               rot=Euler((0, 0, a + math.pi / 2)))
    return mb.build(f"DEB_crater_{seed % 1000:03d}"), dict(r=R)


def make_lamp(bent):
    mb = MB()
    rot = Euler((math.radians(35), 0, 0)) if bent else None
    top = Vector((0, 0, 2.0))
    if rot:
        top = rot.to_matrix() @ top
    mb.box(top / 2, (0.07, 0.07, 2.0), "lamp", rot=rot)
    arm_c = top + Vector((0, -0.25, 0))
    mb.box(arm_c, (0.05, 0.55, 0.05), "lamp", skip=())
    mb.box(arm_c + Vector((0, -0.25, -0.05)), (0.16, 0.24, 0.07), "metal", skip=())
    return mb.build("PROP_lamp_bent" if bent else "PROP_lamp"), dict(w=0.2, d=0.2, h=2.0)


def make_tree(seed, burnt):
    r = random.Random(seed)
    mb = MB()
    th = r.uniform(0.8, 1.2)
    mb.box((0, 0, th / 2), (0.18, 0.18, th), "burnt" if burnt else "trunk")
    if burnt:
        for _ in range(3):
            mb.box((0, 0, th * 0.8), (0.05, 0.05, 0.6), "burnt",
                   rot=Euler((r.uniform(-0.8, 0.8), r.uniform(-0.8, 0.8), 0)), skip=())
    else:
        s = r.uniform(0.9, 1.3)
        mb.box((0, 0, th + s * 0.35), (s, s, s * 0.7), "tree", rot=Euler((0, 0, r.uniform(0, 1))))
        mb.box((0, 0, th + s * 0.85), (s * 0.7, s * 0.7, s * 0.5), "tree_d", rot=Euler((0, 0, r.uniform(0, 1))))
    return mb.build(f"PROP_tree_{'burnt' if burnt else 'green'}_{seed % 100:02d}"), dict(r=0.3, h=th + 1.2)


def make_container(color):
    mb = MB()
    mb.box((0, 0, 0.7), (1.3, 3.4, 1.4), {"*": color, "top": color})
    nrm, u = (Vector(t) for t in SIDES["e"])
    for i in range(7):
        mb.rect(Vector((0.66, -1.5 + i * 0.5, 0.7)), u, Vector((0, 0, 1)), 0.04, 0.64, "rust")
    return mb.build(f"HAR_container_{color.split('_')[1]}"), dict(w=1.3, d=3.4, h=1.4)


def make_crane():
    mb = MB()
    for sx in (-0.8, 0.8):
        for sy in (-0.8, 0.8):
            mb.box((sx, sy, 2.0), (0.18, 0.18, 4.0), "crane")
    mb.box((0, 0, 4.15), (1.9, 1.9, 0.3), "crane")
    mb.box((0, 0.4, 4.6), (0.8, 0.9, 0.6), {"*": "crane", "s": "glass_dark"})
    mb.box((0, -3.0, 4.45), (0.35, 8.5, 0.3), "crane", skip=())
    mb.box((0, 2.1, 4.4), (0.9, 1.0, 0.5), "concrete_d")
    return mb.build("HAR_crane"), dict(w=1.9, d=1.9, h=5.0)


def make_fire(seed, size):
    r = random.Random(seed)
    mb = MB()
    for _ in range(r.randint(3, 6)):
        a, d = r.uniform(0, 6.28), r.uniform(0, 0.35) * size
        base = (math.cos(a) * d, math.sin(a) * d, 0)
        h = r.uniform(0.5, 1.1) * size
        mb.cone(base, r.uniform(0.18, 0.32) * size, h, 5, "fire_window", mat=0,
                tilt=Euler((r.uniform(-0.2, 0.2), r.uniform(-0.2, 0.2), 0)))
        mb.cone(base, r.uniform(0.08, 0.15) * size, h * 0.7, 4, "fire_window", mat=1)
    return mb.build(f"FX_fire_{seed % 1000:03d}", mats=(M_FIRE, M_FIRE2))


def make_smoke(seed, height):
    """Soft plume of smooth-shaded puffs that drift with the wind and widen with height."""
    import bmesh
    r = random.Random(seed)
    bm = bmesh.new()
    n = int(9 + height * 0.45)
    wind = Vector((1.0, r.uniform(-0.25, 0.25), 0))
    puffs = []
    for i in range(n):
        t = i / (n - 1)
        rad = 0.7 + t * 2.6 + r.uniform(-0.2, 0.5)
        jitter = Vector((r.uniform(-1, 1), r.uniform(-1, 1), 0)) * (0.25 + rad * 0.35)
        c = Vector((0, 0, 0.8 + t * height)) + wind * (max(0.0, t - 0.45) ** 2 * height * 0.9) + jitter
        puffs.append((t, rad, c))
    top = puffs[-1][2]
    for _ in range(4):
        puffs.append((1.0, r.uniform(2.0, 3.2), top + Vector((r.uniform(-3, 3), r.uniform(-3, 3), r.uniform(-1.5, 0.8)))))
    for t, rad, c in puffs:
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad)
        verts = res["verts"]
        sq = Matrix.Diagonal((1.0, 1.0, r.uniform(0.6, 0.8), 1.0))
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ sq, verts=verts)
        mi = 0 if t < 0.4 else 1
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = mi
            f.smooth = True
    me = bpy.data.meshes.new(f"FX_smoke_{seed % 1000:03d}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M_SMOKE_D)
    me.materials.append(M_SMOKE_L)
    return me


# ---------------------------------------------------------------------------
# World constants
# ---------------------------------------------------------------------------
GROUND_Z = 2.0          # island top above sea level (sea at z=0)
NB = 10                 # 10x10 city blocks
PITCH = 48.0
CITY_HALF = NB * PITCH / 2   # 240
LINES = [-CITY_HALF + i * PITCH for i in range(NB + 1)]
ROAD_W = [7.0 if i in (0, NB) else 9.0 if i == NB // 2 else 5.0 for i in range(NB + 1)]
SIDEWALK = 1.4
HARBOR_Y = -268.0
FRONT_X = 40.0          # north-south front line (heaviest destruction)

rng = random.Random(20261128)

# collections
C_TERRAIN = collection("Island_Terrain")
C_WATER = collection("Water")
C_ROADS = collection("Roads_Ground")
C_BLD = collection("Buildings")
C_VEH = collection("Vehicles_Wrecks")
C_BAR = collection("Barricades_Military")
C_DEB = collection("Debris_Craters")
C_VEG = collection("Vegetation_Props")
C_HAR = collection("Harbor")
C_FIRE = collection("FX_Fire")
C_SMOKE = collection("FX_Smoke")
C_SCALE = collection("ScaleReference")
C_PISL = collection("Placeholder_PlayerIslands")
C_NAV = collection("NAV_Blockers_TroopsOnly")
C_LIB = collection("KIT_Library", hide=True)

# ---------------------------------------------------------------------------
# Kit library
# ---------------------------------------------------------------------------
log("building kit library")
BLD = {}
for kind in KINDS:
    BLD[kind] = {d: [] for d in range(4)}
    for d in range(4):
        for s in range(3 if kind not in ("church", "belltower") else 1):
            me, info = make_building(kind, d, rng.randint(0, 10 ** 6))
            BLD[kind][d].append((me, info))
CARS = [make_car(rng.randint(0, 10 ** 6)) for _ in range(6)]
BUSES = [make_bus(rng.randint(0, 10 ** 6)) for _ in range(2)]
TANKS = [make_tank(rng.randint(0, 10 ** 6)) for _ in range(4)]
APCS = [make_apc(rng.randint(0, 10 ** 6)) for _ in range(2)]
TRUCKS = [make_truck(rng.randint(0, 10 ** 6)) for _ in range(2)]
SANDBAG = make_sandbags()
SANDBAG_S = make_sandbags(1.5, 3, "BAR_sandbags_short")
JERSEY = make_jersey()
HEDGEHOG = make_hedgehog()
HESCO = make_hesco()
TENT = make_tent()
CRATES = make_crates()
MOUNDS = [make_rubble_mound(rng.randint(0, 10 ** 6), R) for R in (2.0, 2.8, 3.6, 4.4)]
CRATERS = [make_crater(rng.randint(0, 10 ** 6), R) for R in (1.0, 1.6, 2.4, 3.2)]
LAMP, LAMP_BENT = make_lamp(False), make_lamp(True)
TREES = [make_tree(i, False) for i in range(3)] + [make_tree(10 + i, True) for i in range(3)]
CONTAINERS = [make_container(c) for c in ("container_red", "container_blue", "container_green", "container_tan")]
CRANE = make_crane()

# library row for inspection (hidden collection, not exported)
lib_x = 0.0
for me in [m for m in bpy.data.meshes]:
    place(me, C_LIB, lib_x - 600, 700, 0, record=False)
    lib_x += 12
log(f"kit: {len(bpy.data.meshes)} unique meshes")

# ---------------------------------------------------------------------------
# Island terrain + sea
# ---------------------------------------------------------------------------
def island_outline(cx, cy, rx, ry, n, seed, exp=4.0, noise=8.0, harbor=None):
    r = random.Random(seed)
    phases = [(r.uniform(0, 6.28), k, r.uniform(0.3, 1.0)) for k in (3, 5, 7, 11, 17)]
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        rr = 1.0 / (abs(ca) ** exp + abs(sa) ** exp) ** (1 / exp)
        nz = sum(amp * math.sin(k * a + ph) for ph, k, amp in phases) / 3.0
        x = cx + ca * rr * (rx + nz * noise)
        y = cy + sa * rr * (ry + nz * noise)
        if harbor is not None and y < harbor and abs(x - cx) < rx * 0.62:
            y = harbor
        pts.append((x, y))
    return pts


def build_island_mesh(name, outline, top_z, top_col, cx, cy, wall_pred=None, col=C_TERRAIN):
    mb = MB()
    top = [Vector((x, y, top_z)) for x, y in outline]
    mb.poly(top, top_col)
    rings = [(6.0, top_z - 1.6, "sand"), (16.0, -5.0, "seabed")]
    prev = top
    for off, z, colname in rings:
        cur = []
        for (x, y) in outline:
            d = Vector((x - cx, y - cy, 0))
            if d.length > 0:
                d.normalize()
            wall = wall_pred and wall_pred(x, y)
            o = off * (0.05 if wall else 1.0)
            cur.append(Vector((x + d.x * o, y + d.y * o, z if not wall else (z - 1.0))))
        n = len(outline)
        for i in range(n):
            j = (i + 1) % n
            wall = wall_pred and wall_pred(*outline[i])
            mb.poly([prev[j], prev[i], cur[i], cur[j]], "quay" if wall else colname)
        prev = cur
    me = mb.build(name)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


log("terrain")
MAIN_OUTLINE = island_outline(0, 0, 286, 286, 200, 7, harbor=HARBOR_Y)
build_island_mesh("MainIsland_Ground", MAIN_OUTLINE, GROUND_Z, "grass_dead", 0, 0,
                  wall_pred=lambda x, y: y <= HARBOR_Y + 0.5 and abs(x) < 286 * 0.62)

sea_mb = MB()
sea_mb.poly([Vector((-2600, -2600, 0)), Vector((2600, -2600, 0)), Vector((2600, 2600, 0)), Vector((-2600, 2600, 0))], "seabed")
sea = bpy.data.objects.new("Sea", sea_mb.build("Sea", mats=(M_WATER,)))
C_WATER.objects.link(sea)

# ---------------------------------------------------------------------------
# Roads, sidewalks, block grounds
# ---------------------------------------------------------------------------
log("roads")
road_mb = MB()
RZ = GROUND_Z + 0.02
ROAD_RECTS = []
ext = CITY_HALF + ROAD_W[0] / 2
for i, L in enumerate(LINES):  # north-south roads, full length
    w = ROAD_W[i]
    road_mb.poly([Vector((L - w / 2, -ext, RZ)), Vector((L + w / 2, -ext, RZ)),
                  Vector((L + w / 2, ext, RZ)), Vector((L - w / 2, ext, RZ))], "asphalt")
    ROAD_RECTS.append((L - w / 2, -ext, L + w / 2, ext))
for j, L in enumerate(LINES):  # east-west segments between N-S roads
    w = ROAD_W[j]
    for i in range(NB):
        xa = LINES[i] + ROAD_W[i] / 2
        xb = LINES[i + 1] - ROAD_W[i + 1] / 2
        road_mb.poly([Vector((xa, L - w / 2, RZ)), Vector((xb, L - w / 2, RZ)),
                      Vector((xb, L + w / 2, RZ)), Vector((xa, L + w / 2, RZ))], "asphalt")
        ROAD_RECTS.append((xa, L - w / 2, xb, L + w / 2))

# lane markings on the wide roads + crosswalks
MZ = RZ + 0.008
for i, L in enumerate(LINES):
    if ROAD_W[i] < 7:
        continue
    for horizontal in (False, True):
        for k in range(NB):
            a = LINES[k] + ROAD_W[k] / 2 + 2
            b = LINES[k + 1] - ROAD_W[k + 1] / 2 - 2
            t = a
            while t + 1.2 < b:
                if horizontal:
                    road_mb.poly([Vector((t, L - 0.06, MZ)), Vector((t + 1.2, L - 0.06, MZ)),
                                  Vector((t + 1.2, L + 0.06, MZ)), Vector((t, L + 0.06, MZ))], "line_yellow")
                else:
                    road_mb.poly([Vector((L - 0.06, t, MZ)), Vector((L + 0.06, t, MZ)),
                                  Vector((L + 0.06, t + 1.2, MZ)), Vector((L - 0.06, t + 1.2, MZ))], "line_yellow")
                t += 3.0
for i, X in enumerate(LINES):
    for j, Y in enumerate(LINES):
        if rng.random() < 0.5:
            continue
        hw = ROAD_W[i] / 2
        for k in range(int(ROAD_W[j] / 0.6)):
            yy = Y - ROAD_W[j] / 2 + 0.3 + k * 0.6
            x0 = X + hw + 0.3
            road_mb.poly([Vector((x0, yy - 0.15, MZ)), Vector((x0 + 1.2, yy - 0.15, MZ)),
                          Vector((x0 + 1.2, yy + 0.15, MZ)), Vector((x0, yy + 0.15, MZ))], "line_white")
# cracks / patches
for _ in range(900):
    x0, y0, x1, y1 = rng.choice(ROAD_RECTS)
    x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
    big = rng.random() < 0.35
    s = rng.uniform(0.8, 2.5) if big else rng.uniform(0.6, 2.0)
    a = rng.uniform(0, math.pi)
    u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    c = Vector((x, y, MZ - 0.003))
    if big:
        road_mb.poly([c - u * s / 2 - v * s / 3, c + u * s / 2 - v * s / 3, c + u * s / 2 + v * s / 3, c - u * s / 2 + v * s / 3], "asphalt_patch")
    else:
        road_mb.poly([c - u * s / 2 - v * 0.04, c + u * s / 2 - v * 0.04, c + u * s / 2 + v * 0.04, c - u * s / 2 + v * 0.04], "asphalt_crack")

# block ground + sidewalks
BLOCKS = {}
for bx in range(NB):
    for by in range(NB):
        x0 = LINES[bx] + ROAD_W[bx] / 2
        x1 = LINES[bx + 1] - ROAD_W[bx + 1] / 2
        y0 = LINES[by] + ROAD_W[by] / 2
        y1 = LINES[by + 1] - ROAD_W[by + 1] / 2
        BLOCKS[(bx, by)] = (x0, y0, x1, y1)

# district plan
DOWNTOWN = {(x, y) for x in (3, 4, 5, 6) for y in (3, 4, 5, 6)}
INDUSTRIAL = {(x, 0) for x in range(NB)}
special = {(4, 5): "plaza", (5, 4): "plaza", (6, 7): "church", (2, 6): "military", (7, 2): "military"}
pool = [k for k in BLOCKS if k not in DOWNTOWN and k not in INDUSTRIAL and k not in special]
rng.shuffle(pool)
for k in pool[:8]:
    special[k] = "park"
for k in pool[8:17]:
    special[k] = "rubble"
special[(5, 1)] = "plaza"
BLOCK_TYPE = {}
for k in BLOCKS:
    if k in special:
        BLOCK_TYPE[k] = special[k]
    elif k in INDUSTRIAL:
        BLOCK_TYPE[k] = "industrial"
    elif k in DOWNTOWN:
        BLOCK_TYPE[k] = "downtown"
    else:
        BLOCK_TYPE[k] = "residential"
GROUND_COL = {"park": "grass_dead", "plaza": "plaza", "industrial": "industrial", "military": "ground",
              "rubble": "courtyard", "church": "plaza", "downtown": "courtyard", "residential": "courtyard"}

SZ = GROUND_Z + 0.1
for k, (x0, y0, x1, y1) in BLOCKS.items():
    road_mb.poly([Vector((x0, y0, GROUND_Z + 0.015)), Vector((x1, y0, GROUND_Z + 0.015)),
                  Vector((x1, y1, GROUND_Z + 0.015)), Vector((x0, y1, GROUND_Z + 0.015))], GROUND_COL[BLOCK_TYPE[k]])
    s = SIDEWALK
    for (a, b, c, d) in ((x0, y0, x1, y0 + s), (x0, y1 - s, x1, y1), (x0, y0 + s, x0 + s, y1 - s), (x1 - s, y0 + s, x1, y1 - s)):
        road_mb.box(((a + c) / 2, (b + d) / 2, GROUND_Z + 0.05), (c - a, d - b, 0.1), {"*": "curb", "top": "sidewalk"})

road_ob = bpy.data.objects.new("Roads_Sidewalks", road_mb.build("Roads_Sidewalks"))
C_ROADS.objects.link(road_ob)
log(f"roads tris: {road_mb.tris}")

# ---------------------------------------------------------------------------
# Destruction intensity: heavy along the front line and in downtown
# ---------------------------------------------------------------------------
def intensity(x, y):
    front = math.exp(-((x - FRONT_X - 0.12 * y) ** 2) / (2 * 55 ** 2))
    core = math.exp(-(x * x + y * y) / (2 * 120 ** 2))
    return min(1.0, 0.25 + 0.6 * front + 0.3 * core)


def pick_damage(x, y):
    t = intensity(x, y) + rng.uniform(-0.2, 0.2)
    if t < 0.3:
        return 0
    if t < 0.5:
        return 1
    if t < 0.72:
        return 2
    return 3


# ---------------------------------------------------------------------------
# Building placement along block perimeters
# ---------------------------------------------------------------------------
DISTRICT_KINDS = {
    "residential": [("plattenbau", 4), ("brick", 3), ("townhouse", 4), ("shop", 2)],
    "downtown": [("office", 4), ("tower", 3), ("shop", 2), ("plattenbau", 1)],
    "industrial": [("warehouse", 5), ("shop", 1)],
}
FIRE_CANDIDATES = []
n_buildings = 0


def weighted(choices):
    tot = sum(w for _, w in choices)
    t = rng.uniform(0, tot)
    for k, w in choices:
        t -= w
        if t <= 0:
            return k
    return choices[-1][0]


def place_building(kind, x, y, rz, dmg=None):
    global n_buildings
    d = pick_damage(x, y) if dmg is None else dmg
    me, info = rng.choice(BLD[kind][d])
    place(me, C_BLD, x, y, GROUND_Z + 0.1, rz)
    n_buildings += 1
    block_rect("building", x, y, info["w"], info["d"], rz, inflate=0.4)
    if info["spill"] > 0:
        block_rect("rubble_spill", x, y, info["w"] + 2 * info["spill"], info["d"] + 2 * info["spill"], rz,
                   inflate=0.2, cost=30)
    c, s = math.cos(rz), math.sin(rz)
    for (fx, fy, fz) in info["fire"]:
        FIRE_CANDIDATES.append((x + fx * c - fy * s, y + fx * s + fy * c, GROUND_Z + 0.1 + fz))
    if d >= 2 and rng.random() < 0.25:
        FIRE_CANDIDATES.append((x, y, GROUND_Z + 0.1 + info["h"] * 0.5))
    return info


def fill_edge(start, end, depth_axis_pos, side, kinds, sidewalk_inset):
    """Places buildings along one block edge. side: 's','n','w','e' = which edge."""
    t = start
    rz = {"s": 0.0, "n": math.pi, "w": -math.pi / 2, "e": math.pi / 2}[side]
    while t < end - 2.5:
        if rng.random() < 0.08:          # empty / razed lot
            t += rng.uniform(2.0, 4.0)
            continue
        kind = weighted(kinds)
        cands = [b for b in BLD[kind][0]]
        widths = [i["w"] for _, i in cands]
        if min(widths) > end - t:
            kind = "townhouse" if end - t >= 2.4 else None
            if kind is None:
                break
        me0, info0 = rng.choice(BLD[kind][0])
        w, dpt = info0["w"], info0["d"]
        if w > end - t:
            break
        along = t + w / 2
        inward = depth_axis_pos + (dpt / 2 + 0.15) * (1 if side in ("s", "w") else -1)
        if side in ("s", "n"):
            place_building(kind, along, inward, rz)
        else:
            place_building(kind, inward, along, rz)
        t += w + rng.uniform(0.15, 0.9)


def perimeter_block(k, kinds):
    x0, y0, x1, y1 = BLOCKS[k]
    s = SIDEWALK + 0.1
    band = 8.2
    fill_edge(x0 + s, x1 - s, y0 + s, "s", kinds, s)
    fill_edge(x0 + s, x1 - s, y1 - s, "n", kinds, s)
    fill_edge(y0 + s + band, y1 - s - band, x0 + s, "w", kinds, s)
    fill_edge(y0 + s + band, y1 - s - band, x1 - s, "e", kinds, s)


def scatter_in_block(k, margin=8.0):
    x0, y0, x1, y1 = BLOCKS[k]
    return rng.uniform(x0 + margin, x1 - margin), rng.uniform(y0 + margin, y1 - margin)


DECAL_MB = MB()


def add_patch(x, y, size, color, z, n=8):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.2, 0.2)
        d = size / 2 * rng.uniform(0.55, 1.0)
        pts.append(Vector((x + math.cos(a) * d, y + math.sin(a) * d, z)))
    DECAL_MB.poly(pts, color)


def scorch(x, y, size, z):
    add_patch(x, y, size, "scorch", z)
    add_patch(x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3), size * 0.55, "burnt", z + 0.002)


def place_mound(x, y, Ri=None):
    me, info = MOUNDS[Ri if Ri is not None else rng.randrange(len(MOUNDS))]
    place(me, C_DEB, x, y, GROUND_Z + 0.02, rng.uniform(0, 6.28))
    block_circle("rubble_mound", x, y, info["r"] * 0.85 + 0.4)


def place_crater(x, y, Ri=None, on_road=False):
    me, info = CRATERS[Ri if Ri is not None else rng.randrange(len(CRATERS))]
    place(me, C_DEB, x, y, (RZ if on_road else GROUND_Z) + 0.0, rng.uniform(0, 6.28))
    if rng.random() < 0.6:
        scorch(x, y, info["r"] * rng.uniform(2.6, 3.6), (RZ if on_road else GROUND_Z + 0.02) + 0.004)
    block_circle("crater", x, y, info["r"] * 0.75 + 0.4)
    block_circle("crater_rim", x, y, info["r"] * 1.3 + 0.4, cost=30)


def place_tree(x, y, burnt=None):
    burnt = (rng.random() < intensity(x, y)) if burnt is None else burnt
    me, info = rng.choice(TREES[3:] if burnt else TREES[:3])
    place(me, C_VEG, x, y, GROUND_Z + 0.02, rng.uniform(0, 6.28))
    block_circle("tree", x, y, 0.25 + 0.4)


log("placing city blocks")
for k in sorted(BLOCKS):
    t = BLOCK_TYPE[k]
    x0, y0, x1, y1 = BLOCKS[k]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if t in ("residential", "downtown", "industrial"):
        perimeter_block(k, DISTRICT_KINDS[t])
        # courtyard: back-row garages/sheds, a downtown inner building, grass patches
        ix0, iy0, ix1, iy1 = x0 + 10.2, y0 + 10.2, x1 - 10.2, y1 - 10.2
        if t != "industrial":
            add_patch(cx, cy, rng.uniform(15, 19), "grass_dead" if rng.random() < 0.75 else "plaza", GROUND_Z + 0.018, n=10)
            for _ in range(rng.randint(3, 7)):
                place_tree(*scatter_in_block(k, 14.5))
        for side in ("s", "n", "w", "e"):
            if rng.random() < 0.25:
                continue
            a, b = (ix0, ix1) if side in ("s", "n") else (iy0, iy1)
            t_ = rng.uniform(a, a + 4)
            for _g in range(rng.randint(1, 3)):
                me, info = rng.choice(BLD["garage"][pick_damage(cx, cy)])
                if t_ + info["w"] > b:
                    break
                along = t_ + info["w"] / 2
                if side == "s":
                    gx, gy, rz = along, iy0 + info["d"] / 2, math.pi
                elif side == "n":
                    gx, gy, rz = along, iy1 - info["d"] / 2, 0.0
                elif side == "w":
                    gx, gy, rz = ix0 + info["d"] / 2, along, math.pi / 2
                else:
                    gx, gy, rz = ix1 - info["d"] / 2, along, -math.pi / 2
                place(me, C_BLD, gx, gy, GROUND_Z + 0.1, rz)
                block_rect("building", gx, gy, info["w"], info["d"], rz)
                t_ += info["w"] + rng.uniform(0.5, 3.0)
        center_bld = t == "downtown" and rng.random() < 0.7
        if center_bld:
            place_building(rng.choice(["office", "tower"]), cx, cy, rng.choice([0, math.pi / 2]))
        for _ in range(rng.randint(1, 3)):
            gx, gy = scatter_in_block(k, 14)
            add_patch(gx, gy, rng.uniform(3, 7), rng.choice(["grass_dead", "grass_dead", "grass", "plaza"]), GROUND_Z + 0.02)
        for _ in range(rng.randint(3, 7)):
            x, y = scatter_in_block(k, 14.5)
            if center_bld and abs(x - cx) < 6 and abs(y - cy) < 6:
                continue
            r_ = rng.random()
            if r_ < 0.35:
                place_tree(x, y)
            elif r_ < 0.6:
                place_crater(x, y)
            elif r_ < 0.8:
                me, info = rng.choice(CARS)
                place(me, C_VEH, x, y, GROUND_Z + 0.02, rng.uniform(0, 6.28))
                block_rect("vehicle", x, y, info["w"], info["d"], 0, inflate=0.6)
            else:
                place_mound(x, y, 0)
        if t == "industrial":
            for _ in range(rng.randint(3, 7)):
                x, y = scatter_in_block(k, 10)
                me, info = rng.choice(CONTAINERS)
                rz = rng.choice([0, math.pi / 2]) + rng.uniform(-0.1, 0.1)
                place(me, C_HAR, x, y, GROUND_Z + 0.02, rz)
                block_rect("container", x, y, info["w"], info["d"], rz)
    elif t == "park":
        for _ in range(rng.randint(14, 24)):
            x, y = scatter_in_block(k, 3)
            place_tree(x, y)
        for _ in range(rng.randint(3, 7)):
            x, y = scatter_in_block(k, 5)
            place_crater(x, y)
        # trench line of sandbags across the park
        me, info = SANDBAG
        for i in range(5):
            x = x0 + 8 + i * 3.1
            y = cy + rng.uniform(-1.5, 1.5)
            place(me, C_BAR, x, y, GROUND_Z + 0.02, rng.uniform(-0.1, 0.1))
            block_rect("sandbags", x, y, info["w"], info["d"], 0)
        if rng.random() < 0.6:
            me, info = rng.choice(TANKS)
            x, y = scatter_in_block(k, 8)
            rz = rng.uniform(0, 6.28)
            place(me, C_VEH, x, y, GROUND_Z + 0.02, rz)
            block_rect("tank", x, y, info["w"], info["d"], rz, inflate=0.6)
    elif t == "rubble":
        for _ in range(rng.randint(2, 4)):
            kind = rng.choice(["plattenbau", "brick", "office", "tower"])
            x, y = scatter_in_block(k, 7)
            place_building(kind, x, y, rng.choice([0, math.pi / 2, math.pi, -math.pi / 2]), dmg=3)
        for _ in range(rng.randint(3, 6)):
            x, y = scatter_in_block(k, 4)
            place_mound(x, y)
        for _ in range(rng.randint(2, 5)):
            x, y = scatter_in_block(k, 4)
            place_crater(x, y)
    elif t == "plaza":
        # ruined monument + barricade ring + wrecks
        mb = MB()
        mb.box((0, 0, 0.3), (3, 3, 0.6), {"*": "stone", "top": "plaza"})
        mb.box((0, 0, 1.2), (1.2, 1.2, 1.2), "stone")
        mb.box((0.5, 0.9, 0.8), (0.8, 0.5, 0.4), "stone", rot=Euler((0.3, 0.2, 0.8)))
        mon = mb.build(f"PROP_monument_{k[0]}{k[1]}")
        place(mon, C_DEB, cx, cy, GROUND_Z + 0.02)
        block_rect("monument", cx, cy, 3.5, 3.5, 0)
        for i in range(8):
            a = i * math.pi / 4
            me, info = JERSEY if i % 2 else SANDBAG
            x, y = cx + math.cos(a) * 9, cy + math.sin(a) * 9
            place(me, C_BAR, x, y, GROUND_Z + 0.02, a + math.pi / 2)
            block_rect("barricade", x, y, info["w"], info["d"], a + math.pi / 2)
        for _ in range(rng.randint(2, 4)):
            me, info = rng.choice(CARS + BUSES[:1])
            x, y = scatter_in_block(k, 5)
            rz = rng.uniform(0, 6.28)
            place(me, C_VEH, x, y, GROUND_Z + 0.02, rz)
            block_rect("vehicle", x, y, info["w"], info["d"], rz, inflate=0.6)
        for _ in range(3):
            x, y = scatter_in_block(k, 4)
            place_crater(x, y)
        fmb = MB()
        for i in range(16):
            a = 2 * math.pi * i / 16
            if rng.random() < 0.2:
                continue
            fmb.box((math.cos(a) * 4, math.sin(a) * 4, 0.2), (1.7, 0.4, 0.4), "stone", rot=Euler((0, 0, a + math.pi / 2)))
        for gx in np.arange(x0 + 4, x1 - 3, 4.0):
            fmb.poly([Vector((gx - cx - 0.04, y0 + 2 - cy, 0.004)), Vector((gx - cx + 0.04, y0 + 2 - cy, 0.004)),
                      Vector((gx - cx + 0.04, y1 - 2 - cy, 0.004)), Vector((gx - cx - 0.04, y1 - 2 - cy, 0.004))], "sidewalk")
        for gy in np.arange(y0 + 4, y1 - 3, 4.0):
            fmb.poly([Vector((x0 + 2 - cx, gy - cy - 0.04, 0.005)), Vector((x1 - 2 - cx, gy - cy - 0.04, 0.005)),
                      Vector((x1 - 2 - cx, gy - cy + 0.04, 0.005)), Vector((x0 + 2 - cx, gy - cy + 0.04, 0.005))], "sidewalk")
        place(fmb.build(f"PROP_plaza_{k[0]}{k[1]}"), C_DEB, cx, cy, GROUND_Z + 0.015)
        block_circle("fountain", cx, cy, 4.6)
        for tpos in np.arange(-17, 17.1, 4.25):
            for (tx, ty) in ((cx + tpos, y0 + 3), (cx + tpos, y1 - 3), (x0 + 3, cy + tpos), (x1 - 3, cy + tpos)):
                if rng.random() < 0.75:
                    place_tree(tx, ty)
        for (kx, ky) in ((cx - 12, cy - 12), (cx + 12, cy + 12), (cx + 12, cy - 12)):
            if rng.random() < 0.7:
                place_building("garage", kx, ky, rng.uniform(0, 6.28))
        for (sx_, sy_) in ((cx - 7, cy + 13), (cx + 7, cy - 13)):
            me, info = SANDBAG_S
            for j_, (ox_, oy_, rr) in enumerate(((0, 0, 0), (-0.85, 0.7, math.pi / 2), (0.85, 0.7, math.pi / 2))):
                place(me, C_BAR, sx_ + ox_, sy_ + oy_, GROUND_Z + 0.02, rr)
            block_rect("sandbags", sx_, sy_ + 0.4, 2.0, 1.6, 0)
        me, info = rng.choice(APCS)
        place(me, C_VEH, cx + 13, cy + 2, GROUND_Z + 0.02, 0.3)
        block_rect("vehicle", cx + 13, cy + 2, info["w"], info["d"], 0.3, inflate=0.6)
    elif t == "church":
        me, info = BLD["church"][1][0]
        place(me, C_BLD, cx - 3, cy, GROUND_Z + 0.1, 0)
        block_rect("building", cx - 3, cy, info["w"], info["d"], 0)
        me, info2 = BLD["belltower"][2][0]
        place(me, C_BLD, cx - 3, cy - info["d"] / 2 - 1.6, GROUND_Z + 0.1, 0)
        block_rect("building", cx - 3, cy - info["d"] / 2 - 1.6, info2["w"], info2["d"], 0)
        for _ in range(10):
            x, y = scatter_in_block(k, 3)
            if abs(x - (cx - 3)) > 5 or abs(y - cy) > 10:
                place_tree(x, y)
        FIRE_CANDIDATES.append((cx - 3, cy + 2, GROUND_Z + 2.5))
    elif t == "military":
        # HESCO perimeter, tents, tan vehicles - same palette as the soldier skin
        me, info = HESCO
        for side in range(4):
            for i in range(9):
                tpos = -14 + i * 3.2
                if side in (0, 1) and abs(tpos) < 3:
                    continue  # gates
                if side == 0:
                    x, y, rz = cx + tpos, cy - 15, 0
                elif side == 1:
                    x, y, rz = cx + tpos, cy + 15, 0
                elif side == 2:
                    x, y, rz = cx - 15, cy + tpos, math.pi / 2
                else:
                    x, y, rz = cx + 15, cy + tpos, math.pi / 2
                place(me, C_BAR, x, y, GROUND_Z + 0.02, rz)
                block_rect("hesco", x, y, info["w"], info["d"], rz)
        for i in range(4):
            me, info = TENT
            x, y = cx - 8 + (i % 2) * 6, cy - 5 + (i // 2) * 8
            place(me, C_BAR, x, y, GROUND_Z + 0.02, 0)
            block_rect("tent", x, y, info["w"], info["d"], 0)
        for i, pool_ in enumerate((TRUCKS, APCS, TRUCKS, TANKS)):
            me, info = rng.choice(pool_)
            x, y = cx + 6 + (i % 2) * 3.5, cy - 6 + (i // 2) * 7
            place(me, C_VEH, x, y, GROUND_Z + 0.02, 0)
            block_rect("vehicle", x, y, info["w"], info["d"], 0, inflate=0.6)
        me, info = CRATES
        place(me, C_BAR, cx - 2, cy + 10, GROUND_Z + 0.02, 0.3)
        block_rect("supplies", cx - 2, cy + 10, info["w"], info["d"], 0.3)
log(f"buildings placed: {n_buildings}")

# ---------------------------------------------------------------------------
# Street-level war damage: wrecks, craters, barricades, blocked streets, lamps
# ---------------------------------------------------------------------------
log("street damage")


def road_point(margin=1.2):
    """Random point on a road segment, returns x, y, is_ns, road_width."""
    while True:
        i = rng.randrange(len(ROAD_RECTS))
        x0, y0, x1, y1 = ROAD_RECTS[i]
        ns = (y1 - y0) > (x1 - x0)
        x = rng.uniform(x0 + margin, x1 - margin) if not ns else rng.uniform(x0 + margin, x1 - margin)
        y = rng.uniform(y0 + margin, y1 - margin)
        return x, y, ns, (x1 - x0) if ns else (y1 - y0)


for _ in range(230):  # wrecked cars along the roads
    x, y, ns, w = road_point()
    if rng.random() > intensity(x, y) + 0.25:
        continue
    me, info = rng.choice(CARS)
    rz = (0 if ns else math.pi / 2) + rng.uniform(-0.5, 0.5) + rng.choice([0, math.pi])
    flipped = rng.random() < 0.12
    place(me, C_VEH, x, y, RZ + (0.82 if flipped else 0.0), rz, ry=math.pi if flipped else 0.0)
    block_rect("vehicle", x, y, info["w"], info["d"], rz, inflate=0.6)
for pool_, n in ((BUSES, 6), (TANKS, 14), (APCS, 8), (TRUCKS, 8)):
    for _ in range(n):
        x, y, ns, w = road_point(2.0)
        me, info = rng.choice(pool_)
        rz = (0 if ns else math.pi / 2) + rng.uniform(-0.6, 0.6)
        place(me, C_VEH, x, y, RZ, rz)
        block_rect("vehicle", x, y, info["w"], info["d"], rz, inflate=0.6)
        if rng.random() < 0.5:
            FIRE_CANDIDATES.append((x, y, RZ + info["h"]))

for _ in range(150):  # shell craters in roads
    x, y, ns, w = road_point(0.5)
    if rng.random() > intensity(x, y) + 0.15:
        continue
    place_crater(x, y, rng.choice([0, 0, 1, 1, 2, 3]), on_road=True)

# streets fully blocked by collapsed buildings (forces alternative routes)
blocked_streets = 0
for _ in range(22):
    x, y, ns, w = road_point(3)
    place_mound(x, y, 3 if w >= 7 else 2)
    if w >= 7:
        place_mound(x + (0 if ns else 0), y + (2.5 if not ns else 0), 1)
    blocked_streets += 1

# front line: barricades across the N-S roads near FRONT_X and hedgehogs
for j in range(NB):
    yc = (LINES[j] + LINES[j + 1]) / 2
    xf = FRONT_X + 0.12 * yc
    for i in range(NB + 1):
        if abs(LINES[i] - xf) < PITCH / 2:
            # checkpoint across E-W segments near the front
            pass
    for i in range(NB):
        xa, xb = LINES[i] + ROAD_W[i] / 2, LINES[i + 1] - ROAD_W[i + 1] / 2
        if xa - 2 < xf < xb + 2:
            for Y in (LINES[j],):
                w = ROAD_W[j]
                if rng.random() < 0.7:
                    me, info = SANDBAG if rng.random() < 0.6 else JERSEY
                    nseg = max(1, int(w / info["w"]))
                    for s in range(nseg - (1 if rng.random() < 0.6 else 0)):  # often leave a gap
                        yy = Y - w / 2 + info["w"] / 2 + s * info["w"]
                        place(me, C_BAR, xf, yy, RZ, math.pi / 2)
                        block_rect("barricade", xf, yy, info["w"], info["d"], math.pi / 2)
                for _h in range(rng.randint(1, 3)):
                    hx, hy = xf + rng.uniform(-4, 4), Y + rng.uniform(-w / 2 + 0.6, w / 2 - 0.6)
                    place(HEDGEHOG[0], C_BAR, hx, hy, RZ, rng.uniform(0, 6.28))
                    block_rect("hedgehog", hx, hy, 0.8, 0.8, 0)

# street lamps along avenues
for i, L in enumerate(LINES):
    if ROAD_W[i] < 7:
        continue
    for t in np.arange(-CITY_HALF + 6, CITY_HALF - 6, 12.0):
        for sgn in (-1, 1):
            x, y = L + sgn * (ROAD_W[i] / 2 + 0.6), t
            if rng.random() < 0.25:
                continue
            bent = rng.random() < intensity(x, y) * 0.6
            me, _ = LAMP_BENT if bent else LAMP
            place(me, C_VEG, x, y, GROUND_Z + 0.1, (math.pi / 2 if sgn < 0 else -math.pi / 2) + (rng.uniform(-1, 1) if bent else 0))

# ---------------------------------------------------------------------------
# Harbor (south)
# ---------------------------------------------------------------------------
log("harbor")
pier_mb = MB()
for px in (-120, -60, 0, 60, 120):
    pier_mb.box((px, HARBOR_Y - 18, GROUND_Z - 0.25), (6, 36, 0.5), {"*": "quay", "top": "concrete_d"}, skip=())
    for py in range(0, 36, 6):
        for sx in (-2.6, 2.6):
            pier_mb.box((px + sx, HARBOR_Y - 3 - py, -1.0), (0.4, 0.4, 3.0), "concrete_d")
quay = pier_mb.build("Harbor_Piers")
quay_ob = bpy.data.objects.new("Harbor_Piers", quay)
C_HAR.objects.link(quay_ob)
for px in (-120, 0, 120):
    place(CRANE[0], C_HAR, px + 4, HARBOR_Y + 4, GROUND_Z + 0.02, 0)
    block_rect("crane", px + 4, HARBOR_Y + 4, 2, 2, 0)
for _ in range(40):
    x = rng.uniform(-170, 170)
    y = rng.uniform(HARBOR_Y + 3, -CITY_HALF - ROAD_W[0] / 2 - 2)
    me, info = rng.choice(CONTAINERS)
    stack = rng.random() < 0.3
    place(me, C_HAR, x, y, GROUND_Z + 0.02, math.pi / 2)
    if stack:
        me2, _ = rng.choice(CONTAINERS)
        place(me2, C_HAR, x, y, GROUND_Z + 1.42, math.pi / 2 + rng.uniform(-0.1, 0.1))
    block_rect("container", x, y, info["d"], info["w"], 0)

# ---------------------------------------------------------------------------
# Coast: outskirts beyond the ring road (sparse ruins, trees, coastal defences)
# ---------------------------------------------------------------------------
def inside_poly(px, py, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


for _ in range(700):
    a = rng.uniform(0, 2 * math.pi)
    d = rng.uniform(CITY_HALF + 9, 300)
    x, y = math.cos(a) * d, math.sin(a) * d
    if not inside_poly(x, y, MAIN_OUTLINE) or y < HARBOR_Y + 30 and abs(x) < 180:
        continue
    if max(abs(x), abs(y)) < CITY_HALF + 8:
        continue
    r_ = rng.random()
    if r_ < 0.55:
        place_tree(x, y)
    elif r_ < 0.7:
        place_crater(x, y)
    elif r_ < 0.86:
        place_building(rng.choice(["townhouse", "townhouse", "garage", "shop"]), x, y,
                       math.atan2(y, x) + math.pi / 2 + rng.choice([0, math.pi]))
    elif r_ < 0.9:
        me, info = rng.choice(TANKS + APCS)
        rz = rng.uniform(0, 6.28)
        place(me, C_VEH, x, y, GROUND_Z + 0.02, rz)
        block_rect("vehicle", x, y, info["w"], info["d"], rz, inflate=0.6)
        scorch(x, y, 5, GROUND_Z + 0.022)
    else:
        me, info = SANDBAG_S
        rz = math.atan2(y, x) + math.pi / 2
        place(me, C_BAR, x, y, GROUND_Z + 0.02, rz)
        block_rect("sandbags", x, y, info["w"], info["d"], rz)

# ---------------------------------------------------------------------------
# Fire + smoke FX
# ---------------------------------------------------------------------------
log(f"fx: {len(FIRE_CANDIDATES)} fire candidates")


def gn_fx_tree(name, kind):
    """Animated, looping FX with Geometry Nodes (driven by Scene Time, no baking).
    smoke: puffs rise, grow and drift with the wind, dark at the base, light above.
    fire : flame cones that rise and shrink quickly = flicker."""
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    io = ng.interface
    io.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    io.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    # per-object variation: the object's scale sizes the effect, its position seeds the randomness
    P = dict(Height=30.0, Spread=2.4, Speed=0.065, Count=24, Size=1.15) if kind == "smoke" else \
        dict(Height=4.0, Spread=1.2, Speed=1.5, Count=10, Size=1.0)
    info = N.new("GeometryNodeObjectInfo")
    L.new(N.new("GeometryNodeSelfObject").outputs[0], info.inputs["Object"])
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(info.outputs["Location"], sep.inputs[0])

    def m(op, a, b=None):
        n = N.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    P["Seed"] = m("FLOOR", m("ADD", m("MULTIPLY", sep.outputs[0], 13.1), m("MULTIPLY", sep.outputs[1], 7.3)))
    idx = N.new("GeometryNodeInputIndex").outputs[0]
    sec = N.new("GeometryNodeInputSceneTime").outputs["Seconds"]

    def rnd(off, lo, hi):
        rv = N.new("FunctionNodeRandomValue")
        rv.data_type = "FLOAT"
        mn = [x for x in rv.inputs if x.name == "Min" and x.type == "VALUE"][0]
        mx = [x for x in rv.inputs if x.name == "Max" and x.type == "VALUE"][0]
        mn.default_value, mx.default_value = lo, hi
        L.new(idx, rv.inputs["ID"])
        L.new(m("ADD", P["Seed"], off), rv.inputs["Seed"])
        return [x for x in rv.outputs if x.type == "VALUE"][0]

    phase = m("FRACT", m("ADD", m("ADD", m("DIVIDE", idx, P["Count"]), m("MULTIPLY", sec, P["Speed"])), rnd(7, 0, 0.05)))
    cxyz = N.new("ShaderNodeCombineXYZ")
    pts = N.new("GeometryNodePoints")
    pts.inputs["Count"].default_value = P["Count"]
    L.new(cxyz.outputs[0], pts.inputs["Position"])
    rot = N.new("FunctionNodeRandomValue")
    rot.data_type = "FLOAT_VECTOR"
    [x for x in rot.inputs if x.name == "Max" and x.type == "VECTOR"][0].default_value = (6.28, 6.28, 6.28)
    L.new(idx, rot.inputs["ID"])
    join = N.new("GeometryNodeJoinGeometry")

    def instancer(mesh_socket, material, selection, scale):
        sm = N.new("GeometryNodeSetMaterial")
        sm.inputs["Material"].default_value = material
        L.new(mesh_socket, sm.inputs["Geometry"])
        iop = N.new("GeometryNodeInstanceOnPoints")
        L.new(pts.outputs[0], iop.inputs["Points"])
        L.new(sm.outputs[0], iop.inputs["Instance"])
        if selection is not None:
            L.new(selection, iop.inputs["Selection"])
        L.new(scale, iop.inputs["Scale"])
        L.new([x for x in rot.outputs if x.type == "VECTOR"][0], iop.inputs["Rotation"])
        L.new(iop.outputs[0], join.inputs[0])

    if kind == "smoke":
        spread = m("MULTIPLY", P["Spread"], m("ADD", 0.25, m("MULTIPLY", phase, 1.6)))
        wind = m("MULTIPLY", m("MULTIPLY", phase, phase), m("MULTIPLY", P["Height"], 0.35))
        L.new(m("ADD", m("MULTIPLY", rnd(1, -1, 1), spread), wind), cxyz.inputs["X"])
        L.new(m("MULTIPLY", rnd(2, -1, 1), spread), cxyz.inputs["Y"])
        L.new(m("MULTIPLY", phase, P["Height"]), cxyz.inputs["Z"])
        ico = N.new("GeometryNodeMeshIcoSphere")
        ico.inputs["Radius"].default_value = 1.0
        ico.inputs["Subdivisions"].default_value = 2
        smooth = N.new("GeometryNodeSetShadeSmooth")
        L.new(ico.outputs[0], smooth.inputs["Geometry"])
        # fade in at the bottom, fade out (shrink) at the very top of the loop
        grow = m("MULTIPLY", P["Size"], m("ADD", 0.5, m("MULTIPLY", phase, 3.0)))
        fade = m("MINIMUM", m("MULTIPLY", phase, 12.0), m("MULTIPLY", m("SUBTRACT", 1.0, phase), 8.0))
        scale = m("MULTIPLY", grow, m("MINIMUM", fade, 1.0))
        instancer(smooth.outputs[0], M_SMOKE_D, m("LESS_THAN", phase, 0.35), scale)
        instancer(smooth.outputs[0], M_SMOKE_L, m("GREATER_THAN", phase, 0.3499), scale)
    else:
        L.new(m("MULTIPLY", rnd(1, -1, 1), m("MULTIPLY", P["Spread"], 0.45)), cxyz.inputs["X"])
        L.new(m("MULTIPLY", rnd(2, -1, 1), m("MULTIPLY", P["Spread"], 0.45)), cxyz.inputs["Y"])
        L.new(m("MULTIPLY", phase, m("MULTIPLY", P["Height"], 0.35)), cxyz.inputs["Z"])
        cone = N.new("GeometryNodeMeshCone")
        cone.inputs["Vertices"].default_value = 5
        cone.inputs["Radius Top"].default_value = 0.0
        cone.inputs["Radius Bottom"].default_value = 0.35
        cone.inputs["Depth"].default_value = 1.2
        tr = N.new("GeometryNodeTransform")
        tr.inputs["Translation"].default_value = (0, 0, 0.6)
        L.new(cone.outputs[0], tr.inputs["Geometry"])
        shrink = m("MULTIPLY", P["Size"], m("MULTIPLY", m("SUBTRACT", 1.05, phase), rnd(3, 0.6, 1.3)))
        instancer(tr.outputs[0], M_FIRE, m("GREATER_THAN", rnd(4, 0, 1), 0.4), shrink)
        core = m("MULTIPLY", shrink, 0.55)
        instancer(tr.outputs[0], M_FIRE2, m("LESS_THAN", rnd(5, 0, 1), 0.5), core)
    L.new(join.outputs[0], go.inputs[0])
    return ng


GN_SMOKE = gn_fx_tree("FX_SmokePlume", "smoke")
GN_FIRE = gn_fx_tree("FX_Fire", "fire")
EMPTY_ME = bpy.data.meshes.new("FX_emitter")


def fx_object(col, ng, name, x, y, z, scale):
    ob = bpy.data.objects.new(name, EMPTY_ME)
    ob.location = (x, y, z)
    ob.scale = (scale, scale, scale)
    col.objects.link(ob)
    mod = ob.modifiers.new("FX", "NODES")
    mod.node_group = ng
    return ob


rng.shuffle(FIRE_CANDIDATES)
fires = FIRE_CANDIDATES[:80]
for i, (x, y, z) in enumerate(fires):
    if z < GROUND_Z + 1.5:
        scorch(x, y, rng.uniform(3, 6), RZ + 0.006)
    size = rng.uniform(0.9, 1.8)
    fx_object(C_FIRE, GN_FIRE, f"FX_Fire_{i:03d}", x, y, z, size)
    LAYOUT["fx"]["fire"].append({"pos": [round(x, 2), round(y, 2), round(z, 2)], "size": round(size, 2)})
for i, (x, y, z) in enumerate(fires[:42]):
    h = rng.uniform(25, 45)
    fx_object(C_SMOKE, GN_SMOKE, f"FX_Smoke_{i:03d}", x, y, z, h / 30.0)
    LAYOUT["fx"]["smoke"].append({"pos": [round(x, 2), round(y, 2), round(z, 2)], "height": round(h, 1)})

decal_ob = bpy.data.objects.new("Ground_Decals", DECAL_MB.build("Ground_Decals"))
C_ROADS.objects.link(decal_ob)

# ---------------------------------------------------------------------------
# Scale reference: Roblox-sized player (5.5 studs) + 1-stud troops
# ---------------------------------------------------------------------------
log("scale reference")


def make_player_ref():
    mb = MB()
    mb.box((-0.5, 0, 1.0), (1, 1, 2), "rbx_green")
    mb.box((0.5, 0, 1.0), (1, 1, 2), "rbx_green")
    mb.box((0, 0, 3.0), (2, 1, 2), "rbx_blue")
    mb.box((-1.5, 0, 3.0), (1, 1, 2), "rbx_yellow")
    mb.box((1.5, 0, 3.0), (1, 1, 2), "rbx_yellow")
    mb.box((0, 0, 4.6), (1.2, 1.2, 1.2), "rbx_yellow")
    mb.rect((0, -0.61, 4.65), (1, 0, 0), (0, 0, 1), 0.08, 0.1, "window")
    return mb.build("REF_player_5_5studs")


def make_troop_ref():
    s = 0.2  # soldier skin at Scale 0.2
    mb = MB()
    for sx in (-1, 1):
        mb.box((sx * 0.5 * s, 0, 1.0 * s), (1 * s, 1 * s, 2 * s), "mil_tan")
        mb.box((sx * 0.5 * s, -0.02 * s, 0.3 * s), (1.06 * s, 1.12 * s, 0.6 * s), "mil_khaki")
    mb.box((0, 0, 3.0 * s), (2 * s, 1 * s, 2 * s), "mil_tan")
    mb.box((0, -0.15 * s, 3.1 * s), (2.12 * s, 1.3 * s, 1.55 * s), "mil_coyote")
    for sx in (-1, 1):
        mb.box((sx * 1.5 * s, -0.4 * s, 3.4 * s), (1 * s, 1 * s, 2 * s), "mil_tan", rot=Euler((math.radians(70), 0, 0)))
    mb.box((0, 0, 4.6 * s), (1.26 * s, 1.26 * s, 1.26 * s), "mil_khaki")
    mb.box((0, 0, 5.35 * s), (1.36 * s, 1.38 * s, 0.4 * s), "mil_khaki")
    mb.box((0.5 * s, -1.2 * s, 3.6 * s), (0.2 * s, 2.6 * s, 0.25 * s), "mil_black")
    return mb.build("REF_troop_1stud")


player_me = make_player_ref()
troop_me = make_troop_ref()
# at the main crossroads, next to buildings, so scale can be judged
REF_X, REF_Y = LINES[5] + 0.0, LINES[6] - 0.5
place(player_me, C_SCALE, REF_X - 1.5, REF_Y, RZ, math.radians(200), record=False)
for i in range(10):
    place(troop_me, C_SCALE, REF_X + 1.2 + (i % 5) * 0.9, REF_Y - 1.5 + (i // 5) * 1.1, RZ, math.pi, record=False)
place(player_me, C_SCALE, 0.5, HARBOR_Y - 30, GROUND_Z, math.pi, record=False)

# ---------------------------------------------------------------------------
# Placeholder player islands (layout preview only; detailed in a later stage)
# ---------------------------------------------------------------------------
log("player islands")
PLAYER_ISLANDS = []
RING_R = 560.0
for i in range(8):
    a = math.radians(90 - i * 45)  # P1 north, clockwise
    cx, cy = math.cos(a) * RING_R, math.sin(a) * RING_R
    outline = island_outline(cx, cy, 62, 62, 64, 100 + i, exp=2.6, noise=6.0)
    build_island_mesh(f"PlayerIsland_P{i + 1}", outline, GROUND_Z, "ground", cx, cy, col=C_PISL)
    mb = MB()
    mb.box((0, 0, 0.05), (14, 14, 0.1), {"*": "concrete_d", "top": "concrete_l"})       # HQ pad
    mb.box((0, 0, 1.6), (0.15, 0.15, 3.2), "metal")                                     # flag pole
    mb.box((0.65, 0, 2.85), (1.2, 0.06, 0.7), f"p{i + 1}", skip=())                     # flag
    for k in range(24):                                                                 # boundary buoys
        b = 2 * math.pi * k / 24
        mb.box((math.cos(b) * 74, math.sin(b) * 74, -1.2), (0.8, 0.8, 1.6), f"p{i + 1}")
    me = mb.build(f"PISL_marker_P{i + 1}")
    ob = bpy.data.objects.new(f"PlayerIsland_P{i + 1}_Markers", me)
    ob.location = (cx, cy, GROUND_Z)
    C_PISL.objects.link(ob)
    PLAYER_ISLANDS.append({"id": i + 1, "center": [round(cx, 2), round(cy, 2)], "radius": 62,
                           "boundary_radius": 74, "color": PALETTE[f"p{i + 1}"]})
LAYOUT["player_islands"] = PLAYER_ISLANDS
LAYOUT["main_island"] = {"outline": [[round(x, 2), round(y, 2)] for x, y in MAIN_OUTLINE], "ground_z": GROUND_Z,
                         "city_half": CITY_HALF, "road_lines": LINES, "road_widths": ROAD_W}

# ---------------------------------------------------------------------------
# Navigation: blocker boxes (Blender) + 1-stud cost grid
# ---------------------------------------------------------------------------
log(f"navigation: {len(BLOCKERS)} blocker shapes")
cube_mb = MB()
cube_mb.box((0, 0, 0.5), (1, 1, 1), "rubble", skip=())
nav_cube = cube_mb.build("NAV_unit_cube", mats=(M_NAV,))
for b in BLOCKERS:
    if b["cost"] < 255:
        continue
    if b["shape"] == "rect":
        ob = bpy.data.objects.new("NAV_" + b["kind"], nav_cube)
        ob.location = (b["x"], b["y"], GROUND_Z)
        ob.rotation_euler = (0, 0, b["rz"])
        ob.scale = (b["w"], b["d"], b["h"])
    else:
        ob = bpy.data.objects.new("NAV_" + b["kind"], nav_cube)
        ob.location = (b["x"], b["y"], GROUND_Z)
        ob.scale = (b["r"] * 2, b["r"] * 2, b["h"])
    ob.display_type = "WIRE"
    ob.hide_render = True
    C_NAV.objects.link(ob)
C_NAV.hide_render = True

# cost grid: 10=road 12=paved 15=open ground 30=rubble/slow 254=water 255=blocked
HALF = 300
N = HALF * 2
xs = np.arange(N) - HALF + 0.5
GX, GY = np.meshgrid(xs, xs)   # GY rows = y, GX cols = x
grid = np.full((N, N), 254, dtype=np.uint8)

poly = np.array(MAIN_OUTLINE)
inside = np.zeros_like(GX, dtype=bool)
jj = len(poly) - 1
for ii in range(len(poly)):
    xi, yi = poly[ii]
    xj, yj = poly[jj]
    cond = ((yi > GY) != (yj > GY)) & (GX < (xj - xi) * (GY - yi) / (yj - yi + 1e-12) + xi)
    inside ^= cond
    jj = ii
grid[inside] = 15
for px in (-120, -60, 0, 60, 120):
    grid[(np.abs(GX - px) <= 3) & (GY < HARBOR_Y + 1) & (GY > HARBOR_Y - 36)] = 12


def paint_rect(x0, y0, x1, y1, val, mode="set"):
    m = (GX >= x0) & (GX <= x1) & (GY >= y0) & (GY <= y1)
    if mode == "max":
        grid[m] = np.maximum(grid[m], val)
    else:
        grid[m] = val


for k, (x0, y0, x1, y1) in BLOCKS.items():
    paint_rect(x0, y0, x1, y1, 12 if BLOCK_TYPE[k] in ("plaza", "church", "industrial") else 15)
    s = SIDEWALK
    for (a, b, c, d) in ((x0, y0, x1, y0 + s), (x0, y1 - s, x1, y1), (x0, y0, x0 + s, y1), (x1 - s, y0, x1, y1)):
        paint_rect(a, b, c, d, 12)
for (x0, y0, x1, y1) in ROAD_RECTS:
    paint_rect(x0, y0, x1, y1, 10)


def paint_blocker(b):
    if b["shape"] == "rect":
        R = math.hypot(b["w"], b["d"]) / 2
        sel = (np.abs(GX - b["x"]) <= R) & (np.abs(GY - b["y"]) <= R)
        dx, dy = GX[sel] - b["x"], GY[sel] - b["y"]
        c, s = math.cos(-b["rz"]), math.sin(-b["rz"])
        lx, ly = dx * c - dy * s, dx * s + dy * c
        hit = (np.abs(lx) <= b["w"] / 2) & (np.abs(ly) <= b["d"] / 2)
    else:
        R = b["r"]
        sel = (np.abs(GX - b["x"]) <= R) & (np.abs(GY - b["y"]) <= R)
        hit = (GX[sel] - b["x"]) ** 2 + (GY[sel] - b["y"]) ** 2 <= R * R
    vals = grid[sel]
    vals[hit] = np.maximum(vals[hit], b["cost"]) if b["cost"] < 255 else 255
    grid[sel] = vals


for b in sorted(BLOCKERS, key=lambda b: b["cost"]):
    paint_blocker(b)

counts = {int(v): int((grid == v).sum()) for v in np.unique(grid)}
log(f"nav grid cells: {counts}")


def rle_row(row):
    out = []
    prev, n = int(row[0]), 0
    for v in row:
        v = int(v)
        if v == prev:
            n += 1
        else:
            out += [prev, n]
            prev, n = v, 1
    out += [prev, n]
    return out


nav = {"origin": [-HALF, -HALF], "cell": 1, "width": N, "height": N, "axes": "row = Blender Y (Roblox -Z), col = X",
       "legend": {"10": "road", "12": "paved/sidewalk", "15": "open ground", "30": "rubble/crater rim (slow)",
                  "254": "water", "255": "blocked"},
       "agent_inflation": 0.4, "rows": [rle_row(grid[r]) for r in range(N)]}
with open(os.path.join(OUT, "exports", "nav_grid.json"), "w") as f:
    json.dump(nav, f, separators=(",", ":"))

# colour preview
colors = {10: (60, 62, 66), 12: (150, 150, 145), 15: (120, 130, 90), 30: (210, 150, 60), 254: (30, 70, 90), 255: (200, 40, 40)}
rgb = np.zeros((N, N, 4), dtype=np.float32)
rgb[..., 3] = 1
for v, c in colors.items():
    rgb[grid == v, :3] = np.array(c) / 255.0
img = bpy.data.images.new("NavGridPreview", N, N, alpha=False)
img.pixels.foreach_set(rgb.ravel())
img.filepath_raw = os.path.join(OUT, "renders", "nav_grid.png")
img.file_format = "PNG"
img.save()

scene.render.fps = 24
scene.frame_start, scene.frame_end = 1, 480
scene.frame_current = 120

# ---------------------------------------------------------------------------
# Lighting, camera, world
# ---------------------------------------------------------------------------
world = bpy.data.worlds.new("WarHaze")
scene.world = world
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.34, 0.33, 0.31, 1)
bg.inputs["Strength"].default_value = 0.9
sun_d = bpy.data.lights.new("Sun", "SUN")
sun_d.energy = 3.2
sun_d.color = (1.0, 0.93, 0.82)
sun_d.angle = math.radians(3)
sun = bpy.data.objects.new("Sun", sun_d)
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
scene.collection.objects.link(sun)

cam_d = bpy.data.cameras.new("RTS_Camera")
cam_d.lens = 50
cam_d.clip_end = 6000
cam = bpy.data.objects.new("RTS_Camera", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam


def aim(ob, loc, target):
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


aim(cam, (260, -420, 330), (0, -20, 0))

# ---------------------------------------------------------------------------
# Save .blend, GLB, layout
# ---------------------------------------------------------------------------
LAYOUT["stats"] = {"unique_meshes": len([m for m in bpy.data.meshes]), "instances": len(LAYOUT["instances"]),
                   "buildings": n_buildings, "nav_blockers": len(BLOCKERS), "fires": len(LAYOUT["fx"]["fire"]),
                   "smoke": len(LAYOUT["fx"]["smoke"]), "blocked_streets": blocked_streets}
with open(os.path.join(OUT, "exports", "layout.json"), "w") as f:
    json.dump(LAYOUT, f, separators=(",", ":"))

tri_total = 0
for ob in scene.objects:
    if ob.type == "MESH" and not ob.users_collection[0].hide_render and ob.users_collection[0] not in (C_NAV, C_LIB):
        tri_total += sum(len(p.vertices) - 2 for p in ob.data.polygons)
LAYOUT["stats"]["scene_tris"] = tri_total
log("stats:", json.dumps(LAYOUT["stats"]))

# troop-only nav blockers: kept in the file but hidden (eye icon) so the city is readable
bpy.context.view_layer.layer_collection.children[C_NAV.name].hide_viewport = True
blend_path = os.path.join(OUT, "blender", "main_island.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
log("saved", blend_path)

for c in (C_FIRE, C_SMOKE):
    c.hide_viewport = True
glb_path = os.path.join(OUT, "exports", "main_island.glb")
bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB", use_visible=True,
                          export_gpu_instances=True, export_apply=False, export_cameras=False,
                          export_lights=False, export_yup=True)
log("exported", glb_path, f"{os.path.getsize(glb_path) / 1e6:.1f} MB")
with open(os.path.join(OUT, "exports", "stats.json"), "w") as f:
    json.dump(LAYOUT["stats"], f, indent=1)
# Roblox FX data (Roblox axes: X = X, Y = Blender Z, Z = -Blender Y)
def rbx(p):
    return f"Vector3.new({p[0]:.2f}, {p[2]:.2f}, {-p[1]:.2f})"


lines = ["-- Generated by build_main_island.py. Fire and smoke positions on the main island (studs).",
         "return {", "\tFire = {"]
lines += [f"\t\t{{ Position = {rbx(f['pos'])}, Size = {f['size']} }}," for f in LAYOUT["fx"]["fire"]]
lines += ["\t},", "\tSmoke = {"]
lines += [f"\t\t{{ Position = {rbx(f['pos'])}, Height = {f['height']} }}," for f in LAYOUT["fx"]["smoke"]]
lines += ["\t},", "}", ""]
os.makedirs(os.path.join(OUT, "roblox"), exist_ok=True)
with open(os.path.join(OUT, "roblox", "WarFXData.lua"), "w") as f:
    f.write("\n".join(lines))
log("done")
