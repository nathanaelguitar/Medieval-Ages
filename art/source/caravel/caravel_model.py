"""Procedural Portuguese lateen caravel (caravela latina, c.1450-1500) for Blender. Baked by art/pipeline/bake_ship.py.

Units are the game's bake units (1 game tile = 6.36 units, see art/source/caravel/README.md). The ship points to -Y, +X is its port side,
z = 0 is the water line. Hull length 38 units = 6.0 tiles. Reference: Museu de Marinha caravela latina, the Nina replica, the Livro de
Marinharia: slender carvel hull (smooth planking, caulked seams, proud wales), a low forecastle, a small raised stern castle (tolda) on a high
narrow stern, three raked pole masts with big triangular lateen sails (yard longer than half the hull), a sternpost rudder and a tiller,
no bowsprit, a mizzen boomkin aft, swivel guns on the rails, cross of the Order of Christ painted small on the sails.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pipeline"))
import ship_lib as SL  # noqa: E402
from ship_lib import Builder, Hull, lerp  # noqa: E402

NAME = "caravel"
HULL_UNITS = 38.2
STATES = [("sail", 8), ("moored", 1)]
DURATION = {"sail": 2.4, "moored": 1.0}
NOTE = ("ship: bow = direction of travel; direction k = unit convention (d0 = bow lower-right, k turns clockwise on screen: d1 right, d2 up-right, "
        "d3 up/away, d4 up-left, d5 left, d6 down-left, d7 toward the camera); fp_w = hull length in sprite px: draw with targetW = hullTiles * TW * "
        "0.7071; anchor fp_cx/fp_cy = hull centre on the water line; clips: sail (three lateen sails set, bob/roll/pitch/flutter loop), moored "
        "(one frame: sails furled on lowered yards, still)")

# ---------------------------------------------------------------- dimensions
HL = 19.0
BEAM = 4.9
DECK_W, DECK_F, DECK_T = 1.7, 3.4, 4.9          # waist, forecastle and tolda (stern castle) deck heights
Y_FC, Y_TOLDA = -14.4, 7.6                       # the forecastle ends / the tolda starts here
TH = 0.36                                        # bulwark thickness


def smoothstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def sheer_fn(y):
    s = 3.3
    s += 1.0 * smoothstep((-y - 12.5) / 2.4) + 0.5 * (max(-y - 14.5, 0.0) / 4.5) ** 1.8      # forecastle step, then the bow sweeps up
    s += 2.6 * smoothstep((y - 7.0) / 1.4) + 1.6 * (max(y - 12.0, 0.0) / 7.0) ** 2.4         # tolda step, then the high narrow stern
    return s


H = Hull(HL, BEAM, [(0.0, 0.0), (0.04, 0.26), (0.12, 0.58), (0.26, 0.87), (0.44, 1.0), (0.6, 0.985), (0.76, 0.86), (0.88, 0.66), (1.0, 0.42)],
         depth=3.8, zb=1.0, sheer_fn=sheer_fn, tumble=0.10, tumble_ref=5.0, keel_pow=2.4, stern_keel=0.55)


def deck_z(y):
    return DECK_F if y < Y_FC else (DECK_T if y > Y_TOLDA else DECK_W)


# lateen rig: y of the mast, rake (forward +), top z, yard length, yard angle, heel offset ...
MASTS = {
    "fore": dict(y=-13.2, rake=math.radians(9), top=15.2, L=20.0, th=math.radians(41), clew_y=0.93, clew_z=5.3, cross=4.2, pen=6.0),
    "main": dict(y=-2.8, rake=math.radians(3), top=17.8, L=27.0, th=math.radians(42), clew_y=0.93, clew_z=6.0, cross=5.2, pen=8.0),
    "miz": dict(y=10.6, rake=math.radians(-2), top=14.2, L=17.5, th=math.radians(39), clew_y=0.95, clew_z=7.0, cross=3.8, pen=5.5),
}
SAIL_X = {"fore": 0.9, "main": 2.2, "miz": 0.9}   # the sails stand to port (+X) of their masts (the yard on the lee side)


def mast_axis(m):
    """(base, top) of a mast: base on its deck, leaning forward by rake (toward -Y)."""
    p = MASTS[m]
    bz = deck_z(p["y"])
    h = p["top"] - bz
    return Vector((0, p["y"], bz)), Vector((0, p["y"] - h * math.sin(p["rake"]), bz + h * math.cos(p["rake"])))


def yard_pts(m, state):
    """(heel, peak, crossing) of the lateen yard: heel low and forward, peak high and aft, crossing at the masthead."""
    p = MASTS[m]
    base, top = mast_axis(m)
    L, th = p["L"], p["th"]
    if state == "sail":
        q = Vector((SAIL_X[m] - 0.9, top.y, top.z - 0.9))
    else:
        th = math.radians(13)
        q = Vector((SAIL_X[m] - 0.9, base.y + 0.15 * (top.y - base.y), base.z + 0.62 * (top.z - base.z)))
    d = Vector((0, math.cos(th), math.sin(th)))
    return q - d * (0.38 * L), q + d * (0.62 * L), q


def sail_corners(m):
    p = MASTS[m]
    heel, peak, q = yard_pts(m, "sail")
    T = heel + Vector((0.0, -0.5, -0.7))
    C = Vector((SAIL_X[m] - 0.7, heel.y + p["clew_y"] * p["L"], p["clew_z"] + (4.0 if m == "miz" else 0.0)))
    return T, peak, C


# ---------------------------------------------------------------- materials
TEAM_RGB = {"blue": (0.07, 0.17, 0.52), "red": (0.62, 0.07, 0.06)}
SAIL_MATS = {}
CREAM, RED, WHITE = (0.70, 0.60, 0.40), (0.50, 0.035, 0.03), (0.80, 0.76, 0.62)


def sail_mat_name(m):
    return f"sail_{m}"


def make_materials():
    M = {}
    g = SL.mat
    M["plankA"] = g("plankA", (0.25, 0.158, 0.088), 0.82, grain=True, grain_scale=(1.6, 0.25, 1.6))
    M["plankB"] = g("plankB", (0.21, 0.134, 0.075), 0.84, grain=True, grain_scale=(1.6, 0.25, 1.6))
    M["plankC"] = g("plankC", (0.285, 0.185, 0.104), 0.80, grain=True, grain_scale=(1.6, 0.25, 1.6))
    M["seam"] = g("seam", (0.020, 0.014, 0.010), 0.9)
    M["tar"] = g("tar", (0.040, 0.032, 0.028), 0.9)
    M["pitch"] = g("pitch", (0.055, 0.045, 0.035), 0.9, grain=True)
    M["wale"] = g("wale", (0.050, 0.034, 0.022), 0.75, grain=True)
    M["inner"] = g("inner", (0.20, 0.135, 0.075), 0.85, grain=True)
    M["deck0"] = g("deck0", (0.34, 0.25, 0.14), 0.88, grain=True)
    M["deck1"] = g("deck1", (0.28, 0.20, 0.11), 0.88, grain=True)
    M["oak"] = g("oak", (0.30, 0.20, 0.11), 0.75, grain=True)
    M["oak_dark"] = g("oak_dark", (0.14, 0.09, 0.05), 0.8, grain=True)
    M["mast"] = g("mast", (0.26, 0.17, 0.095), 0.8, grain=True, grain_scale=(0.35, 0.35, 2.4))
    M["rail"] = g("rail", (0.32, 0.22, 0.12), 0.75, grain=True)
    M["paint_red"] = g("paint_red", (0.30, 0.045, 0.035), 0.6)
    M["paint_white"] = g("paint_white", (0.62, 0.57, 0.44), 0.7)
    M["gold"] = g("gold", (0.85, 0.62, 0.16), 0.32, 0.9)
    M["iron"] = g("iron", (0.14, 0.14, 0.16), 0.45, 0.85)
    M["iron_dark"] = g("iron_dark", (0.06, 0.06, 0.065), 0.5, 0.8)
    M["rope"] = g("rope", (0.30, 0.22, 0.13), 0.95)
    M["rope_pale"] = g("rope_pale", (0.50, 0.40, 0.25), 0.95)
    M["canvas"] = SL.cloth("canvas", (0.66, 0.57, 0.38))
    M["team"] = SL.cloth("team", TEAM_RGB["blue"])
    M["team_dark"] = SL.cloth("team_dark", (0.05, 0.12, 0.38))
    for m, p in MASTS.items():
        T, P, C = sail_corners(m)
        ex, ey, n = SL.plane_frame([T, P, C])
        cen = (T + P + C) / 3
        co = lambda v: ((v - cen).dot(ex), (v - cen).dot(ey))
        (tx, ty), (px, py), (cx, cy) = co(T), co(P), co(C)
        span = max(max(abs(v) for v in (tx, ty, px, py, cx, cy)) * 2 + 2.0, 8.0)
        px_n = int(min(max(span * 22, 256), 1024))
        slope = (cy - ty) / (cx - tx if abs(cx - tx) > 1e-6 else 1e-6)
        foot_c = ty - slope * tx
        # a team stripe parallel to the foot, about a quarter of the way up the sail
        stripe = (foot_c + 0.20 * (py - (foot_c + slope * px)) + 0.0, 1.5, slope)
        cross = (0.0, (py + ty + cy) / 3 * 0.0 + 0.4, p["cross"])
        arr = SL.sail_texture(px_n, px_n, span, seam=0.62, stripe=stripe, cross=cross)
        img = SL.sail_image(f"sailtex_{m}", arr)
        SAIL_MATS[m] = dict(frame=(ex, ey, n, cen), span=span)
        M[sail_mat_name(m)] = SL.painted_sail_mat(sail_mat_name(m), img, CREAM, RED, WHITE, TEAM_RGB["blue"])
    return M


def set_team(M, team):
    SL.set_cloth_color(M["team"], TEAM_RGB[team])
    SL.set_cloth_color(M["team_dark"], tuple(c * 0.72 for c in TEAM_RGB[team]))
    for m in MASTS:
        SL.set_painted_team(M[sail_mat_name(m)], TEAM_RGB[team])


def mats_list(M):
    return list(M.values())


# ---------------------------------------------------------------- hull
NV = 20


def plank_mat(i, zmid):
    if zmid < 0.35:
        return "pitch"
    return ("plankA", "plankB", "plankC", "plankB")[(i * 7 + 3) % 4]


def build_hull(B):
    ys = H.stations(64)
    for sgn in (1, -1):
        H.strip(B, sgn, 0.0, 1.0, "seam", out0=-0.07, out1=-0.07, ys=ys)                # caulked seams: dark skin under the planks
        for i in range(NV):
            v0, v1 = i / NV, (i + 1) / NV
            zm = H.zv(0.0, (v0 + v1) / 2)
            H.strip(B, sgn, v0 + 0.006, v1 - 0.006, plank_mat(i, zm), ys=ys)
        # wales: three proud black bands sweeping up to the ends (heights at amidships z)
        for z0, z1, o in ((1.15, 1.55, 0.14), (2.35, 2.70, 0.12), (3.05, 3.30, 0.10)):
            v_lo = (z0 - H.keel(0.0)) / (H.sheer(0.0) - H.keel(0.0))
            v_hi = (z1 - H.keel(0.0)) / (H.sheer(0.0) - H.keel(0.0))
            H.strip(B, sgn, v_lo, v_hi, "wale", out0=o, out1=o, ys=ys)
            H.strip(B, sgn, v_lo - 0.004, v_lo, "wale", out0=0.0, out1=o, ys=ys)
            H.strip(B, sgn, v_hi, v_hi + 0.004, "wale", out0=o, out1=0.0, ys=ys)
        # painted band: a thin red-white-red stripe just under the rail (a little colour, the cross of the Order is on the sails)
        v_a = (2.95 - H.keel(0.0)) / (H.sheer(0.0) - H.keel(0.0))
    # inner skin of the bulwarks, rail cap
    cut = sorted(set(ys + [Y_FC, Y_TOLDA]))
    for sgn in (1, -1):
        for a in range(len(cut) - 1):
            ya, yb = cut[a], cut[a + 1]
            dz = deck_z((ya + yb) / 2)
            rows = []
            for y in (ya, yb):
                zt = H.sheer(y)
                col = []
                for k in range(3):
                    z = lerp(dz, zt, k / 2)
                    col.append((sgn * H.x_at(y, z, TH), y, z))
                rows.append(col)
            for k in range(2):
                if sgn > 0:
                    B.quad(rows[1][k], rows[0][k], rows[0][k + 1], rows[1][k + 1], "inner")
                else:
                    B.quad(rows[0][k], rows[1][k], rows[1][k + 1], rows[0][k + 1], "inner")
            zt_a, zt_b = H.sheer(ya), H.sheer(yb)
            pa_o, pb_o = (sgn * H.x_at(ya, zt_a), ya, zt_a), (sgn * H.x_at(yb, zt_b), yb, zt_b)
            pa_i, pb_i = (sgn * H.x_at(ya, zt_a, TH), ya, zt_a), (sgn * H.x_at(yb, zt_b, TH), yb, zt_b)
            B.quad(pa_o, pb_o, pb_i, pa_i, "rail")
            # a raised rail cap (proud lip)
            B.quad((pa_o[0], pa_o[1], pa_o[2] + 0.12), (pb_o[0], pb_o[1], pb_o[2] + 0.12), (pb_i[0], pb_i[1], pb_i[2] + 0.12), (pa_i[0], pa_i[1], pa_i[2] + 0.12), "rail")
    # transom: flat planked closure of the narrow stern, with a dark window slit and a painted band
    yT = HL
    zs = [H.keel(yT) + (H.sheer(yT) - H.keel(yT)) * k / 14 for k in range(15)]
    rows = [[(sgn * H.x_at(yT, z), yT, z) for sgn in (-1, 1)] for z in zs]
    B.grid(rows, lambda i, j: plank_mat(i, zs[i]))
    for z0, z1 in ((3.9, 4.25), (5.2, 5.5)):
        for sgn in (1,):
            B.box((0, yT + 0.1, (z0 + z1) / 2), (2 * H.x_at(yT, (z0 + z1) / 2) + 0.2, 0.25, z1 - z0), "wale")
    B.box((0, yT + 0.08, 4.75), (1.5, 0.2, 0.55), "tar")      # stern window slit under the tolda deck
    # deck boards
    def deck_plate(y0, y1, z, nb=10):
        yy = [y for y in ys if y0 < y < y1]
        yy = [y0] + yy + [y1]
        for a in range(len(yy) - 1):
            ya, yb = yy[a], yy[a + 1]
            wa, wb = max(H.x_at(ya, z, TH) - 0.04, 0.05), max(H.x_at(yb, z, TH) - 0.04, 0.05)
            for j in range(nb):
                B.quad((-wa + 2 * wa * j / nb, ya, z), (-wa + 2 * wa * (j + 0.93) / nb, ya, z),
                       (-wb + 2 * wb * (j + 0.93) / nb, yb, z), (-wb + 2 * wb * j / nb, yb, z), "deck0" if (j + a) % 2 == 0 else "deck1")
    deck_plate(-HL + 1.5, Y_FC, DECK_F, 8)
    deck_plate(Y_FC, Y_TOLDA, DECK_W, 10)
    deck_plate(Y_TOLDA, HL - 0.5, DECK_T, 8)
    # the step bulkheads (planked walls under the raised decks, facing the waist) with doors and a deck-edge rail
    for yb, z0, z1, door in ((Y_FC, DECK_W, DECK_F, False), (Y_TOLDA, DECK_W, DECK_T, True)):
        w = H.x_at(yb, (z0 + z1) / 2, TH) + 0.1
        n = 6 if z1 - z0 > 2 else 3
        rows = [[(-w, yb, lerp(z0, z1, k / n)), (w, yb, lerp(z0, z1, k / n))] for k in range(n + 1)]
        B.grid(rows, lambda i, j: ("plankA", "plankC")[i % 2])
        B.box((0, yb - 0.04, lerp(z0, z1, 0.5) - (0.3 if door else 0.0)), (1.5 if door else 1.1, 0.14, (z1 - z0) * 0.62), "tar")      # doorway
        B.box((0, yb - 0.06, z1 - 0.1), (2 * w, 0.3, 0.2), "wale")                                                                       # deck-edge beam
        B.box((0, yb - 0.05, z1 + 0.5), (2 * w, 0.14, 0.14), "rail")                                                                   # low rail across the front
        for sx in (-w + 0.2, 0.0, w - 0.2):
            B.box((sx, yb - 0.05, z1 + 0.28), (0.14, 0.14, 0.56), "rail")
    # hawse holes, catheads (anchors hang from them), timberheads along the rail
    for sgn in (1, -1):
        y = -16.2
        z = 2.9
        B.disc((sgn * (H.x_at(y, z) + 0.02), y, z), (sgn, 0, 0), 0.32, 0.1, "tar", seg=10)
        B.beam((sgn * (H.x_at(-15.6, 4.0, 0.2)), -15.6, 3.9), (sgn * (H.x_at(-15.6, 4.0) + 1.9), -16.4, 3.8), 0.28, 0.28, "oak_dark")
        for y in (-9.5, -5.5, 0.5, 4.5):
            zt = H.sheer(y)
            B.box((sgn * (H.x_at(y, zt, TH * 0.5)), y, zt + 0.35), (0.22, 0.22, 0.7), "oak")
        # chains: a plank on the outside under the rail where the shrouds lead (the channels)
        for m in MASTS:
            y = MASTS[m]["y"]
            zt = H.sheer(y)
            B.box((sgn * (H.x_at(y, zt - 0.9) + 0.22), y + 0.2, zt - 0.9), (0.6, 3.1, 0.14), "oak_dark")


def build_stems(B):
    """Curved stem, sternpost, rudder, tiller, beak of the forecastle, tolda roof post lanterns. Smooth builder."""
    stem = [(0, -17.6, -2.2), (0, -18.9, 0.4), (0, -19.7, 2.6), (0, -20.2, 4.5), (0, -20.5, 5.7)]
    B.path_tube(stem, [0.5, 0.48, 0.45, 0.42, 0.38], "oak_dark", seg=8)
    B.ellipsoid((0, -20.3, 5.45), (0.55, 0.9, 0.42), "oak", nu=8, nv=5)                                 # knob of the stem head
    # sternpost and rudder (hung on pintles), tiller to the tolda
    post = [(0, 19.2, -2.6), (0, 20.2, 0.0), (0, 20.6, 3.0), (0, 20.7, 5.0)]
    B.path_tube(post, [0.45, 0.42, 0.4, 0.38], "oak_dark", seg=8)
    B.box((0, 21.3, 1.4), (0.38, 1.4, 6.2), "oak")                                                      # rudder blade (aft of the post)
    B.box((0, 21.3, 1.4 + 3.1 - 0.5), (0.5, 1.7, 0.4), "oak_dark")                                      # rudder head
    for z in (-1.4, 0.8, 3.0):                                                                          # iron pintles/straps
        B.box((0, 21.15, z), (0.5, 1.6, 0.16), "iron")
    B.tube((0, 21.3, 4.6), (0, 14.8, 5.55), 0.17, 0.2, "oak", seg=6)                                      # tiller reaching in over the tolda
    B.ellipsoid((0, 14.6, 5.6), (0.2, 0.3, 0.22), "oak_dark", nu=6, nv=4)
    # mizzen boomkin (the outrigger that sheets the clew of the mizzen)
    B.tube((0, 17.5, 5.6), (0, 24.6, 6.1), 0.21, 0.13, "mast", seg=6)
    B.tube((0, 24.6, 6.1), (0, 24.9, 6.15), 0.2, 0.2, "iron", seg=6)


def build_fittings(B):
    # waist: low hatch with a grating, main-mast fife rail, a windlass on the forecastle, bitts, barrels and coiled rope on the tolda
    for (y, w, l) in ((4.2, 1.8, 2.6), (-8.4, 1.6, 2.0)):
        for sx in (-1, 1):
            B.box((sx * w / 2, y, DECK_W + 0.2), (0.16, l, 0.4), "oak_dark")
        for sy in (-1, 1):
            B.box((0, y + sy * l / 2, DECK_W + 0.2), (w, 0.16, 0.4), "oak_dark")
        B.box((0, y, DECK_W + 0.34), (w - 0.1, l - 0.1, 0.06), "tar")
        for k in range(5):
            B.box((0, y - l / 2 + 0.2 + k * l / 5, DECK_W + 0.38), (w - 0.1, 0.07, 0.05), "oak_dark")
    B.tube((-1.4, -17.0, DECK_F + 0.9), (1.4, -17.0, DECK_F + 0.9), 0.38, 0.38, "oak", seg=8)           # windlass barrel
    for sx in (-1.3, 1.3):
        B.box((sx, -17.0, DECK_F + 0.5), (0.2, 0.7, 1.0), "oak_dark")
    B.tube((0.0, -17.0, DECK_F + 0.9), (0.0, -17.0, DECK_F + 0.9), 0.1, 0.1, "iron", seg=4)
    for ang in (0.0, 1.57, 3.14):
        B.tube((1.1, -17.0, DECK_F + 0.9), (1.1 + 0.0, -17.0 + 0.55 * math.cos(ang), DECK_F + 0.9 + 0.55 * math.sin(ang)), 0.07, 0.07, "oak_dark", seg=4)
    for sx in (-0.9, 0.9):                                                                                # bitts
        B.tube((sx, -18.0, DECK_F), (sx, -18.0, DECK_F + 0.9), 0.2, 0.18, "oak_dark", seg=6)
    for (x, y) in ((2.0, 15.5), (2.8, 14.4), (-1.6, 16.8)):
        SL.barrel(B, (x, y, DECK_T), 0.5, 1.0)
    B.tube((-2.0, 12.6, DECK_T), (-2.0, 12.6, DECK_T + 0.45), 1.0, 0.85, "rope_pale", seg=10)             # coiled hawser
    B.box((1.6, 11.6, DECK_T + 0.45), (1.7, 1.3, 0.9), "oak")                                              # a chest by the mizzen
    B.box((1.6, 11.6, DECK_T + 0.92), (1.76, 1.36, 0.14), "iron_dark")
    # swivel guns (berços) on yokes on the rails, bombardetas on sleds amidships
    for sgn in (1, -1):
        for y in (-7.0, -3.5, 2.8):
            zt = H.sheer(y)
            x = sgn * (H.x_at(y, zt, TH * 0.5))
            B.tube((x, y, zt), (x, y, zt + 0.5), 0.1, 0.1, "iron", seg=4)
            SL.cannon(B, (x - sgn * 0.5, y, zt + 0.55), 0.0 if sgn > 0 else math.pi, length=1.9, bore=0.2, bed=False, out=0.0)
        for y in (12.0, 16.2):
            zt = H.sheer(y)
            x = sgn * (H.x_at(y, zt, TH * 0.5))
            B.tube((x, y, zt), (x, y, zt + 0.5), 0.1, 0.1, "iron", seg=4)
            SL.cannon(B, (x - sgn * 0.5, y, zt + 0.55), 0.0 if sgn > 0 else math.pi, length=1.9, bore=0.2, bed=False, out=0.0)
    for sgn in (1, -1):
        SL.cannon(B, (sgn * 1.0, -6.0 if sgn > 0 else -9.6, DECK_W + 0.55), math.pi / 2 * (-1 if sgn > 0 else 1) + math.pi, length=3.0, bore=0.3,
                  bed=True)
    # pavise-style painted shields along the tolda and forecastle rails (cream with a red cross: the cross is small and optional)
    for sgn in (1, -1):
        for y in (9.0, 11.6, 14.2, 16.8, -17.0, -15.4):
            zt = H.sheer(y)
            xo = sgn * (H.x_at(y, zt - 0.6) + 0.12)
            B.disc((xo, y, zt - 0.35), (sgn, 0, 0), 0.62, 0.1, "paint_white", seg=14)
            B.disc((xo + sgn * 0.06, y, zt - 0.35), (sgn, 0, 0), 0.22, 0.06, "paint_red", seg=8)
    # anchors hanging from the catheads
    for sgn in (1, -1):
        SL.anchor(B, (sgn * (H.x_at(-16.2, 3.0) + 2.0), -16.5, 1.6), 0.0, 0.62)
    # lantern post on the tolda rail
    B.tube((0, 18.2, DECK_T + 1.2), (0, 18.2, DECK_T + 2.6), 0.1, 0.1, "oak_dark", seg=4)
    B.tube((0, 18.2, DECK_T + 2.6), (0, 18.2, DECK_T + 3.3), 0.4, 0.3, "gold", seg=6)
    B.ellipsoid((0, 18.2, DECK_T + 3.45), (0.25, 0.25, 0.2), "gold", nu=6, nv=4)


def build_rig(B, state):
    for m, p in MASTS.items():
        base, top = mast_axis(m)
        B.tube(base, top + (top - base).normalized() * 0.6, 0.42 if m == "main" else 0.36, 0.2, "mast", seg=10)
        B.tube(top - Vector((0, 0, 0.1)), top + Vector((0, 0, 0.4)), 0.33, 0.33, "oak_dark", seg=8)
        # mast partner and hounds
        B.box(base + Vector((0, 0, 0.6)), (1.1, 1.4, 1.0), "oak_dark")
        # yard: two scarfed spars, tapering; a lashing midway
        heel, peak, q = yard_pts(m, state)
        mid = heel.lerp(peak, 0.5)
        B.tube(heel, mid + (peak - heel).normalized() * 0.6, 0.15, 0.27, "oak", seg=7)
        B.tube(mid - (peak - heel).normalized() * 0.6, peak, 0.27, 0.1, "oak", seg=7)
        B.tube(mid - (peak - heel).normalized() * 0.8, mid + (peak - heel).normalized() * 0.8, 0.3, 0.3, "rope_pale", seg=7)
        B.ellipsoid(heel - (peak - heel).normalized() * 0.1, (0.22, 0.22, 0.22), "oak_dark", nu=6, nv=4)
        # halyard tackle: block at the masthead to the yard at the crossing; parrel
        B.ellipsoid(top + Vector((0.2, 0.0, 0.2)), (0.3, 0.2, 0.34), "oak_dark", nu=6, nv=4)
        SL.rope(B, top + Vector((0.2, 0, 0.1)), q + Vector((0, 0, 0.12)), 0.08)
        B.tube(q - Vector((0.5, 0, 0)), q + Vector((0.5, 0, 0)), 0.18, 0.18, "rope_pale", seg=6)
        # shrouds (three per side to the channels) with ratlines
        for sgn in (1, -1):
            yy = p["y"]
            zc = H.sheer(yy) - 0.9
            for k, dy in enumerate((-1.0, 0.0, 1.0)):
                gx = sgn * (H.x_at(yy + dy, zc) + 0.7)
                s0 = top - (top - base).normalized() * (1.6 + 0.3 * k)
                SL.rope(B, s0, Vector((gx, yy + dy * 1.0 + 0.2, zc)), 0.07)
            for r in range(5):
                tt = 0.18 + r * 0.16
                a = Vector((sgn * (H.x_at(yy - 1.0, zc) + 0.7), yy - 1.0 + 0.2, zc)).lerp(top - (top - base).normalized() * 1.6, tt)
                b = Vector((sgn * (H.x_at(yy + 1.0, zc) + 0.7), yy + 1.0 + 0.2, zc)).lerp(top - (top - base).normalized() * 2.2, tt)
                SL.rope(B, a, b, 0.045, mname="rope_pale", seg=3)
        if state == "sail":
            # sheets, tack line, a brail
            T, P, C = sail_corners(m)
            SL.rope(B, C, Vector((SAIL_X[m] * 0.5, C.y - (2.0 if m != "miz" else 0.4), (H.sheer(min(C.y, 18.0)) + 0.1 if m != "miz" else 6.4))), 0.08, sag=0.2, n=3)
            SL.rope(B, T, Vector((0.0, T.y - 1.0 if m == "fore" else T.y + 0.5, deck_z(min(max(T.y, -19), 18)) + 0.5)), 0.08)
        else:
            # the furled sail: a bundle lashed along the yard (alternating team and natural segments), lashings
            n = 9
            for i in range(n):
                a = heel.lerp(peak, 0.06 + 0.9 * i / n) + Vector((0.55, 0, -0.45))
                b = heel.lerp(peak, 0.06 + 0.9 * (i + 1) / n) + Vector((0.55, 0, -0.45))
                B.tube(a, b, 0.52 - 0.18 * (i / n), 0.52 - 0.18 * ((i + 1) / n), "team" if i % 2 == 0 else "canvas", seg=8)
            for i in range(6):
                a = heel.lerp(peak, 0.1 + 0.8 * (i + 0.5) / 6) + Vector((0.55, 0, -0.45))
                B.tube(a, a + Vector((0, 0.1, 0)), 0.58 - 0.17 * i / 6, 0.58 - 0.17 * i / 6, "rope_pale", seg=8)
    # stays: forestay to the stem, mainstay to the foremast, mizzen backstay
    bf, tf = mast_axis("fore")
    bm, tm = mast_axis("main")
    bz, tz = mast_axis("miz")
    SL.rope(B, tf, Vector((0, -20.3, 5.4)), 0.08, sag=0.15, n=3)
    SL.rope(B, tm, tf - Vector((0, 0, 1.2)), 0.08, sag=0.2, n=3)
    SL.rope(B, tz, tm - Vector((0, 0, 3.0)), 0.07, sag=0.2, n=3)
    for sgn in (1, -1):
        SL.rope(B, tm - Vector((0, 0, 0.8)), Vector((sgn * 4.6, 3.8, 3.3)), 0.07)
        SL.rope(B, tz - Vector((0, 0, 0.8)), Vector((sgn * 1.9, 18.0, 5.8)), 0.07)
    if state == "moored":
        # anchor cable from the hawse down into the sea
        SL.rope(B, Vector((1.5, -16.2, 2.9)), Vector((2.0, -19.5, -0.8)), 0.12, mname="rope", seg=5)


# ---------------------------------------------------------------- builders handed to the bake
def static_builders(state, M):
    mats = mats_list(M)
    S = Builder("ship_static", mats, smooth=False)
    build_hull(S)
    build_fittings(S)
    build_rig(S, state)
    SM = Builder("ship_smooth", mats, smooth=True)
    build_stems(SM)
    return S, SM


def lateen_sail(Bn, m, t, state):
    T, P, C = sail_corners(m)
    ex, ey, n, cen = SAIL_MATS[m]["frame"]
    span = SAIL_MATS[m]["span"]
    ph = 2 * math.pi * t + {"fore": 0.0, "main": 1.1, "miz": 2.3}[m]
    N = 26
    amp = {"fore": 1.3, "main": 1.8, "miz": 1.15}[m]
    amp *= 1.0 + 0.10 * math.sin(ph)
    nrm = Vector(n)
    if nrm.x < 0:
        nrm = -nrm
    ids = {}
    for i in range(N + 1):
        for j in range(N + 1 - i):
            a, b = i / N, j / N
            p = T + (P - T) * a + (C - T) * b
            s = b / max(1.0 - a, 1e-6)
            fall = math.sin(math.pi * min(s, 1.0)) ** 0.85 * (1 - 0.35 * a) * min(1.0, (1 - a) * 2.4)
            rip = 0.20 * math.sin(ph - 5.0 * s + 3.0 * a) * s * (1 - s) * 4
            pp = p + nrm * (amp * fall + rip * (0.5 + a)) + Vector((0, 0, 0.0))
            u = ((pp - cen).dot(ex)) / span + 0.5
            v = ((pp - cen).dot(ey)) / span + 0.5
            ids[(i, j)] = Bn.vert(pp, (u, v))
    nm = sail_mat_name(m)
    for i in range(N):
        for j in range(N - i):
            Bn.face([ids[(i, j)], ids[(i + 1, j)], ids[(i, j + 1)]], nm)
            if i + j < N - 1:
                Bn.face([ids[(i + 1, j)], ids[(i + 1, j + 1)], ids[(i, j + 1)]], nm)


NO_CLOTH = False     # set by bake_ship.py --no-cloth while it builds a frame: no sails, pennants or ensign (the engine draws them)
WIND = (0.93, 0.37, 0.0)   # where the flags stream: the lateens fill to port, the ship's way carries them a little aft


def sail_spec(state):
    """The cloth as runtime-sail items (art/pipeline/ship_sail_js.py): three lateens, their peak and masthead pennants, the ensign."""
    if state != "sail":
        return []
    import ship_sail_js as SJ
    out = []
    for m, p in MASTS.items():
        T, P, C = sail_corners(m)
        n = Vector(SAIL_MATS[m]["frame"][2]) if m in SAIL_MATS else (P - T).cross(C - T)
        if n.x < 0:
            n = -n
        out.append(SJ.lateen(m, T, P, C, n, belly={"fore": 1.3, "main": 1.8, "miz": 1.15}[m], role="lateen", phase={"fore": 0.0, "main": 1.1, "miz": 2.3}[m]))
    for m, p in MASTS.items():
        base, top = mast_axis(m)
        ph = {"fore": 0.4, "main": 0.0, "miz": 0.9}[m]
        heel, peak, q = yard_pts(m, state)
        out.append(SJ.pennant(m + "_peak", peak + Vector((0, 0, 0.3)), WIND, p["pen"] * 0.8, 1.3, phase=ph + 1.0))
        out.append(SJ.pennant(m + "_head", top + Vector((0.0, 0, 0.6)), WIND, p["pen"], 1.5, phase=ph, dark=True))
    out.append(SJ.banner("ensign", (0.0, 20.9, 8.5), WIND, 3.4, 2.3, role="ensign", phase=0.8))
    return out


def dyn_builders(state, t, M, mats):
    out = []
    if state == "sail" and not NO_CLOTH:
        b = Builder("ship_sails", mats, smooth=True)
        for m in MASTS:
            lateen_sail(b, m, t, state)
        out.append(b)
    b = Builder("ship_flags", mats, smooth=True)
    for m, p in MASTS.items():
        base, top = mast_axis(m)
        ph = {"fore": 0.4, "main": 0.0, "miz": 0.9}[m]
        if state == "sail":
            heel, peak, q = yard_pts(m, state)
            if not NO_CLOTH:
                SL.pennant(b, peak + Vector((0, 0, 0.3)), t, length=p["pen"] * 0.8, h0=1.3, mname="team", phase=ph + 1.0, wind=(0.0, 1.0))
            b.tube(peak, peak + Vector((0, 0, 0.45)), 0.07, 0.04, "gold", seg=4)
        if not NO_CLOTH:
            SL.pennant(b, top + Vector((0.0, 0, 0.6)), t, length=p["pen"], h0=1.5, mname="team_dark", phase=ph, wind=(0.0, 1.0) if state == "sail" else (0.0, 1.0))
        b.tube(top, top + Vector((0, 0, 0.7)), 0.07, 0.04, "gold", seg=4)
    # the stern ensign: a small square banner on a staff at the sternpost (team colour field)
    b.tube((0, 20.6, 5.0), (0, 20.9, 8.6), 0.08, 0.06, "oak_dark", seg=5)
    if not NO_CLOTH:
        SL.banner(b, (0.0, 20.9, 8.5), t, 3.4, 2.3, "team", wind=(0.0, 1.0), phase=0.8)
    out.append(b)
    return out


def ship_motion(state, t):
    if state == "moored":
        return 0.0, 0.0, 0.0
    ph = 2 * math.pi * t
    bob = 0.30 * math.sin(ph)
    roll = math.radians(1.5) * math.sin(ph + 0.8)
    pitch = math.radians(1.2) * math.sin(ph * 2 + 0.3) * 0.7 + math.radians(0.9) * math.sin(ph)
    return bob, roll, pitch
