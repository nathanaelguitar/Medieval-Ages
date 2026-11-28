#!/usr/bin/env python3
"""SAVE, item 17 (docs/UNFINISHED.md "Autosave and the Continue card"; ios/WebGame/save.js PE_SAVE.autosave / summary / load, civpicker.js savedWorld), headless WebKit against file://.

    python3 tests/test_save_continue.py [--browser webkit|chromium] [--out DIR]

a. No save, no card: with an empty store the title screen's Continue button (#mmCont) stays hidden, so the card cannot be a fixture.
b. A skirmish is played and autosaved (PE_SAVE.autosave); its summary names the civ, the foe, the age and the minutes.
c. On the next visit the card is SHOWN: visible (not just in the DOM), a non-empty label with the civ, the foe and 'against', and its box inside the viewport.
d. Pressing it restores the SAME world, not a new one: same civ and foe, same level, the world clock past zero, the saved gold, and the units that were there (compared against the numbers read from the save before the reload).
e. A corrupt main slot is survived: the previous good copy (:prev) loads instead, the card restores that world, and a store with only garbage shows no card and no page error.
f. The open world's own entry point: with a roam save on disk, PE_CIVPICK.openPicker resumes that world directly (PE_ROAM.begin with fresh:false) instead of showing the civ cards; with no save it builds the cards.
g. No page errors.
Screenshots in --out: save_continue_card.png, save_continue_restored.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import URL

INIT = "try{localStorage.setItem('pe_civ','eng');localStorage.setItem('pe_foe','fra');localStorage.setItem('pe_tutorial_done','1');}catch(_){};window.PE_SKIP_INTRO=true;"

SETUP = """(([civ, foe, lvl]) => {
  document.getElementById('startBtn').click();
  applyLevel(lvl);
  res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}; res[1] = {w: 5000, f: 5000, g: 5000, s: 5000};
  popCap[0] = popCap[1] = 200;
  paused = true;
  return { started: started, civ: TEAM_CIV[0], foe: TEAM_CIV[1], age: AGE[0], level: level, units: units.length };
})"""

CARD = """(() => { const mc = document.getElementById('mmCont'); if (!mc) return { none: true };
  const r = mc.getBoundingClientRect(), cs = getComputedStyle(mc), sp = mc.querySelector('span');
  return { hidden: !!mc.hidden, display: cs.display, vis: cs.visibility, w: Math.round(r.width), h: Math.round(r.height),
           shown: !mc.hidden && cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 20 && r.height > 10,
           inView: r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight + 1 && r.right <= innerWidth + 1,
           label: sp ? sp.textContent.trim() : '' }; })()"""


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
        ctx = br.new_context(viewport={"width": 1100, "height": 640}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        shot = lambda name: p.screenshot(path=str(out / name))

        def menu():
            p.goto(URL + "#menu"); p.wait_for_timeout(2200)

        # ================================================================== a. no save, no card
        menu()
        ev("['pe_save_v1','pe_save_v1:prev','pe_save_v1:sum','pe_roam_v1'].forEach(k => localStorage.removeItem(k)); 0")
        menu()
        card0 = ev(CARD)
        check(not card0.get("none") and card0["hidden"] and not card0["shown"], "an empty store shows no Continue card (%s)" % json.dumps(card0))

        # ================================================================== b. play a skirmish and autosave it
        g = ev(SETUP, ["eng", "fra", 2])
        check(g["started"] and g["civ"] == "eng" and g["foe"] == "fra" and g["units"] > 0, "a skirmish starts (eng against fra, %d units, level %s)" % (g["units"], g["level"]))
        ev("(() => { for (let i = 0; i < 600; i++) { time += 0.1; update(0.1); } res[0].g = 1234; res[0].w = 777; return 0; })()")
        asv = ev("(() => { const r = PE_SAVE.autosave(); const s = PE_SAVE.summary(); return { ok: r.ok, bytes: r.bytes, sum: s, g: res[0].g, w: res[0].w, time: +time.toFixed(1), units: units.filter(u => u.team === 0).length, level: level, civ: TEAM_CIV[0], foe: TEAM_CIV[1] }; })()")
        check(asv["ok"] and asv["bytes"] > 1000, "the skirmish autosaves (%s bytes)" % asv["bytes"])
        check(asv["sum"] and asv["sum"]["civ"] == "eng" and asv["sum"]["foe"] == "fra" and asv["sum"]["units"] == asv["units"] and asv["sum"]["mins"] >= 0,
              "its summary names the civ, the foe and the men (%s)" % json.dumps(asv["sum"]))
        # a second save keeps the first as :prev, which is what a corrupt slot falls back to
        ev("(() => { for (let i = 0; i < 60; i++) { time += 0.1; update(0.1); } PE_SAVE.autosave(); return 0; })()")
        check(ev("!!localStorage.getItem('pe_save_v1:prev') && !!localStorage.getItem('pe_save_v1:sum')"), "a second autosave keeps the last good copy (:prev) and the summary (:sum)")

        # ================================================================== c. the card comes back, and it is on the screen
        menu()
        card = ev(CARD)
        print("     card: %s" % json.dumps(card))
        check(card["shown"] and card["inView"], "the Continue card is shown and inside the viewport (%dx%d at %s)" % (card["w"], card["h"], card["inView"]))
        check(card["label"] != "" and "England" in card["label"] and "France" in card["label"] and "against" in card["label"],
              "the card names the match: %r" % card["label"])
        shot("save_continue_card.png")

        # ================================================================== d. pressing it restores that world
        p.click("#mmCont"); p.wait_for_timeout(2500)
        back = ev("({ started: started, civ: TEAM_CIV[0], foe: TEAM_CIV[1], level: level, time: +time.toFixed(1), g: res[0].g, w: res[0].w, units: units.filter(u => u.team === 0).length, paused: paused, ov: getComputedStyle(document.getElementById('startOv')).display, ovBox: document.getElementById('startOv').getBoundingClientRect().height })")
        print("     restored: %s" % json.dumps(back))
        check(back["started"] and back["ov"] == "none" and back["ovBox"] == 0 and not back["paused"],
              "pressing Continue leaves the title screen and starts the world (%s)" % json.dumps({k: back[k] for k in ("started", "ov", "ovBox", "paused")}))
        check(back["civ"] == asv["civ"] and back["foe"] == asv["foe"] and back["level"] == asv["level"],
              "it is the same match, not a new one (%s/%s level %s)" % (back["civ"], back["foe"], back["level"]))
        check(back["time"] > asv["time"] - 1 and back["time"] >= 30, "the world clock is the saved one (%.1f s, saved at %.1f s)" % (back["time"], asv["time"]))
        check(back["g"] == 1234 and back["w"] == 777, "the resources are the saved ones (gold %s, wood %s)" % (back["g"], back["w"]))
        check(abs(back["units"] - asv["units"]) <= 2, "the men are the saved ones (%d, saved %d)" % (back["units"], asv["units"]))
        shot("save_continue_restored.png")

        # ================================================================== e. a corrupt main slot falls back to :prev; nothing but garbage shows no card
        ev("localStorage.setItem('pe_save_v1', '{not a save at all'); 0")
        menu()
        card2 = ev(CARD)
        okprev = ev("(() => { const s = PE_SAVE.load(); return s ? { civ: s.meta && s.meta.civ && s.meta.civ[0], units: (s.units || []).length > 0 } : null; })()")
        check(okprev is not None and okprev["civ"] == "eng" and okprev["units"], "a corrupt main slot still loads: the last good copy is used (%s)" % json.dumps(okprev))
        check(card2["shown"], "and the card still offers that world (%s)" % card2["label"])
        ev("['pe_save_v1','pe_save_v1:prev','pe_save_v1:sum'].forEach(k => localStorage.setItem(k, 'garbage')); 0")
        menu()
        card3 = ev(CARD)
        check(card3["hidden"] and not card3["shown"], "a store of pure garbage shows no card (%s)" % json.dumps(card3))
        ev("['pe_save_v1','pe_save_v1:prev','pe_save_v1:sum'].forEach(k => localStorage.removeItem(k)); 0")
        menu()
        check(ev("!document.getElementById('mmCont').hidden") is False, "and taking the save away takes the card away")

        # ================================================================== f. the open world's own entry point
        roam = ev("""(() => {   /* a roam world on disk: the picker must resume it, not offer the civ cards */
            const begin = PE_ROAM.begin, seen = []; PE_ROAM.begin = function (o) { seen.push(o); };
            let r;
            try {
              localStorage.setItem('pe_roam_v1', JSON.stringify({ v: 1, mode: 'world', civ: 'spa', ox: 0, oy: 0 }));
              localStorage.setItem('pe_save_v1:roam', JSON.stringify({ v: 1, meta: { civ: ['spa', 'eng'], age: [2, 2], time: 600, level: 1, savedAt: Date.now() }, units: [], buildings: [] }));
              r = { saved: PE_CIVPICK.savedWorld() };
              PE_CIVPICK.open({});
              r.began = seen.slice();
              r.open = PE_CIVPICK.isOpen();
              PE_CIVPICK.close();
              localStorage.removeItem('pe_roam_v1'); localStorage.removeItem('pe_save_v1:roam');
              PE_ROAM.begin = begin;
            } catch (e) { PE_ROAM.begin = begin; r = { err: String(e) }; }
            return r; })()""")
        check(roam.get("saved") and roam["saved"]["civ"] == "spa" and roam["began"] and roam["began"][0].get("civ") == "spa" and roam["began"][0].get("fresh") is False and not roam["open"],
              "with a roam save, opening the picker resumes that world directly (%s)" % json.dumps(roam))
        noroam = ev("""(() => { const begin = PE_ROAM.begin, seen = []; PE_ROAM.begin = function (o) { seen.push(o); };
            let r; try { localStorage.removeItem('pe_roam_v1'); r = { saved: PE_CIVPICK.savedWorld() }; PE_CIVPICK.open({}); r.open = PE_CIVPICK.isOpen(); r.began = seen.length; PE_CIVPICK.close(); PE_ROAM.begin = begin; } catch (e) { PE_ROAM.begin = begin; r = { err: String(e) }; }
            return r; })()""")
        check(noroam.get("saved") is None and noroam.get("open") and noroam.get("began") == 0,
              "with no roam save the picker offers the civ cards instead (%s)" % json.dumps(noroam))
        check(not errors, "no page errors (%s)" % errors[:3])
        br.close()
    print("\n%s: %d failed" % ("FAIL" if fails else "PASS", len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
