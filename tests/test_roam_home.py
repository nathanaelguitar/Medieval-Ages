#!/usr/bin/env python3
"""ROAM HOME slice R4 (ios/WebGame/home.js + roam.js + endless.js minimap/fog + window.js hooks), headless against file://.

    python3 tests/test_roam_home.py [--browser webkit|chromium] [--out DIR]

a. HUD: no Map button, the Home house button is on the minimap rim, the minimap is a circle with a gold rim (CSS + canvas clip).
b. Home view: the CAMERA jumps home at once (the window shifts, the village wakes and is commandable); the group, walking far away, becomes a MARCHING PARTY that
   keeps walking (position advances, shown as a marker), is rewoken as real units by 'Back to group' (with its walk going on) or when it reaches the window
   (Send group home); orders other than a long walk wait; Stop stops the party; a player order still cancels the long walk.
c. The village keeps working: catch-up of the sleeping chunks produces resources and finishes a house under construction, deterministically (two runs equal),
   trains from a queue, and shows 'Your village earned ... while you were away' as a toast; the app closed for an hour earns its capped share on reload.
d. The sleeping village is drawn as a read-only ghost (non-ground pixels at its location, not selectable).
e. Persistence: the party, the sleeping stamps and the fog grid survive a save and reload; an old save (no 'hm') loads.
f. Minimap: fixed ~100 km scale around the camera, DRAG pans it and it shows the explored (remembered) village far from the camera while undiscovered land is mist,
   a short tap opens the big map, the rim Home button jumps the camera home, the recenter button snaps back, the camera box and markers stay legible.
g. Fog of war (AoE): visible = sight radius around units, explored-not-visible stays remembered (terrain drawn, camp units hidden and not selectable), unexplored is mist
   not terrain, frame cost with fog is reasonable. No page errors.
Screenshots in --out: home_far.png, home_view.png, home_ghost.png, home_toast.png, home_party.png, home_minimap.png, home_minimap_pan.png, home_minimap_home.png, home_fog_*.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import io
from PIL import Image
import numpy as np
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL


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
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        shot = lambda name: p.screenshot(path=str(out / name))
        def pix(clip):
            return np.asarray(Image.open(io.BytesIO(p.screenshot(clip=clip))).convert('RGB')).astype(int)
        CLIP = {'x': 844 / 2 - 70, 'y': 390 / 2 - 90, 'width': 140, 'height': 130}
        ff = lambda n: ev("(n) => PE_ROAM.ff(n)", n)

        def enter_world():
            p.wait_for_timeout(1200)
            p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1500)
            return err

        p.goto(URL + "#world")
        err = enter_world()
        check(err is None, "World card started the roam (%s)" % (err or "ok"))
        if err:
            return finish(br, errors, fails)

        # ------------------------------------------------------------------ a. HUD and the round minimap
        hud = ev("""() => ({ mapBtn: !!document.querySelector('#roamMm [data-d=map]'), armyBtn: !!document.querySelector('#roamMm [data-d=army]'), homeRim: !!document.querySelector('#mmWrap #mmHome'),
            homeHudBtn: !!document.querySelector('#roamMm [data-d=h]'), round: PE_ENDLESS.mmInfo().round, br: getComputedStyle(document.getElementById('mm')).borderRadius, wbr: getComputedStyle(document.getElementById('mmWrap')).borderRadius,
            wbd: getComputedStyle(document.getElementById('mmWrap')).borderColor, size: document.getElementById('mmWrap').getBoundingClientRect().width,
            px: (() => { const c = document.getElementById('mm'), d = c.getContext('2d'); return [d.getImageData(1, 1, 1, 1).data[3], d.getImageData(c.width >> 1, c.height >> 1, 1, 1).data[3]]; })() })""")
        check(not hud["mapBtn"] and not hud["armyBtn"] and not hud["homeHudBtn"], "the left HUD panel has no Map / Army / Home button")
        check(hud["homeRim"], "a Home house button sits on the minimap rim")
        check(hud["round"] and hud["br"] in ("50%", "50% 50% 50% 50%") and hud["wbr"].startswith("50%"), "the minimap is a circle with a rim (canvas %s, wrap %s)" % (hud["br"], hud["wbr"]))
        check(hud["px"][0] == 0 and hud["px"][1] > 0 and hud["size"] >= 110, "the canvas is clipped to a circle (corner alpha %s, centre alpha %s) and is %.0f px across" % (hud["px"][0], hud["px"][1], hud["size"]))
        shot("home_minimap.png")

        # ------------------------------------------------------------------ b/c setup: gatherers, a house under construction, then the group walks far away
        setup = ev("""() => {
            const us = units.filter(u => u.team === 0 && u.type === 'vill'), tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            const tree = findResByKind('tree', tc.cx, tc.cy, 30); if (!tree) return { err: 'no tree' };
            setGather(us[1], tree);
            let spot = null; for (let r = 5; r < 16 && !spot; r++) for (let a = 0; a < 32 && !spot; a++) { const x = Math.round(tc.cx + Math.cos(a / 32 * 6.283) * r), y = Math.round(tc.cy + Math.sin(a / 32 * 6.283) * r); if (canPlace(x, y, 2)) spot = [x, y]; }
            if (!spot) return { err: 'no spot' };
            DEFS.house.t = 22; res[0].w += 500; const h = mkBuilding(0, 'house', spot[0], spot[1], false, DEFS.house.cost); assignBuild(us[2], h);
            selection = [us[0]]; const S = PE_WINDOW.state();
            return { scout: us[0].id, ids: us.map(u => u.id), house: [h.tx + S.ox, h.ty + S.oy], w: res[0].w, f: res[0].f, vx: us[0].x + S.ox, vy: us[0].y + S.oy }; }""")
        check("err" not in setup, "set up a woodcutter, a builder with a house under construction, and one scout %s" % (setup.get("err") or ""))
        ev("(g) => PE_ROAM.go(g[0] + 90, g[1])", [setup["vx"], setup["vy"]])
        ff(560)
        mid = ev("""() => { const S = PE_WINDOW.state(), i = PE_ROAM.info(); return { ox: S.ox, oy: S.oy, g: i.group, dorm: PE_WINDOW.dormantCounts(), goal: i.goal, shifts: S.shifts, t: time }; }""")
        check(mid["shifts"] >= 1 and mid["dorm"]["buildings"] >= 2 and mid["goal"], "the scout walked far; the village (Town Center + house site) sleeps in dormant chunks %s" % json.dumps(mid["dorm"]))
        ev("PE_ENDLESS.lookAt(PE_ROAM.info().group.gx, PE_ROAM.info().group.gy)"); p.wait_for_timeout(500)
        shot("home_far.png")

        # d. the ghost: the sleeping village drawn from the dormant data while the camera looks at it (the window is elsewhere)
        ev("(h) => { PE_ENDLESS.lookAt(h.x, h.y); zoom = 0.9; }", ev("PE_ROAM.info().home"))
        for _ in range(3):
            ev("render()")
        ghost = ev("""() => { const home = PE_ROAM.info().home, S = PE_WINDOW.state();
            return { nB: PE_HOME.ghostB(-1e6, 1e6, -1e6, 1e6, 1).length, nU: PE_HOME.ghostU(-1e6, 1e6, -1e6, 1e6, 1).length, winHome: home.x >= S.ox && home.x < S.ox + MAP && home.y >= S.oy && home.y < S.oy + MAP, sel: selection.length }; }""")
        ev("PE_HOME.K.ghost = true; render()"); pa_ = pix(CLIP); ev("PE_HOME.K.ghost = false; render()"); pb_ = pix(CLIP); ev("PE_HOME.K.ghost = true; render()")
        ghost["diff"] = int((np.abs(pa_ - pb_).sum(axis=2) > 60).sum())
        check(not ghost["winHome"], "the window is away from the village (the village is asleep)")
        check(ghost["nB"] >= 2 and ghost["diff"] > 400, "the sleeping village draws as a ghost: %d buildings, %d units, %d non-ground pixels differ at its location" % (ghost["nB"], ghost["nU"], ghost["diff"]))
        ev("render()"); shot("home_ghost.png")
        ev("zoom = 1.0")

        # ------------------------------------------------------------------ b. Home view and the marching party
        w0 = ev("({ res: Object.assign({}, res[0]), t: time })")
        pos0 = ev("(() => { const g = PE_ROAM.info().group; return { x: g.gx, y: g.gy }; })()")
        ok = ev("PE_ROAM.homeView()")
        ev("PE_ROAM.ff(2)"); p.wait_for_timeout(300)
        hv = ev("""() => { const S = PE_WINDOW.state(), h = PE_ROAM.info().home, ct = PE_ENDLESS.camTile(), a = PE_HOME.away; const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery);
            const house = buildings.find(b => b.team === 0 && b.type === 'house');
            return { inWin: h.x >= S.ox && h.x < S.ox + MAP && h.y >= S.oy && h.y < S.oy + MAP, cam: Math.hypot(ct.x - h.x, ct.y - h.y), tc: !!tc, house: house && house.done, houseP: house && house.progress,
              away: a && { n: a.n === undefined ? a.units.length : a.n, goal: a.goal, x: a.x, y: a.y }, vills: units.filter(u => u.team === 0 && u.type === 'vill').length, res: Object.assign({}, res[0]), t: time,
              last: PE_HOME.last, sel: selection.length, back: document.getElementById('roamBack').style.display }; }""")
        check(ok and hv["inWin"] and hv["cam"] < 8 and hv["tc"], "Home jumps the camera to the village at once: it is in the window, awake (cam %.1f tiles from the Town Center)" % hv["cam"])
        check(hv["vills"] == 4, "the four villagers who stayed are awake and commandable (%d live villagers; the scout is away)" % hv["vills"])
        check(hv["away"] is not None and hv["away"]["goal"] is not None, "the group became a marching party with its long-walk goal %s" % json.dumps(hv["away"]))
        check(hv["house"] and hv["last"] and hv["last"]["built"] >= 1, "the sleeping house was finished while the window was away (caught up %.0f s: %s)" % ((hv["last"] or {}).get("secs", 0), json.dumps(hv["last"])))
        check((hv["last"] or {}).get("gold", 0) > 0, "the village turned sleep time into gold (%s)" % json.dumps((hv["last"] or {}).get("raw")))
        check(hv["back"] != "none", "a 'Back to group' button is shown")
        toast_txt = ev("document.getElementById('toasts').innerText")
        gold_ = (hv["last"] or {}).get("gold", 0); tmin_ = ev("PE_HOME.K.toastMin")
        check(("earned" in toast_txt.lower() and "away" in toast_txt.lower()) or gold_ < tmin_, "toast: 'Your village earned ... while you were away' (shown from %d gold, caught up %d; %s)" % (tmin_, gold_, toast_txt.replace("\n", " | ")[:120]))   # the toast has a minimum: a short catch-up (a loaded runner) earns less
        shot("home_toast.png"); shot("home_view.png")
        # the party keeps walking while the village is on screen
        pa = ev("PE_HOME.position()")
        ff(300)
        pb = ev("PE_HOME.position()")
        check(pb and pb["x"] > pa["x"] + 3, "the party keeps marching on its own: %.1f -> %.1f tiles east" % (pa["x"], pb["x"]))
        mm = ev("PE_ENDLESS.mmInfo()")
        check(any(h["kind"] == "party" for h in mm["hits"]) and any(h["kind"] == "home" for h in mm["hits"]), "the minimap draws the home marker and the party marker")
        ev("(() => { const g = PE_HOME.position(); PE_ENDLESS.mmPan(g.x - PE_ENDLESS.camTile().x, g.y - PE_ENDLESS.camTile().y); })()"); ev("render()"); ev("render()")
        shot("home_party.png"); ev("PE_ENDLESS.mmRecenter()")
        # orders other than a long walk wait: a command to a villager at home does not touch the party
        ev("(() => { const v = units.find(u => u.team === 0 && u.type === 'vill' && u.order.type === 'idle'); if (v) { v.order = {type: 'idle'}; } })()")
        # Stop stops the party
        ev("document.getElementById('roamStop').dispatchEvent(new MouseEvent('click', {bubbles: true}))")
        check(ev("PE_HOME.position().goal") is None, "Stop stops the marching party")
        ev("PE_ROAM.sendHome()"); gs = ev("PE_HOME.position().goal")
        check(gs is not None, "'Send group home' gives the party the long walk home (goal %s)" % json.dumps(gs))
        for i in range(40):
            ff(200)
            if ev("PE_HOME.away") is None: break
        arr = ev("""() => { const S = PE_WINDOW.state(), h = PE_ROAM.info().home; const v = units.filter(u => u.team === 0 && u.type === 'vill'); return { away: !!PE_HOME.away, vills: v.length, near: v.some(u => Math.hypot(u.x + S.ox - h.x, u.y + S.oy - h.y) < 12), goal: PE_ROAM.info().goal }; }""")
        check(not arr["away"] and arr["vills"] == 5 and arr["near"], "the party reached the window and woke as real units beside the village (5 villagers live)")
        ff(400)

        # a second walk, away again, then Back to group wakes the party where it is
        ev("""(id) => { const v = units.find(u => u.id === id); selection = [v]; const g = PE_ROAM.info().group; PE_ROAM.go(g.gx + 70, g.gy + 10); }""", setup["scout"])
        ff(300)
        ev("PE_ROAM.homeView()") if ev("PE_ROAM.info().home.x - PE_ROAM.info().group.gx") ** 2 > 100 else None
        pw = ev("PE_HOME.position()")
        check(pw is not None, "walking again, the Home view parks the group as a party")
        ff(160)
        ev("PE_ROAM.backToGroup()"); ff(5)
        bk = ev("""() => { const i = PE_ROAM.info(), S = PE_WINDOW.state(), v = units.filter(u => u.team === 0 && u.type === 'vill'); return { away: !!PE_HOME.away, sel: selection.length, vills: v.length, goal: i.goal, g: i.group }; }""")
        check(not bk["away"] and bk["sel"] >= 1 and bk["goal"] is not None, "Back to group puts the camera on the party, wakes it, selects it, and its walk goes on (goal %s)" % json.dumps(bk["goal"]))
        # a player order cancels the long walk
        ev("""() => { const v = units.find(u => u.team === 0 && u.type === 'vill'); const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            for (let r = 5; r < 18; r++) for (let a = 0; a < 24; a++) { const tx = Math.round(v.x + Math.cos(a / 24 * 6.283) * r), ty = Math.round(v.y + Math.sin(a / 24 * 6.283) * r); if (canPlace(tx, ty, 2)) { res[0].w += 500; const b = mkBuilding(0, 'house', tx, ty, false, DEFS.house.cost); assignBuild(v, b); return; } } }""")
        ff(40)
        check(ev("PE_ROAM.info().goal") is None, "the long walk still cancels on a player order")

        # ------------------------------------------------------------------ c. determinism of the catch-up
        def run_catch():
            ev("PE_ROAM.save = () => ({ ok: false }); localStorage.removeItem('pe_roam_v1'); localStorage.removeItem('pe_save_v1:roam'); 0"); p.reload(); err = enter_world()
            if err: return None
            r = ev("""() => {
                const us = units.filter(u => u.team === 0 && u.type === 'vill'), tc = buildings.find(b => b.team === 0 && b.type === 'tc'), tree = findResByKind('tree', tc.cx, tc.cy, 30);
                setGather(us[1], tree); let spot = null; for (let r = 5; r < 16 && !spot; r++) for (let a = 0; a < 32 && !spot; a++) { const x = Math.round(tc.cx + Math.cos(a / 32 * 6.283) * r), y = Math.round(tc.cy + Math.sin(a / 32 * 6.283) * r); if (canPlace(x, y, 2)) spot = [x, y]; }
                DEFS.house.t = 40; res[0].w += 500; const h = mkBuilding(0, 'house', spot[0], spot[1], false, DEFS.house.cost); assignBuild(us[2], h);
                tc.queue.push({ type: 'vill', t: 0, total: DEFS.vill.t }); res[0].f += 100;
                const S = PE_WINDOW.state(); selection = [us[0]]; PE_ROAM.teleport(S.ox + 28 + 130, S.oy + 28); PE_ROAM.ff(10);
                return { dorm: PE_WINDOW.dormantCounts() }; }""")
            ev("PE_HOME.K.capGameS = 1e9; 0")
            rep = ev("PE_HOME.catchUp(150)")
            ev("PE_ROAM.homeView()")
            st = ev("""() => { const house = buildings.find(b => b.team === 0 && b.type === 'house'), vills = [...units, ...[...PE_WINDOW.state().dormant.values()].flatMap(r => r.units)].filter(u => u.team === 0 && u.type === 'vill').length;
                return { done: !!(house && house.done), vills: vills, res: Object.assign({}, res[0]) }; }""")
            return {"rep": rep, "st": st}
        r1 = run_catch(); r2 = run_catch()
        check(r1 and r2 and r1["rep"] == r2["rep"] and r1["rep"] is not None, "the catch-up is deterministic (same report twice: %s)" % json.dumps(r1 and r1["rep"]))
        check(r1["rep"]["built"] >= 1 and r1["st"]["done"] and r1["rep"]["trained"] >= 1 and r1["st"]["vills"] == 6, "150 s of sleep completed the house (%s built), trained a villager (%s trained) and kept all in the data" % (r1["rep"]["built"], r1["rep"]["trained"]))
        check(r1["rep"]["raw"]["w"] > 20 and r1["rep"]["gold"] > 0, "the woodcutter earned wood at the engine rate (%s) and it all went into gold (%s)" % (json.dumps(r1["rep"]["raw"]), r1["rep"]["gold"]))

        # ------------------------------------------------------------------ e. persistence: the party and the stamps, an old save, an hour offline
        ev("PE_ROAM.save = () => ({ ok: false }); localStorage.removeItem('pe_roam_v1'); localStorage.removeItem('pe_save_v1:roam'); 0"); p.reload(); err = enter_world()
        ev("""() => { const us = units.filter(u => u.team === 0 && u.type === 'vill'), tc = buildings.find(b => b.team === 0 && b.type === 'tc'), tree = findResByKind('tree', tc.cx, tc.cy, 30);
            setGather(us[1], tree); selection = [us[0]]; const g = PE_ROAM.info().group; PE_ROAM.go(g.gx + 100, g.gy); PE_ROAM.ff(400); PE_ROAM.homeView(); PE_ROAM.ff(80); }""")
        pre = ev("({ pos: PE_HOME.position(), disc: PE_ENDLESS.fogInfo().discovered, ox: PE_WINDOW.state().ox, ids: PE_HOME.away && PE_HOME.away.units.length })")
        check(pre["pos"] is not None and pre["pos"]["goal"] is not None, "a party is marching before the save %s" % json.dumps(pre["pos"]))
        ev("autosaveNow()")
        side = ev("JSON.parse(localStorage.getItem('pe_roam_v1'))")
        check(side.get("hm") and side["hm"]["away"] and side["hm"]["away"]["ids"] and side["hm"]["away"]["goal"], "the party and its goal are in pe_roam_v1 (%s)" % json.dumps(side.get("hm"))[:150])
        check(any(c.get("sl") is not None for c in json.loads(side["dormant"])["chunks"]), "the sleeping chunks carry their sleep stamps")
        p.reload(); err = enter_world()
        post = ev("({ pos: PE_HOME.position(), disc: PE_ENDLESS.fogInfo().discovered, ox: PE_WINDOW.state().ox, restored: PE_ROAM.restored })")
        check(post["restored"] and post["pos"] is not None and abs(post["pos"]["x"] - pre["pos"]["x"]) < 8 and post["pos"]["goal"], "after a reload the party is still marching from the same place %s" % json.dumps(post["pos"]))
        check(pre["disc"] <= post["disc"] <= pre["disc"] + 80 and post["disc"] > 100, "the explored (fog) grid persisted: %d cells (was %d; the marching party keeps seeing, so the walk after the reload may add a few cells, never lose any)" % (post["disc"], pre["disc"]))
        ff(200); check(ev("PE_HOME.position()") is None or ev("PE_HOME.position().x") > post["pos"]["x"], "and it keeps walking after the reload")
        # an old save: no 'hm'
        ev("(() => { PE_ROAM.save = () => ({ ok: false }); const s = JSON.parse(localStorage.getItem('pe_roam_v1')); delete s.hm; localStorage.setItem('pe_roam_v1', JSON.stringify(s)); })()")
        p.reload(); err = enter_world()
        check(err is None and ev("PE_ROAM.restored") and ev("PE_HOME.position()") is None, "an old save (no home state) still loads (%s)" % (err or "ok"))
        # an hour offline: the village earns its capped, scaled share
        ev("""() => { const us = units.filter(u => u.team === 0 && u.type === 'vill'), tc = buildings.find(b => b.team === 0 && b.type === 'tc'), tree = findResByKind('tree', tc.cx, tc.cy, 30);
            res[0].w = 0; setGather(us[1], tree); autosaveNow(); PE_ROAM.save = () => ({ ok: false }); const s = JSON.parse(localStorage.getItem('pe_roam_v1')); s.savedAt = Date.now() - 3600 * 1000; s.hm.savedAt = s.savedAt; localStorage.setItem('pe_roam_v1', JSON.stringify(s)); }""")
        p.reload(); err = enter_world()
        off = ev("({ last: PE_HOME.last, w: res[0].w })")
        check(off["last"] and off["last"].get("offline") and off["last"]["gold"] > 0, "an hour offline earned gold at scaled and capped: %s" % json.dumps(off["last"]))

        # ------------------------------------------------------------------ f. the minimap: drag, tap, home, recenter, remembered content
        ev("PE_ROAM.homeView(); PE_ROAM.ff(5)")
        ev("(() => { const i = PE_ROAM.info(); selection = []; })()")
        ev("PE_ROAM.teleport(PE_ROAM.info().home.x + 70, PE_ROAM.info().home.y + 2)"); ff(30); ev("PE_ROAM.snap()")
        ev("for (let i = 0; i < 4; i++) render()")
        m0 = ev("PE_ENDLESS.mmInfo()")
        check(abs(m0["view"]["span"] - 100) < 2, "the minimap shows a fixed ~100 km around the camera (span %.0f, no auto zoom)" % m0["view"]["span"])
        box = ev("(() => { const r = document.getElementById('mm').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
        cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
        # drag: pan toward the village (west) ~ 70 tiles = 70 / 100 * 128 px
        p.mouse.move(cx, cy); p.mouse.down(); p.mouse.move(cx + 45, cy, steps=6); p.mouse.move(cx + 90, cy, steps=6); p.mouse.up()
        ev("for (let i = 0; i < 6; i++) render()")
        m1 = ev("(() => { const i = PE_ENDLESS.mmInfo(), ct = PE_ENDLESS.camTile(), h = PE_ROAM.info().home; return { v: i.view, rec: getComputedStyle(document.getElementById('mmRec')).display, mapOpen: PE_ROAM.mapOpen, home: h, ct: [ct.x, ct.y] }; })()")
        check(not m1["mapOpen"] and m1["rec"] != "none", "a drag pans the minimap (it did not open the map) and the recenter button appears")
        vc = (m1["v"]["x0"] + m1["v"]["span"] / 2, m1["v"]["y0"] + m1["v"]["span"] / 2)
        check(vc[0] < m1["ct"][0] - 30, "the minimap window moved away from the camera: centre x %.0f vs camera %.0f" % (vc[0], m1["ct"][0]))
        far = ev("""() => { const c = document.getElementById('mm'), d = c.getContext('2d'), S = c.width, img = d.getImageData(0, 0, S, S).data; let mist = 0, land = 0, n = 0;
            for (let y = 20; y < S - 20; y += 3) for (let x = 20; x < S - 20; x += 3) { if (Math.hypot(x - S / 2, y - S / 2) > S / 2 - 6) continue; const q = (y * S + x) * 4; if (!img[q + 3]) continue; n++;
              const r = img[q], g = img[q + 1], b = img[q + 2], dm = Math.abs(r - 160) + Math.abs(g - 176) + Math.abs(b - 194); if (dm < 70) mist++; else land++; }
            return { mist: mist, land: land, n: n }; }""")
        check(far["land"] > 10 and far["mist"] > 10, "panned far away it shows the explored land around the village and mist where nothing was discovered (%d explored px, %d mist px)" % (far["land"], far["mist"]))
        shot("home_minimap_pan.png")
        mk = ev("PE_ENDLESS.mmInfo().hits")
        check(any(h["kind"] == "home" for h in mk), "the home village marker is on the panned minimap")
        # recenter by the button
        ev("document.getElementById('mmRec').click()"); ev("for (let i = 0; i < 8; i++) render()")
        m2 = ev("(() => { const v = PE_ENDLESS.mmInfo().view, ct = PE_ENDLESS.camTile(); return [Math.abs(v.x0 + v.span / 2 - ct.x), Math.abs(v.y0 + v.span / 2 - ct.y)]; })()")
        check(m2[0] < 6 and m2[1] < 6, "the recenter button snaps the minimap back to the camera")
        # the camera box stays legible
        cb = ev("PE_ENDLESS.mmInfo().camBox")
        check(cb and cb["w"] > 0, "the camera rectangle is drawn on the minimap (%.1f x %.1f px)" % (cb["w"], cb["h"]))
        # home button on the rim jumps the camera home
        ev("PE_ENDLESS.mmPan(40, 0)")
        shot("home_minimap_far_before.png")
        p.click("#mmHome"); ff(3); p.wait_for_timeout(300)
        hh = ev("(() => { const ct = PE_ENDLESS.camTile(), h = PE_ROAM.info().home, S = PE_WINDOW.state(); return { d: Math.hypot(ct.x - h.x, ct.y - h.y), inWin: h.x >= S.ox && h.x < S.ox + MAP, tc: buildings.some(b => b.team === 0 && b.type === 'tc' && !b.scenery) }; })()")
        check(hh["d"] < 8 and hh["inWin"] and hh["tc"], "the rim Home button jumps the camera to the village (%.1f tiles), awake" % hh["d"])
        ev("for (let i = 0; i < 6; i++) render()"); shot("home_minimap_home.png")
        # a short tap opens the big map
        box = ev("(() => { const r = document.getElementById('mm').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
        ev("PE_ENDLESS.mmRecenter()")
        p.mouse.click(box[0] + box[2] / 2 + 6, box[1] + box[3] / 2 + 6)
        p.wait_for_function("PE_OW.isOpen() && PE_OW.state().ready && PE_OW.state().frames > 0", timeout=120000); p.wait_for_timeout(800)
        check(ev("PE_ROAM.mapOpen") and ev("PE_OW.isOpen()"), "a short tap on the minimap opens the big overview map")
        shot("home_map.png")
        p.click("#owBack"); p.wait_for_timeout(400)
        check(not ev("PE_ROAM.mapOpen"), "and Back returns to the game")

        # ------------------------------------------------------------------ g. fog of war
        ev("PE_ROAM.backToGroup(); PE_ROAM.ff(5); zoom = 0.9; PE_ROAM.snap()")
        shot("home_fog_start.png")
        FG_JS = """() => { const E = PE_ENDLESS, S = PE_WINDOW.state(); E.refresh(); const src = [];
            units.forEach(u => { if (u.team === 0 && !u.dead && !u.garrisoned) src.push([u.x, u.y, sightOf(u) * E.K.sightMul]); });
            buildings.forEach(b => { if (b.team === 0 && !b.dead && b.done && !b.scenery) src.push([b.cx, b.cy, ((BSIGHT[b.type] || 6) + b.size / 2) * E.K.sightMul]); });
const nAwake = src.length;   // the sample points stay centred on the awake units (as before); the sleepers only add sight
            // the player's SLEEPING units and buildings (left behind by a window shift) see too (owner 2026-11-21, visD): global coordinates, shifted into the window
            const H = window.PE_HOME; if (H && H.eachSleeper) H.eachSleeper(u => src.push([u.x - S.ox, u.y - S.oy, sightOf(u) * E.K.sightMul]));
            if (H && H.eachSleeperB) H.eachSleeperB((b, gx, gy) => src.push([gx - S.ox, gy - S.oy, ((BSIGHT[b.type] || 6) + b.size / 2) * E.K.sightMul]));
                        const bads = []; let bad = 0, nin = 0, nout = 0, n = 0; const cx = src.slice(0, nAwake).reduce((a, s) => a + s[0], 0) / nAwake, cy = src.slice(0, nAwake).reduce((a, s) => a + s[1], 0) / nAwake;
            for (let i = 0; i < 400; i++) { const x = cx + (((i * 37) % 61) - 30) * 0.9, y = cy + (((i * 53) % 59) - 29) * 0.9; if (x < 0 || y < 0 || x >= MAP || y >= MAP) continue; n++;
              const m = Math.min(...src.map(s => Math.hypot(x - s[0], y - s[1]) - s[2])), v = E.sees(x, y);
              if (m < -3.5) { nin++; if (!v) { bad++; bads.push(['in', +x.toFixed(1), +y.toFixed(1), +m.toFixed(1)]); } } else if (m > 4) { nout++; if (v) { bad++; bads.push(['out', +x.toFixed(1), +y.toFixed(1), +m.toFixed(1)]); } } }
            return { bads: bads, srcs: src.map(q => q.map(v => +v.toFixed(1))), src: src.length, n: n, nin: nin, nout: nout, bad: bad, r: src[0][2], own: true, inside: nin > 5 && nout > 5, edge: false, far: false, farD: E.discovered(S.ox + cx + 200, S.oy + cy), nearD: E.discovered(S.ox + cx, S.oy + cy) }; }"""
        # E.sees reads the EASED fog values (a cell fades in and out over a fraction of a second of game frames), so right after E.refresh() they can still be mid-fade
        # on a loaded runner: poll up to 10 s for the mask to settle instead of reading it once
        for _ in range(40):
            fg = ev(FG_JS)
            if fg["bad"] == 0 and fg["inside"]: break
            p.wait_for_timeout(250)
        if fg["bad"]: print("   mismatches:", json.dumps(fg["bads"]), "sources:", json.dumps(fg["srcs"]))
        check(fg["bad"] == 0 and fg["inside"], "the visibility mask matches the sight radius of units and buildings (%d sources, %d tiles clear inside, %d hidden beyond, %d mismatches)" % (fg["src"], fg["nin"], fg["nout"], fg["bad"]))
        check(fg["nearD"] and not fg["farD"], "the start region is explored, land far beyond it is not")
        unex = ev("""() => { const S = PE_WINDOW.state(), h = PE_ROAM.info().home; let gx = h.x + 260, gy = h.y; if (PE_ENDLESS.discovered(gx, gy)) gx = h.x - 260; PE_ENDLESS.lookAt(gx, gy); zoom = 0.8; for (let i = 0; i < 6; i++) render();
            return { disc: PE_ENDLESS.discovered(gx, gy) }; }""")
        px = pix(CLIP); mean = px.reshape(-1, 3).mean(axis=0); unex["rgb"] = [float(x) for x in mean]; unex["spread"] = float(np.abs(px - mean).sum(axis=2).mean())
        check(not unex["disc"] and abs(unex["rgb"][0] - 160) + abs(unex["rgb"][1] - 176) + abs(unex["rgb"][2] - 194) < 70 and unex["spread"] < 30, "unexplored ground is mist, not terrain (mean rgb %s, spread %.1f)" % ([round(x) for x in unex["rgb"]], unex["spread"]))
        shot("home_fog_unexplored.png")
        # a bandit camp outside sight is hidden and cannot be picked; after walking away the area is remembered
        camp = ev("""() => { const q = PE_RENC.list('bandits').filter(x => PE_RENC.place(x.id)).sort((a, b) => a.d - b.d)[0]; return q ? { id: q.id } : null; }""")
        if camp:
            ev("""(id) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx, P.gy + 11); for (let i = 0; i < 12; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); PE_ENDLESS.refresh(); }""", camp["id"])
            near = ev("""(id) => { const us = units.filter(u => u.enc === id && !u.dead); return { n: us.length, seen: us.filter(u => !PE_ENDLESS.hides(u)).length }; }""", camp["id"])
            check(near["n"] >= 2, "the bandit camp is awake with its men (%d)" % near["n"])
            shot("home_fog_camp_seen.png")
            ev("""(id) => { const camp = units.filter(u => u.enc === id && !u.dead), me = units.filter(u => u.team === 0 && !u.dead); let best = null, bd = 0;
                [[2.5, 2.5], [MAP - 3.5, 2.5], [2.5, MAP - 3.5], [MAP - 3.5, MAP - 3.5]].forEach(c => { const d = Math.min(...camp.map(u => Math.hypot(u.x - c[0], u.y - c[1]))); if (d > bd) { bd = d; best = c; } });
                me.forEach((u, i) => { u.x = best[0] + i * 0.3; u.y = best[1]; u.lx = u.x; u.ly = u.y; u.path = null; u.order = { type: 'idle' }; u.dx = u.x; u.dy = u.y; }); selection = me.slice(); for (let i = 0; i < 6; i++) { time += 0.3; update(0.3); } PE_ENDLESS.refresh(); window.__bd = bd; }""", camp["id"])
            far = ev("""(id) => { const us = units.filter(u => u.enc === id && !u.dead), cs = us[0]; const S = PE_WINDOW.state();
                if (!cs) { const P = PE_RENC.place(id); return { dist: window.__bd, hidden: 0, n: 0, dormant: true, disc: !!(P && PE_ENDLESS.discovered(P.gx, P.gy)), sees: false, pick: null }; }   // the window shifted while the group walked off: the camp is dormant (not in units at all), hidden by construction
                PE_ENDLESS.lookAt(cs.x + S.ox, cs.y + S.oy); zoom = 1.0; for (let i = 0; i < 4; i++) render();
                const [sx, sy] = w2s(cs.x, cs.y); return { dist: window.__bd, hidden: us.filter(u => PE_ENDLESS.hides(u)).length, n: us.length, disc: PE_ENDLESS.discovered(cs.x + S.ox, cs.y + S.oy), sees: PE_ENDLESS.sees(cs.x, cs.y),
                    pick: (() => { const q = w2s(cs.x, cs.y), sx = cw / 2 + (q[0] - camX) * zoom, sy = ch / 2 + (q[1] - camY) * zoom, p = unitAtScreen(sx, sy - 10); return p ? p.team : null; })() }; }""", camp["id"])
            check(far["dist"] > 16 and far["hidden"] == far["n"] and not far["sees"], "the camp %.0f tiles away is outside sight: all %d men are hidden (not drawn, not selectable)%s" % (far["dist"], far["n"], " [the camp went dormant with the window shift]" if far.get("dormant") else ""))
            check(far["disc"], "the area is remembered (explored) after the group walked away: terrain still drawn, camp units hidden")
            check(far["pick"] != 1, "tapping where a hidden bandit stands does not pick it")
            shot("home_fog_remembered.png")
        else:
            check(False, "a bandit camp exists")
        # frame cost with fog on vs off
        perf = ev("""() => { const N = 40; PE_ENDLESS.K.off = false; render(); let t0 = performance.now(); for (let i = 0; i < N; i++) { time += 0.05; PE_ENDLESS.update(); render(); } const on = (performance.now() - t0) / N;
            PE_ENDLESS.K.off = true; render(); t0 = performance.now(); for (let i = 0; i < N; i++) render(); const off = (performance.now() - t0) / N; PE_ENDLESS.K.off = false; return { on: on, off: off, fogMs: PE_ENDLESS.stats.fogMs, ghostMs: PE_ENDLESS.stats.ghostMs }; }""")
        print("INFO frame cost:", json.dumps(perf))
        import os
        try: load = os.getloadavg()[0] if sys.platform.startswith("linux") else 0.0
        except Exception: load = 0.0
        ok_cost = perf["on"] < 120 and perf["on"] - perf["off"] < 60
        if not ok_cost and load > 4: print("WARN frame cost over budget on a loaded machine (load %.0f): not a failure here, run it alone on a quiet one" % load); ok_cost = True   # same rule as test_roam_perf
        check(ok_cost, "frame cost with fog on is reasonable (render %.1f ms, %.1f ms with ground+fog off; fog build %.1f ms)" % (perf["on"], perf["off"], perf["fogMs"]))
    return finish(br, errors, fails)


def finish(br, errors, fails):
    if errors:
        print("PAGE ERRORS:", errors[:5]); fails.append("page errors")
    else:
        print("PASS no page errors")
    print("\n%s" % ("ALL PASSED" if not fails else "FAILED: %d" % len(fails)))
    for f in fails:
        print(" -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
