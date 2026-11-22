#!/usr/bin/env python3
"""Your banner + the civ banner (ios/WebGame/banner.js). Headless WebKit against file://, in the roam world.
The pause menu's 'Banner' button opens the BANNER card (#banOv): the CIV banner (herald arms on the civ colours, automatic, not editable) and YOUR banner (12 dye swatches, 1-3 initials A-Z in
the bundled blackletter font, shape, trim, Save). Checks: the card opens from the menu and sits inside the screen at 844x390, 390x844 and 1280x720; live preview updates; the initials box takes at most 3 letters, uppercased,
only A-Z; blocked combinations are refused; Save persists across a reload (localStorage pe_banner_v1 and the roam sidecar); a saved banner replaces the red team pennant on the buildings (pixel check of the game canvas);
the civ banner is not editable; the diplomacy 'Yours' row shows the mini banner; the font is bundled and loaded; no page errors. Screenshots: /tmp/ow_preview/banner_*.png.
    python3 tests/test_banner.py"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
import functools, http.server, threading
from test_mounted_shooters import URL as FILE_URL, ROOT

# served over http: a canvas that drew the herald PNGs is tainted under file:// (getImageData / toDataURL throw there), the pixel checks need it readable
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
SRV = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "ios" / "WebGame")))
threading.Thread(target=SRV.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d/index.html" % SRV.server_address[1]

VIEWS = [("landscape 844x390", 844, 390, "landscape"), ("portrait 390x844", 390, 844, "portrait"), ("desktop 1280x720", 1280, 720, "desktop")]
SKIP = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;localStorage.setItem('pe_keys_seen2','1');"
OUT = Path("/tmp/ow_preview"); OUT.mkdir(parents=True, exist_ok=True)
# pixels of a canvas within `tol` of a colour, and pixels far from every given colour (the 'ink')
PIX = """([sel, rgb, tol]) => { const c = document.querySelector(sel), g = c.getContext('2d'), d = g.getImageData(0, 0, c.width, c.height).data; let near = 0, opaque = 0, light = 0;
  for (let i = 0; i < d.length; i += 4) { if (d[i + 3] < 200) continue; opaque++; const dr = d[i] - rgb[0], dg = d[i + 1] - rgb[1], db = d[i + 2] - rgb[2]; if (dr * dr + dg * dg + db * db < tol * tol) near++; if (d[i] > 200 && d[i + 1] > 190 && d[i + 2] > 160) light++; }
  return { near, opaque, light }; }"""


def hexrgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def main():
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = pw.webkit.launch()
        for vi, (name, w, h, tag) in enumerate(VIEWS):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=(w < 900)); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(SKIP)
            ev = p.evaluate

            def enter():
                p.goto(URL + "#world"); p.wait_for_timeout(1800)
                ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.wait_for_timeout(900)

            def open_card():
                p.click("#ppause"); p.wait_for_timeout(250); p.click("#pmBanner"); p.wait_for_timeout(500)

            enter()
            check(ev("localStorage.getItem('pe_banner_v1')") is None and ev("PE_BANNER.isCustom()") is False, "%s: a new player has no custom banner yet (plain team pennant)" % name)
            d = ev("PE_BANNER.get()")
            check(d["initials"] == "SC" and d["bg"] == "azure" and d["shape"] == "swallowtail", "%s: the default is the civ colour + the first two letters of the civ (%s)" % (name, d))
            open_card()
            check(ev("getComputedStyle(document.getElementById('banOv')).display") == "flex", "%s: the Banner button in the menu opens the card" % name)
            r = ev("(() => { const R = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }; return { card: R(document.getElementById('banCard')), vw: innerWidth, vh: innerHeight, save: R(document.getElementById('banSave')), sw: [...document.querySelectorAll('#banSw button')].map(R), civ: R(document.getElementById('banCiv')), mine: R(document.getElementById('banMine')), sh: document.getElementById('banCard').scrollHeight, ch: document.getElementById('banCard').clientHeight }; })()")
            c = r["card"]
            check(c[0] >= 0 and c[2] <= r["vw"] and c[1] >= 0 and c[3] <= r["vh"], "%s: the card fits the screen %s of %dx%d" % (name, [round(x) for x in c], r["vw"], r["vh"]))
            check(all(q[2] - q[0] >= 24 and q[3] - q[1] >= 24 for q in r["sw"]) and len(r["sw"]) == 12, "%s: 12 colour swatches, each at least 24 px" % name)
            check(r["civ"][2] <= r["mine"][0] + 1, "%s: the civ banner and your banner sit side by side" % name)
            ev("document.getElementById('banCard').scrollTop = 1e6"); sv = ev("(() => { const b = document.getElementById('banSave').getBoundingClientRect(); return [b.top, b.bottom]; })()")
            check(sv[0] >= 0 and sv[1] <= r["vh"], "%s: Save is reachable (scrolls into view)" % name)
            ev("document.getElementById('banCard').scrollTop = 0")
            p.screenshot(path=str(OUT / ("banner_editor_%s.png" % tag)))
            if tag != "desktop":
                p.keyboard.press("Escape"); p.wait_for_timeout(200)
                check(ev("getComputedStyle(document.getElementById('banOv')).display") == "none" and ev("getComputedStyle(document.getElementById('pauseOv')).display") != "none", "%s: Escape closes only the card, the menu stays" % name)
                ctx.close(); continue

            # ---- desktop: the full flow ----
            p.wait_for_function("PE_BANNER.fontReady()", timeout=8000)
            nl = ev("document.fonts.load(\"20px BannerBL\", 'ABC').then(l => l.length)")
            check(nl == 1 and ev("PE_BANNER.fontReady()"), "the bundled blackletter font loads (offline, from fonts/banner-blackletter.woff2): %s face(s)" % nl)
            civ0 = ev("document.getElementById('banCiv').toDataURL()")
            check(ev(PIX, ["#banCiv", [77, 132, 221], 80])["near"] > 800, "the civ banner is painted on the civ colour (blue for Scotland)")
            ini = p.locator("#banIni")
            ini.fill(""); ini.press_sequentially("abcd"); p.wait_for_timeout(100)
            check(ini.input_value() == "ABC", "initials: 'abcd' typed -> 'ABC' (uppercased, max 3) [%s]" % ini.input_value())
            ini.fill(""); ini.press_sequentially("1-a9ñ"); p.wait_for_timeout(100)
            check(ini.input_value() == "A", "initials: digits, symbols and n-tilde are dropped [%s]" % ini.input_value())
            check(ev("PE_BANNER.work().initials") == "A", "the live work copy follows the box")
            ini.fill(""); ini.press_sequentially("mjr"); p.wait_for_timeout(100)
            # live preview: colour + ink
            p.click("#banSw button[data-c=teal]"); p.wait_for_timeout(150)
            px = ev(PIX, ["#banMine", hexrgb("#1b7a7a"), 55])
            check(px["near"] > 0.25 * px["opaque"] > 0, "live preview: the chosen colour (teal) fills the cloth %s" % px)
            check(px["light"] > 40, "live preview: the initials add light (cream) pixels on the cloth %s" % px)
            a = ev("document.getElementById('banMine').toDataURL()")
            ini.fill(""); p.wait_for_timeout(100); b0 = ev(PIX, ["#banMine", hexrgb("#1b7a7a"), 55])
            check(b0["light"] < px["light"] - 30, "live preview: with no initials the ink pixels vanish (%d -> %d)" % (px["light"], b0["light"]))
            ini.press_sequentially("mjr"); p.wait_for_timeout(100)
            p.click("#banShape button[data-v=pennant]"); p.wait_for_timeout(120); b = ev("document.getElementById('banMine').toDataURL()")
            check(a != b, "live preview: the shape changes the picture")
            p.click("#banTrim button[data-v=silver]"); p.wait_for_timeout(120); c2 = ev("document.getElementById('banMine').toDataURL()")
            check(b != c2, "live preview: the trim changes the picture")
            p.click("#banSw button[data-c=sable]"); p.wait_for_timeout(120)
            check(ev("PE_BANNER.work().fg") == "cream", "dark dye -> cream ink")
            p.click("#banSw button[data-c=argent]"); p.wait_for_timeout(120)
            check(ev("PE_BANNER.work().fg") == "sable", "pale dye -> dark ink")
            # blocked / empty combinations
            for bad in ["sex", "kkk", "wtf"]:
                ini.fill(""); ini.press_sequentially(bad); p.click("#banSave"); p.wait_for_timeout(150)
                check(ev("localStorage.getItem('pe_banner_v1')") is None and ev("PE_BANNER.isCustom()") is False and len(ev("document.getElementById('banErr').textContent")) > 3, "blocked initials '%s' are refused with a message, nothing saved" % bad)
            ini.fill(""); p.click("#banSave"); p.wait_for_timeout(150)
            check(ev("localStorage.getItem('pe_banner_v1')") is None, "empty initials are refused")
            # the civ banner cannot be edited
            p.click("#banCiv"); p.wait_for_timeout(100)
            check(ev("document.getElementById('banCiv').toDataURL()") == civ0 and ev("document.querySelectorAll('#banCiv, #banCiv *').length") == 1 and ev("PE_BANNER.isCustom()") is False, "the civ banner is not editable: clicking it changes nothing and it has no controls")
            # save a real one
            p.click("#banSw button[data-c=crimson]"); p.click("#banShape button[data-v=rectangle]"); p.click("#banTrim button[data-v=gold]"); ini.fill(""); ini.press_sequentially("mjr")
            p.wait_for_timeout(100); p.screenshot(path=str(OUT / "banner_editor_filled.png"))
            p.click("#banSave"); p.wait_for_timeout(200)
            sv = json.loads(ev("localStorage.getItem('pe_banner_v1')") or "null")
            check(sv and sv["initials"] == "MJR" and sv["bg"] == "crimson" and sv["shape"] == "rectangle" and sv["trim"] == "gold", "Save writes pe_banner_v1 %s" % sv)
            check(ev("document.getElementById('banErr').textContent").endswith("Saved"), "Save says Saved")
            p.keyboard.press("Escape"); p.wait_for_timeout(200)
            check(ev("getComputedStyle(document.getElementById('banOv')).display") == "none" and ev("getComputedStyle(document.getElementById('pauseOv')).display") != "none", "Escape closes only the card")
            p.click("#pmResume"); p.wait_for_timeout(600)
            # the pennant on a building uses the saved colours
            ev("window.__pen = []; const o = PE_BANNER.drawPennant; PE_BANNER.drawPennant = function (g, x, y, wv) { const r = o.call(this, g, x, y, wv); const t = g.getTransform(); const q = t.transformPoint({ x: x + 5, y: y + 6 }); window.__pen.push({ r, x: q.x, y: q.y, id: g.canvas.id }); return r; }; 1")
            p.wait_for_timeout(700)
            pen = ev("window.__pen.filter(q => q.r && q.id === 'game' && q.x > 0 && q.y > 0 && q.x < innerWidth && q.y < innerHeight)")
            check(len(pen) > 0, "your buildings fly your banner (%d pennants drawn in 0.7 s)" % len(pen))
            if pen:
                q = pen[-1]; hit = ev("([x, y]) => { const g = document.getElementById('game').getContext('2d'), s = 6, d = g.getImageData(Math.round(x) - s, Math.round(y) - s, 2 * s, 2 * s).data; let red = 0, tot = 0; for (let i = 0; i < d.length; i += 4) { tot++; const dr = d[i] - 155, dg = d[i + 1] - 28, db = d[i + 2] - 42; if (dr * dr + dg * dg + db * db < 70 * 70) red++; } return { red, tot }; }", [q["x"], q["y"]])
                check(hit["red"] >= 8, "the pennant on a building shows the crimson of your banner (%d of %d pixels near crimson)" % (hit["red"], hit["tot"]))
                p.screenshot(path=str(OUT / "banner_pennant.png"), clip={"x": max(0, q["x"] - 140), "y": max(0, q["y"] - 100), "width": 280, "height": 200})
            p.screenshot(path=str(OUT / "banner_pennant_full.png"))
            # the minimap home marker carries your dye and initials
            check(ev("document.getElementById('mmHome').title").endswith("MJR"), "the minimap home marker tooltip carries your initials [%s]" % ev("document.getElementById('mmHome').title"))
            # the diplomacy row
            p.click("#mmDip"); p.wait_for_timeout(500)
            check(ev("!!document.querySelector('#dipPanel .dipBn')") and ev("document.querySelector('#dipPanel .dipBn').src.startsWith('data:image/png')"), "the diplomacy 'Yours' row shows your mini banner instead of the colour swatch")
            p.screenshot(path=str(OUT / "banner_diplomacy.png")); p.keyboard.press("Escape"); p.wait_for_timeout(200)
            # persistence: sidecar + reload
            ev("PE_ROAM.save()")
            check(json.loads(ev("localStorage.getItem('pe_roam_v1')")).get("bn", {}).get("initials") == "MJR", "the roam sidecar carries the banner (bn)")
            p.reload(); enter()
            check(ev("PE_BANNER.isCustom()") is True and ev("PE_BANNER.get().initials") == "MJR" and ev("PE_BANNER.get().bg") == "crimson", "the saved banner persists across a reload")
            # the sidecar fills in when the profile has none
            ev("localStorage.removeItem('pe_banner_v1')"); p.evaluate("PE_BANNER.reset()")
            ev("PE_BANNER.restore(JSON.parse(localStorage.getItem('pe_roam_v1')).bn)")
            check(ev("PE_BANNER.get().initials") == "MJR", "a profile with no banner takes it back from the roam sidecar")
            open_card(); p.wait_for_timeout(300)
            check(ev("document.getElementById('banIni').value") == "MJR" and ev("PE_BANNER.work().shape") == "rectangle", "re-opening the card starts from the saved banner")
            p.screenshot(path=str(OUT / "banner_editor_reopened.png"))
            ctx.close()
        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
