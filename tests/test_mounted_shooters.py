#!/usr/bin/env python3
"""Headless WebKit checks for the Stable's mounted shooters (docs/CASTLE_AGE.md "Light cavalry"), against file:// as the iOS app loads it.

    python3 tests/test_mounted_shooters.py [--out art/out/castle_age/mounted] [--browser webkit|chromium]

1. Scotland (blue) in the Castle Age: the Stable offers the Mounted Crossbowman (E) and not the Mounted Longbowman; one is trained,
   shoots an enemy man-at-arms from the saddle (no dismount), and is screenshotted.
2. The Franceis (red against Scotland): the same, tinted red at runtime (TSTAT.tints).
3. England (red): the Stable offers the Mounted Longbowman only; he rides up, dismounts to shoot (u.dism, drawn as the foot archer with the
   riderless pony), and remounts before he moves (the remount pause, then u.dism false and moving).
4. The Jinete (dev roster; the Stable button appears once its set loads): trains, rides, hurls a javelin from the saddle without
   dismounting, and while the next throw comes up kites away from foot (torna y fuga, DEFS.jn.kite).
5. The AI (level 7) in the Castle Age with a Stable trains its own civ's mounted shooter: England -> Mounted Longbowman, Scotland -> Mounted
   Crossbowman.
6. The campaign (#camp=1sco and #camp=3eng) still loads.
No page errors anywhere (but the audio decode error Linux WebKit always raises). Never getImageData (file:// taints every canvas).
"""
import argparse
import json
import os
import sys
from pathlib import Path

try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()

SETUP = """(([civ, foe, lvl]) => {
  document.getElementById('startBtn').click();
  applyLevel(lvl);                       // after Begin, which applies the title screen's own pick
  advanceAge(0); advanceAge(1);
  res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}; res[1] = {w: 5000, f: 5000, g: 5000, s: 5000};
  popCap[0] = popCap[1] = 200;
  paused = true;                         // the world advances only through STEP; rendering (and the tint queue) carry on
  return {civ: TEAM_CIV[0], foe: TEAM_CIV[1], col: TEAM_COL[0], age: AGE[0]};
})"""

# a finished Stable on an open 3x3 next to the team's Town Center
PLACE = """((team) => {
  const tc = buildings.find(b => b.team === team && b.type === 'tc');
  for (let r = 5; r < 14; r++) for (let a = 0; a < 24; a++) {
    const tx = Math.round(tc.cx + Math.cos(a / 24 * 6.283) * r - 1.5), ty = Math.round(tc.cy + Math.sin(a / 24 * 6.283) * r - 1.5);
    if (canPlace(tx, ty, 3)) { const b = mkBuilding(team, 'stable', tx, ty, true); recalcPop(); popCap[0] = popCap[1] = 200; return b.id; }
  }
  return null;
})"""

PANEL = """((id) => {
  const b = buildings.find(x => x.id === id); selection = [b]; refreshPanel(true);
  return [...document.querySelectorAll('.pacts .abtn')].map(e => e.getAttribute('aria-label'));
})"""

STEP = """((secs) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { time += dt; update(dt); } return time; })"""


def run(page, js, arg=None):
    return page.evaluate(js, arg) if arg is not None else page.evaluate(js)


def open_game(ctx, civ, foe, errors, hash_=""):
    page = ctx.new_page()
    # Linux WebKit cannot decode the game's audio banks (decodeAudioData): 'EncodingError: Decoding failed', on the base commit too
    page.on("pageerror", lambda e: None if "EncodingError: Decoding failed" in str(e) else errors.append(f"{civ}/{foe}{hash_}: {e}"))
    page.add_init_script(f"""try{{localStorage.setItem('pe_civ','{civ}');localStorage.setItem('pe_foe','{foe}');
      localStorage.setItem('pe_tutorial_done','1');}}catch(_){{}};window.PE_SKIP_INTRO=true;""")
    page.goto(URL + hash_)
    page.wait_for_timeout(2500)
    return page


def train(page, stable_id, typ, n=1):
    return run(page, """(([id, t, n]) => { const b = buildings.find(x => x.id === id); for (let i = 0; i < n; i++) tryQueue(b, t); return b.queue.length; })""",
               [stable_id, typ, n])


def shot(page, out, name, unit_ids, z=3.4):
    run(page, """(([ids, z]) => { const l = units.filter(u => ids.includes(u.id)); selection = l; zoom = z; centreOn(l); followMute = 99;
      const k = document.getElementById('keyCard'); if (k) k.hidden = true; const b = document.getElementById('ageBanner'); if (b) b.classList.remove('in'); })""", [unit_ids, z])
    page.wait_for_timeout(1800)            # frames decode and the tint queue drains (3 ms a frame)
    p = os.path.join(out, name)
    page.screenshot(path=p)
    return p


def fight_setup(page, uid, foe_type="swords", dist=4.0, n=1):
    """park the unit in open ground, an enemy foot soldier `dist` tiles off, and order the attack"""
    return run(page, """(([uid, ft, dist, n]) => {
      const u = units.find(x => x.id === uid), tc = buildings.find(b => b.team === 0 && b.type === 'tc');
      let x0 = null, y0 = null;
      for (let r = 8; r < 30 && x0 === null; r++) for (let a = 0; a < 32; a++) {
        const x = tc.cx + Math.cos(a / 32 * 6.283) * r, y = tc.cy + Math.sin(a / 32 * 6.283) * r; let ok = true;
        for (let j = -2; j <= 6 && ok; j++) for (let i = -2; i <= 6 && ok; i++) if (!passable(Math.floor(x + i), Math.floor(y + j), 0)) ok = false;
        if (ok) { x0 = x; y0 = y; break; }
      }
      u.x = x0; u.y = y0; u.path = null; u.order = {type: 'idle'};
      const foes = [];
      for (let k = 0; k < n; k++) { const f = mkUnit(1, ft, x0 + dist, y0 + dist * 0.15 + k * 0.6); f.hold = true; f.cd = 1e9; f.order = {type: 'idle'}; foes.push(f.id); }
      u.order = {type: 'attack', target: units.find(f => f.id === foes[0])}; u.path = null; u.nT = 0;
      return {x: x0, y: y0, foes};
    })""", [uid, foe_type, dist, n])


def state(page, uid):
    return run(page, """((uid) => { const u = units.find(x => x.id === uid); if (!u) return null;
      return {type: u.type, name: uname(u.type, u.team), dism: !!u.dism, moving: u.moving, hp: u.hp, x: u.x, y: u.y, order: u.order.type,
              set: dirSet(rideSet(u)), fire: u.fire, range: urng(u), dir: !!u._dir, arrows: arrows.filter(a => a.src === u).length}; })""", uid)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "art" / "out" / "castle_age" / "mounted"))
    ap.add_argument("--browser", default="webkit")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    errors, fails, report = [], [], {}

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620}, device_scale_factor=2)

        # 1-2. the Mounted Crossbowman: Scotland (blue), the Franceis (red, runtime tint)
        for civ, foe, tag in (("sco", "eng", "blue"), ("fra", "sco", "red")):
            page = open_game(ctx, civ, foe, errors)
            s = run(page, SETUP, [civ, foe, 6])
            check(s["col"] == tag, f"{civ}: team colour {s['col']} (want {tag})")
            sid = run(page, PLACE, 0)
            acts = run(page, PANEL, sid)
            check("Mounted Crossbowman" in acts and "Mounted Longbowman" not in acts, f"{civ}: Stable buttons {acts}")
            hk = run(page, "HK[civ(0,'mshoot')]")
            check(hk == "E", f"{civ}: hotkey {hk}")
            train(page, sid, "mxbow")
            run(page, STEP, 20)
            ids = run(page, "units.filter(u=>u.team===0&&u.type==='mxbow').map(u=>u.id)")
            check(len(ids) == 1, f"{civ}: trained {len(ids)} Mounted Crossbowman")
            if not ids:
                continue
            uid = ids[0]
            fs = fight_setup(page, uid, dist=4.2, n=3)
            run(page, STEP, 0.6)
            st0 = state(page, uid)
            hp0 = run(page, "((id)=>units.find(u=>u.id===id).hp)", fs["foes"][0])
            run(page, STEP, 1.95)                 # the clip at its loose (impact frame) as the second bolt leaves
            shot(page, a.out, f"mxbow_{civ}_{tag}_shoot.png", [uid])
            run(page, STEP, 2.6)
            st = state(page, uid)
            foe_hp = run(page, "((id)=>{const f=units.find(u=>u.id===id);return f?f.hp:-1})", fs["foes"][0])
            check(st["fire"] > 0 and foe_hp < hp0, f"{civ}: shot from the saddle, foe hp {hp0} -> {foe_hp} (range {st['range']})")
            check(not st0["dism"] and not st["dism"] and st["set"] == "mxbow", f"{civ}: never dismounts, drawn as {st['set']}")
            # the shoot-and-span clip, phase by phase: the foes stand still 4.5 tiles off (no kiting), wait for a loose
            run(page, """((uid)=>{const u=units.find(x=>x.id===uid);for(const f of units)if(f.team===1&&f.type==='swords'){f.spd=1e-4;f.x=u.x+4.5;f.y=u.y+0.4}})""", uid)
            run(page, """((uid)=>{const u=units.find(x=>x.id===uid),dt=1/30,f0=u.fire;for(let i=0;i<150&&u.fire===f0;i++){time+=dt;update(dt)}for(let i=0;i<150&&!(u.fire>f0&&time-u.fire>0.03);i++){time+=dt;update(dt)}})""", uid)
            for ph, nm in ((0.0, "loose"), (0.7, "lower"), (0.5, "span"), (0.5, "reload")):
                run(page, STEP, ph)
                shot(page, a.out, f"mxbow_{civ}_{tag}_{nm}.png", [uid])
            if tag == "red":
                t = run(page, "TSTAT.tints")
                check(t > 0, f"{civ}: runtime tint patches made: {t}")
            # riding off: the walk
            run(page, """((uid)=>{const u=units.find(x=>x.id===uid);u.order={type:'move'};setPath(u,u.x-6,u.y+3)})""", uid)
            run(page, STEP, 0.5)
            shot(page, a.out, f"mxbow_{civ}_{tag}_ride.png", [uid])
            report[civ] = {"buttons": acts, "unit": state(page, uid)}
            page.close()

        # 3. England: the Mounted Longbowman dismounts to shoot, remounts to move
        page = open_game(ctx, "eng", "sco", errors)
        s = run(page, SETUP, ["eng", "sco", 6])
        sid = run(page, PLACE, 0)
        acts = run(page, PANEL, sid)
        check("Mounted Longbowman" in acts and "Mounted Crossbowman" not in acts, f"eng: Stable buttons {acts}")
        train(page, sid, "mlong")
        run(page, STEP, 20)
        ids = run(page, "units.filter(u=>u.team===0&&u.type==='mlong').map(u=>u.id)")
        check(len(ids) == 1, f"eng: trained {len(ids)} Mounted Longbowman")
        if ids:
            uid = ids[0]
            fs = fight_setup(page, uid, dist=10, n=3)   # out of range: he rides up first
            run(page, STEP, 0.4)
            st = state(page, uid)
            check(st["moving"] and not st["dism"] and st["set"] == "mlong", f"eng: rides up mounted ({st['set']}, moving {st['moving']})")
            shot(page, a.out, "mlong_eng_ride.png", [uid])
            run(page, STEP, 2.0)
            st = state(page, uid)
            check(st["dism"] and st["set"] in ("longbow", "archer") and st["range"] == 7.5,   # on foot he is a Longbowman (the longbow set, feature/castle-infantry)
                  f"eng: dismounted in range ({st['set']}, range {st['range']})")
            run(page, STEP, 2.0)
            st = state(page, uid)
            hp = run(page, "((id)=>{const f=units.find(u=>u.id===id);return f?f.hp:-1})", fs["foes"][0])
            check(st["fire"] > 0 and hp < 95, f"eng: shoots on foot, foe hp {hp}")
            pony = run(page, "((uid)=>{const u=units.find(x=>x.id===uid);return !!teamAnim('pony',u.team,'idle',dirIndex(u.disHd??u.hd??0))})", uid)
            check(pony, "eng: the riderless pony's set is loaded")
            run(page, STEP, 0.7)
            shot(page, a.out, "mlong_eng_dismounted_shoot.png", [uid])
            # move: he remounts first (DEFS.mlong.remount s standing), then rides
            run(page, """((uid)=>{const u=units.find(x=>x.id===uid);u.order={type:'move'};setPath(u,u.x-8,u.y+4)})""", uid)
            run(page, STEP, 0.25)
            st1 = state(page, uid)
            run(page, STEP, 0.8)
            st2 = state(page, uid)
            check(st1["dism"] and not st1["moving"] and not st2["dism"] and st2["moving"],
                  f"eng: remount pause then rides (t+0.25: dism {st1['dism']} moving {st1['moving']}; t+1.05: dism {st2['dism']} moving {st2['moving']})")
            shot(page, a.out, "mlong_eng_remounted_ride.png", [uid])
            report["eng"] = {"buttons": acts, "unit": st2}
        page.close()

        # 4. the Jinete (dev roster, no civ mshoot): the Stable offers it only when its set loads, it shoots from the saddle without
        #    dismounting, and kites away from foot while the next throw comes up (torna y fuga)
        page = open_game(ctx, "sco", "eng", errors)
        s = run(page, SETUP, ["sco", "eng", 6])
        sid = run(page, PLACE, 0)
        jn_on = run(page, "!!DIR_UNIT.jn")
        acts = run(page, PANEL, sid)
        if jn_on:
            check("Jinete" in acts, f"jn: Stable offers the Jinete {acts}")
            check(run(page, "HK.jn") == "D", "jn: hotkey D")
            train(page, sid, "jn")
            run(page, STEP, 20)
            ids = run(page, "units.filter(u=>u.team===0&&u.type==='jn').map(u=>u.id)")
            check(len(ids) == 1, f"jn: trained {len(ids)} Jinete")
            if ids:
                uid = ids[0]
                fs = fight_setup(page, uid, dist=4.2, n=3)
                run(page, STEP, 0.6)
                st0 = state(page, uid)
                hp0 = run(page, "((id)=>units.find(u=>u.id===id).hp)", fs["foes"][0])
                run(page, STEP, 1.95)
                shot(page, a.out, "jn_sco_shoot.png", [uid])
                run(page, STEP, 2.6)
                st = state(page, uid)
                foe_hp = run(page, "((id)=>{const f=units.find(u=>u.id===id);return f?f.hp:-1})", fs["foes"][0])
                check(st["fire"] > 0 and foe_hp < hp0 and st["set"] == "jn" and not st["dism"],
                      f"jn: javelin from the saddle, never dismounts ({st['set']}, dism {st['dism']}, foe hp {hp0} -> {foe_hp}, range {st['range']})")
                check(st0["set"] == "jn" and not st0["dism"], "jn: mounted while riding to the fight")
                # kiting: park a foot foe 1.2 tiles off (inside the 2.2-tile kite) and wait while his throw comes up
                k = run(page, """((uid)=>{const u=units.find(x=>x.id===uid);
                  for(const f of units)if(f.team===1&&f.type==='swords'){f.spd=1e-4;f.x=u.x+1.2;f.y=u.y+0.3;f.hold=true;f.order={type:'idle'};f.path=null}
                  return {cd: u.cd, x: u.x, y: u.y}})""", uid)
                run(page, STEP, 2.5)
                kd = run(page, """(([uid, x0, y0])=>{const u=units.find(x=>x.id===uid);return {x:u.x,y:u.y,moving:u.moving,dism:!!u.dism,dm:Math.hypot(u.x-x0,u.y-y0)}})""", [uid, k["x"], k["y"]])
                check(kd["dm"] > 0.5 and not kd["dism"], f"jn: kites away from the closing foot (cd {k['cd']:.2f} at park, moved {kd['dm']:.2f} tiles)")
                shot(page, a.out, "jn_sco_kite.png", [uid])
                report["jn"] = state(page, uid)
        print(f"     jn: set loaded {jn_on} (dev roster, Stable button hidden until the set loads)")
        page.close()

        # 5. the AI trains its own civ's mounted shooter (level 7)
        for civ, foe, want in (("sco", "eng", "mlong"), ("eng", "sco", "mxbow")):
            page = open_game(ctx, civ, foe, errors)
            run(page, SETUP, [civ, foe, 7])
            run(page, PLACE, 1)
            for _ in range(20):                    # houses would cap its population: keep the cap open
                run(page, "popCap[0]=popCap[1]=200")
                run(page, STEP, 10)
            n = run(page, "(()=>{const c={};units.filter(u=>u.team===1&&!u.dead).forEach(u=>c[u.type]=(c[u.type]||0)+1);return c})()")
            check(n.get(want, 0) >= 1 and n.get("mxbow" if want == "mlong" else "mlong", 0) == 0, f"AI {foe} (level 7) army after 200 s {n}")
            report[f"ai_{foe}"] = n
            ids = run(page, f"units.filter(u=>u.team===1&&u.type==='{want}').map(u=>u.id)")
            if ids:
                run(page, "FOG=null")
                shot(page, a.out, f"ai_{foe}_{want}.png", ids[:4], z=1.6)
            page.close()

        # 6. the campaign still loads
        for h in ("#camp=1sco", "#camp=3eng"):
            page = open_game(ctx, "sco", "eng", errors, h)
            page.wait_for_timeout(1500)
            c = run(page, "({camp:!!CAMP,units:units.length,m:CAMP&&CAMP.m})")
            check(c["camp"] and c["units"] > 20, f"campaign {h}: {c}")
            page.screenshot(path=os.path.join(a.out, f"campaign_{h[6:]}.png"))
            page.close()
        br.close()

    check(not errors, f"page errors: {errors}")
    with open(os.path.join(a.out, "report.json"), "w") as fh:
        json.dump(report, fh, indent=1)
    print(f"{len(fails)} failed" if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
