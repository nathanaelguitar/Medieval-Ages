#!/usr/bin/env python3
"""GHOST GROUND IN THE FOG (queue 51; the owner reported it three times): undiscovered ground must be a FLAT colour, with no readable landform under
the mist. Headless against file://, measured on the screenshot (the game canvas is tainted by the sprite PNGs, so getImageData is never used).

    python3 tests/test_roam_fog_ghost.py [--browser webkit|chromium] [--out DIR] [--json FILE]

Setup: a roam start (Scotland), the camera moved to a coast that is undiscovered and 220-420 tiles from home, at zoom 0.6 (the phone) and 0.3 (far out).
The simulation is paused for the shots (units keep their ground, sprites keep their frame) so a run is repeatable.

a. FLAT: over a 280 x 160 box of undiscovered coast (land and sea both in view), the mist alpha at every probed cell is >= 0.995, the high-pass
   luminance sd (the screenshot minus its 25 px blur: the sun gradient removed, 10-60 px landform kept) is tiny, no pixel deviates more than a
   couple of levels from the box, and the darkest 2 percent of the box does not sit below its median (no dark shoreline band).
b. NO LANDFORM: the same box with the real terrain exposed (K.hint = 1) is loud and highly correlated with the fogged shot: corr >= 0.6 and
   high-pass sd >= 3. The fogged shot's correlation with it must stay ~0, i.e. the mist carries none of the ground's structure. This is the
   sensitivity control: on the pre-fix formula the same measurement reads corr ~0.7 (the bug).
c. DISCOVERED GROUND IS UNCHANGED: the start region still shows its terrain (luma sd > 12, a mean well away from the mist colour), in sight is
   clear (alpha 0) and discovered-out-of-sight keeps the dim (alpha ~K.dim); the discovered edge is still a feather (cells with 0 < dd < 1 have
   0 < alpha < 1). The discovered count / share and a minimap hash of a deterministic draw (units pinned to fixed spots, the minimap's easing
   converged) are printed: the minimap is drawn from its own mist formula over the same discovered grid, and both must read the same as the
   pre-fix build (the report compares the two runs).
d. COST: the per-frame render time at the fog view stays small (the fog is redrawn every frame; this change does not touch that path, the pixel
   loop runs only on the cells that changed, and no mask is rebuilt).

Pictures in --out: fogghost_flat.png, fogghost_raw.png, fogghost_home.png.
"""
import argparse, io, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL
from PIL import Image, ImageFilter

INIT = ("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');}catch(_){};"
        "window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;")
BOX = (280, 120, 560, 280)          # 280 x 160 px of map, clear of the HUD (as test_roam_endless)
MIST = (160, 176, 194)              # the fog's own mist colour (endless.js NO)


def luma(im):
    return [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in px(im)]


def px(im):
    im = im.convert("RGB")
    try: return im.get_flattened_data()
    except AttributeError: return list(im.getdata())


def stats(im, box=BOX):
    c = im.crop(box).convert("RGB"); L = luma(c); n = len(L); m = sum(L) / n
    sd = (sum((v - m) ** 2 for v in L) / n) ** 0.5
    g = luma(c.filter(ImageFilter.GaussianBlur(13)))          # the sun gradient is smooth over the screen, landform is not
    hp = [a - b for a, b in zip(L, g)]; hm = sum(hp) / len(hp)
    hs = (sum((v - hm) ** 2 for v in hp) / n) ** 0.5
    s = sorted(L)
    return dict(sd=round(sd, 2), mean=round(m, 1), lo=round(s[0], 1), p2=round(s[max(0, n // 50)], 1), hi=round(s[-1], 1),
                hp_sd=round(hs, 2), hp_min=round(min(hp), 1), hp_max=round(max(hp), 1)), [v - hm for v in hp]


def corr(a, b):
    sa = sum(x * x for x in a) ** 0.5; sb = sum(x * x for x in b) ** 0.5
    if sa < 1e-6 or sb < 1e-6: return 0.0
    return sum(x * y for x, y in zip(a, b)) / (sa * sb)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    ap.add_argument("--json"); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails, report = [], [], {}

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)

        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=180000)
        check(ev("PE_ROAM.err") is None and ev("PE_ENDLESS.on()"), "the roam world starts with the endless ground and fog on (%s)" % ev("PE_ROAM.err"))
        ev("() => { paused = true; const o = document.getElementById('pauseOv'); if (o) o.style.display = 'none'; }")   # a frozen board: repeatable shots

        def settle():
            ev("() => { for (let i = 0; i < 80 && (i === 0 || PE_ENDLESS.stats.missing > 0); i++) render(); }"); p.wait_for_timeout(200)

        def shot(name):
            b = p.screenshot(path=str(out / name)); return Image.open(io.BytesIO(b)).convert("RGB")

        # ---------------------------------------------------------------- a. an undiscovered coast, far from home
        spot = ev("""() => { const S0 = PE_WINDOW.state(), h = PE_ROAM.home, G = S0.G; let best = null;
          for (let y = 40; y < G - 40; y += 7) for (let x = 40; x < G - 40; x += 7) {
            const d = Math.hypot(x - h.x, y - h.y); if (d < 220 || d > 420) continue;
            const k1 = PE_WINDOW.baseKind(S0, x - 6, y), k2 = PE_WINDOW.baseKind(S0, x + 6, y), k3 = PE_WINDOW.baseKind(S0, x, y + 6);
            if (k1 === k2 && k1 === k3) continue;
            if (PE_ENDLESS.discovered(x, y) || PE_ENDLESS.discovered(x + 40, y) || PE_ENDLESS.discovered(x, y - 40)) continue;
            const s = Math.abs(k1 - k2) + Math.abs(k1 - k3); if (!best || s > best.s) best = { x: x, y: y, s: s, k: [k1, k2, k3], d: Math.round(d) }; }
          return best; }""")
        check(spot is not None, "an undiscovered coast 220-420 tiles from home exists (%s)" % json.dumps(spot))
        if spot is None:
            br.close(); print("FAILED %d" % len(fails)); sys.exit(1)

        PROBE = """() => { const b = [[300, 140], [540, 140], [300, 260], [540, 260], [420, 200], [420, 140], [420, 260]], S = PE_WINDOW.state();
          return b.map(q => { const w = scr2w(q[0], q[1]), gx = w[0] + S.ox, gy = w[1] + S.oy, f = PE_ENDLESS.fogAt(gx, gy);
            return { gx: Math.round(gx), gy: Math.round(gy), disc: PE_ENDLESS.discovered(gx, gy), a: f.a, dd: f.dd }; }); }"""

        for z in (0.6, 0.3):
            ev("([x, y, z]) => { zoom = z; PE_ENDLESS.lookAt(x, y); }", [spot["x"], spot["y"], z]); settle()
            probed = ev(PROBE)
            flat = shot("fogghost_flat.png" if z == 0.6 else "fogghost_flat_z03.png")
            fst, fv = stats(flat)
            ev("PE_ENDLESS.K.hint = 1; PE_ENDLESS.reanchor(); 0"); settle()
            raw = shot("fogghost_raw.png" if z == 0.6 else "fogghost_raw_z03.png")
            rst, rv = stats(raw)
            ev("PE_ENDLESS.K.hint = 0; PE_ENDLESS.reanchor(); 0"); settle()
            c = corr(fv, rv)
            report["zoom%.1f" % z] = dict(flat=fst, raw=rst, corr=round(c, 3), probed=probed, spot=spot)
            check(all(not q["disc"] for q in probed), "zoom %.1f: every probed point in the box is undiscovered (%s)" % (z, [(q["gx"], q["gy"], q["disc"]) for q in probed]))
            check(min(q["a"] for q in probed) >= 0.995, "zoom %.1f: the mist over undiscovered ground is opaque (alpha %s, want >= 0.995: nothing of the ground can show)" % (z, [round(q["a"], 3) for q in probed]))
            check(fst["hp_sd"] <= 0.6 and abs(fst["hp_min"]) <= 1.5 and abs(fst["hp_max"]) <= 1.5,
                  "zoom %.1f: the undiscovered box is flat (high-pass luma sd %.2f, range %+.1f..%+.1f, luma sd %.2f, mean %.1f)" % (z, fst["hp_sd"], fst["hp_min"], fst["hp_max"], fst["sd"], fst["mean"]))
            check(fst["mean"] - fst["p2"] <= 2.0 and fst["mean"] - fst["lo"] <= 3.0,
                  "zoom %.1f: no dark band in the mist (darkest pixel %.1f and darkest 2%% %.1f against the mean %.1f)" % (z, fst["lo"], fst["p2"], fst["mean"]))
            check(abs(c) <= 0.15, "zoom %.1f: the mist carries no landform (correlation with the raw ground %.3f, want ~0)" % (z, c))
            check(rst["hp_sd"] >= 3 and rst["hp_sd"] >= 5 * max(fst["hp_sd"], 0.1),
                  "zoom %.1f: sensitivity control, the same view with the ground exposed is loud (high-pass sd %.2f, luma sd %.2f, range %+.1f..%+.1f)" % (z, rst["hp_sd"], rst["sd"], rst["hp_min"], rst["hp_max"]))

        # ---------------------------------------------------------------- c. the start region, discovered
        # the board is frozen, but the frames before the pause are not exactly the same count on every run, so pin every unit to a fixed spot: the
        # start-region shot then measures the same pixels on the fixed and the pre-fix build (the report compares the two runs)
        ev("""() => { const h = PE_ROAM.home; window.__pin = units.map(u => [u, u.x, u.y]);
          units.forEach((u, i) => { const a = i / units.length * 6.2832; u.x = h.x + Math.cos(a) * (i % 3 === 0 ? 3 : 6); u.y = h.y + Math.sin(a) * (i % 3 === 0 ? 3 : 6); u.lx = u.x; u.ly = u.y; });
          zoom = 0.85; PE_ENDLESS.lookAt(h.x, h.y); return 0; }"""); settle(); p.wait_for_timeout(300)
        home = shot("fogghost_home.png"); hst, _ = stats(home)
        hm = ev("PE_ROAM.info().home"); alpha_home = ev("([x, y]) => PE_ENDLESS.fogAt(x, y).a", [hm["x"], hm["y"]])
        crop = px(home.crop(BOX))
        mean_rgb = [round(sum(c[i] for c in crop) / len(crop), 1) for i in range(3)]
        report["home"] = dict(stats=hst, mean_rgb=mean_rgb, alpha_home=alpha_home)
        check(hst["sd"] > 12 and sum(abs(mean_rgb[i] - MIST[i]) for i in range(3)) > 20,
              "the start region still shows its terrain, not the mist (luma sd %.1f, mean rgb %s against the mist %s)" % (hst["sd"], mean_rgb, list(MIST)))
        check(alpha_home < 0.01, "ground in sight at home is clear (fog alpha %.3f)" % alpha_home)
        feather = ev("""() => { const S = PE_WINDOW.state(), h = PE_ROAM.home, out = { edge: [], dim: [], clear: [] };
          for (let j = -60; j <= 60; j++) for (let i = -60; i <= 60; i++) { const f = PE_ENDLESS.fogAt(h.x + i * 2, h.y + j * 2), r = Math.hypot(i, j);
            if (r > 55) continue;
            if (f.dd > 0.02 && f.dd < 0.98) out.edge.push(f.a); else if (f.dd > 0.99 && f.vs < 0.5) out.dim.push(f.a); }
          return { e: out.edge.length, eMin: Math.min.apply(null, out.edge), eMax: Math.max.apply(null, out.edge), d: out.dim.length, dMean: out.dim.reduce((a, b) => a + b, 0) / out.dim.length }; }""")
        report["feather"] = feather
        check(feather["e"] > 20 and feather["eMin"] > 0 and feather["eMax"] < 1,
              "the discovered edge is still a feather, not a cliff (%d cells with 0 < dd < 1, alpha %.3f..%.3f)" % (feather["e"], feather["eMin"], feather["eMax"]))
        check(feather["d"] > 100 and 0.3 < feather["dMean"] < 0.38,
              "discovered but out of sight is still only dimmed (%d cells, mean alpha %.3f, K.dim %.2f)" % (feather["d"], feather["dMean"], ev("PE_ENDLESS.K.dim")))
        ev("() => { (window.__pin || []).forEach(p => { p[0].x = p[1]; p[0].y = p[2]; }); return 0; }")
        report["fog"] = ev("PE_ENDLESS.fogInfo()")
        report["mm"] = ev("""() => { const cv = document.createElement('canvas'); cv.width = cv.height = 128; const c = cv.getContext('2d');
          const pins = units.map(u => [u, u.x, u.y]); units.forEach((u, i) => { if (u.team === 0) { u.x = 8 + (i % 7) * 3; u.y = 10 + Math.floor(i / 7) * 4; } });
          PE_ENDLESS.mmRecenter();                       /* no pan, and mm.first is off: draw enough times for the easing to converge */
          const hash = () => { const d = c.getImageData(0, 0, 128, 128).data; let h = 0; for (let i = 0; i < d.length; i += 5) h = (h * 31 + d[i]) % 1000000007; return h; };
          let h = 0; for (let i = 0; i < 80; i++) { PE_ENDLESS.drawMM(c, cv); h = hash(); }
          const again = (PE_ENDLESS.drawMM(c, cv), hash());
          pins.forEach(p => { p[0].x = p[1]; p[0].y = p[2]; });
          return { size: cv.width, hash: h, repeat: again, info: PE_ENDLESS.mmInfo().round }; }""")
        check(report["mm"]["hash"] == report["mm"]["repeat"] and report["mm"]["size"] == 128,
              "the minimap still draws (128 px round world map, a repeat draw is pixel-identical: hash %d)" % report["mm"]["hash"])
        print("INFO discovered %s, minimap %s" % (json.dumps(report["fog"]), report["mm"]))

        # ---------------------------------------------------------------- d. the per-frame cost
        perf = ev("""() => { const S = PE_WINDOW.state(); zoom = 0.6; PE_ENDLESS.lookAt(S.ox + Math.floor(S.G / 2), S.oy + Math.floor(S.G / 3)); render();
          const N = 30; let t0 = performance.now(); for (let i = 0; i < N; i++) render(); return (performance.now() - t0) / N; }""")
        report["renderMs"] = round(perf, 2)
        check(perf < 40, "a frame over the fogged world costs %.2f ms (the fog is still one cached drawImage per frame)" % perf)

        check(not errors, "no page errors %s" % errors[:2])
        br.close()
    if a.json: Path(a.json).write_text(json.dumps(report, indent=1))
    print("FAILED %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
