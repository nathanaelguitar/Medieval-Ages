#!/usr/bin/env python3
"""Sliding active window spike (ios/WebGame/window.js + roam.js, behind #roam; docs/ENGINE_WINDOW_SPIKE.md), headless against file://.

    python3 tests/test_window_spike.py [--browser webkit|chromium] [--win 56|96] [--out DIR] [--bench]

a. #roam starts a Feudal skirmish-like game: Town Center + one House + 5 villagers, standard stock, nothing else; MAP equals the window size.
b. Determinism: the same chunk generated twice (a fresh instance) gives the same tile checksum and the same resource checksum.
c. The group walks east: at least 8 window shifts; after every shift the villagers (live + dormant) are still 5 and the Town Center still 1.
d. The Town Center is dormant once the window has left it; walking back west restores the same Town Center (same global tile).
e. A tree cut down before leaving stays gone after the chunk returns (resource state is dormant too).
f. The dormant JSON round-trips (export, import, same counts).
g. Real-time walk: frame gaps (no hitch worse than a short fade) and no page errors (but the audio decode error Linux WebKit always raises).
--bench prints the shift / frame / pathfinding / memory numbers as JSON (the source of the tables in docs/ENGINE_WINDOW_SPIKE.md).
Screenshots: win_before.png, win_after.png, win_far_east.png, win_back_home.png in --out (default /tmp/ow_preview).
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

SUM = "(() => { const S = PE_WINDOW.state(), P = (cx, cy) => [PE_WINDOW.chunkSum(S, cx, cy), PE_WINDOW.resSum(PE_WINDOW.chunkRes(S, cx, cy))]; return P(%d, %d); })()"
FRESH = """(args) => { const S0 = PE_WINDOW.state(), S = PE_WINDOW.create(S0.world, { G: S0.G, F: S0.F, win: S0.WIN, cx: S0.world.nodes.filter(n => n.id === args.id)[0].x + 0.5, cy: S0.world.nodes.filter(n => n.id === args.id)[0].y + 0.5 });
  return [PE_WINDOW.chunkSum(S, args.cx, args.cy), PE_WINDOW.resSum(PE_WINDOW.chunkRes(S, args.cx, args.cy))]; }"""


def pct(a, p):
    a = sorted(a)
    return a[min(len(a) - 1, int(len(a) * p))] if a else None


def baseline(browser):
    """the unchanged skirmish (#sandbox, no roam) in the same browser and viewport: frame gaps and render cost, to compare with the roam numbers"""
    res = {}
    with sync_playwright() as pw:
        br = getattr(pw, browser).launch(); ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        q = ctx.new_page(); q.add_init_script(INIT); q.goto(URL + "#sandbox"); q.wait_for_timeout(5000)
        g2 = q.evaluate("""new Promise(res => { const g = []; let last = performance.now(), t0 = last; const f = () => { const n = performance.now(); g.push(n - last); last = n; if (n - t0 < 6000) requestAnimationFrame(f); else res(g); }; requestAnimationFrame(f); })""")[5:]
        res["baseline_frames"] = {"n": len(g2), "mean": sum(g2) / len(g2), "p95": pct(g2, .95), "max": max(g2)}
        res["baseline_render"] = q.evaluate("(() => { const N = 200, t0 = performance.now(); for (let i = 0; i < N; i++) render(); return { render_ms: (performance.now() - t0) / N, units: units.length, resources: resources.length, buildings: buildings.length }; })()")
        br.close()
    return res


def run(browser, win, out, bench, G=1024, F=4, start="fr-reims"):
    errors, fails, res = [], [], {}

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        p.goto(URL + "#roam&win=%d&g=%d&f=%d&start=%s" % (win, G, F, start)); p.wait_for_timeout(1500)
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=60000)
        err = p.evaluate("PE_ROAM.err")
        check(err is None, "roam started (%s)" % (err or "ok"))
        if err:
            return res, errors, fails
        p.wait_for_timeout(1200)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        shot = lambda n: (ev("PE_ROAM.snap()"), p.wait_for_timeout(350), p.screenshot(path=str(Path(out) / n)))

        # ---- a. the start
        s0 = ev("({ map: MAP, vill: units.filter(u => u.team === 0 && u.type === 'vill').length, other: units.filter(u => u.team === 0 && u.type !== 'vill').length, foe: units.filter(u => u.team === 1).length, "
                "bld: buildings.filter(b => !b.scenery).map(b => b.team + b.type), scenery: buildings.filter(b => b.scenery).length, res: res[0], age: AGE[0], tc: buildings.filter(b => b.type === 'tc').length, nres: resources.length, kinds: [...new Set(resources.map(r => r.kind))].sort() })")
        check(s0["map"] == win, "MAP is the window size (%d)" % win)
        check(s0["vill"] == 5 and s0["other"] == 0 and s0["foe"] == 0 and sorted(s0["bld"]) == ["0house", "0tc"], "Town Center + one House (the roam start houses the 5 villagers and the scout) + 5 villagers, nothing else (%s)" % s0["bld"])
        check(s0["res"] == {"w": 350, "f": 600, "g": 250, "s": 100} and s0["age"] == 2, "standard stock, Feudal Age")
        check(s0["nres"] > 40 and {"tree", "gold", "stone", "berry"} <= set(s0["kinds"]), "resources around the start: %d (%s)" % (s0["nres"], ",".join(s0["kinds"])))
        info0 = ev("PE_ROAM.info()")
        home = info0["home"]
        res["window"] = win; res["start"] = info0
        shot("win_before.png")

        # ---- b. determinism: a fresh instance, the same chunk, twice
        cx, cy = int(info0["ox"] // (win // 2)), int(info0["oy"] // (win // 2))
        a1 = ev(SUM % (cx, cy)); a2 = ev(FRESH, {"id": start, "cx": cx, "cy": cy}); a3 = ev(FRESH, {"id": start, "cx": cx, "cy": cy})
        check(a1 == a2 == a3, "the same chunk regenerates with the same checksums (%s)" % a1)
        far = ev(FRESH, {"id": start, "cx": cx + 5, "cy": cy + 3}); far2 = ev(FRESH, {"id": start, "cx": cx + 5, "cy": cy + 3})
        check(far == far2 and far != a1, "another chunk is deterministic and different")

        # ---- e. a tree cut down at home must stay cut down
        tree = ev("(() => { const S = PE_WINDOW.state(); const t = resources.filter(r => r.kind === 'tree').sort((a, b) => Math.hypot(a.tx - 28, a.ty - 28) - Math.hypot(b.tx - 28, b.ty - 28))[0]; "
                  "const g = [t.tx + S.ox, t.ty + S.oy]; t.dead = true; t.amt = 0; return g; })()")
        n_before = ev("resources.filter(r => !r.dead).length")

        # ---- c. walk east, shift after shift
        ev("PE_ROAM.go(%d, %d)" % (home["x"] + 330, home["y"]))
        per_shift, shot_after, shot_far = [], False, False
        for step in range(40000):
            n = ev("PE_ROAM.ff(10)")
            cur = ev("PE_ROAM.info()")
            if cur["shifts"] and not shot_after:
                shot("win_after.png"); shot_after = True
            tot_v = cur["units"] + cur["dormant"]["units"]
            if len(per_shift) < cur["shifts"]:
                per_shift.append({"shifts": cur["shifts"], "vill": tot_v, "bld": cur["buildings"] + cur["dormant"]["buildings"], "dormant": cur["dormant"]})
            if cur["shifts"] >= 9 or (not cur["goal"] and step > 5):
                break
        cur = ev("PE_ROAM.info()")
        check(cur["shifts"] >= 8, "at least 8 window shifts walking east (%d)" % cur["shifts"])
        check(all(s["vill"] == 5 and s["bld"] == 2 for s in per_shift), "entity counts preserved across every shift (villagers 5, Town Center and House = 2 buildings)")
        check(cur["dormant"]["buildings"] == 2 and ev("buildings.filter(b => b.type === 'tc').length") == 0, "the Town Center left behind is dormant (%s)" % cur["dormant"])
        shot("win_far_east.png")
        shifts_east = ev("PE_WINDOW.state().log.map(l => ({ ms: l.ms, genMs: l.genMs, units: l.units, bld: l.bld, res: l.res, parked: l.parked, back: l.back }))")
        res["shifts_east"] = shifts_east

        # ---- f. dormant JSON round trip
        js = ev("PE_WINDOW.exportDormant()"); o = json.loads(js)
        nchunks = ev("(() => { const before = PE_WINDOW.dormantCounts(); const J = PE_WINDOW.exportDormant(); PE_WINDOW.importDormant(J); const after = PE_WINDOW.dormantCounts(); return [before, after]; })()")
        check(nchunks[0]["units"] == nchunks[1]["units"] and nchunks[0]["buildings"] == nchunks[1]["buildings"] and nchunks[0]["res"] == nchunks[1]["res"],
              "dormant JSON round trip: %d bytes, %s -> %s" % (len(js), nchunks[0], nchunks[1]))
        res["dormant_json_bytes"] = len(js)

        # ---- d. back west to the Town Center
        ev("PE_ROAM.go(%d, %d)" % (home["x"], home["y"]))
        for step in range(40000):
            ev("PE_ROAM.ff(10)")
            cur = ev("PE_ROAM.info()")
            if ev("buildings.filter(b => b.type === 'tc').length") == 1 and not cur["goal"]:
                break
            if not cur["goal"] and step > 5:
                ev("PE_ROAM.go(%d, %d)" % (home["x"], home["y"]))
            if step > 3000 and not cur["goal"]:
                break
        tcs = ev("(() => { const S = PE_WINDOW.state(); return buildings.filter(b => b.type === 'tc').map(b => [b.tx + S.ox, b.ty + S.oy]); })()")
        cur = ev("PE_ROAM.info()")
        check(len(tcs) == 1 and abs(tcs[0][0] + 1.5 - home["x"]) < 1 and abs(tcs[0][1] + 1.5 - home["y"]) < 1, "walking back: the dormant Town Center is restored at the same global tile %s" % (tcs,))
        check(cur["units"] + cur["dormant"]["units"] == 5, "still 5 villagers after the round trip")
        shot("win_back_home.png")
        again = ev("(args) => resources.filter(r => !r.dead && r.tx + PE_WINDOW.state().ox === args[0] && r.ty + PE_WINDOW.state().oy === args[1]).length", tree)
        check(again == 0, "the tree cut down before leaving did not grow back (%s)" % (tree,))
        sm = ev(SUM % (cx, cy))
        check(sm[0] == a1[0], "terrain checksum of the home chunk unchanged after the trip")

        # ---- g. real time: frame gaps while walking east again
        ev("PE_ROAM.go(%d, %d)" % (home["x"] + 330, home["y"]))
        gaps = ev("""new Promise(res => { const g = [], at = []; let last = performance.now(), t0 = last, s0 = PE_WINDOW.state().shifts, sn = s0; const f = () => { const n = performance.now(); g.push(n - last); last = n;
            const c = PE_WINDOW.state().shifts; if (c !== sn) { at.push(g.length - 1); sn = c; }
            if ((c - s0 < 2 && n - t0 < 90000) || n - t0 < 6000) requestAnimationFrame(f); else res({ gaps: g, shifts: c - s0, at, secs: (n - t0) / 1000 }); }; requestAnimationFrame(f); })""")
        g = gaps["gaps"][5:]
        sg = [gaps["gaps"][i] for i in gaps["at"] if i < len(gaps["gaps"])]
        res["frames"] = {"n": len(g), "secs": gaps["secs"], "mean": sum(g) / len(g), "p50": pct(g, .5), "p95": pct(g, .95), "max": max(g), "shifts": gaps["shifts"], "shift_frame_gaps": sg, "over50": sum(1 for x in g if x > 50), "over100": sum(1 for x in g if x > 100)}
        check(gaps["shifts"] >= 1 and max(sg or [0]) < max(2 * pct(g, .5), pct(g, .5) + 60), "real-time walk: %d frames in %.0f s, mean %.1f ms, p95 %.1f, max %.1f ms; the frames that carried a shift took %s ms (median %.1f)" % (len(g), gaps["secs"], res["frames"]["mean"], res["frames"]["p95"], res["frames"]["max"], sg, pct(g, .5)))
        res["pf"] = ev("PE_ROAM.info().pf")
        check(not errors, "no page errors %s" % errors[:2])

        if bench:
            print("stage: shift bench", flush=True)
            # shift cost: cold chunks vs prefetched, over a long walk east
            ev("PE_ROAM.go(%d, %d)" % (home["x"] - 400, home["y"]))
            for step in range(6000):
                ev("PE_ROAM.ff(10)")
                if ev("PE_WINDOW.state().shifts") >= 30 or not ev("PE_ROAM.info().goal"):
                    break
            log = ev("PE_WINDOW.state().log")
            ms = [l["ms"] for l in log]; gen = [l["genMs"] for l in log]
            res["shift_ms"] = {"n": len(ms), "p50": pct(ms, .5), "p95": pct(ms, .95), "max": max(ms), "gen_p50": pct(gen, .5), "gen_p95": pct(gen, .95)}
            print("stage: path/render", flush=True)
            # pathfinding across the window (open ground, corner to corner) and rendering cost
            res["shift_warm"] = ev("""(() => { const S = PE_WINDOW.state(), a = S.ox, b = S.oy, N = 400; PE_WINDOW.shiftTo(a + S.CH, b); PE_WINDOW.shiftTo(a, b); const t0 = performance.now(); let k = 0;
              for (let i = 0; i < N; i++) { PE_WINDOW.shiftTo(a + S.CH, b); PE_WINDOW.shiftTo(a, b); k += 2; } const ms = performance.now() - t0; return { shifts: k, mean_ms: ms / k, units: units.length, resources: resources.length, buildings: buildings.length }; })()""")
            res["path"] = ev("""(() => { const M = MAP; const near = (x, y) => { for (let r = 0; r < 6; r++) for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) if (passable(x + i, y + j, 0)) return [x + i, y + j]; return null; };
              let n = 0, nul = 0, its = []; const t0 = performance.now(); const pairs = [];
              for (let k = 0; k < 60; k++) { const a = near(3 + ((k * 7) % 12), 3 + ((k * 11) % 12)), b = near(M - 4 - ((k * 5) % 12), M - 4 - ((k * 13) % 12)); if (a && b) pairs.push([a, b]); }
              const t1 = performance.now(); pairs.forEach(([a, b]) => { const r = findPath(a[0], a[1], b[0], b[1], 0); n++; if (r === null) nul++; }); const ms = performance.now() - t1;
              return { window: M, corner_to_corner_paths: n, nulls: nul, mean_ms: ms / Math.max(1, n), total_ms: ms }; })()""")
            ev("PE_ROAM.snap()")
            res["render"] = ev("""(() => { const N = 200; const t0 = performance.now(); for (let i = 0; i < N; i++) render(); const r = (performance.now() - t0) / N;
              const t1 = performance.now(); for (let i = 0; i < N; i++) update(0.016); return { render_ms: r, update_ms: (performance.now() - t1) / N, units: units.length, resources: resources.length, buildings: buildings.length }; })()""")
            res["terrain_check"] = ev("""(() => { let bad = 0; const M = MAP; for (let y = 0; y < M; y++) for (let x = 0; x < M; x++) { const e = elev[y * M + x]; if (x + 1 < M && Math.abs(e - elev[y * M + x + 1]) > 1) bad++; if (y + 1 < M && Math.abs(e - elev[(y + 1) * M + x]) > 1) bad++; } return { elev_jumps_gt1: bad }; })()""")
            res["heap_mb"] = ev("performance.memory ? performance.memory.usedJSHeapSize / 1048576 : null")
            # memory and build cost of the global map
            res["global"] = {}
            for g_ in (1024, 2048):
                res["global"][str(g_)] = ev("""(g) => { const S0 = PE_WINDOW.state(); const S = PE_WINDOW.create(S0.world, { G: g, F: S0.F, win: S0.WIN, cx: S0.world.nodes.filter(n => n.id === '%s')[0].x + 0.5, cy: S0.world.nodes.filter(n => n.id === '%s')[0].y + 0.5 });
                  const ms = PE_WINDOW.buildAll(S); let land = 0, water = 0, hill = 0; for (let i = 0; i < S.T.length; i++) { if (S.T[i] === 2) water++; else land++; if (S.E[i]) hill++; }
                  return { G: g, chunks: S.NC * S.NC, build_ms: ms, per_chunk_ms: ms / (S.NC * S.NC), bytes: S.T.byteLength * 7, mb: S.T.byteLength * 7 / 1048576, land, water, hill, sites: S.sites.length, segs: S.segs.length }; }""" % (start, start), g_)
        br.close()
    return res, errors, fails


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--win", type=int, default=56)
    ap.add_argument("--out", default="/tmp/ow_preview"); ap.add_argument("--bench", action="store_true"); ap.add_argument("--json", default="")
    ap.add_argument("--start", default="fr-reims"); ap.add_argument("--g", type=int, default=1024); ap.add_argument("--f", type=int, default=4)
    ap.add_argument("--baseline", action="store_true", help="only measure the plain skirmish (no roam) for comparison")
    a = ap.parse_args(); Path(a.out).mkdir(parents=True, exist_ok=True)
    if a.baseline:
        print(json.dumps(baseline(a.browser), indent=1)); return
    res, errors, fails = run(a.browser, a.win, a.out, a.bench, a.g, a.f, a.start)
    if a.bench or a.json:
        txt = json.dumps(res, indent=1, default=str)
        if a.json:
            Path(a.json).write_text(txt)
        else:
            print(txt)
    print("\n%d failure(s)" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
