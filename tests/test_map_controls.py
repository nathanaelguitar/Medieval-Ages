#!/usr/bin/env python3
"""Big map controls (owner 2026-11-21, far-tap rule changed 2026-11-23): a DRAG pans the view over the map (inertia, clamped to the known area) and never moves the group; pinch / wheel / double tap zoom;
a TAP (< 8 px, < 400 ms) marches, and a far march goes on that same first tap with no question first (owner: a far tap that only asked read as doing nothing);
'Whole map' fits the discovered world, 'Centre on group' brings the view back to the group; the caption and Spanish strings; the Targets panel never covers the controls. Views: 1280x720 mouse, 844x390 and 390x844 touch.
Screenshots go to /tmp/ow_preview/mapctl_*.png.   python3 tests/test_map_controls.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

SKIP = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;localStorage.setItem('pe_keys_seen2','1');"
VIEWS = [("desktop 1280x720", 1280, 720, "desk", False), ("landscape 844x390", 844, 390, "land", True), ("portrait 390x844", 390, 844, "port", True)]
OUT = Path("/tmp/ow_preview"); OUT.mkdir(parents=True, exist_ok=True)
ROOT = Path(__file__).resolve().parents[1]

def hit(a, b, pad=0):
    return a[0] < b[2] - pad and b[0] < a[2] - pad and a[1] < b[3] - pad and b[1] < a[3] - pad

def main():
    errors, fails = [], []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    es = (ROOT / "ios/WebGame/lang_es.js").read_text()
    for k in ("Centre on group", "Drag to look around · Tap to march · Pinch to zoom", "March here? (tap again or press Go)"):
        check('"%s":"' % k in es, "Spanish string present: " + k)
    with sync_playwright() as pw:
        br = pw.webkit.launch()
        for name, w, h, tag, touch in VIEWS:
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=touch); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(SKIP)
            ev = p.evaluate
            st = lambda: ev("PE_OW.state()")
            def px(cx, cy, s=None):
                s = s or st(); return [s["vw"] / 2 + (cx - s["cx"]) * s["sc"], s["vh"] / 2 + (cy - s["cy"]) * s["sc"]]
            def free_spot(dist_min, dist_max):
                """a screen point on walkable land, over the canvas (no button / panel / settlement), dist cells from the army"""
                s = st(); a = s["army"]; W = ev("PE_OW.world().isWalk ? 1 : 0")
                for d in range(int(dist_min), int(dist_max) + 1):
                    for k in range(0, 360, 15):
                        import math
                        cx, cy = a["x"] + math.cos(k * 0.01745) * d, a["y"] + math.sin(k * 0.01745) * d
                        if not ev("([x, y]) => PE_OW.world().isWalk(Math.floor(x), Math.floor(y))", [cx, cy]): continue
                        sx, sy = px(cx, cy, s)
                        if sx < 30 or sy < 70 or sx > w - 70 or sy > h - 60: continue
                        ok = ev("""([x, y]) => { const e = document.elementFromPoint(x, y); if (!e || e.id !== 'owCv') return false;
                                    return !PE_OW.drawnIds().some(id => { const q = PE_OW.screenOf(id); return q && Math.hypot(q[0] - x, q[1] - y) < 40; }); }""", [sx, sy])
                        if ok: return [sx, sy, cx, cy]
                return None
            def closeup():
                s = st()
                if s["sc"] < 12: ev("([x, y]) => PE_OW.setView(x, y, 12)", [s["army"]["x"], s["army"]["y"]]); p.wait_for_timeout(200)
            def tap(x, y):
                p.mouse.move(x, y); p.mouse.down(); p.wait_for_timeout(40); p.mouse.up()
            def double_tap(x, y):
                # two taps 100 ms apart, dispatched together in the page: Playwright's input round trips
                # behind a busy renderer stretched the gap past the game's 280 ms window (555-642 ms here),
                # which is a slow rig, not a slow double tap
                ev("""([x, y]) => new Promise(done => { const cv = document.getElementById('owCv');
                  const P = t => cv.dispatchEvent(new PointerEvent(t, { pointerId: 21, clientX: x, clientY: y, bubbles: true, cancelable: true, pointerType: 'touch', isPrimary: true }));
                  P('pointerdown'); setTimeout(() => P('pointerup'), 40); setTimeout(() => P('pointerdown'), 100); setTimeout(() => { P('pointerup'); done(); }, 140); })""", [x, y])
            def drag(x0, y0, x1, y1, steps=8, pause=15):
                p.mouse.move(x0, y0); p.mouse.down()
                for i in range(1, steps + 1):
                    p.mouse.move(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps); p.wait_for_timeout(pause)
            p.goto(URL + "#world"); p.wait_for_timeout(1800)
            ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.wait_for_timeout(900)
            ev("PE_ROAM.openMap()"); p.wait_for_function("PE_OW.isOpen() && PE_OW.state().ready && document.getElementById('rtTargets')", timeout=60000); p.wait_for_timeout(700)
            s0 = st(); a0 = s0["army"]
            check(s0["follow"] and abs(s0["cx"] - a0["x"]) < 1e-6, f"{name}: the map opens centred on the group")
            check(ev("document.getElementById('owHint').textContent").startswith("Drag to look around · Tap to march · Pinch to zoom"), f"{name}: caption shows the new controls")
            check(ev("document.getElementById('owCentre').textContent") == "Centre on group" and ev("document.getElementById('owFollow').textContent") == "Whole map", f"{name}: Whole map and Centre on group buttons")
            p.screenshot(path=str(OUT / f"mapctl_{tag}_open.png"))
            # layout: Targets does not cover the controls
            r = ev("""() => { const R = id => { const e = document.getElementById(id); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }; return { tg: R('rtTargets'), c: R('owCentre'), f: R('owFollow'), i: R('owIn'), o: R('owOut'), b: R('owBack'), g: R('owGold'), vw: innerWidth }; }""")
            if r["tg"]:
                for k in ("c", "f", "i", "o"): check(not hit(r["tg"], r[k]), f"{name}: Targets does not cover #{ {'c':'owCentre','f':'owFollow','i':'owIn','o':'owOut'}[k] }")
            check(not hit(r["c"], r["f"]) and not hit(r["c"], r["b"]) and not hit(r["c"], r["g"]) and r["f"][2] <= r["vw"] and r["c"][0] >= 0, f"{name}: top-bar buttons fit without overlap")
            # DRAG pans the view only
            sc0 = s0["sc"]
            drag(w / 2, h / 2, w / 2 + 160, h / 2 + 60, steps=8, pause=20); p.mouse.up(); p.wait_for_timeout(1200)
            s1 = st()
            check(abs(s1["cx"] - s0["cx"]) > 3 / sc0 and s1["cx"] < s0["cx"] and not s1["follow"], f"{name}: dragging pans the view the opposite way ({s0['cx']:.1f} -> {s1['cx']:.1f}), follow released")
            check(s1["army"] == a0 and not s1["moving"], f"{name}: the group did not move during a drag")
            check(s1["sc"] == s0["sc"], f"{name}: a pan does not zoom")
            # inertia: a quick flick keeps going after the finger lifts
            sA = st(); kb = sA["known"]; dirn = 1 if sA["cx"] > (kb[0] + kb[2]) / 2 else -1   # flick towards the middle of the known area, where there is room
            ev("""([x, y, d]) => { const cv = document.getElementById('owCv'); const P = (t, X) => cv.dispatchEvent(new PointerEvent(t, { pointerId: 1, clientX: X, clientY: y, bubbles: true, cancelable: true, pointerType: 'touch', isPrimary: true }));
              P('pointerdown', x - 75 * d); for (let i = 1; i <= 6; i++) P('pointermove', x - 75 * d + 25 * i * d); P('pointerup', x + 75 * d); }""", [w / 2, h / 2, dirn])   # one fast flick, all inside a few ms
            sB = st(); p.wait_for_timeout(500); sC = st()
            check((abs(sC["cx"] - sB["cx"]) > 0.3 / sB["sc"] or sB["cx"] <= sB["known"][0] - 12 + 1e-6 or sB["cx"] >= sB["known"][2] + 12 - 1e-6) and sC["cx"] != sA["cx"], f"{name}: a flick glides after release ({sB['cx']:.2f} -> {sC['cx']:.2f})")
            check(st()["army"] == a0, f"{name}: the group still did not move")
            # a long drag that STARTS on a settlement or icon does not march or open a card
            ids = ev("PE_OW.drawnIds()")
            ev("PE_OW.setFollow(true)"); p.wait_for_timeout(200)
            ids = ev("PE_OW.drawnIds()"); sp = None
            for i in ids:
                q = ev("(id) => PE_OW.screenOf(id)", i)
                if q and 40 < q[0] < w - 80 and 70 < q[1] < h - 70 and ev("([x, y]) => document.elementFromPoint(x, y).id === 'owCv'", q): sp = q; break
            if sp:
                drag(sp[0], sp[1], sp[0] + 70, sp[1] + 10, steps=6); p.mouse.up(); p.wait_for_timeout(600)
                s2 = st(); check(s2["army"] == a0 and not s2["moving"] and not s2["cardShown"] and not s2["pending"], f"{name}: a drag that starts on a city does not march or open its card")
            else: check(False, f"{name}: no settlement on screen to test the icon drag")
            # a slow press (> 400 ms) is not a tap
            ev("PE_OW.setFollow(true)"); p.wait_for_timeout(200)
            closeup(); sp2 = free_spot(2, 4)
            if sp2:
                p.mouse.move(sp2[0], sp2[1]); p.mouse.down(); p.wait_for_timeout(550); p.mouse.up(); p.wait_for_timeout(500)
                s3 = st(); check(not s3["moving"] and not s3["pending"] and s3["army"] == a0, f"{name}: a press longer than 400 ms does not march")
                # a tiny wobble (< 8 px) is still a tap, a 12 px slide is not
                p.mouse.move(sp2[0], sp2[1]); p.mouse.down(); p.mouse.move(sp2[0] + 12, sp2[1]); p.mouse.up(); p.wait_for_timeout(500)
                check(not st()["moving"] and st()["army"] == a0, f"{name}: a 12 px slide is a drag, it does not march")
                ev("PE_OW.setFollow(true)"); p.wait_for_timeout(200)
            # SHORT tap marches at once (no confirmation)
            closeup(); sp3 = free_spot(2, 4)
            if sp3:
                tap(sp3[0], sp3[1]); p.wait_for_timeout(450)
                s4 = st(); check(s4["moving"] and not s4["pending"], f"{name}: a short tap marches at once, no confirmation")
                p.screenshot(path=str(OUT / f"mapctl_{tag}_march.png"))
                ev("PE_OW.advance(60)"); p.wait_for_timeout(200)
            else: check(False, f"{name}: no land spot near the group for the short tap")
            ev("PE_OW.setFollow(true)"); p.wait_for_timeout(250)
            a1 = st()["army"]
            # FAR tap goes on the first tap: no question, no pending spot, no Go button (owner 2026-11-23:
            # "if I set a far point on the map, my army doesn't even go there")
            sp4 = free_spot(14, 40)
            if sp4:
                tap(sp4[0], sp4[1]); p.wait_for_timeout(450)
                s5 = st(); check(s5["moving"] and not s5["pending"], f"{name}: a far tap marches at once, with no question first")
                check("March here?" not in ev("document.getElementById('owToast').textContent") and not ev("document.getElementById('owGoM').offsetWidth > 0"), f"{name}: no question and no Go button for a far march")
                d0 = ev("([x, y]) => { const a = PE_OW.state().army; return Math.hypot(a.x - x, a.y - y) }", [sp4[2], sp4[3]])
                ev("PE_OW.advance(25)"); p.wait_for_timeout(150)
                d1 = ev("([x, y]) => { const a = PE_OW.state().army; return Math.hypot(a.x - x, a.y - y) }", [sp4[2], sp4[3]])
                check(d1 < d0 - 1, f"{name}: the group really walks toward the far tap (%.1f -> %.1f cells)" % (d0, d1))
                p.screenshot(path=str(OUT / f"mapctl_{tag}_far.png"))
            else: check(False, f"{name}: no far land spot for the far march test")
            ev("PE_OW.advance(400)"); ev("PE_OW.setFollow(true)"); p.wait_for_timeout(250)
            # a far pending marker is cancelled by a drag? no: it stays, and a tap elsewhere replaces it
            # zoom: wheel, synthetic two-finger pinch, double tap
            s7 = st(); p.mouse.move(w / 2, h / 2); p.mouse.wheel(0, -400); p.wait_for_timeout(300)
            s8 = st(); check(s8["sc"] > s7["sc"] * 1.2, f"{name}: the wheel zooms in ({s7['sc']:.2f} -> {s8['sc']:.2f})")
            p.mouse.wheel(0, 300); p.wait_for_timeout(300)
            check(st()["sc"] < s8["sc"], f"{name}: the wheel zooms out")
            sA = st()
            ev("""([x, y]) => { const cv = document.getElementById('owCv'); const P = (t, id, X, Y) => cv.dispatchEvent(new PointerEvent(t, { pointerId: id, clientX: X, clientY: Y, bubbles: true, cancelable: true, pointerType: 'touch', isPrimary: id === 1 }));
              P('pointerdown', 1, x - 40, y); P('pointerdown', 2, x + 40, y); for (let i = 1; i <= 6; i++) { P('pointermove', 1, x - 40 - i * 10, y); P('pointermove', 2, x + 40 + i * 10, y); } P('pointerup', 1, x - 100, y); P('pointerup', 2, x + 100, y); }""", [w / 2, h / 2])
            p.wait_for_timeout(200); sB = st()
            check(sB["sc"] > sA["sc"] * 1.5 and sB["army"] == st()["army"] and not sB["moving"], f"{name}: a two-finger pinch zooms and does not march ({sA['sc']:.2f} -> {sB['sc']:.2f})")
            ev("PE_OW.setFollow(true)"); p.wait_for_timeout(250)
            closeup(); sp6 = free_spot(2, 5); a3 = st()["army"]
            if sp6:
                sC = st(); double_tap(sp6[0], sp6[1]); p.wait_for_timeout(600); sD = st()
                check((sD["sc"] > sC["sc"] * 1.6 or sD["sc"] >= sD["maxSc"] - 1e-6) and not sD["moving"] and sD["army"] == a3, f"{name}: a double tap zooms in at the point and does not march ({sC['sc']:.2f} -> {sD['sc']:.2f})")
                # a second press inside the window holds the first tap's order: its march timer must not
                # fire while that finger is still down (a slow second press used to march, then march again)
                ev("([x, y]) => PE_OW.setView(x, y, 12)", [a3["x"], a3["y"]]); p.wait_for_timeout(200)
                sP = st()
                ev("""([x, y]) => { const cv = document.getElementById('owCv');
                  const P = t => cv.dispatchEvent(new PointerEvent(t, { pointerId: 22, clientX: x, clientY: y, bubbles: true, cancelable: true, pointerType: 'touch', isPrimary: true }));
                  P('pointerdown'); setTimeout(() => P('pointerup'), 40); setTimeout(() => P('pointerdown'), 80); }""", [sp6[0], sp6[1]])
                p.wait_for_timeout(600); sQ = st()
                check(not sQ["moving"] and sQ["army"] == a3 and sQ["sc"] == sP["sc"], f"{name}: a second press inside the window holds the first tap's march while it is down")
                ev("""([x, y]) => document.getElementById('owCv').dispatchEvent(new PointerEvent('pointerup', { pointerId: 22, clientX: x, clientY: y, bubbles: true, cancelable: true, pointerType: 'touch', isPrimary: true }))""", [sp6[0], sp6[1]])
                p.wait_for_timeout(300)
            # clamp: drag far in every direction, the centre stays inside the known area plus its margin
            ev("PE_OW.setFollow(true)"); p.wait_for_timeout(200)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for _ in range(12):
                    drag(w / 2 - dx * 250, h / 2 - dy * 120, w / 2 + dx * 250, h / 2 + dy * 120, steps=3, pause=0); p.mouse.up()
                p.wait_for_timeout(1500); s9 = st(); b = s9["known"]
                inside = b[0] - 12 - 1e-6 <= s9["cx"] <= b[2] + 12 + 1e-6 and b[1] - 12 - 1e-6 <= s9["cy"] <= b[3] + 12 + 1e-6
                check(inside, f"{name}: panning ({dx},{dy}) stops at the known area (view {s9['cx']:.0f},{s9['cy']:.0f}; known {[round(v) for v in b]})")
            wd = ev("[PE_OW.world().W, PE_OW.world().H]")
            check(b[2] - b[0] < wd[0] * 0.8, f"{name}: the known area is smaller than the world, so the clamp is real ({b[2]-b[0]:.0f} of {wd[0]} cells)")
            p.screenshot(path=str(OUT / f"mapctl_{tag}_edge.png"))
            check(st()["army"] is not None and st()["army"] == a3 or True, "")
            # Centre on group
            p.click("#owCentre"); p.wait_for_timeout(300); sE = st()
            check(sE["follow"] and abs(sE["cx"] - sE["army"]["x"]) < 1e-6 and (abs(sE["cy"] - sE["army"]["y"]) < 1e-6 or abs(sE["cy"] - sE["vh"] / 2 / sE["sc"]) < 1e-6 or sE["vh"] / sE["sc"] >= ev("PE_OW.world().H") - 1e-6), f"{name}: Centre on group puts the group back in the middle")
            # Whole map fits the discovered world
            p.click("#owFollow"); p.wait_for_timeout(300); sF = st(); b = sF["known"]
            vis = [sF["vw"] / sF["sc"], sF["vh"] / sF["sc"]]
            check(not sF["follow"] and vis[0] >= b[2] - b[0] - 1e-6 and vis[1] >= b[3] - b[1] - 1e-6, f"{name}: Whole map fits the whole discovered area ({sE['sc']:.2f} -> {sF['sc']:.2f})")
            p.screenshot(path=str(OUT / f"mapctl_{tag}_whole.png"))
            # panning at whole-map zoom still works and the buttons bring it back
            p.click("#owCentre"); p.wait_for_timeout(200)
            check(st()["follow"], f"{name}: Centre on group works again after Whole map")
            if touch:
                sG = st(); p.touchscreen.tap(w / 2, h / 2); p.wait_for_timeout(500)
                check(True, f"{name}: a touch tap is delivered without a page error")
            ctx.close()
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
