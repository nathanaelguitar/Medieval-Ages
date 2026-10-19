#!/usr/bin/env python3
"""Edit decision list for the revenge short ("They burned his village. He came back with an army.").

The cut is built around three landmarks in the user's score, "The Survivor's Vow"
(art/source/music/survivors_vow.m4a, 239.7 s, ~104-108 BPM; measured with beats.py/onsets.py):
  A  2-30 s     the sombre opening (the pulse enters at 22.60; bars from there every 2.31 s)
  B  ~180-201   the breakdown rising into the full climax, whose downbeat is 185.90 (pickups 184.79,
                185.35; bars every 2.229 s after it)
  C  232.98 ->  the final low chord after the last pause, decaying to the end of the file (239.68)
A runs under the village, the raid and the vow; the time skip crossfades into B on a bar of both so the
climax downbeat lands on the cut to the grown man; the last bar of B crossfades into C on the cut to the
end card, which resolves on the track's own last chord and decay.

render_revenge.py builds the music bed from MUSIC (ducked under every VO line) and mixes the VO in,
then hands the EDL to assemble_v.py.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = "../../../out/promo/revenge/fasth3/"     # FastH3 takes (relative to the EDL in this folder)
GAME = "../../../out/promo/revenge/game/"      # gameplay captures
SFXG = "../../../out/sfx/game/"                # the game's own foley (never arrow_flesh)
SFXR = "../../../out/promo/revenge/sfx/"       # ambience made for this cut (sfx_revenge.py); war_horn.wav is NOT used:
                                               # it is a near-pure 185 Hz tone (54 dB spike), too close to the old beep
VO = "../../../out/promo/revenge/vo/pick/"
TXT = "../text/revenge/"
TXT_BG = TXT                                   # the end card's background (end_bg.jpg) is the same in every language

def set_lang(lang):
    """EN: vo/pick + text/revenge (the original paths); other languages: vo_<lang>/pick + text/revenge_<lang>."""
    global VO, TXT
    VO = "../../../out/promo/revenge/vo/pick/" if lang == "en" else f"../../../out/promo/revenge/vo_{lang}/pick/"
    TXT = "../text/revenge/" if lang == "en" else f"../text/revenge_{lang}/"
MUSIC_PATH = "../../music/survivors_vow.m4a"

BEAT_B = 0.5573; BAR_B = 4 * BEAT_B
CLIMAX = 185.90           # B's downbeat, on the cut to the grown man
A_BAR = 27.22             # a bar line of A (22.60 + 2 bars of 2.31 s), where A hands over to B; puts A's start at ~2.2 s, the song's own swell from silence
C_HIT = 232.98            # the last chord
TRACK_END = 239.68

# FastH3 writes its own audio track. Whisper hears screams or voice-like loops in several takes (riders,
# burning, father, keep, ...), so those are muted (MUTE) and scored with the ranked SFX instead; only the
# takes whose track is plain ambience (village, training, hero) keep it, under amb_db.
MUTE = -90
def gen(name, i, d, **kw):  return dict(src=GEN + name + ".mp4", **{"in": i}, dur=d, grade=kw.pop("grade", "default"), **kw)
def game(name, i, d, **kw): return dict(src=GAME + name + ".mp4", **{"in": i}, dur=d, grade="game", amb=-90, **kw)

def build(params=None):
    """params: take/in-point overrides as before, plus lang (en|es), card (soon: the first cut's FREE ON MOBILE ·
    SOON; cta: the v2 call to action with medieval-ages.pages.dev, the default) and vo_off {line: offset into its
    shot} to re-place a line (the Spanish lines run longer)."""
    p = params or {}
    set_lang(p.get("lang", "en")); voff = p.get("vo_off", {})
    # ---- picture: (shot, sfx [(file, offset, dB)], vo [(line, offset)], tag png) ------------------------
    act1 = [   # the raid: under A
        (gen(p.get("village", "r_village"), 0.4, 4.2, grade="warm"),   [(SFXR + "village_dusk.wav", 0.0, -20), (SFXR + "anvil.wav", 2.6, -20)], [("l1", 0.45)], None),
        (gen(p.get("forge", "r_forge"), 2.9, 2.4, grade="warm", amb=MUTE), [(SFXR + "fire_embers.wav", 0.0, -20)], [], None),   # the father smiles down at his son; the lion banner hangs behind
        (gen(p.get("riders", "r_riders"), 0.3, 3.2, amb=MUTE),                   [(SFXR + "hooves_gallop.wav", 0.0, -10)], [("l2", 0.15)], None),
        (gen(p.get("burning", "r_burning"), 0.8, 2.4, amb=MUTE),                 [(SFXR + "fire_roar.wav", 0.0, -11)], [("l3", 0.6)], None),
        # cart: the raiders ride past behind him from ~2 s
        (gen(p.get("cart", "r_cart"), 1.5, 3.2, amb=MUTE),             [(SFXR + "hooves_gallop.wav", 0.9, -15), (SFXR + "fire_roar.wav", 0.0, -22)], [], None),
        (gen(p.get("father", "r_father"), 2.8, 2.2, amb=MUTE),         [(SFXR + "fire_roar.wav", 0.0, -15)], [], None),   # he sinks to his knees; cut before he lands by the bonfire (it reads as falling into it)
        # ashes: clean from ~2.6 s (earlier frames smear the lion)
        (gen(p.get("ashes", "r_ashes"), p.get("ashes_in", 2.7), 3.0, grade="none", amb=MUTE), [(SFXR + "wind_cold.wav", 0.0, -17), (SFXR + "fire_embers.wav", 0.0, -21)], [("l4a", 0.3)], None),
        (gen(p.get("oath", "r_oath"), 0.7, 4.4, grade="none", amb=MUTE), [(SFXR + "wind_cold.wav", 0.0, -19)], [("l4b", 1.3)], None),   # his face hardens ~2-4 s
    ]
    skip = [   # the time skip, 3 bars (12 beats) of B before the climax downbeat
        (gen(p.get("training", "r_training"), 0.6, 6 * BEAT_B, grade="none"),
            [(SFXR + "rain_heavy.wav", 0.0, -13), (SFXG + "axe_chop_1.wav", 0.7, -14), (SFXG + "axe_chop_2.wav", 1.6, -14), (SFXG + "axe_chop_3.wav", 2.5, -15)], [], None),
        (game("timelapse", 3.6, 6 * BEAT_B, z0=1.32, z1=1.40, ax=0.72, ay=0.12),   # the village rises top-right of the capture
            [(SFXG + "hammer_hit_1.wav", 0.4, -17), (SFXG + "hammer_hit_2.wav", 1.3, -17), (SFXG + "hammer_hit_3.wav", 2.2, -18)], [], "tag_timelapse.png"),
    ]
    act3 = [   # the return: B from the climax downbeat, 7 bars to the end card
        (gen(p.get("hero", "r_hero"), 0.3, 1.7 * BAR_B, grade="warm"),  [(SFXR + "hooves_walk.wav", 0.0, -14)], [("l6", 0.55)], None),
        (gen(p.get("army", "r_army"), 0.3, 1.1 * BAR_B, grade="warm", amb=MUTE),  [(SFXR + "army_march.wav", 0.0, -14)], [], None),
        (game("march", 1.0, 1.2 * BAR_B),                               [(SFXR + "army_march.wav", 0.0, -19)], [], "tag_gameplay.png"),   # (banners.mp4 reads sparse, and shows the map edge from 5.5 s)
        (game("battle", 2.2, 1.2 * BAR_B),                              [(SFXG + "sword_hit_1.wav", 0.4, -12), (SFXG + "sword_hit_3.wav", 1.2, -12), (SFXG + "sword_hit_5.wav", 2.0, -13)], [], "tag_gameplay.png"),
        (gen(p.get("keep", "r_keep"), 2.3, 0.9 * BAR_B, amb=MUTE),                [(SFXR + "fire_roar.wav", 0.0, -12)], [("l7", 0.15)], None),
        (game("tc_burn", p.get("tc_in", 6.3), 0.9 * BAR_B),             [(SFXR + "collapse_big.wav", p.get("tc_fall", 1.0), -7), (SFXR + "fire_roar.wav", 0.0, -18)], [], "tag_gameplay.png"),
    ]
    shots, sfx, vo, overlays, t = [], [], [], [], 0.0
    marks = {}
    for grp_name, grp in (("act1", act1), ("skip", skip), ("act3", act3)):
        marks[grp_name] = t
        for s, fx, lines, tag in grp:
            s = dict(s); s["dur"] = round(s["dur"], 4)
            for f, o, db in fx: sfx.append({"path": f, "at": round(max(0.0, t + o), 3), "db": db})
            for ln, o in lines: vo.append({"line": ln, "at": round(t + voff.get(ln, o), 3)})
            if tag: overlays.append({"png": TXT + tag, "at": round(t, 3), "dur": s["dur"], "fade": 0.1})
            shots.append(s); t += s["dur"]
    t_end = t
    # "Twenty winters I trained. / I built. / I waited." is cut at its pauses: the training, the cut to the
    # village rising, and a beat of silence before the climax downbeat lands on the grown man
    t_tl = marks["skip"] + skip[0][0]["dur"]
    vo.append({"line": "l5", "at": round(marks["skip"] + 0.2, 3), "parts": [round(marks["skip"] + 0.2, 3), round(t_tl + 0.2, 3), round(t_tl + 1.55, 3)]})
    vo.sort(key=lambda v: v["at"])
    end_dur = round(TRACK_END - C_HIT + 0.25 + 0.3, 3)           # the chord's whole decay, then 0.3 s of silence
    shots.append({"title": {"bg": TXT_BG + "end_bg.jpg", "text": TXT + "end_text.png",
                            "soon": TXT + ("end_soon.png" if p.get("card", "cta") == "soon" else "end_cta.png"),
                            "dur": end_dur, "text_at": 0.5, "soon_at": 1.4}, "xf": 0, "xfk": "fadeblack"})
    total = t_end + end_dur
    # ---- music: the three sections, as (track_start, track_end, out_at, crossfade_in) --------------------
    t_skip, t_hero = marks["skip"], marks["act3"]
    a0 = A_BAR - t_skip                                         # A's bar line falls on the cut into the time skip
    b0 = CLIMAX - (t_hero - t_skip)                             # B's climax downbeat falls on the cut to the man
    music = [
        {"src": MUSIC_PATH, "t0": round(a0, 4), "t1": round(a0 + t_skip + 0.6, 4), "at": 0.0, "xf": 0.0},
        {"src": MUSIC_PATH, "t0": round(b0 - 0.6, 4), "t1": round(b0 + (t_end - t_skip) + 0.15, 4), "at": round(t_skip - 0.6, 4), "xf": 1.2},
        {"src": MUSIC_PATH, "t0": round(C_HIT - 0.15, 4), "t1": TRACK_END, "at": round(t_end - 0.15, 4), "xf": 0.3},
    ]
    return {"shots": shots, "overlays": overlays, "sfx": sfx, "vo": vo, "music": music, "total": round(total, 3),
            "marks": {k: round(v, 3) for k, v in marks.items()}, "t_end": round(t_end, 3), "a0": round(a0, 3), "b0": round(b0, 3)}

if __name__ == "__main__":
    e = build(); print(json.dumps({k: e[k] for k in ("total", "marks", "t_end", "a0", "b0", "music", "vo")}, indent=1))
