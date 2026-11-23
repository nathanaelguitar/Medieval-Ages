#!/usr/bin/env python3
"""ROAM FOG LEAKS (QA findings F05 F06 F08 F12 F14 F22), headless against file://.

    python3 tests/test_roam_fog_leaks.py [--browser webkit|chromium] [--out DIR]

F05  An undiscovered bandit camp draws NO banner, camp flag, tier pips or "Bandit camp" label (render-call log of fill/fillText while the camp's chunk is awake and in view), and no
     company standard for its men; once its ground is discovered the flag and label are drawn.
F06  Frame 1: the overview Map lists no camp in Targets ("No camps found yet"), draws no settlement or place on undiscovered ground, and its fog layer is near-opaque there; the camp
     appears in Targets once its ground is discovered.
F08  A tap on the minimap while paused opens nothing and leaves the game paused; a normal tap opens the Map and closing it unpauses.
F12  Ghost city art (clear of mist) and ghost forests (discovered ground) drawn during small camera pans near the fog edge are only ever where the fog is (nearly) clear: fog alpha at every drawn piece stays small at
     every pan step, and with the rule off the same pans do show undiscovered city art (the test would catch a regression).
F14  The live window's edge is feathered: across the edge the ground colour changes by smaller steps than with the band switched off (seam metric: median over the edge of the largest
     step between neighbouring patches), at zoom 0.7 and 0.3, and the band costs little time.
F22  Every encounter label is filled cream (#f3e6c0, alpha 1, source-over) and the caption says "Near <city>" (not "In <city>") just outside the walls.
Pictures in --out: qafix_fog_*.png.
"""
import argparse, io, json, re, sys
from PIL import Image
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

SPY = r"""
window.__log = []; window.__on = false;
(function () {
  const P = CanvasRenderingContext2D.prototype, fT = P.fillText, sT = P.strokeText, fl = P.fill;
  P.fillText = function (t, x, y) { if (window.__on) window.__log.push({ k: 't', s: String(t), fs: String(this.fillStyle), a: this.globalAlpha, g: this.globalCompositeOperation }); return fT.apply(this, arguments); };
  P.fill = function () { if (window.__on) { const f = this.fillStyle; if (typeof f === 'string') window.__log.push({ k: 'f', fs: f.toLowerCase() }); } return fl.apply(this, arguments); };
})();
"""
FLAG = "#b8322a"; JEWEL = "#c0262a"; CREAM = "#f3e6c0"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT + "window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});")
        p.add_init_script(SPY)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)

        def enter_world():
            p.goto(URL + "#world"); p.wait_for_timeout(1800)
            ev("PE_ROAM.begin()")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1500)
            return err

        def settle():
            ev("() => { for (let i = 0; i < 80 && (i === 0 || PE_ENDLESS.stats.missing > 0); i++) render(); }")

        def shot(name):
            p.screenshot(path=str(out / ("qafix_fog_%s.png" % name)))

        err = enter_world()
        check(not err, "the world starts (%s)" % err)

        # ---------------------------------------------------------------- F06: frame 1, the Map
        ev("PE_ROAM.openMap()"); p.wait_for_timeout(1500)
        r = ev("""() => { const OW = PE_OW, E = OW.econ, st = PE_WINDOW.state(), D = PE_ENDLESS.discovered, bad = [], seenN = [];
          const g = (x, y) => D((x - st.c0x) * st.F, (y - st.c0y) * st.F);
          const w = OW.world();
          const ids = OW.drawnIds ? OW.drawnIds() : [];
          if (w) for (const n of w.nodes) if (ids.indexOf(n.id) >= 0 && !g(n.x + 0.5, n.y + 0.5)) bad.push(n.n || n.id);
          let camps = 0, campsVis = 0; for (const p of E.places('bandits')) { camps++; if (E.visible(p) && !g(p.x + 0.5, p.y + 0.5)) campsVis++; }
          return { tg: document.getElementById('rtTargets') ? document.getElementById('rtTargets').innerText : null, drawn: ids.length, bad, camps, campsVis, open: PE_ROAM.mapOpen, paused }; }""")
        print("   map frame 1:", json.dumps(r)[:400])
        check(r["open"], "the Map opens on frame 1")
        # Targets also lists enemy towns (Perth: the realms slice) and monastery stations on purpose; the leak is a BANDIT CAMP (or fort) of undiscovered ground, so assert that
        check(r["tg"] is not None and not re.search(r"Bandit|Camp|Fort", r["tg"]), "F06 Targets lists no camp on frame 1 (%r)" % (r["tg"] or "")[:80])
        check(not r["bad"], "F06 the Map draws no settlement on undiscovered ground (%s)" % r["bad"][:6])
        check(r["camps"] > 0 and r["campsVis"] == 0, "F06 no bandit camp place on undiscovered ground is visible on the Map (%d camps exist)" % r["camps"])
        # the fog layer: near-opaque far from home, clear at home (alpha of the layer's own canvas)
        fa = ev("""() => { const OW = PE_OW, st = PE_WINDOW.state(), h = PE_ROAM.home; const f = OW.fogCv() || null; if (!f) return null;
          const cx = Math.floor(st.c0x + (h.x + 0.5) / st.F), cy = Math.floor(st.c0y + (h.y + 0.5) / st.F), c = f.getContext('2d');
          const at = (x, y) => c.getImageData(Math.max(0, Math.min(f.width - 1, x)), Math.max(0, Math.min(f.height - 1, y)), 1, 1).data[3];
          return { home: at(cx, cy), far: at(cx + 40, cy + 12), far2: at(cx - 35, cy - 20) }; }""")
        if fa:
            check(fa["home"] < 40 and fa["far"] > 200 and fa["far2"] > 200, "F06 the Map's fog layer is clear at home and near-opaque far from it (%s)" % fa)
        else:
            print("   (fog canvas not exposed by PE_OW.state; pixel check skipped)")
        shot("map_frame1")
        ev("PE_OW.close()"); p.wait_for_timeout(600)
        check(ev("!PE_ROAM.mapOpen && !paused"), "the Map closes and the game runs again")

        # ---------------------------------------------------------------- F08: minimap tap while paused
        ev("setPaused(true); 0"); p.wait_for_timeout(200)
        ev("PE_ENDLESS.mmTap(10, 10); 0"); p.wait_for_timeout(500)
        r = ev("({ map: PE_ROAM.mapOpen, paused, ov: getComputedStyle(document.getElementById('pauseOv')).display })")
        check(not r["map"] and r["paused"] and r["ov"] == "flex", "F08 a minimap tap while paused opens no Map and keeps the pause (%s)" % r)
        ev("""() => { const cv = document.getElementById('mm'), r = cv.getBoundingClientRect(), o = { bubbles: true, pointerId: 7, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2 };
          cv.dispatchEvent(new PointerEvent('pointerdown', o)); cv.dispatchEvent(new PointerEvent('pointerup', o)); 0 }"""); p.wait_for_timeout(500)
        r = ev("({ map: PE_ROAM.mapOpen, paused })")
        check(not r["map"] and r["paused"], "F08 the minimap's own pointer events while paused open no Map and keep the pause (%s)" % r)
        ev("setPaused(false); 0"); p.wait_for_timeout(200)
        ev("PE_ENDLESS.mmTap(10, 10); 0"); p.wait_for_timeout(1500)
        check(ev("PE_ROAM.mapOpen && paused"), "F08 unpaused, a minimap tap opens the Map as before")
        ev("PE_OW.close()"); p.wait_for_timeout(600)
        check(ev("!PE_ROAM.mapOpen && !paused"), "F08 and closing it unpauses")

        # ---------------------------------------------------------------- F05: the camp's banner, flag, pips and label
        cinfo = ev("""() => { const hm = PE_ROAM.home, st = PE_WINDOW.state(), K = PE_ENDLESS.K;
          const c = PE_RENC.list('bandits').map(p => ({ ...p, ...PE_RENC.posOf(p.id) })).filter(p => Math.hypot(p.gx - hm.x, p.gy - hm.y) > K.homeR + 14)
            .sort((a, b) => Math.hypot(a.gx - hm.x, a.gy - hm.y) - Math.hypot(b.gx - hm.x, b.gy - hm.y))[0];
          PE_WINDOW.shiftTo(Math.floor((c.gx - MAP / 2) / st.CH) * st.CH, Math.floor((c.gy - MAP / 2) / st.CH) * st.CH); PE_ENDLESS.lookAt(c.gx, c.gy); zoom = 0.9;
          return { id: c.id, gx: c.gx, gy: c.gy, disc: PE_ENDLESS.discovered(c.gx, c.gy) }; }""")
        p.wait_for_timeout(300); ev("PE_ROAM.ff(10)"); settle()

        def frame_log():
            ev("() => { const c = document.createElement('canvas').getContext('2d'); window.__log = []; window.__on = true; render(); render(); PE_RENC.draw(c, innerWidth, innerHeight); window.__on = false; }")
            return ev("window.__log")
        check(not cinfo["disc"], "the camp %s is on undiscovered ground (%d,%d)" % (cinfo["id"], cinfo["gx"], cinfo["gy"]))
        info = ev("({ men: units.filter(u => u.team === 1 && !u.dead).length, hidden: units.filter(u => u.team === 1 && !u.dead && PE_ENDLESS.hides(u)).length })")
        check(info["men"] > 0, "the camp's men are awake in the window (%d)" % info["men"])
        lg = frame_log()
        txt = [e["s"] for e in lg if e["k"] == "t" and ("andit" in e["s"] or "Fort" in e["s"] or "camp" in e["s"].lower())]
        check(not txt, "F05 no 'Bandit camp' label over undiscovered fog (%s)" % txt[:4])
        check(not any(e["k"] == "f" and e["fs"] in (FLAG,) for e in lg), "F05 no camp flag drawn over undiscovered fog")
        check(not any(e["k"] == "f" and e["fs"] in ("#e5534b", JEWEL) for e in lg), "F05 no tier pips and no company standard of hidden men over undiscovered fog")
        shot("camp_undiscovered")
        ev("([x, y]) => { PE_ENDLESS.discoverDisc(x, y, 14); PE_ENDLESS.refresh(); 0 }", [cinfo["gx"], cinfo["gy"]]); ev("PE_ROAM.ff(60)"); p.wait_for_timeout(800); settle()
        lg = frame_log()
        txt = [e for e in lg if e["k"] == "t" and ("andit" in e["s"] or "Fort" in e["s"])]
        check(len(txt) > 0 and any(e["k"] == "f" and e["fs"] == FLAG for e in lg), "F05 once its ground is discovered the camp's flag and label are drawn (%d labels)" % len(txt))
        # F22: every encounter label is cream, opaque, source-over
        enc_txt = [e for e in lg if e["k"] == "t" and ("andit" in e["s"] or "Fort" in e["s"])]
        check(enc_txt and all(e["fs"].lower() in (CREAM, "rgb(243, 230, 192)") and e["a"] == 1 and e["g"] == "source-over" for e in enc_txt),
              "F22 encounter labels are filled cream, alpha 1, source-over (%s)" % [(e["fs"], e["a"], e["g"]) for e in enc_txt[:2]])
        shot("camp_discovered")
        # the Map lists the camp now (it is seen)
        ev("PE_ROAM.openMap()"); p.wait_for_timeout(1500)
        tg = ev("document.getElementById('rtTargets').innerText")
        check("Bandit" in tg or "Fort" in tg, "F06 Targets lists the camp once its ground is discovered (%r)" % tg[:60])
        shot("map_camp_listed")
        ev("PE_OW.close()"); p.wait_for_timeout(600)

        # ---------------------------------------------------------------- F22: "Near X" outside the walls
        cap = ev("""() => { const PW = PE_WINDOW, st = PW.state(), h = PE_ROAM.home, out = {};
          const s = st.sites.map(q => ({ q, c: PW.cityOf(st, q) })).filter(o => o.c.r >= 8).sort((a, b) => Math.hypot(a.q.gx - h.x, a.q.gy - h.y) - Math.hypot(b.q.gx - h.x, b.q.gy - h.y))[0], c = s.c, site = s.q;
          PE_ENDLESS.discoverDisc(site.gx, site.gy, c.ext + 14);
          out.inside = PE_ROAM.placeText({ gx: site.gx + 2, gy: site.gy + 1 })[0]; out.edge = PE_ROAM.placeText({ gx: site.gx + Math.floor(c.r) - 1, gy: site.gy })[0];
          out.outside = PE_ROAM.placeText({ gx: site.gx + Math.ceil(c.r) + 3, gy: site.gy })[0]; out.far = PE_ROAM.placeText({ gx: site.gx + Math.ceil(c.ext) + 3, gy: site.gy })[0];
          out.r = c.r; out.ext = c.ext; out.name = site.name; return out; }""")
        print("   caption:", cap)
        check(cap["inside"] == "In " + cap["name"] and cap["edge"] == "In " + cap["name"] and cap["outside"] == "Near " + cap["name"] and cap["r"] < cap["ext"], "F22 inside the walls the caption says In, just outside them (r %s < %s) Near: %s" % (cap["r"], cap["ext"], [cap["inside"], cap["edge"], cap["outside"], cap["far"]]))

        # ---------------------------------------------------------------- F12: ghost art obeys the fog during small pans
        fx = ev("""() => { const st = PE_WINDOW.state(), h = PE_ROAM.home, K = PE_ENDLESS.K;
          const sites = st.sites.filter(s => !PE_ENDLESS.discovered(s.gx, s.gy) && Math.hypot(s.gx - h.x, s.gy - h.y) < 400)
            .sort((a, b) => Math.hypot(a.gx - h.x, a.gy - h.y) - Math.hypot(b.gx - h.x, b.gy - h.y));
          return sites.slice(0, 3).map(s => ({ gx: s.gx, gy: s.gy, name: s.name })); }""")
        check(len(fx) > 0, "undiscovered cities exist to test (%s)" % [f["name"] for f in fx])
        res = ev("""(sites) => {
          const E = PE_ENDLESS, out = [], K = E.K, keep = K.ghostShow;
          const sweep = (site, thr) => { K.ghostShow = thr; let n = 0, maxA = 0;
            E.lookAt(site.gx, site.gy); zoom = 0.7; for (let i = 0; i < 6; i++) render();
            for (let i = 0; i < 14; i++) {
              camX += 60; camY += 20; clampCam(); time += 0.05; E.update(); render();
              const L = camX - cw / (2 * zoom) - 80, R = camX + cw / (2 * zoom) + 80, T = camY - ch / (2 * zoom) - 80, B = camY + ch / (2 * zoom) + 80, st = PE_WINDOW.state();
              const pieces = E.ghostB(L, R, T, B, zoom).map(b => [b.tx + st.ox, b.ty + st.oy]);
              for (const q of pieces) { n++; const a = 1 - E.fogAt(q[0], q[1]).dd; if (a > maxA) maxA = a; }
              for (const r of E.ghostRes(L, R, T, B, zoom)) { n++; if (!E.fogAt(r.gx + st.ox, r.gy + st.oy).disc) maxA = 1; } }     // forests and ore: only on discovered ground
            return { n, maxA }; };
          for (const s of sites) { const on = sweep(s, keep), off = sweep(s, 0); out.push({ name: s.name, on, off }); }
          K.ghostShow = keep; return out; }""", fx)
        for r in res:
            print("   ", r)
        check(all(r["on"]["maxA"] <= 0.12 for r in res), "F12 fog alpha at every ghost piece drawn during small pans is nearly clear: the mist share (1 - discovered feather) stays <= 0.12 (max %s)" % [round(r["on"]["maxA"], 3) for r in res])
        check(any(r["off"]["n"] > r["on"]["n"] and r["off"]["maxA"] > 0.5 for r in res), "F12 sanity: with the rule off the same pans draw undiscovered city art under dense mist (%s)" % [(r["off"]["n"], round(r["off"]["maxA"], 2)) for r in res])
        ev("""(s) => { zoom = 0.7; PE_ENDLESS.lookAt(s.gx, s.gy); camX += 60; camY += 20; clampCam(); 0 }""", fx[0]); settle(); shot("pan_undiscovered_city")

        # ---------------------------------------------------------------- F14: the seam
        ev("PE_ENDLESS.K.hint = 1; PE_ENDLESS.K.dim = 0; PE_ENDLESS.refresh(); PE_ROAM.teleport(PE_ROAM.home.x, PE_ROAM.home.y); PE_ROAM.ff(6); 0")
        GEO = r"""([depth]) => {
          const E = PE_ENDLESS, st = PE_WINDOW.state(), W = st.WIN, out = [];
          for (let t = 0.15; t <= 0.85; t += 0.05) for (const e of [[t * W, 0, 0, 1], [0, t * W, 1, 0], [t * W, W, 0, -1], [W, t * W, -1, 0]]) {
            const pts = []; let ok = true;
            for (let d = -6; d <= depth; d++) { const lx = e[0] + e[2] * d, ly = e[1] + e[3] * d, X = (lx - ly) * TW2, Y = (lx + ly) * TH2, sx = Math.round(cw / 2 + (X - camX) * zoom), sy = Math.round(ch / 2 + (Y - camY) * zoom);
              if (sx < 200 || sy < 110 || sx > cw - 200 || sy > ch - 130) { ok = false; break; } pts.push([sx, sy]); }
            if (ok) out.push(pts); }
          return out; }"""
        def seam_step(depth):
            geo = ev(GEO, [depth]); im = shot_img(); px = im.load(); steps = []; profs = []
            for pts in geo:
                prof = []
                for sx, sy in pts:
                    acc = [0, 0, 0]; n = 0
                    for yy in range(sy - 1, sy + 2):
                        for xx in range(sx - 2, sx + 3):
                            c = px[xx, yy]; acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2]; n += 1
                    prof.append([v / n for v in acc])
                profs.append(prof)
            if not profs:
                return -1, 0
            mp = [[sum(q[i][k] for q in profs) / len(profs) for k in range(3)] for i in range(len(profs[0]))]     # the mean profile across the edge, over every sample point of the view
            W3 = [[sum(mp[i + t][k] for t in range(3)) / 3 for k in range(3)] for i in range(len(mp) - 2)]       # means over 3 tiles
            return max(sum(abs(W3[i + 3][k] - W3[i][k]) for k in range(3)) for i in range(len(W3) - 3)), len(profs)

        def shot_img():
            return Image.open(io.BytesIO(p.screenshot())).convert("RGB")

        def seam_run(z, depth, on):
            ev("([on]) => { const K = PE_ENDLESS.K; if (K.__seam === undefined) K.__seam = K.seamTiles; K.seamTiles = on ? K.__seam : 0; zoom = %s; 0 }" % z, [on])
            meds = []
            for lk in ([28, 0], [56, 28], [28, 56], [0, 28]):
                ev("([lx, ly]) => { const st = PE_WINDOW.state(); PE_ENDLESS.lookAt(st.ox + lx, st.oy + ly); 0 }", lk); settle(); ev("render(); 0")
                if lk == [28, 0]:
                    shot('seam_z%s_%s' % (str(z).replace('.', ''), 'on' if on else 'off'))
                m, n = seam_step(depth)
                if n:
                    meds.append(m)
            meds.sort(); return (meds[len(meds) // 2] if meds else -1), len(meds)

        for z, depth in ((0.7, 12), (0.3, 12)):
            off, no = seam_run(z, depth, False); on, nn = seam_run(z, depth, True)
            print("   seam zoom %.1f: off %.1f (%d views) on %.1f (%d views)" % (z, off, no, on, nn))
            check(no > 0 and nn > 0 and off > 0, "F14 zoom %.1f: the seam is measurable (%d / %d views)" % (z, no, nn))
            check(on <= 0.75 * off, "F14 zoom %.1f: the largest colour step across the window edge falls from %.1f to %.1f (feathered)" % (z, off, on))
        ev("zoom = 0.7; PE_ENDLESS.lookAt(PE_WINDOW.state().ox + 28, PE_WINDOW.state().oy); 0"); settle()
        ev("PE_ENDLESS.K.seamTiles = PE_ENDLESS.K.__seam; 0")
        ev("() => { PE_ENDLESS.stats.seamMs = 0; for (let i = 0; i < 10; i++) render(); }"); ms = ev("() => { let a = 0; for (let i = 0; i < 20; i++) { render(); a += PE_ENDLESS.stats.seamMs; } return a / 20; }")
        check(ms < 6, "F14 the feather band costs %.2f ms of a frame at the window edge (< 6 ms)" % ms)
        ev("PE_ENDLESS.K.hint = 0.03; PE_ENDLESS.K.dim = 0.34; PE_ENDLESS.refresh(); zoom = 0.3; PE_ENDLESS.lookAt(PE_WINDOW.state().ox + 28, PE_WINDOW.state().oy + 28); 0"); settle(); shot("seam_zoom03")
        print("   leftover camp labels vs fog:", ev("PE_RENC.list('bandits').map(q => PE_RENC.posOf(q.id)).filter(q => q && PE_ENDLESS.discovered(q.gx, q.gy) && !PE_ENDLESS.shown(q.gx, q.gy)).length"))
        ev("zoom = 0.7; PE_ENDLESS.lookAt(PE_WINDOW.state().ox + 56, PE_WINDOW.state().oy + 28); 0"); settle(); shot("seam_zoom07")

        check(not errors, "no page errors %s" % errors[:2])
        br.close()
    print("\n%s: %d failed" % ("FAIL" if fails else "OK", len(fails)))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
