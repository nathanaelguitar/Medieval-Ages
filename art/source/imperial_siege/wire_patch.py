#!/usr/bin/env python3
"""Wire the three Imperial siege sets into the game (small unique-context hunks, so it applies to HEAD's blobs and to a working tree others are editing).
    python3 art/source/imperial_siege/wire_patch.py <index.html|imperial.js> [-i]   # prints the patched text (or rewrites in place with -i)
Idempotent: a file that already carries the hunks is returned unchanged."""
import sys

IMP = [
("""  function engineScale(u) { if (!on() || u.type !== 'mangonel') return 1; ensure(); return up[u.team].onager ? UPG.onager.scale : 1; }""",
 """  function siegeSet(u) {   /* the baked Imperial siege sets (art/source/{onager,ram_armoured,springald_elite}): a team that researched the upgrade draws them (a foe without it keeps 'mangonel' / 'ram' / 'springald') */
    if (!on() || !u || (u.type !== 'mangonel' && u.type !== 'ram' && u.type !== 'springald')) return null;
    ensure(); var k = up[u.team], S = root.POCKET_EMPIRES_SPRITES || {}; if (!k) return null;
    if (u.type === 'mangonel') return k.onager && S.onager ? 'onager' : null;
    if (u.type === 'ram') return k.armoured_ram && S.ram_armoured ? 'ram_armoured' : null;
    return k.elite_springald && S.springald_elite ? 'springald_elite' : null;
  }
  function engineScale(u) { if (!on() || u.type !== 'mangonel') return 1; if (siegeSet(u)) return 1; /* the baked Onager is already drawn 1.2x the mangonel (rig length 10.8 vs 9.0, same camera and px/unit) */ ensure(); return up[u.team].onager ? UPG.onager.scale : 1; }"""),
("""    if (!on() || u.dead) return;
    ensure(); var k = up[u.team];
    if (u.type === 'ram' && k.armoured_ram)""",
 """    if (!on() || u.dead || siegeSet(u)) return;   /* the baked sets carry the marks themselves */
    ensure(); var k = up[u.team];
    if (u.type === 'ram' && k.armoured_ram)"""),
("knightSet: knightSet, pikeSet: pikeSet,", "knightSet: knightSet, pikeSet: pikeSet, siegeSet: siegeSet,"),
]
HTML = [
(""" if(s==='knight'&&window.PE_IMP){const k=PE_IMP.knightSet(u);if(k)return k}""",
 """ if((s==='mangonel'||s==='ram'||s==='springald')&&window.PE_IMP&&PE_IMP.siegeSet){const k=PE_IMP.siegeSet(u);if(k)return k}   /* Onager / Armoured Ram / Elite Springald once researched (imperial.js siegeSet) */
 if(s==='knight'&&window.PE_IMP){const k=PE_IMP.knightSet(u);if(k)return k}"""),
("""<script src="sprites/manifest_springald.js"></script>""",
 """<script src="sprites/manifest_springald.js"></script>
<script src="sprites/manifest_onager.js"></script>
<script src="sprites/manifest_ram_armoured.js"></script>
<script src="sprites/manifest_springald_elite.js"></script>"""),
]

def patch(path, text):
    for old, new in (IMP if path.endswith('.js') else HTML):
        if new in text:
            continue
        if text.count(old) != 1:
            sys.exit(f"hunk not unique/absent ({text.count(old)}): {old[:70]!r}")
        text = text.replace(old, new, 1)
    return text

if __name__ == '__main__':
    p = sys.argv[1]; t = open(p).read(); o = patch(p, t)
    if '-i' in sys.argv: open(p, 'w').write(o)
    else: sys.stdout.write(o)
