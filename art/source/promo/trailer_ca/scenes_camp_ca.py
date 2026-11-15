"""Campaign stills for the Castle Age trailer (capture_camp_ca.py): Crecy and Agincourt as France (team 0, blue), the
campaign's own armies and its own script. Extra French knights are sent at the English line so the frame has the charge.
Screen axes: u = x - y left to right, v = x + y top to bottom."""
KN = lambda n, u, v, tag: f"window.__K = (window.__K || []).concat(campGroup('fra','knight',{n},{u},{v},{{tag:'{tag}'}}));"
SCENES = {
    "camp_cr": dict(hash="hyw1fra", warm=2, dur=9, setup=KN(14, 6, 55, "pk"),
        after_warm="campRelease(__K); __go(__K, -17, 55);",
        cam="__lookUV(__lerp(-8.5, -11.5, __ease(f/8)), __lerp(55.5, 55.0, __ease(f/8)), __lerp(1.45, 1.75, __ease(f/8)))"),
    "camp_ag": dict(hash="hyw3fra", warm=2, dur=9, setup=KN(16, 0, 50, "pk"),
        after_warm="campRelease(__K); __go(__K, -18, 50);",
        cam="__lookUV(__lerp(-9.0, -12.0, __ease(f/9)), __lerp(50.5, 50.0, __ease(f/9)), __lerp(1.6, 1.95, __ease(f/9)))"),
}
