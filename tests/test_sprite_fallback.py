#!/usr/bin/env python3
"""THE FIGURE BUG (owner reports 2026-11-21, twice: "like the sprites didn't render"): some units were drawn as the flat vector puppet
(drawUnit's procedural figure) beside units with their real baked sprites, and stayed that way. Cause: a sprite PNG whose request failed
once (aborted / timed out on a slow or busy connection) left its clip `failed` for good, an errored Image was never replaced, and a unit
of a failed set (or a red unit whose team mask failed) drew the vector figure until a reload.  Headless, against an http.server of
ios/WebGame (localhost, so ?spawn= works), WebKit and Chromium:

    python3 tests/test_sprite_fallback.py [--browser webkit|chromium|both] [--out DIR]

a. 5 percent of the sprite requests (units, masks: seeded) are aborted: every baked unit type of both teams in the roam world is drawn
   with its sprite; the vector-figure counter (window.__figFallback) is 0 throughout and the loading-silhouette counter (window.__figLoading)
   returns to 0 within 60 s; the engine retried (window.__imgRetries > 0).
b. A stalled network (sprite requests held, then released): while held the units are NEUTRAL SILHOUETTES (__figLoading > 0) and never the
   vector figure (__figFallback stays 0); after the release every unit has its sprite.
c. A blackout (every sprite request aborted for 2.5 s, then restored): the units recover on their own (no reload).
d. Every baked set x both teams x all 8 facings of idle has a frame (red = blue + mask tint, so a mask or tint failure shows here).
e. Developer-spawned units (?spawn=all) with 5 percent aborts: all drawn with sprites.
f. Units waking from a dormant chunk (parkUnit, then wakeUnits) draw sprites; the roster idle clips of both teams get queued (PELoad).
h. node --check passes on every sprites/manifest_*.js (a syntax error in manifest_masks.js, as at 4c225418, drops every team mask: red units lose
   their tint) and a missing mask table draws the blue frames (window.__teamFallback), never the vector figure.
g. A type with no baked art at all is the only thing allowed on the vector figure (counted in __figFallback, listed as INFO).
No page errors (but the audio decode error Linux WebKit always raises).
"""
import argparse, functools, http.server, random, socketserver, sys, threading, time
from pathlib import Path

try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "ios" / "WebGame"

INIT = ("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');"
        "localStorage.setItem('pe_first_run','1')}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;")

# every baked unit type of the field: DEFS entries that move (spd) and have a DIR_UNIT mapping; the ones whose set is not in the manifest are listed apart
TYPES = """() => Object.keys(DEFS).filter(t => DEFS[t].spd !== undefined && DIR_UNIT[t] && t !== 'treb' && !DEFS[t].size)"""

SPAWN = """(arg) => {   // arg: {types, teams}: one unit of each type and team on free ground around the Town Center, near-immortal and idle
    const S = PE_WINDOW.state(), tc = buildings.find(b => b.type === 'tc' && b.team === 0 && !b.scenery);
    const walk = (lx, ly) => { const gx = Math.floor(lx + S.ox), gy = Math.floor(ly + S.oy), gi = gy * S.G + gx; return S.T[gi] < 2 && !(S.FL[gi] & 4) && canPlace(Math.floor(lx), Math.floor(ly), 1); };
    const spots = []; for (let rr = 4; rr < 16 && spots.length < 90; rr += 1.5) for (let a = 0; a < 24; a++) { const x = tc.cx + Math.cos(a / 24 * 6.283) * rr, y = tc.cy + Math.sin(a / 24 * 6.283) * rr * 0.8;
        if (walk(x, y) && spots.every(q => Math.hypot(q[0] - x, q[1] - y) > 1.7)) spots.push([x, y]); }
    const made = []; let i = 0;
    for (const t of arg.types) for (const team of arg.teams) { const q = spots[i++]; if (!q) break; const u = mkUnit(team, t, q[0], q[1]); u.hp = u.maxhp = 1e6; u._keep = true; u.order = { type: 'idle' }; made.push(u.id); }
    return made;
}"""

FRAME = """(ids) => {   // the camera on the spawned units, zoomed out to hold them all
    zoom = 0.62; const us = units.filter(u => ids.includes(u.id)); const pts = us.map(u => w2s(u.x, u.y));
    camX = pts.reduce((n, q) => n + q[0], 0) / pts.length; camY = pts.reduce((n, q) => n + q[1], 0) / pts.length - 10;
    return us.filter(u => { const q = w2s(u.x, u.y), sx = (q[0] - camX) * zoom + cw / 2, sy = (q[1] - camY) * zoom + ch / 2; return sx > 20 && sy > 60 && sx < cw - 20 && sy < ch - 20; }).map(u => u.id);
}"""

PROBE = """(ids) => {   // two frames drawn by hand; the counter deltas; and the spawned units that are not on a baked frame
    const f0 = window.__figFallback | 0, l0 = window.__figLoading | 0; render(); render();
    const us = units.filter(u => ids.includes(u.id));
    return { fb: (window.__figFallback | 0) - f0, ld: (window.__figLoading | 0) - l0, retries: window.__imgRetries | 0,
        nodir: us.filter(u => !u._dir && setKnown(dirSet(rideSet(u)))).map(u => u.type + '/' + u.team),
        noart: us.filter(u => !setKnown(dirSet(rideSet(u)))).map(u => u.type + '/' + u.team), n: us.length };
}"""

DBG = """(ids) => units.filter(u => ids.includes(u.id) && !u._dir).map(u => { const set = dirSet(rideSet(u)), d = dirIndex(u.hd), o = { type: u.type, team: u.team, set, hold: u._hold, d };
    for (const c of ['idle', 'walk']) { const t = teamAnim(set, u.team, c, d); o[c] = t ? { k: t.k, mc: !!t.mc, failed: !!t.a.failed, ready: t.a.ready, frames: t.a.frames ? t.a.frames.map(f => f.complete && f.naturalWidth ? 1 : f._err ? 'E' : 0).join('') : null,
        mask: t.mc ? (TMASKI[t.mc.file] ? (TMASKI[t.mc.file]._err ? 'ERR' : TMASKI[t.mc.file].complete ? 'ok' : 'loading') : 'none') : null } : null; }
    return o; })"""

SETS = """() => { const sets = []; for (const k in ANIM) { const m = /^(.+)_blue_idle_d0$/.exec(k); if (m) sets.push(m[1]); } return sets.filter(s => !/^animal_/.test(s)); }"""

COVER = """(sets) => {   // every set x team x facing: a frame of idle (the red ones through the mask tint)
    const bad = []; for (const s of sets) for (const team of [0, 1]) for (let d = 0; d < 8; d++) { const t = teamAnim(s, team, 'idle', d); if (!t) { bad.push(s + '/' + team + '/d' + d + ' (no clip)'); continue; }
        const f = dirFrame(s, team, 'idle', d, 0); if (!f) bad.push(s + '/' + team + '/d' + d); }
    return bad;
}"""

DORM = """(arg) => {   // units asleep in a dormant chunk, woken by hand (the marching party arriving, a tap)
    const made = [], tc = buildings.find(b => b.type === 'tc' && b.team === 0 && !b.scenery), S = PE_WINDOW.state();
    arg.types.forEach((t, i) => { const u = mkUnit(arg.team, t, tc.cx + 4 + (i % 6) * 1.9, tc.cy + 6 + Math.floor(i / 6) * 1.9); u.hp = u.maxhp = 1e6; made.push(u); });
    made.forEach(u => PE_WINDOW.parkUnit(u)); const parked = PE_WINDOW.dormantCounts().units;
    const woke = PE_WINDOW.wakeUnits(made); made.forEach(u => { u.order = { type: 'idle' }; u._keep = true; });
    return { ids: made.map(u => u.id), parked, woke };
}"""


def shot(p, path):
    try:
        p.screenshot(path=path, timeout=90000)
    except Exception as e:
        print("INFO  screenshot skipped: %s" % str(e)[:80], flush=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def handle(self):
        try:
            super().handle()
        except (ConnectionError, BrokenPipeError):
            pass   # the page aborted the request (that is the test)


def serve():
    handler = functools.partial(Quiet, directory=str(WEB))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="both")
    ap.add_argument("--out", default="/tmp/sprite_fallback")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    srv = serve(); base = "http://localhost:%d/index.html" % srv.server_address[1]
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg, flush=True)
        if not ok:
            fails.append(msg)

    # h. every manifest is valid JavaScript
    import subprocess
    bad = []
    for f in sorted((WEB / "sprites").glob("manifest_*.js")):
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
        if r.returncode:
            bad.append("%s: %s" % (f.name, (r.stderr.strip().splitlines() or ["?"])[0:3]))
    import re
    gone = []
    for f in sorted((WEB / "sprites").glob("manifest_*.js")):
        for png in sorted(set(re.findall(r'"([^"]+\.png)"', f.read_text()))):
            if not (WEB / "sprites" / png).exists():
                gone.append("%s: %s" % (f.name, png))
    check(not gone, "h: every PNG listed in every manifest_*.js exists on disk, red included (%d missing: %s)" % (len(gone), gone[:3]))
    check(not bad, "h: node --check passes on every sprites/manifest_*.js (%s)" % (bad or "all valid"))

    class Net:
        """the network the page sees: abort a share of the sprite requests, hold them, or black them out"""
        def __init__(self):
            self.rng = random.Random(7); self.p = 0.0; self.hold = False; self.black = False; self.held = []; self.aborted = 0; self.seen = 0

        def __call__(self, route):
            u = route.request.url
            if "/sprites/" not in u or not u.endswith(".png"):
                return route.continue_()
            self.seen += 1
            if self.black or (self.p and self.rng.random() < self.p):
                self.aborted += 1
                return route.abort()
            if self.hold:
                self.held.append(route)
                return
            return route.continue_()

        def release(self):
            self.hold = False
            for r in self.held:
                try:
                    r.continue_()
                except Exception:
                    pass
            self.held = []

    def open_world(br, query="", net=None, vw=1500, vh=900):
        ctx = br.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append("%s: %s" % (query, e)))
        p.add_init_script(INIT)
        if net is not None:
            p.route("**/*", net)
        p.goto(base + query + "#world", wait_until="domcontentloaded", timeout=60000)
        p.wait_for_timeout(1500)
        p.evaluate("PE_ROAM.begin()")
        p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000)
        p.wait_for_timeout(800)
        return ctx, p

    def settle(p, ids, secs, allow_fb=False):
        """poll until no unit of ids draws a loading figure / vector figure; returns (seconds, last probe)"""
        t0 = time.time(); r = None
        while time.time() - t0 < secs:
            p.evaluate(FRAME, ids)   # the world keeps running: keep the camera on the units
            r = p.evaluate(PROBE, ids)
            if r["fb"] == 0 and r["ld"] == 0 and not r["nodir"]:
                return time.time() - t0, r
            p.wait_for_timeout(400)
        try:
            print("INFO  stuck units: %s" % p.evaluate(DBG, ids), flush=True)
        except Exception as e:
            print("INFO  debug failed %s" % e, flush=True)
        return None, r

    with sync_playwright() as pw:
        for bname in (["webkit", "chromium"] if a.browser == "both" else [a.browser]):
            print("=== %s ===" % bname, flush=True)
            br = getattr(pw, bname).launch()

            # ---- a. 5 percent aborted
            net = Net(); net.p = 0.05
            ctx, p = open_world(br, "", net)
            types = p.evaluate(TYPES)
            known = [t for t in types if p.evaluate("(t) => setKnown(dirSet(rideSet({type: t, team: 0})))", t)]
            check(len(known) >= 8, "%s: %d baked unit types in DEFS (%s)" % (bname, len(known), ",".join(known)))
            print("INFO  types in DEFS+DIR_UNIT without a baked set: %s" % [t for t in types if t not in known], flush=True)
            ids = p.evaluate(SPAWN, {"types": known, "teams": [0, 1]})
            vis = p.evaluate(FRAME, ids)
            check(len(vis) >= 0.85 * len(ids), "%s: %d of %d spawned units in view" % (bname, len(vis), len(ids)))
            first = p.evaluate(PROBE, vis)
            secs, r = settle(p, vis, 60)
            shot(p, path=str(out / ("abort5_%s.png" % bname)))
            check(secs is not None, "%s a: with 5%% of sprite requests aborted (%d of %d) every unit has its sprite within 60 s (%s s; left: loading %s, vector %s, no frame %s)"
                  % (bname, net.aborted, net.seen, "%.1f" % secs if secs is not None else "never", r and r["ld"], r and r["fb"], r and r["nodir"]))
            fb = p.evaluate("window.__figFallback | 0")
            check(fb == 0, "%s a: the vector figure was never drawn for a baked type (__figFallback %d)" % (bname, fb))
            check(net.aborted > 0 and (r or {}).get("retries", 0) > 0, "%s a: requests were aborted (%d) and the engine retried them (%s retries)" % (bname, net.aborted, (r or {}).get("retries")))
            print("INFO  first probe: loading %s vector %s" % (first["ld"], first["fb"]), flush=True)
            ctx.close()

            # ---- b. a stalled network, then released
            net = Net(); net.hold = True
            ctx, p = open_world(br, "", net)
            ids = p.evaluate(SPAWN, {"types": known, "teams": [0, 1]})
            vis = p.evaluate(FRAME, ids)
            p.wait_for_timeout(2500)
            r = p.evaluate(PROBE, vis)
            shot(p, path=str(out / ("stalled_%s.png" % bname)))
            check(r["ld"] > 0 and r["fb"] == 0 and (p.evaluate("window.__figFallback | 0") == 0),
                  "%s b: network stalled: %d loading silhouettes drawn, the vector figure never (vector %d)" % (bname, r["ld"], r["fb"]))
            net.release()
            secs, r = settle(p, vis, 90)
            shot(p, path=str(out / ("released_%s.png" % bname)))
            check(secs is not None, "%s b: after the stall is released every unit has its sprite (%s s; left %s)" % (bname, "%.1f" % secs if secs is not None else "never", r and r["nodir"]))
            ctx.close()

            # ---- c. a blackout, restored
            net = Net()
            ctx, p = open_world(br, "", net)
            net.black = True
            ids = p.evaluate(SPAWN, {"types": known[:12], "teams": [0, 1]})
            vis = p.evaluate(FRAME, ids)
            p.wait_for_timeout(2500)
            r = p.evaluate(PROBE, vis)
            net.black = False
            secs, r2 = settle(p, vis, 90)
            check(secs is not None and p.evaluate("window.__figFallback | 0") == 0,
                  "%s c: after a 2.5 s blackout (%d requests failed) the units recover by themselves (%s s; vector %d)" % (bname, net.aborted, "%.1f" % secs if secs is not None else "never", p.evaluate("window.__figFallback | 0")))
            ctx.close()

            # ---- d. every set x team x facing
            net = Net(); net.p = 0.03
            ctx, p = open_world(br, "", net)
            sets = p.evaluate(SETS)
            t0 = time.time(); bad = None
            while time.time() - t0 < 150:
                bad = p.evaluate(COVER, sets)
                if not bad:
                    break
                p.wait_for_timeout(700)
            check(not bad, "%s d: %d baked sets x blue/red x 8 facings all have an idle frame, red tinted from blue + mask (%.0f s; missing %s)" % (bname, len(sets), time.time() - t0, (bad or [])[:6]))
            ctx.close()

            # ---- h2. masks table gone: red draws blue frames, not the vector figure
            net = Net()
            ctx, p = open_world(br, "", net)
            p.evaluate("(() => { for (const k in TMASK) delete TMASK[k]; TANIM.clear(); })()")
            ids = p.evaluate(SPAWN, {"types": known[:10], "teams": [1]})
            vis = p.evaluate(FRAME, ids)
            secs, r = settle(p, vis, 60)
            check(secs is not None and p.evaluate("window.__figFallback | 0") == 0 and p.evaluate("window.__teamFallback | 0") > 0,
                  "%s h: with no mask table red units draw the blue frames (teamFallback %s, vector %s)" % (bname, p.evaluate("window.__teamFallback | 0"), p.evaluate("window.__figFallback | 0")))
            ctx.close()

            # ---- e. developer-spawned units
            net = Net(); net.p = 0.05
            ctx, p = open_world(br, "?spawn=all&spawnn=3", net)
            p.wait_for_timeout(2000)
            ids = p.evaluate("units.filter(u => u._dev && u.team === 0).map(u => u.id)")
            if ids:
                p.evaluate("(ids) => { units.filter(u => ids.includes(u.id)).forEach(u => { u.hp = u.maxhp = 1e6; u._keep = true }) }", ids)
                vis = p.evaluate(FRAME, ids)
                secs, r = settle(p, vis, 60)
                check(secs is not None, "%s e: %d developer-spawned units (%d in view), 5%% aborted: all drawn with sprites (%s s; left %s)" % (bname, len(ids), len(vis), "%.1f" % secs if secs is not None else "never", r and r["nodir"]))
            else:
                print("INFO  e: no developer units spawned (sets missing?)", flush=True)
            ctx.close()

            # ---- f. units waking from a dormant chunk; the roster is queued
            net = Net(); net.p = 0.05
            ctx, p = open_world(br, "", net)
            d0 = p.evaluate(DORM, {"types": known[:14], "team": 0})
            check(d0["parked"] >= 1, "%s f: %d units asleep in dormant chunks, %d woken" % (bname, d0["parked"], d0["woke"]))
            vis = p.evaluate(FRAME, d0["ids"])
            secs, r = settle(p, vis, 60)
            check(secs is not None, "%s f: the woken units draw sprites (%s s; left %s)" % (bname, "%.1f" % secs if secs is not None else "never", r and r["nodir"]))
            p.wait_for_timeout(11000)
            jobs = p.evaluate("PELoad.info().jobs")
            check(jobs >= 2 * len(known), "%s f: the roster of both teams is queued behind the match (%d clip jobs)" % (bname, jobs))
            ctx.close()
            br.close()
    srv.shutdown()
    check(not errors, "no page errors (%s)" % "; ".join(errors[:3]))
    print("\n%d failure(s)" % len(fails) if fails else "\nALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
