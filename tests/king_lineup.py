#!/usr/bin/env python3
"""King lineup screenshot (docs/KING_SYSTEM.md): every identity drawn by the game's own renderer, idle and walking.  python3 tests/king_lineup.py [--browser webkit] [--out DIR]
Run on the Spark (never the Mac): ~/bin/spark-claim -n 'medieval king' -m 6 -- nice -n 19 python3 tests/king_lineup.py"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import pw_common  # noqa
except Exception: pass
from playwright.sync_api import sync_playwright
from test_mounted_shooters import open_game, run

SETUP = """(() => {
  document.getElementById('startBtn').click(); paused = true;
  PE_KING.devAll(true); TEAM_CIV[0] = 'fra';
  const ids = (window.__ids || ['civ_sco','civ_eng','civ_fra','civ_spa','civ_hre','civ_ita','civ_por','european_royal','royal_sco','royal_eng','royal_fra','royal_spa','royal_hre','royal_ita','royal_por']), tc = buildings.find(b => b.team === 0 && b.type === 'tc');
  units = units.filter(u => u.type === 'vill');
  const out = [];
  ids.forEach((id, i) => { const u = mkUnit(0, 'king', tc.cx + 4 + (i % 8) * 2.3, tc.cy + 1 + Math.floor(i / 8) * 4.2); PE_KING.apply(u); u._klo = PE_KING.fullLoadout(PE_KING.IDENTITIES[id].loadout); u.name = PE_KING.IDENTITIES[id].name; u.face = 1; out.push(u.id) });
  window.__kl = out; return out })"""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--browser', default='webkit'); ap.add_argument('--out', default='/tmp/king_shots'); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True); errors = []
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch(); ctx = br.new_context(viewport={'width': 1400, 'height': 700})
        page = open_game(ctx, 'fra', 'eng', errors, '?king')
        ids = run(page, SETUP); page.wait_for_timeout(1500)
        for phase in ('idle', 'walk'):
            run(page, """((p) => { const l = units.filter(u => __kl.includes(u.id)); l.forEach(u => { u.moving = p === 'walk'; u.anim = 3.1; u.hd = 0.3; }); selection = []; zoom = 2.2; centreOn(l); followMute = 99;
              const k = document.getElementById('keyCard'); if (k) k.hidden = true; })""", phase)
            for i in range(4):
                page.wait_for_timeout(900)
                run(page, """((p) => { units.filter(u => __kl.includes(u.id)).forEach(u => { u.moving = p === 'walk'; u.anim += 0.5 }) })""", phase)
            page.screenshot(path=os.path.join(a.out, f'king_lineup_{phase}.png'))
        ctx.close()
        for name, vp in (('portrait', {'width': 390, 'height': 844}), ('landscape', {'width': 844, 'height': 390})):
            c2 = br.new_context(viewport=vp, device_scale_factor=3, has_touch=True); p2 = open_game(c2, 'fra', 'eng', errors, '?king=all')
            run(p2, "(() => { document.getElementById('startBtn').click(); paused = true; PE_KING.devAll(true); return 0 })()"); p2.wait_for_function('started === true', timeout=90000)
            for tag, ident in (('free', 'civ_fra'), ('top', 'royal_fra'), ('eur', 'european_royal')):
                run(p2, "((id) => { PE_KING.wdOpen(); PE_KING.wd.prev = PE_KING.fullLoadout(PE_KING.IDENTITIES[id].loadout); PE_KING.wd.mode = 0; PE_KING.wd.dir = 2; return 0 })", ident)
                p2.wait_for_timeout(2500); p2.screenshot(path=os.path.join(a.out, f'wardrobe_{name}_{tag}.png'))
            c2.close()
        try:
            from PIL import Image
            base = Path(__file__).resolve().parents[1] / 'ios' / 'WebGame' / 'sprites'
            for n in ('gendarme_blue_idle_d2_0', 'knight_blue_idle_d2_0', 'man_at_arms_blue_idle_d2_0', 'monk_blue_idle_d2_0', 'gendarme_blue_walk_d2_0'):
                im = Image.open(base / (n + '.png')).convert('RGBA'); bb = im.getchannel('A').getbbox(); print('MEASURE', n, im.size, 'alpha bbox', bb, 'figure h', bb[3] - bb[1], 'w', bb[2] - bb[0])
        except Exception as e: print('measure failed', e)
        print('errors', errors[:5]); br.close()
main()
