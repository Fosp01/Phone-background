"""
Military RTS - Main Island v2 (compact city, taller detailed buildings) - Blender generator

    python build_main_island_v2.py <output_dir>

Writes <out>/blender/main_island_v2.blend plus layout/nav data in <out>/exports_v2/.
Units: 1 Blender unit = 1 Roblox stud, Z up. Player = 5.5 studs, troop = 1 stud, floor = 1 stud.
Nothing here touches Roblox Studio: this is the Blender review stage.
"""
import os
import sys
import json
import math
import random
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector, Euler  # noqa: E402

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out")
EXP = os.path.join(OUT, "exports_v2")
for d in ("blender", "exports_v2", "renders_v2"):
    os.makedirs(os.path.join(OUT, d), exist_ok=True)
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "NONE"

import rtslib as R  # noqa: E402
R.OUT = OUT
os.makedirs(os.path.join(OUT, "exports"), exist_ok=True)
R.init(OUT)
from rtslib import MB, BOX_QUADS, SIDES  # noqa: E402

rng = random.Random(77)

# ---------------------------------------------------------------------------
# Collections
# ---------------------------------------------------------------------------
def coll(name, parent=None, hide_render=False):
    c = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    c.hide_render = hide_render
    return c


C_MAIN = coll("MAIN_ISLAND")
C_TERRAIN = coll("Terrain", C_MAIN)
C_ROADS = coll("Roads_Sidewalks_Canal", C_MAIN)
C_BLD = coll("Buildings", C_MAIN)
C_BLD_D = {d: coll(f"Buildings_{d}", C_BLD) for d in ("Downtown", "Midtown", "Residential", "OldTown", "Industrial", "Landmarks")}
C_VEH = coll("Vehicles_Wrecks", C_MAIN)
C_BAR = coll("Barricades_Military", C_MAIN)
C_DEB = coll("Debris_Craters", C_MAIN)
C_PROP = coll("Street_Props_Trees", C_MAIN)
C_FX = coll("FX_Animated", C_MAIN)
C_FIRE = coll("FX_Fire", C_FX)
C_SMOKE = coll("FX_Smoke", C_FX)
C_EMBER = coll("FX_Embers", C_FX)
C_NAV = coll("NAV_TroopBlockers (troops only)", C_MAIN, hide_render=True)
C_ISL = coll("PLAYER_ISLANDS")
C_WORLD = coll("WORLD_Water")
C_REF = coll("SCALE_Reference")

LAYOUT = {"units": "studs", "up": "Blender Z (Roblox Y)", "buildings": [], "instances": [],
          "fx": {"fire": [], "smoke": [], "embers": []}}
BLOCKERS = []
STATS = {"buildings": 0, "by_damage": [0, 0, 0, 0], "tallest": 0.0}


def place(me, col, x, y, z=0.0, rz=0.0, rx=0.0, ry=0.0, scale=1.0, name=None):
    ob = bpy.data.objects.new(name or me.name, me)
    ob.location = (x, y, z)
    ob.rotation_euler = (rx, ry, rz)
    if scale != 1.0:
        ob.scale = (scale, scale, scale)
    col.objects.link(ob)
    LAYOUT["instances"].append({"mesh": me.name, "col": col.name, "pos": [round(x, 2), round(y, 2), round(z, 2)],
                                "rot": [round(math.degrees(rx), 1), round(math.degrees(ry), 1), round(math.degrees(rz), 1)],
                                "scale": scale})
    return ob


def block_rect(kind, x, y, w, d, rz=0.0, inflate=0.5, cost=255, h=2.0):
    BLOCKERS.append(dict(shape="rect", kind=kind, x=x, y=y, w=w + 2 * inflate, d=d + 2 * inflate, rz=rz, cost=cost, h=h))


def block_circle(kind, x, y, r, cost=255, h=1.0):
    BLOCKERS.append(dict(shape="circle", kind=kind, x=x, y=y, r=r, cost=cost, h=h))


# ---------------------------------------------------------------------------
# Building generator v2
#   cells: 0 = gone, 1 = solid floor bay, 2 = exposed skeleton (slab + columns)
#   design mask = the intact architecture (setbacks, podium); damage only removes from it.
# ---------------------------------------------------------------------------
STYLES = {
    "glass": dict(win="curtain", walls=["glass_blue", "glass_teal", "glass_bronze", "glass_dark"], trim=["mullion", "spandrel"],
                  roof="roof_flat", cw=1.6, fh=1.0, crown="glass", tall=True),
    "deco": dict(win="punched_tall", walls=["sandstone", "stone", "granite"], trim=["trim_white", "sandstone"],
                 roof="roof_flat", cw=1.6, fh=1.0, crown="deco", cornice=True, string=True, tall=True),
    "ribbon": dict(win="ribbon", walls=["concrete_p", "office_grey", "granite", "sandstone"], trim=["glass_dark", "glass_blue", "glass_teal"],
                   roof="roof_flat", cw=1.7, fh=1.0, crown="equip", tall=True),
    "highrise": dict(win="balcony", walls=["concrete_l", "concrete_p", "plaster_cream", "plaster_blue", "plaster_yellow"],
                     trim=["concrete_d"], roof="roof_flat", cw=1.6, fh=1.0, crown="res"),
    "hotel": dict(win="punched", walls=["plaster_salmon", "concrete_l", "spandrel", "sandstone"], trim=["concrete_d", "trim_white"],
                  roof="roof_flat", cw=1.6, fh=1.0, crown="equip", cornice=True),
    "brick": dict(win="punched", walls=["brick", "brick_dark"], trim=["trim_white", "sandstone"], roof="roof_tile",
                  cw=1.6, fh=1.05, pitched=True, cornice=True, string=True),
    "stone": dict(win="punched_tall", walls=["stone", "sandstone", "plaster_cream", "plaster_yellow"], trim=["trim_white"],
                  roof="slate", cw=1.6, fh=1.1, pitched=True, cornice=True, string=True),
    "warehouse": dict(win="band", walls=["metal_green", "metal_grey", "concrete_p"], trim=["metal_grey"], roof="roof_metal",
                      cw=2.0, fh=1.3),
}


def make_building(style, W, D, F, damage, seed, name):
    S = STYLES[style]
    r = random.Random(seed)
    cw, fh = S["cw"], S["fh"]
    cd = cw
    wall = r.choice(S["walls"])
    trim = r.choice(S["trim"])
    ox, oy = -W * cw / 2, -D * cd / 2

    design = np.ones((W, D, F), dtype=bool)
    # podium + setbacks for tall towers
    if S.get("tall") and F >= 16 and min(W, D) >= 6:
        podium = r.randint(3, 5) if r.random() < 0.6 else 0
        if podium:
            design[:, :, podium:] = False
            design[1:W - 1, 1:D - 1, podium:] = True
        tiers = [0.62, 0.84] if style == "deco" else ([0.72] if r.random() < 0.6 else [])
        inset = 1 if podium else 0
        for t in tiers:
            if min(W, D) - 2 * (inset + 1) < 3:
                break
            inset += 1
            h = int(F * t)
            design[:, :, h:] = False
            design[inset:W - inset, inset:D - inset, h:] = True
    g = design.astype(np.int8)
    tall = F >= 10

    def facade_cells():
        out = []
        for x, y, z in np.argwhere(design):
            if z < 1:
                continue
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < W and 0 <= ny < D) or not design[nx, ny, z]:
                    out.append((x, y, z))
                    break
        return out

    fc = facade_cells()
    # --- damage ---
    n_holes = {0: 0, 1: 3 + len(fc) // 40, 2: 2 + len(fc) // 60, 3: 1}[damage]
    for _ in range(n_holes):
        if not fc:
            break
        x, y, z = r.choice(fc)
        g[x, y, z] = 2 if r.random() < 0.5 else 0
        if r.random() < 0.5 and z + 1 < F and design[x, y, z + 1]:
            g[x, y, z + 1] = 0
    if damage == 2:
        mode = r.choice(["shear", "gouge", "gouge"] if tall else ["corner", "corner", "gouge"])
        if mode == "shear":
            h0 = int(F * r.uniform(0.45, 0.8))
            for x in range(W):
                for y in range(D):
                    top = h0 + r.randint(-2, 1)
                    g[x, y, max(1, top):] = 0
                    for z in range(max(1, top - 2), max(1, top)):
                        if design[x, y, z] and r.random() < 0.45:
                            g[x, y, z] = 2
        elif mode == "gouge":
            side = r.choice("swen")
            cz = r.uniform(0.3, 0.8) * F
            if side in "sn":
                cx, cy = r.uniform(0, W), (0 if side == "s" else D - 1)
            else:
                cx, cy = (0 if side == "w" else W - 1), r.uniform(0, D)
            rad = r.uniform(2.0, 3.6) * (1.3 if tall else 1.0)
            for x, y, z in np.argwhere(design):
                dd = math.sqrt((x - cx) ** 2 + (y - cy) ** 2 + ((z - cz) * 0.9) ** 2)
                if dd < rad:
                    g[x, y, z] = 0
                elif dd < rad + 1.2 and r.random() < 0.7:
                    g[x, y, z] = 2
        else:  # corner collapse
            left = r.random() < 0.5
            rad = r.uniform(W * 0.5, W * 0.95)
            for x in range(W):
                dx = x if left else W - 1 - x
                if dx < rad:
                    keep = int(F * dx / rad) + (1 if r.random() < 0.3 else 0)
                    for y in range(D):
                        k2 = max(0, keep - (1 if r.random() < 0.3 else 0))
                        g[x, y, k2:] = 0
                        if 0 < k2 < F and design[x, y, k2] and r.random() < 0.5:
                            g[x, y, k2] = 2
    elif damage == 3:
        cap = max(2, int(F * (0.3 if tall else 0.5)))
        for x in range(W):
            for y in range(D):
                h = r.randint(0, cap) if r.random() < 0.9 else r.randint(cap, max(cap, int(F * 0.6)))
                g[x, y, h:] = 0
                if 0 < h < F and design[x, y, h] and r.random() < 0.55:
                    g[x, y, h] = 2
    if not tall:  # masonry falls, steel frames can hang
        for z in range(1, F):
            g[:, :, z] = np.where(g[:, :, z - 1] > 0, g[:, :, z], 0)

    mb = MB()
    runs = {}      # merged wall/roof faces
    deco = {}      # merged facade decoration runs
    fire_pts = []

    def key_idx(face, x, y):
        return (x, y) if face in ("e", "w") else (y, x)

    def add_run(store, face, x, y, z, tag):
        fixed, idx = key_idx(face, x, y)
        store.setdefault((face, fixed, z, tag), []).append(idx)

    def state(x, y, z):
        if not (0 <= x < W and 0 <= y < D and 0 <= z < F):
            return -1
        if not design[x, y, z]:
            return -1
        return int(g[x, y, z])

    entrance_x = W // 2
    for x, y, z in np.argwhere(g > 0):
        st = int(g[x, y, z])
        x0, y0, z0 = ox + x * cw, oy + y * cd, z * fh
        x1, y1, z1 = x0 + cw, y0 + cd, z0 + fh
        if st == 2:  # skeleton: floor slab + a couple of columns
            mb.box(((x0 + x1) / 2, (y0 + y1) / 2, z0 + 0.08), (cw, cd, 0.16), "slab", skip=())
            for (px, py) in ((x0 + 0.1, y0 + 0.1), (x1 - 0.1, y0 + 0.1), (x0 + 0.1, y1 - 0.1), (x1 - 0.1, y1 - 0.1)):
                if r.random() < 0.35:
                    hh = fh * r.uniform(0.5, 1.0)
                    mb.box((px, py, z0 + hh / 2), (0.16, 0.16, hh), "concrete_p")
            if damage >= 2 and r.random() < 0.06:
                fire_pts.append(((x0 + x1) / 2, (y0 + y1) / 2, z0 + 0.16))
            continue
        for face, (dx, dy, dz) in (("w", (-1, 0, 0)), ("e", (1, 0, 0)), ("s", (0, -1, 0)), ("n", (0, 1, 0)),
                                   ("top", (0, 0, 1)), ("bottom", (0, 0, -1))):
            nb = state(x + dx, y + dy, z + dz)
            if nb == 1:
                continue
            if face == "bottom" and z == 0:
                continue
            exterior = nb == -1
            if face == "top":
                if exterior and S.get("pitched") and z == F - 1:
                    continue
                col = S["roof"] if exterior else "slab"
                if not exterior and nb == 0 and r.random() < 0.25:
                    for _ in range(r.randint(1, 3)):
                        L = r.uniform(0.3, 0.7)
                        mb.box((r.uniform(x0 + 0.1, x1 - 0.1), r.uniform(y0 + 0.1, y1 - 0.1), z1 + L / 2 - 0.05),
                               (0.04, 0.04, L), "rebar", rot=Euler((r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), 0)))
                    if damage >= 2 and r.random() < 0.12:
                        fire_pts.append(((x0 + x1) / 2, (y0 + y1) / 2, z1))
                runs.setdefault(("top", y, z, col), []).append(x)
                continue
            if face == "bottom":
                runs.setdefault(("bottom", y, z, "concrete_d" if exterior else "interior"), []).append(x)
                continue
            col = wall if exterior else ("interior" if nb == 0 else "interior_dark")
            add_run(runs, face, x, y, z, col)
            if not exterior:
                continue

            # ---------------- facade details ----------------
            nrm, u = (Vector(t) for t in SIDES[face])
            v = Vector((0, 0, 1))
            if face in ("s", "n"):
                c = Vector(((x0 + x1) / 2, y0 if face == "s" else y1, (z0 + z1) / 2))
            else:
                c = Vector((x0 if face == "w" else x1, (y0 + y1) / 2, (z0 + z1) / 2))
            off = nrm * 0.014
            hw = cw / 2
            top_of_column = state(x, y, z + 1) == -1
            if top_of_column and not S.get("pitched"):
                add_run(deco, face, x, y, z, ("parapet", wall))
            if top_of_column and S.get("cornice"):
                add_run(deco, face, x, y, z, ("cornice", trim))
            if S.get("string") and z == 1:
                add_run(deco, face, x, y, z, ("floorline", trim))
            broken = damage >= 1 and r.random() < 0.1 * damage
            burning = damage >= 2 and r.random() < 0.025

            if z == 0:
                if S["win"] == "band":
                    if face == "s" and x % 2 == 0:
                        mb.rect(c + off - v * fh * 0.15, u, v, hw * 0.75, fh * 0.35, "metal_grey")
                    continue
                if face == "s" and x == entrance_x:
                    mb.rect(c + off - v * fh * 0.12, u, v, hw * 0.7, fh * 0.38, "lobby_glass")
                    mb.rect(c + off * 1.3 - v * fh * 0.2, u, v, hw * 0.25, fh * 0.3, "door")
                    continue
                mb.rect(c + off - v * fh * 0.04, u, v, hw * 0.86, fh * 0.34, "burnt" if broken else "lobby_glass")
                continue

            win = S["win"]
            glass = "burnt" if broken else ("fire_window" if burning else None)
            if win == "curtain":
                if glass:
                    mb.rect(c + off, u, v, hw * 0.9, fh * 0.42, glass)
                mb.rect(c + off + u * hw, u, v, 0.035, fh * 0.5, trim)   # mullion
                add_run(deco, face, x, y, z, ("floorline", trim))
            elif win == "ribbon":
                add_run(deco, face, x, y, z, ("ribbon", trim))
                if glass:
                    mb.rect(c + off * 1.4 + v * fh * 0.05, u, v, hw * 0.7, fh * 0.2, glass)
            elif win == "band":
                if z == F - 1:
                    add_run(deco, face, x, y, z, ("ribbon", "window"))
            else:
                tallwin = win == "punched_tall"
                ww, wh = (0.34, 0.36) if tallwin else (0.42, 0.28)
                mb.rect(c + off + v * fh * 0.04, u, v, hw * ww * 2, fh * wh, glass or "window")
                mb.rect(c + off * 2.2 - v * fh * (wh - 0.02), u, v, hw * ww * 2.3, 0.035, trim)  # sill
                if tallwin:
                    mb.rect(c + off * 2.2 + v * fh * (wh + 0.1), u, v, hw * ww * 2.3, 0.05, trim)  # lintel
                if broken:
                    mb.rect(c + nrm * 0.008 + v * fh * 0.36, u, v, hw * 0.7, fh * 0.2, "scorch")
                if win == "balcony" and face in ("s", "n") and (x + z) % 2 == 0:
                    mb.box(c + nrm * 0.22 - v * fh * 0.46, (cw * 0.86, 0.42, 0.06), "concrete_d")
                    mb.rect(c + nrm * 0.43 - v * fh * 0.3, u, v, hw * 0.86, 0.12, trim)

    # ---- emit merged runs ----
    def run_extent(face, fixed, z, a, b):
        z0, z1 = z * fh, (z + 1) * fh
        if face in ("e", "w"):
            xa = ox + fixed * cw
            return xa, xa + cw, oy + a * cd, oy + (b + 1) * cd, z0, z1
        if face in ("top", "bottom"):
            ya = oy + fixed * cd
            return ox + a * cw, ox + (b + 1) * cw, ya, ya + cd, z0, z1
        ya = oy + fixed * cd
        return ox + a * cw, ox + (b + 1) * cw, ya, ya + cd, z0, z1

    def merged(store):
        for key, idxs in store.items():
            idxs = sorted(set(idxs))
            start = prev = idxs[0]
            for i in idxs[1:] + [None]:
                if i is not None and i == prev + 1:
                    prev = i
                    continue
                yield key, start, prev
                if i is not None:
                    start = prev = i

    for (face, fixed, z, col), a, b in merged(runs):
        xa, xb, ya, yb, z0, z1 = run_extent(face, fixed, z, a, b)
        P = [Vector(p) for p in ((xa, ya, z0), (xb, ya, z0), (xb, yb, z0), (xa, yb, z0),
                                 (xa, ya, z1), (xb, ya, z1), (xb, yb, z1), (xa, yb, z1))]
        mb.poly([P[k] for k in BOX_QUADS[face]], col)

    for (face, fixed, z, tag), a, b in merged(deco):
        kind, col = tag
        xa, xb, ya, yb, z0, z1 = run_extent(face, fixed, z, a, b)
        nrm, u = (Vector(t) for t in SIDES[face])
        v = Vector((0, 0, 1))
        if face == "s":
            c = Vector(((xa + xb) / 2, ya, (z0 + z1) / 2)); L = xb - xa
        elif face == "n":
            c = Vector(((xa + xb) / 2, yb, (z0 + z1) / 2)); L = xb - xa
        elif face == "w":
            c = Vector((xa, (ya + yb) / 2, (z0 + z1) / 2)); L = yb - ya
        else:
            c = Vector((xb, (ya + yb) / 2, (z0 + z1) / 2)); L = yb - ya
        along_x = face in ("s", "n")
        if kind == "ribbon":
            mb.rect(c + nrm * 0.014 + v * fh * 0.05, u, v, L / 2, fh * 0.32, col)
        elif kind == "floorline":
            mb.rect(c + nrm * 0.02 - v * (fh / 2 - 0.05), u, v, L / 2, 0.05, col)
        elif kind == "cornice":
            mb.box(c + nrm * 0.1 + v * (fh / 2 - 0.08), (L + 0.2, 0.2, 0.16) if along_x else (0.2, L + 0.2, 0.16), col)
        elif kind == "parapet":
            mb.box(c - nrm * 0.06 + v * (fh / 2 + 0.14), (L, 0.12, 0.28) if along_x else (0.12, L, 0.28), col)

    # ---- roofs and crowns ----
    top_design = [(x, y) for x in range(W) for y in range(D) if design[x, y, F - 1]]
    xs_ = [p[0] for p in top_design]
    ys_ = [p[1] for p in top_design]
    tx0, tx1 = ox + min(xs_) * cw, ox + (max(xs_) + 1) * cw
    ty0, ty1 = oy + min(ys_) * cd, oy + (max(ys_) + 1) * cd
    tcx, tcy = (tx0 + tx1) / 2, (ty0 + ty1) / 2
    tw, td = tx1 - tx0, ty1 - ty0
    roof_z = F * fh
    top_intact = all(g[x, y, F - 1] == 1 for x, y in top_design)
    height = roof_z
    crown = S.get("crown")
    if top_intact and not S.get("pitched"):
        if crown == "glass":
            mb.box((tcx, tcy, roof_z + 0.7), (tw * 0.55, td * 0.55, 1.4), {"*": "mullion", "top": "roof_flat"})
            if r.random() < 0.45:
                mb.box((tcx, tcy, roof_z + 1.45), (min(tw, td) * 0.5, min(tw, td) * 0.5, 0.1), "helipad", skip=())
                hz = roof_z + 1.51
                for (a, b2, cc, dd) in ((-0.5, -0.6, -0.35, 0.6), (0.35, -0.6, 0.5, 0.6), (-0.35, -0.08, 0.35, 0.08)):
                    mb.poly([Vector((tcx + a, tcy + b2, hz)), Vector((tcx + cc, tcy + b2, hz)),
                             Vector((tcx + cc, tcy + dd, hz)), Vector((tcx + a, tcy + dd, hz))], "trim_white")
                height += 1.5
            else:
                mh = r.uniform(4, 8)
                mb.box((tcx, tcy, roof_z + 1.4 + mh / 2), (0.14, 0.14, mh), "metal")
                mb.box((tcx, tcy, roof_z + 1.4 + mh), (0.22, 0.22, 0.22), "warn_red")
                height += 1.4 + mh
        elif crown == "deco":
            sw, sd, z = tw * 0.8, td * 0.8, roof_z
            for _ in range(3):
                mb.box((tcx, tcy, z + 0.6), (sw, sd, 1.2), {"*": wall, "top": "roof_flat"})
                z += 1.2
                sw, sd = sw * 0.72, sd * 0.72
            sp = r.uniform(3, 6)
            mb.cone((tcx, tcy, z), min(sw, sd) * 0.6, sp, 4, r.choice(["copper", "sandstone", "metal"]))
            height = z + sp
        elif crown in ("equip", "res"):
            for _ in range(r.randint(2, 4)):
                s_ = r.uniform(0.5, 1.2)
                mb.box((r.uniform(tx0 + 1, tx1 - 1), r.uniform(ty0 + 1, ty1 - 1), roof_z + s_ * 0.35), (s_, s_ * 1.3, s_ * 0.7), "metal")
            if crown == "res":
                mb.box((tcx, tcy, roof_z + 0.6), (2.2, 1.8, 1.2), wall)
                mb.cyl((tx0 + 1.4, ty1 - 1.4, roof_z), 0.7, 1.0, 8, "concrete_d")
                mb.cyl((tx0 + 1.4, ty1 - 1.4, roof_z + 1.0), 0.75, 0.25, 8, "roof_flat")
            height += 1.3
    if S.get("pitched") and top_intact:
        rh = 1.2 if style == "brick" else 1.5
        along_x = tw >= td
        ov = 0.15
        xa, xb, ya, yb = tx0 - ov, tx1 + ov, ty0 - ov, ty1 + ov
        if along_x:
            r0, r1 = Vector((xa, tcy, roof_z + rh)), Vector((xb, tcy, roof_z + rh))
            mb.poly([Vector((xa, ya, roof_z)), Vector((xb, ya, roof_z)), r1, r0], S["roof"])
            mb.poly([Vector((xb, yb, roof_z)), Vector((xa, yb, roof_z)), r0, r1], S["roof"])
            mb.tri(Vector((xa, yb, roof_z)), Vector((xa, ya, roof_z)), r0, wall)
            mb.tri(Vector((xb, ya, roof_z)), Vector((xb, yb, roof_z)), r1, wall)
        else:
            r0, r1 = Vector((tcx, ya, roof_z + rh)), Vector((tcx, yb, roof_z + rh))
            mb.poly([Vector((xb, ya, roof_z)), Vector((xb, yb, roof_z)), r1, r0], S["roof"])
            mb.poly([Vector((xa, yb, roof_z)), Vector((xa, ya, roof_z)), r0, r1], S["roof"])
            mb.tri(Vector((xa, ya, roof_z)), Vector((xb, ya, roof_z)), r0, wall)
            mb.tri(Vector((xb, yb, roof_z)), Vector((xa, yb, roof_z)), r1, wall)
        for _ in range(r.randint(1, 2)):
            mb.box((r.uniform(tx0 + 0.6, tx1 - 0.6), r.uniform(ty0 + 0.6, ty1 - 0.6), roof_z + rh * 0.7), (0.35, 0.35, rh * 1.2), "brick_dark")
        height += rh
    # entrance canopy
    if F >= 3 and S["win"] != "band":
        mb.box((ox + (entrance_x + 0.5) * cw, oy - 0.4, fh * 0.82), (cw * 1.7, 0.8, 0.1), "canopy", skip=())

    # ---- rubble & debris ----
    lost = int(design.sum() - (g > 0).sum())
    spill = 0.0
    if damage >= 1:
        cols = [(x, y) for x in range(W) for y in range(D) if design[x, y, :].sum() > (g[x, y, :] > 0).sum()]
        if cols:
            spill = {1: 0.8, 2: 2.0, 3: 3.0}[damage]
            n = min(90, int(lost * 0.12) + {1: 4, 2: 14, 3: 24}[damage])
            for _ in range(n):
                x, y = r.choice(cols)
                px, py = ox + (x + r.random()) * cw, oy + (y + r.random()) * cd
                if x == 0: px -= r.random() * spill
                if x == W - 1: px += r.random() * spill
                if y == 0: py -= r.random() * spill
                if y == D - 1: py += r.random() * spill
                sz = r.uniform(0.3, 1.1)
                mb.box((px, py, sz * 0.15), (sz, sz * r.uniform(0.6, 1.3), sz * 0.45),
                       r.choice([wall, "rubble", "rubble", "rubble_dark", "interior", "slab"]),
                       rot=Euler((r.uniform(-0.35, 0.35), r.uniform(-0.35, 0.35), r.uniform(0, math.pi))))
            if damage >= 2:
                for _ in range(r.randint(3, 7) * damage):
                    x, y = r.choice(cols)
                    mb.box((ox + (x + 0.5) * cw + r.uniform(-1, 1), oy + (y + 0.5) * cd + r.uniform(-1, 1), r.uniform(0.2, 1.0)),
                           (r.uniform(1.4, 2.8), r.uniform(1.0, 2.0), 0.16), r.choice(["slab", "concrete_l", wall]),
                           rot=Euler((r.uniform(-0.7, 0.7), r.uniform(-0.7, 0.7), r.uniform(0, 3.1))), skip=())
    rng_fire = fire_pts[:]
    r.shuffle(rng_fire)
    me = mb.build(name)
    return me, dict(style=style, damage=damage, w=W * cw, d=D * cd, h=height, floors=F, spill=spill,
                    fire=rng_fire[:4], tris=mb.tris)


# ---------------------------------------------------------------------------
# World layout (compact)
# ---------------------------------------------------------------------------
GROUND_Z = 2.0
RZ = GROUND_Z + 0.02
XS = [-150.0, -104.0, -56.0, 0.0, 56.0, 104.0, 150.0]
YS = [-140.0, -94.0, -48.0, 0.0, 48.0, 96.0, 140.0]
XW = [8, 7, 7, 10, 7, 7, 8]
YW = [8, 7, 7, 10, 7, 14, 8]          # YS[5] is the canal
CANAL_Y, CANAL_W = YS[5], YW[5]
SIDEWALK = 2.0
HARBOR_Y = -162.0
FRONT = lambda x, y: math.exp(-((x - 0.55 * y - 20) ** 2) / (2 * 45 ** 2))   # diagonal front line SW->NE


def intensity(x, y):
    core = math.exp(-(x * x + y * y) / (2 * 90 ** 2))
    return min(1.0, 0.15 + 0.65 * FRONT(x, y) + 0.3 * core)


def pick_damage(x, y, tall=False):
    t = intensity(x, y) + rng.uniform(-0.25, 0.25)
    if t < 0.32:
        return 0
    if t < 0.52:
        return 1
    if t < 0.75:
        return 2
    return 3


def island_outline(cx, cy, rx, ry, n, seed, exp=4.0, noise=6.0, harbor=None, harbor_half=0.0):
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
        if harbor is not None and y < harbor and abs(x - cx) < harbor_half:
            y = harbor
        pts.append((x, y))
    return pts


def island_mesh(name, outline, cx, cy, top_col, col, wall_pred=None):
    mb = MB()
    mb.poly([Vector((x, y, GROUND_Z)) for x, y in outline], top_col)
    prev = [Vector((x, y, GROUND_Z)) for x, y in outline]
    for off, z, cname in ((5.0, 0.5, "sand"), (14.0, -5.0, "seabed")):
        cur = []
        for (x, y) in outline:
            d = Vector((x - cx, y - cy, 0))
            if d.length:
                d.normalize()
            wall = wall_pred and wall_pred(x, y)
            o = off * (0.05 if wall else 1.0)
            cur.append(Vector((x + d.x * o, y + d.y * o, (z - 1.5) if wall else z)))
        n = len(outline)
        for i in range(n):
            j = (i + 1) % n
            wall = wall_pred and wall_pred(*outline[i])
            mb.poly([prev[j], prev[i], cur[i], cur[j]], "quay" if wall else cname)
        prev = cur
    ob = bpy.data.objects.new(name, mb.build(name))
    col.objects.link(ob)
    return ob


log("terrain + water")
MAIN_OUTLINE = island_outline(0, 0, 184, 178, 200, 11, noise=5, harbor=HARBOR_Y, harbor_half=125)
island_mesh("MainIsland_Ground", MAIN_OUTLINE, 0, 0, "grass_dead", C_TERRAIN,
            wall_pred=lambda x, y: y <= HARBOR_Y + 0.5 and abs(x) < 125)
sea = MB()
sea.poly([Vector((-1500, -1500, 0)), Vector((1500, -1500, 0)), Vector((1500, 1500, 0)), Vector((-1500, 1500, 0))], "seabed")
sea_ob = bpy.data.objects.new("Sea", sea.build("Sea", mats=(R.M_WATER,)))
C_WORLD.objects.link(sea_ob)

# ---------------------------------------------------------------------------
# Roads, sidewalks, canal, bridges
# ---------------------------------------------------------------------------
log("roads + canal")
road = MB()
ROAD_RECTS = []
ext_y0, ext_y1 = YS[0] - YW[0] / 2, YS[-1] + YW[-1] / 2
ext_x0, ext_x1 = XS[0] - XW[0] / 2, XS[-1] + XW[-1] / 2


def quad(mb, x0, y0, x1, y1, z, col):
    mb.poly([Vector((x0, y0, z)), Vector((x1, y0, z)), Vector((x1, y1, z)), Vector((x0, y1, z))], col)


for i, X in enumerate(XS):  # N-S roads (skip the canal band, bridges added below)
    w = XW[i]
    for (a, b) in ((ext_y0, CANAL_Y - CANAL_W / 2), (CANAL_Y + CANAL_W / 2, ext_y1)):
        quad(road, X - w / 2, a, X + w / 2, b, RZ, "asphalt")
        ROAD_RECTS.append((X - w / 2, a, X + w / 2, b))
for j, Y in enumerate(YS):
    if j == 5:
        continue
    w = YW[j]
    for i in range(len(XS) - 1):
        xa, xb = XS[i] + XW[i] / 2, XS[i + 1] - XW[i + 1] / 2
        quad(road, xa, Y - w / 2, xb, Y + w / 2, RZ, "asphalt")
        ROAD_RECTS.append((xa, Y - w / 2, xb, Y + w / 2))

MZ = RZ + 0.008
for i, X in enumerate(XS):  # lane markings
    if XW[i] < 8:
        continue
    t = ext_y0 + 3
    while t < ext_y1 - 3:
        if all(abs(t - Y) > YW[j] / 2 + 2 for j, Y in enumerate(YS)):
            quad(road, X - 0.08, t, X + 0.08, t + 1.4, MZ, "line_yellow")
        t += 3.5
for j, Y in enumerate(YS):
    if YW[j] < 8 or j == 5:
        continue
    t = ext_x0 + 3
    while t < ext_x1 - 3:
        if all(abs(t - X) > XW[i] / 2 + 2 for i, X in enumerate(XS)):
            quad(road, t, Y - 0.08, t + 1.4, Y + 0.08, MZ, "line_yellow")
        t += 3.5
for i, X in enumerate(XS):  # crosswalks
    for j, Y in enumerate(YS):
        if j == 5:
            continue
        for k in range(int(YW[j] / 0.7)):
            yy = Y - YW[j] / 2 + 0.35 + k * 0.7
            quad(road, X + XW[i] / 2 + 0.4, yy - 0.18, X + XW[i] / 2 + 1.8, yy + 0.18, MZ, "line_white")
for _ in range(500):  # cracks / patches
    x0, y0, x1, y1 = rng.choice(ROAD_RECTS)
    x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
    s = rng.uniform(0.8, 3.0)
    a = rng.uniform(0, math.pi)
    u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    c = Vector((x, y, MZ - 0.003))
    th = s / 3 if rng.random() < 0.35 else 0.05
    road.poly([c - u * s / 2 - v * th, c + u * s / 2 - v * th, c + u * s / 2 + v * th, c - u * s / 2 + v * th],
              "asphalt_patch" if th > 0.1 else "asphalt_crack")

# canal: water band + quay walls, ends at the coast on both sides
coast_x = [x for x, y in MAIN_OUTLINE if abs(y - CANAL_Y) < 12]
cx0, cx1 = min(coast_x) - 4, max(coast_x) + 4
quad(road, cx0, CANAL_Y - CANAL_W / 2 + 0.6, cx1, CANAL_Y + CANAL_W / 2 - 0.6, GROUND_Z + 0.03, "water_canal")
for sgn in (-1, 1):
    yq = CANAL_Y + sgn * (CANAL_W / 2 - 0.3)
    road.box(((cx0 + cx1) / 2, yq, GROUND_Z + 0.2), (cx1 - cx0, 0.6, 0.4), {"*": "quay", "top": "concrete_l"})
BRIDGES = [(XS[1], "broken"), (XS[3], "ok"), (XS[5], "ok"), (XS[2], "ok")]
for bx, state_ in BRIDGES:
    w = XW[XS.index(bx)] + 1.5
    if state_ == "ok":
        road.box((bx, CANAL_Y, GROUND_Z + 0.15), (w, CANAL_W + 1.0, 0.3), {"*": "concrete_d", "top": "asphalt"}, skip=())
        for sx in (-1, 1):
            road.box((bx + sx * (w / 2 - 0.1), CANAL_Y, GROUND_Z + 0.55), (0.2, CANAL_W + 1.0, 0.5), "concrete_l")
        ROAD_RECTS.append((bx - w / 2 + 0.5, CANAL_Y - CANAL_W / 2, bx + w / 2 - 0.5, CANAL_Y + CANAL_W / 2))
    else:  # collapsed span: two halves tilted into the canal
        for sgn in (-1, 1):
            road.box((bx, CANAL_Y + sgn * 3.6, GROUND_Z - 0.3), (w, 5.5, 0.3), {"*": "concrete_d", "top": "asphalt"},
                     rot=Euler((sgn * 0.32, 0, 0)), skip=())
        block_rect("bridge_down", bx, CANAL_Y, w, CANAL_W + 2, 0, inflate=0)

# block grounds + sidewalks
BLOCKS = {}
for i in range(6):
    for j in range(6):
        x0, x1 = XS[i] + XW[i] / 2, XS[i + 1] - XW[i + 1] / 2
        y0, y1 = YS[j] + YW[j] / 2, YS[j + 1] - YW[j + 1] / 2
        BLOCKS[(i, j)] = (x0, y0, x1, y1)
DISTRICT = {}
for (i, j) in BLOCKS:
    if j == 5:
        d = "OldTown"
    elif j == 0 and 1 <= i <= 4:
        d = "Industrial"
    elif i in (2, 3) and j in (2, 3):
        d = "Downtown"
    elif 1 <= i <= 4 and 1 <= j <= 4:
        d = "Midtown"
    else:
        d = "Residential"
    DISTRICT[(i, j)] = d
SPECIAL = {(1, 3): "plaza", (0, 2): "park", (5, 1): "military", (4, 1): "rubble", (2, 5): "church", (4, 4): "park"}
GROUND_COL = {"Downtown": "plaza", "Midtown": "courtyard", "Residential": "courtyard", "OldTown": "courtyard",
              "Industrial": "industrial"}
for k, (x0, y0, x1, y1) in BLOCKS.items():
    sp = SPECIAL.get(k)
    gcol = {"park": "grass_dead", "plaza": "plaza", "military": "ground", "rubble": "courtyard", "church": "plaza"}.get(sp, GROUND_COL[DISTRICT[k]])
    quad(road, x0, y0, x1, y1, GROUND_Z + 0.015, gcol)
    s = SIDEWALK
    for (a, b, c, d) in ((x0, y0, x1, y0 + s), (x0, y1 - s, x1, y1), (x0, y0 + s, x0 + s, y1 - s), (x1 - s, y0 + s, x1, y1 - s)):
        road.box(((a + c) / 2, (b + d) / 2, GROUND_Z + 0.06), (c - a, d - b, 0.12), {"*": "curb", "top": "sidewalk"})
road_ob = bpy.data.objects.new("Roads_Sidewalks_Canal", road.build("Roads_Sidewalks_Canal"))
C_ROADS.objects.link(road_ob)

# ---------------------------------------------------------------------------
# Lots and buildings
# ---------------------------------------------------------------------------
LOT_RULES = {  # (min lot, max lot, styles with weights, floors range)
    "Downtown": (13, 22, [("glass", 6), ("deco", 4), ("ribbon", 2)], (24, 40)),
    "Midtown": (10, 17, [("ribbon", 2), ("highrise", 3), ("hotel", 3), ("glass", 2)], (10, 22)),
    "Residential": (9, 18, [("highrise", 5), ("hotel", 1), ("brick", 1)], (7, 13)),
    "OldTown": (6, 11, [("brick", 5), ("stone", 4)], (4, 7)),
    "Industrial": (12, 24, [("warehouse", 1)], (1, 2)),
}


def weighted(choices):
    tot = sum(w for _, w in choices)
    t = rng.uniform(0, tot)
    for k, w in choices:
        t -= w
        if t <= 0:
            return k
    return choices[-1][0]


def split_lots(rect, mn, mx):
    x0, y0, x1, y1 = rect
    w, d = x1 - x0, y1 - y0
    if w <= mx and d <= mx:
        return [rect]
    if w >= d:
        cut = x0 + w * rng.uniform(0.38, 0.62)
        if cut - x0 < mn or x1 - cut < mn:
            return [rect]
        return split_lots((x0, y0, cut, y1), mn, mx) + split_lots((cut, y0, x1, y1), mn, mx)
    cut = y0 + d * rng.uniform(0.38, 0.62)
    if cut - y0 < mn or y1 - cut < mn:
        return [rect]
    return split_lots((x0, y0, x1, cut), mn, mx) + split_lots((x0, cut, x1, y1), mn, mx)


FIRE_PTS = []
bld_index = 0


def add_building(style, lx0, ly0, lx1, ly1, F, district, front, dmg=None, col=None, name_hint=""):
    """Fit a building into a lot. front = which lot side faces the main street ('s','n','w','e')."""
    global bld_index
    S = STYLES[style]
    rz = {"s": 0.0, "n": math.pi, "w": -math.pi / 2, "e": math.pi / 2}[front]
    lw, ld = lx1 - lx0, ly1 - ly0
    if front in ("w", "e"):
        lw, ld = ld, lw
    W = max(3, int((lw - 1.0) / S["cw"]))
    D = max(3, int((ld - 1.0) / S["cw"]))
    cx, cy = (lx0 + lx1) / 2, (ly0 + ly1) / 2
    d = pick_damage(cx, cy) if dmg is None else dmg
    if dmg is None and district == "Downtown":   # keep a skyline: mostly standing, some sheared / gouged
        d = rng.choices([0, 1, 2, 3], weights=[35, 30, 30, 5])[0]
    bld_index += 1
    me, info = make_building(style, W, D, F, d, rng.randint(0, 10 ** 7), f"BLD_{district}_{style}_{bld_index:03d}{name_hint}")
    place(me, col or C_BLD_D[district], cx, cy, GROUND_Z + 0.12, rz)
    STATS["buildings"] += 1
    STATS["by_damage"][d] += 1
    STATS["tallest"] = max(STATS["tallest"], info["h"])
    block_rect("building", cx, cy, info["w"], info["d"], rz, inflate=0.5, h=min(6, info["h"]))
    if info["spill"]:
        block_rect("rubble_spill", cx, cy, info["w"] + 2 * info["spill"], info["d"] + 2 * info["spill"], rz, inflate=0.2, cost=30)
    c, s = math.cos(rz), math.sin(rz)
    for (fx, fy, fz) in info["fire"]:
        FIRE_PTS.append((cx + fx * c - fy * s, cy + fx * s + fy * c, GROUND_Z + 0.12 + fz, d))
    if d >= 2 and rng.random() < 0.4:
        FIRE_PTS.append((cx, cy, GROUND_Z + 0.5, d))
    LAYOUT["buildings"].append({"mesh": me.name, "style": style, "damage": d, "floors": F, "height": round(info["h"], 1),
                                "pos": [round(cx, 2), round(cy, 2)], "rotZ": round(math.degrees(rz)), "tris": info["tris"]})
    return info


def lot_front(lot, block):
    x0, y0, x1, y1 = lot
    bx0, by0, bx1, by1 = block
    dists = {"s": y0 - by0, "n": by1 - y1, "w": x0 - bx0, "e": bx1 - x1}
    return min(dists, key=dists.get)


log("buildings")
for k in sorted(BLOCKS):
    x0, y0, x1, y1 = BLOCKS[k]
    inner = (x0 + SIDEWALK + 0.3, y0 + SIDEWALK + 0.3, x1 - SIDEWALK - 0.3, y1 - SIDEWALK - 0.3)
    district = DISTRICT[k]
    sp = SPECIAL.get(k)
    if sp:
        continue
    mn, mx, styles, (f0, f1) = LOT_RULES[district]
    for lot in split_lots(inner, mn, mx):
        lx0, ly0, lx1, ly1 = lot
        cx, cy = (lx0 + lx1) / 2, (ly0 + ly1) / 2
        roll = rng.random()
        if roll < 0.07 and district != "Industrial":       # razed lot
            me, info = R.make_slab_debris(rng.randint(0, 10 ** 6), min(lx1 - lx0, ly1 - ly0) * 0.4)
            place(me, C_DEB, cx, cy, GROUND_Z + 0.02, rng.uniform(0, 6.28))
            block_circle("rubble_field", cx, cy, info["r"] * 0.8)
            continue
        if roll < 0.12 and district in ("Midtown", "Residential"):  # parking lot with wrecks
            for _ in range(rng.randint(2, 5)):
                me, info = R.make_car(rng.randint(0, 10 ** 6))
                vx, vy = rng.uniform(lx0 + 1.5, lx1 - 1.5), rng.uniform(ly0 + 1.5, ly1 - 1.5)
                place(me, C_VEH, vx, vy, GROUND_Z + 0.02, rng.choice([0, math.pi]) + rng.uniform(-0.3, 0.3))
                block_rect("vehicle", vx, vy, info["w"], info["d"], 0, inflate=0.6)
            continue
        style = weighted(styles)
        dist_c = math.hypot(cx, cy)
        F = rng.randint(f0, f1)
        if district == "Downtown":
            F = int(F * (1.15 - dist_c / 260))
        add_building(style, lx0, ly0, lx1, ly1, max(1, F), district, lot_front(lot, inner))
log(f"buildings so far: {STATS['buildings']}")

# ---------------------------------------------------------------------------
# Prop kit
# ---------------------------------------------------------------------------
CARS = [R.make_car(rng.randint(0, 10 ** 6)) for _ in range(8)]
BUSES = [R.make_bus(rng.randint(0, 10 ** 6)) for _ in range(2)]
TANKS = [R.make_tank(rng.randint(0, 10 ** 6)) for _ in range(4)]
APCS = [R.make_apc(rng.randint(0, 10 ** 6)) for _ in range(3)]
TRUCKS = [R.make_truck(rng.randint(0, 10 ** 6)) for _ in range(3)]
JEEPS = [R.make_jeep(rng.randint(0, 10 ** 6)) for _ in range(2)]
HELI = R.make_heli(5)
HOWITZER = R.make_howitzer(6)
DRUMS = R.make_drums()
SANDBAG = R.make_sandbags()
SANDBAG_S = R.make_sandbags(1.5, 3, "BAR_sandbags_short")
JERSEY = R.make_jersey()
HEDGEHOG = R.make_hedgehog()
HESCO = R.make_hesco()
TENT = R.make_tent()
CRATES = R.make_crates()
CRATERS = [R.make_crater(rng.randint(0, 10 ** 6), r_) for r_ in (1.6, 2.4, 3.4, 4.6, 6.5)]
MOUNDS = [R.make_rubble_mound(rng.randint(0, 10 ** 6), r_) for r_ in (2.5, 3.5, 4.5)]
SLABS = [R.make_slab_debris(rng.randint(0, 10 ** 6), r_) for r_ in (4.0, 6.0, 8.0)]
LAMP, LAMP_BENT = R.make_lamp(False), R.make_lamp(True)
TREES = [R.make_tree(i, False) for i in range(3)] + [R.make_tree(10 + i, True) for i in range(3)]
CONTAINERS = [R.make_container(c) for c in ("container_red", "container_blue", "container_green", "container_tan")]
CRANE = R.make_crane()
VEH_SCALE = 1.25   # vehicles a bit larger next to 1-stud troops (tank ~4.7 studs long)

DECAL = MB()


def patch(x, y, size, color, z, n=8):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.2, 0.2)
        d = size / 2 * rng.uniform(0.55, 1.0)
        pts.append(Vector((x + math.cos(a) * d, y + math.sin(a) * d, z)))
    DECAL.poly(pts, color)


def scorch(x, y, size, z):
    patch(x, y, size, "scorch", z)
    patch(x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3), size * 0.55, "burnt", z + 0.002)


def put_vehicle(pool, x, y, rz, z=None, col=None, flipped=False, scale=VEH_SCALE):
    me, info = rng.choice(pool) if isinstance(pool, list) else pool
    place(me, col or C_VEH, x, y, (RZ if z is None else z) + (info["h"] * scale if flipped else 0), rz,
          ry=math.pi if flipped else 0.0, scale=scale)
    block_rect("vehicle", x, y, info["w"] * scale, info["d"] * scale, rz, inflate=0.6)
    return info


def put_crater(x, y, idx=None, z=RZ):
    me, info = CRATERS[rng.randrange(len(CRATERS)) if idx is None else idx]
    place(me, C_DEB, x, y, z, rng.uniform(0, 6.28))
    if rng.random() < 0.7:
        scorch(x, y, info["r"] * rng.uniform(2.4, 3.4), z + 0.004)
    block_circle("crater", x, y, info["r"] * 0.8 + 0.5)
    block_circle("crater_rim", x, y, info["r"] * 1.3 + 0.5, cost=30)


def put_tree(x, y, burnt=None):
    burnt = (rng.random() < intensity(x, y) + 0.1) if burnt is None else burnt
    me, info = rng.choice(TREES[3:] if burnt else TREES[:3])
    place(me, C_PROP, x, y, GROUND_Z + 0.02, rng.uniform(0, 6.28), scale=1.5)
    block_circle("tree", x, y, 0.8)


def scatter(k, margin):
    x0, y0, x1, y1 = BLOCKS[k]
    return rng.uniform(x0 + margin, x1 - margin), rng.uniform(y0 + margin, y1 - margin)


# ---------------------------------------------------------------------------
# Special blocks
# ---------------------------------------------------------------------------
log("special blocks")
for k, sp in SPECIAL.items():
    x0, y0, x1, y1 = BLOCKS[k]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if sp == "park":
        for _ in range(28):
            put_tree(*scatter(k, 3.5))
        for _ in range(rng.randint(4, 7)):
            put_crater(*scatter(k, 5), z=GROUND_Z + 0.02)
        for i in range(6):  # trench line
            x, y = x0 + 6 + i * 3.1, cy + rng.uniform(-1.2, 1.2)
            place(SANDBAG[0], C_BAR, x, y, GROUND_Z + 0.02, rng.uniform(-0.1, 0.1))
            block_rect("sandbags", x, y, 3.0, 0.3, 0)
        put_vehicle(TANKS, *scatter(k, 8), rng.uniform(0, 6.28), z=GROUND_Z + 0.02)
        place(HOWITZER[0], C_VEH, cx + 6, cy - 6, GROUND_Z + 0.02, 2.4, scale=VEH_SCALE)
    elif sp == "plaza":   # Victory Square: ruined monument, fountain ring, barricades, checkpoint
        mb = MB()
        mb.box((0, 0, 0.4), (5, 5, 0.8), {"*": "stone", "top": "plaza"})
        mb.box((0, 0, 2.2), (1.6, 1.6, 2.8), "stone")
        mb.box((0.0, 0.0, 4.4), (0.9, 0.9, 1.6), "copper", rot=Euler((0.25, 0.1, 0.3)))
        for i in range(20):
            a = 2 * math.pi * i / 20
            if rng.random() < 0.15:
                continue
            mb.box((math.cos(a) * 7, math.sin(a) * 7, 0.25), (2.2, 0.5, 0.5), "stone", rot=Euler((0, 0, a + math.pi / 2)))
        for gx in np.arange(x0 + 4 - cx, x1 - 3 - cx, 4.0):
            quad(mb, gx - 0.05, y0 + 3 - cy, gx + 0.05, y1 - 3 - cy, 0.004, "sidewalk")
        for gy in np.arange(y0 + 4 - cy, y1 - 3 - cy, 4.0):
            quad(mb, x0 + 3 - cx, gy - 0.05, x1 - 3 - cx, gy + 0.05, 0.005, "sidewalk")
        place(mb.build("LANDMARK_VictorySquare"), C_BLD_D["Landmarks"], cx, cy, GROUND_Z + 0.015)
        block_circle("monument", cx, cy, 7.5)
        for t in np.arange(-17, 17.1, 4.25):
            for (tx, ty) in ((cx + t, y0 + 3.5), (cx + t, y1 - 3.5), (x0 + 3.5, cy + t), (x1 - 3.5, cy + t)):
                if rng.random() < 0.7:
                    put_tree(tx, ty)
        for i in range(10):
            a = i * 2 * math.pi / 10
            me, info = JERSEY if i % 2 else SANDBAG
            x, y = cx + math.cos(a) * 12, cy + math.sin(a) * 12
            place(me, C_BAR, x, y, GROUND_Z + 0.02, a + math.pi / 2)
            block_rect("barricade", x, y, info["w"], info["d"], a + math.pi / 2)
        for _ in range(4):
            put_vehicle(CARS + BUSES, *scatter(k, 6), rng.uniform(0, 6.28), z=GROUND_Z + 0.02)
        put_vehicle(APCS, cx + 14, cy + 4, 0.3, z=GROUND_Z + 0.02)
        put_crater(cx - 10, cy - 12, 3, z=GROUND_Z + 0.02)
    elif sp == "military":   # forward operating base in the soldier-skin palette
        me, info = HESCO
        for side in range(4):
            for i in range(11):
                t = -15 + i * 3.0
                if side in (0, 1) and abs(t) < 3:
                    continue
                x, y, rz_ = [(cx + t, cy - 17, 0), (cx + t, cy + 17, 0), (cx - 17, cy + t, math.pi / 2), (cx + 17, cy + t, math.pi / 2)][side]
                place(me, C_BAR, x, y, GROUND_Z + 0.02, rz_)
                block_rect("hesco", x, y, info["w"], info["d"], rz_)
        for i in range(4):
            x, y = cx - 9 + (i % 2) * 6, cy - 6 + (i // 2) * 9
            place(TENT[0], C_BAR, x, y, GROUND_Z + 0.02, 0, scale=1.3)
            block_rect("tent", x, y, 2.9, 3.9, 0)
        for i, pool in enumerate((TRUCKS, APCS, JEEPS, TANKS)):
            put_vehicle(pool, cx + 6 + (i % 2) * 4.5, cy - 7 + (i // 2) * 9, 0, z=GROUND_Z + 0.02)
        place(HELI[0], C_VEH, cx - 2, cy + 11, GROUND_Z + 0.02, 0.8, scale=VEH_SCALE)
        place(CRATES[0], C_BAR, cx - 3, cy - 12, GROUND_Z + 0.02, 0.2, scale=1.3)
        place(DRUMS[0], C_BAR, cx + 12, cy + 12, GROUND_Z + 0.02, 0.0, scale=1.3)
    elif sp == "rubble":   # flattened block: two gutted towers + debris fields
        add_building("highrise", x0 + 3, y0 + 3, cx - 2, cy - 2, 16, "Midtown", "s", dmg=3)
        add_building("ribbon", cx + 2, cy + 2, x1 - 3, y1 - 3, 18, "Midtown", "n", dmg=2)
        for _ in range(4):
            me, info = rng.choice(SLABS)
            x, y = scatter(k, 6)
            place(me, C_DEB, x, y, GROUND_Z + 0.02, rng.uniform(0, 6.28))
            block_circle("rubble_field", x, y, info["r"] * 0.8)
        put_crater(cx + 8, cy - 8, 4, z=GROUND_Z + 0.02)
    elif sp == "church":   # old-town cathedral with bell tower
        nave_w, nave_d = 10.0, 24.0
        add_building("stone", cx - nave_w / 2 - 2, cy - nave_d / 2 + 2, cx + nave_w / 2 - 2, cy + nave_d / 2 + 2, 6, "Landmarks",
                     "e", dmg=1, col=C_BLD_D["Landmarks"], name_hint="_Cathedral")
        me, info = make_building("deco", 5, 5, 16, 2, 4242, "LANDMARK_BellTower")
        place(me, C_BLD_D["Landmarks"], cx - 2, cy - nave_d / 2 - 3.5, GROUND_Z + 0.12, 0)
        block_rect("building", cx - 2, cy - nave_d / 2 - 3.5, info["w"], info["d"], 0)
        for (fx, fy, fz) in info["fire"]:
            FIRE_PTS.append((cx - 2 + fx, cy - nave_d / 2 - 3.5 + fy, GROUND_Z + fz, 2))
        for _ in range(10):
            x, y = scatter(k, 3)
            if abs(x - cx) > 9 or abs(y - cy) > 16:
                put_tree(x, y)

# Landmark: the tallest tower in the city centre, hit halfway up
me, info = make_building("glass", 9, 9, 44, 2, 2026, "LANDMARK_CentralTower")
lm_x, lm_y = (BLOCKS[(3, 3)][0] + BLOCKS[(3, 3)][2]) / 2, (BLOCKS[(3, 3)][1] + BLOCKS[(3, 3)][3]) / 2
# replace whatever generated lot sits in the middle of that block
for ob in list(C_BLD_D["Downtown"].objects):
    if math.hypot(ob.location.x - lm_x, ob.location.y - lm_y) < 10:
        bpy.data.objects.remove(ob)
place(me, C_BLD_D["Landmarks"], lm_x, lm_y, GROUND_Z + 0.12, 0)
block_rect("building", lm_x, lm_y, info["w"], info["d"], 0)
STATS["tallest"] = max(STATS["tallest"], info["h"])
for (fx, fy, fz) in info["fire"]:
    FIRE_PTS.append((lm_x + fx, lm_y + fy, GROUND_Z + fz, 3))
log(f"buildings: {STATS['buildings']}, tallest {STATS['tallest']:.1f} studs")

# ---------------------------------------------------------------------------
# Street-level war damage
# ---------------------------------------------------------------------------
log("street damage")


def road_point(margin=1.5):
    x0, y0, x1, y1 = rng.choice(ROAD_RECTS)
    ns = (y1 - y0) > (x1 - x0)
    return rng.uniform(x0 + margin, x1 - margin), rng.uniform(y0 + margin, y1 - margin), ns, (x1 - x0) if ns else (y1 - y0)


for _ in range(150):
    x, y, ns, w = road_point()
    if rng.random() > intensity(x, y) + 0.3:
        continue
    rz = (0 if ns else math.pi / 2) + rng.uniform(-0.5, 0.5) + rng.choice([0, math.pi])
    put_vehicle(CARS, x, y, rz, flipped=rng.random() < 0.1, scale=1.0)
for pool, n in ((BUSES, 5), (TANKS, 12), (APCS, 8), (TRUCKS, 7), (JEEPS, 6)):
    for _ in range(n):
        x, y, ns, w = road_point(2.5)
        info = put_vehicle(pool, x, y, (0 if ns else math.pi / 2) + rng.uniform(-0.6, 0.6))
        scorch(x, y, 5, RZ + 0.005)
        if rng.random() < 0.5:
            FIRE_PTS.append((x, y, RZ + info["h"] * VEH_SCALE * 0.7, 1))
place(HELI[0], C_VEH, 30, -20, RZ, 2.2, rx=0.25, scale=VEH_SCALE)   # downed helicopter at the central avenue
block_rect("vehicle", 30, -20, 5.5, 5.5, 0)
FIRE_PTS.append((30, -20, RZ + 0.8, 2))
for _ in range(110):
    x, y, ns, w = road_point(0.8)
    if rng.random() > intensity(x, y) + 0.2:
        continue
    put_crater(x, y, rng.choice([0, 0, 1, 1, 2, 3]))
for (x, y) in ((0, -26), (56, 22), (-56, -70), (104, 60)):   # big impact craters at intersections/avenues
    put_crater(x, y, 4)
blocked = 0
for _ in range(16):   # collapsed facades block streets -> alternative routes
    x, y, ns, w = road_point(3)
    me, info = rng.choice(SLABS[:2] + MOUNDS)
    place(me, C_DEB, x, y, RZ, rng.uniform(0, 6.28))
    block_circle("street_blocked", x, y, max(w / 2 + 1, info["r"] * 0.85))
    blocked += 1

# front line barricades where the diagonal front crosses E-W streets
for j, Y in enumerate(YS):
    if j == 5:
        continue
    xf = 0.55 * Y + 20
    if not (ext_x0 < xf < ext_x1):
        continue
    w = YW[j]
    for s_ in range(int(w / 3.0)):
        yy = Y - w / 2 + 1.5 + s_ * 3.0
        if s_ == 1 and rng.random() < 0.5:
            continue
        place(SANDBAG[0], C_BAR, xf, yy, RZ, math.pi / 2)
        block_rect("barricade", xf, yy, 3.0, 0.3, math.pi / 2)
    for _h in range(4):
        hx, hy = xf + rng.uniform(3, 7), Y + rng.uniform(-w / 2 + 0.8, w / 2 - 0.8)
        place(HEDGEHOG[0], C_BAR, hx, hy, RZ, rng.uniform(0, 6.28), scale=1.3)
        block_rect("hedgehog", hx, hy, 1.0, 1.0, 0)
    place(DRUMS[0], C_BAR, xf - 3, Y + w / 2 - 1, RZ, 0, scale=1.2)
    place(CRATES[0], C_BAR, xf - 3, Y - w / 2 + 1, RZ, 0.4, scale=1.2)

# street lamps + avenue trees
for i, X in enumerate(XS):
    for t in np.arange(ext_y0 + 6, ext_y1 - 6, 14.0):
        if abs(t - CANAL_Y) < 10:
            continue
        for sgn in (-1, 1):
            if rng.random() < 0.3:
                continue
            x = X + sgn * (XW[i] / 2 + 0.7)
            bent = rng.random() < intensity(x, t) * 0.6
            me, _ = LAMP_BENT if bent else LAMP
            place(me, C_PROP, x, t, GROUND_Z + 0.12, (math.pi / 2 if sgn < 0 else -math.pi / 2), scale=1.6)

# ---------------------------------------------------------------------------
# Harbor
# ---------------------------------------------------------------------------
log("harbor")
pier = MB()
for px in (-90, -30, 30, 90):
    pier.box((px, HARBOR_Y - 16, GROUND_Z - 0.25), (7, 32, 0.5), {"*": "quay", "top": "concrete_d"}, skip=())
    for py in range(0, 32, 6):
        for sx in (-3, 3):
            pier.box((px + sx, HARBOR_Y - 3 - py, -1.0), (0.5, 0.5, 3.0), "concrete_d")
pier_ob = bpy.data.objects.new("Harbor_Piers", pier.build("Harbor_Piers"))
C_ROADS.objects.link(pier_ob)
for px in (-60, 0, 60):
    place(CRANE[0], C_BLD_D["Industrial"], px, HARBOR_Y + 5, GROUND_Z + 0.02, 0, scale=1.8)
    block_rect("crane", px, HARBOR_Y + 5, 3.5, 3.5, 0)
for _ in range(36):
    x = rng.uniform(-115, 115)
    y = rng.uniform(HARBOR_Y + 3, ext_y0 - 3)
    me, info = rng.choice(CONTAINERS)
    place(me, C_BLD_D["Industrial"], x, y, GROUND_Z + 0.02, math.pi / 2, scale=1.4)
    if rng.random() < 0.35:
        me2, _ = rng.choice(CONTAINERS)
        place(me2, C_BLD_D["Industrial"], x, y, GROUND_Z + 0.02 + 1.4 * 1.4, math.pi / 2 + rng.uniform(-0.1, 0.1), scale=1.4)
    block_rect("container", x, y, info["d"] * 1.4, info["w"] * 1.4, 0)

# outskirts between ring road and coast
for _ in range(260):
    a = rng.uniform(0, 2 * math.pi)
    d = rng.uniform(158, 190)
    x, y = math.cos(a) * d, math.sin(a) * d
    if max(abs(x), abs(y)) < 158 or (y < HARBOR_Y + 40 and abs(x) < 130):
        continue
    inside = False
    n = len(MAIN_OUTLINE)
    jj = n - 1
    for ii in range(n):
        xi, yi = MAIN_OUTLINE[ii]
        xj, yj = MAIN_OUTLINE[jj]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        jj = ii
    if not inside:
        continue
    r_ = rng.random()
    if r_ < 0.6:
        put_tree(x, y)
    elif r_ < 0.75:
        put_crater(x, y, z=GROUND_Z + 0.02)
    elif r_ < 0.85:
        place(SANDBAG_S[0], C_BAR, x, y, GROUND_Z + 0.02, math.atan2(y, x) + math.pi / 2)
    else:
        put_vehicle(TANKS + APCS + TRUCKS, x, y, rng.uniform(0, 6.28), z=GROUND_Z + 0.02)

dec_ob = bpy.data.objects.new("Ground_Decals", DECAL.build("Ground_Decals"))
C_ROADS.objects.link(dec_ob)

# ---------------------------------------------------------------------------
# Animated FX (Geometry Nodes, driven by scene time -> plays on the timeline)
# ---------------------------------------------------------------------------
log(f"fx from {len(FIRE_PTS)} candidates")
GN = {k: R.gn_fx_tree(f"FX_{k}", k) for k in ("smoke", "heavy", "fire", "embers")}
EMPTY = bpy.data.meshes.new("FX_emitter")


def fx(col, kind, name, x, y, z, s):
    ob = bpy.data.objects.new(name, EMPTY)
    ob.location = (x, y, z)
    ob.scale = (s, s, s)
    col.objects.link(ob)
    ob.modifiers.new("FX", "NODES").node_group = GN[kind]
    return ob


rng.shuffle(FIRE_PTS)
high = sorted(FIRE_PTS, key=lambda p: -p[2])[:14]           # make sure towers burn high up
pts = high + [p for p in FIRE_PTS if p not in high][:66]
for i, (x, y, z, d) in enumerate(pts):
    size = rng.uniform(0.7, 1.1) if d <= 1 else rng.uniform(1.1, 2.0)   # small fires vs burning buildings
    fx(C_FIRE, "fire", f"FX_Fire_{i:03d}", x, y, z, size)
    LAYOUT["fx"]["fire"].append({"pos": [round(x, 2), round(y, 2), round(z, 2)], "size": round(size, 2)})
    if size > 1.2 and rng.random() < 0.6:
        fx(C_EMBER, "embers", f"FX_Embers_{i:03d}", x, y, z + 0.5, size)
        LAYOUT["fx"]["embers"].append({"pos": [round(x, 2), round(y, 2), round(z + 0.5, 2)], "size": round(size, 2)})
    if z < GROUND_Z + 1.5:
        scorch(x, y, rng.uniform(3, 6), RZ + 0.006)
smoke_src = pts[:30]
for i, (x, y, z, d) in enumerate(smoke_src):
    heavy = d >= 2 and rng.random() < 0.5
    h = rng.uniform(26, 45) if heavy else rng.uniform(14, 30)
    fx(C_SMOKE, "heavy" if heavy else "smoke", f"FX_Smoke{'Heavy' if heavy else ''}_{i:03d}", x, y, z, h / 30)
    LAYOUT["fx"]["smoke"].append({"pos": [round(x, 2), round(y, 2), round(z, 2)], "height": round(h, 1), "heavy": heavy})

# ---------------------------------------------------------------------------
# 8 player islands
# ---------------------------------------------------------------------------
log("player islands")
RING_R = 335.0
ISL = []
for i in range(8):
    pid = i + 1
    a = math.radians(90 - i * 45)
    cx, cy = math.cos(a) * RING_R, math.sin(a) * RING_R
    c_i = coll(f"P{pid}_Island", C_ISL)
    outline = island_outline(cx, cy, 52, 52, 72, 300 + i, exp=2.7, noise=4.5)
    island_mesh(f"P{pid}_Ground", outline, cx, cy, "grass_dead", c_i)
    mb = MB()
    to_c = Vector((-cx, -cy, 0)).normalized()
    side = Vector((-to_c.y, to_c.x, 0))
    # buildable zone 64x64: concrete border + faint 8-stud grid
    B = 32.0
    for t in np.arange(-B, B + 0.1, 8.0):
        quad(mb, t - 0.06, -B, t + 0.06, B, 0.012, "sidewalk")
        quad(mb, -B, t - 0.06, B, t + 0.06, 0.013, "sidewalk")
    for (a0, b0, a1, b1) in ((-B, -B, B, -B + 0.5), (-B, B - 0.5, B, B), (-B, -B, -B + 0.5, B), (B - 0.5, -B, B, B)):
        quad(mb, a0, b0, a1, b1, 0.016, f"p{pid}")
    mb.box((0, 0, 0.06), (12, 12, 0.12), {"*": "concrete_d", "top": "concrete_l"})       # HQ pad
    mb.box((5.5, 5.5, 2.5), (0.2, 0.2, 5.0), "metal")                                    # flag
    mb.box((6.4, 5.5, 4.5), (1.6, 0.06, 1.0), f"p{pid}", skip=())
    for k_ in range(28):                                                                  # boundary buoys
        b = 2 * math.pi * k_ / 28
        mb.box((math.cos(b) * 64, math.sin(b) * 64, -1.4), (1.0, 1.0, 1.8), f"p{pid}")
    for k_ in range(5):                                                                   # pier toward the city
        p = to_c * (46 + k_ * 4)
        mb.box((p.x, p.y, -0.3), (4.2, 4.2, 0.4), {"*": "quay", "top": "concrete_d"}, skip=())
    ob = bpy.data.objects.new(f"P{pid}_Base_Markers", mb.build(f"P{pid}_Base_Markers"))
    ob.location = (cx, cy, GROUND_Z)
    c_i.objects.link(ob)
    r_i = random.Random(900 + i)   # natural features on the coast, outside the build zone
    for _ in range(14):
        ang = r_i.uniform(0, 2 * math.pi)
        dd = r_i.uniform(38, 47)
        tx, ty = cx + math.cos(ang) * dd, cy + math.sin(ang) * dd
        if (Vector((tx - cx, ty - cy, 0)).normalized() - to_c).length < 0.5:
            continue
        if r_i.random() < 0.6:
            me, _ = TREES[r_i.randrange(3)]
            place(me, c_i, tx, ty, GROUND_Z, r_i.uniform(0, 6.28), scale=1.5)
        else:
            rm = MB()
            for _k in range(r_i.randint(2, 4)):
                s_ = r_i.uniform(0.8, 2.0)
                rm.box((r_i.uniform(-1, 1), r_i.uniform(-1, 1), s_ * 0.3), (s_, s_ * 0.8, s_ * 0.7), r_i.choice(["granite", "rubble_dark"]),
                       rot=Euler((r_i.uniform(-0.3, 0.3), r_i.uniform(-0.3, 0.3), r_i.uniform(0, 3))))
            place(rm.build(f"P{pid}_rocks_{_}"), c_i, tx, ty, GROUND_Z, 0)
    ISL.append({"id": pid, "center": [round(cx, 1), round(cy, 1)], "radius": 52, "build_zone_half": B,
                "boundary_radius": 64, "pier_dir": [round(to_c.x, 3), round(to_c.y, 3)], "color": R.PALETTE[f"p{pid}"]})
LAYOUT["player_islands"] = ISL

# ---------------------------------------------------------------------------
# Scale references: Roblox player (5.5), troops (1.0), tank
# ---------------------------------------------------------------------------
def player_ref():
    mb = MB()
    for sx in (-0.5, 0.5):
        mb.box((sx, 0, 1.0), (1, 1, 2), "rbx_green")
    mb.box((0, 0, 3.0), (2, 1, 2), "rbx_blue")
    for sx in (-1.5, 1.5):
        mb.box((sx, 0, 3.0), (1, 1, 2), "rbx_yellow")
    mb.box((0, 0, 4.6), (1.2, 1.2, 1.2), "rbx_yellow")
    return mb.build("REF_player_5_5studs")


def troop_ref():
    s = 0.2
    mb = MB()
    for sx in (-1, 1):
        mb.box((sx * 0.5 * s, 0, 1.0 * s), (s, s, 2 * s), "mil_tan")
    mb.box((0, 0, 3.0 * s), (2 * s, s, 2 * s), "mil_tan")
    mb.box((0, -0.15 * s, 3.1 * s), (2.12 * s, 1.3 * s, 1.55 * s), "mil_coyote")
    for sx in (-1, 1):
        mb.box((sx * 1.5 * s, -0.4 * s, 3.4 * s), (s, s, 2 * s), "mil_tan", rot=Euler((math.radians(70), 0, 0)))
    mb.box((0, 0, 4.6 * s), (1.26 * s, 1.26 * s, 1.26 * s), "mil_khaki")
    mb.box((0, 0, 5.35 * s), (1.36 * s, 1.38 * s, 0.4 * s), "mil_khaki")
    return mb.build("REF_troop_1stud")


PL, TR = player_ref(), troop_ref()
REFS = [(XS[3] + 1.5, -24.0), (XS[4], 78.0)]
for (rx_, ry_) in REFS:
    place(PL, C_REF, rx_ - 2, ry_, RZ, math.radians(200))
    for n_ in range(12):
        place(TR, C_REF, rx_ + 1 + (n_ % 6) * 0.9, ry_ - 1.5 + (n_ // 6) * 1.1, RZ, math.pi)
    place(TANKS[0][0], C_REF, rx_ + 3, ry_ - 6, RZ, math.pi / 2, scale=VEH_SCALE)
LAYOUT["instances"] = [i for i in LAYOUT["instances"] if i["col"] != C_REF.name]

# ---------------------------------------------------------------------------
# Troop navigation: blocker boxes (hidden) + 1-stud cost grid
# ---------------------------------------------------------------------------
log(f"nav: {len(BLOCKERS)} shapes")
cube = MB()
cube.box((0, 0, 0.5), (1, 1, 1), "rubble", skip=())
nav_me = cube.build("NAV_unit_cube", mats=(R.M_NAV,))
for b in BLOCKERS:
    if b["cost"] < 255:
        continue
    ob = bpy.data.objects.new("NAV_" + b["kind"], nav_me)
    ob.location = (b["x"], b["y"], GROUND_Z)
    if b["shape"] == "rect":
        ob.rotation_euler = (0, 0, b["rz"])
        ob.scale = (b["w"], b["d"], b["h"])
    else:
        ob.scale = (b["r"] * 2, b["r"] * 2, b["h"])
    ob.display_type = "WIRE"
    ob.hide_render = True
    C_NAV.objects.link(ob)

HALF = 200
N = HALF * 2
xs_ = np.arange(N) - HALF + 0.5
GX, GY = np.meshgrid(xs_, xs_)
grid = np.full((N, N), 254, dtype=np.uint8)
poly = np.array(MAIN_OUTLINE)
inside = np.zeros_like(GX, dtype=bool)
jj = len(poly) - 1
for ii in range(len(poly)):
    xi, yi = poly[ii]
    xj, yj = poly[jj]
    inside ^= ((yi > GY) != (yj > GY)) & (GX < (xj - xi) * (GY - yi) / (yj - yi + 1e-12) + xi)
    jj = ii
grid[inside] = 15


def paint(x0, y0, x1, y1, v):
    grid[(GX >= x0) & (GX <= x1) & (GY >= y0) & (GY <= y1)] = v


for k, (x0, y0, x1, y1) in BLOCKS.items():
    paint(x0, y0, x1, y1, 12 if SPECIAL.get(k) in ("plaza", "church") or DISTRICT[k] in ("Downtown", "Industrial") else 15)
for (x0, y0, x1, y1) in ROAD_RECTS:
    paint(x0, y0, x1, y1, 10)
paint(cx0, CANAL_Y - CANAL_W / 2, cx1, CANAL_Y + CANAL_W / 2, 254)
for bx, st in BRIDGES:
    if st == "ok":
        w = XW[XS.index(bx)]
        paint(bx - w / 2, CANAL_Y - CANAL_W / 2, bx + w / 2, CANAL_Y + CANAL_W / 2, 10)
for px in (-90, -30, 30, 90):
    paint(px - 3.5, HARBOR_Y - 32, px + 3.5, HARBOR_Y, 12)
for b in sorted(BLOCKERS, key=lambda b: b["cost"]):
    if b["shape"] == "rect":
        Rr = math.hypot(b["w"], b["d"]) / 2
        sel = (np.abs(GX - b["x"]) <= Rr) & (np.abs(GY - b["y"]) <= Rr)
        dx, dy = GX[sel] - b["x"], GY[sel] - b["y"]
        c, s = math.cos(-b["rz"]), math.sin(-b["rz"])
        hit = (np.abs(dx * c - dy * s) <= b["w"] / 2) & (np.abs(dx * s + dy * c) <= b["d"] / 2)
    else:
        sel = (np.abs(GX - b["x"]) <= b["r"]) & (np.abs(GY - b["y"]) <= b["r"])
        hit = (GX[sel] - b["x"]) ** 2 + (GY[sel] - b["y"]) ** 2 <= b["r"] ** 2
    vals = grid[sel]
    vals[hit] = np.maximum(vals[hit], b["cost"]) if b["cost"] < 255 else 255
    grid[sel] = vals


def rle(row):
    out, prev, n = [], int(row[0]), 0
    for v in row:
        v = int(v)
        if v == prev:
            n += 1
        else:
            out += [prev, n]
            prev, n = v, 1
    return out + [prev, n]


with open(os.path.join(EXP, "nav_grid.json"), "w") as f:
    json.dump({"origin": [-HALF, -HALF], "cell": 1, "width": N, "height": N,
               "legend": {"10": "road", "12": "paved", "15": "ground", "30": "rubble (slow)", "254": "water", "255": "blocked"},
               "rows": [rle(grid[r_]) for r_ in range(N)]}, f, separators=(",", ":"))
colors = {10: (60, 62, 66), 12: (150, 150, 145), 15: (120, 130, 90), 30: (210, 150, 60), 254: (30, 70, 90), 255: (200, 40, 40)}
rgb = np.zeros((N, N, 4), dtype=np.float32)
rgb[..., 3] = 1
for v, c in colors.items():
    rgb[grid == v, :3] = np.array(c) / 255.0
img = bpy.data.images.new("NavGrid_v2", N, N, alpha=False)
img.pixels.foreach_set(rgb.ravel())
img.filepath_raw = os.path.join(OUT, "renders_v2", "nav_grid_v2.png")
img.file_format = "PNG"
img.save()

# ---------------------------------------------------------------------------
# Light, camera, timeline, save
# ---------------------------------------------------------------------------
world = bpy.data.worlds.new("WarHaze")
scene.world = world
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.36, 0.34, 0.31, 1)
bg.inputs["Strength"].default_value = 0.9
sun_d = bpy.data.lights.new("Sun", "SUN")
sun_d.energy = 3.4
sun_d.color = (1.0, 0.92, 0.8)
sun_d.angle = math.radians(3)
sun = bpy.data.objects.new("Sun", sun_d)
sun.rotation_euler = (math.radians(48), math.radians(12), math.radians(40))
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("RTS_Camera", bpy.data.cameras.new("RTS_Camera"))
cam.data.clip_end = 5000
scene.collection.objects.link(cam)
scene.camera = cam
cam.location = (250, -330, 260)
cam.rotation_euler = (Vector((0, 0, 0)) - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()
scene.render.fps = 24
scene.frame_start, scene.frame_end = 1, 480
scene.frame_current = 96
bpy.context.view_layer.layer_collection.children[C_MAIN.name].children[C_NAV.name].hide_viewport = True

tris = 0
for ob in scene.objects:
    if ob.type == "MESH" and ob.data.name != "FX_emitter" and not ob.name.startswith("NAV_"):
        tris += sum(len(p.vertices) - 2 for p in ob.data.polygons)
STATS.update({"scene_tris": tris, "unique_meshes": len(bpy.data.meshes), "nav_blockers": len(BLOCKERS),
              "fires": len(LAYOUT["fx"]["fire"]), "smoke": len(LAYOUT["fx"]["smoke"]), "embers": len(LAYOUT["fx"]["embers"]),
              "blocked_streets": blocked, "island_size": [round(max(p[0] for p in MAIN_OUTLINE) - min(p[0] for p in MAIN_OUTLINE)),
                                                         round(max(p[1] for p in MAIN_OUTLINE) - min(p[1] for p in MAIN_OUTLINE))]})
LAYOUT["stats"] = STATS
with open(os.path.join(EXP, "layout.json"), "w") as f:
    json.dump(LAYOUT, f, separators=(",", ":"))
with open(os.path.join(EXP, "stats.json"), "w") as f:
    json.dump(STATS, f, indent=1)
log("stats", json.dumps(STATS))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "blender", "main_island_v2.blend"), compress=True)
log("saved")
