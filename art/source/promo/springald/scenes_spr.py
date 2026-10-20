"""Gameplay scenes for the springald Short, added to ../scenes.py's SCENES (skirmish only): Scotland (team 0, the player,
blue) in the Castle Age with a battery of twenty Springalds against the Franceis (team 1, red against Scotland; their Castle
Age archers are Crossbowmen, range 6.5, so the battery's 7 out-reaches them) massed in front of their Town Center.
HUD hidden. One setup, filmed by several cameras (the seeded Math.random replays the same fight on every take):
  spr_wide   the battery opens up on the crossbow blob, the blob charges it and melts
  spr_bat    close behind the battery: the engines loosing, the crossbowmen shooting back
  spr_blob   close on the blob as the bolts tear through it
  spr_tc     after the blob, the battery rolls on and turns on the Town Center until it falls
Capture (Spark): capture_spr.py SCENE OUTDIR [--still] --game ~/medieval/promo_springald/ios/WebGame
Dry run (no frames): sim_spr.py SCENE [SECONDS]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scenes import SCENES, CLEAR

# Portrait frame: screen y follows (tx + ty), screen x (tx - ty). U = up the screen, L = across it.
GEO = r"""
window.__P = Object.assign({S: 20, X: 30, xatk: null, xhp: 30, tcf: 1, tcd: 5.2, goAt: 2.0, R1: 7.4, R2: 8.5, sp1: 48, sp2: 40}, window.__P || {});
window.__U = [-Math.SQRT1_2, -Math.SQRT1_2]; window.__L = [Math.SQRT1_2, -Math.SQRT1_2];
window.__at = (o, up, across) => [o[0] + __U[0] * up + __L[0] * across, o[1] + __U[1] * up + __L[1] * across];
// ranks square to the camera: cols across the screen, rows going back (back = +1: down the screen, -1: up it)
window.__rank = (team, type, n, c, cols, sp, back) => { const out = [];
  for (let i = 0; i < n; i++) { const k = i % cols, r = Math.floor(i / cols);
    const p = __at(c, -back * r * sp, (k - (cols - 1) / 2) * sp + (r % 2) * sp * 0.25);
    out.push(mkUnit(team, type, p[0] + (Math.random() - .5) * .12, p[1] + (Math.random() - .5) * .12)); } return out; };
window.__C = [24, 26];                       // the crossbow blob's centre; the battery stands on two arcs below it
// a ring of n engines at radius R round c, spread over +-spread degrees either side of straight down the screen
window.__arc = (team, type, n, c, R, spread) => { const out = [];
  for (let i = 0; i < n; i++) { const a = (n > 1 ? -spread + 2 * spread * i / (n - 1) : 0) * Math.PI / 180;
    const p = __at(c, -R * Math.cos(a), R * Math.sin(a)); out.push(mkUnit(team, type, p[0], p[1])); } return out; };
"""
NOFX = r"""
class __NoPush extends Array { push() { return this.length; } }
texts = new __NoPush();                      // no floating damage numbers (a 20-engine battery makes a wall of them)
"""
SETUP = r"""
// The red crossbowmen are blue frames tinted at runtime, clip by clip, on real-time timers (tintTick): queue every crossbow
// clip in red now, first in the queue, and make capture.py's preload wait (__pending) until those are done, or the first frames show the
// placeholder figures.
{ const m = TMASK.crossbow; if (m && m.clips) for (const c in m.clips) { const k = `crossbow_blue_${c}`; if (ANIM[k]) queueTint({k, a: ANIM[k], mc: m.clips[c], rc: tintRecipe(m, 'red')}); }
  const xb = t => t.k.startsWith('crossbow_');   // ahead of the title screen's pre-warm of every other set (~200 clips, ~3 a second)
  TQ.sort((a, b) => xb(b) - xb(a));
  const p0 = window.__pending; window.__pending = () => p0() + TQ.filter(xb).length; }
setCivs('sco','fra'); AGE[0] = AGE[1] = 3; checkEnd = () => {};
// no fog of war: the engines see 6 tiles and shoot 7, so under fog the Town Center they are hitting shows only as the
// remembered picture (no hp bar, no smoke) and the back of the blob is hidden
FOG = null;
__clearAnimals(5, 15, 45, 45);
// the gold and stone deposits on the field read as wreckage among the engines: cleared from the stage
for (const r of resources) if ((r.kind === 'gold' || r.kind === 'stone') && r.tx >= 17 && r.tx <= 38 && r.ty >= 19 && r.ty <= 40) deplete(r);
resources = resources.filter(r => !r.dead);
{ const c = __at(__C, __P.tcd, 0); window.__rtc = mkBuilding(1, 'tc', Math.round(c[0] - 1.5), Math.round(c[1] - 1.5), true); completeB(__rtc); }
__rtc.hp = __rtc.maxhp * __P.tcf; __rtc.smk = 0;   // (a building made by mkBuilding has no smoke timer: NaN never fires, so it never smoked)
window.__S = __arc(0, 'springald', __P.S / 2, __C, __P.R1, __P.sp1).concat(__arc(0, 'springald', __P.S / 2, __C, __P.R2, __P.sp2));
window.__X = __rank(1, 'archer', __P.X, __at(__C, 1.6, 0), 6, 0.72, -1);
__X.forEach(u => { if (__P.xatk !== null) u.atk = __P.xatk; if (__P.xhp !== null) u.hp = u.maxhp = __P.xhp; });
__S.forEach(u => { u.face = -1; });
0;
"""
# The director (run every frame from the cam hook; a player's micro, nothing the engines could not be ordered to do):
#  - an engine left idle by a dead target is given the nearest crossbowman again (it stands its ground: never chases),
#  - once the blob is gone (or at __P.tcAt s) the battery is ordered onto the Town Center.
DIRECT = r"""
window.__nearX = u => { let b = null, bd = 1e9; for (const t of __X) { if (t.dead) continue; const d = dist2(u.x, u.y, t.x, t.y); if (d < bd) { bd = d; b = t; } } return b; };
window.__attack = (u, t) => { u.order = {type: 'attack', target: t}; u.path = null; u.nT = 0; };
window.__dir = () => { if (window.__tS === undefined) window.__tS = time;
  if (!window.__went && time - __tS >= __P.goAt) { window.__went = 1; __go(); }
  if (window.__went === 1 && time - __tS >= __P.goAt + 0.8) { window.__went = 2; __charge(); }
  const left = __X.filter(t => !t.dead).length;
  if (!window.__onTC && (left === 0 || (__P.tcAt && window.__t0 && time - __t0 > __P.tcAt))) { window.__onTC = time; __S.forEach(u => { if (!u.dead) __attack(u, __rtc); }); }
  if (window.__onTC) return;
  __S.forEach(u => { if (u.dead || (u.order.type === 'attack' && u.order.target && !u.order.target.dead)) return;
    const t = __nearX(u); if (t && Math.hypot(t.x - u.x, t.y - u.y) < 7.6) __attack(u, t); }); };
0;
"""
# the volley: every engine looses on the nearest crossbowman in the same frame; a beat later the blob charges the battery
# (scheduled by the director __P.goAt (2.0 s: the crossbow frames have decoded by then) and 0.8 s later, so every take, warm-up or not, plays the same fight)
GO = "window.__go = () => { window.__t0 = time; __S.forEach(u => { const t = __nearX(u); if (t) { __attack(u, t); u.cd = 0; } }); };"
CHARGE = "window.__charge = () => __amove(__X.filter(t => !t.dead), ...__at(__C, -7.9, 0));"
# The director runs after every game update (so through the warm-up too, which skips the cam hook); the Town Center's fall
# is logged to the capture log (console.error: capture.py prints page errors) with its frame, for the edit, and gets a bigger
# cloud of dust over the game's own burst (the building otherwise just blinks out of the frame).
HOOKS = r"""
{ const up0 = update; update = dt => { up0(dt); __dir(); }; }
// a Town Center under thirty bolts a volley never stops flashing and reads as a pale ghost: keep its hit flash to a faint
// flicker (as ../scenes.py's tcfall and gate scenes do)
{ const d0 = damage; damage = (t, ...a) => { const r = d0(t, ...a); if (t === __rtc) t.flash = Math.min(t.flash || 0, 0.035); return r; }; }
{ const k0 = kill; kill = t => { const tc = t === __rtc; k0(t);
  if (tc) { window.__fell = time; console.error('SPR fall frame ' + (window.__fr || 0));
    for (let i = 0; i < 4; i++) { burst(t.cx + rnd(-1, 1), t.cy + rnd(-1, 1), '#a89c86', 22, 95); burst(t.cx + rnd(-1, 1), t.cy + rnd(-1, 1), '#6e6458', 14, 70); }
    window.__dust = 4.5; } }; }
// staged, cosmetic (the game draws its own building smoke under the sprite, where it never shows): a heavier plume from the roof over the game's own smoke as the Town Center goes under 60%, so the damage reads at phone size
{ const up2 = update; update = dt => { up2(dt); const b = __rtc;
  if (!b.dead && b.hp < b.maxhp * 0.6 && Math.random() < 0.5) { const k = 1 - b.hp / (b.maxhp * 0.6), [sx, sy] = w2s(b.cx + rnd(-0.8, 0.8), b.cy + rnd(-0.8, 0.8));
    parts.push({x: sx, y: sy - b.hh * rnd(0.85, 1.25), vx: rnd(-8, 8), vy: -rnd(16, 30), life: 0, max: rnd(1.4, 2.4), r: rnd(4, 8) * (0.6 + k), col: `rgba(52,48,44,${(0.35 + 0.3 * k).toFixed(2)})`}); } }; }
{ const up1 = update; update = dt => { up1(dt);       // the ruin smokes and dusts for a few seconds after the fall
  if (window.__dust > 0) { __dust -= dt; const b = __rtc, k = Math.max(0, __dust / 4.5);
    for (let i = 0; i < 3; i++) { const [sx, sy] = w2s(b.cx + rnd(-1.3, 1.3), b.cy + rnd(-1.3, 1.3));
      parts.push({x: sx, y: sy, vx: rnd(-14, 14), vy: -rnd(6, 22), g: -2, life: 0, max: rnd(1.0, 2.2), r: rnd(4, 9) * (0.5 + k), col: `rgba(${Math.random() < .5 ? '120,112,100' : '160,148,128'},${(0.55 * k + 0.12).toFixed(2)})`}); } } }; }
0;
"""
BASE = CLEAR + NOFX + GEO + SETUP + DIRECT + HOOKS + GO + ';' + CHARGE + ';0;'
def cam(js): return "window.__fr = Math.round(f * 30); " + js

# TC time-lapse: the Town Center starts at full strength (no hp staging); the battery's 2-a-bolt chipping (x0.2 vs buildings)
# takes ~2.5 game minutes, so the cam hook steps the game k-1 extra frames per recorded frame: 1x while the battery rolls up and
# the first bolts land, ramping to KMAX x through the middle, back to 1x for the last ~2 s so the fall plays at full speed.
RAMP = r"""
const b = __rtc, ph = b.dead ? 0 : b.hp / b.maxhp, KMAX = 30;
let k = 1;
if (!b.dead && window.__onTC && ph < 0.985) { const up = __ease((0.985 - ph) / 0.05), dn = __ease((ph - 0.012) / 0.06); k = 1 + (KMAX - 1) * Math.min(up, dn); }
k = Math.max(1, Math.round(k));
if ((window.__k || 1) !== k && (k === 1 || window.__k === 1 || k === KMAX || window.__k === KMAX)) console.error('SPR ramp frame ' + Math.round(f * 30) + ' k ' + k);
window.__k = k; if (k > 1) window.__step(k - 1, 33.333);
"""
# cameras (look points along the battery's axis: __at(__C, up, across); +up is toward the Town Center)
SCENES["spr_wide"] = dict(dur=14, warm=1.9, setup=BASE,
    cam=cam("__look(...__at(__C, __lerp(-2.0, -1.6, f / 14), 0), __lerp(1.5, 1.68, __ease(f / 14)))"))
SCENES["spr_bat"] = dict(dur=9, warm=1.9, setup=BASE,
    cam=cam("__look(...__at(__C, __lerp(-5.0, -4.6, f / 9), __lerp(-1.4, 0.8, __ease(f / 9))), __lerp(2.5, 2.7, f / 9))"))
SCENES["spr_blob"] = dict(dur=9, warm=1.9, setup=BASE,
    cam=cam("__look(...__at(__C, __lerp(-0.6, -1.6, __ease(f / 9)), 0.2), __lerp(2.9, 2.7, f / 9))"))
SCENES["spr_tc"] = dict(dur=20, warm=13.4, setup=BASE,
    cam=cam(RAMP + "__look(...__at(__C, __lerp(1.4, 2.4, __ease(f / 4)), 0), __lerp(1.75, 1.95, __ease(f / 22)))"))
