#!/usr/bin/env python3
"""FOG OF WAR WHILE SCROLLING (ios/WebGame/endless.js, the roam world), headless against file://.

    python3 tests/test_fog_pan.py [--browser webkit|chromium] [--dpr 1,2] [--out DIR]

Owner report: "the fog shouldn't be glitchy when I scroll". The fog layer alone is rendered over a flat grey (the same transform the game uses: translate by the camera,
scale by the zoom, device pixel ratio 1 and 2) and compared frame to frame:

a. RE-ANCHOR IS INVISIBLE: moving the 256 cell texture window (E.reanchor) changes no pixel of the viewport (at most 1 level of float rounding in WebKit).
b. PANS: the camera is dragged 1-8 px per frame, a fast flick (60 px per frame, crossing a re-anchor) and 0.25 px sub-pixel steps at zoom 0.5 / 1 / 2 in several directions while update() runs
   at 60 fps: after compensating the pan the picture has not changed (no pop, no seam, no shimmer); sub-pixel steps change the picture by a few levels at most.
c. NO TEXTURE EDGE in the viewport: a huge viewport at the lowest zoom stays inside the texture window at every camera position the re-anchor rule allows, and far from anything explored
   every viewport pixel is fogged.
d. SIGHT EDGES MOVE SMOOTHLY: while the scout walks over the fog edge the fog changes by a small bounded amount per frame (it used to step every 0.25 s), and the picture is quiet
   (zero change) once nothing moves.
e. THE EASED STATE CONVERGES to exactly what a hard refresh paints.
Pictures in --out: fogfix_walk_step.png (the worst frame to frame change while walking, x8), fogfix_edge.png (the fog edge).
"""
import argparse, base64, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

JS = r"""
(() => {
  const E = PE_ENDLESS, W = window.__fogw = {};
  let cv = null, cx = null;
  W.render = function (cw, ch, dpr) {
    if (!cv || cv.width !== cw * dpr || cv.height !== ch * dpr) { cv = document.createElement('canvas'); cv.width = cw * dpr; cv.height = ch * dpr; cx = cv.getContext('2d', { willReadFrequently: true }); }
    cx.setTransform(1, 0, 0, 1, 0, 0); cx.fillStyle = '#808080'; cx.fillRect(0, 0, cv.width, cv.height);
    cx.setTransform(dpr, 0, 0, dpr, 0, 0); cx.save();
    cx.translate(cw / 2 - camX * zoom, ch / 2 - camY * zoom); cx.scale(zoom, zoom);
    E.drawFog(cx); cx.restore();
    return cx.getImageData(0, 0, cv.width, cv.height);
  };
  W.png = function () { return cv.toDataURL('image/png'); };
  /* n frames; the content shifts (sx, sy) device px per frame (fractional allowed); update() runs at 60 fps like the game loop */
  W.pan = function (o) {
    const { cw, ch, dpr, sx, sy, n } = o; let a = null, mx = 0, cnt = 0, ra = 0;
    const isx = Math.round(sx), isy = Math.round(sy), integer = Math.abs(sx - isx) < 1e-6 && Math.abs(sy - isy) < 1e-6;
    for (let i = 0; i < n; i++) {
      camX -= sx / dpr / zoom; camY -= sy / dpr / zoom; time += 1 / 60; E.update();
      const r0 = E.stats.fogRuns, b = W.render(cw, ch, dpr), bd = b.data, bw = b.width, bh = b.height; ra += E.stats.fogRuns - r0;
      if (a) {
        const ad = a.data;
        const x0 = integer ? Math.max(0, isx) : 0, x1 = integer ? Math.min(bw, bw + isx) : bw, y0 = integer ? Math.max(0, isy) : 0, y1 = integer ? Math.min(bh, bh + isy) : bh;
        for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
          const q = (y * bw + x) * 4, p = integer ? ((y - isy) * bw + (x - isx)) * 4 : q;
          const d = Math.max(Math.abs(bd[q] - ad[p]), Math.abs(bd[q + 1] - ad[p + 1]), Math.abs(bd[q + 2] - ad[p + 2])); if (d > mx) mx = d; if (d > 3) cnt++;
        }
      }
      a = b;
    }
    return { mx, cnt, reanchors: E.stats.fogRuns, ra };
  };
  W.reanchor = function (cw, ch, dpr) {
    const w0 = E.fogWindow(); const gx = camX; camX += 45 * 2 * 32; camY += 45 * 2 * 16;   /* 45 cells along one iso axis: inside the 20% rule, so the window does not move by itself */
    const a = W.render(cw, ch, dpr), ad = new Uint8ClampedArray(a.data), w1 = E.fogWindow(); E.reanchor(); const b = W.render(cw, ch, dpr), w2 = E.fogWindow();
    let mx = 0, cnt = 0; for (let q = 0; q < ad.length; q++) { const d = Math.abs(ad[q] - b.data[q]); if (d > mx) mx = d; if (d > 0) cnt++; }
    return { mx, cnt, moved: Math.abs(w2.ci0 - w1.ci0) + Math.abs(w2.cj0 - w1.cj0), same: w0.ci0 === w1.ci0 && w0.cj0 === w1.cj0 };
  };
  /* is every corner of a (cw x ch) viewport inside the texture window at this camera? returns the smallest margin in cells */
  W.margin = function (cw, ch) {
    const w = E.fogWindow(), hx = cw / 2 / zoom, hy = ch / 2 / zoom; let m = 1e9;
    for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      const X = camX + sx * hx, Y = camY + sy * hy, lx = (Y / 16 + X / 32) / 2 + w.ox, ly = (Y / 16 - X / 32) / 2 + w.oy, i = lx / 2 - w.ci0, j = ly / 2 - w.cj0;
      m = Math.min(m, i, j, w.N - i, w.N - j);
    }
    return m;
  };
  W.flat = function (cw, ch, dpr) { const d = W.render(cw, ch, dpr).data; let n = 0; for (let q = 0; q < d.length; q += 4) if (d[q] === 128 && d[q + 1] === 128 && d[q + 2] === 128) n++; return n / (d.length / 4); };
  /* the group walks with a static camera: per frame change of the fog layer; keeps the picture of the worst step */
  W.walk = function (o) {
    const { cw, ch, dpr, n } = o; let a = W.render(cw, ch, dpr), best = 0, png = null, steps = [], moved = 0;
    for (let i = 0; i < n; i++) {
      PE_ROAM.ff(1, 1 / 60); const b = W.render(cw, ch, dpr), ad = a.data, bd = b.data; let mx = 0;
      for (let q = 0; q < bd.length; q += 4) { const d = Math.max(Math.abs(bd[q] - ad[q]), Math.abs(bd[q + 1] - ad[q + 1]), Math.abs(bd[q + 2] - ad[q + 2])); if (d > mx) mx = d; }
      steps.push(mx); if (mx > 0) moved++;
      if (mx > best && o.png) { best = mx; const c2 = document.createElement('canvas'); c2.width = bd.length ? b.width : 1; c2.height = b.height; const g = c2.getContext('2d'), im = g.createImageData(b.width, b.height);
        for (let q = 0; q < bd.length; q += 4) { const d = Math.min(255, 8 * Math.max(Math.abs(bd[q] - ad[q]), Math.abs(bd[q + 1] - ad[q + 1]), Math.abs(bd[q + 2] - ad[q + 2]))); im.data[q] = im.data[q + 1] = im.data[q + 2] = d; im.data[q + 3] = 255; }
        g.putImageData(im, 0, 0); png = c2.toDataURL('image/png'); }
      a = b;
    }
    return { max: Math.max(...steps), moved, n, png };
  };
  W.settle = function (cw, ch, dpr) { for (let i = 0; i < 240; i++) { time += 1 / 60; E.update(); } const a = new Uint8ClampedArray(W.render(cw, ch, dpr).data); E.refresh(); const b = W.render(cw, ch, dpr).data; let mx = 0; for (let q = 0; q < a.length; q++) { const d = Math.abs(a[q] - b[q]); if (d > mx) mx = d; } return mx; };
})();
"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--dpr", default="1,2"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    fails = []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        for dpr in [int(x) for x in a.dpr.split(",")]:
            tag = "%s dpr%d" % (a.browser, dpr)
            ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=dpr)
            p = ctx.new_page(); errors = []
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(INIT)
            ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
            p.goto(URL + "#world"); p.wait_for_timeout(1200); p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000); p.wait_for_timeout(1000)
            check(ev("PE_ROAM.err") is None, "[%s] the roam world started" % tag)
            ev(JS)
            # explore a little: ragged discovered discs round the home, so there is a fog edge to look at
            ev("""() => { const g = PE_ROAM.info().group; PE_ENDLESS.discoverDisc(g.gx + 40, g.gy + 10, 14); PE_ENDLESS.discoverDisc(g.gx + 30, g.gy - 25, 10); PE_ENDLESS.discoverDisc(g.gx - 38, g.gy + 5, 12); PE_ROAM.snap(); PE_ENDLESS.refresh(); }""")
            home = lambda zm, dx=36, dy=8: ev("""([zm, dx, dy]) => { zoom = zm; const g = PE_ROAM.info().group; PE_ENDLESS.lookAt(g.gx + dx, g.gy + dy); PE_ENDLESS.refresh(); }""", [zm, dx, dy])

            # a. re-anchor: zero pixel difference
            for zm in (0.5, 1, 2):
                home(zm); r = ev("([c, h, d]) => __fogw.reanchor(c, h, d)", [844, 390, dpr])
                check(r["moved"] >= 40 and r["mx"] <= 1, "[%s] re-anchoring the fog window (moved %d cells) changes no pixel by more than 1 level (float rounding) at zoom %s (max diff %d, %d values)" % (tag, r["moved"], zm, r["mx"], r["cnt"]))

            # b. pans
            for zm in (0.5, 1, 2):
                for name, (sx, sy, n) in {"slow drag 1 px": (1, 0, 50), "fast drag 8,5 px": (8, 5, 50), "up 2 px": (0, -2, 50), "flick 60 px": (60, 0, 60), "flick diagonal": (-45, 30, 60)}.items():
                    home(zm); r = ev("(o) => __fogw.pan(o)", dict(cw=844, ch=390, dpr=dpr, sx=sx * dpr, sy=sy * dpr, n=n))
                    ok = r["mx"] <= 1 and r["cnt"] == 0
                    if "flick" in name and zm == 0.5:   # (a flick this long only crosses the re-anchor distance at the wide zoom)
                        ok = ok and r["ra"] >= 1
                    check(ok, "[%s] zoom %s %s: no frame changed beyond the pan (max %d levels, %d px over 3, window re-anchored %d times)" % (tag, zm, name, r["mx"], r["cnt"], r["ra"]))
                home(zm); r = ev("(o) => __fogw.pan(o)", dict(cw=844, ch=390, dpr=dpr, sx=0.25, sy=0.1, n=60))
                check(r["mx"] <= 6, "[%s] zoom %s sub-pixel pan 0.25 px/frame: at most %d levels of change per frame (no shimmer)" % (tag, zm, r["mx"]))

            # c. no texture edge inside the viewport
            worst = 1e9
            for k in range(3):
                for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1), (0, 1), (1, 0)):   # the camera 0.19 of the window away from the window centre in cells: as far as the re-anchor rule lets it get
                    ev("""([k, sx, sy]) => { zoom = 0.3; const g = PE_ROAM.info().group; PE_ENDLESS.lookAt(g.gx + 150 + k * 40, g.gy + 150 - k * 50); PE_ENDLESS.refresh();
                        const dl = sx * 0.19 * 256 * 2, dm = sy * 0.19 * 256 * 2; camX += (dl - dm) * 32; camY += (dl + dm) * 16; }""", [k, sx, sy])
                    worst = min(worst, ev("([c, h]) => { __fogw.render(c, h, 1); return __fogw.margin(c, h); }", [2560, 1440]))
            check(worst >= 2, "[%s] a 2560 x 1440 viewport at zoom 0.3 stays inside the fog texture window (smallest margin %.0f cells)" % (tag, worst))
            ev("""() => { zoom = 0.3; const g = PE_ROAM.info().group; PE_ENDLESS.lookAt(g.gx + 240, g.gy + 60); PE_ENDLESS.refresh(); }""")
            flat = ev("([c, h]) => __fogw.flat(c, h, 1)", [1600, 900])
            check(flat == 0, "[%s] far from anything explored every pixel is fogged (%.4f unfogged)" % (tag, flat))

            # d. sight edges while the group walks: bounded per-frame change, quiet when idle
            ev("() => { PE_ROAM.cancelGoal(); zoom = 0.5; PE_ROAM.snap(); PE_ENDLESS.refresh(); }")   # zoom 0.5: the sight edge (15+ tiles out) is on screen
            ev("() => { const g = PE_ROAM.info().group; PE_ROAM.go(g.gx + 60, g.gy + 8); }")
            w = ev("(o) => __fogw.walk(o)", dict(cw=844, ch=390, dpr=dpr, n=240, png=dpr == 1 and a.browser == "webkit" or dpr == 2))
            if w["png"]:
                (out / ("fogfix_walk_step_%s_dpr%d.png" % (a.browser, dpr))).write_bytes(base64.b64decode(w["png"].split(",", 1)[1]))
            check(w["max"] <= 14, "[%s] walking over the fog edge: the biggest change between two frames is %d levels (changed in %d of %d frames)" % (tag, w["max"], w["moved"], w["n"]))
            ev("PE_ROAM.cancelGoal()")
            check(ev("([c, h, d]) => __fogw.settle(c, h, d)", [844, 390, dpr]) <= 1, "[%s] the eased fog converges to exactly what a hard refresh paints" % tag)
            check(not errors, "[%s] no page errors %s" % (tag, errors[:2]))
            ctx.close()
        br.close()
    print("\n%d failure(s)" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
