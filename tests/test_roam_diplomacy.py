#!/usr/bin/env python3
"""Diplomacy in the roam world (slice D1; docs/DIPLOMACY.md, docs/OVERWORLD_DESIGN.md "Diplomacy"): ONE small button (#mmDip, at least 36 px) on the minimap rim opposite the house button opens a compact
panel (#dipPanel, max ~280 px, closes by a second tap, a tap outside or Escape) that lists the REALMS you have discovered (a baked world region with at least one discovered settlement): colour swatch, name,
'N towns' and a three-way Enemy / Neutral / Ally toggle; your own realm says 'Yours'. The stance is saved in the roam sidecar (pe_roam_v1 key dip; an old save: all Neutral). Ally (when the realm answers 'mutual')
reveals every settlement of the realm and allows trade; Enemy rings the realm's settlements red and sets atWar. Layout is checked at 844x390, 390x844 and 1280x720. Screenshots: /tmp/ow_preview/diplo_*.png.
    python3 tests/test_roam_diplomacy.py"""
import json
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
  const g = id => document.getElementById(id);
  const out = { mm: R(g('mmWrap')), home: R(g('mmHome')), dip: R(g('mmDip')), cap: R(g('roamCap')), chip: vis(g('roamChip')) ? R(g('roamChip')) : null, panel: vis(g('dipPanel')) ? R(g('dipPanel')) : null, pills: [], vw: innerWidth, vh: innerHeight };
  document.querySelectorAll('#resbar .pill, #resbar > *').forEach(e => { if (vis(e)) out.pills.push(R(e)); });
  return out; }"""
SITES = "(() => { const st = PE_WINDOW.state(); const rs = st.world.manifest.regions; return { sites: st.sites.map(s => ({ id: s.id, k: s.k, gx: s.gx, gy: s.gy, disc: PE_ENDLESS.discovered(s.gx, s.gy) })), regions: rs, home: PE_ROAM.site.k, civ: PE_ROAM.civ }; })()"


def hit(a, b, pad=0):
    return a[0] < b[2] - pad and b[0] < a[2] - pad and a[1] < b[3] - pad and b[1] < a[3] - pad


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

            def layout(label, panel_open=False):
                r = ev(RECTS); ok = True; why = []
                d = r["dip"]
                if d[2] - d[0] < 35.9 or d[3] - d[1] < 35.9: ok = False; why.append("button below 36 px %s" % [round(x) for x in d])
                if hit(d, r["home"]): ok = False; why.append("button over the house")
                if d[0] < 0 or d[2] > r["vw"] or d[1] < 0 or d[3] > r["vh"]: ok = False; why.append("button off screen")
                for q in r["pills"]:
                    if hit(d, q): ok = False; why.append("button over a resource pill")
                if (d[0] + d[2]) / 2 <= (r["home"][0] + r["home"][2]) / 2: ok = False; why.append("button not on the opposite side of the house")
                if panel_open:
                    pn = r["panel"]
                    if not pn: ok = False; why.append("panel not visible")
                    else:
                        if pn[2] - pn[0] > 281: ok = False; why.append("panel wider than 280")
                        if pn[0] < 0 or pn[2] > r["vw"] or pn[3] > r["vh"] or pn[1] < 0: ok = False; why.append("panel off screen %s" % [round(x) for x in pn])
                        for nm, b in (("minimap", r["mm"]), ("house", r["home"]), ("caption", r["cap"]), ("chip", r["chip"])):
                            if b and hit(pn, b): ok = False; why.append("panel over the " + nm)
                        for q in r["pills"]:
                            if hit(pn, q): ok = False; why.append("panel over a resource pill")
                check(ok, "%s, %s: button (>=36 px, opposite the house)%s clear of the minimap, house, caption, chip and pills %s" % (name, label, " and the open panel" if panel_open else "", why))
                return r
            enter()
            # ---- the button: one more small button on the rim, nothing new elsewhere ----
            ids = ev("[...document.querySelectorAll('#mmWrap button')].map(b => b.id)")
            check(sorted(ids) == sorted(["mmHome", "roamHomeSend", "mmRec", "mmDip"]), "%s: the minimap rim has only the house, send, recenter and the new diplomacy button %s" % (name, ids))
            tl = ev("""() => { const bad = []; document.querySelectorAll('#mmDip,#dipPanel').forEach(e => { const r = e.getBoundingClientRect(); if (r.width > 1 && r.left < 160 && r.top < 80) bad.push(e.id); }); return bad; }""")
            check(not tl, "%s: nothing of the diplomacy UI in the top-left %s" % (name, tl))
            layout("closed")
            if tag == "landscape" or tag == "desktop": p.screenshot(path=str(OUT / ("diplo_%s_button.png" % tag)))
            # ---- open / close ----
            check(not ev("PE_DIPLO.isOpen()"), "%s: the panel starts closed" % name)
            p.click("#mmDip"); p.wait_for_timeout(300)
            check(ev("PE_DIPLO.isOpen()") and ev("getComputedStyle(document.getElementById('dipPanel')).display") == "block", "%s: tapping the button opens the panel" % name)
            layout("panel open", True)
            p.click("#mmDip"); p.wait_for_timeout(200)
            check(not ev("PE_DIPLO.isOpen()") and ev("getComputedStyle(document.getElementById('dipPanel')).display") == "none", "%s: a second tap closes it" % name)
            p.click("#mmDip"); p.wait_for_timeout(200); p.mouse.click(w * 0.5, h * 0.62); p.wait_for_timeout(250)
            check(not ev("PE_DIPLO.isOpen()"), "%s: tapping outside closes it" % name)
            p.click("#mmDip"); p.wait_for_timeout(200); p.keyboard.press("Escape"); p.wait_for_timeout(200)
            check(not ev("PE_DIPLO.isOpen()"), "%s: Escape closes it" % name)
            # ---- the list: nothing but your own realm at the start ----
            d0 = ev(SITES); home = d0["home"]; reg = {r["id"]: r for r in d0["regions"]}
            others0 = sorted({s["k"] for s in d0["sites"] if s["disc"] and s["k"] > 0 and s["k"] != home})
            p.click("#mmDip"); p.wait_for_timeout(500)
            txt = ev("document.getElementById('dipPanel').innerText")
            if not others0:
                check("No other realms found yet. Explore to meet them." in txt, "%s: empty state when no other realm is discovered (%s)" % (name, txt.replace("\n", " | ")[:100]))
            check(reg[home]["name"] in txt and "Yours" in txt, "%s: your own realm shows as Yours, without a toggle (%s)" % (name, txt.replace("\n", " | ")[:100]))
            check(ev("document.querySelectorAll('#dipPanel [data-realm=\"%d\"] button').length" % home) == 0, "%s: no toggle on your own realm" % name)
            p.screenshot(path=str(OUT / ("diplo_%s_empty.png" % tag)))
            if vi == 0 or tag == "desktop":
                # ---- a realm appears once one of its settlements is discovered ----
                friendly = ev("PE_DIPLO.table[PE_ROAM.civ]")
                def nearest(pred):
                    c = [s for s in d0["sites"] if pred(s) and s["k"] != home and s["k"] > 0]
                    hs = ev("PE_ROAM.home"); return min(c, key=lambda s: (s["gx"] - hs["x"]) ** 2 + (s["gy"] - hs["y"]) ** 2) if c else None
                fr = nearest(lambda s: s["k"] in friendly and not s["disc"])
                rf = nearest(lambda s: s["k"] not in friendly and s["k"] != 16 and not s["disc"] and s["k"] != (fr or {}).get("k"))
                check(fr is not None and rf is not None, "%s: the world has a friendly and a refusing realm to meet (%s, %s)" % (name, fr and fr["id"], rf and rf["id"]))
                ev("PE_ENDLESS.discoverDisc(%d, %d, 4)" % (fr["gx"], fr["gy"])); p.wait_for_timeout(900)
                k = fr["k"]; d1 = ev(SITES); tot = [s for s in d1["sites"] if s["k"] == k]; nd = len([s for s in tot if s["disc"]])
                row = ev("(() => { const r = document.querySelector('#dipPanel [data-realm=\"%d\"]'); if (!r) return null; return { name: r.querySelector('.dipNm').textContent, count: r.querySelector('.dipCt').textContent, sw: getComputedStyle(r.querySelector('.dipSw')).backgroundColor, on: [...r.querySelectorAll('button.on')].map(b => b.dataset.s) }; })()" % k)
                col = reg[k]["color"]; rgb = "rgb(%d, %d, %d)" % (int(col[1:3], 16), int(col[3:5], 16), int(col[5:7], 16))
                check(row is not None and row["name"] == reg[k]["name"] and row["sw"] == rgb, "%s: the discovered realm appears with its name and colour (%s)" % (name, row))
                check(row is not None and row["count"] == ("1 town" if nd == 1 else "%d towns" % nd), "%s: and its discovered-town count (%d) (%s)" % (name, nd, row and row["count"]))
                check(row is not None and row["on"] == ["neutral"], "%s: the default stance is Neutral %s" % (name, row and row["on"]))
                check(ev("PE_DIPLO.realms().length") >= 2 and "No other realms found yet." not in ev("document.getElementById('dipPanel').innerText"), "%s: the empty note is gone once a realm is found" % name)
                p.screenshot(path=str(OUT / ("diplo_%s_panel.png" % tag)))
                layout("panel with realms", True)
                # ---- Enemy ----
                p.click("#dipPanel [data-realm=\"%d\"] button[data-s=enemy]" % k); p.wait_for_timeout(250)
                check(ev("PE_DIPLO.stance(%d)" % k) == "enemy" and ev("PE_DIPLO.atWar(%d)" % k) and not ev("PE_DIPLO.canTrade(%d)" % k), "%s: Enemy sets the stance, atWar true, no trade" % name)
                saved = json.loads(ev("localStorage.getItem('pe_roam_v1')") or "{}")
                check((saved.get("dip") or {}).get("st", {}).get(str(k)) == "enemy", "%s: the stance is saved in the roam sidecar %s" % (name, saved.get("dip")))
                p.keyboard.press("Escape")
                ev("window.__rings = []; (() => { const c = document.getElementById('mm').getContext('2d'), o = c.arc; c.arc = function () { if (this.strokeStyle === '#e0453a') window.__rings.push(1); return o.apply(this, arguments); }; })()")
                ev("PE_ENDLESS.lookAt(%d, %d)" % (fr["gx"], fr["gy"]))
                try: p.wait_for_function("window.__rings.length > 0", timeout=10000)   # poll: the minimap redraw is slow on a loaded machine
                except Exception: pass
                check(ev("window.__rings.length") > 0, "%s: an Enemy realm's settlement gets a red ring on the minimap (%d)" % (name, ev("window.__rings.length")))
                p.screenshot(path=str(OUT / ("diplo_%s_enemy_ring.png" % tag)))
                p.click("#mmDip"); p.click("#dipPanel [data-realm=\"%d\"] button[data-s=neutral]" % k); ev("window.__rings = []"); p.wait_for_timeout(900)
                check(not ev("PE_DIPLO.atWar(%d)" % k) and ev("window.__rings.length") == 0, "%s: back to Neutral: no war, no ring" % name)
                # the big map's ring (fake context)
                calls = ev("(() => { PE_DIPLO.set(%d, 'enemy'); const n = []; const c = { save() {}, restore() {}, beginPath() {}, stroke() {}, arc() { n.push(this.strokeStyle); } }; PE_DIPLO.mapRing(c, 5, 5, 4, { k: %d }); PE_DIPLO.set(%d, 'neutral'); PE_DIPLO.mapRing(c, 5, 5, 4, { k: %d }); return n; })()" % (k, k, k, k))
                check(calls == ["#e0453a"], "%s: the big map draws the red ring for an Enemy realm only %s" % (name, calls))
                # ---- Ally, accepted: shared sight + trade + mutual tick ----
                p.click("#dipPanel [data-realm=\"%d\"] button[data-s=ally]" % k); p.wait_for_timeout(900)
                d2 = ev(SITES); nd2 = len([s for s in d2["sites"] if s["k"] == k and s["disc"]])
                check(ev("PE_DIPLO.effective(%d)" % k) == "ally" and ev("PE_DIPLO.canTrade(%d)" % k) and not ev("PE_DIPLO.atWar(%d)" % k), "%s: Ally (the realm answers) allows trade, no war" % name)
                check(nd2 == len(tot) and nd2 > nd or nd == len(tot), "%s: Ally reveals ALL the realm's settlements (%d -> %d of %d)" % (name, nd, nd2, len(tot)))
                note = ev("document.querySelector('#dipPanel [data-realm=\"%d\"] .dipNote').textContent" % k)
                check("mutual" in note and "Trade allowed" in note, "%s: the mutual tick is shown (%s)" % (name, note))
                p.screenshot(path=str(OUT / ("diplo_%s_ally.png" % tag)))
                # ---- Ally, refused: the realm stays Neutral, nothing is revealed ----
                kr = rf["k"]; ev("PE_ENDLESS.discoverDisc(%d, %d, 4)" % (rf["gx"], rf["gy"])); p.wait_for_timeout(900)
                before = len([s for s in ev(SITES)["sites"] if s["k"] == kr and s["disc"]])
                p.click("#dipPanel [data-realm=\"%d\"] button[data-s=ally]" % kr); p.wait_for_timeout(500)
                after = len([s for s in ev(SITES)["sites"] if s["k"] == kr and s["disc"]])
                note = ev("document.querySelector('#dipPanel [data-realm=\"%d\"] .dipNote').textContent" % kr)
                check(ev("PE_DIPLO.stance(%d)" % kr) == "ally" and ev("PE_DIPLO.effective(%d)" % kr) == "neutral" and not ev("PE_DIPLO.canTrade(%d)" % kr), "%s: a realm outside your friends refuses: effective stance stays Neutral, no trade" % name)
                check("refuses" in note and "mutual" not in note and before == after, "%s: shows a muted 'refuses', reveals nothing (%s, %d == %d)" % (name, note, before, after))
                # a razed friendly realm stops answering
                ev("PE_DIPLO.noteRaze(%d)" % k)
                check(ev("PE_DIPLO.effective(%d)" % k) == "neutral" and not ev("PE_DIPLO.canTrade(%d)" % k), "%s: razing one of a realm's settlements makes it refuse" % name)
                ev("PE_DIPLO.restore({ st: PE_DIPLO.exportState().st, rz: {} })")
                p.screenshot(path=str(OUT / ("diplo_%s_panel2.png" % tag)))
                # ---- scrolls when long: many realms ----
                ev("PE_DIPLO.set(%d, 'enemy')" % kr)
                ev("PE_ENDLESS.lookAt(%d, %d)" % (rf["gx"], rf["gy"])); p.wait_for_timeout(700)
                p.keyboard.press("Escape"); p.wait_for_timeout(300)
                p.screenshot(path=str(OUT / ("diplo_%s_rings.png" % tag)))
                # ---- survives a reload; an old save (no dip) is all Neutral ----
                ev("PE_ROAM.save()"); stances = ev("PE_DIPLO.exportState().st")
                p.reload(); enter()
                check(ev("PE_ROAM.restored") is True and ev("PE_DIPLO.exportState().st") == stances and len(stances) >= 2, "%s: the stances survive a reload %s" % (name, stances))
                d3 = ev(SITES); nd3 = len([s for s in d3["sites"] if s["k"] == k and s["disc"]])
                check(nd3 == len(tot), "%s: the Ally's revealed settlements are still discovered after the reload (%d of %d)" % (name, nd3, len(tot)))
                ev("PE_DIPLO.exportState = () => undefined")      # the page saves again as it unloads: an old save has no dip at all
                p.reload(); enter()
                check(ev("PE_ROAM.restored") is True and ev("Object.keys(PE_DIPLO.exportState().st).length") == 0, "%s: an old save without stances is all Neutral" % name)
            layout("final")
            ctx.close()
        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
