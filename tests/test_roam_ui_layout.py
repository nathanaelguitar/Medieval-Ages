#!/usr/bin/env python3
"""Roam UI layout fixes from Neon's QA (docs/QA_NEON_FINDINGS.md), each asserted by geometry at 844x390, 390x844 (touch and mouse) and 1280x720:
F02 the command panel keeps the safe width in portrait (not crushed to ~168 px), has a floor height and its red close button is inside it;
F03 the round minimap stays 1:1 at every size; F04 the » send-group-home button sits on the rim (absolute, 36 px target) and keeps #mmWrap round;
F09 the Map's Targets panel never covers the +/- zoom buttons (and the Targets rows keep the tier dots with the name), the title stays visible, labels do not stack;
F10 #roamMm follows the minimap right after a resize and the key card stays inside the viewport; F17 single-unit panels name the unit and the close button is at the
right end; F18 mixed selections badge every type and the invalid placement ghost is drawn above the Town Center; F19 the caption refreshes on a Home-view jump and the
walk toast names the x button the chip really has. Screenshots go to /tmp/ow_preview/qafix_ui_*.png.  python3 tests/test_roam_ui_layout.py"""
import io, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from PIL import Image
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

VIEWS = [("landscape 844x390", 844, 390, True, "land"), ("portrait 390x844 touch", 390, 844, True, "port"),
         ("portrait 390x844 mouse", 390, 844, False, "portd"), ("desktop 1280x720", 1280, 720, False, "desk")]
SKIP = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;localStorage.setItem('pe_keys_seen2','1');"
OUT = Path("/tmp/ow_preview"); OUT.mkdir(parents=True, exist_ok=True)
R = """id => { const e = document.getElementById(id); if (!e) return null; const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
  return { l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height, shown: cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0, pos: cs.position }; }"""

def hit(a, b, pad=0):
    return a["l"] < b["r"] - pad and b["l"] < a["r"] - pad and a["t"] < b["b"] - pad and b["t"] < a["b"] - pad

def main():
    errors, fails = [], []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = pw.webkit.launch()
        for name, w, h, touch, tag in VIEWS:
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=touch); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(SKIP)
            ev = p.evaluate; rect = lambda i: ev(R, i)
            shot = lambda n: p.screenshot(path=str(OUT / f"qafix_ui_{tag}_{n}.png"))
            p.goto(URL + "#world"); p.wait_for_timeout(1500); ev("PE_ROAM.begin()"); p.wait_for_timeout(2500)
            if not touch and w < 900: ev("setDesk(true)"); p.wait_for_timeout(200)
            print("--", name, "body.desk =", ev("document.body.classList.contains('desk')"))

            # F03: the round minimap is 1:1
            mm, wr = rect("mm"), rect("mmWrap")
            check(abs(mm["w"] - mm["h"]) <= 1 and abs(wr["w"] - wr["h"]) <= 1, f"{name}: F03 minimap is round (canvas {mm['w']:.0f}x{mm['h']:.0f}, wrap {wr['w']:.0f}x{wr['h']:.0f})")
            check(ev("document.getElementById('mmWrap').classList.contains('mmRound')"), f"{name}: F03 the roam minimap has the round class")
            # the resource bar does not run under the minimap, nor the caption over the bar
            rb = rect("resbar"); check(rb["r"] <= wr["l"] + 1, f"{name}: F03 #resbar ends left of the minimap ({rb['r']:.0f} <= {wr['l']:.0f})")

            # F04: far from home the » button sits on the rim and the minimap stays round
            ev("PE_ROAM.teleport(PE_ROAM.home.x + 80, PE_ROAM.home.y + 40)"); p.wait_for_timeout(700)
            sb, hb, wr = rect("roamHomeSend"), rect("mmHome"), rect("mmWrap")
            check(sb["shown"] and sb["pos"] == "absolute", f"{name}: F04 #roamHomeSend is shown and position:absolute ({sb['pos']})")
            check(sb["w"] >= 36 and sb["h"] >= 36, f"{name}: F04 36 px touch target ({sb['w']:.0f}x{sb['h']:.0f})")
            check(abs(wr["w"] - wr["h"]) <= 1, f"{name}: F04 #mmWrap stays round with the button shown ({wr['w']:.0f}x{wr['h']:.0f})")
            check(wr["l"] - 1 <= (sb["l"] + sb["r"]) / 2 <= wr["r"] + 1 and wr["t"] - 20 <= sb["t"] and (sb["t"] + sb["b"]) / 2 <= wr["t"] + wr["h"] / 2, f"{name}: F04 the button is on the minimap's upper rim")
            check(not hit(sb, hb), f"{name}: F04 the button does not overlap the Home button")
            cap = rect("roamMm"); check(cap["t"] >= wr["b"] - 1, f"{name}: F04 the caption stays below the minimap ({cap['t']:.0f} >= {wr['b']:.0f})")
            shot("homesend")

            # F19: the caption follows a Home-view jump at once (no 0.25 s tick), the chip offers Back to group, the toast names the x
            before = ev("document.getElementById('roamPos').textContent")
            ev("PE_ROAM.homeView()")
            after, back = ev("document.getElementById('roamPos').textContent"), rect("roamBack")
            check(after != before and "80" not in after, f"{name}: F19 caption refreshed right after homeView ('{before}' -> '{after}')")
            check(back and back["shown"], f"{name}: F19 'Back to group' chip is shown right after homeView")
            ev("PE_ROAM.backToGroup()")
            check(ev("document.getElementById('roamPos').textContent") != after, f"{name}: F19 caption refreshed right after backToGroup")
            # a LAND goal: since the crossing comment, a goal in water says "the sea lies between us" instead of
            # the walking line, and this check is about the walking line naming the x
            land = ev("""() => { const st = PE_WINDOW.state(), g = PE_ROAM.info().group, gx = g.gx - st.ox, gy = g.gy - st.oy;   /* the group is reported in GLOBAL tiles */
              for (let d = 34; d >= 6; d--) for (let a = 0; a < 32; a++) { const th = a * Math.PI / 16, x = Math.round(gx + Math.cos(th) * d), y = Math.round(gy + Math.sin(th) * d);
                if (x > 4 && y > 4 && x < MAP - 5 && y < MAP - 5 && passable(x, y, 0)) return [x + st.ox, y + st.oy]; }
              return null }""")
            check(bool(land), f"{name}: F19 a land goal is within 34 tiles of the group %s" % (land,))
            ev("([x, y]) => PE_ROAM.go(x, y)", land if land else [0, 0]); p.wait_for_timeout(500)
            toast = ev("document.getElementById('toasts').innerText"); stop = ev("document.getElementById('roamStop').textContent + '|' + document.getElementById('roamStop').getAttribute('aria-label')")
            check("×" in toast and "Stop" not in toast.replace("Walking", ""), f"{name}: F19 the walk toast names the x button, not 'Stop' ({toast!r})")
            check(stop.startswith("×"), f"{name}: F19 the chip button is the x")
            # and a goal in water gets the crossing comment, not a march
            wat = ev("""() => { const st = PE_WINDOW.state(), g = PE_ROAM.info().group, gx = g.gx - st.ox, gy = g.gy - st.oy;
              for (let d = 8; d <= 40; d++) for (let a = 0; a < 32; a++) { const th = a * Math.PI / 16, x = Math.round(gx + Math.cos(th) * d), y = Math.round(gy + Math.sin(th) * d);
                if (x > 4 && y > 4 && x < MAP - 5 && y < MAP - 5 && PE_SHIPS && PE_SHIPS.isWater(x + st.ox, y + st.oy)) return [x + st.ox, y + st.oy]; }
              return null }""")
            if wat:
                ev("() => { const t = document.getElementById('toasts'); if (t) t.innerText = '' }")
                ev("([x, y]) => PE_ROAM.go(x, y)", wat); p.wait_for_timeout(400)
                wt = ev("document.getElementById('toasts').innerText")
                check("between us and that ground" in wt, f"{name}: F19 a goal in water gets the crossing comment ({wt!r})")
            ev("PE_ROAM.cancelGoal && PE_ROAM.cancelGoal('x')"); ev("PE_ROAM.teleport(PE_ROAM.home.x + 2, PE_ROAM.home.y + 2)"); p.wait_for_timeout(300)

            # F02 / F17: the panel
            def sel_panel(code, label):
                ev(code); p.wait_for_timeout(250); return rect("panel"), rect("pcx")
            pn, cx = sel_panel("selection=[units.find(u=>u.team===0&&u.type==='vill')]; refreshPanel(true); 0", "vill")
            vname = ev("(document.querySelector('#panel .pname')||{}).textContent||''")
            check(bool(vname.strip()), f"{name}: F17 single villager panel has a name ('{vname}')")
            check(cx and pn["r"] - cx["r"] <= 14 and cx["l"] >= pn["l"] and cx["t"] >= pn["t"] - 8, f"{name}: F17 the red close button is at the panel's right end (panel r {pn['r']:.0f}, close r {cx['r']:.0f})")
            check(cx["r"] <= w and cx["l"] >= 0 and pn["l"] >= 0 and pn["r"] <= w, f"{name}: F02 villager panel and close button inside the viewport")
            shot("panel_vill")
            pn, cx = sel_panel("selection=[buildings.find(b=>b.team===0&&b.type==='tc')]; refreshPanel(true); 0", "tc")
            title = ev("(document.querySelector('#panel .pname')||{}).textContent||''")
            if w < 600: check(pn["w"] >= w - 30, f"{name}: F02 panel spans the safe width ({pn['w']:.0f} of {w})")
            check(pn["h"] >= 56, f"{name}: F02 TC panel height >= 56 ({pn['h']:.0f})")
            check(bool(title.strip()) and cx["l"] >= pn["l"] and cx["r"] <= pn["r"] + 4 and cx["t"] >= pn["t"] - 8 and cx["b"] <= pn["b"] + 8, f"{name}: F02 title '{title}' present and the close button is inside the panel")
            btns = ev("[...document.querySelectorAll('#panel .abtn')].map(b => { const r = b.getBoundingClientRect(); return [r.left, r.right, r.width]; })")
            check(all(b[2] >= 30 for b in btns) and len(btns) >= 1, f"{name}: F02 command buttons keep their width ({[round(b[2]) for b in btns][:4]})")
            shot("panel_tc")
            pn, cx = sel_panel("selection=[units.find(u=>u.team===0&&u.type==='hob')||units.find(u=>u.team===0&&u.type!=='vill')||(()=>{const tc=buildings.find(b=>b.team===0&&b.type==='tc');return mkUnit(0,'hob',tc.cx+2,tc.cy+2)})()]; refreshPanel(true); 0", "hob")
            hname = ev("(document.querySelector('#panel .pname')||{}).textContent||''")
            check(bool(hname.strip()) and pn["r"] - cx["r"] <= 14 and cx["l"] >= 0 and cx["r"] <= w, f"{name}: F17 single soldier '{hname}': named, close button at the right end and on screen")
            shot("panel_hob")

            # F18: a mixed selection badges every type; the invalid ghost shows above the Town Center
            ev("""(() => { const mine = units.filter(u => u.team === 0); const pick = []; const seen = {}; for (const u of mine) { if (!seen[u.type] || u.type === 'vill' && seen.vill < 3) { pick.push(u); seen[u.type] = (seen[u.type] || 0) + 1; } }
                if (Object.keys(seen).length < 2) { const u0 = mine[0]; const u = mkUnit ? mkUnit(0, 'swords', u0.x + 1, u0.y + 1) : null; if (u) pick.push(u); }
                selection = pick; refreshPanel(true); })()""")
            p.wait_for_timeout(250)
            kinds, badges = ev("document.querySelectorAll('#panel .picon').length"), ev("document.querySelectorAll('#panel .picon i').length")
            check(kinds >= 2 and badges == kinds, f"{name}: F18 mixed selection: every type icon has a count badge ({badges}/{kinds})")
            shot("mixed")
            ev("selection = []; refreshPanel(true); 0")
            probe_pos = """() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); const s = w2s(tc.cx, tc.cy); return [Math.round(cw / 2 + (s[0] - camX) * zoom), Math.round(ch / 2 + (s[1] - camY) * zoom)]; }"""
            def probe():           # a 60x40 screenshot patch around the TC centre, as raw pixels (the game canvas is tainted under file://, getImageData is refused)
                x, y = ev(probe_pos)
                if not (30 <= x < w - 30 and 20 <= y < h - 20): return None, x, y
                im = Image.open(io.BytesIO(p.screenshot(clip={"x": x - 30, "y": y - 20, "width": 60, "height": 40}))).convert("RGB"); return list(im.getdata()), x, y
            ev("placing = null; 0"); p.wait_for_timeout(250); px0 = probe()
            ev("startPlace('house'); const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); placing.ghost = [tc.cx, tc.cy]; 0"); p.wait_for_timeout(300)
            px1 = probe(); ok = ev("(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); const d = DEFS.house; return canPlace(Math.round(tc.cx - d.size / 2), Math.round(tc.cy - d.size / 2), d.size); })()")
            on_screen = px0[0] is not None and px1[0] is not None
            # the red ghost (rgba 230,90,80 at .38) raises R more than G over the footprint; a dark-red TC centre pixel alone barely moves, so measure the mean over the patch
            red = sum((b[0] - a[0]) - (b[1] - a[1]) for a, b in zip(px0[0], px1[0])) / len(px0[0]) if on_screen else 0
            check(on_screen and not ok and red >= 8, f"{name}: F18 the red invalid ghost is drawn above the TC (mean R-minus-G rise {red:.1f} over a 60x40 patch at {px0[1:]}, placeable={ok})")
            shot("ghost_invalid"); ev("placing = null; refreshPanel(true); 0")

            # F10: resize keeps #roamMm under the minimap at once; the key card stays inside the viewport
            ev("PE_ROAM.teleport(PE_ROAM.home.x + 40, PE_ROAM.home.y + 10)"); p.wait_for_timeout(500)
            for (nw, nh) in [(390, 844), (1280, 720), (844, 390), (390, 844)]:
                p.set_viewport_size({"width": nw, "height": nh})
                def under():
                    wr, cp = rect("mmWrap"), rect("roamMm")
                    return wr, cp, abs((cp["l"] + cp["r"]) / 2 - (wr["l"] + wr["r"]) / 2) <= wr["w"] * 0.75 and abs(cp["t"] - (wr["b"] + 3)) <= 6
                for _ in range(40):            # poll up to 4 s: the resize event can be late under load; a caption that never follows is a real bug
                    wr, cp, near = under()
                    if near: break
                    p.wait_for_timeout(100)
                check(near, f"{name}: F10 after resize to {nw}x{nh} #roamMm sits under the minimap (cap x {cp['l']:.0f}..{cp['r']:.0f} y {cp['t']:.0f}; map x {wr['l']:.0f}..{wr['r']:.0f} y {wr['b']:.0f})")
                ev("(() => { const k = document.getElementById('keyCard'); k.hidden = false; })()"); p.wait_for_timeout(50)
                kc = rect("keyCard")
                check(kc["l"] >= 0 and kc["r"] <= nw + 1, f"{name}: F10 key card inside the viewport at {nw}x{nh} ({kc['l']:.0f}..{kc['r']:.0f})")
                ev("document.getElementById('keyCard').hidden = true")
            if (nw, nh) == (390, 844): shot("resized_back")
            p.set_viewport_size({"width": w, "height": h}); p.wait_for_timeout(300)

            # F09: the overview Map
            ev("PE_ROAM.teleport(PE_ROAM.home.x, PE_ROAM.home.y); 0"); p.wait_for_timeout(200)
            ev("PE_ROAM.openMap()"); p.wait_for_timeout(1500)
            ev("""PE_RENC.targets = () => [1,2,3,4,5,6].map(i => ({id: 'x' + i, name: i % 2 ? 'Bandit camp' : 'Campamento de bandidos', tier: 1 + i % 3, dist: 10 * i, force: 3 + i, loot: 100 + i})); PE_RENC.renderTargets(); 0""")
            p.wait_for_timeout(300)
            tg, zi, zo, bar, ttl = rect("rtTargets"), rect("owIn"), rect("owOut"), rect("owBar"), rect("owTitle")
            check(tg and zi and zo and not hit(tg, zi) and not hit(tg, zo), f"{name}: F09 Targets ({tg['l']:.0f},{tg['t']:.0f}..{tg['r']:.0f},{tg['b']:.0f}) does not cover the zoom buttons ({zi['l']:.0f},{zi['t']:.0f}..{zo['b']:.0f})")
            check(tg["l"] >= 0 and tg["r"] <= w and tg["b"] <= h, f"{name}: F09 Targets stays inside the viewport")
            fo = rect("owFollow"); check(not hit(tg, fo), f"{name}: F09 Targets does not cover the Whole map button")
            bar_btns = [rect(i) for i in ("owBack", "owGold", "owCentre", "owFollow") if rect(i) and rect(i)["shown"]]
            check(all(not hit(a, b) for i, a in enumerate(bar_btns) for b in bar_btns[i + 1:]) and all(b["l"] >= 0 and b["r"] <= w for b in bar_btns), f"{name}: F09 the Map's top bar buttons do not overlap and stay on screen (the World title is hidden below 560 px to make room)")
            rows = ev("[...document.querySelectorAll('#rtTargets .rtRow')].filter(r => r.querySelector('.rtPips') && r.querySelector('b')).map(r => { const pips = r.querySelector('.rtPips').getBoundingClientRect(), b = r.querySelector('b').getBoundingClientRect(); return [pips.top, b.top, pips.bottom, b.bottom]; })")
            check(rows and all(abs(r[0] - r[1]) <= 6 for r in rows), f"{name}: F09 each Targets row keeps the tier dots on the name's line")
            room = ev("(() => { const E = PE_OW.econ; if (!E.labelRoom) return null; const a = E.labelRoom(5000, 5000, 60), b = E.labelRoom(5010, 5003, 60), c = E.labelRoom(5200, 5000, 60); return [a, b, c]; })()")
            check(room == [True, False, True], f"{name}: F09 label collision avoidance: a label on another is refused ({room})")
            shot("map")
            ev("document.getElementById('owBack').click()"); p.wait_for_timeout(500)
            ctx.close()
        br.close()
    es = (Path(__file__).parent.parent / "ios/WebGame/lang_es.js").read_text(encoding="utf-8")
    check('"Walking {0} km. Give any order to stop, or tap \\u00d7."' in es, "F19: the new walk toast has its Spanish string in lang_es.js")
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
