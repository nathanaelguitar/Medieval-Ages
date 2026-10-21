#!/usr/bin/env python3
"""Edit list + music bed for "El Cid Campeador", ES (main) or EN (the hyw_deep recipe, ../hyw_deep/make_edl_hd.py, for
../chess/assemble_chess.py via ../bannockburn/assemble_bannockburn.py). Every take fresh: FastH3 shots in gen/
(gen_yaml_cid.py) and skirmish captures in clips/ (scenes_cid.py: there is no El Cid campaign; the knights, men-at-arms
and crossbowmen are staged in skirmish), each cut in at the moment the narration tells it.

Music: the game's own "Survivors' Vow" (art/source/music/survivors_vow.m4a, 239.7 s, ~108 BPM): its quiet passage
(168-184 s) runs under Rodrigo's death and the start of the legend, and its rise (HIT, ~186.9 s) lands on the
besiegers' flight (c_flee); the track then plays on and is faded to silence over the end card. Ducked -9 dB under the VO.

Usage: make_edl_cid.py es|en   -> edl_cid_<lang>.json, art/out/promo/elcid/<lang>/work/...    Render: render_cid.py
"""
import json, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
OUTH = os.path.join(ROOT, "art/out/promo/elcid")
MUSIC = os.path.join(ROOT, "art/source/music/survivors_vow.m4a")
GEN = os.path.join(OUTH, "gen") + "/"
CAP = os.path.join(OUTH, "clips") + "/"
SFX = os.path.join(ROOT, "art/out/promo/bannockburn/sfx") + "/"
B = 60 / 107.67
HIT = float(os.environ.get("CID_HIT", "186.9"))
MUTE = -90
LINES = ["l0", "l1", "l2", "l3", "l4", "l5", "l6", "l7", "l8", "l9", "l10", "l11"]
BREATH = {"l0": 0.3, "l3": 0.45, "l5": 0.4, "l6": 0.45, "l7": 0.5, "l8": 0.55, "l9": 0.35, "l10": 0.55, "l11": 0.5}
SUBS = {"l1": (["l1a", "l1b"], {"es": [0.35], "en": [0.38]}), "l2": (["l2a", "l2b"], {"es": [0.6], "en": [0.55]}), "l3": (["l3"], []),
        "l4": (["l4a", "l4b"], {"es": [0.42], "en": [0.4]}), "l5": (["l5"], []), "l6": (["l6a", "l6b"], {"es": [0.6], "en": [0.6]}),
        "l7": (["l7"], []), "l8": (["l8a", "l8b"], {"es": [0.25], "en": [0.22]}), "l9": (["l9"], []),
        "l10": (["l10a", "l10b"], {"es": [0.3], "en": [0.3]}), "l11": (["l11a", "l11b"], {"es": [0.62], "en": [0.65]})}
HOOK_AT = {"es": 0.55, "en": 0.55}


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
    hit_t = V["l9"]["at"] - 0.1                                     # the besiegers run: the music's rise
    M0 = hit_t - HIT
    def kt(k): return hit_t + k * B
    def snap(x): return kt(round((x - hit_t) / B)) if x > hit_t + 0.2 else x

    def g(name, i, **kw): return dict(src=GEN + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "warm"), amb=MUTE, **kw)
    def gp(name, i, **kw): return dict(src=CAP + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "game"), amb=MUTE, **kw)
    EDIT = [
        (g("c_legend", 0.0, speed=0.8),    V["l1"]["at"] - 0.1),           # the hook: the dead rider at the gate
        (g("c_young", 0.0, speed=0.85),    V["l2"]["at"] - 0.1),           # Rodrigo, young
        (gp("cid_charge", 0.4, speed=0.9), V["l3"]["at"] - 0.1),           # GAME: the Campeador's charge
        (g("c_exile", 0.0, speed=0.85),    V["l4"]["at"] - 0.1),           # exile, 1081
        (g("c_zaragoza", 0.0, speed=0.85), sp["l4"][0]),                    # Zaragoza
        (gp("cid_field", 0.5, speed=0.9),  V["l5"]["at"] - 0.1),           # GAME: a soldier of fortune, against Christians too
        (g("c_zaragoza", 2.8, speed=0.75), V["l6"]["at"] - 0.1),           # "el Cid: from the Arabic, lord"
        (g("c_valencia", 0.0, speed=0.85), V["l7"]["at"] - 0.1),           # Valencia, 1094
        (g("c_death", 0.0, speed=0.85),    V["l8"]["at"] - 0.1),           # his death, 1099
        (g("c_legend", 1.2, speed=0.8),    hit_t),                          # the legend: Jimena sends him out
        (g("c_flee", 0.0, speed=0.85),     snap(V["l9"]["end"] + 0.15)),    # the besiegers run (the music's rise)
        (gp("cid_rout", 0.3, speed=0.9),   snap(V["l10"]["at"] + 0.3 * V["l10"]["dur"])),   # GAME: the rout
        (g("c_valencia", 3.0, speed=0.7),  snap(V["l11"]["at"] - 0.1)),    # "Valencia fell three years later"
    ]
    exit_k = math.ceil((V["l11"]["end"] + 0.6 - hit_t) / B)
    t_end = round(kt(exit_k) * 30) / 30
    EDIT.append((gp("cid_kingdom", 0.5, speed=0.9), t_end))                # GAME: build your own kingdom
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
        if os.environ.get("CID_DRY") and not os.path.exists(s["src"]): s["src"] = blk
        have = dur_of(s["src"])
        if s["in"] + d * spd > have - 0.04:
            s["speed"] = spd = round((have - 0.06 - s["in"]) / d, 3); print(f"  {nm}: speed -> {spd}")
        s["dur"] = d
        assert d > 0.3 and (spd > 0.45 or os.environ.get("CID_DRY")), (nm, d, spd)
        shots.append(s); t = end
    starts = [0.0]
    for s in shots[:-1]: starts.append(starts[-1] + s["dur"])
    cut = {n: (a, a + s["dur"]) for n, s, a in zip(names, shots, starts)}
    END_DUR = 5.0
    shots.append({"title": {"bg": TXT + "end_bg.jpg", "text": TXT + "end_text.png", "soon": TXT + "end_cta.png",
                            "dur": round(END_DUR + 0.4, 3), "text_at": 0.5, "soon_at": 1.3}, "xf": 0.4, "xfk": "fadeblack"})
    total = t_end - 0.4 + END_DUR + 0.4

    def ov(png, a, b, fade=0.1): overlays.append({"png": TXT + png, "at": round(a, 3), "dur": round(b - a, 3), "fade": fade})
    ov("hook_1.png", 0.05, hook2 - 0.08, 0)
    ov("hook_2.png", hook2 - 0.08, cut["c_legend"][1] - 0.05, 0)
    ov("tag_vivar.png", cut["c_young"][0] + 0.1, cut["cid_charge"][1] - 0.05, 0.1)
    ov("tag_exile.png", cut["c_exile"][0] + 0.1, cut["c_exile"][1] - 0.05, 0.1)
    ov("tag_zaragoza.png", cut["c_zaragoza"][0] + 0.1, cut["c_zaragoza_b"][1] - 0.05, 0.1)
    ov("place_valencia.png", cut["c_valencia"][0] + 0.1, cut["c_valencia"][0] + 1.8, 0.12)
    ov("tag_valencia.png", cut["c_valencia"][0] + 0.1, cut["c_valencia"][1] - 0.05, 0.1)
    ov("tag_death.png", cut["c_death"][0] + 0.1, cut["c_death"][1] - 0.05, 0.1)
    ov("tag_legend.png", cut["c_legend_b"][0] + 0.1, cut["cid_rout"][1] - 0.05, 0.1)
    ov("tag_fall.png", cut["c_valencia_b"][0] + 0.1, cut["c_valencia_b"][1] - 0.05, 0.1)
    for gname in ("cid_charge", "cid_field", "cid_rout", "cid_kingdom"):
        ov("tag_gameplay.png", cut[gname][0], cut[gname][1], 0.06)
    subs = []
    for ln, (keys, _) in SUBS.items():
        bnd = [V[ln]["at"] - 0.1] + [x - 0.05 for x in sp[ln]] + [V[ln]["end"] + 0.3]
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
    add(R + "hooves_walk.wav", 0.0, -11); add(R + "wind_cold.wav", 0.0, -18); add(SFX + "boom.wav", 0.08, -10)   # the hook
    add(R + "hooves_gallop.wav", cut["c_young"][0], -11)
    add(R + "hooves_gallop.wav", cut["cid_charge"][0], -10); add(SFX + "cheer.wav", cut["cid_charge"][0] + 0.2, -14); add(R + "anvil.wav", cut["cid_charge"][0] + 1.8, -20)
    add(R + "wind_cold.wav", cut["c_exile"][0], -17); add(R + "hooves_walk.wav", cut["c_exile"][0] + 0.4, -16)
    add(R + "village_dusk.wav", cut["c_zaragoza"][0], -20)
    add(R + "army_march.wav", cut["cid_field"][0], -14); add(SFX + "volley.wav", cut["cid_field"][0] + 0.6, -14)
    add(R + "wind_cold.wav", cut["c_valencia"][0], -19); add(SFX + "march.wav", cut["c_valencia"][0], -18)
    add(R + "fire_embers.wav", cut["c_death"][0], -18)
    add(R + "hooves_walk.wav", cut["c_legend_b"][0], -12)
    add(SFX + "boom.wav", cut["c_flee"][0], -6); add(R + "hooves_gallop.wav", cut["c_flee"][0], -10); add(SFX + "cheer.wav", cut["c_flee"][0] + 0.4, -15)
    add(R + "hooves_gallop.wav", cut["cid_rout"][0], -13)
    add(R + "wind_cold.wav", cut["c_valencia_b"][0], -18)
    add(R + "village_dusk.wav", cut["cid_kingdom"][0], -16)
    sfx = S + [{"path": VOX + ln + ".wav", "at": V[ln]["at"], "db": -1} for ln in LINES]

    spans = [(V[ln]["at"], V[ln]["end"]) for ln in LINES]
    bed_p = bed(WORK, total, M0, t_end, spans)
    cfg = {"amb_db": MUTE, "crf": 18,
           "music": {"path": bed_p, "start": 0, "db": music_db, "fade_in": 0.02, "fade_out": 0.05, "tail": 0.0},
           "shots": shots, "overlays": overlays, "sfx": sfx}
    json.dump(cfg, open(os.path.join(HERE, f"edl_cid_{lang}.json"), "w"), indent=1)
    tl = {"total": round(total, 3), "hit": round(hit_t, 3), "M0": round(M0, 3), "end_card": round(t_end, 3),
          "vo": {k: (v["at"], round(v["end"], 3)) for k, v in V.items()}, "cuts": {k: (round(a, 3), round(b, 3)) for k, (a, b) in cut.items()}}
    json.dump(tl, open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
    print(f"[{lang}] {len(shots) - 1} shots + end card -> {total:.2f}s  (hit {hit_t:.2f}, music from {M0:.2f}, end card {t_end:.2f})")
    return cfg, OUTD


def bed(WORK, total, M0, t_end, spans):
    """Survivors' Vow from track time -M0 (the rise lands on HIT), faded in over 1 s, ducked under the VO, faded to
    silence over the end card."""
    out = os.path.join(WORK, "bed.wav")
    s0 = max(0.0, -M0); lead = max(0.0, M0)
    def w(a, b, r1, r2): return f"clip(min((t-({a - r1:.3f}))/{r1},(({b + r2:.3f})-t)/{r2}),0,1)"
    gain = "*".join(f"(1-{1 - 10 ** (-9.0 / 20):.4f}*{w(a - 0.1, b + 0.15, 0.18, 0.35)})" for a, b in spans)
    fc = (f"[0:a]atrim=start={s0:.4f}:end={s0 + total + 0.5:.4f},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,"
          f"afade=t=in:st=0:d=1.0" + (f"[mx];anullsrc=r=48000:cl=stereo,atrim=duration={lead:.4f}[sil];[sil][mx]concat=n=2:v=0:a=1," if lead > 0 else ",")
          + f"volume=eval=frame:volume='{gain}',afade=t=out:st={t_end + 1.0:.3f}:d={total - t_end - 1.1:.3f}:curve=qsin,apad,atrim=duration={total:.3f}[out]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC, "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s24le", out], check=True)
    return out


if __name__ == "__main__":
    build(sys.argv[1])
