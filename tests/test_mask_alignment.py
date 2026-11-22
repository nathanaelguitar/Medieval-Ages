#!/usr/bin/env python3
"""Team-colour mask alignment, every unit set and building in manifest_masks.js (headless WebKit).

    python3 tests/test_mask_alignment.py [--sets mhc,knight,...] [--tol 2] [--report FILE] [--shots DIR]

The game tints a red/other-colour unit by drawing a small patch over the blue frame: the patch is the strip
image `masks/<set>_<clip>_d<dir>.png` cropped at [strip x, 0, w, h] and drawn on the frame at [fx, fy]
(manifest_masks.js "bb": [fx, fy, w, h, strip x]). If a strip and the manifest disagree (a mask regenerated
without its manifest, a different frame count, a shifted crop) the tint lands on the wrong pixels: on the
Conquistador it slid along the horse. This test rebuilds exactly that composite in the page, per set x clip x
direction x frame, and checks (tolerance --tol px, default 2):
  - counts: the mask has as many frames as the blue animation; every strip file exists;
  - every box lies inside its sprite frame and inside its strip (strip at least as big as the box says);
  - the mask's own ink bounding box sits inside the box (the box is the ink grown by 1px, so a strip whose
    content sits elsewhere fails here);
  - the mask's ink bounding box sits inside the sprite silhouette's bounding box (+tol);
  - at most 3 % of the mask's ink lies outside the sprite silhouette grown by tol px (a mask on the wrong
    frame or shifted puts a band of tint in thin air or on the horse's background).
A set passes when no frame fails. Failing sets are listed with their worst frames. The page is served over
http from a throwaway server so the canvases are readable (the game itself runs from file:// and never reads
pixels). Run on the Spark: ~/bin/spark-claim -n 'medieval conq tint' -d 'mask alignment' -m 4 -- python3 tests/test_mask_alignment.py

mhc (the Conquistador) must pass; the run exits 1 when it fails, 0 otherwise unless --strict (then any failing
set fails the run). With --shots DIR it also spawns the Conquistador for both teams in the real game (file://),
walks them and saves consecutive frames at zoom 2 (the before/after screenshots of the tint glitch).
"""
import argparse
import functools
import http.server
import json
import os
import sys
import threading
from pathlib import Path

try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "ios" / "WebGame"
MUST_PASS = ["mhc"]

CHECK_JS = r"""
async ([sets, tol, maxOutside]) => {
  const load = src => new Promise(res => { const i = new Image(); i.onload = () => res(i); i.onerror = () => res(null); i.src = src; });
  const get = async f => { const r = await fetch(f); return r.ok ? r.text() : ''; };
  window.POCKET_EMPIRES_SPRITES = {}; window.PE_TEAM_MASKS = {};
  const names = (await (await fetch('/sprites/_list.json')).json());
  for (const n of names) { const t = await get('/sprites/' + n); (0, eval)(t); }
  const SPR = window.POCKET_EMPIRES_SPRITES, MSK = window.PE_TEAM_MASKS;
  const cv = document.createElement('canvas'), cx = cv.getContext('2d', {willReadFrequently: true});
  const alpha = (img, sx, sy, w, h) => { cv.width = Math.max(w, 1); cv.height = Math.max(h, 1); cx.clearRect(0, 0, w, h);
    cx.drawImage(img, sx, sy, w, h, 0, 0, w, h); const d = cx.getImageData(0, 0, w, h).data, a = new Uint8Array(w * h);
    for (let i = 0; i < a.length; i++) a[i] = d[i * 4 + 3]; return a; };
  const out = {};
  const frameCheck = (si, sw, sh, mi, bb, tol) => {
    // si: sprite image, mi: strip image, bb: [fx, fy, w, h, sx]
    const [fx, fy, w, h, sx] = bb, why = [];
    if (fx < 0 || fy < 0 || fx + w > sw || fy + h > sh) why.push(`box ${bb.slice(0, 4)} outside the ${sw}x${sh} frame`);
    if (sx + w > mi.naturalWidth || h > mi.naturalHeight) why.push(`strip ${mi.naturalWidth}x${mi.naturalHeight} too small for box ${w}x${h} at x ${sx}`);
    if (why.length) return {why, out: 1, dx: 99, dy: 99};
    const sa = alpha(si, 0, 0, sw, sh), ma = alpha(mi, sx, 0, w, h);
    // ink bbox of the mask, in frame coordinates
    let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1, ink = 0, outside = 0;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (ma[y * w + x] > 8) {
      const X = fx + x, Y = fy + y; ink++;
      if (X < x0) x0 = X; if (X > x1) x1 = X; if (Y < y0) y0 = Y; if (Y > y1) y1 = Y;
      let near = false;
      for (let j = -tol; j <= tol && !near; j++) for (let i = -tol; i <= tol; i++) { const px = X + i, py = Y + j;
        if (px >= 0 && py >= 0 && px < sw && py < sh && sa[py * sw + px] > 24) { near = true; break; } }
      if (!near) outside++;
    }
    if (!ink) return {why: ['empty mask in a box'], out: 1, dx: 0, dy: 0, ink: 0};
    // sprite silhouette bbox
    let sx0 = 1e9, sy0 = 1e9, sx1 = -1, sy1 = -1;
    for (let y = 0; y < sh; y++) for (let x = 0; x < sw; x++) if (sa[y * sw + x] > 24) { if (x < sx0) sx0 = x; if (x > sx1) sx1 = x; if (y < sy0) sy0 = y; if (y > sy1) sy1 = y; }
    // how far the ink bbox pokes out of the box and out of the sprite bbox
    const inBox = Math.max(fx - x0, fy - y0, x1 - (fx + w - 1), y1 - (fy + h - 1));
    const gapL = Math.max(0, x0 - fx) , gapT = Math.max(0, y0 - fy), gapR = Math.max(0, fx + w - 1 - x1), gapB = Math.max(0, fy + h - 1 - y1);
    const poke = Math.max(sx0 - x0, sy0 - y0, x1 - sx1, y1 - sy1);
    const o = outside / ink;
    if (inBox > tol) why.push(`ink leaves the box by ${inBox}`);
    if (Math.max(gapL, gapT, gapR, gapB) > tol + 1) why.push(`ink bbox sits ${Math.max(gapL, gapT, gapR, gapB)}px inside its box (shifted strip)`);
    if (poke > tol) why.push(`ink bbox ${poke}px outside the sprite bbox`);
    if (o > maxOutside) why.push(`${(o * 100).toFixed(0)}% of the mask is off the sprite`);
    return {why, out: o, poke, ink};
  };
  for (const set of sets) {
    const m = MSK[set]; if (!m) { out[set] = {error: 'no mask entry'}; continue; }
    const rep = {frames: 0, bad: [], countBad: [], worst: 0};
    if (m.clips) {
      for (const [ck, c] of Object.entries(m.clips)) {
        const [clip, d] = ck.split('_d'); const an = SPR[`${set}_${m.base || 'blue'}_${clip}_d${d}`];
        if (!an || !an.files) { rep.countBad.push(`${ck}: no blue animation`); continue; }
        if (an.files.length !== c.bb.length) rep.countBad.push(`${ck}: sprite ${an.files.length} frames, mask ${c.bb.length}`);
        const mi = await load('/sprites/' + c.file);
        if (!mi) { rep.countBad.push(`${ck}: strip ${c.file} missing`); continue; }
        for (let i = 0; i < Math.min(an.files.length, c.bb.length); i++) {
          const bb = c.bb[i]; if (!bb[2]) continue;
          const si = await load('/sprites/' + an.files[i]); if (!si) { rep.countBad.push(`${ck}#${i}: frame missing`); continue; }
          const r = frameCheck(si, si.naturalWidth, si.naturalHeight, mi, bb, tol); rep.frames++;
          rep.worst = Math.max(rep.worst, r.out || 0);
          if (r.why.length) rep.bad.push(`${ck}#${i}: ${r.why[0]}`);
        }
      }
    } else if (m.bb) {   // a single-image building
      const key = set, f = (SPR[key] && SPR[key].file) || key + '.png';
      const si = await load('/sprites/' + f), mi = await load('/sprites/' + m.file);
      if (!si || !mi) rep.countBad.push('image missing');
      else { const r = frameCheck(si, si.naturalWidth, si.naturalHeight, mi, m.bb, tol); rep.frames++; rep.worst = r.out || 0; if (r.why.length) rep.bad.push(`${set}: ${r.why[0]}`); }
    }
    out[set] = rep;
  }
  return out;
}
"""


def serve():
    sprites = sorted(p.name for p in (WEB / "sprites").glob("manifest_*.js"))
    sprites = [n for n in sprites if n != "manifest_masks.js"] + ["manifest_masks.js"]

    class H(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/sprites/_list.json":
                b = json.dumps(sprites).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
                return
            if self.path == "/blank.html":
                b = b"<!doctype html><title>mask alignment</title>"
                self.send_response(200); self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
                return
            super().do_GET()

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(WEB)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def all_sets():
    s = (WEB / "sprites" / "manifest_masks.js").read_text()
    i = s.index("PE_TEAM_MASKS || {}, ") + len("PE_TEAM_MASKS || {}, ")
    return list(json.loads(s[i:s.rindex(");")]))


def shots(pw, out, browser):
    """The Conquistador, both teams, walking: consecutive frames at zoom 2 (tint vs the sprite it belongs to)."""
    Path(out).mkdir(parents=True, exist_ok=True)
    br = getattr(pw, browser).launch()
    ctx = br.new_context(viewport={"width": 900, "height": 560}, device_scale_factor=2)
    page = ctx.new_page()
    page.on("pageerror", lambda e: None)
    page.add_init_script("try{localStorage.setItem('pe_civ','spa');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;")
    page.goto((WEB / "index.html").as_uri())
    page.wait_for_timeout(2500)
    page.evaluate("document.getElementById('startBtn').click()")
    page.evaluate("""(() => { paused = true; const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
      let x0 = null, y0 = null;
      for (let r = 8; r < 30 && x0 === null; r++) for (let a = 0; a < 32; a++) {
        const x = tc.cx + Math.cos(a / 32 * 6.283) * r, y = tc.cy + Math.sin(a / 32 * 6.283) * r; let ok = true;
        for (let j = -2; j <= 8 && ok; j++) for (let i = -2; i <= 8 && ok; i++) if (!passable(Math.floor(x + i), Math.floor(y + j), 0)) ok = false;
        if (ok) { x0 = x; y0 = y; break; } }
      window.__c = [mkUnit(0, 'mhc', x0, y0), mkUnit(1, 'mhc', x0 + 1.6, y0 + 1.6)];
      for (const u of window.__c) { u.hd = 0; u.order = {type: 'idle'}; }
      selection = []; zoom = 2; centreOn(window.__c); followMute = 99;
      const k = document.getElementById('keyCard'); if (k) k.hidden = true; })""")
    page.wait_for_timeout(2500)
    for n in range(6):
        page.evaluate("""((n) => { for (const u of window.__c) { u.moving = true; u.anim += 0.9; u.hd = n * 0.0 + 0.0; u.lpx = u.x - 0.02; u.lpy = u.y - 0.02; }
          window.__c[0].hd = 0.8; window.__c[1].hd = 0.8; })""", n)
        page.wait_for_timeout(450)
        page.screenshot(path=os.path.join(out, f"conq_tint_walk_{n}.png"))
    br.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", help="comma list (default: every set in manifest_masks.js)")
    ap.add_argument("--tol", type=int, default=2)
    ap.add_argument("--max-outside", type=float, default=0.03)
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--report", help="write the per-set JSON here")
    ap.add_argument("--shots", help="directory for before/after screenshots of the walking Conquistador")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any failing set, not only mhc")
    a = ap.parse_args()
    sets = a.sets.split(",") if a.sets else all_sets()
    srv = serve()
    port = srv.server_address[1]
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        page = br.new_context().new_page()
        page.on("pageerror", lambda e: print("pageerror", e))
        page.goto(f"http://127.0.0.1:{port}/blank.html")
        res = page.evaluate(CHECK_JS, [sets, a.tol, a.max_outside])
        br.close()
        if a.shots:
            shots(pw, a.shots, a.browser)
    if a.report:
        Path(a.report).write_text(json.dumps(res, indent=1))
    failing = []
    print(f"{'set':14s} {'frames':>6s} {'bad':>5s} {'counts':>6s} {'worst off-sprite':>16s}  result")
    for s in sets:
        r = res[s]
        if "error" in r:
            print(f"{s:14s} {r['error']}"); failing.append(s); continue
        ok = not r["bad"] and not r["countBad"]
        if not ok:
            failing.append(s)
        print(f"{s:14s} {r['frames']:6d} {len(r['bad']):5d} {len(r['countBad']):6d} {r['worst'] * 100:15.1f}%  {'PASS' if ok else 'FAIL'}")
    for s in failing:
        r = res[s]
        print(f"FAIL {s}: " + "; ".join((r.get("countBad") or [])[:3] + (r.get("bad") or [])[:3]) if "error" not in r else f"FAIL {s}: {r['error']}")
    must = [s for s in MUST_PASS if s in sets and s in failing]
    print(f"{len(sets) - len(failing)}/{len(sets)} sets aligned; failing: {failing or 'none'}")
    if must:
        print("FAIL: must-pass sets misaligned:", must)
        sys.exit(1)
    if a.strict and failing:
        sys.exit(1)


if __name__ == "__main__":
    main()
