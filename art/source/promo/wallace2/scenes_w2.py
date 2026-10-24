"""Campaign captures for wallace2 (../capture_hist.py), each the battle at the moment the narration tells it, all
fresh (the 2026-10-17 Wallace Short's bridge/charge clips are not used). Scotland = blue (team 0, the player),
England = red. Screen axes: u = x - y left to right, v = x + y top to bottom.
  st_trap   Stirling Bridge (#camp=1sco): the English vanguard across the bridge, then Wallace's men off the craig and
            Moray's from the south close on it; the vanguard pinned against the river with the bridge behind it
  fk_ring   Falkirk (#camp=2sco): Edward's knights charge the braced schiltron and break on the spears
  fk_bows   Falkirk: the English longbowmen come up and shoot into the rings
  bk_adv    Bannockburn (#camp=3sco): the Scottish schiltrons advance (the closing "playable now" shot)
"""
RIV = "window.__c = v => 1.5 + 2.2 * Math.sin(v * 0.075 + 0.6);"
VAN = "(() => `van ${__cuv(__T('van'))} craig ${__cuv(__T('craig'))} moray ${__cuv(__T('moray'))}`)()"
SCENES = {
    "st_trap": dict(hash="1sco", skip_to=9, warm=14, dur=8, setup=RIV, probe=VAN, probe_s=40,
        # (probe: the vanguard is across by mission t = 22 and waits at u = -7.8, v = 57.5; the river's centre at v 57
        # is u = -0.7.) Staged: Wallace's men are brought down off the craig to u = -15 and Moray's to the south of
        # the bridgehead before the camera rolls, then both close on the vanguard, which has the river at its back.
        after_warm="""
          const pl = (list, u, v) => list.forEach((o, i) => { const p = __P(u + (i % 4) * 0.9 - 1.3, v + Math.floor(i / 4) * 0.9 - 1.5); o.x = p[0]; o.y = p[1]; o.path = null; });
          pl([...__T('craig'), CAMP.heroes.sco], -15.5, 56.5); pl(__T('moray'), -9.5, 65.0);
          __go([...__T('craig'), CAMP.heroes.sco], -8.0, 57.4); __go(__T('moray'), -7.0, 59.0);""",
        cam="__lookUV(__lerp(-5.2, -4.4, __ease(f/8)), __lerp(58.4, 57.8, __ease(f/8)), __lerp(1.6, 1.8, __ease(f/8)))"),
    # Falkirk (player Scotland): the rings stand at u -15..-17, v 41..69; Edward's 8 knights start at u 15. Staged:
    # the knights are brought up to u -4 before the camera rolls and sent at the southern ring (ring 3: u -15, v 69.3),
    # which stands braced (held, idle) and takes the charge; then fresh longbowmen are put 9 tiles off the rings and
    # shoot into them (the mission's own archers come up only at t = 60, from u 37).
    "fk_ring": dict(hash="2sco", warm=2, dur=7,
        after_warm="""
          const K = __T('kn'); K.forEach((o, i) => { const p = __P(-3.5 + (i % 3) * 0.9, 67.5 + Math.floor(i / 3) * 1.0); o.x = p[0]; o.y = p[1]; o.path = null; });
          campRelease(K); const r = __T('sch').filter(u => u.ring === 3); const c = centroid(r); campOrder(K, c[0], c[1], true);""",
        cam="__lookUV(__lerp(-10.5, -12.0, __ease(f/7)), __lerp(68.6, 69.0, __ease(f/7)), __lerp(2.0, 2.35, __ease(f/7)))"),
    "fk_bows": dict(hash="2sco", warm=2, dur=7,
        after_warm="""
          window.__A = campGroup('eng','archer',14,-6.5,66.0,{tag:'pb'}); campRelease(__A);
          const r = __T('sch').filter(u => u.ring === 3); const c = centroid(r); campOrder(__A, c[0], c[1], true);""",
        cam="__lookUV(__lerp(-9.0, -11.0, __ease(f/7)), __lerp(67.5, 68.5, __ease(f/7)), __lerp(1.75, 2.1, __ease(f/7)))"),
    "bk_adv": dict(hash="3sco", warm=4, dur=7, probe="(() => `sco ${__cuv(__N('sco'))} eng ${__cuv(__N('eng'))}`)()",
        # staged: the whole Scottish army advances on the English (the mission waits for the player)
        after_warm="const S = __N('sco'), e = centroid(__N('eng')); campRelease(S); __amove(S, e[0], e[1]);",
        cam="if (f === 0) { const a = centroid(__N('sco')), b = centroid(__N('eng')); window.__m = [a[0] * 0.55 + b[0] * 0.45, a[1] * 0.55 + b[1] * 0.45]; } __look(__m[0], __m[1], __lerp(1.25, 1.4, __ease(f/7)))"),
}
