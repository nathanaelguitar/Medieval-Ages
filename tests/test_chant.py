#!/usr/bin/env python3
"""MAP MONASTERY CHANT (owner queue item 47; ios/WebGame/chant.js, roamenc.js; docs/CHANT_AUDIO.md).
Headless Chromium against file:// (Linux WebKit cannot decode the audio banks).

    python3 tests/test_chant.py [--out DIR]

a. The four playlist entries are files that exist in art/source/chant/ (copy that directory to
   the work tree, or this check names the missing files).
b. A trained unit inside the radius starts one of those files; the playback rate is within +-2%.
c. Distance fades: closer is louder, 14 tiles is quieter but audible, stepping outside 16 tiles
   does not cut (the gain is still above 0 on the first tick), and after a fade the level is 0.
d. Leaving sets a 3-5 s rest; re-entering during it stays silent, and the next play starts only
   after the rest. Six forced ends alternate with no-repeat-in-2 and a 3-5 s rest each time.
e. A hired mercenary beside a monastery never starts a chant; an enemy beside one does not
   either. Only team 0, trained, living, ungarrisoned units count.
f. A suspended AudioContext and an empty bank leave the game running and silent (no page error).
g. Every ~10 passes (the first at pass 10, then 8 to 12 apart) a full-piece pass plays the longest
   render of a different piece from the one just heard, at rate 1.0, using only bank keys.
h. The same game state replays the same key/full/rate sequence: selection is seeded, not Math.random.
"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "art" / "source" / "chant"
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()
INIT = ("try{if(!sessionStorage.getItem('__t')){sessionStorage.setItem('__t','1');localStorage.removeItem('pe_world_v1');}}catch(_){};"
        "try{localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1');}catch(_){};"
        "window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/chant_out")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    errors, console, fails = [], [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
        p.add_init_script(INIT)
        p.goto(URL + "#world")
        p.wait_for_timeout(1200)
        p.click("#mmWorld")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000)
        p.wait_for_timeout(800)

        def ev(js, arg=None):
            return p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        def ff(n, dt=0.05):
            return ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])
        def state():
            return ev("PE_CHANT.state()")

        check(ev("PE_ROAM.err") is None, "the roam world started")
        check(ev("!!window.PE_CHANT && typeof PE_CHANT.tick === 'function'"), "chant.js is loaded")

        # ---------------------------------------------------------------- a. files
        tracks = ev("PE_CHANT.tracks")
        check(len(tracks) == 4, "the playlist has four recordings")
        files = [t["file"] for t in tracks]
        missing = [f for f in files if not (SRC / f).is_file()]
        check(not missing, "every playlist file exists in art/source/chant/ (missing: %s)" % (missing or "none"))
        check(len(set(files)) == 4 and all(f.endswith(".ogg") and ("loop" in f) for f in files),
              "the four files are the loop OGGs named by the task: %s" % files)

        # ---------------------------------------------------------------- audio ready
        ev("initAudio(); acResume(); 0")
        p.wait_for_function("AC && AC.state === 'running'", timeout=10000)
        ev("loadBank('chant'); 0")
        p.wait_for_function("PE_CHANT.ready() === 4", timeout=30000)
        check(state()["ready"] == 4, "the chant bank decoded all four buffers")

        mon = ev("""() => { const l = PE_RENC.list('monastery').filter(q => PE_RENC.place(q.id)).sort((a, b) => a.d - b.d);
            const P = PE_RENC.place(l[0].id); return { id: l[0].id, gx: P.gx, gy: P.gy }; }""")
        ev("""([gx, gy]) => { PE_ROAM.teleport(gx, gy + 2); for (let i = 0; i < 16; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); 0 }""",
           [mon["gx"], mon["gy"]])
        b = ev("(id) => { const b = buildings.find(q => q.enc === id && q.use); return b ? { cx: b.cx, cy: b.cy, size: b.size } : null; }", mon["id"])
        check(b is not None, "the nearest map monastery is in the active window")

        def clear_own(keep=None):
            ev("""([id, keep]) => { const b = buildings.find(q => q.enc === id && q.use);
                for (const u of units) { if (u.team !== 0) continue; if (u.id === keep) continue; u.x = b.cx + 250; u.y = b.cy + 250; u.order = { type: 'idle' }; u.path = null; u.stance = 'stand'; }
                return 1; }""", [mon["id"], keep])
        def place(team, dx, dy, typ="swords"):
            return ev("""([id, team, typ, dx, dy]) => { const b = buildings.find(q => q.enc === id && q.use);
                const u = mkUnit(team, typ, b.cx + dx, b.cy + dy); u.order = { type: 'idle' }; u.stance = 'stand'; u.path = null; return u.id; }""",
                      [mon["id"], team, typ, dx, dy])
        def move(id_, dx, dy):
            ev("([id, dx, dy]) => { const u = units.find(x => x.id === id), b = buildings.find(q => q.enc === %s && q.use); u.x = b.cx + dx; u.y = b.cy + dy; u.path = null; u.order = { type: 'idle' }; return 1; }" % repr(mon["id"]),
               [id_, dx, dy])

        # ---------------------------------------------------------------- b. entering starts a chant
        clear_own()
        ev("PE_CHANT._reset(); 0")
        trained = place(0, 2, 0)
        ff(30)
        s0 = state()
        check(s0["playing"] and s0["key"] in [t["key"] for t in tracks] and s0["file"] in files,
              "a trained unit inside the radius starts a chant (%s)" % s0["file"])
        check(s0["level"] > 0, "the gain is audible at 2 tiles (%.3f)" % s0["level"])
        check(0.98 - 1e-9 <= s0["rate"] <= 1.02 + 1e-9, "the playback rate is within +-2%% (%.4f)" % s0["rate"])
        check(s0["endsAt"] > s0["time"] and s0["plays"] == 1, "one pass is scheduled and counted (%d)" % s0["plays"])

        # ---------------------------------------------------------------- c. distance fade
        move(trained, 14, 0)
        ff(40)
        s14 = state()
        check(s14["playing"] and 0 < s14["level"] < s0["level"],
              "14 tiles from the centre is quieter than 2 tiles (%.3f < %.3f)" % (s14["level"], s0["level"]))
        move(trained, 20, 0)
        ff(1)
        sOut1 = state()
        check(0 < sOut1["level"] < s14["level"],
              "stepping beyond the 16-tile radius does not cut: the first tick is still audible (%.3f)" % sOut1["level"])
        sOut = None
        for _ in range(40):
            ff(1)
            q = state()
            if not q["playing"]:
                sOut = q
                break
        check(sOut is not None, "the chant stops after the fade")
        check((not sOut["playing"]) and sOut["level"] == 0,
              "after the fade the chant is silent and stopped (level %.3f)" % sOut["level"])
        rest = sOut["restUntil"] - sOut["time"]
        check(2.99 <= rest <= 5.01, "leaving starts a 3-5 s rest (%.2f s)" % rest)
        prev_key = s0["key"]

        # ---------------------------------------------------------------- d. rest + alternation
        move(trained, 2, 0)
        ff(10)
        check(not state()["playing"], "re-entering during the rest stays silent")
        left = state()["restUntil"] - state()["time"]
        wait = int(math.ceil(max(0.0, left) / 0.05)) + 4
        ff(wait)
        sNext = state()
        check(sNext["playing"] and sNext["time"] >= sOut["restUntil"] - 0.051,
              "the next play starts only after the rest (%.2f s)" % (sNext["time"] - sOut["restUntil"]))
        check(sNext["key"] != prev_key, "the next play is a different recording (%s -> %s)" % (prev_key, sNext["key"]))

        keys = [sNext["key"]]
        rest_ok = True
        for _ in range(6):
            ev("PE_CHANT._end(); 0")
            st_end = state()
            r = st_end["restUntil"] - st_end["time"]
            rest_ok = rest_ok and (2.99 <= r <= 5.01)
            ff(115)
            st = state()
            if not st["playing"]:
                ff(40); st = state()
            keys.append(st["key"])
        check(rest_ok, "every forced track end is followed by a 3-5 s rest")
        repeat = [i for i in range(2, len(keys)) if keys[i] in keys[i - 2:i]]
        check(not repeat and all(k in [t["key"] for t in tracks] for k in keys),
              "no recording repeats within the last two picks: %s" % keys)

        # ------------------------------------------------ g. full-piece substitution every ~10 passes
        longest = ev("""() => { const m = {};
            for (const t of PE_CHANT.tracks) { const e = BANK[t.key]; const d = e && e.bufs && e.bufs[0] ? e.bufs[0].duration : 0;
              const p = t.key.split('_')[0]; if (!m[p] || d > m[p].d) m[p] = { key: t.key, d: d }; }
            return m; }""")
        ev("paused = true; PE_CHANT._reset(); 0")
        last_piece, last_plays = "", 0
        seq = []
        for _ in range(24):
            ev("PE_CHANT._end(); 0")
            ff(130)
            st = state()
            if not st["playing"]:
                ff(60); st = state()
            if st["plays"] > last_plays:
                seq.append(st)
                last_plays = st["plays"]
        check(len(seq) >= 22, "24 forced ends started %d passes" % len(seq))
        subs = [s for s in seq if s["fullPass"]]
        check(len(subs) >= 2, "a full piece substitutes about every ten passes (%d in %d)" % (len(subs), len(seq)))
        check(bool(subs) and subs[0]["plays"] == 10,
              "the first substitution is the 10th pass (%s)" % (subs[0]["plays"] if subs else "-"))
        gaps = [subs[i]["plays"] - subs[i - 1]["plays"] for i in range(1, len(subs))]
        check(all(8 <= g <= 12 for g in gaps), "later substitutions are 8 to 12 passes apart: %s" % gaps)
        bad = []
        for s in seq:
            pc = s["piece"]
            if s["fullPass"]:
                exp = longest.get(pc, {}).get("key")
                if not (pc != last_piece and s["key"] == exp and abs(s["rate"] - 1.0) < 1e-9):
                    bad.append((last_piece, s["key"], s["rate"]))
            last_piece = pc
        check(not bad, "each full piece is the longest render of a different piece, at rate 1.0 (bad: %s)" % bad[:2])
        plain = [s for s in seq if not s["fullPass"]]
        check(all(0.98 - 1e-9 <= s["rate"] <= 1.02 + 1e-9 for s in plain) and
              all(s["key"] in [t["key"] for t in tracks] for s in seq),
              "ordinary passes keep the +-2% jitter and every key is in the bank")

        # ------------------------------------------------ h. the same game state replays the same chant
        def twelve():
            ev("PE_CHANT._reset(); 0")
            ff(30)                      # pass 1, whether a render frame or this ff started it
            ev("PE_CHANT._end(); 0")    # consume it, so both runs start at pass 2
            out = []
            for _ in range(12):
                ff(130)
                st = state()
                out.append([st["key"], st["fullPass"], round(st["rate"], 6), st["plays"], st["subs"]])
                ev("PE_CHANT._end(); 0")
            return out
        run1 = twelve()
        run2 = twelve()
        check(len(run1) == 12 and run1 == run2,
              "the same game state replays the same 12 passes (%s)" % (run1[:2],))
        ev("paused = false; 0")

        # ---------------------------------------------------------------- e. hired, then enemy
        merc = ev("""() => { const l = PE_RENC.list('merc').filter(q => PE_RENC.place(q.id)).sort((a, b) => a.d - b.d);
            const P = PE_RENC.place(l[0].id); return { id: l[0].id, gx: P.gx, gy: P.gy }; }""")
        ev("([gx, gy]) => { PE_ROAM.teleport(gx, gy + 2); for (let i = 0; i < 16; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); 0 }",
           [merc["gx"], merc["gy"]])
        ev("AGE[0] = 3; res[0].g = 10000; 0")
        ev("(id) => { const b = buildings.find(q => q.enc === id && q.use); selection = [b]; refreshPanel(true); return !!b; }", merc["id"])
        hired_ok = ev("(id) => PE_RENC.use(id, 'Hire')", merc["id"])
        hired = ev("() => units.filter(u => u.team === 0 && u.hired).map(u => u.id)")
        check(hired_ok and len(hired) > 0, "a mercenary camp hired %d unit(s) and tagged them hired" % len(hired))

        ev("([gx, gy]) => { PE_ROAM.teleport(gx, gy + 2); for (let i = 0; i < 16; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); 0 }",
           [mon["gx"], mon["gy"]])
        ev("""([id, hids]) => { const b = buildings.find(q => q.enc === id && q.use);
            for (const u of units) { if (u.team !== 0) continue;
              if (hids.indexOf(u.id) >= 0) { u.x = b.cx + 2; u.y = b.cy; } else { u.x = b.cx + 250; u.y = b.cy + 250; }
              u.order = { type: 'idle' }; u.path = null; u.stance = 'stand'; }
            PE_CHANT._reset(); return 1; }""", [mon["id"], hired])
        ff(120)
        sHired = state()
        near_hired = ev("(ids) => { const b = buildings.find(q => q.enc === %s && q.use); return ids.every(id => { const u = units.find(x => x.id === id); return u && Math.hypot(u.x - b.cx, u.y - b.cy) < 10; }); }" % repr(mon["id"]), hired)
        check(near_hired, "the hired units stand beside the monastery")
        check((not sHired["playing"]) and sHired["key"] is None and sHired["level"] == 0,
              "a hired unit near a monastery does not start a chant")

        foe = place(1, 2, 0)
        clear_own()
        ff(80)
        sFoe = state()
        check((not sFoe["playing"]) and sFoe["key"] is None,
              "an enemy beside a monastery does not start a chant")
        ev("(id) => { const u = units.find(x => x.id === id); if (u) { u.dead = true; u.hp = 0; } return 1; }", foe)

        # ---------------------------------------------------------------- f. audio failures stay safe
        ev("PE_CHANT._reset(); 0")
        trained2 = place(0, 2, 0)
        ff(30)
        check(state()["playing"], "a chant runs before the blocked-autoplay check")
        p.evaluate("AC.suspend()")
        p.wait_for_function("AC.state === 'suspended'", timeout=5000)
        ff(40)
        sBlocked = state()
        check((not sBlocked["audio"]) and (not sBlocked["playing"]) and sBlocked["level"] == 0,
              "a suspended AudioContext leaves the game silent, not broken")
        p.evaluate("acResume()")
        p.wait_for_function("AC.state === 'running'", timeout=10000)

        ev("() => { for (const t of PE_CHANT.tracks) { if (BANK[t.key]) BANK[t.key].bufs = []; } PE_CHANT._end(); return 1; }")
        ff(130)
        sMissing = state()
        check((not sMissing["playing"]) and sMissing["ready"] == 0,
              "an empty bank is silent instead of throwing")
        check(not [x for x in errors if "chant" in x.lower()],
              "no chant page errors (%s)" % errors[:2])
        check(not [x for x in console if "chant" in x.lower()],
              "no chant console error (%s)" % console[:2])
        p.screenshot(path=str(Path(a.out) / "chant_monastery.png"))
        br.close()

    check(not errors, "no page errors (%s)" % errors[:3])
    print("\n%s" % ("ALL PASSED" if not fails else "FAILED: %d" % len(fails)))
    for f in fails:
        print(" -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
