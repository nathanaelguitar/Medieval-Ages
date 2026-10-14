"""Gameplay scenes for the revenge short, added to scenes.SCENES (capture.py reads that dict).

Run with capture_revenge.py SCENE OUTDIR (same arguments as capture.py).

tc_burn: the blue army storms a red Town Center in mid-map and brings it down. The game has no
fire state for buildings (a damage bar, then a collapse burst), so this scene adds fire and smoke
through the game's own particle list (`parts`) while the hall burns and over the ruin after
`kill()` drops it. Everything else (units, combat, the collapse) is the game as it plays.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scenes import SCENES, CLEAR   # noqa: E402

# Fire on a building through the particle list. Particle coords are world-screen (w2s) pixels;
# p.g < 0 makes a particle rise. Intensity follows the hall's lost hp, and the ruin keeps burning.
FIRE_JS = r"""
window.__fire = (b, k, ruin) => { if (!b) return; const [sx, sy] = w2s(b.cx, b.cy), s = b.size * 8, h = ruin ? 10 : (b.hh || 40);
  const n = Math.round(k * 22);
  for (let i = 0; i < n; i++) {   // flames: many small, short-lived tongues licking up from the roofline
    const c = ['rgba(255,214,120,0.9)', 'rgba(255,170,60,0.85)', 'rgba(244,120,36,0.8)', 'rgba(214,74,22,0.75)'][Math.floor(Math.random() * 4)];
    const x = rnd(-s, s), base = sy - (ruin ? rnd(-3, 4) : h * rnd(0.35, 0.85) + Math.abs(x) * 0.25);
    parts.push({x: sx + x, y: base, vx: rnd(-4, 4), vy: -rnd(22, 48), g: -10, life: 0, max: rnd(0.18, 0.45), r: rnd(1.0, 2.6), col: c}); }
  for (let i = 0; i < Math.round(k * 2); i++) {  // smoke: a dark column drifting downwind
    const g = Math.floor(rnd(28, 62));
    parts.push({x: sx + rnd(-s * 0.6, s * 0.6), y: sy - h * rnd(0.8, 1.1), vx: rnd(6, 16), vy: -rnd(14, 26), g: -3, life: 0, max: rnd(2.2, 3.4), r: rnd(6, 11), col: `rgba(${g},${g - 3},${g - 6},0.38)`}); }
  if (Math.random() < k * 0.7) {  // embers
    parts.push({x: sx + rnd(-s, s), y: sy - h * rnd(0.4, 0.9), vx: rnd(-16, 16), vy: -rnd(45, 80), g: 6, life: 0, max: rnd(0.9, 1.6), r: rnd(0.6, 1.1), col: '#ffcf6a'}); } };
// a hall under constant blows never stops flashing and reads as a pale ghost (as the gate scene found)
window.__noFlash = b => { const d0 = damage; damage = (t, ...a) => { const r = d0(t, ...a); if (t === b) t.flash = Math.min(t.flash || 0, 0.03); return r; }; };
"""

SCENES.update({
    # beat 7: the lion army storms the red Town Center; it burns and falls in frame
    "tc_burn": dict(dur=9, warm=0.4, setup=CLEAR + FIRE_JS + r"""
        __clearAnimals(5, 15, 45, 45);
        window.__etc = __place(1, 'tc', 27, 29, true);
        [[23,26],[31,26],[31,33]].map(p => __place(1, 'house', p[0], p[1], true));
        window.__etc.hp = window.__etc.maxhp * 0.42; __noFlash(window.__etc);            // already battered when the shot opens
        window.__RD = __army(1, 'swords', 6, 27.5, 33.2, 3, 0.8);  // the last defenders, at the doors
        window.__BS = __army(0, 'swords', 15, 21.0, 37.5, 5, 0.75); window.__BA = __army(0, 'archer', 8, 19.0, 39.0, 4, 0.75);
        __BS.forEach(u => { u.order = {type:'attack', target: __etc}; u.path = null; u.nT = 0; });
        __amove(__BA, 24.0, 35.0);
        window.__ruin = null; 0;
        """,
        events=[(3.0, "__BA.forEach(u => { u.order = {type:'attack', target: __etc}; u.path = null; u.nT = 0; });")],
        cam=r"""
        const b = __etc; if (b && !b.dead) { __fire(b, 0.5 + 1.0 * (1 - b.hp / b.maxhp)); window.__ruin = {cx: b.cx, cy: b.cy, size: b.size, hh: b.hh}; }
        else if (__ruin) __fire(__ruin, 1.2, true);
        texts.length = 0;   // no floating damage numbers in the cinematic
        __pan(f, 9, [27.75, 32.05, 2.1], [27.95, 31.75, 2.3]);
        """),
})
