"""Shared library for the RTS map generators: palette, materials, mesh builder, props, animated FX."""
import bpy
import math
import os
import random

import numpy as np
from mathutils import Vector, Matrix, Euler

OUT = "."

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
    # v2 architecture
    "glass_blue": (46, 62, 80), "glass_teal": (40, 72, 78), "glass_bronze": (72, 62, 50), "glass_dark": (26, 32, 40),
    "mullion": (150, 154, 158), "spandrel": (206, 204, 196), "sandstone": (192, 172, 132), "granite": (120, 118, 116),
    "slate": (72, 76, 84), "interior_dark": (62, 58, 54), "lobby_glass": (36, 46, 54), "canopy": (60, 62, 66),
    "helipad": (70, 72, 74), "warn_red": (190, 40, 30), "water_canal": (40, 66, 72), "copper": (96, 140, 120),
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



def init(out_dir):
    global OUT, PAL_IMG, M_KIT, M_FIRE, M_FIRE2, M_SMOKE_D, M_SMOKE_L, M_SMOKE_H, M_WATER, M_NAV, M_EMBER
    OUT = out_dir
    PAL_IMG = make_palette_image()
    M_KIT = mat_kit(PAL_IMG)
    M_FIRE = mat_flat("Fire", (255, 120, 20), emit=6.0)
    M_FIRE2 = mat_flat("FireCore", (255, 210, 80), emit=9.0)
    M_SMOKE_D = mat_flat("SmokeDark", (58, 56, 53), rough=1.0, alpha=0.6)
    M_SMOKE_L = mat_flat("SmokeLight", (150, 147, 141), rough=1.0, alpha=0.4)
    M_WATER = mat_flat("Water", (34, 62, 70), rough=0.12)
    M_NAV = mat_flat("NavBlocker", (255, 40, 40), alpha=0.35)
    M_SMOKE_H = mat_flat("SmokeHeavy", (26, 25, 24), rough=1.0, alpha=0.72)
    M_EMBER = mat_flat("Ember", (255, 170, 60), emit=12.0)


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

    def cyl(self, c, r, h, sides, color, mat=0, cap=True):
        c = Vector(c)
        ring0 = [c + Vector((math.cos(2 * math.pi * i / sides) * r, math.sin(2 * math.pi * i / sides) * r, 0)) for i in range(sides)]
        ring1 = [p + Vector((0, 0, h)) for p in ring0]
        for i in range(sides):
            j = (i + 1) % sides
            self.poly([ring0[i], ring0[j], ring1[j], ring1[i]], color, mat)
        if cap:
            self.poly(ring1, color, mat)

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
    P = {"smoke": dict(Height=30.0, Spread=2.0, Speed=0.065, Count=22, Size=0.85),
         "heavy": dict(Height=30.0, Spread=2.4, Speed=0.05, Count=26, Size=1.05),
         "fire": dict(Height=4.0, Spread=1.2, Speed=1.5, Count=10, Size=1.0),
         "embers": dict(Height=12.0, Spread=1.6, Speed=0.3, Count=18, Size=0.09)}[kind]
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

    # slow sideways sway so columns never look frozen
    sway = m("MULTIPLY", m("SINE", m("ADD", m("MULTIPLY", sec, 0.7), m("MULTIPLY", idx, 1.7))), m("MULTIPLY", phase, 0.9))
    if kind in ("smoke", "heavy"):
        spread = m("MULTIPLY", P["Spread"], m("ADD", 0.25, m("MULTIPLY", phase, 1.6)))
        wind = m("MULTIPLY", m("MULTIPLY", phase, phase), m("MULTIPLY", P["Height"], 0.35))
        L.new(m("ADD", m("ADD", m("MULTIPLY", rnd(1, -1, 1), spread), wind), m("MULTIPLY", sway, P["Spread"])), cxyz.inputs["X"])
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
        lo, hi = (M_SMOKE_D, M_SMOKE_L) if kind == "smoke" else (M_SMOKE_H, M_SMOKE_D)
        instancer(smooth.outputs[0], lo, m("LESS_THAN", phase, 0.35 if kind == "smoke" else 0.6), scale)
        instancer(smooth.outputs[0], hi, m("GREATER_THAN", phase, 0.3499 if kind == "smoke" else 0.5999), scale)
    elif kind == "embers":
        L.new(m("ADD", m("MULTIPLY", rnd(1, -1, 1), m("MULTIPLY", P["Spread"], m("ADD", 0.2, phase))),
                m("ADD", sway, m("MULTIPLY", phase, P["Height"] * 0.3))), cxyz.inputs["X"])
        L.new(m("MULTIPLY", rnd(2, -1, 1), m("MULTIPLY", P["Spread"], m("ADD", 0.2, phase))), cxyz.inputs["Y"])
        L.new(m("MULTIPLY", phase, P["Height"]), cxyz.inputs["Z"])
        cube = N.new("GeometryNodeMeshCube")
        cube.inputs["Size"].default_value = (1, 1, 1)
        instancer(cube.outputs[0], M_EMBER, None, m("MULTIPLY", P["Size"], m("SUBTRACT", 1.0, phase)))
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




def make_heli(seed):
    r = random.Random(seed)
    mb = MB()
    mb.box((0, 0, 0.45), (1.1, 2.6, 0.9), {"*": "mil_khaki", "top": "burnt", "s": "glass_dark"})
    mb.box((0, 2.1, 0.75), (0.3, 2.2, 0.3), "mil_khaki", rot=Euler((0.15, 0, r.uniform(-0.3, 0.3))))
    mb.box((0, 3.1, 1.05), (0.06, 0.4, 0.6), "mil_coyote_d")
    for a in (0.3, 1.9, 3.6):
        mb.box((math.cos(a) * 1.4, math.sin(a) * 1.4, 0.06), (2.8, 0.18, 0.04), "mil_black", rot=Euler((0, 0, a)))
    mb.box((0, 0, 0.98), (0.3, 0.3, 0.2), "mil_black")
    return mb.build(f"VEH_heli_{seed % 1000:03d}"), dict(w=1.6, d=4.5, h=1.2)


def make_howitzer(seed):
    mb = MB()
    mb.box((0, 0, 0.35), (0.9, 1.2, 0.3), "mil_coyote")
    mb.box((0, -1.2, 0.62), (0.14, 2.4, 0.14), "mil_coyote_d", rot=Euler((0.25, 0, 0)))
    mb.box((0, 0.2, 0.6), (0.9, 0.08, 0.55), "mil_khaki")
    for sx in (-0.5, 0.5):
        mb.box((sx, 0.1, 0.25), (0.12, 0.5, 0.5), "tire")
        mb.box((sx * 0.6, 1.2, 0.08), (0.1, 1.6, 0.1), "mil_coyote_d", rot=Euler((0, 0, sx * 0.5)))
    return mb.build("VEH_howitzer"), dict(w=1.2, d=3.4, h=0.9)


def make_jeep(seed):
    r = random.Random(seed)
    mb = MB()
    burnt = r.random() < 0.5
    mb.box((0, 0, 0.42), (1.0, 2.0, 0.42), {"*": "burnt" if burnt else "mil_tan", "top": "mil_coyote" if not burnt else "rust"})
    mb.box((0, -0.25, 0.8), (0.9, 0.06, 0.35), "glass_dark")
    for sx in (-0.5, 0.5):
        for sy in (-0.65, 0.65):
            mb.box((sx, sy, 0.2), (0.14, 0.4, 0.4), "tire")
    return mb.build(f"VEH_jeep_{seed % 1000:03d}"), dict(w=1.1, d=2.1, h=0.9)


def make_drums():
    mb = MB()
    for (x, y, c) in ((0, 0, "metal_green"), (0.42, 0.05, "rust"), (0.2, 0.4, "metal_green"), (-0.3, 0.35, "mil_coyote")):
        mb.cyl((x, y, 0), 0.19, 0.5, 6, c)
    mb.cyl((0.75, -0.3, 0.19), 0.19, 0.0001, 6, "rust", cap=True)
    return mb.build("PROP_drums"), dict(w=1.2, d=1.0, h=0.5)


def make_slab_debris(seed, R):
    """Collapsed floor slabs leaning on each other + chunks: debris field for collapsed towers."""
    r = random.Random(seed)
    mb = MB()
    for _ in range(int(4 + R * 1.5)):
        a = r.uniform(0, 2 * math.pi)
        d = R * 0.7 * math.sqrt(r.random())
        mb.box((math.cos(a) * d, math.sin(a) * d, r.uniform(0.2, R * 0.25)), (r.uniform(1.5, 3.0), r.uniform(1.0, 2.2), 0.18),
               r.choice(["slab", "concrete_l", "concrete_p"]), rot=Euler((r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), r.uniform(0, 3.1))), skip=())
    for _ in range(int(20 + R * 8)):
        a = r.uniform(0, 2 * math.pi)
        d = R * math.sqrt(r.random())
        hgt = (1 - d / R) * R * 0.3
        sz = r.uniform(0.3, 1.0)
        mb.box((math.cos(a) * d, math.sin(a) * d, hgt * 0.7), (sz, sz * r.uniform(0.6, 1.2), sz * 0.5),
               r.choice(["rubble", "rubble", "rubble_dark", "concrete_l", "interior", "glass_dark"]),
               rot=Euler((r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4), r.uniform(0, math.pi))))
    for _ in range(int(R * 2.5)):
        a = r.uniform(0, 2 * math.pi)
        d = R * 0.6 * math.sqrt(r.random())
        mb.box((math.cos(a) * d, math.sin(a) * d, 0.4), (0.04, 0.04, 0.9), "rebar",
               rot=Euler((r.uniform(-0.7, 0.7), r.uniform(-0.7, 0.7), 0)))
    return mb.build(f"DEB_slabs_{seed % 1000:03d}"), dict(r=R, h=R * 0.35)
