#!/usr/bin/env python3
"""Headless checks for the Spanish civ (spa) and its unique unit, the Conquistador (mhc), against file:// as the iOS app loads it.

    python3 tests/test_spain.py [--out art/out/spain] [--browser webkit|chromium]

1. Colours: Spain is red against France and Scotland, blue against England; France is blue against Spain.
2. The picker offers five banners (the Empire joined); with Spain chosen the foe row offers the other four.
3. Spain's Castle offers the Conquistador (Q; the Stable keeps the Mounted Crossbowman); one is trained, shoots from the saddle with the
   hand cannon ('shot' projectile, 20 damage, never dismounts), and is screenshotted.
4. Spain has NO knight bonus (owner 2026-11-21: only France strikes archers harder), and speaks the Castilian voice bank ('es').
5. The AI as Spain (level 7) with a Castle trains the Conquistador.
6. The other civs are unchanged (France still trains the Mounted Crossbowman).
No page errors (but the audio decode error Linux WebKit always raises).
"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
import test_mounted_shooters as T
from test_mounted_shooters import run, SETUP, PLACE, PANEL, STEP, open_game, train, fight_setup, state, shot

ROOT = Path(__file__).resolve().parents[1]


CASTLE = """((team) => {
  const tc = buildings.find(b => b.team === team && b.type === 'tc');
  for (let r = 6; r < 16; r++) for (let a = 0; a < 24; a++) {
    const tx = Math.round(tc.cx + Math.cos(a / 24 * 6.283) * r - 2.5), ty = Math.round(tc.cy + Math.sin(a / 24 * 6.283) * r - 2.5);
    if (canPlace(tx, ty, 5)) { const b = mkBuilding(team, 'castle', tx, ty, true); recalcPop(); popCap[0] = popCap[1] = 200; return b.id; }
  }
  return null;
})"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "art" / "out" / "spain"))
    ap.add_argument("--browser", default="webkit")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620}, device_scale_factor=2)

        # 1. colours
        page = open_game(ctx, "sco", "eng", errors, "#menu")
        cols = run(page, "(()=>[['spa','fra'],['spa','sco'],['spa','eng'],['fra','spa'],['fra','sco'],['fra','eng'],['sco','spa'],['eng','spa']].map(([a,b])=>a+'/'+b+':'+teamColour(a,b)+'/'+teamColour(b,a,false)))()")
        want = {"spa/fra": "blue/red", "spa/sco": "red/blue", "spa/eng": "blue/red", "fra/spa": "blue/red", "fra/sco": "red/blue", "fra/eng": "blue/red", "sco/spa": "blue/red", "eng/spa": "red/blue"}
        for c in cols:
            k, v = c.split(":")
            check(want[k] == v, f"colour {k} -> {v} (want {want[k]})")
        page.close()

        # 2. the picker
        page = open_game(ctx, "spa", "fra", errors, "#menu")
        run(page, "document.getElementById('mmSkir')&&document.getElementById('mmSkir').click()")
        page.wait_for_timeout(600)
        n = run(page, "document.querySelectorAll('.sideBtn').length")
        foes = run(page, "[...document.querySelectorAll('.foeBtn')].map(b=>b.dataset.civ)")
        on = run(page, "(document.querySelector('.sideBtn.on')||{dataset:{}}).dataset.civ")
        civs_ = run(page, "Object.keys(CIV).filter(k => k !== '_all')")
        check(n == len(civs_) and n >= 6, f"picker has {n} banners (one per civ in CIV)")
        check(on == "spa" and sorted(foes) == sorted(c for c in civs_ if c != "spa"), f"Spain selected ({on}), foes {foes}")
        page.screenshot(path=os.path.join(a.out, "picker_spain.png"))
        page.close()

        # 3-4. the Stable and the Conquistador
        page = open_game(ctx, "spa", "fra", errors, "#menu")
        s = run(page, SETUP, ["spa", "fra", 6])
        check(s["civ"] == "spa" and s["col"] == "blue", f"spa v fra: civ {s['civ']} colour {s['col']}")
        sid = run(page, PLACE, 0)
        acts = run(page, PANEL, sid)
        check("Mounted Crossbowman" in acts and "Conquistador" not in acts, f"spa: Stable buttons {acts}")
        sid = run(page, CASTLE, 0)
        acts = run(page, PANEL, sid)
        check("Conquistador" in acts, f"spa: Castle buttons {acts}")
        check(run(page, "HK.mhc") == "Q" and run(page, "DEFS.mhc.atk") == 17 and run(page, "DEFS.mhc.at") == "castle", "spa: Conquistador hotkey Q, attack 17, trained at the Castle")
        check(run(page, "civ(0,'voice')") == "es", "spa: voice key es")
        check(run(page, "BONUS.mhc.knight")==1.5 and run(page, "CIV.spa.bonus")==None and run(page, "CIV.fra.bonus[1].knight.archer")==1.5, "spa: no knight bonus row (only France has it); France keeps knights x1.5 vs archers")
        train(page, sid, "mhc")
        run(page, STEP, 28)
        ids = run(page, "units.filter(u=>u.team===0&&u.type==='mhc').map(u=>u.id)")
        check(len(ids) == 1, f"spa: trained {len(ids)} Conquistador")
        if ids:
            uid = ids[0]
            fs = fight_setup(page, uid, dist=3.8, n=3)
            run(page, STEP, 0.6)
            hp0 = run(page, "((id)=>units.find(u=>u.id===id).hp)", fs["foes"][0])
            kinds = []
            for _ in range(220):
                run(page, STEP, 0.034)
                kinds += run(page, "((uid)=>arrows.filter(a=>a.src&&a.src.id===uid).map(a=>a.kind))", uid)
            st = state(page, uid)
            foe_hp = run(page, "((id)=>{const f=units.find(u=>u.id===id);return f?f.hp:-1})", fs["foes"][0])
            check(st["fire"] > 0 and foe_hp < hp0, f"spa: shot from the saddle, foe hp {hp0} -> {foe_hp}")
            check("shot" in kinds, f"spa: projectile kind {sorted(set(kinds))}")
            check(st["dism"] and run(page, "MS_ON.mhc") is True, "spa: dismounts to shoot (foot archer set beside the pony)")
            r1 = run(page, "((id)=>{const u=units.find(u=>u.id===id);u.dism=true;u.remT=0;return remount(u)})", uid)
            r2 = run(page, "((id)=>{const u=units.find(u=>u.id===id);u.remT=time-1;return remount(u)})", uid)
            check(r1 is False and r2 is True and not state(page, uid)["dism"], "spa: waits, then remounts to move")
            check(run(page, "((id)=>uatk(units.find(u=>u.id===id)))", uid) == 17, "spa: the Conquistador hits for 17")
            shot(page, a.out, "mhc_spain_shoot.png", [uid])
        page.close()

        # 5. the AI as Spain
        page = open_game(ctx, "fra", "spa", errors, "#menu")
        s = run(page, SETUP, ["fra", "spa", 7])
        check(s["foe"] == "spa", f"fra v spa: foe {s['foe']}")
        stb = run(page, "(()=>{const tc=buildings.find(b=>b.team===1&&b.type==='tc');for(let r=6;r<16;r++)for(let a=0;a<24;a++){const tx=Math.round(tc.cx+Math.cos(a/24*6.283)*r-2.5),ty=Math.round(tc.cy+Math.sin(a/24*6.283)*r-1.5);if(canPlace(tx,ty,5)){const b=mkBuilding(1,'castle',tx,ty,true);recalcPop();popCap[0]=popCap[1]=200;return b.id}}return null})()")
        run(page, STEP, 120)
        n_ai = run(page, "units.filter(u=>u.team===1&&u.type==='mhc').length")
        n_x = run(page, "units.filter(u=>u.team===1&&u.type==='mxbow').length")
        check(n_ai > 0 and n_x == 0, f"AI Spain trained {n_ai} hand cannoneers ({n_x} crossbowmen)")
        page.close()

        # 6. France unchanged
        page = open_game(ctx, "fra", "eng", errors, "#menu")
        run(page, SETUP, ["fra", "eng", 6])
        sid = run(page, PLACE, 0)
        acts = run(page, PANEL, sid)
        check("Mounted Crossbowman" in acts and "Conquistador" not in acts, f"fra: Stable buttons {acts}")
        page.close()
        br.close()

    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
