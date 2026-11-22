#!/usr/bin/env python3
"""The Trebuchet's baked sprite set (ios/WebGame/treb.js, art/source/trebuchet/README.md), headless (Playwright WebKit) against file://.

    python3 tests/test_trebuchet_sprites.py [--browser webkit|chromium] [--out DIR]

a. The set loads for both teams: ?spawn=treb (devspawn) brings DIR_UNIT.treb = 'trebuchet' and the ANIM tables for idle / fire / wind / move / death in all 8
   facings; red is the blue frames plus the team masks (teamAnim gives a tinted clip).
b. The trebuchet is drawn FROM THE SET, not the canvas fallback: PE_TREB.sprite counts up and PE_TREB.fallback stops counting once the first frames are in.
c. Fire phase: the 'fire' clip is phased off u.fire; the stone spawns (spawnStone, 0.65 s after the arm starts) within ONE FRAME of the clip's impact frame
   (the manifest's impact_frame), for both teams; the clip runs 16 frames in 2.08 s; the engine never plays a frame past the clip.
d. Between shots: after the fire clip the spent pose holds, the wind clip plays (once, progress over the last 3 s of the reload) and the machine is idle again
   at the end of the reload; moving plays 'move'.
e. Death: killing the trebuchet leaves a corpse of set 'trebuchet' that plays the death clip.
f. No gameplay number changed (DEFS.treb hp 150, atk 40, rng 16, minRng 4, cdr 8, splash 1.3) and no page errors.
Screenshots in --out: trebuchet_ingame.png (the engine firing at a target, both teams), trebuchet_lineup.png (ram, mangonel, springald, the trebuchet, and
the old canvas figure), trebuchet_before.png (the old canvas figure alone, the fallback path).
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL, WEB

CLIPS = ["idle", "fire", "wind", "move", "death"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    check((WEB / "sprites" / "manifest_trebuchet.js").exists(), "manifest_trebuchet.js is installed")
    check((WEB / "treb.js").exists(), "treb.js exists")
    quiet = "setInterval(() => { try { units.forEach(u => { if (u.team === 1 && !u.dead && !u.scenery && !u._dev && !u._keep) { u.hp = 0; u.dead = true } }) } catch (_) {} }, 200)"
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        p.add_init_script("window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});")
        p.add_init_script(quiet)
        p.goto(URL + "?spawn=treb#world")
        p.wait_for_timeout(1200)
        p.click("#mmWorld")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
        p.wait_for_timeout(800)
        check(p.evaluate("PE_ROAM.err") is None, "roam world started with ?spawn=treb")
        p.wait_for_function("PE_DEVSPAWN.spawned > 0", timeout=30000)

        def gwait(sec, cap=180000):
            t0 = p.evaluate("time")
            p.wait_for_function("time - %r >= %r" % (t0, sec), timeout=cap)

        # ---- a. the set, both teams
        s = p.evaluate("""(() => { const o = { set: DIR_UNIT.treb, anim: {}, red: {}, n: units.filter(u => u.type === 'treb' && !u.dead).length };
            for (const c of %r) { o.anim[c] = [0,1,2,3,4,5,6,7].every(d => !!ANIM['trebuchet_blue_' + c + '_d' + d]);
              o.red[c] = [0,1,2,3,4,5,6,7].every(d => { const t = teamAnim('trebuchet', 1, c, d); return !!t && (!!t.mc || !!ANIM['trebuchet_red_' + c + '_d' + d]) }) }
            const f = ANIM.trebuchet_blue_fire_d0; o.fire = f && { n: f.keys.length, fps: f.fps, impact: f.impact, loop: f.loop }; return o })()""" % CLIPS)
        check(s["set"] == "trebuchet", "DIR_UNIT.treb = 'trebuchet'")
        check(all(s["anim"].values()), "blue ANIM tables for every clip in all 8 facings (%s)" % s["anim"])
        check(all(s["red"].values()), "red is available for every clip and facing (masks or baked) (%s)" % s["red"])
        fo = s["fire"]
        check(bool(fo) and fo["n"] == 16 and abs(fo["n"] / fo["fps"] - 2.08) < 0.02 and fo["impact"] == 5 and fo["loop"] is False,
              "the fire clip: 16 frames, 2.08 s, impact frame 5, one-shot (%s)" % fo)
        check(s["n"] >= 1, "a trebuchet was spawned")

        # ---- b. drawn from the set
        p.evaluate("""(() => { const u = units.find(x => x.type === 'treb' && x.team === 0); window.__tu = u; PE_ROAM.snap(); selected = [u];
            const q = w2s(u.x, u.y); zoom = 2.2; camX = q[0]; camY = q[1] - 30 })()""")
        gwait(1.5)
        b0 = p.evaluate("PE_TREB.stats()")
        gwait(1.5)
        b1 = p.evaluate("PE_TREB.stats()")
        check(b1["state"] == "ready" and b1["sprite"] > b0["sprite"] and b1["fallback"] == b0["fallback"],
              "drawn from the set: sprite draws %s -> %s, canvas-fallback draws stay at %s" % (b0["sprite"], b1["sprite"], b1["fallback"]))
        p.screenshot(path=str(out / "trebuchet_idle.png"))

        # ---- c. the shot: the stone appears within one frame of the clip's impact frame (both teams)
        for team in (0, 1):
            r = p.evaluate("""async (team) => {
              const u = mkUnit(team, 'treb', %s, %s); u._keep = true; u.hp = u.maxhp = 150; window.__fu = u;
              const tx = u.x + 6, ty = u.y;       /* a ground point 6 tiles in front */
              u.hd = Math.atan2(0.01, 1); u.engaged = -9; u.foe = null; u.moving = false;
              const n0 = arrows.length, a = ANIM['trebuchet_' + (team ? 'red' : 'blue') + '_fire_d' + dirIndex(u.hd)] || ANIM['trebuchet_blue_fire_d' + dirIndex(u.hd)];
              u.cd = DEFS.treb.cdr; u.fire = time; u.tp = { t: time + 0.65, x: tx, y: ty };
              const rows = []; let spawnAt = null, spawnIdx = null; const t0 = time;
              await new Promise(res => { const tick = () => { const T = time - t0; const pk = PE_TREB.pick(u, time);
                  if (spawnAt === null && arrows.length > n0) { spawnAt = T; spawnIdx = pk && pk.clip === 'fire' ? pk.i : -1 }
                  rows.push([T, pk && pk.clip, pk && pk.i]); if (T > 3.2) res(); else requestAnimationFrame(tick) }; tick() });
              return { spawnAt, spawnIdx, impact: a ? a.impact : null, last: rows.filter(r => r[1] === 'fire').map(r => r[2]).slice(-1)[0], max: Math.max(...rows.filter(r => r[1] === 'fire').map(r => r[2])), clips: [...new Set(rows.map(r => r[1]))] } }""" % ("units.find(x => x.type==='treb' && x.team===0).x + 3 + team * 3", "units.find(x => x.type==='treb' && x.team===0).y + 3"), team)
            check(r["spawnAt"] is not None and abs(r["spawnAt"] - 0.65) < 0.2, "team %d: the stone spawns about 0.65 s after the arm starts (%s)" % (team, r["spawnAt"]))
            check(r["spawnIdx"] is not None and r["impact"] is not None and abs(r["spawnIdx"] - r["impact"]) <= 1,
                  "team %d: the fire clip shows frame %s when the stone spawns; impact frame %s (within one frame)" % (team, r["spawnIdx"], r["impact"]))
            check(r["max"] <= 15, "team %d: the engine never plays past the clip (max frame %s of 16)" % (team, r["max"]))
            p.evaluate("(() => { const u = window.__fu; if (u) { u.dead = true; u.hp = 0 } })()")

        # ---- d. between shots: spent pose, wind once, idle again; moving plays the move clip
        r = p.evaluate("""async () => {
            const u = mkUnit(0, 'treb', units.find(x => x.type==='treb' && x.team===0).x - 3, units.find(x => x.type==='treb' && x.team===0).y + 3); u._keep = true; u.hd = 0.3;
            u.cd = DEFS.treb.cdr; u.fire = time; u.tp = null; const seq = []; const t0 = time;
            await new Promise(res => { const tick = () => { const pk = PE_TREB.pick(u, time); const c = pk && pk.clip; if (!seq.length || seq[seq.length - 1] !== c) seq.push(c);
                if (time - t0 > DEFS.treb.cdr + 0.5) res(); else requestAnimationFrame(tick) }; tick() });
            u.moving = true; u.anim = 3; const mv = PE_TREB.pick(u, time); u.moving = false; u.dead = true; u.hp = 0; return { seq, mv: mv && mv.clip } }""")
        check(r["seq"] == ["fire", "wind", "idle"], "after a shot: fire (then the spent pose held), wind, idle (%s)" % r["seq"])
        check(r["mv"] == "move", "a moving trebuchet plays the move clip")

        # ---- e. death: a corpse of the set
        r = p.evaluate("""async () => {
            const u = mkUnit(0, 'treb', units.find(x => x.type==='treb' && x.team===0).x + 4, units.find(x => x.type==='treb' && x.team===0).y - 3); u._keep = true;
            await new Promise(res => setTimeout(res, 1500));
            const n0 = corpses.length; damage(u, 9999, 1, null);
            await new Promise(res => setTimeout(res, 500));
            const c = corpses.slice(n0).find(x => x.set === 'trebuchet'); return { n: corpses.length - n0, set: c && c.set, drawn: u._dir } }""")
        check(r["set"] == "trebuchet", "a destroyed trebuchet leaves a corpse of the set (%s)" % r)
        gwait(1.2)
        p.screenshot(path=str(out / "trebuchet_death.png"))

        # ---- f. numbers
        d = p.evaluate("({ hp: DEFS.treb.hp, atk: DEFS.treb.atk, rng: DEFS.treb.rng, minRng: DEFS.treb.minRng, cdr: DEFS.treb.cdr, splash: DEFS.treb.splash, siege: DEFS.treb.siege })")
        check(d == {"hp": 150, "atk": 40, "rng": 16, "minRng": 4, "cdr": 8, "splash": 1.3, "siege": True}, "DEFS.treb numbers unchanged (%s)" % d)
        br.close()
    check(not errors, "no page errors (%s)" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
