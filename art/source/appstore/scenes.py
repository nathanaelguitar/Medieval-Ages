"""Scenes for the App Store captures: the pitch kit's landscape scenes (art/source/pitch/scenes.py),
plus the gate and Town Center scenes from the promo shorts (art/source/promo/scenes.py), with
cameras re-framed for a 2.17:1 phone viewport. Same helpers, same seeded map, nothing staged that
the game cannot do on its own: every frame is the real game rendering the real simulation.
On the Spark the two source files sit next to this one as pitch_scenes.py and promo_scenes.py."""
import importlib.util, os
_here = os.path.dirname(os.path.abspath(__file__))

def _load(name, *cands):
    for c in cands:
        p = os.path.join(_here, c)
        if os.path.exists(p):
            spec = importlib.util.spec_from_file_location(name, p); m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m); return m
    raise FileNotFoundError(cands)

pitch = _load("pitch_scenes", "pitch_scenes.py", "../pitch/scenes.py")
promo = _load("promo_scenes", "promo_scenes.py", "../promo/scenes.py")
COMMON_JS = pitch.COMMON_JS
CLEAR, VILLAGE, HAMLET = pitch.CLEAR, pitch.VILLAGE, pitch.HAMLET
SCENES = dict(pitch.SCENES)
for k in ("gate", "tcfall"):
    SCENES[k] = dict(promo.SCENES[k])

# Store captures show the game as shipped. Undone from the pitch kit's capture-only cosmetics:
# x-ray unit silhouettes behind buildings come back. Floating damage numbers stay on in the HUD
# frames (exactly what the player sees); the HUD-less "camera" frames drop them along with the rest
# of the HUD. Kept from the pitch kit: hit flashes capped to a flicker, and the "++10" pickup label
# drawn as "+10" (a game bug to fix; listed in launch_checklist.md).
# Playwright's click on Begin is a mouse pointerdown, which flips the game into its desktop layout
# (setDesk); setDesk(false) puts the phone layout back: thumb stick, Select button, build bar.
assert "silhouette = () => {};" in COMMON_JS
COMMON_JS = COMMON_JS.replace("silhouette = () => {};", "") + "\nsetDesk(false); $('keyCard').hidden = true;\n"
for _k, _s in list(SCENES.items()):
    if _s.get("hud"):
        SCENES[_k] = dict(_s, setup="window.__keepDmg = true;\n" + _s.get("setup", "0"))

# camera re-framing for the 2.17:1 phone viewport (closer than the 16:9 pitch framing)
SCENES["battle"] = dict(SCENES["battle"], cam="__track(f, __B.concat(__R), __lerp(2.55, 2.8, f/9), -0.2, -0.25, 0.05)")
SCENES["banners"] = dict(SCENES["banners"], cam="__track(f, __A, __lerp(2.15, 2.3, f/8), 0.1, -0.35, 0.06)")
SCENES["village"] = dict(SCENES["village"], cam="__pan(f, 8, [23.6,26.6,1.35], [23.6,26.9,1.55])")
# the screenshot hook: two armies under their banners closing on each other across open ground,
# caught a moment before contact (no hit effects yet, so the frame stays within Apple's rule that
# store assets suit a 4+ audience). The pitch battle's lines, set further apart; fixed camera.
SCENES["charge"] = dict(dur=6, warm=0.1, setup=CLEAR + r"""
    __clearAnimals(5, 15, 45, 45);
    window.__B = __army(0,'swords',20,17,37,5,0.8); window.__BA = __army(0,'archer',12,14,37.5,4,0.8);
    window.__R = __army(1,'swords',20,31,33,5,0.8); window.__RA = __army(1,'archer',12,34,32.5,4,0.8);
    __amove(__B, 27, 35); __amove(__R, 21, 35.5); __amove(__BA, 21, 36); __amove(__RA, 27, 34);
    """,
    cam="__look(__lerp(23.2, 23.4, f/6), __lerp(35.4, 35.3, f/6), __lerp(2.1, 2.25, f/6))")
