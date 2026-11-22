"""Procedural carrack / nao (Portuguese nau, c.1450-1520: the Santa Maria, Sao Gabriel, Mary Rose era) for Blender. Baked by art/pipeline/bake_ship.py.

Units are the game's bake units (1 game tile = 6.36 units, see art/source/carrack/README.md). The ship points to -Y, +X is its port side,
z = 0 is the water line. Hull length 54 units = 8.5 tiles (the bowsprit and the beakhead add about 11 more at the bow).
Reference: Santa Maria and Nina/Pinta replicas, Mary Rose, Portuguese naus: a big round-bellied carvel hull with tumblehome, proud black wales,
a high forecastle on a beakhead, a stepped stern castle (half-deck and poop) on a flat transom, three masts (fore and main square-rigged with
course and topsail, mizzen lateen), a bowsprit with a spritsail, round tops, gun ports along the side with wrought-iron bombards, painted
checky friezes on the castles, courses painted with the cross of the Order of Christ, pavises along the rails, banners and pennants.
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

NAME = "carrack"
HULL_UNITS = 54.0
STATES = [("sail", 8), ("moored", 1), ("fire", 4)]
DURATION = {"sail": 2.6, "moored": 1.0, "fire": 0.8}
NOTE = ("ship: bow = direction of travel; direction k = unit convention (d0 = bow lower-right, k turns clockwise on screen: d1 right, d2 up-right, "
        "d3 up/away, d4 up-left, d5 left, d6 down-left, d7 toward the camera); fp_w = hull length in sprite px: draw with targetW = hullTiles * TW * "
        "0.7071; anchor fp_cx/fp_cy = hull centre on the water line; clips: sail (courses, topsails, spritsail and mizzen lateen set, bob/roll/"
        "flutter loop, gun ports open with the muzzles just showing), moored (one frame: sails furled, still), fire (4 frames, one shot: both "
        "broadsides' ports open with the guns run out, a hull recoil roll; no smoke or flash baked)")

# ---------------------------------------------------------------- dimensions
HL = 27.0
BEAM = 8.3
DECK_W, DECK_F, DECK_Q, DECK_P = 4.6, 10.9, 10.8, 15.9
Y_FC, Y_Q, Y_P = -19.2, 6.2, 14.6
TH = 0.5
RAIL_W, RAIL_F, RAIL_Q, RAIL_P = 7.2, 13.0, 12.3, 17.4


def smoothstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def sheer_fn(y):
    s = RAIL_W
    s += (RAIL_F - RAIL_W) * smoothstep((-y - 17.2) / 2.2) + 1.6 * (max(-y - 21.0, 0.0) / 6.0) ** 1.8
    s += (RAIL_Q - RAIL_W) * smoothstep((y - 5.2) / 1.8) + (RAIL_P - RAIL_Q) * smoothstep((y - 13.6) / 1.8) + 1.4 * (max(y - 20.0, 0.0) / 7.0) ** 2
    return s


H = Hull(HL, BEAM, [(0.0, 0.0), (0.03, 0.30), (0.10, 0.63), (0.22, 0.89), (0.40, 1.0), (0.60, 1.0), (0.78, 0.90), (0.90, 0.75), (1.0, 0.57)],
         depth=6.5, zb=4.2, sheer_fn=sheer_fn, tumble=0.20, tumble_ref=11.0, keel_pow=2.2, stern_keel=0.6)


def deck_z(y):
    if y < Y_FC:
        return DECK_F
    if y > Y_P:
        return DECK_P
    if y > Y_Q:
        return DECK_Q
    return DECK_W


MASTS = {
    "fore": dict(y=-16.8, rake=math.radians(5), lower=27.0, top=35.0),
    "main": dict(y=-4.2, rake=math.radians(0.5), lower=31.0, top=43.0),
    "miz": dict(y=13.2, rake=math.radians(-4), lower=29.0, top=29.5),
}


def mast_axis(m, z=None):
    p = MASTS[m]
    bz = deck_z(p["y"])
    z = p["top"] if z is None else z
    h = z - bz
    return Vector((0, p["y"], bz)), Vector((0, p["y"] - h * math.tan(p["rake"]), z))


def mast_y_at(m, z):
    return mast_axis(m, z)[1].y


# square sails: mast, yard z, width, height, brace angle, painted cross size, stripe offset above the foot, texture detail
SQ = {
    "fore_c": dict(m="fore", z=24.6, w=23.0, h=11.0, br=8, cross=6.0, stripe=2.7),
    "main_c": dict(m="main", z=27.8, w=30.0, h=15.0, br=8, cross=7.6, stripe=3.4),
    "fore_t": dict(m="fore", z=31.5, w=15.0, h=7.0, br=8, cross=0.0, stripe=2.0),
    "main_t": dict(m="main", z=37.0, w=19.0, h=8.5, br=8, cross=0.0, stripe=2.4),
}
SPR = dict(y=-33.0, z=12.0, w=9.0, h=5.2)
BOWSPRIT = (Vector((0, -25.2, 9.7)), Vector((0, -37.0, 14.8)))
MIZ = dict(L=25.0, th=math.radians(40), clew_y=0.90, clew_z=15.2, cross=5.6, pen=8.0)
SAIL_X_MIZ = 1.2


def miz_yard(state):
    base, top = mast_axis("miz")
    L, th = MIZ["L"], MIZ["th"]
    if state != "moored":
        q = Vector((SAIL_X_MIZ - 0.9, top.y, top.z - 1.0))
    else:
        th = math.radians(14)
        q = Vector((SAIL_X_MIZ - 0.9, base.y + 0.1 * (top.y - base.y), base.z + 0.63 * (top.z - base.z)))
    d = Vector((0, math.cos(th), math.sin(th)))
    return q - d * (0.38 * L), q + d * (0.62 * L), q


def miz_corners():
    heel, peak, q = miz_yard("sail")
    T = heel + Vector((0.0, -0.5, -0.7))
    C = Vector((SAIL_X_MIZ - 0.7, heel.y + MIZ["clew_y"] * MIZ["L"], MIZ["clew_z"]))
    return T, peak, C


# ---------------------------------------------------------------- materials
TEAM_RGB = {"blue": (0.07, 0.17, 0.52), "red": (0.62, 0.07, 0.06)}
CREAM, RED, WHITE = (0.70, 0.60, 0.40), (0.50, 0.035, 0.03), (0.80, 0.76, 0.62)
SAIL_INFO = {}


def make_materials():
    M = {}
    g = SL.mat
    gs = (1.6, 0.25, 1.6)
    M["plankA"] = g("plankA", (0.22, 0.14, 0.077), 0.82, grain=True, grain_scale=gs)
    M["plankB"] = g("plankB", (0.185, 0.118, 0.066), 0.84, grain=True, grain_scale=gs)
    M["plankC"] = g("plankC", (0.255, 0.165, 0.092), 0.80, grain=True, grain_scale=gs)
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
    M["paint_ochre"] = g("paint_ochre", (0.62, 0.40, 0.07), 0.65)
    M["gold"] = g("gold", (0.85, 0.62, 0.16), 0.32, 0.9)
    M["iron"] = g("iron", (0.14, 0.14, 0.16), 0.45, 0.85)
    M["iron_dark"] = g("iron_dark", (0.06, 0.06, 0.065), 0.5, 0.8)
    M["rope"] = g("rope", (0.30, 0.22, 0.13), 0.95)
    M["rope_pale"] = g("rope_pale", (0.50, 0.40, 0.25), 0.95)
    M["canvas"] = SL.cloth("canvas", (0.66, 0.57, 0.38))
    M["team"] = SL.cloth("team", TEAM_RGB["blue"])
    M["team_dark"] = SL.cloth("team_dark", (0.05, 0.12, 0.38))
    # square sails: frame = (ex along the yard, ey up, n), centre of the sail
    for key, p in SQ.items():
        span = max(p["w"], p["h"]) * 1.15 + 1.0
        px_n = int(min(max(span * 22, 256), 1024))
        stripe = (-p["h"] / 2 + p["stripe"], 1.5, 0.0)
        cross = (0.0, 0.7, p["cross"]) if p["cross"] else None
        arr = SL.sail_texture(px_n, px_n, span, seam=0.62, stripe=stripe, cross=cross)
        # reef bands: a darker row of reef points a third of the way down
        yy = (span / 2 - (np.arange(px_n) + 0.5) / px_n * span)
        band = (np.abs(yy - (p["h"] / 2 - p["h"] * 0.34)) < 0.06)
        arr[band, :, 2] *= 0.78
        img = SL.sail_image(f"sailtex_{key}", arr)
        SAIL_INFO[key] = dict(span=span)
        M["sail_" + key] = SL.painted_sail_mat("sail_" + key, img, CREAM, RED, WHITE, TEAM_RGB["blue"])
    # sprit sail (plain with a stripe) and the mizzen lateen
    span = 12.0
    arr = SL.sail_texture(256, 256, span, seam=0.62, stripe=(-SPR["h"] / 2 + 1.6, 1.0, 0.0), cross=None)
    M["sail_spr"] = SL.painted_sail_mat("sail_spr", SL.sail_image("sailtex_spr", arr), CREAM, RED, WHITE, TEAM_RGB["blue"])
    SAIL_INFO["spr"] = dict(span=span)
    T, P, C = miz_corners()
    ex, ey, n = SL.plane_frame([T, P, C])
    cen = (T + P + C) / 3
    co = lambda v: ((v - cen).dot(ex), (v - cen).dot(ey))
    (tx, ty), (px, py), (cx, cy) = co(T), co(P), co(C)
    span = max(max(abs(v) for v in (tx, ty, px, py, cx, cy)) * 2 + 2.0, 8.0)
    px_n = int(min(max(span * 22, 256), 1024))
    slope = (cy - ty) / (cx - tx if abs(cx - tx) > 1e-6 else 1e-6)
    foot_c = ty - slope * tx
    stripe = (foot_c + 0.20 * (py - (foot_c + slope * px)), 1.5, slope)
    arr = SL.sail_texture(px_n, px_n, span, seam=0.62, stripe=stripe, cross=(0.0, 0.4, MIZ["cross"]))
    M["sail_miz"] = SL.painted_sail_mat("sail_miz", SL.sail_image("sailtex_miz", arr), CREAM, RED, WHITE, TEAM_RGB["blue"])
    SAIL_INFO["miz"] = dict(span=span, frame=(ex, ey, n, cen))
    return M


def set_team(M, team):
    SL.set_cloth_color(M["team"], TEAM_RGB[team])
    SL.set_cloth_color(M["team_dark"], tuple(c * 0.72 for c in TEAM_RGB[team]))
    for k in list(SQ) + ["spr", "miz"]:
        SL.set_painted_team(M["sail_" + k], TEAM_RGB[team])


def mats_list(M):
    return list(M.values())


# ---------------------------------------------------------------- hull
NV = 30


def plank_mat(i, zmid):
    if zmid < 0.35:
        return "pitch"
    return ("plankA", "plankB", "plankC", "plankB")[(i * 7 + 3) % 4]


PORTS_W = [-14.6, -10.6, -6.6, -2.6, 1.4]
PORT_Z, PORT_W, PORT_H = 5.95, 2.0, 1.55
PORTS_Q = [10.2]
PORT_ZQ = 11.45


def port_list():
    return [(y, PORT_Z) for y in PORTS_W] + [(y, PORT_ZQ) for y in PORTS_Q]


def build_hull(B):
    ys = H.stations(72)
    kmid, smid = H.keel(0.0), H.sheer(0.0)
    vz = lambda z: (z - kmid) / (smid - kmid)
    for sgn in (1, -1):
        H.strip(B, sgn, 0.0, 1.0, "seam", out0=-0.09, out1=-0.09, ys=ys)
        for i in range(NV):
            v0, v1 = i / NV, (i + 1) / NV
            zm = H.zv(0.0, (v0 + v1) / 2)
            H.strip(B, sgn, v0 + 0.0035, v1 - 0.0035, plank_mat(i, zm), ys=ys)
        # wales (proud black bands that sweep up fore and aft)
        for z0, z1, o in ((1.7, 2.35, 0.20), (3.55, 4.15, 0.18), (5.2, 5.6, 0.14), (6.75, 7.05, 0.12)):
            v_lo, v_hi = vz(z0), vz(z1)
            H.strip(B, sgn, v_lo, v_hi, "wale", out0=o, out1=o, ys=ys)
            H.strip(B, sgn, v_lo - 0.004, v_lo, "wale", out0=0.0, out1=o, ys=ys)
            H.strip(B, sgn, v_hi, v_hi + 0.004, "wale", out0=o, out1=0.0, ys=ys)
        # painted checky friezes under the rail of the three castle sections (team colour and cream), a red band on the waist
        for (ya, yb) in ((-HL, Y_FC + 0.6), (Y_Q - 0.2, Y_P + 0.4), (Y_P + 0.4, HL)):
            sub = [y for y in ys if ya < y < yb]
            sub = [ya] + sub + [yb]
            n = max(int((yb - ya) / 1.5), 2)
            for c in range(n):
                y0, y1 = ya + (yb - ya) * c / n, ya + (yb - ya) * (c + 1) / n
                chunk = [y0] + [y for y in sub if y0 < y < y1] + [y1]
                mid = (y0 + y1) / 2
                hs = H.sheer(mid) - H.keel(mid)
                for row, (a, b) in enumerate(((1.45, 0.75), (0.75, 0.05))):
                    mname = "team" if (c + row) % 2 == 0 else "paint_white"
                    H.strip(B, sgn, 1 - a / hs, 1 - b / hs, mname, out0=0.05, out1=0.05, ys=chunk)
        # vertical skids / fenders between the gun ports
        for y in (-12.6, -8.6, -4.6, -0.6, 3.4):
            pts = [(sgn * (H.x_at(y, z) + 0.2), y, z) for z in (2.2, 3.6, 5.0, 6.4)]
            for a, b in zip(pts[:-1], pts[1:]):
                B.beam(a, b, 0.34, 0.26, "wale")
    # inner skin of the bulwarks, rail cap
    cut = sorted(set(ys + [Y_FC, Y_Q, Y_P]))
    for sgn in (1, -1):
        for a in range(len(cut) - 1):
            ya, yb = cut[a], cut[a + 1]
            dz = deck_z((ya + yb) / 2)
            rows = []
            for y in (ya, yb):
                zt = H.sheer(y)
                rows.append([(sgn * H.x_at(y, lerp(dz, zt, k / 2), TH), y, lerp(dz, zt, k / 2)) for k in range(3)])
            for k in range(2):
                if sgn > 0:
                    B.quad(rows[1][k], rows[0][k], rows[0][k + 1], rows[1][k + 1], "inner")
                else:
                    B.quad(rows[0][k], rows[1][k], rows[1][k + 1], rows[0][k + 1], "inner")
            zt_a, zt_b = H.sheer(ya), H.sheer(yb)
            pa_o, pb_o = (sgn * H.x_at(ya, zt_a), ya, zt_a), (sgn * H.x_at(yb, zt_b), yb, zt_b)
            pa_i, pb_i = (sgn * H.x_at(ya, zt_a, TH), ya, zt_a), (sgn * H.x_at(yb, zt_b, TH), yb, zt_b)
            B.quad(pa_o, pb_o, pb_i, pa_i, "rail")
            B.quad((pa_o[0], pa_o[1], pa_o[2] + 0.14), (pb_o[0], pb_o[1], pb_o[2] + 0.14), (pb_i[0], pb_i[1], pb_i[2] + 0.14),
                   (pa_i[0], pa_i[1], pa_i[2] + 0.14), "rail")
    # transom: flat planked stern with a painted band, three windows, a gilded device
    yT = HL
    zs = [H.keel(yT) + (H.sheer(yT) - H.keel(yT)) * k / 20 for k in range(21)]
    rows = [[(sgn * H.x_at(yT, z), yT, z) for sgn in (-1, 1)] for z in zs]
    B.grid(rows, lambda i, j: plank_mat(i, zs[i]))
    wT = lambda z: H.x_at(yT, z)
    for z0, z1, o in ((7.6, 8.1, 0.14), (11.3, 11.8, 0.14), (15.0, 15.5, 0.14)):
        B.box((0, yT + 0.1, (z0 + z1) / 2), (2 * wT((z0 + z1) / 2) + 0.3, 0.28, z1 - z0), "wale")
    for zc, ww in ((9.4, 1.1), (13.2, 1.1)):
        for xc in (-2.6, 0.0, 2.6):
            B.box((xc, yT + 0.12, zc), (ww, 0.16, 1.5), "tar")
            B.box((xc, yT + 0.16, zc + 0.85), (ww + 0.3, 0.14, 0.18), "gold")
    B.disc((0, yT + 0.2, 16.5), (0, 1, 0), 0.9, 0.12, "gold", seg=16)
    B.disc((0, yT + 0.27, 16.5), (0, 1, 0), 0.55, 0.1, "team", seg=12)
    # decks
    def deck_plate(y0, y1, z, nb=14):
        yy = [y0] + [y for y in ys if y0 < y < y1] + [y1]
        for a in range(len(yy) - 1):
            ya, yb = yy[a], yy[a + 1]
            wa, wb = max(H.x_at(ya, z, TH) - 0.04, 0.05), max(H.x_at(yb, z, TH) - 0.04, 0.05)
            for j in range(nb):
                B.quad((-wa + 2 * wa * j / nb, ya, z), (-wa + 2 * wa * (j + 0.93) / nb, ya, z),
                       (-wb + 2 * wb * (j + 0.93) / nb, yb, z), (-wb + 2 * wb * j / nb, yb, z), "deck0" if (j + a) % 2 == 0 else "deck1")
    deck_plate(-HL + 1.2, Y_FC, DECK_F, 10)
    deck_plate(Y_FC, Y_Q, DECK_W, 16)
    deck_plate(Y_Q, Y_P, DECK_Q, 14)
    deck_plate(Y_P, HL - 0.4, DECK_P, 12)
    # beakhead: the forecastle platform pushed out past the stem
    B.box((0, -28.6, DECK_F - 0.1), (4.2, 3.4, 0.3), "oak_dark")
    for sgn in (1, -1):
        B.beam((sgn * 2.1, -26.8, DECK_F + 0.9), (sgn * 1.7, -30.2, DECK_F + 0.9), 0.14, 0.14, "rail")
        B.beam((sgn * 1.8, -27.0, DECK_F - 0.2), (sgn * 0.6, -29.0, 8.1), 0.18, 0.28, "oak_dark")
    B.beam((-1.7, -30.2, DECK_F + 0.9), (1.7, -30.2, DECK_F + 0.9), 0.14, 0.14, "rail")
    for x in (-1.7, 0.0, 1.7):
        B.box((x, -30.2, DECK_F + 0.5), (0.14, 0.14, 0.9), "rail")
    # step bulkheads (planked walls under the raised decks, facing the waist) with doors and a low rail across
    for yb, z0, z1, door in ((Y_FC, DECK_W, DECK_F, True), (Y_Q, DECK_W, DECK_Q, True), (Y_P, DECK_Q, DECK_P, True)):
        w = H.x_at(yb, (z0 + z1) / 2, TH) + 0.1
        n = max(int((z1 - z0) / 0.7), 3)
        rows = [[(-w, yb, lerp(z0, z1, k / n)), (w, yb, lerp(z0, z1, k / n))] for k in range(n + 1)]
        B.grid(rows, lambda i, j: ("plankA", "plankC")[i % 2])
        B.box((0, yb - 0.04, z0 + 1.45), (1.9, 0.14, 2.7), "tar")
        B.box((0, yb - 0.05, z0 + 1.45 + 1.45), (2.3, 0.14, 0.2), "gold")
        for xs in (-w * 0.6, w * 0.6):
            B.box((xs, yb - 0.04, lerp(z0, z1, 0.62)), (0.9, 0.14, 0.8), "tar")
        B.box((0, yb - 0.06, z1 - 0.1), (2 * w, 0.3, 0.2), "wale")
        B.box((0, yb - 0.05, z1 + 0.6), (2 * w, 0.14, 0.14), "rail")
        for sx in (-w + 0.2, -w / 2, 0.0, w / 2, w - 0.2):
            B.box((sx, yb - 0.05, z1 + 0.32), (0.14, 0.14, 0.64), "rail")
    # channels (the planks the shrouds lead to) with deadeyes, hawse holes, catheads
    for sgn in (1, -1):
        for m, nd in (("fore", 4), ("main", 5), ("miz", 3)):
            y = MASTS[m]["y"]
            zc = H.sheer(y) - 1.0
            B.box((sgn * (H.x_at(y, zc) + 0.7), y, zc), (1.5, 4.8 if m != "miz" else 3.4, 0.2), "oak_dark")
            for k in range(nd):
                yy = y - (nd - 1) * 0.55 + k * 1.1
                B.disc((sgn * (H.x_at(yy, zc) + 1.15), yy, zc + 0.35), (0, 0, 1), 0.28, 0.12, "oak_dark", seg=8)
        for y in (-24.4,):
            z = 8.2
            B.disc((sgn * (H.x_at(y, z) + 0.02), y, z), (sgn, 0, 0), 0.4, 0.1, "tar", seg=10)
        B.beam((sgn * (H.x_at(-22.5, 12.0, 0.2)), -22.5, 11.6), (sgn * (H.x_at(-22.5, 12.0) + 3.3), -23.4, 11.2), 0.5, 0.5, "oak_dark")
    # gun ports: frame, dark opening, raised lid (painted red inside), see build_guns for the barrels


def build_ports(B, state):
    m_out = 3.0 if state == "fire" else 0.55
    for sgn in (1, -1):
        for (y, z) in port_list():
            small = z > 8
            w, h = (1.6, 1.25) if small else (PORT_W, PORT_H)
            x0 = H.x_at(y, z) + 0.06
            B.box((sgn * x0, y, z), (0.12, w, h), "tar")
            for dz in (-1, 1):
                B.box((sgn * (x0 + 0.04), y, z + dz * (h / 2 + 0.1)), (0.2, w + 0.5, 0.2), "wale")
            for dy in (-1, 1):
                B.box((sgn * (x0 + 0.04), y + dy * (w / 2 + 0.1), z), (0.2, 0.2, h), "wale")
            # lid raised (hinged on the top edge), red inside
            p0 = Vector((sgn * (x0 + 0.12), y, z + h / 2 + 0.2))
            p1 = p0 + Vector((sgn * 0.85, 0, 1.2))
            B.beam(p0, p1, w + 0.1, 0.12, "paint_red")
            # the gun: wrought-iron bombard, run out (fire) or just showing
            L = 4.4 if not small else 3.3
            bore = 0.52 if not small else 0.4
            SL.cannon(B, (sgn * (x0 + m_out) - sgn * 0.85 * L, y, z - 0.1), 0.0 if sgn > 0 else math.pi, length=L, bore=bore, bed=False)
            # the carriage under the barrel, inside the port
            B.box((sgn * (x0 - 0.5), y, z - h / 2 + 0.1), (1.6, w * 0.8, 0.3), "oak_dark")


def build_stems(B):
    stem = [(0, -24.0, -4.0), (0, -26.0, 1.0), (0, -27.4, 6.4), (0, -28.2, 11.0), (0, -28.5, 13.5)]
    B.path_tube(stem, [1.0, 0.95, 0.9, 0.85, 0.8], "oak_dark", seg=8)
    B.ellipsoid((0, -28.5, 13.9), (0.8, 1.0, 0.6), "oak", nu=8, nv=5)
    post = [(0, 27.2, -4.0), (0, 28.2, 1.0), (0, 28.6, 8.0), (0, 28.6, 10.0)]
    B.path_tube(post, [0.7, 0.65, 0.6, 0.55], "oak_dark", seg=8)
    B.box((0, 29.2, 3.6), (0.5, 1.4, 11.0), "oak")                                                     # the rudder
    B.box((0, 29.2, 9.2), (0.7, 1.8, 0.5), "oak_dark")
    for z in (-1.5, 2.0, 5.5, 9.0):
        B.box((0, 29.1, z), (0.7, 2.2, 0.2), "iron")
    B.tube((0, 29.4, 9.6), (0, 24.4, DECK_Q + 3.8), 0.22, 0.26, "oak", seg=6)                            # the whipstaff/tiller sloping in
    # bowsprit, with its gammoning
    p0, p1 = BOWSPRIT
    B.tube(p0, p1, 0.6, 0.3, "mast", seg=9)
    for t in (0.18, 0.28, 0.38):
        q = p0.lerp(p1, t)
        B.tube(q - Vector((0, 0.15, 0.1)), q + Vector((0, 0.15, 0.1)), 0.68, 0.68, "rope_pale", seg=9)
    # lanterns on the poop
    for sx in (-3.2, 3.2):
        B.tube((sx, 25.4, RAIL_P + 0.3), (sx, 25.4, RAIL_P + 2.4), 0.12, 0.12, "oak_dark", seg=5)
        B.tube((sx, 25.4, RAIL_P + 2.4), (sx, 25.4, RAIL_P + 3.3), 0.55, 0.42, "gold", seg=8)
        B.ellipsoid((sx, 25.4, RAIL_P + 3.5), (0.34, 0.34, 0.3), "gold", nu=6, nv=4)


def build_fittings(B, state):
    # hatches with gratings in the waist, capstan on the half-deck, windlass on the forecastle, belfry post, barrels
    for (y, w, l) in ((-9.6, 3.2, 3.8), (0.2, 3.2, 3.4)):
        for sx in (-1, 1):
            B.box((sx * w / 2, y, DECK_W + 0.3), (0.2, l, 0.6), "oak_dark")
        for sy in (-1, 1):
            B.box((0, y + sy * l / 2, DECK_W + 0.3), (w, 0.2, 0.6), "oak_dark")
        B.box((0, y, DECK_W + 0.5), (w - 0.2, l - 0.2, 0.08), "tar")
        for k in range(7):
            B.box((0, y - l / 2 + 0.3 + k * (l - 0.6) / 6, DECK_W + 0.55), (w - 0.2, 0.09, 0.07), "oak_dark")
    B.tube((0, 9.4, DECK_Q), (0, 9.4, DECK_Q + 1.5), 0.7, 0.6, "oak", seg=10)
    for a in (0.4, 1.4, 2.4, 3.4):
        B.tube((0, 9.4, DECK_Q + 1.2), (1.9 * math.cos(a), 9.4 + 1.9 * math.sin(a), DECK_Q + 1.2), 0.1, 0.1, "oak_dark", seg=4)
    B.tube((-2.6, -23.0, DECK_F + 1.0), (2.6, -23.0, DECK_F + 1.0), 0.55, 0.55, "oak", seg=8)           # windlass
    for sx in (-2.5, 2.5):
        B.box((sx, -23.0, DECK_F + 0.5), (0.3, 1.0, 1.0), "oak_dark")
    for (x, y) in ((2.5, 18.6), (3.6, 20.2), (-3.0, 19.4), (-2.2, 22.0)):
        SL.barrel(B, (x, y, DECK_P), 0.6, 1.2)
    B.tube((-1.0, 17.4, DECK_P), (-1.0, 17.4, DECK_P + 0.55), 1.3, 1.1, "rope_pale", seg=10)
    # bombards on sled beds on the forecastle and poop, swivel guns on the rails
    for sgn in (1, -1):
        for (y, z) in ((-23.6, DECK_F), (-21.0, DECK_F)):
            SL.cannon(B, (sgn * 2.3, y, z + 0.9), -math.pi / 2, length=3.4, bore=0.42, bed=True)
        for (y, z) in ((17.0, DECK_P), (22.0, DECK_P)):
            SL.cannon(B, (sgn * 2.0, y, z + 0.9), math.pi / 2, length=3.4, bore=0.42, bed=True)
    for sgn in (1, -1):
        for y in (-25.0, -22.0, 8.0, 11.0, 16.5, 20.0, 24.0):
            zt = H.sheer(y)
            x = sgn * (H.x_at(y, zt, TH * 0.5))
            B.tube((x, y, zt), (x, y, zt + 0.55), 0.12, 0.12, "iron", seg=4)
            SL.cannon(B, (x - sgn * 0.6, y, zt + 0.6), 0.0 if sgn > 0 else math.pi, length=2.1, bore=0.22, bed=False)
    # pavises: shields along the castle rails (team colour and cream with a small red cross alternate)
    cnt = 0
    for sgn in (1, -1):
        for y in [-24.8 + 2.2 * i for i in range(4)] + [8.0 + 2.1 * i for i in range(4)] + [16.0 + 2.2 * i for i in range(5)]:
            zt = H.sheer(y)
            xo = sgn * (H.x_at(y, zt - 0.9) + 0.12)
            cnt += 1
            if cnt % 2:
                B.disc((xo, y, zt - 0.55), (sgn, 0, 0), 0.8, 0.12, "team", seg=14)
                B.disc((xo + sgn * 0.07, y, zt - 0.55), (sgn, 0, 0), 0.3, 0.08, "paint_white", seg=8)
            else:
                B.disc((xo, y, zt - 0.55), (sgn, 0, 0), 0.8, 0.12, "paint_white", seg=14)
                B.disc((xo + sgn * 0.07, y, zt - 0.55), (sgn, 0, 0), 0.3, 0.08, "paint_red", seg=8)
    # anchors at the catheads
    for sgn in (1, -1):
        SL.anchor(B, (sgn * (H.x_at(-22.5, 11.5) + 3.4), -23.5, 8.6), 0.0, 1.0)


def build_rig(B, state):
    for m, p in MASTS.items():
        base, nest = mast_axis(m, p["lower"] if m != "miz" else p["top"])
        _, top = mast_axis(m)
        r0 = {"fore": 0.8, "main": 0.95, "miz": 0.6}[m]
        B.tube(base, nest + (nest - base).normalized() * 0.2, r0, r0 * 0.62, "mast", seg=12)
        B.box(base + Vector((0, 0, 0.9)), (2.0, 2.4, 1.6), "oak_dark")
        for z in (base.z + 3.0, base.z + 9.0, base.z + 16.0):
            if z < nest.z - 2:
                q = Vector((0, mast_y_at(m, z), z))
                B.tube(q - Vector((0, 0, 0.12)), q + Vector((0, 0, 0.12)), r0 * 0.95, r0 * 0.95, "iron_dark", seg=10)
        if m != "miz":
            B.tube(nest - Vector((0, 0, 1.0)), top + Vector((0, 0, 0.8)), r0 * 0.55, r0 * 0.3, "mast", seg=9)       # topmast
            SL.crows_nest(B, (nest.x, nest.y, nest.z - 0.7), r=2.6 if m == "main" else 2.1, h=1.4)
            B.tube(top, top + Vector((0, 0, 1.1)), 0.18, 0.1, "gold", seg=5)
        # shrouds with ratlines
        nsh = {"fore": 4, "main": 5, "miz": 3}[m]
        yy = p["y"]
        zc = H.sheer(yy) - 1.0
        for sgn in (1, -1):
            gl, ar = [], []
            for k in range(nsh):
                dy = -(nsh - 1) * 0.55 + k * 1.1
                gx = sgn * (H.x_at(yy + dy, zc) + 1.15)
                a = Vector((gx, yy + dy, zc + 0.4))
                b = nest - (nest - base).normalized() * 0.7 + Vector((sgn * 0.3, dy * 0.15, 0))
                SL.rope(B, a, b, 0.08)
                gl.append(a)
                ar.append(b)
            nr = 10 if m != "miz" else 6
            for r in range(nr):
                tt = 0.08 + r * (0.62 / nr)
                a, b = gl[0].lerp(ar[0], tt), gl[-1].lerp(ar[-1], tt)
                SL.rope(B, a, b, 0.05, mname="rope_pale", seg=3)
    # backstays and stays
    bf, tf = mast_axis("fore")
    bm, tm = mast_axis("main")
    bz, tz = mast_axis("miz")
    p1 = BOWSPRIT[1]
    SL.rope(B, tf, p1 + Vector((0, 0.3, 0.2)), 0.1, sag=0.25, n=4)
    SL.rope(B, tm, tf - Vector((0, 0, 3.5)), 0.1, sag=0.3, n=4)
    SL.rope(B, tz, tm - Vector((0, 0, 8.0)), 0.09, sag=0.3, n=4)
    SL.rope(B, tf - Vector((0, 0, 4.0)), BOWSPRIT[0].lerp(p1, 0.55), 0.08, sag=0.2, n=3)
    for sgn in (1, -1):
        SL.rope(B, tm - Vector((0, 0, 1.2)), Vector((sgn * 6.8, 2.8, H.sheer(2.8) - 0.6)), 0.08)
        SL.rope(B, tz - Vector((0, 0, 1.0)), Vector((sgn * 4.2, 22.0, RAIL_P - 0.5)), 0.08)
        SL.rope(B, tf - Vector((0, 0, 1.0)), Vector((sgn * 5.4, -12.8, H.sheer(-12.8) - 0.6)), 0.08)
    # square-rig yards, lifts, braces; the furled sail bundles in the moored state
    for key, p in SQ.items():
        phi = math.radians(p["br"])
        ex = Vector((math.cos(phi), math.sin(phi), 0))
        yc = Vector((0, mast_y_at(p["m"], p["z"]) - 0.7, p["z"]))
        a, b = yc - ex * (p["w"] / 2 + 1.0), yc + ex * (p["w"] / 2 + 1.0)
        B.tube(a, yc, 0.15, 0.32, "oak", seg=7)
        B.tube(yc, b, 0.32, 0.15, "oak", seg=7)
        B.tube(yc - ex * 0.5, yc + ex * 0.5, 0.42, 0.42, "iron_dark", seg=8)
        _, top = mast_axis(p["m"], p["z"] + 2.2 if "_c" in key else p["z"] + 1.8)
        for e in (a, b):                                             # lifts to the masthead
            SL.rope(B, top + Vector((0, 0.1, 0)), e, 0.06)
        if "_c" in key:
            for sgn, e in ((1, b), (-1, a)):                          # braces aft to the quarter rails
                SL.rope(B, e, Vector((sgn * 5.5, 6.0 if p["m"] == "fore" else 14.0, 10.0 if p["m"] == "fore" else 12.0)), 0.05, sag=0.2, n=3)
        if state == "moored":
            n = 9
            for i in range(n):
                s0, s1 = -p["w"] / 2 + p["w"] * i / n, -p["w"] / 2 + p["w"] * (i + 1) / n
                B.tube(yc + ex * s0 + Vector((0, -0.2, -0.9)), yc + ex * s1 + Vector((0, -0.2, -0.9)), 0.95, 0.95, "team" if i % 2 == 0 else "canvas", seg=9)
            for i in range(6):
                s = -p["w"] / 2 + p["w"] * (i + 0.5) / 6
                q = yc + ex * s + Vector((0, -0.2, -0.9))
                B.tube(q, q + ex * 0.15, 1.02, 1.02, "rope_pale", seg=9)
    # mizzen lateen yard (+ furled bundle) and boomkin
    heel, peak, q = miz_yard("sail" if state != "moored" else "moored")
    d = (peak - heel).normalized()
    mid = heel.lerp(peak, 0.5)
    B.tube(heel, mid + d * 0.6, 0.2, 0.34, "oak", seg=8)
    B.tube(mid - d * 0.6, peak, 0.34, 0.13, "oak", seg=8)
    B.tube(mid - d * 0.9, mid + d * 0.9, 0.38, 0.38, "rope_pale", seg=8)
    base, top = mast_axis("miz")
    SL.rope(B, top + Vector((0.2, 0, 0.1)), q + Vector((0, 0, 0.12)), 0.1)
    B.tube(q - Vector((0.6, 0, 0)), q + Vector((0.6, 0, 0)), 0.24, 0.24, "rope_pale", seg=6)
    B.tube((0, 27.0, RAIL_P - 0.4), (0, 32.0, RAIL_P + 0.4), 0.28, 0.17, "mast", seg=6)
    if state != "moored":
        T, P, C = miz_corners()
        SL.rope(B, C, Vector((0.0, 31.4, RAIL_P + 0.3)), 0.09, sag=0.2, n=3)
        SL.rope(B, T, Vector((0.0, T.y + 0.5, DECK_Q + 0.6)), 0.09)
    else:
        n = 9
        for i in range(n):
            a = heel.lerp(peak, 0.06 + 0.9 * i / n) + Vector((0.6, 0, -0.5))
            b = heel.lerp(peak, 0.06 + 0.9 * (i + 1) / n) + Vector((0.6, 0, -0.5))
            B.tube(a, b, 0.62 - 0.2 * i / n, 0.62 - 0.2 * (i + 1) / n, "team" if i % 2 == 0 else "canvas", seg=8)
    # sprit yard under the bowsprit
    yc = Vector((0, SPR["y"], SPR["z"] + SPR["h"] / 2 + 0.2))
    B.tube(yc - Vector((SPR["w"] / 2 + 0.6, 0, 0)), yc + Vector((SPR["w"] / 2 + 0.6, 0, 0)), 0.2, 0.2, "oak", seg=6)
    for sx in (-3.0, 3.0):
        SL.rope(B, yc + Vector((sx, 0, 0)), BOWSPRIT[0].lerp(BOWSPRIT[1], 0.8), 0.05)
    if state == "moored":
        SL.rope(B, Vector((2.8, -24.4, 8.2)), Vector((3.3, -27.5, -0.8)), 0.16, mname="rope", seg=5)


# ---------------------------------------------------------------- builders handed to the bake
def static_builders(state, M):
    mats = mats_list(M)
    S = Builder("ship_static", mats, smooth=False)
    build_hull(S)
    build_ports(S, state)
    build_fittings(S, state)
    build_rig(S, state)
    SM = Builder("ship_smooth", mats, smooth=True)
    build_stems(SM)
    return S, SM


def square_sail(Bn, key, t):
    p = SQ[key]
    phi = math.radians(p["br"])
    ex = Vector((math.cos(phi), math.sin(phi), 0))
    n = Vector((math.sin(phi), -math.cos(phi), 0))
    yc = Vector((0, mast_y_at(p["m"], p["z"]) - 0.7, p["z"]))
    cen = yc + Vector((0, 0, -p["h"] / 2))
    span = SAIL_INFO[key]["span"]
    ph = 2 * math.pi * t + (0.0 if key.startswith("fore") else 1.3) + (0.0 if key.endswith("c") else 0.7)
    amp = (2.6 if key.endswith("c") else 1.7) * (1.0 + 0.09 * math.sin(ph))
    nx, nz = 22, 12
    ids = []
    for iz in range(nz + 1):
        r = iz / nz
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            xl = (u - 0.5) * p["w"] * (1.0 + 0.12 * r)
            belly = amp * math.sin(math.pi * u) ** 0.85 * (0.2 * r + 0.8 * math.sin(math.pi * min(0.04 + 0.96 * r, 1.0)))
            rip = 0.28 * math.sin(ph - 3.0 * u * math.pi + 2.2 * r) * (0.25 + r) * math.sin(math.pi * u)
            pp = yc + ex * xl + Vector((0, 0, -r * p["h"])) + n * (belly + rip)
            uu = (pp - cen).dot(ex) / span + 0.5
            vv = (pp - cen).z / span + 0.5
            row.append(Bn.vert(pp, (uu, vv)))
        ids.append(row)
    nm = "sail_" + key
    for iz in range(nz):
        for ix in range(nx):
            Bn.face([ids[iz][ix], ids[iz][ix + 1], ids[iz + 1][ix + 1], ids[iz + 1][ix]], nm)


def sprit_sail(Bn, t):
    yc = Vector((0, SPR["y"], SPR["z"] + SPR["h"] / 2))
    cen = yc + Vector((0, 0, -SPR["h"] / 2))
    span = SAIL_INFO["spr"]["span"]
    ph = 2 * math.pi * t + 2.0
    nx, nz = 12, 7
    ids = []
    for iz in range(nz + 1):
        r = iz / nz
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            xl = (u - 0.5) * SPR["w"] * (1 + 0.15 * r)
            belly = 1.3 * math.sin(math.pi * u) ** 0.85 * (0.3 * r + 0.7 * math.sin(math.pi * min(0.05 + 0.95 * r, 1.0)))
            rip = 0.2 * math.sin(ph - 3.0 * u * math.pi + 2.0 * r) * (0.3 + r)
            pp = yc + Vector((xl, 0, -r * SPR["h"])) + Vector((0, -(belly + rip), 0))
            row.append(Bn.vert(pp, ((pp - cen).x / span + 0.5, (pp - cen).z / span + 0.5)))
        ids.append(row)
    for iz in range(nz):
        for ix in range(nx):
            Bn.face([ids[iz][ix], ids[iz][ix + 1], ids[iz + 1][ix + 1], ids[iz + 1][ix]], "sail_spr")


def lateen_sail(Bn, t):
    T, P, C = miz_corners()
    ex, ey, n, cen = SAIL_INFO["miz"]["frame"]
    span = SAIL_INFO["miz"]["span"]
    ph = 2 * math.pi * t + 2.3
    N = 28
    amp = 1.9 * (1.0 + 0.10 * math.sin(ph))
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
            rip = 0.8 * math.sin(ph - 5.0 * s + 3.0 * a) * s * (1 - s)
            pp = p + nrm * (amp * fall + rip * (0.5 + a))
            ids[(i, j)] = Bn.vert(pp, ((pp - cen).dot(ex) / span + 0.5, (pp - cen).dot(ey) / span + 0.5))
    for i in range(N):
        for j in range(N - i):
            Bn.face([ids[(i, j)], ids[(i + 1, j)], ids[(i, j + 1)]], "sail_miz")
            if i + j < N - 1:
                Bn.face([ids[(i + 1, j)], ids[(i + 1, j + 1)], ids[(i, j + 1)]], "sail_miz")


NO_CLOTH = False       # set by bake_ship.py --no-cloth while it builds a frame: no sails, pennants or banners (the engine draws them)
TEAM_IN_HULL = True    # the castle frieze and the gun-port lids carry the team colour: the red bake is still needed
WIND = (0.30, -0.954, 0.0)    # wind from astern, a little on the starboard quarter: the flags fly ahead


def sail_spec(state):
    """The cloth as runtime-sail items (art/pipeline/ship_sail_js.py): fore and main courses and topsails, the spritsail under the
    bowsprit, the lateen mizzen, the masthead and peak pennants, the three banners. Same cloth in `sail` and `fire`."""
    if state == "moored":
        return []
    import ship_sail_js as SJ
    out = []
    for key, p in SQ.items():
        phi = math.radians(p["br"])
        ex = Vector((math.cos(phi), math.sin(phi), 0))
        n = Vector((math.sin(phi), -math.cos(phi), 0))
        yc = Vector((0, mast_y_at(p["m"], p["z"]) - 0.7, p["z"]))
        course = key.endswith("c")
        out.append(SJ.square(key, yc, ex * (p["w"] / 2), (0, 0, -p["h"]), n, belly=2.6 if course else 1.7, foot=1.12, roach=0.0,
                             role="course" if course else "top", phase=(0.0 if key.startswith("fore") else 1.3) + (0.0 if course else 0.7)))
    out.append(SJ.square("sprit", (0, SPR["y"], SPR["z"] + SPR["h"] / 2), (SPR["w"] / 2, 0, 0), (0, 0, -SPR["h"]), (0, -1, 0), belly=1.3, foot=1.15,
                         roach=0.0, role="sprit", phase=2.0))
    T, P, C = miz_corners()
    n = (P - T).cross(C - T)
    if n.x < 0:
        n = -n
    out.append(SJ.lateen("miz", T, P, C, n, belly=1.9, phase=2.3))
    for m, p in MASTS.items():
        _, top = mast_axis(m)
        out.append(SJ.pennant(m + "_head", top + Vector((0, 0, 1.3)), WIND, {"fore": 8.0, "main": 11.0, "miz": 7.0}[m], 1.9,
                              phase={"fore": 0.4, "main": 0.0, "miz": 0.9}[m], dark=True))
    heel, peak, q = miz_yard("sail")
    out.append(SJ.pennant("miz_peak", peak + Vector((0, 0, 0.3)), WIND, 6.0, 1.5, phase=1.2))
    out.append(SJ.banner("ensign", (0.0, 26.2, RAIL_P + 7.0), WIND, 4.6, 3.2, role="ensign", phase=0.8))
    for sx in (-2.6, 2.6):
        out.append(SJ.banner("fore%d" % (sx > 0), (sx, -24.8, DECK_F + 5.4), WIND, 3.0, 2.2, phase=0.3 + sx))
    return out


def dyn_builders(state, t, M, mats):
    out = []
    te = t * 0.25 if state == "fire" else t
    if state != "moored" and not NO_CLOTH:
        b = Builder("ship_sails", mats, smooth=True)
        for key in SQ:
            square_sail(b, key, te)
        sprit_sail(b, te)
        lateen_sail(b, te)
        out.append(b)
    b = Builder("ship_flags", mats, smooth=True)
    for m, p in MASTS.items():
        _, top = mast_axis(m)
        ph = {"fore": 0.4, "main": 0.0, "miz": 0.9}[m]
        L = {"fore": 8.0, "main": 11.0, "miz": 7.0}[m]
        if not NO_CLOTH:
            SL.pennant(b, top + Vector((0, 0, 1.3)), te, length=L, h0=1.9, mname="team_dark", phase=ph, wind=(0.0, 1.0))
        b.tube(top, top + Vector((0, 0, 1.4)), 0.09, 0.05, "gold", seg=4)
    if state != "moored" and not NO_CLOTH:
        heel, peak, q = miz_yard("sail")
        SL.pennant(b, peak + Vector((0, 0, 0.3)), te, length=6.0, h0=1.5, mname="team", phase=1.2, wind=(0.0, 1.0))
    # banners: stern staff on the poop, two on the forecastle, one on each side of the half-deck front
    b.tube((0, 26.0, RAIL_P), (0, 26.2, RAIL_P + 7.2), 0.1, 0.07, "oak_dark", seg=5)
    if not NO_CLOTH:
        SL.banner(b, (0.0, 26.2, RAIL_P + 7.0), te, 4.6, 3.2, "team", wind=(0.0, 1.0), phase=0.8)
    for sx in (-2.6, 2.6):
        b.tube((sx, -24.8, DECK_F), (sx, -24.8, DECK_F + 5.6), 0.09, 0.06, "oak_dark", seg=5)
        if not NO_CLOTH:
            SL.banner(b, (sx, -24.8, DECK_F + 5.4), te, 3.0, 2.2, "team", wind=(0.0, 1.0), phase=0.3 + sx)
    out.append(b)
    return out


FIRE_ROLL = [0.0, 4.6, -2.8, 1.2]
FIRE_PITCH = [0.0, 0.7, -0.4, 0.2]
FIRE_BOB = [0.0, -0.35, 0.18, 0.0]


def ship_motion(state, t):
    if state == "moored":
        return 0.0, 0.0, 0.0
    if state == "fire":
        i = int(round(t * 4)) % 4
        return FIRE_BOB[i], math.radians(FIRE_ROLL[i]), math.radians(FIRE_PITCH[i])
    ph = 2 * math.pi * t
    bob = 0.34 * math.sin(ph)
    roll = math.radians(1.3) * math.sin(ph + 0.8)
    pitch = math.radians(1.0) * math.sin(ph * 2 + 0.3) * 0.7 + math.radians(0.8) * math.sin(ph)
    return bob, roll, pitch
