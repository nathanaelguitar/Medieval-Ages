#!/usr/bin/env python3
"""Edit list + music bed for "The Hundred Years' War, deeper", ES (lead) or EN (the wallace2 recipe,
../wallace2/make_edl_w2.py, for ../chess/assemble_chess.py via ../bannockburn/assemble_bannockburn.py). The battles are
shown in the game at the moment the narration tells them: the French charge into the longbows at Crécy (cr_volley),
the knights into the Archer Stakes at Agincourt (ag_stakes, the owner's ask), the field on the close (ag_wide).

The guns beat (Formigny 1450, Castillon 1453: lines l9-l11, shots b_guns, x_castillon) is self-contained: GUNS=0 in the
environment cuts it (narration, shots, titles and SFX) and the rest of the edit re-times itself from the VO.

Music: the owner's "Siege of the Iron Gate" (art/source/promo/music/Siege_of_the_Iron_Gate.mp3, 62.1 s, 120 BPM,
phrases every 8 s from 8.0 s; a near-silent break 40.5-43.9 s; the full-band hit 44.02 s; the ending 52.0-59.3 s).
Placed so the break falls under "Francia parecía perdida..." and the hit lands on Joan of Arc (the cut to j_joan);
after the hit's 8 s the bed splices (bar-aligned, 60 ms crossfades) back into the body (from 24.0 s) for as long as
the edit needs, then into the ending (52.0 s) on the cut to the end card, faded to silence. Ducked -9 dB under the VO.

Usage: make_edl_hd.py es|en   -> edl_hd_<lang>.json, art/out/promo/hyw_deep/<lang>/work/...    Render: render_hd.py
"""
import json, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
OUTH = os.path.join(ROOT, "art/out/promo/hyw_deep")
MUSIC = os.path.join(ROOT, "art/source/promo/music/Siege_of_the_Iron_Gate.mp3")
GEN = os.path.join(OUTH, "gen") + "/"
CAP = os.path.join(OUTH, "clips") + "/"
SFX = os.path.join(ROOT, "art/out/promo/bannockburn/sfx") + "/"
B = 0.5                       # 120 BPM
HIT, BREAK0 = 44.02, 40.5     # the full-band hit after the break
BODY, ENDING, END_LEN = 24.02, 52.02, 7.3
RING = END_LEN - 0.2
MUTE = -90
GUNS = os.environ.get("GUNS", "1") != "0"
LINES = ["l0", "l1", "l2", "l3", "l4", "l5", "l6", "l7", "l8"] + (["l9", "l10", "l11"] if GUNS else []) + ["l12"]
BREATH = {"l0": 0.3, "l2": 0.45, "l4": 0.5, "l6": 0.5, "l7": 0.55, "l8": 0.45, "l10": 0.45, "l11": 0.4, "l12": 0.5}
SUBS = {"l1": (["l1a", "l1b"], {"es": [0.62], "en": [0.68]}), "l2": (["l2"], []), "l3": (["l3"], []), "l4": (["l4"], []),
        "l5": (["l5a", "l5b"], {"es": [0.4], "en": [0.5]}), "l6": (["l6a", "l6b"], {"es": [0.3], "en": [0.3]}),
        "l7": (["l7a", "l7b"], {"es": [0.3], "en": [0.3]}), "l8": (["l8a", "l8b"], {"es": [0.68], "en": [0.65]}),
        "l9": (["l9"], []), "l10": (["l10a", "l10b"], {"es": [0.72], "en": [0.68]}), "l11": (["l11a", "l11b"], {"es": [0.6], "en": [0.55]}),
        "l12": (["l12a", "l12b"], {"es": [0.62], "en": [0.55]})}
if not GUNS:
    for k in ("l9", "l10", "l11"): SUBS.pop(k)
HOOK_AT = {"es": 0.45, "en": 0.45}
PLACE_AT = {"l2": {"es": 0.42, "en": 0.3}, "l4": {"es": 0.4, "en": 0.3}, "l10": {"es": 0.3, "en": 0.25}, "l11": {"es": 0.3, "en": 0.28}}


def dur_of(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def gaps(p):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "silencedetect=n=-38dB:d=0.04", "-f", "null", "-"], capture_output=True, text=True)
    s = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]; e = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(s, e))


def build(lang, music_db=0.0):
    OUTD = os.path.join(OUTH, lang); WORK = os.path.join(OUTD, "work"); os.makedirs(WORK, exist_ok=True)
    VOX = os.path.join(OUTH, f"vox_{lang}/pick") + "/"
    TXT = os.path.join(OUTH, f"text_{lang}") + "/"

    def split(line, frac):
        p = VOX + line + ".wav"; hint = frac * dur_of(p)
        g = [(a, b) for a, b in gaps(p) if b - a >= 0.04 and a > 0.05]
        if not g: return hint
        a, b = min(g, key=lambda ab: abs((ab[0] + ab[1]) / 2 - hint))
        return (a + b) / 2

    V, t = {}, 0.0
    for ln in LINES:
        br = BREATH.get(ln, 0.32); d = dur_of(VOX + ln + ".wav"); at = br if ln == "l0" else t + br
        V[ln] = {"at": round(at, 3), "dur": d, "end": at + d}; t = at + d
    hint = lambda ln: SUBS[ln][1][lang] if isinstance(SUBS[ln][1], dict) else SUBS[ln][1]
    sp = {ln: [V[ln]["at"] + split(ln, h) for h in hint(ln)] for ln in SUBS}
    hook2 = V["l0"]["at"] + split("l0", HOOK_AT[lang])
    pl = {ln: V[ln]["at"] + split(ln, PLACE_AT[ln][lang]) for ln in PLACE_AT if ln in V}
    hit_t = V["l7"]["at"] - 0.1                                     # Joan of Arc: the hit after the break
    M0 = hit_t - HIT                                                 # timeline time of track 0
    def kt(k): return hit_t + k * B
    def snap(x): return kt(round((x - hit_t) / B)) if x > hit_t + 0.2 else x

    def g(name, i, **kw): return dict(src=GEN + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "default"), amb=MUTE, **kw)
    def gp(name, i, **kw): return dict(src=CAP + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "game"), amb=MUTE, **kw)
    EDIT = [
        (g("c_ridge2", 0.0, speed=0.85),    V["l1"]["at"] - 0.1),          # the hook: the longbows loose
        (g("h_claim", 0.0, speed=0.85),     V["l2"]["at"] - 0.1),          # Edward III and the second crown
        (g("c_fall", 0.0, speed=0.85),      V["l3"]["at"] - 0.1),          # Crécy: the charge under the arrows
        (gp("cr_volley", 0.5, speed=0.9),   V["l4"]["at"] - 0.1),          # GAME: the charges fall under the longbows
        (g("a_mud2", 0.0, speed=0.85),      V["l5"]["at"] + 0.45 * V["l5"]["dur"]),   # Agincourt: rain and mud
        (gp("ag_stakes", 0.4, speed=0.9),   V["l6"]["at"] - 0.1),          # GAME: the knights into the Archer Stakes
        (g("f_lost", 0.0, speed=0.85),      hit_t),                         # "France seemed lost..." (the music's break)
        (g("j_joan", 0.0, speed=0.85),      snap(V["l8"]["at"] - 0.1)),    # Joan of Arc, Orléans (the hit)
        (g("g_muster", 0.0, speed=0.85),    snap(V[LINES[LINES.index("l8") + 1]]["at"] - 0.1)),   # the standing army
    ]
    if GUNS:
        EDIT += [
            (g("b_guns", 0.0, speed=0.85),      snap(sp["l10"][0])),         # the Bureau guns; Formigny
            (g("g_muster", 3.2, speed=0.8),     snap(V["l11"]["at"] - 0.1)), # "...and the cavalry rode them down": the lances fall
            (g("x_castillon", 0.0, speed=0.85), snap(sp["l11"][0])),         # Castillon; the end of the war
            (g("x_calais", 0.0, speed=0.85),    snap(V["l12"]["at"] - 0.1)), # only Calais left
        ]
    exit_k = math.ceil((V["l12"]["end"] + 0.6 - hit_t) / B)
    t_end = round(kt(exit_k) * 30) / 30
    EDIT.append((gp("ag_wide", 0.5, speed=0.9), t_end))                     # GAME: the campaign, playable now
    shots, names, overlays, t = [], [], [], 0.0
    blk = os.path.join(WORK, "black.mp4")
    if not os.path.exists(blk):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30:d=8", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", blk], check=True)
    for s, end in EDIT:
        end = round(end * 30) / 30
        s = dict(s); d = round(end - t, 4); spd = s.get("speed", 1.0); nm = os.path.basename(s["src"]).split(".")[0]
        if nm in names: nm += "_b"
        names.append(nm)
        if os.environ.get("HD_DRY") and not os.path.exists(s["src"]): s["src"] = blk
        have = dur_of(s["src"])
        if s["in"] + d * spd > have - 0.04:
            s["speed"] = spd = round((have - 0.06 - s["in"]) / d, 3); print(f"  {nm}: speed -> {spd}")
        s["dur"] = d
        assert d > 0.3 and (spd > 0.45 or os.environ.get("HD_DRY")), (nm, d, spd)
        shots.append(s); t = end
    starts = [0.0]
    for s in shots[:-1]: starts.append(starts[-1] + s["dur"])
    cut = {n: (a, a + s["dur"]) for n, s, a in zip(names, shots, starts)}
    END_DUR = round((RING + 0.35) * 30) / 30
    shots.append({"title": {"bg": TXT + "end_bg.jpg", "text": TXT + "end_text.png", "soon": TXT + "end_cta.png",
                            "dur": round(END_DUR + 0.4, 3), "text_at": 0.5, "soon_at": 1.3}, "xf": 0.4, "xfk": "fadeblack"})
    total = t_end - 0.4 + END_DUR + 0.4

    def ov(png, a, b, fade=0.1): overlays.append({"png": TXT + png, "at": round(a, 3), "dur": round(b - a, 3), "fade": fade})
    ov("hook_1.png", 0.05, hook2 - 0.08, 0)
    ov("hook_2.png", hook2 - 0.08, cut["c_ridge2"][1] - 0.05, 0)
    ov("tag_claim.png", cut["h_claim"][0] + 0.1, cut["h_claim"][1] - 0.05, 0.1)
    ov("place_crecy.png", V["l2"]["at"] - 0.1, pl["l2"] - 0.05, 0.1)
    ov("tag_crecy.png", cut["c_fall"][0] + 0.1, cut["cr_volley"][1] - 0.05, 0.1)
    ov("place_agincourt.png", V["l4"]["at"] - 0.1, pl["l4"] - 0.05, 0.1)
    ov("tag_agincourt.png", cut["a_mud2"][0] + 0.1, cut["ag_stakes"][1] - 0.05, 0.1)
    ov("place_orleans.png", cut["j_joan"][0] + 0.1, cut["j_joan"][0] + 1.8, 0.12)
    ov("tag_orleans.png", cut["j_joan"][0] + 0.1, cut["j_joan"][1] - 0.05, 0.1)
    if GUNS:
        ov("place_formigny.png", V["l10"]["at"] - 0.1, pl["l10"] - 0.05, 0.1)
        ov("tag_formigny.png", V["l10"]["at"] - 0.1, cut["g_muster_b"][1] - 0.05, 0.1)
        ov("place_castillon.png", V["l11"]["at"] - 0.1, pl["l11"] - 0.05, 0.1)
        ov("tag_castillon.png", V["l11"]["at"] - 0.1, cut["x_castillon"][1] - 0.05, 0.1)
    for gname in ("cr_volley", "ag_stakes", "ag_wide"):
        ov("tag_gameplay.png", cut[gname][0], cut[gname][1], 0.06)
    subs = []
    for ln, (keys, _) in SUBS.items():
        a0 = (pl[ln] - 0.05) if ln in pl else V[ln]["at"] - 0.1
        bnd = [a0] + [x - 0.05 for x in sp[ln]] + [V[ln]["end"] + 0.3]
        if ln in ("l10", "l11"): bnd = [pl[ln] - 0.05] + [x - 0.05 for x in sp[ln]] + [V[ln]["end"] + 0.3]
        for i, k in enumerate(keys): subs.append([k, bnd[i], bnd[i + 1]])
    subs.sort(key=lambda x: x[1])
    for i in range(len(subs) - 1): subs[i][2] = min(subs[i][2], subs[i + 1][1] - 0.06)
    subs[-1][2] = min(subs[-1][2], t_end - 0.05)
    for k, a, b in subs: ov(f"sub_{k}.png", a, b, 0.08)
    cuts_t = [round(a, 3) for a in starts[1:]] + [round(t_end, 3)]
    for o in overlays:
        a, b = o["at"], o["at"] + o["dur"]
        for c in cuts_t:
            if c < b < c + 0.3 and a < c - 0.3: b = c
            if c - 0.3 < a < c and b > c + 0.3: a = c
        o["at"], o["dur"] = round(a, 3), round(b - a, 3)

    S = []
    def add(path, at, db): S.append({"path": path, "at": round(max(0.0, at), 3), "db": db})
    R = SFX + "revenge/"
    add(SFX + "volley.wav", 0.05, -6); add(SFX + "boom.wav", 0.1, -10); add(SFX + "volley.wav", 1.6, -11)   # the hook
    add(R + "fire_embers.wav", cut["h_claim"][0], -20)
    add(SFX + "volley.wav", cut["c_fall"][0] + 0.1, -8); add(R + "hooves_gallop.wav", cut["c_fall"][0], -10)
    add(R + "hooves_gallop.wav", cut["cr_volley"][0], -13); add(SFX + "volley.wav", cut["cr_volley"][0] + 0.6, -11)
    add(R + "rain_heavy.wav", cut["a_mud2"][0], -14); add(R + "wind_cold.wav", cut["a_mud2"][0], -22)
    add(R + "hooves_gallop.wav", cut["ag_stakes"][0], -12); add(R + "anvil.wav", cut["ag_stakes"][0] + 1.4, -20); add(SFX + "volley.wav", cut["ag_stakes"][0] + 0.3, -12)
    add(R + "rain_heavy.wav", cut["f_lost"][0], -17); add(R + "wind_cold.wav", cut["f_lost"][0], -19)
    add(SFX + "cheer.wav", cut["j_joan"][0] + 0.1, -11); add(R + "hooves_walk.wav", cut["j_joan"][0], -15)
    add(R + "hooves_walk.wav", cut["g_muster"][0], -14); add(R + "army_march.wav", cut["g_muster"][0], -18)
    if GUNS:
        add(SFX + "boom.wav", cut["b_guns"][0] + 0.25, -4); add(SFX + "boom.wav", cut["b_guns"][0] + 2.6, -8)
        add(R + "hooves_gallop.wav", cut["g_muster_b"][0], -10)
        for k in range(4): add(SFX + "boom.wav", cut["x_castillon"][0] + 0.2 + 0.7 * k, -6 - 2 * k)
        add(R + "wind_cold.wav", cut["x_calais"][0], -18)
    add(R + "hooves_gallop.wav", cut["ag_wide"][0], -15); add(SFX + "volley.wav", cut["ag_wide"][0] + 0.4, -13)
    sfx = S + [{"path": VOX + ln + ".wav", "at": V[ln]["at"], "db": -1} for ln in LINES]

    spans = [(V[ln]["at"], V[ln]["end"]) for ln in LINES]
    bed_p = bed(WORK, total, M0, hit_t, t_end, spans)
    cfg = {"amb_db": MUTE, "crf": 18,
           "music": {"path": bed_p, "start": 0, "db": music_db, "fade_in": 0.02, "fade_out": 0.05, "tail": 0.0},
           "shots": shots, "overlays": overlays, "sfx": sfx}
    json.dump(cfg, open(os.path.join(HERE, f"edl_hd_{lang}.json"), "w"), indent=1)
    tl = {"total": round(total, 3), "hit": round(hit_t, 3), "M0": round(M0, 3), "end_card": round(t_end, 3), "guns": GUNS,
          "vo": {k: (v["at"], round(v["end"], 3)) for k, v in V.items()}, "cuts": {k: (round(a, 3), round(b, 3)) for k, (a, b) in cut.items()}}
    json.dump(tl, open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
    print(f"[{lang}] {len(shots) - 1} shots + end card -> {total:.2f}s  (hit {hit_t:.2f}, music from {M0:.2f}, end card {t_end:.2f})")
    return cfg, OUTD


def bed(WORK, total, M0, hit_t, t_end, spans):
    """Siege of the Iron Gate: track time = timeline - M0 up to the hit + 8 s; then the body from BODY for as long as
    needed (bar-aligned), then the ENDING on the end card. Segments joined with 60 ms crossfades; ducked under the VO."""
    out = os.path.join(WORK, "bed.wav")
    s0 = max(0.0, -M0); lead = max(0.0, M0)
    xf = 0.06
    a_end = HIT + 8.0                                              # 52.02: the hit's 8 s
    t_a_end = hit_t + 8.0
    need = t_end - t_a_end                                         # the body's length (may be <= 0)
    segs = [(s0, a_end)]
    if need > 0.3: segs.append((BODY, BODY + need))
    segs.append((ENDING, ENDING + END_LEN))
    if need <= 0.3:                                                 # the end card comes before the hit's 8 s run out
        segs = [(s0, HIT + max(0.5, t_end - hit_t)), (ENDING, ENDING + END_LEN)]
    fc = "".join(f"[0:a]atrim=start={a:.4f}:end={b + xf:.4f},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo[s{i}];"
                 for i, (a, b) in enumerate(segs))
    prev = "s0"
    for i in range(1, len(segs)):
        fc += f"[{prev}][s{i}]acrossfade=d={xf}:c1=tri:c2=tri[x{i}];"; prev = f"x{i}"
    def w(a, b, r1, r2): return f"clip(min((t-({a - r1:.3f}))/{r1},(({b + r2:.3f})-t)/{r2}),0,1)"
    gain = "*".join(f"(1-{1 - 10 ** (-9.0 / 20):.4f}*{w(a - 0.1, b + 0.15, 0.18, 0.35)})" for a, b in spans)
    fc += (f"[{prev}]afade=t=in:st=0:d=1.0" + (f"[mx];anullsrc=r=48000:cl=stereo,atrim=duration={lead:.4f}[sil];[sil][mx]concat=n=2:v=0:a=1," if lead > 0 else ",")
           + f"volume=eval=frame:volume='{gain}',afade=t=out:st={t_end + END_LEN - 2.4:.3f}:d=2.2:curve=qsin,apad,atrim=duration={total:.3f}[out]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC, "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s24le", out], check=True)
    return out


if __name__ == "__main__":
    build(sys.argv[1])
