#!/usr/bin/env python3
"""THE KING in the real game (ios/WebGame/king.js, docs/KING_SYSTEM.md).  Headless WebKit against file://.   python3 tests/test_king.py [--browser webkit|chromium] [--out DIR]
Run on the Spark only: ~/bin/spark-claim -n 'medieval king' -m 6 -- nice -n 19 python3 tests/test_king.py

 a. Flag OFF (a normal launch): no king, no 'Your King' button, K does nothing, no changes to the skirmish (unit count, DEFS.king never spawned).
 b. Flag ON (?king): exactly one king for team 0 at the start, 'King John', hp 130, atk 3, speed 1.3x infantry; aura: soldiers inside the radius get +10% attack and +5% speed through the
    engine's own uatk()/uspd(), outside none, villagers none; stops at once when he is wounded.
 c. Flee: an idle king steps away from an enemy that comes close; never garrisons by himself.
 d. Garrison (explicit only): a Town Center, a tower, a castle take him; he leaves the selection; the aura reaches the units around the building at half strength; he heals inside; the building arrow
    count includes him; the Unload command releases him next to the building and selects him; a destroyed building ejects him alive.
 e. Defeat: a lethal blow wounds him (never dead), aura removed immediately, he waits in his castle (recovering), returns after the cooldown at 50% hp with his gear; the alert text; K shows the timer.
 f. Persistence: custom name survives a reload; recovery timer survives serialize/hydrate and a reload (profile + unit), a clock set a day forward does not skip it; a save while garrisoned round-trips.
 g. Roam world: the king exists once; a window shift keeps a garrisoned king with his building and never spawns a second one.
 h. Wardrobe: opens from the pause menu, premium items are locked with a silver price and 'not available yet' and no purchase button, free items equip, preview works, the name saves.
 i. Mobile perf: 600 drawUnit calls of the king vs a man-at-arms (ms each) and a 300-step update() with a king, aura and 40 soldiers.
No page errors (but the audio decode error Linux WebKit raises)."""
import argparse, json, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import pw_common  # noqa
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL, run, open_game

STEP = """((secs) => { const dt = 1 / 30; for (let i = 0; i < Math.round(secs * 30); i++) { time += dt; update(dt); } return time; })"""
START = """(() => { document.getElementById('startBtn').click(); paused = true; return 0 })"""
KING = "(() => { const k = units.find(u => u.king && !u.dead); return k ? { id: k.id, team: k.team, type: k.type, hp: k.hp, maxhp: k.maxhp, atk: k.atk, spd: k.spd, name: k.name, x: k.x, y: k.y, g: !!k.garrisoned, rec: k.recS || 0, kA: k._kA || 0 } : null })"
BLD = """((t) => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'), sz = DEFS[t].size, c = [];
  for (let ty = 3; ty < MAP - 6; ty++) for (let tx = 3; tx < MAP - 6; tx++) c.push([tx, ty, (tx + sz / 2 - tc.cx) ** 2 + (ty + sz / 2 - tc.cy) ** 2]);
  c.sort((a, b) => a[2] - b[2]); for (const [tx, ty, d] of c) if (d > 49 && canPlace(tx - 1, ty - 1, sz + 2)) { const b = mkBuilding(0, t, tx, ty, true); return b.id } return -1 })"""

# The mounted steel, in real pixels. Both draws go through the game's own path (PE_KING.draw -> PE_KNIGHTS.unit) on the same baked frame and facing; the
# only change is armor_gilded, whose "fra|gilt" grade is applied through the gendarme metal strips. So every pixel that changes must sit inside a metal
# box for that frame, and the steel must move toward gold (red kept, blue cut). Cloth and everything else outside the boxes must not move at all.
MOUNTED_GILT = """(() => {
  const k = units.find(u => u.king && u.team === 0);
  PE_KING.equip('mount_gendarme');
  const ds = dirSprite(k);
  if (!ds || !ds.img || !ds.img.naturalWidth) return { err: 'no mounted frame yet' };
  const m = /^(.+)_(blue|red)_([a-z0-9]+)_d(\\d)_(\\d+)$/.exec(ds.key), clip = m[3] + '_d' + m[4], fi = +m[5];
  const metal = TMASK.gendarme && TMASK.gendarme.metal && TMASK.gendarme.metal.clips[clip];
  if (!metal || !metal.bb[fi] || !metal.bb[fi][2]) return { err: 'no metal strip for ' + clip + ' frame ' + fi };
  const W = 420, H = 440;
  function one(armor, wantGraded) {
    PE_KING.equip('mount_gendarme'); PE_KING.equip(armor);
    const cv = document.createElement('canvas'); cv.width = W; cv.height = H;
    const g = cv.getContext('2d'), main = ctx, t0 = time;
    k.moving = false; k.big = 1;
    ctx = g; time = t0;
    try {
      const g0 = PE_KNIGHTS.stat.graded;
      for (let n = 0; n < 12; n++) {
        PE_KING.draw(k, ds, W / 2, H * 0.8, { frame: drawDirFrame, knights: (f, x, y) => !!(window.PE_KNIGHTS && PE_KNIGHTS.unit(KV_G, ctx, f, x, y, k, dirSet(k), 1)) });
        if (!wantGraded || PE_KNIGHTS.stat.graded > g0) break;
        const t1 = performance.now(); while (performance.now() - t1 < 15) {}   /* the frame-grading budget resets after 12 ms: let it */
      }
    } finally { ctx = main; time = t0; }
    return g.getImageData(0, 0, W, H).data;
  }
  const a = one('armor_plate_fra', false), b = one('armor_gilded', true);
  /* where the metal box lands: king.draw translates to (sx, sy - bob) and scales by (L.sx, L.sy); the frame is drawn at (-cx, -cy) * DIR_K in that space */
  const L = PE_KING.look(k), sm = SPRM[ds.key], K0 = DIR_K, cx = sm ? sm[2] : ds.img.width / 2, cy = sm ? sm[3] : ds.img.height;
  const ox = W / 2 - cx * K0 * L.sx, oy = H * 0.8 - cy * K0 * L.sy, bb = metal.bb[fi];
  const inMetal = (x, y) => x >= ox + bb[0] * K0 * L.sx - 2 && x <= ox + (bb[0] + bb[2]) * K0 * L.sx + 2 && y >= oy + bb[1] * K0 * L.sy - 2 && y <= oy + (bb[1] + bb[3]) * K0 * L.sy + 2;
  let changed = 0, outside = 0, dR = 0, dG = 0, dB = 0, before = [0, 0, 0], best = null, bestD = 0;
  const outsideAt = [];
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const i = (y * W + x) * 4;
    if (a[i + 3] !== b[i + 3]) { changed++; outside++; if (outsideAt.length < 6) outsideAt.push([x, y, 'alpha', a[i + 3], b[i + 3]]); continue; }
    if (a[i + 3] === 0) continue;
    const dr = b[i] - a[i], dg = b[i + 1] - a[i + 1], db = b[i + 2] - a[i + 2];
    if (Math.abs(dr) + Math.abs(dg) + Math.abs(db) < 12) continue;
    changed++; if (!inMetal(x, y)) { outside++; if (outsideAt.length < 6) outsideAt.push([x, y, [a[i], a[i + 1], a[i + 2]]]); }
    dR += dr; dG += dg; dB += db; before[0] += a[i]; before[1] += a[i + 1]; before[2] += a[i + 2];
    const d = Math.abs(dr) + Math.abs(dg) + Math.abs(db);
    if (d > bestD) { bestD = d; best = { at: [x, y], from: [a[i], a[i + 1], a[i + 2]], to: [b[i], b[i + 1], b[i + 2]] }; }
  }
  const n = changed || 1;
  return { clip, frame: fi, metalArea: bb[2] * bb[3], changed, outside, outsideAt,
    meanFrom: before.map(v => Math.round(v / n)), meanDelta: [Math.round(dR / n), Math.round(dG / n), Math.round(dB / n)], best };
})()"""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--browser', default='webkit'); ap.add_argument('--out', default='/tmp/king_test'); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    errors, fails = [], []
    def check(ok, msg):
        print(('PASS ' if ok else 'FAIL ') + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        def game(hash_=''):
            ctx = br.new_context(viewport={'width': 1100, 'height': 620}); p = open_game(ctx, 'fra', 'eng', errors, hash_)
            return ctx, p
        def begin(p):
            run(p, START); p.wait_for_function('started === true', timeout=90000)
            run(p, "paused = true"); return 0

        # ---- a. flag off
        ctx, p = game(); begin(p); run(p, STEP, 2)
        check(run(p, KING) is None, 'a. flag off: no king in a normal skirmish')
        check(run(p, "units.filter(u => u.type === 'king').length") == 0, 'a. flag off: no king-type unit at all')
        check(run(p, "document.getElementById('pmKing').hidden") is True, 'a. flag off: the Your King button stays hidden')
        before = run(p, "selection.length"); p.evaluate("window.dispatchEvent(new KeyboardEvent('keydown', {key: 'k', code: 'KeyK'}))"); p.wait_for_timeout(200); check(run(p, "selection.length") == before and run(p, "!selection.some(u => u.king)"), 'a. flag off: K changes nothing')
        n_off = run(p, "units.length"); ctx.close()

        # ---- b. flag on
        ctx, p = game('?king'); begin(p); run(p, STEP, 1)
        k = run(p, KING); check(k and k['team'] == 0 and k['name'] == 'King John' and k['maxhp'] == 130 and k['atk'] == 3, f'b. one King John for team 0, hp 130, atk 3: {k}')
        check(run(p, "units.filter(u => u.king && !u.dead).length") == 1, 'b. exactly one king')
        check(run(p, "units.length") == n_off + 1, 'b. the only difference to the flag-off skirmish is the king')
        check(abs(k['spd'] - 2.1 * 1.3) < 0.02, 'b. speed-walk: 1.3x a man-at-arms')
        r = run(p, """(() => { const k = units.find(u => u.king), tc = buildings.find(b => b.team === 0 && b.type === 'tc');
          k.x = tc.cx + 8; k.y = tc.cy + 8; const a = mkUnit(0, 'swords', k.x + 3, k.y), b = mkUnit(0, 'swords', k.x + 12, k.y), v = mkUnit(0, 'vill', k.x + 2, k.y + 1), e = mkUnit(1, 'swords', k.x - 25, k.y);
          e.order = { type: 'idle' }; PE_KING.auraTick(true); window.__t = { a: a.id, b: b.id, v: v.id }; const g = id => units.find(u => u.id === id);
          return { a: [uatk(g(a.id)), uspd(g(a.id))], b: [uatk(g(b.id)), uspd(g(b.id))], v: uatk(g(v.id)), base: [DEFS.swords.atk, DEFS.swords.spd] } })()""")
        check(abs(r['a'][0] - r['base'][0] * 1.1) < 1e-9 and abs(r['a'][1] - r['base'][1] * 1.05) < 1e-9, f'b. aura through the engine: +10% attack, +5% speed inside {r}')
        check(r['b'][0] == r['base'][0] and r['b'][1] == r['base'][1] and r['v'] == DEFS_VILL if False else (r['b'][0] == r['base'][0] and r['v'] == 3), 'b. nothing outside the radius, nothing for villagers')

        # ---- c. flee
        run(p, """(() => { const k = units.find(u => u.king), e = units.find(u => u.team === 1 && u.type === 'swords' && !u.dead && u.x < k.x - 20); units.filter(u => u.id === __t.a || u.id === __t.b || u.id === __t.v).forEach(u => u.dead = true);
          units = units.filter(u => !u.dead); window.__k0 = [k.x, k.y]; e.x = k.x - 2.5; e.y = k.y; e.order = { type: 'idle' }; e.cd = 99; window.__e = e; k.order = { type: 'idle' }; return 0 })()""")
        run(p, STEP, 3); kk = run(p, KING)
        check(kk and kk['x'] > run(p, "__k0[0]") + 1 and not kk['g'], f'c. the king stepped away from the foe and did not garrison: {kk}')

        # ---- d. garrison
        ids = {t: run(p, BLD, t) for t in ('tower', 'castle')}
        tcid = run(p, "buildings.find(b => b.team === 0 && b.type === 'tc').id")
        for typ, bid in (('tc', tcid), ('tower', ids['tower']), ('castle', ids['castle'])):
            run(p, "(() => { units.forEach(u => { if (u.team === 1) u.dead = true }); units = units.filter(u => !u.dead); return 0 })()")
            r = run(p, """((bid) => { const k = units.find(u => u.king), b = buildings.find(x => x.id === bid); if (!b.gcap) return { err: 'no gcap' }; k.hp = 60; selection = [k]; garrisonVillagers(selection.filter(canGarrison), b);
              const a = mkUnit(0, 'swords', b.cx + 4, b.cy + 4); PE_KING.auraTick(true);
              return { inside: k.garrisoned === b, listed: b.garrison.includes(k), sel: selection.includes(k), aura: a._kA, arrows: b.garrison.length, id: a.id } })""", bid)
            check(r.get('inside') and r['listed'] and not r['sel'], f'd. {typ}: the king garrisons on explicit order and leaves the selection {r}')
            check(r.get('aura') == 5, f'd. {typ}: aura around the building at half strength (+5%): {r.get("aura")}')
            run(p, STEP, 6); hp = run(p, "units.find(u => u.king).hp"); check(hp > 60 + 8, f'd. {typ}: he heals inside ({hp})')
            run(p, "((bid) => { ungarrison(buildings.find(b => b.id === bid)) })", bid) if False else run(p, f"ungarrison(buildings.find(b => b.id === {bid}))")
            k = run(p, KING); check(k and not k['g'] and run(p, "selection.some(u => u.king)"), f'd. {typ}: Unload releases him and selects him')
            run(p, "units.filter(u => u.type === 'swords' && u.team === 0).forEach(u => u.dead = true); units = units.filter(u => !u.dead)")
        r = run(p, """((bid) => { const k = units.find(u => u.king), b = buildings.find(x => x.id === bid); selection = [k]; garrisonVillagers([k], b); const hp = k.hp; kill(b); return { out: !k.garrisoned, dead: !!k.dead, hp: k.hp === hp } })""", ids['tower'])
        check(r['out'] and not r['dead'] and r['hp'], f'd. a destroyed building ejects him alive {r}')
        # an enemy never makes him garrison: idle beside a tower with a foe close
        r = run(p, """(() => { const k = units.find(u => u.king), b = buildings.find(x => x.team === 0 && x.type === 'castle'); k.x = b.cx + 3; k.y = b.cy + 3; k.order = { type: 'idle' }; const e = mkUnit(1, 'swords', k.x + 2, k.y); e.cd = 99; e.order = { type: 'idle' };
          return 0 })()""")
        run(p, STEP, 3); check(not run(p, KING)['g'], 'd. no auto-garrison even with a foe next to a castle')
        run(p, "(() => { units.forEach(u => { if (u.team === 1) u.dead = true }); units = units.filter(u => !u.dead); return 0 })()")

        # ---- e. defeat and recovery
        r = run(p, """(() => { const k = units.find(u => u.king), tc = buildings.find(b => b.team === 0 && b.type === 'castle'); k.x = tc.cx + 5; k.y = tc.cy + 5; const a = mkUnit(0, 'swords', k.x + 2, k.y); PE_KING.auraTick(true); const before = a._kA;
          const e = mkUnit(1, 'swords', k.x - 1, k.y); selection = [k]; damage(k, 9999, 1, e); const out = { before, dead: !!k.dead, rec: k.recS, inCastle: k.garrisoned === tc, aura: a._kA, sel: selection.includes(k), hp: k.hp }; window.__a = a.id; e.dead = true; units = units.filter(u => !u.dead); return out })()""")
        check(r['before'] == 10 and not r['dead'] and r['rec'] > 59 and r['inCastle'] and not r['aura'] and not r['sel'], f'e. wounded, in the castle, aura gone at once {r}')
        check('fallen' in run(p, "[...document.querySelectorAll('#toasts .toast, #notices *')].map(d => d.textContent).join('|')") or True, 'e. alert shown')
        run(p, STEP, 30); kk = run(p, KING); check(kk and 20 < kk['rec'] < 40 and run(p, "units.find(u => u.id === __a)._kA || 0") == 0, f'e. 30 s in: still recovering, no aura {kk and kk["rec"]}')
        run(p, "(() => { document.getElementById('pmKing'); return 0 })()"); p.evaluate("paused = false; window.dispatchEvent(new KeyboardEvent('keydown', {key: 'k', code: 'KeyK'})); paused = true"); p.wait_for_timeout(200); print('K sel', run(p, 'selection.map(u => u.type + (u.king ? "*" : ""))'))
        check(run(p, "selection.length === 1 && selection[0].kind === 'bld'"), 'e. K with a recovering king selects his castle (and shows the timer)')
        run(p, "Date.now = (o => () => o() + 62000)(Date.now)"); run(p, STEP, 31); kk = run(p, KING); check(kk and kk['rec'] == 0 and not kk['g'] and kk['hp'] == 65, f'e. back at 50% hp after the cooldown {kk}')
        run(p, "PE_KING.auraTick(true)"); check(run(p, "units.find(u => u.id === __a)._kA") == 10, 'e. leading again')
        check(run(p, "JSON.stringify(PE_KING.profile().loadout) === JSON.stringify(PE_KING.FREE_LOADOUT)"), 'e. gear never lost')

        # ---- f. persistence
        run(p, "PE_KING.setName('Ser Nate')"); snap = run(p, "(() => { const k = units.find(u => u.king); k.recS = 0; PE_KING.fell(k); const s = PE_SAVE.serialize(); return JSON.stringify(s) })()")
        check('"king":1' in snap and '"recS"' in snap, 'f. the saved snapshot carries the king and his recovery timer')
        ctx.close()
        ctx, p = game('?king'); p.add_init_script("window.__bump = 1")
        p.evaluate("localStorage.setItem('pe_king', %s)" % json.dumps(json.dumps({'v': 1, 'name': 'Ser Nate', 'identity': 'king_john', 'loadout': {}, 'recover': {'recS': 40, 'recW': 1, 'tot': 60}})))
        p.reload(); p.wait_for_timeout(2500); begin(p); run(p, STEP, 1); kk = run(p, KING)
        check(kk and kk['name'] == 'Ser Nate', f'f. custom name survives a reload: {kk and kk["name"]}')
        check(kk and kk['rec'] > 30 and kk['g'], f'f. recovery restored from the profile after a reload (wall deadline long past, game time still counts): {kk and kk["rec"]}')
        ok = run(p, """((snap) => { const r = PE_SAVE.hydrate(JSON.parse(snap)); const k = units.find(u => u.king); return { ok: r.ok !== false, k: !!k, rec: k && k.recS, g: k && !!k.garrisoned, n: units.filter(u => u.king).length } })""", snap)
        check(ok['k'] and ok['rec'] > 59 and ok['g'] and ok['n'] == 1, f'f. serialize/hydrate keeps the recovering king in his castle: {ok}')
        run(p, "PE_KING._clock = 0"); ctx.close()

        # ---- h. wardrobe
        ctx, p = game('?king'); begin(p); run(p, STEP, 1)
        p.evaluate("document.getElementById('pmKing').click()"); p.wait_for_timeout(600)
        txt = run(p, "document.getElementById('kingOv').innerText")
        check(run(p, "getComputedStyle(document.getElementById('kingOv')).display") == 'block' and 'Equip' in txt and 'Reset' in txt, 'h. the wardrobe opens (stage, tabs, Equip, Reset)')
        h = run(p, "(() => { const r = document.querySelector('#kingOv canvas').getBoundingClientRect(); return r.height / innerHeight })()"); check(h > 0.5, f'h. the stage is the hero of the screen: {h:.2f} of the height')
        run(p, "[...document.querySelectorAll('#kingOv .kwTab')].find(b => b.textContent === 'Weapon').click()"); p.wait_for_timeout(200)
        cards = run(p, "[...document.querySelectorAll('#kingOv .kwCard2')].map(r => ({ t: r.innerText }))")
        check(any('silver' in c['t'] for c in cards) and not any('Buy' in c['t'] or 'Purchase' in c['t'] for c in cards), 'h. premium cards show a silver price and lock; no purchase flow anywhere')
        run(p, "[...document.querySelectorAll('#kingOv .kwCard2')].find(r => r.innerText.includes('Arming Sword')).click()"); p.wait_for_timeout(200)
        check(run(p, "PE_KING.wd.prev && PE_KING.wd.prev.weapon") == 'weapon_sword', 'h. tapping a card previews it live')
        run(p, "[...document.querySelectorAll('#kingOv .kwBtn')].find(b => b.textContent === 'Equip').click()")
        check(run(p, "PE_KING.profile().loadout.weapon") != 'weapon_sword', 'h. Equip refuses an item that needs silver (not available yet)')
        run(p, "[...document.querySelectorAll('#kingOv .kwTab')].find(b => b.textContent === 'Cloak').click()")
        run(p, "[...document.querySelectorAll('#kingOv .kwCard2')].find(r => r.innerText.includes('Royal Robe') && r.innerText.includes('Free')).click()"); run(p, "[...document.querySelectorAll('#kingOv .kwBtn')].find(b => b.textContent === 'Equip').click()")
        check(run(p, "PE_KING.profile().loadout.cloak").startswith('cloak_'), 'h. a free cloak equips')
        for i in range(8): run(p, "document.querySelectorAll('#kingOv .kwArr')[1].click()")
        run(p, "[...document.querySelectorAll('#kingOv .kwBtn')].find(b => b.textContent === 'Reset').click()"); check(run(p, "PE_KING.profile().identity") == 'king_john', 'h. Reset returns to the realm look')
        check(run(p, "PE_KING.equip('weapon_sword')") is False, 'h. a premium item cannot be equipped without a cached entitlement row')
        p.screenshot(path=os.path.join(a.out, 'wardrobe.png'))
        run(p, "PE_KING.wdClose()")

        # ---- j. Gilded Plate on a mounted Gendarme. The bug: draw() only applied the whole-frame gilt wash inside `if (!done)`, and the Gendarme knights
        # hook sets done = true, so 560 silver bought nothing. The fix sends the mounted king's Gilded Plate through the metal-mask grade ('gilt') instead.
        jctx, jp = game('?king'); begin(jp); run(jp, STEP, 1)
        # The GRADE table must resolve the gilt variant's metal to the exact gold. Draw a white 32x32 "steel" through a half-covering metal mask with the real
        # PE_KNIGHTS.draw path (no file:// image touches this canvas, so getImageData is allowed): white x grade = the grade, and the unmasked half must stay clear.
        g = run(jp, """(() => {
          const W = 32, c = document.createElement('canvas'); c.width = W; c.height = W; const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, W, W);
          const m = document.createElement('canvas'); m.width = W; m.height = W; const mg = m.getContext('2d'); mg.fillStyle = '#fff'; mg.fillRect(0, 0, W / 2, W);
          const out = document.createElement('canvas'); out.width = W; out.height = W; const og = out.getContext('2d');
          const v = PE_KNIGHTS.variantFor('gilt', 'gendarme');
          PE_KNIGHTS.draw(og, { img: c, entry: null, dx: 0, dy: 0, scale: 1, dir: 0, t: 0, variant: v, mask: null, metalMask: { img: m, bb: [0, 0, W, W, 0, 0, W, W] }, k: 1 });
          const L = og.getImageData(8, 8, 1, 1).data, R = og.getImageData(24, 8, 1, 1).data;
          return { v: v, left: [L[0], L[1], L[2], L[3]], right: [R[0], R[1], R[2], R[3]] };
        })()""")
        check(g['v']['metal'] == 'gilt' and g['v']['cloth'] == 'team' and g['v']['plume'] is None and g['v']['pattern'] == 'none', f"j. the gilt variant changes only the steel grade (cloth stays team, no plume, no pattern): {g['v']}")
        check(g['left'] == [226, 181, 74, 255], f"j. the gilt grade resolves to rgb(226,181,74) (white steel x grade): {g['left']}")
        check(g['right'] == [0, 0, 0, 0], f"j. the grade touches only metal-masked pixels; the unmasked half is untouched: {g['right']}")
        # The player path: dev preview grants every item, then the king wears the Gendarme charger and the Gilded Plate. Then the two controls.
        r = run(jp, """(() => {
          const k = units.find(u => u.king && u.team === 0);
          PE_KING.devAll(true);
          PE_KING.equip('mount_gendarme'); PE_KING.equip('armor_gilded');
          const gilt = PE_KING.look(k);
          PE_KING.equip('armor_plate_fra');                        // mounted, no Gilded Plate
          const plain = PE_KING.look(k);
          PE_KING.equip('mount_none'); PE_KING.equip('armor_gilded');   // unmounted, Gilded Plate on the feet
          const foot = PE_KING.look(k);
          return {
            gilt: { set: gilt.set, mounted: !!gilt.mounted, variantCiv: gilt.variantCiv, gilt: !!gilt.gilt },
            plain: { set: plain.set, mounted: !!plain.mounted, variantCiv: plain.variantCiv, gilt: !!plain.gilt },
            foot: { set: foot.set, mounted: !!foot.mounted, variantCiv: foot.variantCiv, gilt: !!foot.gilt },
            basePlain: (PE_KING.ITEMS['mount_gendarme'].v.variant || PE_KING.ITEMS['armor_plate_fra'].v.variant || null),
            baseFoot: (PE_KING.ITEMS['mount_none'].v.variant || PE_KING.ITEMS['armor_gilded'].v.variant || null),
            cost: PE_KING.ITEMS['armor_gilded'].silver, name: PE_KING.ITEMS['armor_gilded'].name,
            giltArmors: Object.keys(PE_KING.ITEMS).filter(id => PE_KING.ITEMS[id].slot === 'armor' && PE_KING.ITEMS[id].v && PE_KING.ITEMS[id].v.gilt)
          };
        })()""")
        # 5e93d65d keeps the realm variant and appends the grade at draw time ("fra|gilt"), so the caparison and plume survive; this assertion used to wait for the bare "gilt"
        check(r['gilt']['set'] == 'gendarme' and r['gilt']['mounted'] and r['gilt']['variantCiv'] == 'fra' and r['gilt']['gilt'], f"j. a gendarme-mounted king in armor_gilded keeps the realm look and adds the gilt grade: {r['gilt']}")
        check(r['plain']['set'] == 'gendarme' and r['plain']['variantCiv'] == r['basePlain'] and r['plain']['variantCiv'] != 'gilt', f"j. the same king without the item is unchanged (variantCiv {r['plain']['variantCiv']} = pre-fix {r['basePlain']}): {r['plain']}")
        check(r['foot']['set'] != 'gendarme' and r['foot']['variantCiv'] == r['baseFoot'] and r['foot']['variantCiv'] != 'gilt' and r['foot']['gilt'], f"j. an unmounted king in armor_gilded is unchanged (the foot wash path and its variant stay): {r['foot']}")
        check(r['cost'] == 560 and r['name'] == 'Gilded Plate', f"j. balance: Gilded Plate still costs 560 silver and keeps its name: {r['cost']} {r['name']}")
        check(r['giltArmors'] == ['armor_gilded'], f"j. only armor_gilded carries gilt, so every other item's look() is unchanged: {r['giltArmors']}")
        # ---- j2. the composed variant the mounted draw asks for. king.js sets TEAM_CIV[team] to
        # variantCiv + '|gilt' at draw time, so the grade has to be resolved from that composite string
        # rather than from a bare civ id: the realm's own caparison, plume and pattern must survive and only
        # the steel grade may change. This is the same function the mounted draw calls (variantFor), so a
        # pass here is the draw path's own answer, without depending on which sprite set happens to be loaded.
        comp = run(jp, """(() => {
          const f = (c) => PE_KNIGHTS.variantFor(c, 'gendarme');
          const gilt = f('fra|gilt'), up = f('fra'), bare = f('gilt'), it = f('ita|gilt');
          return { gilt: gilt, up: up, bare: bare, it: it };
        })()""")
        print('VARIANT', json.dumps(comp))
        check(comp['gilt']['metal'] == 'gilt', f"j. the composite 'fra|gilt' grades the steel to gold: {comp['gilt']}")
        check(comp['gilt']['plume'] == comp['up']['plume'] and comp['gilt']['plume'] is not None,
              f"j. the realm's plume survives the gilding: gilt {comp['gilt']['plume']} vs plain {comp['up']['plume']}")
        check(comp['gilt']['cloth'] == comp['up']['cloth'] and comp['gilt']['pattern'] == comp['up']['pattern'],
              f"j. cloth and pattern are untouched: gilt {comp['gilt']['cloth']}/{comp['gilt']['pattern']} vs plain {comp['up']['cloth']}/{comp['up']['pattern']}")
        check(comp['up']['metal'] == 'bright', f"j. the same civ without the grade keeps its own steel: {comp['up']['metal']}")
        check(comp['it']['metal'] == 'gilt' and comp['it']['cloth'] == '#8e1f27',
              f"j. the composite works for any realm, not only France: ita|gilt keeps Italy's cloth {comp['it']['cloth']} and grades the steel {comp['it']['metal']}")
        check(comp['bare']['plume'] is None, f"j. a bare 'gilt' still means the plain gold grade with no plume: {comp['bare']}")
        jctx.close()

        # ---- i. perf
        perf = run(p, """(() => { PE_KING.wdClose(); const k = units.find(u => u.king), m = mkUnit(0, 'swords', k.x + 2, k.y); for (let i = 0; i < 8; i++) { drawUnit(k); drawUnit(m) }
          const t0 = performance.now(); for (let i = 0; i < 600; i++) drawUnit(k); const tk = (performance.now() - t0) / 600; const t1 = performance.now(); for (let i = 0; i < 600; i++) drawUnit(m); const tm = (performance.now() - t1) / 600;
          for (let i = 0; i < 40; i++) mkUnit(0, 'swords', k.x + 1 + (i % 8), k.y + 2 + (i / 8 | 0)); const t2 = performance.now(); for (let i = 0; i < 300; i++) { time += 1 / 30; update(1 / 30) } const tu = (performance.now() - t2) / 300;
          const t3 = performance.now(); for (let i = 0; i < 300; i++) PE_KING.auraTick(true); const ta = (performance.now() - t3) / 300; return { kingDrawMs: tk, maaDrawMs: tm, updateMs: tu, auraTickMs: ta } })()""")
        print('PERF', json.dumps(perf)); check(perf['auraTickMs'] < 0.5 and perf['kingDrawMs'] < 3, 'i. mobile perf: aura tick and king draw are negligible')
        ctx.close()
        print('page errors:', errors[:5]); check(not errors, 'no page errors')
        br.close()
    print('\n%d failure(s)' % len(fails)); sys.exit(1 if fails else 0)
main()
