#!/usr/bin/env python3
"""Edit list + music bed for "Wallace: what came after the legend", ES (lead) or EN: the longbow Short's recipe
(../longbow_epic/make_edl_lbe.py, for ../chess/assemble_chess.py via ../bannockburn/assemble_bannockburn.py), with
the battles shown in the game at the moment the narration tells them (the owner's 2026-10-20 direction):
Stirling Bridge's trapped vanguard (st_trap), Falkirk's schiltron holding against the knights (fk_ring), then the
longbowmen shooting it apart (fk_bows), and Bannockburn's schiltrons advancing on the close (bk_adv). Every take is
fresh: the FastH3 shots in gen/ (gen_yaml_w2.py) and the campaign captures in clips/ (scenes_w2.py).

The cut is built on the narration (vox_<lang>/pick/<line>.wav): each line follows the previous one with a set breath,
and subtitle/cut splits land on the pause nearest a hint (fraction of the take; silencedetect).
Music: the game's intro theme (the march of the intro film, 112.35 BPM), as the Spanish Wallace reel that took off:
its full-range hit (18.112 s) lands on "El puente de Stirling" (the cut to the bridge), low-passed under the hook,
cuts after it snap to its beats; the final cadence (122.983 s) on the end card, faded to true silence; ducked -9 dB
under the VO. FastH3's own audio is muted; the scene sound is the Bannockburn SFX set.

Usage: make_edl_w2.py es|en   -> edl_w2_<lang>.json, art/out/promo/wallace2/<lang>/work/...    Render: render_w2.py
"""
import json, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
OUTH = os.path.join(ROOT, "art/out/promo/wallace2")
MUSIC = os.path.join(ROOT, "art/source/intro/edit/music_march_decoded.m4a")
GEN = os.path.join(OUTH, "gen") + "/"
CAP = os.path.join(OUTH, "clips") + "/"
SFX = os.path.join(ROOT, "art/out/promo/bannockburn/sfx") + "/"
B = 60 / 112.35
HIT = 18.112
ENTER, RING = 122.983, 4.6
MUTE = -90
LINES = ["l0", "l1", "l2", "l3", "l4", "l5", "l6", "l7", "l8", "l9", "l10", "l11"]
BREATH = {"l0": 0.3, "l2": 0.45, "l5": 0.5, "l8": 0.5, "l10": 0.5, "l11": 0.5}     # default 0.32
# subtitles: line -> (keys, split hints per language); l0 is the hook (hook_1/hook_2), l2 and l5 carry place titles
SUBS = {"l1": (["l1a", "l1b"], {"es": [0.72], "en": [0.75]}), "l2": (["l2"], []), "l3": (["l3a", "l3b"], {"es": [0.45], "en": [0.45]}),
        "l4": (["l4a", "l4b"], {"es": [0.4], "en": [0.25]}), "l5": (["l5"], []), "l6": (["l6"], []),
        "l7": (["l7a", "l7b"], {"es": [0.5], "en": [0.5]}), "l8": (["l8a", "l8b"], {"es": [0.3], "en": [0.3]}),
        "l9": (["l9a", "l9b"], {"es": [0.5], "en": [0.55]}), "l10": (["l10a", "l10b"], {"es": [0.6], "en": [0.6]}),
        "l11": (["l11"], [])}
HOOK_AT = {"es": 0.4, "en": 0.45}
L2_AT = {"es": 0.3, "en": 0.2}          # "El puente de Stirling. | Tan angosto..."  (the place title, then the sub)
L5_AT = {"es": 0.6, "en": 0.45}         # "Falkirk, 1298. | Eduardo I vino en persona."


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
    l2b = V["l2"]["at"] + split("l2", L2_AT[lang]); l5b = V["l5"]["at"] + split("l5", L5_AT[lang])
    hit_t = V["l2"]["at"] - 0.1
    M0 = hit_t - HIT
    def kt(k): return hit_t + k * B
    def snap(x): return kt(round((x - hit_t) / B)) if x > hit_t + 0.2 else x

    def g(name, i, **kw): return dict(src=GEN + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "default"), amb=MUTE, **kw)
    def gp(name, i, **kw): return dict(src=CAP + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "game"), amb=MUTE, **kw)
    BLACK = V["l9"]["at"] + split("l9", hint("l9")[0])          # "...y lo ejecutaron ese mismo día": black, never shown
    EDIT = [
        (g("w2_hook", 0.0, speed=0.85),   V["l1"]["at"] - 0.12),            # the hook: Wallace above the bridge at dusk
        (g("w2_rise", 0.0, speed=0.9),    hit_t),                           # who he was; he rises against England
        (g("s_bridge", 0.0, speed=0.85),  snap(V["l3"]["at"] - 0.1)),       # Stirling Bridge (the march's hit)
        (g("s_wait", 0.0, speed=0.85),    snap(V["l4"]["at"] - 0.05)),      # Wallace and Moray wait
        (gp("st_trap", 0.3, speed=0.95, z0=1.32, z1=1.45, ax=0.08, ay=0.85),   snap(V["l5"]["at"] - 0.1)),       # GAME: the vanguard trapped against the river
        (g("f_horse", 0.0, speed=0.85),   snap(V["l6"]["at"] + 0.35 * V["l6"]["dur"])),   # Falkirk: the knights on the spears
        (gp("fk_ring", 1.6, speed=0.9, z0=1.3, z1=1.4, ax=0.55, ay=0.75),   snap(V["l7"]["at"] - 0.1)),       # GAME: the schiltron holds
        (g("f_bows", 0.0, speed=0.85),    snap(sp["l7"][0])),               # the longbows
        (gp("fk_bows", 0.8, speed=0.9, z0=1.3, z1=1.42, ax=0.5, ay=0.68),   snap(V["l8"]["at"] - 0.1)),       # GAME: the arrows break the rings
        (g("w2_taken", 0.0, speed=0.85),  snap(V["l9"]["at"] - 0.1)),       # Robroyston: betrayed and seized
        (g("w2_hall", 0.0, speed=0.85),   BLACK),                           # Westminster Hall
        ({"black": True},                  V["l10"]["at"] - 0.25),           # the execution is never shown
        (g("b_dawn", 0.0, speed=0.85),    snap(V["l11"]["at"] - 0.1)),      # Bannockburn, 1314
    ]
    exit_k = math.ceil((V["l11"]["end"] + 0.6 - hit_t) / B)
    t_end = round(kt(exit_k) * 30) / 30
    EDIT.append((gp("bk_adv", 1.0, speed=0.9, z0=1.15, z1=1.3, ax=0.6, ay=0.45), t_end))                    # GAME: the campaign, playable now
    shots, names, overlays, t = [], [], [], 0.0
    blk = os.path.join(WORK, "black.mp4")
    if not os.path.exists(blk):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30:d=6", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", blk], check=True)
    for s, end in EDIT:
        end = round(end * 30) / 30
        s = dict(s); d = round(end - t, 4)
        if s.pop("black", None): s = dict(src=blk, **{"in": 0.0}, grade="none", amb=MUTE)
        spd = s.get("speed", 1.0); nm = os.path.basename(s["src"]).split(".")[0]
        if nm in names: nm += "_b"
        names.append(nm)
        if os.environ.get("W2_DRY") and not os.path.exists(s["src"]): s["src"] = blk
        have = dur_of(s["src"])
        if s["in"] + d * spd > have - 0.04:
            s["speed"] = spd = round((have - 0.06 - s["in"]) / d, 3); print(f"  {nm}: speed -> {spd}")
        s["dur"] = d
        assert d > 0.3 and (spd > 0.45 or os.environ.get("W2_DRY")), (nm, d, spd)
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
    ov("hook_2.png", hook2 - 0.08, cut["w2_hook"][1] - 0.05, 0)
    ov("place_stirling.png", V["l2"]["at"] - 0.1, l2b + 0.2, 0.1)
    ov("tag_stirling.png", cut["s_bridge"][0] + 0.1, cut["st_trap"][0] - 0.05, 0.1)
    ov("place_falkirk.png", V["l5"]["at"] - 0.1, l5b - 0.05, 0.1)
    ov("tag_falkirk.png", cut["f_horse"][0] + 0.1, cut["fk_bows"][1] - 0.05, 0.1)
    ov("tag_taken.png", cut["w2_taken"][0] + 0.1, cut["w2_taken"][1] - 0.05, 0.1)
    ov("tag_london.png", cut["w2_hall"][0] + 0.1, cut["w2_hall"][1] - 0.05, 0.1)
    ov("tag_bannockburn.png", cut["b_dawn"][0] + 0.15, cut["b_dawn"][1] - 0.05, 0.1)
    for gname in ("st_trap", "fk_ring", "fk_bows", "bk_adv"):
        ov("tag_gameplay.png", cut[gname][0], cut[gname][1], 0.06)
    subs = [["l2", l2b - 0.05, V["l2"]["end"] + 0.3], ["l5", l5b - 0.05, V["l5"]["end"] + 0.3]]
    for ln, (keys, _) in SUBS.items():
        if ln in ("l2", "l5"): continue
        bnd = [V[ln]["at"] - 0.1] + [x - 0.05 for x in sp[ln]] + [V[ln]["end"] + 0.3]
        for i, k in enumerate(keys): subs.append([k, bnd[i], bnd[i + 1]])
    subs.sort(key=lambda x: x[1])
    for i in range(len(subs) - 1): subs[i][2] = min(subs[i][2], subs[i + 1][1] - 0.06)
    subs[-1][2] = min(subs[-1][2], t_end - 0.05)
    for k, a, b in subs: ov(f"sub_{k}.png", a, b, 0.08)

    cuts_t = [round(a, 3) for a in starts[1:]] + [round(t_end, 3)]
    for o in overlays:     # an overlay spilling a few frames over a cut flashes on the next shot: snap it to the cut
        a, b = o["at"], o["at"] + o["dur"]
        for c in cuts_t:
            if c < b < c + 0.3 and a < c - 0.3: b = c
            if c - 0.3 < a < c and b > c + 0.3: a = c
        o["at"], o["dur"] = round(a, 3), round(b - a, 3)

    S = []
    def add(path, at, db): S.append({"path": path, "at": round(max(0.0, at), 3), "db": db})
    R = SFX + "revenge/"
    add(R + "wind_cold.wav", 0.0, -16); add(SFX + "boom.wav", 0.05, -9); add(R + "sword_draw.wav", 1.2, -16)        # the hook
    add(SFX + "boom.wav", hook2 - 0.05, -11)
    add(SFX + "cheer.wav", cut["w2_rise"][0] + 0.8, -17)
    add(SFX + "boom.wav", hit_t, -5); add(R + "hooves_walk.wav", hit_t + 0.1, -13); add(R + "wind_cold.wav", hit_t, -22)
    add(R + "wind_cold.wav", cut["s_wait"][0], -21)
    add(SFX + "cheer.wav", cut["st_trap"][0] + 0.1, -11); add(R + "army_march.wav", cut["st_trap"][0], -14); add(R + "anvil.wav", cut["st_trap"][0] + 1.6, -20)
    add(R + "hooves_gallop.wav", cut["f_horse"][0], -9); add(SFX + "boom.wav", cut["f_horse"][0] + 1.5, -13)
    add(R + "hooves_gallop.wav", cut["fk_ring"][0], -13); add(R + "anvil.wav", cut["fk_ring"][0] + 0.9, -19)
    add(SFX + "volley.wav", cut["f_bows"][0] + 0.15, -7); add(SFX + "volley.wav", cut["fk_bows"][0] + 0.2, -10)
    add(SFX + "volley.wav", cut["fk_bows"][0] + 2.0, -12)
    add(R + "fire_embers.wav", cut["w2_taken"][0], -16); add(R + "sword_draw.wav", cut["w2_taken"][0] + 0.6, -19)
    add(R + "wind_cold.wav", cut["w2_hall"][0], -22)
    add(SFX + "boom.wav", cut["black"][0] + 0.05, -14)
    add(SFX + "march.wav", cut["b_dawn"][0], -14); add(SFX + "cheer.wav", cut["b_dawn"][0] + 0.5, -14)
    add(R + "army_march.wav", cut["bk_adv"][0], -15)
    sfx = S + [{"path": VOX + ln + ".wav", "at": V[ln]["at"], "db": -1} for ln in LINES]

    spans = [(V[ln]["at"], V[ln]["end"]) for ln in LINES]
    bed_p = bed(WORK, total, M0, hit_t, kt(exit_k), t_end, spans)
    cfg = {"amb_db": MUTE, "crf": 18,
           "music": {"path": bed_p, "start": 0, "db": music_db, "fade_in": 0.02, "fade_out": 0.05, "tail": 0.0},
           "shots": shots, "overlays": overlays, "sfx": sfx}
    json.dump(cfg, open(os.path.join(HERE, f"edl_w2_{lang}.json"), "w"), indent=1)
    tl = {"total": round(total, 3), "hit": round(hit_t, 3), "M0": round(M0, 3), "end_card": round(t_end, 3),
          "vo": {k: (v["at"], round(v["end"], 3)) for k, v in V.items()}, "cuts": {k: (round(a, 3), round(b, 3)) for k, (a, b) in cut.items()}}
    json.dump(tl, open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
    print(f"[{lang}] {len(shots) - 1} shots + end card -> {total:.2f}s  (hit {hit_t:.2f}, music from {M0:.2f}, end card {t_end:.2f})")
    return cfg, OUTD


def bed(WORK, total, M0, hit_t, x_t, t_end, spans):
    """The march from timeline M0 (M0 < 0: the track starts -M0 s in): low-passed until the hit, ducked under the VO,
    spliced into the final cadence at the end card, faded to silence (../longbow_epic/make_edl_lbe.py's bed)."""
    out = os.path.join(WORK, "bed.wav")
    s0 = max(0.0, -M0); lead = max(0.0, M0)
    x1 = x_t - M0; xf = 0.06
    def w(a, b, r1, r2): return f"clip(min((t-({a - r1:.3f}))/{r1},(({b + r2:.3f})-t)/{r2}),0,1)"
    gain = "*".join(f"(1-{1 - 10 ** (-9.0 / 20):.4f}*{w(a - 0.1, b + 0.15, 0.18, 0.35)})" for a, b in spans)
    lp_end = hit_t - M0 - s0
    fc = (f"[0:a]atrim=start={s0:.4f}:end={x1 + xf:.4f},asetpts=PTS-STARTPTS[a1];"
          f"[0:a]atrim=start={ENTER:.4f}:end={ENTER + RING + 0.4:.4f},asetpts=PTS-STARTPTS[a2];"
          f"[a1][a2]acrossfade=d={xf}:c1=tri:c2=tri,aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[m1][m2];"
          f"[m1]lowpass=f=1200,lowpass=f=1200,volume=-2dB,afade=t=out:st={lp_end - 0.04:.3f}:d=0.06[lp];"
          f"[m2]afade=t=in:st={lp_end - 0.03:.3f}:d=0.05[full];"
          f"[lp][full]amix=inputs=2:normalize=0,afade=t=in:st=0:d=1.0[mx];"
          + (f"anullsrc=r=48000:cl=stereo,atrim=duration={lead:.4f}[sil];[sil][mx]concat=n=2:v=0:a=1," if lead > 0 else "[mx]anull,")
          + f"volume=eval=frame:volume='{gain}',"
          f"afade=t=out:st={t_end + RING - 2.2:.3f}:d=2.2:curve=qsin,apad,atrim=duration={total:.3f}[out]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC, "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s24le", out], check=True)
    return out


if __name__ == "__main__":
    build(sys.argv[1])
