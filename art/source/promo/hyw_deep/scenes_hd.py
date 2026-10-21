"""Campaign captures for hyw_deep (../capture_hist.py), each the battle at the moment the narration tells it, all
fresh. The player is England (team 0, always red; Longbowmen in the Castle Age), France team 1 (blue, gold lis).
Screen axes: u = x - y left to right (England on the left), v = x + y top to bottom. Staged for the camera, as every
promo scene: extra French knights are put on the field and sent straight at the line (the mission's own French
commander attacks in measured echelons, minutes in).
  cr_volley  Crécy (#camp=hyw1eng): a French mounted charge up the central gap into the longbowmen's arrows
  ag_stakes  Agincourt (#camp=hyw3eng): French knights through the mud into the Archer Stakes in front of the
             longbowmen (the stakes hurt horsemen and break their charge)
  ag_wide    Agincourt: the whole field, the closing "playable now" shot
"""
KN = lambda n, u, v, tag: f"window.__K = (window.__K || []).concat(campGroup('fra','knight',{n},{u},{v},{{tag:'{tag}'}}));"
GO = "campRelease(__K); __go(__K, {u}, {v});"
SCENES = {
    "cr_volley": dict(hash="hyw1eng", warm=2, dur=8,
        setup=KN(14, 6, 55, "pk"), after_warm=GO.format(u=-17, v=55),
        probe="(() => `K ${__cuv(__K)} arch ${__cuv(__T('archC'))}`)()",
        cam="__lookUV(__lerp(-8.5, -11.5, __ease(f/8)), __lerp(55.5, 55.0, __ease(f/8)), __lerp(1.45, 1.75, __ease(f/8)))"),
    "ag_stakes": dict(hash="hyw3eng", warm=2, dur=9,
        setup=KN(16, 0, 50, "pk"), after_warm=GO.format(u=-18, v=50),
        probe="(() => `K ${__cuv(__K)} archC ${__cuv(__T('archC'))}`)()",
        cam="__lookUV(__lerp(-9.0, -12.0, __ease(f/9)), __lerp(50.5, 50.0, __ease(f/9)), __lerp(1.6, 1.95, __ease(f/9)))"),
    "ag_wide": dict(hash="hyw3eng", warm=2, dur=6,
        setup=KN(16, 0, 50, "pk"), after_warm=GO.format(u=-18, v=50),
        cam="__lookUV(__lerp(-6.0, -7.5, __ease(f/6)), __lerp(51.0, 50.0, __ease(f/6)), __lerp(1.05, 1.2, __ease(f/6)))"),
}
