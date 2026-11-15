"""Castle Age store-trailer scenes for capture_ca.py (landscape 956x440 @3x or 960x443 @2x, skirmish, HUD hidden).
France (team 0, blue, crossbowmen) against England (team 1, red, longbowmen), both in the Castle Age (III).
Screen x follows (tx - ty) and screen y follows (tx + ty): blue stands at the left (small tx - ty), red at the right.
All staging is plain game state set from the page's JS; no art is replaced. Damage numbers are dropped by the capture.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scenes as _S
from scenes import SCENES, CLEAR

_S.COMMON_JS += r"""
// a formation: n units of a type in `cols` ranks facing screen-right (dir 1) or screen-left (-1); (cx,cy) is the centre
window.__fm = (team, type, n, cx, cy, cols, sp, dir = 1) => { const out = [], s2 = Math.SQRT1_2;
  const rows = Math.ceil(n / cols);
  for (let i = 0; i < n; i++) { const c = i % cols, r = Math.floor(i / cols);
    const lat = (r - (rows - 1) / 2) * sp, dep = -(c - (cols - 1) / 2) * sp * dir;   // lat along (1,1) = screen vertical, dep along (1,-1)
    const x = cx + (lat + dep) * s2 + (Math.random() - .5) * .18, y = cy + (lat - dep) * s2 + (Math.random() - .5) * .18;
    out.push(mkUnit(team, type, x, y)); } return out; };
window.__toward = (list, tx, ty) => list.forEach(u => { u.order = { type: 'amove', x: tx + (Math.random() - .5) * 2, y: ty + (Math.random() - .5) * 2, tgt: null }; u.path = null; u.nT = 0; setPath(u, u.order.x, u.order.y); });
window.__hitgate = (list, b) => list.forEach(u => { u.order = { type: 'attack', target: b }; u.path = null; u.nT = 0; });
// screen-offset helpers: one unit of s is one unit of (tx - ty) = 32*zoom px across, one of t is one of (tx + ty) = 16*zoom px down
window.__PS = (s, t) => [26 + (s + t) / 2, 30 + (t - s) / 2];
window.__fs = (team, type, n, s, t, cols, sp, dir = 1) => { const p = __PS(s, t); return __fm(team, type, n, p[0], p[1], cols, sp, dir); };
window.__toS = (list, s, t) => { const p = __PS(s, t); __toward(list, p[0], p[1]); };
window.__lookS = (s, t, z) => { const p = __PS(s, t); __look(p[0], p[1], z); };
window.__noFlash = b => { const d0 = damage; damage = (t, ...a) => { const r = d0(t, ...a); if (t === b) t.flash = Math.min(t.flash || 0, 0.035); return r; }; };
"""

NOFX = r"""
class __NoPush extends Array { push() { return this.length; } }
texts = new __NoPush();
bleed = function () {}; addStain = function () {};
"""
CIVS = "setCivs('fra','eng'); AGE[0] = AGE[1] = 3;\n"
BASE = CLEAR + CIVS + NOFX + "__clearAnimals(5, 15, 45, 45);\nfor (const r of resources) if (r.kind === 'gold' || r.kind === 'stone') deplete(r); resources = resources.filter(r => !r.dead);\n"

STAGE = "DEFS.mangonel.cdr = 2.4; DEFS.cannon.cdr = 3.2;\n"   # staging: siege reloads sped up so a short shot shows several firings
SCENES.update({
    # 1. hook: blue Mounted Knights charge across the grass into a red line (fixed camera: they cross the frame)
    "ca_charge": dict(dur=5.5, warm=1.0, setup=BASE + r"""
        window.__K = __fs(0,'knight',18,-11,0,3,1.15,1);
        window.__R = __fs(1,'swords',14,3.5,0,2,1.0,-1).concat(__fs(1,'archer',10,7,0,2,1.0,-1));
        __R.forEach(u => { u.hp = u.maxhp = 100; });
        0;""",
        after_warm="__toS(__K, 5, 0);",
        cam="__lookS(0.5, 0, __lerp(2.0, 2.2, f/5.5))"),
    # 1b. the same charge, tracked close from the front-left as it hits
    "ca_charge2": dict(dur=5, warm=1.0, setup=BASE + r"""
        window.__K = __fs(0,'knight',14,-9,0,3,1.2,1);
        window.__R = __fs(1,'swords',12,3,0,2,1.0,-1).concat(__fs(1,'pike',8,5.5,0,2,1.0,-1));
        0;""",
        after_warm="__toS(__K, 4, 0);",
        cam="__track(f, __K, __lerp(2.4, 2.7, f/5), 1.6, -1.6, 0.14)"),
    # 2. volley: longbowmen and crossbowmen loose across the field over their pike lines
    "ca_volley": dict(dur=7, warm=0.8, setup=BASE + r"""
        { const r0 = urng; urng = u => (u && u.type === 'archer') ? 10.5 : r0(u); }
        window.__X = __fs(0,'archer',24,-6.0,0,4,0.9,1);
        window.__P = __fs(0,'pike',12,-1.8,0,2,1.0,1);
        window.__E = __fs(1,'archer',24,6.0,0,4,0.9,-1);
        window.__RP = __fs(1,'pike',12,1.8,0,2,1.0,-1);
        __X.concat(__E).forEach(u => { u.acq = 10.5; });
        __P.concat(__RP).forEach(u => { u.hp = u.maxhp = 900; });
        0;""",
        cam="__lookS(__lerp(-0.3, 0.3, __ease(f/7)), 0, __lerp(1.8, 1.95, f/7))"),
    # 2b. close on the longbow line
    "ca_longbow": dict(dur=5, warm=1.0, setup=BASE + r"""
        { const r0 = urng; urng = u => (u && u.type === 'archer') ? 10.5 : r0(u); }
        window.__E = __fs(1,'archer',24,5.0,0,4,0.95,-1);
        window.__P = __fs(0,'pike',12,-6.0,0,2,1.0,1);
        __E.forEach(u => { u.acq = 10.5; });
        __P.forEach(u => { u.hp = u.maxhp = 900; });
        0;""",
        after_warm="__toS(__P, -3, 0);",
        cam="__lookS(__lerp(2.6, 1.6, __ease(f/5)), 0, __lerp(2.6, 2.9, f/5))"),
    # 3. ram on the gate, a red keep behind the wall
    "ca_ram": dict(dur=8, warm=0.5, setup=BASE + r"""
        for (let x = 16; x <= 34; x++) { if (x === 25) continue; const b = mkBuilding(1,'stonewall',x,28,true); completeB(b); }
        window.__gate = mkBuilding(1,'gate',25,28,true); completeB(__gate); __noFlash(__gate);
        window.__cas = mkBuilding(1,'castle',23,21,true); completeB(__cas);
        window.__tw = __place(1,'tower',31,25,true);
        window.__RA = __fm(1,'archer',8,26.0,25.5,4,0.9,1);
        window.__M = [mkUnit(0,'ram',24.2,31.8), mkUnit(0,'ram',26.4,33.0)];
        window.__BS = __fm(0,'pike',8,22.5,38.5,4,0.9,1);
        __hitgate(__M, __gate);
        __M.forEach(u => { u.hp = u.maxhp = 2000; });
        0;""",
        events=[(2.5, "__gate.hp = Math.min(__gate.hp, __gate.maxhp * 0.5);"), (4.4, "__gate.hp = Math.min(__gate.hp, 30);")],
        cam="__pan(f, 8, [25.0,29.5,2.0], [25.0,29.0,2.25])"),
    # 4. mangonels and bombards against a red keep
    "ca_siege": dict(dur=8, warm=0.8, setup=BASE + STAGE + r"""
        { const p = __PS(7, -2); window.__cas = mkBuilding(1,'castle',Math.round(p[0] - 2.5),Math.round(p[1] - 2.5),true); completeB(__cas); }
        { const p = __PS(2.5, 1); window.__tw = mkBuilding(1,'tower',Math.round(p[0]),Math.round(p[1]),true); completeB(__tw); }
        window.__M = __fs(0,'mangonel',4,-3.5,1,1,1.8,1);
        window.__C = __fs(0,'cannon',3,-6.5,1,1,1.8,1);
        __noFlash(__tw); __noFlash(__cas);
        __M.forEach(u => { u.order = { type: 'attack', target: __tw }; u.path = null; u.nT = 0; });
        __C.forEach(u => { u.order = { type: 'attack', target: __cas }; u.path = null; u.nT = 0; });
        0;""",
        events=[(3.5, "__tw.hp = Math.min(__tw.hp, __tw.maxhp * 0.3);")],
        cam="__lookS(__lerp(0.2, 1.0, __ease(f/8)), -0.5, __lerp(2.0, 2.2, f/8))"),
    # 4b. the siege crews, close
    "ca_siege2": dict(dur=6, warm=0.8, setup=BASE + STAGE + r"""
        { const p = __PS(7, -2); window.__cas = mkBuilding(1,'castle',Math.round(p[0] - 2.5),Math.round(p[1] - 2.5),true); completeB(__cas); }
        { const p = __PS(2.5, 1); window.__tw = mkBuilding(1,'tower',Math.round(p[0]),Math.round(p[1]),true); completeB(__tw); }
        window.__M = __fs(0,'mangonel',3,-3.5,1,1,1.9,1);
        window.__C = __fs(0,'cannon',3,-6.5,1,1,1.9,1);
        __noFlash(__tw); __noFlash(__cas);
        __M.forEach(u => { u.order = { type: 'attack', target: __tw }; u.path = null; u.nT = 0; });
        __C.forEach(u => { u.order = { type: 'attack', target: __cas }; u.path = null; u.nT = 0; });
        0;""",
        cam="__lookS(__lerp(-3.8, -1.8, __ease(f/6)), 0.5, __lerp(3.2, 3.0, f/6))"),
    # 5. pitched battle: everything
    "ca_battle": dict(dur=9, warm=0.6, setup=BASE + r"""
        { const p = __PS(11, -5); window.__cas = mkBuilding(1,'castle',Math.round(p[0] - 2.5),Math.round(p[1] - 2.5),true); completeB(__cas); }
        window.__B = __fs(0,'pike',12,-4,0,2,1.0,1).concat(__fs(0,'swords',10,-6.5,0,2,1.0,1));
        window.__BX = __fs(0,'archer',14,-9,0,2,1.0,1);
        window.__BK = __fs(0,'knight',10,-11,0,2,1.1,1);
        window.__R = __fs(1,'swords',12,4,0,2,1.0,-1).concat(__fs(1,'pike',8,6,0,2,1.0,-1));
        window.__RA = __fs(1,'archer',14,9,0,2,1.0,-1);
        window.__RK = __fs(1,'knight',8,12,0,2,1.1,-1);
        0;""",
        after_warm="__toS(__B, 5, 0); __toS(__BX, 0, 0); __toS(__BK, 3, 3); __toS(__R, -4, 0); __toS(__RK, -3, -3);",
        cam="__lookS(__lerp(-1, 1, __ease(f/9)), 0, __lerp(1.6, 1.85, f/9))"),
    # 5b. the assault on a red castle: knights and pikemen at its curtain wall, longbowmen on the field
    "ca_battle2": dict(dur=5, warm=0.8, setup=BASE + r"""
        { const p = __PS(7, -3); window.__cas = mkBuilding(1,'castle',Math.round(p[0] - 2.5),Math.round(p[1] - 2.5),true); completeB(__cas); }
        window.__RA = __fs(1,'archer',14,3.5,1.5,2,1.0,-1);
        window.__RS = __fs(1,'swords',8,2.0,0.5,2,1.0,-1);
        window.__BK = __fs(0,'knight',12,-7,0,3,1.15,1);
        window.__BP = __fs(0,'pike',10,-9,0,2,1.0,1);
        __RA.forEach(u => { u.acq = 9; u.hp = u.maxhp = 120; });
        0;""",
        after_warm="__toS(__BK, 3, 0); __toS(__BP, 2, 0);",
        cam="__lookS(__lerp(-0.5, 2.0, __ease(f/5)), 0, __lerp(2.0, 2.3, f/5))"),
    # stills-only: the player's base with a castle, stable and siege workshop
    "ca_base": dict(dur=4, warm=2.0, hud=True, setup=BASE + r"""
        window.__tc = __place(0,'tc',24,26,true);
        __place(0,'castle',28,22,true); __place(0,'stable',20,29,true); __place(0,'siege',29,29,true); __place(0,'barracks',15,26,true);
        [[19,22],[22,21],[16,31],[33,26]].map(p => __place(0,'house',p[0],p[1],true));
        const farms = [[22,32],[25,33]].map(p => __place(0,'farm',p[0],p[1],true)); __farmers(farms);
        __place(0,'tower',33,31,true);
        __fm(0,'knight',6,21.5,34.0,3,1.0,1); __fm(0,'pike',6,26.5,30.5,3,0.9,1); __fm(0,'archer',6,17,34,3,0.9,1);
        __fm(0,'mangonel',1,31.5,33.5,1,1.0,1); __fm(0,'ram',1,29.5,35.5,1,1.0,1);
        0;""",
        cam="__lookS(0, 0, 1.55)"),
    # stills-only: companies marching under their standards
    "ca_banners": dict(dur=6, warm=0.6, setup=BASE + r"""
        const a = __fs(0,'knight',12,-9,-4,3,1.0,1), b = __fs(0,'pike',12,-9,0,3,0.9,1), c = __fs(0,'archer',12,-9,5,3,0.9,1);
        window.__A = a.concat(b, c); __toS(a, 6, -4); __toS(b, 6, 0); __toS(c, 6, 5);
        0;""",
        cam="__lookS(__lerp(-3, 2, f/6), 0, 1.9)"),
})
