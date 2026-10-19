#!/usr/bin/env python3
"""Edit list + music bed for the chess short ("Every chess move was a real battle"), for ../assemble_v.py.

Music: only the intro film's march (art/source/intro/edit/music_march_decoded.m4a, 112.35 BPM,
beat 0.53404 s). The bed is pre-rendered here as one WAV for the whole timeline:
  * the sparse stretch 10.635-18.1 s of the track sits under the board scene, low-passed and a
    little down, opening to full range on the hit at 18.112 s, which is the pawn's click (k = 0);
  * from there the march drives the cuts, every move landing on its grid (k beats after 18.112);
  * it drops away under "Checkmate." and slams back on the accent at 41.619 s (k = 44), the moment
    the dark king topples;
  * after the banner it splices (chroma-matched, short crossfade on a beat) into the track's own
    final cadence (122.983 s) and rings out to true silence on the end card;
  * it ducks under both spoken lines.
Shots are measured in beats from k = 0, so every cut, click and impact is on the grid.

Usage: make_edl_chess.py [en|es] [soon|cta]  -> edl_chess[_es].json, out/promo/chess[/es]/work/bed.wav
  en/es: the language of the text (text/ or text_es/) and the kings' lines (vox/ or vox_es/pick/); the pictures,
  music and timing are the same. soon|cta: the end card's lower block, the first cut's FREE ON MOBILE · SOON
  (title_soon.png) or the v2 call to action with medieval-ages.pages.dev (title_cta.png, the default).
Render: render_chess.py
"""
import json, os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
OUTD = os.path.join(ROOT, "art/out/promo/chess"); WORK = os.path.join(OUTD, "work"); os.makedirs(WORK, exist_ok=True)
MUSIC = os.path.join(ROOT, "art/source/intro/edit/music_march_decoded.m4a")
GEN = os.path.join(OUTD, "gen") + "/"          # FastH3 takes (rsynced from ~/fasth3_chess/out)
GAME = os.path.join(ROOT, "art/out/promo/game") + "/"
CAP = os.path.join(OUTD, "clips") + "/"        # new gameplay captures (tcfall)
SFXG = os.path.join(ROOT, "art/out/sfx/game") + "/"
SFXC = os.path.join(OUTD, "sfx") + "/"         # chess foley picks
VOX = os.path.join(OUTD, "vox") + "/"
TXT = os.path.join(HERE, "text") + "/"

B = 60 / 112.35
HIT = 18.112                 # track time of k = 0
M0 = 10.635                  # track time at t = 0  -> the board scene runs 7.477 s
T0 = HIT - M0                # timeline time of k = 0
def kt(k): return T0 + k * B                    # timeline time of beat k
EXIT_K, ENTER = 58, 122.983  # splice: leave the march at beat k = 58, enter the ending (chroma-matched)
END_RING = 128.9             # the cadence has rung out (rms < -40 dB) by here

def dur_of(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)

def g(name, i, **kw):  return dict(src=GEN + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "default"), **kw)
def gp(name, i, **kw): return dict(src=CAP + name + ".mp4", **{"in": i}, grade="game", amb=-90, **kw)

# (shot, end time on the timeline). Board scene in seconds; from k = 0 in beats.
# `land`: the clip time at which the piece lands / the impact happens; the shot's in-point is
# solved so that moment falls exactly on the shot's end beat (board inserts) or start (battle).
EDIT = [
    (g("c_hall2", 0.0),                                         2.70),   # the take pushes in by itself
    (g("c_red", 0.2, z0=1.0, z1=1.03),                         4.35),   # the take cuts away at 2.0 s
    (g("c_blue", 1.6, z0=1.0, z1=1.04),                        6.45),   # eyes up on "Your move.", ends on the reach
    (g("c_pawn", 0.0, land=1.5),                               kt(0)),
    (g("w_shield", 0.2),                                                                kt(5)),
    (g("c_knight", 0.0, land=3.9),                             kt(8)),
    (g("w_cav", 1.6),                                          kt(14)),
    (g("c_bishop", 0.0, land=4.8),                             kt(16)),
    (g("w_volley", 0.1, speed=0.7),                                       kt(21)),
    (g("c_capture", 0.0, land=2.4),                            kt(23)),
    (g("w_fall", 1.9),                                         kt(27)),
    (g("c_rook", 0.0, land=1.07),                               kt(29)),
    (g("w_tower", 0.2, speed=0.75),                                        kt(33)),
    (gp("battle", 2.4, z0=1.3, z1=1.38, ay=0.3),             kt(35)),
    (g("c_pawn", 0.0, land=1.5),                               kt(36)),
    (g("w_clash", 0.7),                                        kt(37)),
    (g("c_rook", 0.0, land=1.07),                               kt(38)),
    (gp("tcfall", 2.4, z0=1.0, z1=1.04),                       kt(40)),
    (g("c_knight", 0.0, land=3.9),                             kt(41)),
    (g("c_mate", 0.0, land=2.1 + 2 * B),                       kt(44)),   # queen down on k42, the hand lifts away under "Checkmate."
    (g("c_topple", 0.0, land=4.17 + B),                        kt(47)),   # tilts on the slam (k44), hits the board on k46
    (gp("tcfall", 5.2),                                        kt(50)),   # the TC falls (5.5 s) just after the cut
    (g("w_burn", 2.5),                                         kt(53)),
    (g("w_banner", 0.6, z0=1.0, z1=1.05),                      kt(EXIT_K)),
]
TITLE_DUR = (END_RING - ENTER) - 0.3     # end card holds through the ring-out
TITLE_XF = 0.5

CAPS = [("cap_hook.png", 0.0, 2.55, 0)]                     # (png, at, dur, fade)
TAGS = []                                                  # GAMEPLAY tags, filled from the edit
VOICE = [("red_your_move.wav", 4.55, -1), ("blue_checkmate.wav", kt(42) + 0.12, -1)]
SUBS = [("sub_your_move.png", 4.45, 1.5), ("sub_checkmate.png", kt(42) + 0.02, 1.3)]

def sfx_list():
    S = []
    def add(path, at, db): S.append({"path": path, "at": round(at, 3), "db": db})
    add(SFXC + "hall_fire.wav", 0.0, -16); add(SFXC + "hall_fire.wav", 5.2, -18)
    add(SFXC + "hall_fire.wav", kt(41) - 0.1, -17)            # back in the hall for the drop under "Checkmate."
    for k in (0, 8, 16, 29):                                # the moves land on their beats
        add(SFXC + "piece_click.wav", kt(k) - 0.005, -4)
    add(SFXC + "piece_click.wav", kt(23) - 0.3, -4); add(SFXC + "piece_topple.wav", kt(23) - 0.15, -9)   # the strike, the pawn falls (cut mid-fall)
    for k in (36, 38, 41):                                  # the rhythm accelerates
        add(SFXC + "piece_click.wav", kt(k) - 0.005, -6)
    add(SFXC + "boom.wav", kt(0), -8)                       # the shield wall answers the pawn
    add(SFXC + "march.wav", kt(0) + 0.1, -12)
    add(SFXC + "hooves.wav", kt(8), -7)
    add(SFXC + "volley.wav", kt(16) + 0.15, -8)
    add(SFXG + "sword_hit_2.wav", kt(23) + 0.05, -8); add(SFXG + "death_grunt_1.wav", kt(23) + 0.3, -16)
    add(SFXG + "bow_release_1.wav", kt(29) + 0.2, -10); add(SFXG + "bow_release_1.wav", kt(31) + 0.2, -11)
    add(SFXG + "sword_hit_1.wav", kt(33), -9); add(SFXG + "sword_hit_3.wav", kt(34), -10)
    add(SFXG + "sword_hit_4.wav", kt(36), -7); add(SFXC + "boom.wav", kt(36), -10)
    add(SFXC + "piece_click.wav", kt(42) - 0.005, -3)       # the queen goes down: mate
    add(SFXC + "boom.wav", kt(44), -4); add(SFXC + "piece_topple.wav", kt(46) - 0.03, -5)   # the slam; the king hits the board on k46
    add(SFXG + "building_collapse_1.wav", kt(47) + 0.3, -5); add(SFXC + "boom.wav", kt(47) + 0.3, -7)
    add(SFXC + "fire_roar.wav", kt(50), -10)
    add(SFXC + "cheer.wav", kt(53) + 0.4, -12)
    return S

LANG = "en"
VOICE_FILES = {"en": ("red_your_move.wav", "blue_checkmate.wav"), "es": ("pick/red.wav", "pick/blue.wav")}

def set_lang(lang):
    """Point TXT/VOX/WORK at the language's text, voices and work folder (EN: the original paths)."""
    global LANG, TXT, VOX, WORK, VOICE
    LANG = lang
    TXT = os.path.join(HERE, "text" if lang == "en" else f"text_{lang}") + "/"
    VOX = os.path.join(OUTD, "vox" if lang == "en" else f"vox_{lang}") + "/"
    WORK = os.path.join(OUTD, "work" if lang == "en" else f"{lang}/work"); os.makedirs(WORK, exist_ok=True)
    r, b = VOICE_FILES[lang]
    VOICE = [(r, VOICE[0][1], VOICE[0][2]), (b, VOICE[1][1], VOICE[1][2])]

def bed(total):
    """The music bed: march + splice into the ending, low-pass under the board, ducks, fade to silence."""
    out = os.path.join(WORK, "bed.wav")
    x1 = HIT + EXIT_K * B                                   # leave the march here (track time)
    xf = 0.06
    lp_end = T0                                             # the low-pass opens on the pawn's click
    ducks = [(VOICE[0][1] - 0.15, VOICE[0][1] + 0.95, -9, 0.2),          # "Your move."
             (kt(41) + 0.05, kt(44) - 0.04, -17, 0.25)]                    # the drop under "Checkmate."
    def w(a, b, r):   # 0..1 window with ramps of r seconds
        return f"clip(min((t-({a-r:.3f}))/{r},(({b:.3f})-t)/{r}),0,1)"
    gain = "*".join(f"(1-{1 - 10 ** (db / 20):.4f}*{w(a, b, r)})" for a, b, db, r in ducks)
    fc = (f"[0:a]atrim=start={M0}:end={x1 + xf:.4f},asetpts=PTS-STARTPTS[a1];"
          f"[0:a]atrim=start={ENTER - 0.0:.4f}:end={END_RING + 0.5:.4f},asetpts=PTS-STARTPTS[a2];"
          f"[a1][a2]acrossfade=d={xf}:c1=tri:c2=tri,aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[m1][m2];"
          f"[m1]lowpass=f=1400,lowpass=f=1400,volume=-1dB,afade=t=out:st={lp_end - 0.04:.3f}:d=0.06[lp];"
          f"[m2]afade=t=in:st={lp_end - 0.03:.3f}:d=0.05[full];"
          f"[lp][full]amix=inputs=2:normalize=0,volume=eval=frame:volume='{gain}',"
          f"afade=t=out:st={total - 1.8:.3f}:d=1.5:curve=qsin,atrim=duration={total:.3f}[out]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC, "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s24le", out], check=True)
    return out

def build(music_db=0.0, lang="en", card="cta"):
    set_lang(lang)
    shots, overlays, t = [], [], 0.0
    for s, end in EDIT:
        s = dict(s); land = s.pop("land", None); d = round(end - t, 4)
        if land is not None:            # board insert: the piece lands on the cut
            s["in"] = round(max(0.0, land - d), 3)
        s["dur"] = d
        if os.environ.get("CHESS_DRY") and not os.path.exists(s["src"]):   # placeholder take for a dry run of the edit
            s["src"] = os.path.join(ROOT, "art/out/promo/fasth3_b2/b_king_table.mp4"); s["in"] = 0.2
        have = dur_of(s["src"])
        assert s["in"] + d * s.get("speed", 1.0) <= have - 0.04, (s["src"], s["in"], d, have)
        if s["grade"] == "game": overlays.append({"png": TXT + "tag_gameplay.png", "at": round(t, 3), "dur": round(d, 3), "fade": 0.08})
        shots.append(s); t = end
    total_cut = t
    shots.append({"title": {"bg": TXT + "title_bg.jpg", "text": TXT + "title_text.png", "soon": TXT + ("title_soon.png" if card == "soon" else "title_cta.png"),
                            "dur": round(TITLE_DUR + TITLE_XF, 4), "text_at": 0.5, "soon_at": 1.3}, "xf": TITLE_XF, "xfk": "fadeblack"})
    total = total_cut - TITLE_XF + TITLE_DUR + TITLE_XF
    for png, a, d, f in CAPS: overlays.append({"png": TXT + png, "at": a, "dur": d, "fade": f})
    for png, a, d in SUBS: overlays.append({"png": TXT + png, "at": round(a, 3), "dur": d, "fade": 0.1})
    sfx = sfx_list() + [{"path": VOX + f, "at": round(a, 3), "db": db} for f, a, db in VOICE]
    sfx = [x for x in sfx if os.path.exists(x["path"])] if os.environ.get("CHESS_DRY") else sfx
    cfg = {"amb_db": -90, "crf": 18,
           "music": {"path": bed(total), "start": 0, "db": music_db, "fade_in": 0.02, "fade_out": 0.05, "tail": 0.0},
           "shots": shots, "overlays": overlays, "sfx": sfx}
    json.dump(cfg, open(os.path.join(HERE, "edl_chess.json" if lang == "en" else f"edl_chess_{lang}.json"), "w"), indent=1)
    print(f"cut {total_cut:.2f}s + end card -> {total:.2f}s, {len(shots) - 1} shots, {len(sfx)} sfx")
    return cfg

if __name__ == "__main__":
    import sys
    build(lang=sys.argv[1] if len(sys.argv) > 1 else "en", card=sys.argv[2] if len(sys.argv) > 2 else "cta")
