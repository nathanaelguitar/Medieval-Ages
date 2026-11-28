#!/usr/bin/env python3
"""SHIPS, item 33 (docs/UNFINISHED.md "Grapple and boarding"; docs/SHIPS_GAMEPLAY.md 3.6; ios/WebGame/ships.js PE_SHIPS.grapple), headless WebKit against file:// in the roam world (England, Portsmouth: a coastal home).

    python3 tests/test_grapple.py [--browser webkit|chromium] [--out DIR]

a. Troops aboard: a cog takes six swordsmen into her hold (PE_SHIPS.used 6 of 34, every man garrisoned and on water); PE_SHIPS.meleeMan is true for a swordsman and false for an archer, and a deck with no boarding man takes no grapple order.
b. A deck archer looses from the HULL: with the man's own x/y left six tiles behind the hull (the way a moving ship outruns the once-a-tick snap), one PE_SHIPS.upd puts the arrow's start at the hull, never at the stale spot; in the full loop a foe 4.5 tiles away loses hp and every arrow of that volley starts within 1.2 tiles of the hull.
c. The order, the approach, the throw: PE_SHIPS.grappleOrder takes on an enemy hull, the ship sails a water station and the pair closes from about nine tiles to within reach, the phase runs close -> throw -> fight, and PE_SHIPS.grapplerOf names the holder once the grapnel has landed (it is null before).
d. Deck melee keeps the land cadence: one man a side, both too tough to fall, and hp moves in whole strikes about a cooldown apart, never a smooth per-frame drain (no two consecutive steps move it, fewer than a quarter of the steps do).
e. Capture: her deck cleared, the prize changes hands (team 0), keeps a quarter of her hull, the living boarding party walks aboard her, both orders clear, the toast says "We took the ship!", and PE_SAVE.serialize / hydrate keep the prize and her crew.
f. No page errors.
Screenshots in --out: grapple_aboard.png, grapple_archer.png, grapple_closing.png, grapple_prize.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

CALM = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidFirstP: 0, raidPBase: 0, raidPAge: 0, raidPPop: 0, raidPMax: 0}); 0"

JS_HELPERS = """(() => {
  window.__tl = (x, y) => tiles[Math.floor(y) * MAP + Math.floor(x)];
  window.__step = (n, dt) => { for (let i = 0; i < n; i++) { time += dt; update(dt); if (!window.__noshift) PE_ROAM.tick(); } };
  window.__wet = (x, y) => __tl(Math.floor(x), Math.floor(y)) === 2;
  window.__sea = (near, rad) => {   /* open water: a (2 rad + 1) square of water all around, so a hull and her grapnel station have room */
    let best = null, bd = 1e9;
    for (let y = rad + 2; y < MAP - rad - 2; y++) for (let x = rad + 2; x < MAP - rad - 2; x++) {
      if (tiles[y * MAP + x] !== 2) continue;
      let open = true;
      for (let j = -rad; j <= rad && open; j++) for (let i = -rad; i <= rad; i++) if (tiles[(y + j) * MAP + x + i] !== 2) { open = false; break; }
      if (!open) continue;
      const d = Math.hypot(x + 0.5 - near[0], y + 0.5 - near[1]); if (d < bd) { bd = d; best = [x, y]; }
    }
    return best;
  };
  window.__waterAt = (x, y, R) => {   /* the water tile nearest a point, within R */
    let best = null, bd = 1e9;
    for (let r = 0; r <= R; r++) { for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) {
        if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue;
        const w = [Math.floor(x) + i, Math.floor(y) + j]; if (w[0] < 2 || w[1] < 2 || w[0] > MAP - 3 || w[1] > MAP - 3) continue;
        if (tiles[w[1] * MAP + w[0]] !== 2) continue;
        const d = Math.hypot(w[0] + 0.5 - x, w[1] + 0.5 - y); if (d < bd) { bd = d; best = w; } }
      if (best) return best; }
    return null;
  };
  window.__seaFar = (from, want) => {   /* the open-water tile (a 5x5 square of water) whose distance from 'from' is nearest 'want' */
    let best = null, bd = 1e9;
    for (let y = 4; y < MAP - 4; y++) for (let x = 4; x < MAP - 4; x++) {
      if (tiles[y * MAP + x] !== 2) continue;
      let open = true;
      for (let j = -2; j <= 2 && open; j++) for (let i = -2; i <= 2; i++) if (tiles[(y + j) * MAP + x + i] !== 2) { open = false; break; }
      if (!open) continue;
      const d = Math.hypot(x + 0.5 - from[0], y + 0.5 - from[1]); if (d < 8) continue;
      const e = Math.abs(d - want); if (e < bd) { bd = e; best = [x, y]; }
    }
    return best;
  };
  window.__ship = (team, type, at) => {   /* a hull on real water at (or beside) a point */
    const w = __waterAt(at[0], at[1], 18); if (!w) return null;
    const u = mkUnit(team, type, w[0] + 0.5, w[1] + 0.5); u.path = null; u.order = { type: 'idle' }; u.moving = false; u.sh = u.sh || {}; return u;
  };
  window.__aboard = (s, n, type) => { const out = []; for (let i = 0; i < n; i++) { const m = mkUnit(s.team, type, s.x, s.y); enterGarrison(m, s); out.push(m); } return out; };
  window.__living = g => { for (let i = 0; i < (g || []).length; i++) if (g[i] && !g[i].dead && g[i].hp > 0) return g[i]; return null; };
  window.__nearLand = u => { let w = 1e9; for (let y = 1; y < MAP - 1; y++) for (let x = 1; x < MAP - 1; x++) if (tiles[y * MAP + x] !== 2) { const d = Math.hypot(x + 0.5 - u.x, y + 0.5 - u.y); if (d < w) w = d; } return +w.toFixed(2); };
  window.__toasts = []; const _t0 = window.toast; window.toast = function (m) { try { __toasts.push(String(m)); } catch (_) {} return _t0.apply(this, arguments); };
  return true; })()"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview"); ap.add_argument("--zoom", type=float, default=0.8)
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

        def wait_ready():
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1200)
            return err

        def start(civ="eng", home="en-portsmouth"):
            p.goto(URL + "#world"); p.wait_for_timeout(1500)
            ev("localStorage.removeItem('pe_roam_v1'); localStorage.setItem('pe_civ', '%s'); PE_ROAM.begin({ fresh: true, civ: '%s', start: '%s' })" % (civ, civ, home))
            err = wait_ready(); ev(CALM); ev(JS_HELPERS)
            ev("res[0].w = 9000; res[0].f = 9000; res[0].g = 9000; res[0].s = 9000; zoom = %f; paused = true; 0" % a.zoom)   # only the test's own steps advance the game
            return err

        err = start()
        check(err is None and ev("PE_ROAM.civ") == "eng", "England starts at Portsmouth (%s)" % (err or "ok"))
        api = ev("[typeof PE_SHIPS.grapple, typeof PE_SHIPS.grappleOrder, typeof PE_SHIPS.grapplerOf, typeof PE_SHIPS.grappledBy, typeof PE_SHIPS.grappleStation, typeof PE_SHIPS.meleeMan]")
        check(all(t == "function" for t in api), "the grapple API is installed (%s)" % api)
        sea = ev("(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); return __sea([tc.cx, tc.cy], 5); })()")
        check(sea is not None, "open water with room for two hulls exists near Portsmouth (%s)" % sea)

        # ================================================================== a. troops aboard
        st = ev("""(c) => {
            const mine = __ship(0, 'cog', [c[0] + 0.5, c[1] + 0.5]); window.__mine = mine;
            const foe = __ship(1, 'cog', __seaFar([mine.x, mine.y], 20)); window.__foe = foe;
            if (!mine || !foe) return { bad: true };
            window.__men = __aboard(mine, 6, 'swords'); window.__foeMen = __aboard(foe, 5, 'swords');
            const bow = mkUnit(0, 'archer', mine.x, mine.y);
            return { mine: { id: mine.id, n: mine.garrison.length, used: PE_SHIPS.used(mine), wet: __tl(mine.x, mine.y) === 2, cap: mine.gcap, reach: +PE_SHIPS.reach(mine).toFixed(2) },
                     foe: { id: foe.id, n: foe.garrison.length, used: PE_SHIPS.used(foe), wet: __tl(foe.x, foe.y) === 2, d: +Math.hypot(foe.x - mine.x, foe.y - mine.y).toFixed(2) },
                     linked: __men.every(m => m.garrisoned === mine), melee: [PE_SHIPS.meleeMan(__men[0]), PE_SHIPS.meleeMan(bow)] };
        }""", sea)
        check(not st.get("bad"), "two hulls are placed on open water (%s)" % sea)
        check(st["mine"]["n"] == 6 and st["mine"]["used"] == 6 and st["mine"]["wet"] and st["linked"],
              "the cog takes six swordsmen into her hold (%d aboard, %d of %d slots, on water, every man linked to the hull)" % (st["mine"]["n"], st["mine"]["used"], st["mine"]["cap"]))
        check(st["foe"]["n"] == 5 and st["foe"]["wet"] and 12 < st["foe"]["d"] < 26,
              "the enemy cog is five swordsmen on water, %.1f tiles off" % st["foe"]["d"])
        check(st["melee"] == [True, False], "a swordsman is a boarding man and a bow is not (%s)" % st["melee"])
        check(ev("(() => { const s = __mine, g = s.garrison.slice(); s.garrison.length = 0; const n = PE_SHIPS.grapple([s], __foe); s.garrison = g; g.forEach(m => { m.garrisoned = s; }); return n; })()") == 0,
              "a cog with no boarding man aboard takes no grapple order")
        shot("grapple_aboard.png")

        # ================================================================== b. the deck archer looses from the hull
        ev("""(c) => {
            const s = __ship(0, 'cog', [c[0] + 0.5, c[1] + 3.5]); window.__arc = s;
            __aboard(s, 4, 'archer');
            const t = mkUnit(1, 'swords', s.x + 4.5, s.y); t.order = { type: 'idle' }; t.stance = 'stand'; t.hp = t.maxhp = 5000; window.__tgt = t;
            const o = window.spawnArrow; window.__srcs = [];
            window.spawnArrow = (src, tg, dmg, k) => {   /* the ship's own looses only: the world's real archers fire in the full loop as well */
              if (src === s || s.garrison.indexOf(src) >= 0) window.__srcs.push([src.x, src.y, s.x, s.y, k || '']);
              return o(src, tg, dmg, k); };
            arrows.length = 0; return !!s;
        }""", sea)
        lag = ev("""(() => {   /* the hull six tiles ahead of the man's last snap, the way a moving ship outruns the once-a-tick snap */
            const s = __arc, m = s.garrison[0], sx = m.x, sy = m.y;
            s.garrison.forEach(x => { x.cd = 0; });
            m.x = s.x - 6; m.y = s.y; __srcs.length = 0;
            PE_SHIPS.upd(s, 0.25);
            const a0 = __srcs[0] || null; m.x = sx; m.y = sy;
            return { srcs: __srcs.length, a: a0, hull: [s.x, s.y] };
        })()""")
        off = None if not lag["a"] else ((lag["a"][0] - lag["a"][2]) ** 2 + (lag["a"][1] - lag["a"][3]) ** 2) ** 0.5
        check(lag["srcs"] > 0 and off is not None and off < 0.75,
              "the arrow leaves the HULL, not the man's stale spot six tiles behind (start %s, hull at the shot %s, %.2f tiles apart)" % (None if not lag["a"] else [round(lag["a"][0], 2), round(lag["a"][1], 2)], None if not lag["a"] else [round(lag["a"][2], 2), round(lag["a"][3], 2)], -1 if off is None else off))
        sim = ev("""(() => { const s = __arc, t = __tgt; __srcs.length = 0; const h0 = t.hp; __step(40, 0.25);
            const bad = __srcs.filter(a => Math.hypot(a[0] - a[2], a[1] - a[3]) > 1.2);
            return { arrows: __srcs.length, far: bad.length, hp0: h0, hp: t.hp, deck: window.__shipDeckArrow | 0,
                     bad: bad.slice(0, 2).map(a => [+a[0].toFixed(1), +a[1].toFixed(1), +a[2].toFixed(1), +a[3].toFixed(1)]) }; })()""")
        check(sim["arrows"] > 0 and sim["hp"] < sim["hp0"],
              "in the full loop the deck archers loose and a foe 4.5 tiles away loses hp (%d arrows, hp %d -> %d)" % (sim["arrows"], sim["hp0"], sim["hp"]))
        check(sim["far"] == 0, "every arrow of that volley starts at the hull within 1.2 tiles (%d of %d off, e.g. %s)" % (sim["far"], sim["arrows"], sim["bad"]))
        shot("grapple_archer.png")
        ev("(() => { __tgt.hp = __tgt.maxhp = 1; damage(__tgt, 999, 0, __arc); return 0; })()")

        # ================================================================== c. the order, the approach, the throw
        taken = ev("(() => { const n = PE_SHIPS.grapple([__mine], __foe); return { n: n, order: __mine.order.type, target: __mine.order.target === __foe, phase: __mine.order.phase }; })()")
        check(taken["n"] == 1 and taken["order"] == "grapple" and taken["target"], "the order takes on the enemy hull (%s)" % json.dumps(taken))
        check(ev("PE_SHIPS.grappledBy(__foe) === __mine"), "the defender knows who is coming for her (grappledBy)")
        check(ev("PE_SHIPS.grapplerOf(__foe) === null"), "before the grapnel lands she is not yet held (grapplerOf null in the close phase)")
        station = ev("(() => { const s = PE_SHIPS.grappleStation(__mine, __foe, PE_SHIPS.reach(__mine) + PE_SHIPS.reach(__foe) - 0.4); return s ? { at: [s[0], s[1]], wet: __tl(s[0] + 0.5, s[1] + 0.5) === 2, d: +Math.hypot(s[0] + 0.5 - __foe.x, s[1] + 0.5 - __foe.y).toFixed(2) } : null; })()")
        check(station is not None and station["wet"], "a water station exists to throw from (a water tile beside her, with a sea route: %s)" % json.dumps(station))
        d0 = st["foe"]["d"]
        prog = ev("""(() => { const seen = {}; let dmin = 1e9, held = null;
            for (let i = 0; i < 300; i++) { __step(1, 0.1); const o = __mine.order; const k = o.type + ':' + (o.phase || ''); seen[k] = (seen[k] || 0) + 1;
              const d = Math.hypot(__foe.x - __mine.x, __foe.y - __mine.y); if (d < dmin) dmin = d;
              if (!held && PE_SHIPS.grapplerOf(__foe) === __mine) held = [o.phase, +d.toFixed(2), i]; }
            return { seen: seen, dmin: +dmin.toFixed(2), held: held, order: __mine.order.type, phase: __mine.order.phase || null,
                     wet: __tl(__mine.x, __mine.y) === 2, foeWet: __tl(__foe.x, __foe.y) === 2, mine: __mine.garrison.length, theirs: __foe.garrison.length }; })()""")
        reach = ev("+(PE_SHIPS.reach(__mine) + PE_SHIPS.reach(__foe)).toFixed(2)")
        check(prog["dmin"] < d0 - 6.0 and prog["dmin"] <= reach + 0.8,
              "she sails in: the pair closes from %.1f to %.2f tiles, inside the %.2f-tile grapnel reach" % (d0, prog["dmin"], reach))
        check(prog["wet"] and prog["foeWet"], "both hulls stay on water through the approach (%s / %s)" % (prog["wet"], prog["foeWet"]))
        check(any(k.startswith("grapple:throw") for k in prog["seen"]) and any(k.startswith("grapple:fight") for k in prog["seen"]),
              "the phases run close -> throw -> fight (%s)" % sorted(prog["seen"]))
        check(prog["held"] is not None and prog["held"][0] in ("throw", "fight"),
              "once the grapnel has landed the defender names her holder (%s)" % (prog["held"],))
        shot("grapple_closing.png")

        # ================================================================== d. the deck melee keeps the land cadence
        cad = ev("""(c) => {   /* a fresh pair, one man a side, both too tough to fall: every change is one whole strike */
            const s = __ship(0, 'cog', [c[0] + 0.5, c[1] + 0.5]); window.__one = s;
            __aboard(s, 1, 'swords');
            const t = __ship(1, 'cog', __seaFar([s.x, s.y], 20)); window.__oneFoe = t; __aboard(t, 1, 'swords');
            if (!s || !t) return { bad: true };
            s.garrison[0].hp = s.garrison[0].maxhp = 5000; t.garrison[0].hp = t.garrison[0].maxhp = 5000;
            PE_SHIPS.grapple([s], t);
            let n = 0; for (; n < 300 && s.order.phase !== 'fight'; n++) __step(1, 0.1);
            const phase = s.order.phase; if (phase !== 'fight') return { bad: true, phase: phase };
            let last = t.garrison[0].hp, changes = 0, consecutive = 0, deltas = {}, prevChg = -9;
            for (let i = 0; i < 80; i++) { __step(1, 0.1); const hp = t.garrison[0].hp;
              if (Math.abs(hp - last) > 1e-9) { changes++; const d = +(last - hp).toFixed(3); deltas[d] = (deltas[d] || 0) + 1; if (prevChg === i - 1) consecutive++; prevChg = i; }
              last = hp; }
            return { phase: phase, changes: changes, consecutive: consecutive, deltas: deltas, hp: t.garrison[0].hp, mine: s.garrison.length, theirs: t.garrison.length, cd: +(s.garrison[0].cd || 0).toFixed(2) }; }""", sea)
        check(cad.get("phase") == "fight", "the deck fight is joined (%s)" % cad.get("phase"))
        check(0 < cad.get("changes", 0) <= 20 and cad.get("consecutive") == 0,
              "hp falls in single strikes, never a per-frame drain (%d changes in 80 steps of 0.1 s, %d back to back)" % (cad.get("changes"), cad.get("consecutive")))
        check(all(float(d) > 0 for d in cad.get("deltas", {})) and len(cad.get("deltas", {})) <= 3,
              "every change is a whole strike and the same strike each time (%s)" % json.dumps(cad.get("deltas")))
        ev("(() => { [__one, __oneFoe].forEach(u => { if (u) { u.order = { type: 'idle' }; } }); [__one, __oneFoe].forEach(u => { if (u) { units.splice(units.indexOf(u), 1); } }); return 0; })()")

        # ================================================================== e. the prize, and the save round trip
        ev("""(() => { __mine.order = { type: 'grapple', target: __foe, phase: 'fight', t: time, nt: 0 }; __foe.order = { type: 'idle' }; __toasts.length = 0;
            __foe.garrison.forEach(m => { m.hp = 1; m.maxhp = 1; }); __mine.garrison.forEach(m => { m.hp = m.maxhp = 5000; }); return 0; })()""")
        cap = ev("""(() => { const s = __mine, t = __foe; let n = 0;
            while (PE_SHIPS.grapplerOf(t) === s && n < 400) { __step(1, 0.1); n++; }
            if (t.team !== s.team) __step(60, 0.1);
            return { team: t.team, hp: t.hp, maxhp: t.maxhp, crew: t.garrison.length, linked: t.garrison.every(m => m.garrisoned === t),
                     boarders: t.garrison.map(m => m.team), mineCrew: s.garrison.length, order: s.order.type, torder: t.order.type,
                     toasts: [].slice.call(document.querySelectorAll('#toasts .toast')).map(d => d.textContent), steps: n, id: t.id, wet: __tl(t.x, t.y) === 2 }; })()""")
        check(cap["team"] == 0 and cap["wet"], "her deck cleared, the prize changes hands (%s)" % json.dumps({k: cap[k] for k in ("team", "hp", "maxhp", "crew", "mineCrew", "order", "torder")}))
        check(cap["hp"] >= cap["maxhp"] * 0.25 - 0.01, "the prize keeps a quarter of her hull (hp %s of %s)" % (cap["hp"], cap["maxhp"]))
        check(cap["crew"] > 0 and cap["linked"] and all(t == 0 for t in cap["boarders"]),
              "the living boarding party walks aboard her, now her crew (%d men, all team 0)" % cap["crew"])
        check(cap["order"] == "idle" and cap["torder"] == "idle", "both orders clear when the prize is taken (%s / %s)" % (cap["order"], cap["torder"]))
        check(any("took the ship" in t for t in cap["toasts"]), "and the toast says so (%s)" % cap["toasts"][-3:])
        shot("grapple_prize.png")
        sv = ev("""([id, n]) => { const s = PE_SAVE.serialize();
            const r = PE_SAVE.hydrate(JSON.parse(JSON.stringify(s)), { paused: false, gate: false, audio: false }); paused = true;
            const pz = units.find(u => u.id === id) || units.find(u => u.ship && u.team === 0 && (u.garrison || []).length === n);
            return { ok: r.ok, reason: r.reason, found: !!pz, team: pz ? pz.team : null, crew: pz ? (pz.garrison || []).length : -1,
                     linked: pz ? (pz.garrison || []).every(m => m.garrisoned === pz) : false, wet: pz ? __tl(pz.x, pz.y) === 2 : false, ship: pz ? !!pz.ship : false }; }""", [cap["id"], cap["crew"]])
        check(sv["ok"] and sv["found"] and sv["team"] == 0 and sv["crew"] == cap["crew"] and sv["linked"] and sv["wet"] and sv["ship"],
              "a save and reload keep the prize, her crew and her water (%s)" % json.dumps(sv))
        check(not errors, "no page errors (%s)" % errors[:3])
        br.close()
    print("\n%s: %d failed" % ("FAIL" if fails else "PASS", len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
