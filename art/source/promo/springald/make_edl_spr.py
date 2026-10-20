#!/usr/bin/env python3
"""Edit list + music bed for the springald Short, EN or ES (same pictures, same cut; only the text differs), for
../bannockburn/assemble_bannockburn.py (../chess/assemble_chess.py, frame-exact), as ../longbow_epic/make_edl_lbe.py.

Pictures: the four gameplay takes of one staged fight (scenes_spr.py, captured by run_captures_spr.sh):
  spr_wide / spr_bat / spr_blob   the battery's volley, the crossbowmen shooting back, the blob melting
  spr_tc                          the battery on the Town Center: 1x, a time-lapse ramp (up to 30x, logged by the capture as
                                  "SPR ramp frame N"), 1x again for the fall ("SPR fall frame N")
Music: the game's intro theme, the march of the intro film (art/source/intro/edit/music_march_decoded.m4a, 112.35 BPM, beat
0.53404 s), NOT the Oriflamme. Its full-range hit (18.112 s) lands on the hook's volley at HIT_AT; every cut is on its beat
grid; the Town Center falls on the march's strong onset at 41.63 s (beat 44 after the hit); on the cut to the end card the bed
splices (on a beat, 60 ms crossfade) into the track's own final cadence (122.983 s), faded to true silence.
Usage: make_edl_spr.py en|es   -> edl_spr_<lang>.json, ../../../out/promo/springald/<lang>/work/bed.wav
Render: render_spr.py en|es
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
OUTH = os.path.join(ROOT, "art/out/promo/springald")
MUSIC = os.path.join(ROOT, "art/source/intro/edit/music_march_decoded.m4a")
CLIPS = os.path.join(OUTH, "clips") + "/"
GSFX = os.path.join(ROOT, "art/out/sfx/game") + "/"
BSFX = os.path.join(ROOT, "art/out/promo/bannockburn/sfx") + "/"
B = 60 / 112.35
HIT, HIT_AT = 18.112, 0.10          # the march's hit, and where it lands on the timeline (the first volley in flight)
ENTER, RING = 122.983, 4.6          # the track's final cadence, spliced in under the end card
FPS = 30


def fr(t): return round(t * FPS) / FPS
def kt(k): return HIT_AT + k * B     # beat k after the hit, on the timeline


# The cut. Each shot: (clip, source in-point s, end beat, speed, captions [(key, from_beat, to_beat)], tags [(key, from, to)]).
# Beats count from the hit; a shot runs from the previous shot's end beat to its own.
# spr_tc's source times come from its capture log (run_captures_spr.sh prints "SPR ramp/fall frame N"): 1x to ~2.6 s, the
# time-lapse ramp (30x from ~3.6 s to ~8 s), 1x again from ~8.7 s, the fall at FALL_SRC. FALL_K is the beat the fall lands on.
# speed "fit": the shot plays from its in-point to the next shot's in-point (so the two join with no jump).
FALL_SRC = float(os.environ.get("SPR_FALL_FRAME", 356)) / FPS
FALL_K = 44
SHOTS = [
    ("spr_blob", 0.60, 6,  1.0,   [("hook", 0, 6)], [("gameplay", 0, 6)]),        # the volley tears into the blob (the hook)
    ("spr_bat",  2.00, 11, 1.0,   [("greek", 6, 11)], [("greek", 6, 11)]),        # the engines loosing; Greece
    ("spr_wide", 3.00, 16, 1.0,   [("rome", 11, 16)], [("rome", 11, 16)]),        # the whole field; Rome
    ("spr_blob", 4.60, 21, 1.0,   [("med", 16, 21)], [("med", 16, 21)]),          # the blob breaking; the springald
    ("spr_bat",  5.60, 26, 1.0,   [("fear", 21, 26)], [("gameplay", 21, 26)]),    # the crossbowmen shoot back and fall
    ("spr_wide", 8.40, 30, 1.0,   [], [("gameplay", 26, 30)]),                    # the blob gone
    ("spr_tc",   0.30, 34, 1.0,   [("tc", 30, 37)], [("gameplay", 30, 34)]),      # the battery on the Town Center, 1x
    ("spr_tc",   2.44, 40, "fit", [("tc", 34, 37)], [("lapse", 34, 40)]),         # the time-lapse (one continuous take with the next)
    ("spr_tc",   None, 50, 1.0,   [("fall", FALL_K, 50)], [("gameplay", 40, 50)]), # 1x again; the fall on FALL_K
]


def dur_of(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def build(lang):
    TXT = os.path.join(OUTH, f"text_{lang}") + "/"
    WORK = os.path.join(OUTH, lang, "work"); os.makedirs(WORK, exist_ok=True)
    shots, overlays, t, k0, cuts = [], [], 0.0, None, []
    ins = []
    for i, (clip, src_in, k, spd, caps, tags) in enumerate(SHOTS):     # in-points first (a "fit" shot needs the next one's)
        if src_in is None:          # the fall shot: in-point so the fall lands on FALL_K
            src_in = round(FALL_SRC - (fr(kt(FALL_K)) - fr(kt(SHOTS[i - 1][2]))) * spd, 3)
        ins.append(src_in)
    for i, (clip, _, k, spd, caps, tags) in enumerate(SHOTS):
        end = fr(kt(k)); d = round(end - t, 4); src_in = ins[i]
        if spd == "fit": spd = round((ins[i + 1] - src_in) / d, 4)
        p = CLIPS + clip + ".mp4"; have = dur_of(p)
        assert src_in >= 0 and src_in + d * spd <= have - 0.04, (clip, src_in, d, spd, have)
        s = {"src": p, "in": src_in, "dur": d, "grade": "game", "amb": -90}
        if spd != 1.0: s["speed"] = spd
        shots.append(s); cuts.append((clip, t, end)); t = end
    t_end = t
    END_DUR = fr(RING + 0.35)
    shots.append({"title": {"bg": os.path.join(HERE, "../text/title_bg.jpg"), "text": TXT + "title_text.png", "soon": TXT + "title_soon.png",
                            "dur": round(END_DUR + 0.4, 3), "text_at": 0.5, "soon_at": 1.3}, "xf": 0.4, "xfk": "fadeblack"})
    total = t_end - 0.4 + END_DUR + 0.4

    def ov(png, a, b, fade=0.1):
        a, b = max(0.0, a), min(b, t_end - 0.4)       # never into the fade to the end card
        if b - a > 0.2: overlays.append({"png": TXT + png, "at": round(a, 3), "dur": round(b - a, 3), "fade": 0 if a == 0 else fade})
    # captions: merge a key's consecutive spans (the "tc" caption runs over two shots)
    spans = {}
    for _, _, _, _, caps, tags in SHOTS:
        for kind, lst in (("cap", caps), ("tag", tags)):
            for key, a, b in lst:
                spans.setdefault((kind, key), []).append([a, b])
    for (kind, key), lst in spans.items():
        lst.sort(); merged = [lst[0]]
        for a, b in lst[1:]:
            if a <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], b)
            else: merged.append([a, b])
        for a, b in merged:
            ov(f"{kind}_{key}.png", 0.0 if a == 0 else fr(kt(a)) + 0.05, fr(kt(b)) - 0.06)

    # sound: the game's own effects at the volleys, the crossbow fire, the collapse (scene sound is muted on the takes)
    S = []
    def add(path, at, db): S.append({"path": path, "at": round(max(0.0, at), 3), "db": db})
    st = {c: a for c, a, _ in reversed(cuts)}           # first start of each clip name (reversed: the earliest wins)
    starts = [a for _, a, _ in cuts]
    add(BSFX + "volley.wav", 0.0, -8); add(BSFX + "boom.wav", HIT_AT, -10)              # the hook: the battery looses
    for j, dt in enumerate((0.35, 0.6, 0.9, 1.3)): add(GSFX + f"arrow_hit_{j % 5 + 1}.wav", dt, -9)
    add(GSFX + "death_grunt_1.wav", 0.9, -14); add(GSFX + "death_grunt_3.wav", 1.5, -15)
    add(GSFX + "bow_release_1.wav", starts[1] + 0.3, -9); add(GSFX + "bow_release_1.wav", starts[1] + 1.6, -10)
    add(BSFX + "volley.wav", starts[2] + 0.2, -12)
    add(BSFX + "volley.wav", starts[3] + 0.1, -9); add(GSFX + "arrow_hit_2.wav", starts[3] + 0.6, -10); add(GSFX + "death_grunt_2.wav", starts[3] + 0.9, -14)
    add(GSFX + "bow_release_1.wav", starts[4] + 0.4, -11); add(GSFX + "arrow_hit_4.wav", starts[4] + 1.0, -12)
    add(GSFX + "building_collapse_1.wav", starts[4] + 1.8, -16)                         # an engine breaks
    add(GSFX + "bow_release_1.wav", starts[6] + 0.5, -10); add(GSFX + "arrow_hit_5.wav", starts[6] + 1.0, -12)
    t_fall = fr(kt(FALL_K))
    add(BSFX + "revenge/collapse_big.wav", t_fall - 0.05, -4); add(BSFX + "boom.wav", t_fall, -6)
    add(GSFX + "building_collapse_2.wav", t_fall + 0.1, -8); add(BSFX + "cheer.wav", t_fall + 0.5, -16)

    bed_p = bed(WORK, total, t_end)
    cfg = {"amb_db": -90, "crf": 18,
           "music": {"path": bed_p, "start": 0, "db": 0, "fade_in": 0.02, "fade_out": 0.05, "tail": 0.0},
           "shots": shots, "overlays": overlays, "sfx": S}
    json.dump(cfg, open(os.path.join(HERE, f"edl_spr_{lang}.json"), "w"), indent=1)
    tl = {"total": round(total, 3), "end_card": round(t_end, 3), "fall": t_fall,
          "cuts": [(c, round(a, 3), round(b, 3)) for c, a, b in cuts]}
    json.dump(tl, open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
    print(f"[{lang}] {len(shots) - 1} shots + end card -> {total:.2f}s  (fall {t_fall:.2f}, end card {t_end:.2f})")
    return cfg


def bed(WORK, total, t_end):
    """The march from HIT - HIT_AT, spliced at the end card's cut into the final cadence, faded to silence."""
    out = os.path.join(WORK, "bed.wav")
    s0 = HIT - HIT_AT; x1 = s0 + t_end; xf = 0.06
    fc = (f"[0:a]atrim=start={s0:.4f}:end={x1 + xf:.4f},asetpts=PTS-STARTPTS[a1];"
          f"[0:a]atrim=start={ENTER:.4f}:end={ENTER + RING + 0.4:.4f},asetpts=PTS-STARTPTS[a2];"
          f"[a1][a2]acrossfade=d={xf}:c1=tri:c2=tri,aformat=sample_rates=48000:channel_layouts=stereo,"
          f"afade=t=in:st=0:d=0.03,afade=t=out:st={t_end + RING - 2.2:.3f}:d=2.2:curve=qsin,apad,atrim=duration={total:.3f}[out]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC, "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s24le", out], check=True)
    return out


if __name__ == "__main__":
    build(sys.argv[1])
