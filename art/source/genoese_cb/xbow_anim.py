"""World-space motion of the crossbow braced on the pavise rim during the attack (phase 0..1 of the cycle).
Returns (offset (dx,dy,dz) in rig units, pitch in degrees about world X; + = nose up).
Frames of 12 (phase k/12): 0-1 aimed, 2 the loose (impact), 3 recoil, 4-9 crank, 10 bolt laid, 11 raised."""
import math


def _sm(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _curve(pts, ph):
    for (p0, v0), (p1, v1) in zip(pts[:-1], pts[1:]):
        if p0 <= ph <= p1:
            return v0 + (v1 - v0) * _sm((ph - p0) / (p1 - p0))
    return pts[-1][1]


def attack_offset(ph):
    # backward (+Y) kick on the shot, a settle, tiny rocking while cranking (the butt gets pulled a little)
    ky = _curve([(0, 0), (0.1667, 0), (0.2, 0.10), (0.3, 0.04), (0.38, 0.03), (0.84, 0.03), (0.92, 0.0), (1, 0)], ph)
    kz = _curve([(0, 0), (0.1667, 0), (0.2, 0.05), (0.3, 0.0), (1, 0)], ph)
    pitch = _curve([(0, 0), (0.1667, 0), (0.2, 3.5), (0.3, 0.0), (0.4, -2.0), (0.84, -2.0), (0.92, 0.0), (1, 0)], ph)
    rock = 0.02 * math.sin(2 * math.pi * 3 * max(0.0, ph - 0.38) / 0.46) if 0.38 < ph < 0.84 else 0.0
    return (0.0, ky + rock, kz), pitch
