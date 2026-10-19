#!/usr/bin/env python3
"""Edit list + music bed for the Bannockburn short, for ../chess/assemble_chess.py (assemble_v.py's EDL schema).

The cut is built on the narration: each VO line (vox/pick/<line>.wav) is placed after the previous one with a
set breath, and the cuts land on words inside the lines (the pauses are found with ffmpeg silencedetect, the
gap nearest a hint). The music is the intro film's march (art/source/intro/edit/music_march_decoded.m4a,
112.35 BPM, beat 0.53404 s), placed so that its full-range hit at 18.112 s lands on "attacked" (the cut to
the schiltron). Before the hit it is low-passed (day one, the setup); after it the march drives the cuts,
which snap to its beats. It drops under the aftermath line, comes back for the game, and on the cut to the end
card splices (on a beat, 60 ms crossfade) into the track's own final cadence (122.983 s), which is faded out
to true silence. The bed ducks under every VO line. The hook (the viewer's comment) plays over wind only.

FastH3's own audio is muted on every take (revenge lesson: it invents voices); the scene sound is the
reused SFX masters (sfx/; never arrow_flesh) plus an ffmpeg-made axe whoosh.

Usage: make_edl_bannockburn.py [es]   -> edl_bannockburn[_es].json, out/promo/bannockburn/[es/]work/{bed.wav,black.mp4,start.mp4}
Render: render_bannockburn.py [es]

The Spanish cut (lang "es", as the Wallace short): same pictures, re-timed on the Spanish narration (vox_es/pick), Spanish
text (text_es/), breaths x0.85 (the Spanish lines are longer). The split hints below are seconds into the EN takes; for
Spanish they are taken from ES_HINTS (measured on the picked takes with Whisper word times) or else scaled by the
take-length ratio.
"""
import json, math, os, re, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
OUTD = os.path.join(ROOT, "art/out/promo/bannockburn"); WORK = os.path.join(OUTD, "work"); os.makedirs(WORK, exist_ok=True)
MUSIC = os.path.join(ROOT, "art/source/intro/edit/music_march_decoded.m4a")
GEN = os.path.join(OUTD, "gen") + "/"          # FastH3 takes (rsynced from ~/fasth3_bannockburn/out)
CAP = os.path.join(OUTD, "clips") + "/"        # gameplay captures + title-screen stills
SFX = os.path.join(OUTD, "sfx") + "/"          # chess foley + sfx/revenge/ (revenge SA3 picks) + axe_whoosh
SFXG = os.path.join(ROOT, "art/out/sfx/game") + "/"
VOX = os.path.join(OUTD, "vox/pick") + "/"
TXT = os.path.join(HERE, "text") + "/"

B = 60 / 112.35
HIT = 18.112                 # the march's full-range hit (track time)
ENTER, RING = 122.983, 4.6   # the final cadence (track time) and how long it rings before the fade-out ends
MUTE = -90

def dur_of(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)

def gaps(p):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "silencedetect=n=-38dB:d=0.04", "-f", "null", "-"], capture_output=True, text=True)
    s = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]; e = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(s, e))

def split(line, hint):
    """Centre of the internal pause of a VO take nearest `hint` seconds (its phrasing split)."""
    g = [(a, b) for a, b in gaps(VOX + line + ".wav") if b - a >= 0.04 and a > 0.05]
    a, b = min(g, key=lambda ab: abs((ab[0] + ab[1]) / 2 - hint))
    return (a + b) / 2

# ---- the narration: line -> breath before it (s) -------------------------------------------------------
ORDER = [("l1", 2.4), ("l2", 0.45), ("l3", 0.3), ("l4", 0.35), ("l5", 0.3), ("l6", 1.05), ("l7", 0.35), ("l8", 0.3),
         ("l9", 0.5), ("l10", 0.5), ("l11", 0.35), ("l12", 0.35)]
# subtitles per line: keys, and the split hints (s into the take) where the caption changes
SUBS = {"l2": (["l2"], []), "l3": (["l3"], []), "l4": (["l4a", "l4b"], [3.5]), "l5": (["l5a", "l5b"], [1.5]),
        "l6": (["l6a", "l6b"], [1.0]), "l7": (["l7a", "l7b"], [2.7]), "l8": (["l8a", "l8b"], [1.4]),
        "l9": (["l9a", "l9b"], [1.1]), "l10": (["l10"], []), "l11": (["l11"], []), "l12": (["l12a", "l12b"], [0.93])}

LANG = "en"
VOX_EN = VOX
# line -> [seconds into the ES take], measured on the picked takes (vox_es/pick, Whisper large-v3 word times and the
# silencedetect gaps): the caption splits, and l3's cut to the king, on "...dos, | tal vez tres veces" (the Spanish line
# names Bruce only at its end, too late for the host shot to hold)
ES_HINTS = {"l3": [1.5], "l4": [3.73], "l5": [1.77], "l6": [0.95], "l7": [2.74], "l8": [1.88], "l9": [1.06], "l12": [1.02]}
ES_HIT = 3.54          # l6 "...Sus lanceros | atacaron": no pause before the word, so its onset is given directly

def set_lang(lang):
    """Point the module at one language's narration, text and work folder (EN is the default and unchanged)."""
    global LANG, VOX, TXT, WORK
    LANG = lang
    if lang == "es":
        VOX = os.path.join(OUTD, "vox_es/pick") + "/"; TXT = os.path.join(HERE, "text_es") + "/"
        WORK = os.path.join(OUTD, "es", "work"); os.makedirs(WORK, exist_ok=True)

def H(line, sec, i=0):
    """A split hint given in seconds into the EN take, for the current language."""
    if LANG == "en": return sec
    if line in ES_HINTS and i < len(ES_HINTS[line]): return ES_HINTS[line][i]
    return sec / dur_of(VOX_EN + line + ".wav") * dur_of(VOX + line + ".wav")

def timeline():
    V, t = {}, 0.0
    for ln, breath in ORDER:
        if LANG == "es" and ln not in ("l1", "l6"): breath *= 0.85     # the Spanish lines are longer: shorter breaths
        d = dur_of(VOX + ln + ".wav")
        at = (breath if ln == "l1" else t + breath)
        V[ln] = {"at": round(at, 3), "dur": d, "end": at + d}
        t = at + d
    return V

def make_whoosh():
    """The axe's swing: pink noise, band-limited, swelling in and cut off (no GPU, no model)."""
    p = SFX + "axe_whoosh.wav"
    if not os.path.exists(p):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=d=0.6:c=pink:r=48000:a=0.9", "-af",
                        "highpass=f=350,lowpass=f=2600,bandpass=f=900:width_type=o:w=2,afade=t=in:st=0:d=0.38:curve=exp,"
                        "afade=t=out:st=0.4:d=0.2:curve=exp,volume=6dB,aformat=channel_layouts=stereo", p], check=True)
    return p

def reframe(name, x, y, w, h):
    """A take cropped to (x, y, w, h) of its 768x1344 frame and scaled back up, into work/ (e_flee2: keeps the
    garbled pennon H3 grew at the top right out of frame)."""
    p = os.path.join(WORK, f"{name}_crop.mp4")
    if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(GEN + name + ".mp4"):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", GEN + name + ".mp4", "-vf", f"crop={w}:{h}:{x}:{y},scale=768:1344:flags=lanczos",
                        "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", p], check=True)
    return p

def mud(name):
    """e_bog: H3 drew the splashes as glossy yellow blobs; the yellows of the lower 2/3 of the frame (below
    the banner, whose gold lions stay untouched) are desaturated and darkened so they read as muddy water."""
    p = os.path.join(WORK, f"{name}_mud.mp4")
    if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(GEN + name + ".mp4"):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", GEN + name + ".mp4", "-filter_complex",
                        "[0:v]split[a][b];[b]crop=768:880:0:464,huesaturation=colors=y:saturation=-1:intensity=-0.35:strength=6[c];"
                        "[a][c]overlay=0:464,format=yuv420p", "-an", "-c:v", "libx264", "-crf", "12", p], check=True)
    return p

def make_black():
    p = os.path.join(WORK, "black.mp4")
    if not os.path.exists(p):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x050403:s=1080x1920:r=30:d=2", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", p], check=True)
    return p

def make_start(switch):
    """The real title screen: Scotland selected (its button glow pulsing a/b), then England from `switch` s."""
    p = os.path.join(WORK, "start.mp4"); lst = os.path.join(WORK, "start.txt"); seq, t, k = [], 0.0, 0
    while t < 6.0:
        c = 0 if t < switch else 1
        seq.append(f"file '{CAP}start_c{c}_{'ab'[k % 2]}.png'\nduration 0.55\n"); t += 0.55; k += 1
        if c == 0 and t + 0.55 > switch and t < switch:   # land the switch exactly
            seq.append(f"file '{CAP}start_c0_{'ab'[k % 2]}.png'\nduration {switch - t:.3f}\n"); t = switch; k = 0
    seq.append(f"file '{CAP}start_c1_a.png'\n")
    open(lst, "w").write("".join(seq))
    # framed on the picker: the 1080x1920 stills scaled 1.6x and cropped so "Choose your banner" sits mid-frame, below the title
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-vf", "fps=30,scale=1728:3072:flags=lanczos,crop=1080:1920:26:1152,format=yuv420p",
                    "-c:v", "libx264", "-crf", "12", "-t", "6", p], check=True)
    return p

def build(music_db=0.0, lang="en"):
    set_lang(lang)
    V = timeline()
    sp = {ln: [V[ln]["at"] + split(ln, H(ln, h, i)) for i, h in enumerate(SUBS[ln][1])] for ln in SUBS}     # absolute split times
    hit_t = V["l6"]["at"] + (ES_HIT if LANG == "es" else split("l6", 3.13)) + 0.02          # "...spearmen | attacked": the march's hit lands on the word
    M0 = hit_t - HIT                                          # timeline time of the track's 0
    def kt(k): return hit_t + k * B
    def snap(x): return kt(round((x - hit_t) / B))
    # ---- picture: (shot, end time) -----------------------------------------------------------------------
    def g(name, i, **kw): return dict(src=GEN + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "default"), amb=MUTE, **kw)
    def gp(src, i, **kw): return dict(src=src, **{"in": i}, grade=kw.pop("grade", "game"), amb=MUTE, **kw)
    end_bruce = sp["l4"][0] - 0.05                            # de Bohun charges on "...and charged"
    end_bohun = sp["l5"][0] + 0.05                            # "...and swung his axe": the swing
    end_axe = V["l5"]["end"] + 0.12                           # cut on the swing (the axe at the top), no blow shown
    end_black = end_axe + 0.5
    EDIT = [
        (g("e_castle", 0.0, z0=1.0, z1=1.04),                 V["l2"]["at"] - 0.2),
        (g("e_host", 0.1, speed=0.85),                                   V["l3"]["at"] + H("l3", 1.35)),          # cut to the king on "Bruce's"
        (g("s_bruce", 0.0, speed=0.75),                        end_bruce),
        (g("e_bohun", "land"),                                 end_bohun),
        (g("s_axe", "end"),                                    end_axe),
        (dict(src=make_black(), **{"in": 0.0}, grade="none", amb=MUTE), end_black),
        (g("s_kneel", 0.0),                                    hit_t),                         # the hit: the schiltron attacks
        (g("s_spears", 0.1),                                   snap(sp["l7"][0] + 0.05)),
        (dict(src=mud("e_bog"), **{"in": 0.3}, grade="default", amb=MUTE),                                      snap(sp["l8"][0])),             # "Edward fled the field."
        (dict(src=reframe("e_flee2", 0, 288, 549, 960), **{"in": 0.1}, grade="default", amb=MUTE), snap(sp["l9"][0])),             # "The war went on." over the flight
        (g("s_banner", 0.0, speed=0.8),                        snap(V["l10"]["at"] - 0.1)),
        (gp(CAP + "faceoff.mp4", 0.7, z0=1.0, z1=1.06),         snap(V["l11"]["at"] - 0.1)),
        (g("g_scots", 0.0, grade="none"),                      snap(V["l12"]["at"] - 0.15)),
    ]
    exit_k = math.ceil((V["l12"]["end"] + 0.45 - hit_t) / B)        # leave the march on this beat: the end card
    t_end = round(kt(exit_k) * 30) / 30
    start_in = 0.0
    switch = sp["l12"][0] - EDIT[-1][1]                         # "...or three lions?": England's button lights
    EDIT.append((gp(make_start(switch + 0.05), start_in, z0=1.0, z1=1.06, grade="none"), t_end))
    shots, names, overlays, t = [], [], [], 0.0
    for s, end in EDIT:
        end = round(end * 30) / 30                     # cuts on the 30 fps frame grid (segments are whole frames)
        s = dict(s); d = round(end - t, 4); spd = s.get("speed", 1.0); names.append(os.path.basename(s["src"]).split(".")[0])
        if os.environ.get("BK_DRY") and not os.path.exists(s["src"]): s["src"] = GEN + "s_axe.mp4"   # dry run before all takes are in
        have = dur_of(s["src"])
        if s["in"] == "end": s["in"] = round(max(0.0, have - 0.08 - d * spd), 3)              # the take's last moment on the cut
        if s["in"] == "land": s["in"] = round(max(0.0, min(have - 0.08 - d * spd, 1.0)), 3)
        s["dur"] = d
        if s["in"] + d * spd > have - 0.04 and LANG != "en":     # the longer Spanish lines: slow a short take to fit (as Wallace)
            s["speed"] = spd = round((have - 0.06 - s["in"]) / d, 3); print(f"  {names[-1]}: speed -> {spd}")
            assert spd > 0.6, (names[-1], spd)
        assert s["in"] + d * spd <= have - 0.04, (s["src"], s["in"], d, have)
        shots.append(s); t = end
    starts = [0.0]
    for s in shots[:-1]: starts.append(starts[-1] + s["dur"])
    cut = {n: (a, a + s["dur"]) for n, s, a in zip(names, shots, starts)}
    END_DUR = round((RING + 0.35) * 30) / 30
    shots.append({"title": {"bg": TXT + "end_bg.jpg", "text": TXT + "end_text.png", "soon": TXT + "end_soon.png",
                            "dur": round(END_DUR + 0.4, 3), "text_at": 0.5, "soon_at": 1.3}, "xf": 0.4, "xfk": "fadeblack"})
    total = t_end - 0.4 + END_DUR + 0.4
    # ---- text --------------------------------------------------------------------------------------------
    def ov(png, a, b, fade=0.1): overlays.append({"png": TXT + png, "at": round(a, 3), "dur": round(b - a, 3), "fade": fade})
    ov("hook_comment.png", 0.0, V["l1"]["at"] - 0.1, 0)
    ov("title_place.png", V["l1"]["at"] - 0.05, cut["e_castle"][1] - 0.1, 0.15)
    ov("tag_day1.png", cut["s_bruce"][0] + 0.9, cut["e_bohun"][1] - 0.05)
    ov("tag_day2.png", cut["s_kneel"][0] + 0.2, cut["s_spears"][1])
    ov("tag_gameplay.png", *cut["faceoff"], 0.08)
    # (no tag on the title screen: the tag sat on the game's own tagline, and the picker labels itself)
    subs = []
    for ln, (keys, _) in SUBS.items():
        b = [V[ln]["at"] - 0.1] + [x - 0.05 for x in sp[ln]] + [V[ln]["end"] + 0.3]
        for i, k in enumerate(keys): subs.append([k, b[i], b[i + 1]])
    subs.sort(key=lambda x: x[1])
    for i in range(len(subs) - 1): subs[i][2] = min(subs[i][2], subs[i + 1][1] - 0.06)   # never overlap
    for k, a, b in subs: ov(f"sub_{k}.png", a, b, 0.08)
    ov("note_numbers.png", V["l3"]["at"] + 0.3, V["l3"]["end"] + 0.25)
    # ---- sound -------------------------------------------------------------------------------------------
    S = []
    def add(path, at, db): S.append({"path": path, "at": round(max(0.0, at), 3), "db": db})
    R = SFX + "revenge/"
    add(R + "wind_cold.wav", 0.0, -18); add(SFX + "boom.wav", V["l1"]["at"] - 0.08, -13)                 # the place name lands
    add(R + "army_march.wav", cut["e_host"][0], -17); add(R + "hooves_walk.wav", cut["e_host"][0], -17)
    add(R + "wind_cold.wav", cut["s_bruce"][0], -22); add(R + "hooves_walk.wav", cut["s_bruce"][0] + 0.5, -24)
    add(R + "hooves_gallop.wav", cut["e_bohun"][0] - 0.25, -9)
    add(make_whoosh(), cut["s_axe"][1] - 0.5, -5)                                                # the swing; cut before it lands
    add(R + "wind_cold.wav", cut["s_kneel"][0], -21)
    add(SFX + "boom.wav", hit_t, -5); add(SFX + "march.wav", hit_t + 0.05, -10)
    add(R + "army_march.wav", hit_t, -14)
    add(SFX + "hooves.wav", cut["e_bog_mud"][0], -12); add(R + "hooves_gallop.wav", cut["e_bog_mud"][0] + 0.4, -16)
    add(SFX + "boom.wav", cut["e_bog_mud"][0], -11)
    add(R + "hooves_gallop.wav", cut["e_flee2_crop"][0], -11)
    add(SFX + "cheer.wav", cut["s_banner"][0] + 1.2, -15); add(R + "wind_cold.wav", cut["s_banner"][0], -22)
    add(R + "army_march.wav", cut["faceoff"][0], -19)
    add(R + "wind_cold.wav", cut["g_scots"][0], -22); add(R + "army_march.wav", cut["g_scots"][0], -23)
    add(R + "sword_draw.wav", cut["start"][0] + switch, -15)
    sfx = S + [{"path": VOX + ln + ".wav", "at": V[ln]["at"], "db": -1} for ln, _ in ORDER]
    # ---- music bed ---------------------------------------------------------------------------------------
    spans = [(V[ln]["at"], V[ln]["end"]) for ln, _ in ORDER]
    bed_p = bed(total, M0, hit_t, kt(exit_k), t_end, spans, (V["l9"]["at"] - 0.3, V["l9"]["end"] + 0.2))
    cfg = {"amb_db": MUTE, "crf": 18,
           "music": {"path": bed_p, "start": 0, "db": music_db, "fade_in": 0.02, "fade_out": 0.05, "tail": 0.0},
           "shots": shots, "overlays": overlays, "sfx": sfx}
    json.dump(cfg, open(os.path.join(HERE, "edl_bannockburn.json" if LANG == "en" else f"edl_bannockburn_{LANG}.json"), "w"), indent=1)
    tl = {"total": round(total, 3), "hit": round(hit_t, 3), "M0": round(M0, 3), "exit_k": exit_k, "end_card": round(t_end, 3),
          "vo": {k: (v["at"], round(v["end"], 3)) for k, v in V.items()}, "cuts": {k: (round(a, 3), round(b, 3)) for k, (a, b) in cut.items()},
          "subs": [(k, round(a, 3), round(b, 3)) for k, a, b in subs]}
    json.dump(tl, open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
    print(f"{len(shots) - 1} shots + end card -> {total:.2f}s  (hit {hit_t:.2f}, music from {M0:.2f}, end card {t_end:.2f})")
    return cfg

def bed(total, M0, hit_t, x_t, t_end, spans, drop):
    """March from timeline M0: low-passed until the hit, ducked under the VO (deeper under the aftermath line),
    spliced into the final cadence at the end card, faded to silence. Rendered with ffmpeg only."""
    out = os.path.join(WORK, "bed.wav")
    x1 = x_t - M0                                              # track time where the march is left (a beat)
    xf = 0.06
    def w(a, b, r1, r2):   # 0..1 window, ramps r1 in / r2 out
        return f"clip(min((t-({a - r1:.3f}))/{r1},(({b + r2:.3f})-t)/{r2}),0,1)"
    ducks = [(a - 0.1, b + 0.15, -9.0) for a, b in spans if not (drop[0] <= a <= drop[1])] + [(drop[0], drop[1], -15.0)]
    gain = "*".join(f"(1-{1 - 10 ** (db / 20):.4f}*{w(a, b, 0.18, 0.35)})" for a, b, db in ducks)
    lp_end = hit_t - M0
    fc = (f"[0:a]atrim=start=0:end={x1 + xf:.4f},asetpts=PTS-STARTPTS[a1];"
          f"[0:a]atrim=start={ENTER:.4f}:end={ENTER + RING + 0.4:.4f},asetpts=PTS-STARTPTS[a2];"
          f"[a1][a2]acrossfade=d={xf}:c1=tri:c2=tri,aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[m1][m2];"
          f"[m1]lowpass=f=1200,lowpass=f=1200,volume=-2dB,afade=t=out:st={lp_end - 0.04:.3f}:d=0.06[lp];"
          f"[m2]afade=t=in:st={lp_end - 0.03:.3f}:d=0.05[full];"
          f"[lp][full]amix=inputs=2:normalize=0,afade=t=in:st=0:d=2.5[mx];"
          # the track starts at M0: silence concatenated in front (adelay after this asplit/amix came out ignored)
          f"anullsrc=r=48000:cl=stereo,atrim=duration={M0:.4f}[sil];[sil][mx]concat=n=2:v=0:a=1,"
          f"volume=eval=frame:volume='{gain}',"
          f"afade=t=out:st={t_end + RING - 2.2:.3f}:d=2.2:curve=qsin,apad,atrim=duration={total:.3f}[out]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC, "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s24le", out], check=True)
    return out

if __name__ == "__main__":
    import sys
    build(lang=sys.argv[1] if len(sys.argv) > 1 else "en")
