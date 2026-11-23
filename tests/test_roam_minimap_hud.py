#!/usr/bin/env python3
"""Roam HUD lives on the minimap (owner 2026-11-20): no left HUD panel (#roamHud); the place + distance caption (#roamCap) sits under the round minimap, ONE slim chip
(#roamChip: 'Walking: N km' + Stop #roamStop, or 'Back to group' #roamBack) under it; the rim house button (#mmHome): tap = Home view, hold ~450 ms = Send group home
(also the small #roamHomeSend button). Layout is checked at 844x390, 390x844 and 1280x720: caption/chip never overlap the minimap, the resource pills, the other
controls or each other. Screenshots go to /tmp/ow_preview/hud_*.png.  python3 tests/test_roam_minimap_hud.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

VIEWS = [("landscape 844x390", 844, 390, "landscape"), ("portrait 390x844", 390, 844, "portrait"), ("desktop 1280x720", 1280, 720, "desktop")]
SKIP = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;localStorage.setItem('pe_keys_seen2','1');"
OUT = Path("/tmp/ow_preview"); OUT.mkdir(parents=True, exist_ok=True)
RECTS = """() => { const R = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }, vis = e => { if (!e) return false; const cs = getComputedStyle(e); const r = e.getBoundingClientRect(); return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 1 && r.height > 1; };
  const out = { mm: R(document.getElementById('mmWrap')), cap: R(document.getElementById('roamCap')), chip: vis(document.getElementById('roamChip')) ? R(document.getElementById('roamChip')) : null, pills: [], others: [], vw: innerWidth, vh: innerHeight };
  document.querySelectorAll('#resbar .pill, #resbar > *').forEach(e => { if (vis(e)) out.pills.push(R(e)); });
  ['joyZone', 'panel', 'selBtn', 'sword', 'objBox', 'keyCard'].forEach(id => { const e = document.getElementById(id); if (vis(e)) out.others.push([id, R(e)]); });
  const circ = document.getElementById('mmWrap').getBoundingClientRect(); out.circle = [circ.left + circ.width / 2, circ.top + circ.height / 2, Math.min(circ.width, circ.height) / 2];
  return out; }"""

def hit(a, b, pad=0):
    return a[0] < b[2] - pad and b[0] < a[2] - pad and a[1] < b[3] - pad and b[1] < a[3] - pad

def main():
    errors, fails = [], []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = pw.webkit.launch()
        for name, w, h, tag in VIEWS:
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=(w < 900)); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(SKIP)
            ev = p.evaluate
            def ff(n): ev("PE_ROAM.ff(%d)" % n)
            def layout(label):
                r = ev(RECTS); box = lambda k: r[k]
                ok = True; why = []
                cap = r["cap"]; chip = r["chip"]
                # nothing of the caption/chip overlaps the minimap circle's box, the pills, the other controls or each other
                for nm, b in (("cap", cap), ("chip", chip)):
                    if not b: continue
                    if hit(b, r["mm"]): ok = False; why.append(nm + " over the minimap")
                    for q in r["pills"]:
                        if hit(b, q): ok = False; why.append(nm + " over a resource pill")
                    for oid, q in r["others"]:
                        if hit(b, q): ok = False; why.append("%s %s over #%s %s" % (nm, [round(x) for x in b], oid, [round(x) for x in q]))
                    if b[0] < 0 or b[2] > r["vw"] or b[3] > r["vh"]: ok = False; why.append(nm + " off screen")
                    if b[2] - b[0] > 141: ok = False; why.append(nm + " wider than 140 px")
                if chip and hit(cap, chip): ok = False; why.append("cap over chip")
                check(ok, "%s, %s: caption%s clear of the minimap, pills, controls and each other %s" % (name, label, "/chip" if chip else "", why))
                return r
            p.goto(URL + "#world"); p.wait_for_timeout(1800)
            ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.wait_for_timeout(900)
            ev("localStorage.removeItem('pe_hint_homehold')")
            # the caption is filled and #roamMm is placed by the HUD tick: poll for it (a fixed 0.9 s is too short when the page runs at a few frames a second on a loaded machine)
            p.wait_for_function("(document.getElementById('roamPlace') || {}).textContent && document.getElementById('roamMm').style.left", timeout=30000); p.wait_for_timeout(300)
            if tag == "landscape":
                check(ev("!document.getElementById('roamHud')"), "no #roamHud box exists")
                check(ev("document.querySelectorAll('#roamHud,#roamMm button.ic').length") == 0, "no old HUD buttons")
            # nothing but the resource pills sits in the top-left quarter strip
            tl = ev("""() => { const bad = []; document.querySelectorAll('body *').forEach(e => { const cs = getComputedStyle(e); if (!(cs.position === 'fixed' || cs.position === 'absolute')) return; if (e.closest('#resbar') || e.id === 'resbar') return;
              const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4 || cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0 || cs.pointerEvents === 'none' && !e.id) return;
              if (e.tagName === 'CANVAS' || r.width > innerWidth * 0.6) return; if (r.left < 160 && r.top < 80 && r.right < innerWidth * 0.5) bad.push(e.id || e.className || e.tagName); }); return bad; }""")
            check(not tl, "%s: nothing in the top-left but the resource pills %s" % (name, tl[:6]))
            layout("at home")
            cap = ev("document.getElementById('roamPlace').textContent + ' | ' + document.getElementById('roamPos').textContent")
            check(("At home" in cap or "of home" in cap) and len(cap) > 6, "%s: the caption shows the place and distance (%s)" % (name, cap))
            # walk far away: the caption follows; the home send button appears
            # WEST, beyond the 70-tile resident rule, so the walking group really is away from home. (East runs the villagers into the English camp at x~960 and the whole group is killed
            # on the way, 5 -> 0 at 1280x720; west the camp costs one or two villagers but a party survives.)
            ev("PE_ROAM.go(PE_ROAM.info().group.gx - 150, PE_ROAM.info().group.gy)")
            for _ in range(120):
                ff(20)
                if ev("PE_ROAM.info().goal") is None: break
            ev("PE_ROAM.cancelGoal('test')"); ff(2)
            p.wait_for_timeout(600)
            cap2 = ev("document.getElementById('roamPos').textContent")
            far = ev("(() => { const g = PE_ROAM.info().group, h = PE_ROAM.home; return [g.n, Math.hypot(g.gx - h.x, g.gy - h.y)]; })()")
            check(far[0] >= 1 and far[1] > 75, "%s: a surviving walking group stands beyond the 70-tile resident rule (n=%d, %.0f tiles from home)" % (name, far[0], far[1]))
            check("km" in cap2 and "west" in cap2 and cap2 != cap, "%s: the caption updated as the group walked (%s)" % (name, cap2))
            check(ev("PE_ROAM.canSendHome") and ev("getComputedStyle(document.getElementById('roamHomeSend')).display") != "none", "%s: the small send-home button shows when far from home" % name)
            st = ev("[getComputedStyle(document.getElementById('roamChip')).display, !!PE_HOME.away, document.getElementById('roamBack').style.display, !!PE_ROAM.info().goal]"); check(st[0] == 'none', "%s: no chip while idle %s" % (name, st))
            layout("idle, far from home")
            if tag == "landscape": p.screenshot(path=str(OUT / "hud_landscape.png"))
            # long-press on the house = send the group home (a long walk with the chip + Stop)
            box = ev("(() => { const r = document.getElementById('mmHome').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
            p.mouse.move(*box); p.mouse.down(); p.wait_for_timeout(650)
            # the long-press fires from a timer while the button is held: on a loaded machine that timer runs late, so hold until the order exists (up to 6 s) instead of releasing at a fixed 650 ms
            try: p.wait_for_function("!!PE_ROAM.info().goal || !!(PE_HOME.position() && PE_HOME.position().goal)", timeout=6000)
            except Exception: pass
            p.mouse.up(); p.wait_for_timeout(700)
            check(ev("!!PE_ROAM.info().goal || !!(PE_HOME.position() && PE_HOME.position().goal)"), "%s: long-press on the house sends the group home" % name)
            check(not ev("PE_ROAM.viewHome"), "%s: a long-press does NOT also jump the camera home" % name)
            try: p.wait_for_function("getComputedStyle(document.getElementById('roamChip')).display !== 'none' && getComputedStyle(document.getElementById('roamStop')).display !== 'none'", timeout=8000)   # poll: the chip shows on the next HUD tick
            except Exception: pass
            chip = ev("(() => { const c = document.getElementById('roamChip'); return [getComputedStyle(c).display, document.getElementById('roamGoal').textContent, getComputedStyle(document.getElementById('roamStop')).display, getComputedStyle(document.getElementById('roamBack')).display]; })()")
            check(chip[0] != "none" and chip[1].startswith(("Walking:", "Caminando:")) and chip[2] != "none" and chip[3] == "none", "%s: the Walking chip with Stop is shown, no Back chip (%s)" % (name, chip))
            r = layout("walking chip")
            check(r["chip"] is not None and r["chip"][1] >= r["cap"][3] - 1, "%s: the chip sits under the caption" % name)
            p.screenshot(path=str(OUT / ("hud_%s_walking.png" % tag if tag != "landscape" else "hud_landscape_walking.png")))
            # Stop (the x) cancels
            p.click("#roamStop"); ff(1); p.wait_for_timeout(500)
            check(ev("PE_ROAM.info().goal") is None and ev("!(PE_HOME.position() && PE_HOME.position().goal)"), "%s: Stop cancels the walk" % name)
            try: p.wait_for_function("getComputedStyle(document.getElementById('roamChip')).display === 'none'", timeout=8000)   # poll: the chip hides on the next HUD tick
            except Exception: pass
            check(ev("getComputedStyle(document.getElementById('roamChip')).display") == "none", "%s: the chip is gone after Stop" % name)
            # the chevron button sends the group home too, then Stop again
            p.click("#roamHomeSend"); p.wait_for_timeout(500)
            check(ev("!!PE_ROAM.info().goal || !!(PE_HOME.position() && PE_HOME.position().goal)"), "%s: the » button also sends the group home" % name)
            p.click("#roamStop"); p.wait_for_timeout(400)
            # tap on the house = Home view; the group becomes a party that is away -> 'Back to group' chip
            p.click("#mmHome"); p.wait_for_timeout(900)
            check(ev("!!PE_ROAM.viewHome") and ev("!!PE_HOME.away"), "%s: tapping the house jumps the camera home (the group is away)" % name)
            chip = ev("(() => [getComputedStyle(document.getElementById('roamChip')).display, getComputedStyle(document.getElementById('roamBack')).display, getComputedStyle(document.getElementById('roamGoal')).display])()")
            check(chip[0] != "none" and chip[1] != "none" and chip[2] == "none", "%s: 'Back to group' chip shown while the window is away (%s)" % (name, chip))
            layout("back-to-group chip")
            p.screenshot(path=str(OUT / ("hud_%s_back.png" % tag if tag != "landscape" else "hud_landscape_back.png")))
            if tag == "desktop": p.screenshot(path=str(OUT / "hud_desktop.png"))
            p.click("#roamBack"); ff(1); p.wait_for_timeout(800)
            check(not ev("!!PE_HOME.away"), "%s: Back to group returns to the party" % name)
            try: p.wait_for_function("getComputedStyle(document.getElementById('roamChip')).display === 'none'", timeout=8000)   # poll: the chip hides on the next HUD tick
            except Exception: pass
            check(ev("getComputedStyle(document.getElementById('roamChip')).display") == "none", "%s: the chip is gone back at the group" % name)
            # the minimap tap still opens the Map
            ev("PE_ROAM.openMap && 0")
            c = ev("(() => { const r = document.getElementById('mm').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
            p.mouse.click(*c); p.wait_for_timeout(700)
            check(ev("!!PE_ROAM.mapOpen"), "%s: tapping the minimap opens the Map" % name)
            ctx.close()
        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
