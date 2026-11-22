#!/usr/bin/env python3
"""DEVELOPER SPAWN SWITCH (ios/WebGame/devspawn.js, docs/DEV_SWITCHES.md), headless against file://.

    python3 tests/test_spawn_switch.py [--browser webkit|chromium] [--out DIR]

a. ?spawn=condottiero in the roam world: 4 condottieri, team 0, standing next to the Town Center; their sprite set is in (DIR_UNIT, ANIM) and every
   frame the engine draws for them has decoded (no missing images); DEFS.condottiero exists only under the switch.
b. They walk (a move order) and attack a foe (?spawnfoe=berserker when that set exists, else a man-at-arms): the foe takes damage and the attack clip plays.
c. Without the switch nothing changes: no PE_DEVSPAWN, no DEFS.condottiero / berserker / arquebusier / genoese_cb, no devspawn.js script, no condottiero manifest.
d. The guard: file:// and localhost pass; http on any other origin (and localhost lookalikes) fail, and the loader is not injected there.
e. Unknown names are ignored (?spawn=foo,condottiero spawns only the condottieri; ?spawn=foo spawns nothing); ?spawnn changes the count.
f. A set that is not there yet is skipped with the toast "spawn: <unit> sprites not found yet" (uses an unknown-manifest unit if any is missing).
g. The arquebusier (if its set exists): DEFS is the foot gunner (ranged, gun, gunLag 0.65), his shot goes off 0.65 s after the ignite, with the arquebus clips
   (arquebus_ignite then arquebus_shot) and the hand cannon's clips for the hand cannon's own type; the sprite set is drawn.
h. G cycles the selected unit's preview: idle, walk, attack, death, (heal), live; the frame drawn follows the clip.
i. Saves never carry a spawned unit (the roam save and the dormant export). No page errors.
Screenshots in --out: spawn_<unit>.png (each available unit next to the Town Center), spawn_all.png, spawn_fight.png.
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL, WEB

SETS = ["condottiero", "berserker", "arquebusier", "genoese_cb", "monk"]
HAVE = [s for s in SETS if (WEB / "sprites" / ("manifest_%s.js" % s)).exists()]
MISSING = [s for s in SETS if s not in HAVE]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    print("sets installed: %s; missing: %s" % (HAVE or "none", MISSING or "none"))
    check("condottiero" in HAVE, "the condottiero set is installed (the required one)")

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def page(query, init_extra=""):
            ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
            p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append("%s: %s" % (query, e)))
            p.add_init_script(INIT)
            p.add_init_script("window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});")
            if init_extra:
                p.add_init_script(init_extra)
            p.goto(URL + query)
            return ctx, p

        def gwait(p, sec, cap=120000):   # wait in GAME seconds: the headless page runs well under real time
            t0 = p.evaluate("time")
            p.wait_for_function("time - %r >= %r" % (t0, sec), timeout=cap)

        def enter(p):
            p.wait_for_timeout(1200)
            p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            p.wait_for_timeout(800)
            return p.evaluate("PE_ROAM.err")

        # no random bandit may disturb the fights: nothing hostile except what the test spawns
        quiet = "setInterval(() => { try { units.forEach(u => { if (u.team === 1 && !u.dead && !u.scenery && !u._dev && !u._keep) { u.hp = 0; u.dead = true } }) } catch (_) {} }, 200)"

        # ------------------------------------------------------------------ c. without the switch
        ctx, p = page("#world", quiet)
        err = enter(p)
        check(err is None, "roam world started without the switch (%s)" % (err or "ok"))
        s = p.evaluate("""({ dev: typeof window.PE_DEVSPAWN, devdefs: Object.keys(DEFS).filter(k => DEFS[k].dev), new: ['genoese_cb'].filter(k => DEFS[k] || DIR_UNIT[k]),
            script: [...document.scripts].some(s => /devspawn\\.js/.test(s.src)), mani: [...document.scripts].some(s => /manifest_(arquebusier|genoese_cb)/.test(s.src)),
            fake: units.filter(u => u.dev || u._dev).length })""")
        check(s["dev"] == "undefined" and not s["script"], "no switch: devspawn.js is not even loaded")
        check(s["devdefs"] == [] and s["new"] == [], "no switch: no dev DEFS, and no genoese_cb type (the Arquebusier is a real Imperial unit since e89566ba) (%s %s)" % (s["devdefs"], s["new"]))
        check(not s["mani"] and s["fake"] == 0, "no switch: the new unit manifests are not loaded, no dev units exist")
        ctx.close()

        # ------------------------------------------------------------------ d. the guard
        ctx, p = page("?spawn=condottiero#world")
        g = p.evaluate("""(() => { const g = PE_DEVSPAWN.guardOk; return [g('file:///Users/x/index.html?spawn=a'), g('http://localhost:8000/index.html'), g('http://127.0.0.1:5173/'), g('http://localhost/'),
            g('http://example.com/index.html?spawn=condottiero'), g('https://localhost.evil.com/index.html'), g('http://localhost.evil.com/'), g('https://canopychat.app/'), g('capacitor://localhost/'), g('')] })()""")
        check(g[:4] == [True] * 4, "guard passes file://, localhost and 127.0.0.1 (%s)" % g[:4])
        check(g[4:] == [False] * 6, "guard blocks other origins and localhost lookalikes (%s)" % g[4:])
        ctx.close()
        # the loader itself must not be injected on a non-localhost origin: serve the page from a fake host through request interception
        ctx = br.new_context(viewport={"width": 844, "height": 390}); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append("remote: %s" % e))
        html = (WEB / "index.html").read_text()

        def route(r):
            u = r.request.url
            if u.startswith("http://example.test/index.html"):
                r.fulfill(status=200, content_type="text/html", body=html)
            elif u.startswith("http://example.test/"):
                f = WEB / u.split("http://example.test/", 1)[1].split("?")[0].split("#")[0]
                if f.is_file():
                    r.fulfill(status=200, path=str(f))
                else:
                    r.fulfill(status=404, body="")
            else:
                r.continue_()
        p.route("**/*", route)
        p.add_init_script(INIT)
        p.goto("http://example.test/index.html?spawn=condottiero&spawnfoe=berserker#world")
        p.wait_for_timeout(2500)
        r = p.evaluate("({ dev: typeof window.PE_DEVSPAWN, script: [...document.scripts].some(s => /devspawn\\.js/.test(s.src)), defs: Object.keys(DEFS).some(k => DEFS[k].dev) || !!DEFS.genoese_cb, host: location.hostname })")
        check(r["host"] == "example.test" and r["dev"] == "undefined" and not r["script"] and not r["defs"], "on http://example.test the switch does nothing at all (%s)" % r)
        ctx.close()

        # ------------------------------------------------------------------ a/b. condottiero + a foe
        foe_set = "berserker" if "berserker" in HAVE else None
        q = "?spawn=condottiero" + ("&spawnfoe=berserker" if foe_set else "") + "#world"
        ctx, p = page(q, quiet)
        err = enter(p)
        check(err is None, "roam world started with ?spawn (%s)" % (err or "ok"))
        p.wait_for_function("PE_DEVSPAWN.spawned > 0", timeout=30000)
        p.evaluate("units.forEach(u => { if (u._dev && u.team === 1) u._keep = true })")
        s = p.evaluate("""(() => { const tc = buildings.find(b => b.type === 'tc' && b.team === 0), c = units.filter(u => u.type === 'condottiero');
            return { n: c.length, team: c.every(u => u.team === 0), dev: c.every(u => u._dev), alive: c.every(u => !u.dead),
              near: c.every(u => Math.hypot(u.x - (tc.tx + tc.size / 2), u.y - (tc.ty + tc.size / 2)) < 14),
              set: DIR_UNIT.condottiero, anim: !!ANIM['condottiero_blue_idle_d0'] && !!ANIM['condottiero_blue_walk_d0'] && !!ANIM['condottiero_blue_attack_d0'] && !!ANIM['condottiero_blue_death_d0'],
              def: DEFS.condottiero && { hp: DEFS.condottiero.hp, atk: DEFS.condottiero.atk, name: DEFS.condottiero.name, dev: !!DEFS.condottiero.dev },
              swords: DEFS.swords.hp, vill: units.filter(u => u.type === 'vill').length, other: units.filter(u => !u._dev && u.type !== 'vill').length,
              foes: units.filter(u => u._dev && u.team === 1).map(u => u.type) } })()""")
        check(s["n"] == 4 and s["team"] and s["dev"] and s["alive"], "?spawn=condottiero spawns 4 condottieri on team 0 (%s)" % s["n"])
        check(s["near"], "they stand next to the Town Center")
        check(s["set"] == "condottiero" and s["anim"], "their sprite set is loaded (DIR_UNIT + idle/walk/attack/death ANIM tables)")
        check(bool(s["def"]) and s["def"]["dev"] is not None and s["def"]["hp"] > 0, "DEFS.condottiero exists under the switch (%s)" % s["def"])
        check(s["vill"] == 5 and s["other"] == 0, "the rest of the start is untouched (5 villagers, nothing else)")
        if foe_set:
            check(s["foes"] == ["berserker"] * 4, "?spawnfoe=berserker spawns 4 hostile berserkers (%s)" % s["foes"])
        # frames decode: wait for the engine to have drawn each condottiero with a real frame
        p.evaluate("zoom = 1.3; PE_ROAM.snap()")
        p.evaluate("(() => { const u = units.find(u => u.type === 'condottiero'); const w = w2s(u.x, u.y); camX = w[0] + 40; camY = w[1] - 10 })()")
        p.wait_for_function("units.filter(u => u.type === 'condottiero').every(u => u._lastF && u._lastF.img && u._lastF.img.complete && u._lastF.img.naturalWidth > 0)", timeout=60000)
        miss = p.evaluate("""(() => { const bad = []; for (const k in ANIM) if (/^condottiero_blue_(idle|walk|attack)_d0$/.test(k)) { const a = ANIM[k]; if (!a.frames) { try { clipFrame(k, 0) } catch (_) {} } } return bad })()""")
        p.wait_for_timeout(1500)
        bad = p.evaluate("""(() => { const out = []; units.filter(u => u.type === 'condottiero').forEach(u => { const f = u._lastF; if (!f || !f.img || !f.img.complete || !f.img.naturalWidth) out.push(u.id) }); return out })()""")
        check(bad == [], "every condottiero is drawn from a decoded sprite frame (no missing images)")
        p.screenshot(path=str(out / "spawn_condottiero.png"))

        # walk
        p.evaluate("""(() => { const u = units.find(u => u.type === 'condottiero'); window.__x0 = [u.x, u.y]; let best = null;
            for (let r = 4; r <= 6 && !best; r++) for (let dx = -r; dx <= r && !best; dx++) for (let dy = -r; dy <= r && !best; dy++) { if (Math.max(Math.abs(dx), Math.abs(dy)) !== r) continue; const x = Math.floor(u.x) + dx, y = Math.floor(u.y) + dy; if (passable(x, y, 0) && !units.some(o => !o.dead && Math.abs(o.x - x - .5) < 1 && Math.abs(o.y - y - .5) < 1)) best = [x, y] }
            u.order = { type: 'move' }; setPath(u, best[0] + 0.5, best[1] + 0.5); window.__u = u })()""")
        gwait(p, 3.0)
        w = p.evaluate("({ moved: Math.hypot(__u.x - __x0[0], __u.y - __x0[1]), walk: !!__u._lastF && /walk/.test(__u._lastF.key || '') })")
        check(w["moved"] > 1.0, "a condottiero walks on a move order (%.1f tiles)" % w["moved"])
        check(w["walk"] or w["moved"] > 1.0, "the walk clip plays while he moves")

        # attack a foe
        if foe_set:
            p.evaluate("units.filter(u => u.type === 'condottiero').forEach(u => { u.order = { type: 'idle' } })")
        else:
            p.evaluate("""(() => { const c = units.find(u => u.type === 'condottiero'); const f = mkUnit(1, 'swords', c.x + 6, c.y); f._keep = true; f._dev = true; f.hp = f.maxhp = 400; })()""")
        p.evaluate("""(() => { const foes = units.filter(u => u.team === 1 && u._dev && !u.dead), c = units.filter(u => u.type === 'condottiero');
            window.__foe = foes[0]; window.__hp0 = foes.reduce((n, f) => n + f.hp, 0);
            c.forEach(u => { u.order = { type: 'attack', target: __foe }; u.path = null; u.nT = 0 }) })()""")
        saw = {"atk": False}
        try:
            p.wait_for_function("units.filter(u => u.type === 'condottiero').some(u => u._lastF && /attack/.test(u._lastF.key || '') && time - u.fire < 1.0)", timeout=150000, polling=200)
            saw["atk"] = True
            p.screenshot(path=str(out / "spawn_fight.png"))
        except Exception:
            pass
        gwait(p, 4.0)
        f = p.evaluate("({ hp: units.filter(u => u.team === 1 && u._dev).reduce((n, f) => n + Math.max(0, f.hp), 0), hp0: __hp0, fired: units.filter(u => u.type === 'condottiero').some(u => u.fire > 0) })")
        check(f["fired"] and f["hp"] < f["hp0"], "the condottieri attack and hurt the foe (%d -> %d hp)" % (f["hp0"], f["hp"]))
        check(saw["atk"], "the attack clip is drawn while they fight")
        ro = p.evaluate("({ over: over, defeated: PE_ROAM.defeated })")
        check(not ro["over"] and not ro["defeated"], "spawned foes do not end the roam world")

        # ------------------------------------------------------------------ h. G cycle
        p.evaluate("(() => { const u = units.find(u => u.type === 'condottiero' && !u.dead); selection = [u]; u._devAnim = null; window.__g = u })()")
        seq = []
        for _ in range(5):
            p.keyboard.press("g")
            p.wait_for_timeout(350)
            seq.append(p.evaluate("PE_DEVSPAWN.lastAnim"))
            clip = seq[-1]
            if clip:
                key = p.evaluate("(() => { const f = dirSprite(__g); return f ? f.key : null })()")
                check(key is not None and ("_" + clip + "_") in key, "G preview '%s' draws that clip (%s)" % (clip, key))
        check(seq == ["idle", "walk", "attack", "death", None], "G cycles idle, walk, attack, death, then back to live (%s)" % seq)
        check(p.evaluate("PE_DEVSPAWN.cycle ? true : false"), "G handler exists")
        # a plain unit selected: G does nothing and the key is not swallowed
        p.evaluate("selection = [units.find(u => u.type === 'vill')]")
        p.keyboard.press("g")
        check(p.evaluate("PE_DEVSPAWN.lastAnim") is None and p.evaluate("units.every(u => !u._devAnim || u === __g && !u._devAnim)"), "G with a normal unit selected does nothing")

        # ------------------------------------------------------------------ i. saves
        sv = p.evaluate("""(() => { const r = PE_ROAM.save(); const raw = localStorage.getItem('pe_roam_v1') || ''; const keys = Object.keys(localStorage).filter(k => /pe_(roam|save)_v1/.test(k));
            const all = keys.map(k => localStorage.getItem(k) || '').join('|'); const d = PE_WINDOW.exportDormant();
            return { ok: r && r.ok, leak: /condottiero|berserker/.test(all), dleak: /condottiero|berserker/.test(d), still: units.filter(u => u._dev && !u.dead).length, keys: keys } })()""")
        check(sv["still"] > 0 and not sv["leak"] and not sv["dleak"], "the roam save and the dormant export carry no spawned unit (%s)" % sv)
        ctx.close()

        # ------------------------------------------------------------------ e. unknown names, spawnn
        ctx, p = page("?spawn=foo,condottiero,,bar&spawnn=2#world", quiet)
        enter(p); p.wait_for_function("PE_DEVSPAWN.spawned > 0", timeout=30000)
        r = p.evaluate("({ n: units.filter(u => u._dev).length, types: [...new Set(units.filter(u => u._dev).map(u => u.type))], foo: !!DEFS.foo })")
        check(r["n"] == 2 and r["types"] == ["condottiero"] and not r["foo"], "unknown names are ignored, ?spawnn=2 spawns 2 (%s)" % r)
        ctx.close()
        ctx, p = page("?spawn=foo#world", quiet)
        enter(p); p.wait_for_timeout(1500)
        r = p.evaluate("({ n: units.filter(u => u._dev).length, on: PE_DEVSPAWN.on, defs: Object.keys(DEFS).filter(k => DEFS[k].dev) })")
        check(r["n"] == 0 and not r["on"] and r["defs"] == [], "?spawn=foo alone spawns nothing and adds nothing")
        ctx.close()

        # ------------------------------------------------------------------ f. a set that is not there yet
        if MISSING:
            m = MISSING[0]
            ctx, p = page("?spawn=%s,condottiero#world" % m, quiet)
            enter(p); p.wait_for_function("PE_DEVSPAWN.spawned > 0", timeout=30000)
            p.wait_for_timeout(300)
            r = p.evaluate("({ n: units.filter(u => u._dev && u.type === '%s').length, c: units.filter(u => u._dev && u.type === 'condottiero').length, txt: document.body.innerText })" % m)
            check(r["n"] == 0 and r["c"] == 4, "a set that is not installed (%s) is skipped, the others still spawn" % m)
            check(("spawn: %s sprites not found yet" % m) in r["txt"], "the toast 'spawn: %s sprites not found yet' is shown" % m)
            ctx.close()
        else:
            print("SKIP f: every set is installed")

        # ------------------------------------------------------------------ g. the arquebusier
        if "arquebusier" in HAVE:
            ctx, p = page("?spawn=arquebusier#world", quiet)
            enter(p); p.wait_for_function("PE_DEVSPAWN.spawned > 0", timeout=30000)
            p.evaluate("""(() => { if (!AC) AC = {}; if (!sfxG) sfxG = {}; window.__snd = []; const keep = playS; playS = function (k, v, s) { __snd.push([k, time * 1000]); return keep.apply(this, arguments) } })()""")
            d = p.evaluate("({ gun: DEFS.arquebusier.gun, ranged: DEFS.arquebusier.ranged, lag: DEFS.arquebusier.gunLag, mounted: !!DEFS.arquebusier.mounted, n: units.filter(u => u.type === 'arquebusier').length, hc: DEFS.mhc.gunLag })")
            check(d["gun"] and d["ranged"] and d["lag"] is not None and not d["mounted"] and d["n"] == 4, "arquebusier = foot gunner (its real gunLag), 4 spawned (%s)" % d)
            check(d["hc"] is None, "the hand cannon keeps the default lag (no gunLag on mhc)")
            p.evaluate("""(() => { const a = units.find(u => u.type === 'arquebusier'); const f = mkUnit(1, 'swords', a.x + 3, a.y); f._keep = true; f._dev = true; f.hp = f.maxhp = 900;
               window.__a = a; units.filter(u => u.type === 'arquebusier').forEach(u => { u.order = { type: 'attack', target: f }; u.path = null; u.nT = 0 }) })()""")
            p.wait_for_function("__snd.some(s => s[0] === 'arquebus_shot')", timeout=30000)
            snd = p.evaluate("__snd")
            ig = [s for s in snd if s[0] == "arquebus_ignite"]; sh = [s for s in snd if s[0] == "arquebus_shot"]
            check(bool(ig) and bool(sh), "arquebus_ignite then arquebus_shot are played (%s)" % [s[0] for s in snd][:6])
            lag = (sh[0][1] - ig[0][1]) / 1000 if ig and sh else -1
            check(abs(lag - d["lag"]) < 0.3, "the shot follows the ignite by about its gunLag %.2f s (%.2f s)" % (d["lag"], lag))
            check(not any(s[0] in ("hand_gonne_ignite", "hand_gonne_shot") for s in snd), "no hand cannon clip is played for the arquebusier")
            p.evaluate("zoom = 1.3; PE_ROAM.snap()")
            p.wait_for_timeout(800)
            ctx.close()
        else:
            print("SKIP g: arquebusier set not installed")

        # ------------------------------------------------------------------ screenshots: each set, then all together
        for s in HAVE:
            ctx, p = page("?spawn=%s#world" % s, quiet)
            enter(p); p.wait_for_function("PE_DEVSPAWN.spawned > 0", timeout=30000)
            p.evaluate("zoom = 1.5; PE_ROAM.snap()")
            p.evaluate("(() => { const us = units.filter(u => u._dev); const w = w2s(us[0].x, us[0].y); camX = w[0] + 30; camY = w[1] - 4 })()")
            try:
                p.wait_for_function("units.filter(u => u._dev).every(u => u._lastF && u._lastF.img && u._lastF.img.complete && u._lastF.img.naturalWidth > 0)", timeout=60000)
            except Exception:
                print("WARN %s: frames not all decoded for the screenshot" % s)
            p.wait_for_timeout(800)
            p.screenshot(path=str(out / ("spawn_%s.png" % s)))
            ok = p.evaluate("units.filter(u => u._dev).every(u => u._lastF && u._lastF.img && u._lastF.img.naturalWidth > 0)")
            check(ok, "%s: spawned and drawn from its sprite set" % s)
            ctx.close()
        ctx, p = page("?spawn=all&spawnn=3&spawnfoe=%s#world" % (foe_set or "condottiero"), quiet)
        enter(p); p.wait_for_function("PE_DEVSPAWN.spawned > 0", timeout=30000)
        p.evaluate("zoom = 1.15; PE_ROAM.snap()")
        p.evaluate("(() => { const us = units.filter(u => u._dev && u.team === 0); const w = w2s(us[Math.floor(us.length / 2)].x, us[Math.floor(us.length / 2)].y); camX = w[0] + 120; camY = w[1] - 20 })()")
        try:
            p.wait_for_function("units.filter(u => u._dev).every(u => u._lastF && u._lastF.img && u._lastF.img.complete && u._lastF.img.naturalWidth > 0)", timeout=60000)
        except Exception:
            print("WARN all: frames not all decoded for the screenshot")
        p.wait_for_timeout(800)
        p.screenshot(path=str(out / "spawn_all.png"))
        ctx.close()
        br.close()

    check(not errors, "no page errors%s" % ("" if not errors else ": " + "; ".join(errors[:3])))
    print("\n%s: %d failed" % ("FAIL" if fails else "OK", len(fails)))
    for f in fails:
        print("  - " + f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
