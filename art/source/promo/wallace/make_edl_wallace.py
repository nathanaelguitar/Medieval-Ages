#!/usr/bin/env python3
"""Edit list + music bed for the Wallace short, EN or ES (the Bannockburn recipe: ../bannockburn/make_edl_bannockburn.py,
for ../chess/assemble_chess.py via ../bannockburn/assemble_bannockburn.py).

Both cuts use the same pictures; the cut is built on each language's narration (vox_<lang>/pick/<line>.wav), so
the Spanish cut re-times itself to the Spanish lines: each line follows the previous one with a set breath, and
the cuts land on words inside the lines (pauses found with silencedetect, the gap nearest a hint given as a
fraction of the take). The music is the intro film's march (art/source/intro/edit/music_march_decoded.m4a,
112.35 BPM), placed so its full-range hit (18.112 s) lands on "attack" / "atacan" (the cut to the charge). Before
the hit it is low-passed; after it the cuts snap to its beats. It drops out under the execution line (the black,
a bell), returns for Bannockburn and the game, and splices into the track's final cadence on the end card.
FastH3's own audio is muted on every take; the scene sound is the Bannockburn SFX set plus an ffmpeg bell.

Usage: make_edl_wallace.py en|es   -> edl_wallace_<lang>.json, out/promo/wallace/<lang>/work/...
Render: render_wallace.py en|es
"""
import json, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
OUTW = os.path.join(ROOT, "art/out/promo/wallace")
MUSIC = os.path.join(ROOT, "art/source/intro/edit/music_march_decoded.m4a")
GEN = os.path.join(OUTW, "gen") + "/"                                   # FastH3 takes (rsynced from ~/fasth3_wallace/out)
BGEN = os.path.join(ROOT, "art/out/promo/bannockburn/gen") + "/"       # reused: s_banner (Bannockburn)
CAP = os.path.join(OUTW, "clips") + "/"                                # campaign gameplay captures
SFX = os.path.join(ROOT, "art/out/promo/bannockburn/sfx") + "/"
B = 60 / 112.35
HIT = 18.112
ENTER, RING = 122.983, 4.6
MUTE = -90

def dur_of(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)

def gaps(p):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "silencedetect=n=-38dB:d=0.04", "-f", "null", "-"], capture_output=True, text=True)
    s = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]; e = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(s, e))

# line -> breath before it (s); l0 (the cry) starts the film
# (l6 waits 1.3 s so the charge gets the music's hit to itself; l8 waits so the arrows land)
ORDER = [("l0", 0.35), ("l1", 0.55), ("l2", 0.35), ("l3", 0.4), ("l4", 0.4), ("l5", 0.3), ("l6", 1.3), ("l7", 0.4), ("l8", 0.8),
         ("l9", 0.45), ("l10", 0.55), ("l11", 0.6), ("l12", 0.45)]
# subtitles: line -> (keys, split hints as fractions of the take)
SUBS = {"l1": (["l1"], []), "l2": (["l2a", "l2b"], [0.6]), "l3": (["l3a", "l3b"], [0.72]), "l4": (["l4a", "l4b"], [0.55]),
        "l5": (["l5"], []), "l6": (["l6a", "l6b"], [0.42]), "l7": (["l7a", "l7b"], [0.4]), "l8": (["l8a", "l8b"], [0.45]),
        "l9": (["l9a", "l9b"], [0.22]), "l10": (["l10"], []), "l11": (["l11"], []), "l12": (["l12"], [])}
MYTH_AT = [0.30, 0.55, 0.78]          # l1: "the legend | war paint | kilt | princess" (fractions of the take)


def build(lang, music_db=0.0):
    OUTD = os.path.join(OUTW, lang); WORK = os.path.join(OUTD, "work"); os.makedirs(WORK, exist_ok=True)
    VOX = os.path.join(OUTW, f"vox_{lang}/pick") + "/"
    TXT = os.path.join(OUTW, f"text_{lang}") + "/"

    def split(line, frac):
        p = VOX + line + ".wav"; hint = frac * dur_of(p)
        g = [(a, b) for a, b in gaps(p) if b - a >= 0.04 and a > 0.05]
        if not g: return hint
        a, b = min(g, key=lambda ab: abs((ab[0] + ab[1]) / 2 - hint))
        return (a + b) / 2

    V, t = {}, 0.0
    for ln, breath in ORDER:
        if lang == "es" and ln not in ("l0", "l6"): breath *= 0.85     # the Spanish lines are longer: shorter breaths
        d = dur_of(VOX + ln + ".wav"); at = breath if ln == "l0" else t + breath
        V[ln] = {"at": round(at, 3), "dur": d, "end": at + d}; t = at + d
    sp = {ln: [V[ln]["at"] + split(ln, h) for h in SUBS[ln][1]] for ln in SUBS}
    myth = [V["l1"]["at"] + split("l1", h) for h in MYTH_AT]
    hit_t = V["l5"]["at"] + 0.5 * V["l5"]["dur"]                   # "Then they | attack." / "Entonces | atacan."
    M0 = hit_t - HIT
    def kt(k): return hit_t + k * B
    def snap(x): return kt(round((x - hit_t) / B))

    def g(name, i, **kw): return dict(src=GEN + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "default"), amb=MUTE, **kw)
    def gp(src, i, **kw): return dict(src=src, **{"in": i}, grade=kw.pop("grade", "game"), amb=MUTE, **kw)
    arrows_at = V["l7"]["at"] + 0.78 * V["l7"]["dur"]              # "...break his spearmen": the arrows land
    LON = "w_london2" if os.path.exists(GEN + "w_london2.mp4") else "w_london"   # the retake (w_london grew a street lamp)
    LK = LON + "_crop" if LON == "w_london2" else LON                            # its name in the cut list
    EDIT = [
        (g("w_hook", 0.0, speed=0.8),                              V["l1"]["at"] - 0.1),
        (g("w_face", 0.0, speed=0.62),                             V["l3"]["at"] - 0.15),
        (g("w_lanark", 0.0, speed=0.85),                           V["l4"]["at"] - 0.1),
        (g("e_bridge", 0.0, speed=0.8),                            hit_t),
        (g("w_charge", 0.0),                                       snap(V["l6"]["at"] - 0.1)),
        (g("w_knight", 0.2, speed=0.8),                            snap(V["l7"]["at"] - 0.1)),
        (g("e_archers", 0.1),                                      snap(arrows_at)),
        (g("e_arrows", 0.2, speed=0.85),                           snap(V["l8"]["at"] - 0.1)),
        (g("w_forest", 0.0, speed=0.85),                           snap(sp["l8"][0])),
        (g("w_capture", 0.2),                                      snap(V["l9"]["at"] - 0.1)),
        (dict(src=reframe(WORK, LON, 70, 230, 629, 1100) if LON == "w_london2" else GEN + LON + ".mp4", **{"in": 0.0}, speed=0.8,
              grade="default", amb=MUTE),                            V["l10"]["at"] - 0.25),
        (dict(src=make_black(WORK), **{"in": 0.0}, grade="none", amb=MUTE), V["l11"]["at"] - 0.25),
        (dict(src=BGEN + "s_banner.mp4", **{"in": 0.0}, speed=0.8, grade="default", amb=MUTE), snap(V["l12"]["at"] - 0.15)),
    ]
    exit_k = math.ceil((V["l12"]["end"] + 0.6 - hit_t) / B)
    t_end = round(kt(exit_k) * 30) / 30
    # the charge clip is clean (no hit numbers, no arrows) only for its first ~1.7 s: give it the last 3 beats
    EDIT.append((gp(CAP + "bridge.mp4", 1.0, z0=1.0, z1=1.04), kt(exit_k - 3)))
    EDIT.append((gp(CAP + "charge.mp4", 0.0, z0=1.0, z1=1.05), t_end))
    shots, names, overlays, t = [], [], [], 0.0
    for s, end in EDIT:
        end = round(end * 30) / 30
        s = dict(s); d = round(end - t, 4); spd = s.get("speed", 1.0); names.append(os.path.basename(s["src"]).split(".")[0])
        if os.environ.get("WL_DRY") and not os.path.exists(s["src"]): s["src"] = BGEN + "s_axe.mp4"
        have = dur_of(s["src"])
        if s["in"] + d * spd > have - 0.04:                         # a short take: slow it to fit rather than fail
            s["speed"] = spd = round((have - 0.06 - s["in"]) / d, 3); print(f"  {names[-1]}: speed -> {spd}")
        s["dur"] = d
        assert d > 0.3 and spd > 0.45, (names[-1], d, spd)
        shots.append(s); t = end
    starts = [0.0]
    for s in shots[:-1]: starts.append(starts[-1] + s["dur"])
    cut = {n: (a, a + s["dur"]) for n, s, a in zip(names, shots, starts)}
    END_DUR = round((RING + 0.35) * 30) / 30
    shots.append({"title": {"bg": TXT + "end_bg.jpg", "text": TXT + "end_text.png", "soon": TXT + "end_cta.png",
                            "dur": round(END_DUR + 0.4, 3), "text_at": 0.5, "soon_at": 1.3}, "xf": 0.4, "xfk": "fadeblack"})
    total = t_end - 0.4 + END_DUR + 0.4

    def ov(png, a, b, fade=0.1): overlays.append({"png": TXT + png, "at": round(a, 3), "dur": round(b - a, 3), "fade": fade})
    ov("hook.png", 0.12, cut["w_hook"][1] - 0.05, 0)
    ov("myth_1.png", myth[0] - 0.05, myth[1] - 0.05, 0.08)
    ov("myth_2.png", myth[1] - 0.05, myth[2] - 0.05, 0)
    ov("myth_3.png", myth[2] - 0.05, cut["w_face"][1] - 0.1, 0)
    ov("tag_lanark.png", cut["w_lanark"][0] + 0.2, cut["w_lanark"][1] - 0.05)
    ov("tag_bridge.png", cut["e_bridge"][0] + 0.2, cut["w_charge"][1] - 0.05)
    ov("tag_falkirk.png", cut["e_archers"][0] + 0.2, cut["e_arrows"][1] - 0.05)
    ov("tag_capture.png", cut["w_capture"][0] + 0.2, cut["w_capture"][1] - 0.05)
    ov("tag_london.png", cut[LK][0] + 0.2, cut[LK][1] - 0.05)
    ov("tag_bannock.png", cut["s_banner"][0] + 0.2, cut["s_banner"][1] - 0.05)
    ov("tag_gameplay.png", cut["bridge"][0], cut["charge"][1], 0.08)
    subs = []
    for ln, (keys, _) in SUBS.items():
        bnd = [V[ln]["at"] - 0.1] + [x - 0.05 for x in sp[ln]] + [V[ln]["end"] + 0.3]
        if ln == "l1": bnd[-1] = myth[0] - 0.1                   # the myths take over from "the legend"
        for i, k in enumerate(keys): subs.append([k, bnd[i], bnd[i + 1]])
    subs.sort(key=lambda x: x[1])
    for i in range(len(subs) - 1): subs[i][2] = min(subs[i][2], subs[i + 1][1] - 0.06)
    for k, a, b in subs: ov(f"sub_{k}.png", a, b, 0.08)
    ov("note_menteith.png", sp["l8"][0] + 0.2, V["l8"]["end"] + 0.25)

    # an overlay that spills a few frames over a cut makes a fade with a negative start in assemble_chess (and a
    # flash of text on the next shot): snap ends/starts that land within 0.3 s past/before a cut onto the cut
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
    add(R + "wind_cold.wav", 0.0, -20); add(SFX + "cheer.wav", 0.05, -9); add(SFX + "boom.wav", 0.1, -11)     # the cry
    add(R + "wind_cold.wav", cut["w_face"][0], -19)
    add(R + "fire_embers.wav", cut["w_lanark"][0], -17); add(R + "sword_draw.wav", cut["w_lanark"][0] + 0.4, -16)
    add(R + "hooves_walk.wav", cut["e_bridge"][0], -16); add(R + "army_march.wav", cut["e_bridge"][0], -20)
    add(SFX + "boom.wav", hit_t, -5); add(SFX + "cheer.wav", hit_t + 0.05, -10); add(SFX + "march.wav", hit_t + 0.05, -11)
    add(R + "army_march.wav", hit_t, -15)
    add(R + "wind_cold.wav", cut["w_knight"][0], -24)
    add(SFX + "volley.wav", cut["e_archers"][0] + 0.6, -9); add(SFX + "volley.wav", cut["e_arrows"][0] + 0.1, -10)
    add(R + "rain_heavy.wav", cut["w_forest"][0], -17); add(R + "rain_heavy.wav", cut["w_capture"][0], -19)
    add(R + "sword_draw.wav", cut["w_capture"][0] + 0.3, -17)
    add(SFX + "cheer.wav", cut[LK][0] + 0.2, -19); add(R + "village_dusk.wav", cut[LK][0], -20)
    add(make_bell(WORK), cut["black"][0] + 0.05, -8)
    add(R + "wind_cold.wav", cut["s_banner"][0], -21); add(SFX + "cheer.wav", cut["s_banner"][0] + 0.9, -15)
    add(R + "army_march.wav", cut["bridge"][0], -20)
    sfx = S + [{"path": VOX + ln + ".wav", "at": V[ln]["at"], "db": -1} for ln, _ in ORDER]

    spans = [(V[ln]["at"], V[ln]["end"]) for ln, _ in ORDER]
    drop = (cut["black"][0] - 0.5, cut["black"][1] + 0.1)
    bed_p = bed(WORK, total, M0, hit_t, kt(exit_k), t_end, spans, drop)
    cfg = {"amb_db": MUTE, "crf": 18,
           "music": {"path": bed_p, "start": 0, "db": music_db, "fade_in": 0.02, "fade_out": 0.05, "tail": 0.0},
           "shots": shots, "overlays": overlays, "sfx": sfx}
    json.dump(cfg, open(os.path.join(HERE, f"edl_wallace_{lang}.json"), "w"), indent=1)
    tl = {"total": round(total, 3), "hit": round(hit_t, 3), "M0": round(M0, 3), "exit_k": exit_k, "end_card": round(t_end, 3),
          "vo": {k: (v["at"], round(v["end"], 3)) for k, v in V.items()}, "cuts": {k: (round(a, 3), round(b, 3)) for k, (a, b) in cut.items()},
          "subs": [(k, round(a, 3), round(b, 3)) for k, a, b in subs], "myth": [round(x, 3) for x in myth]}
    json.dump(tl, open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
    print(f"[{lang}] {len(shots) - 1} shots + end card -> {total:.2f}s  (hit {hit_t:.2f}, music from {M0:.2f}, end card {t_end:.2f})")
    return cfg, OUTD


def reframe(WORK, name, x, y, w, h):
    """A take cropped to (x, y, w, h) of its 768x1344 frame and scaled back up, into work/ (w_london2: the retake
    still grew a chimney and a modern chimney pot on the roofs at the top of the frame; cropped out)."""
    p = os.path.join(WORK, f"{name}_crop.mp4")
    if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(GEN + name + ".mp4"):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", GEN + name + ".mp4", "-vf", f"crop={w}:{h}:{x}:{y},scale=768:1344:flags=lanczos",
                        "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", p], check=True)
    return p


def make_black(WORK):
    p = os.path.join(WORK, "black.mp4")
    if not os.path.exists(p):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x050403:s=1080x1920:r=30:d=4", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", p], check=True)
    return p


def make_bell(WORK):
    """One distant tolling bell: inharmonic partials (hum, prime, tierce, quint, nominal) with exponential decay,
    a soft strike transient, a touch of echo. ffmpeg only."""
    p = os.path.join(WORK, "bell.wav")
    if not os.path.exists(p):
        f0 = 196.0
        parts = [(0.5, 1.0, 2.8), (1.0, 0.8, 2.2), (1.2, 0.55, 1.8), (1.5, 0.35, 1.4), (2.0, 0.5, 1.2), (2.74, 0.2, 0.7), (3.0, 0.15, 0.6)]
        expr = "+".join(f"{a}*sin(2*PI*{f0 * r:.2f}*t)*exp(-t/{d})" for r, a, d in parts)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"aevalsrc='0.18*({expr})':s=48000:d=6",
                        "-af", "aecho=0.8:0.6:120|260:0.3|0.18,lowpass=f=3200,afade=t=out:st=4.8:d=1.2,aformat=channel_layouts=stereo", p], check=True)
    return p


def bed(WORK, total, M0, hit_t, x_t, t_end, spans, drop):
    """The march from timeline M0 (if M0 < 0 the track starts -M0 s in): low-passed until the hit, ducked under the
    VO, out under the execution (drop), spliced into the final cadence at the end card, faded to silence."""
    out = os.path.join(WORK, "bed.wav")
    s0 = max(0.0, -M0); lead = max(0.0, M0)
    x1 = x_t - M0; xf = 0.06
    def w(a, b, r1, r2): return f"clip(min((t-({a - r1:.3f}))/{r1},(({b + r2:.3f})-t)/{r2}),0,1)"
    ducks = [(a - 0.1, b + 0.15, -9.0) for a, b in spans if not (drop[0] <= a <= drop[1])] + [(drop[0], drop[1], -40.0)]
    gain = "*".join(f"(1-{1 - 10 ** (db / 20):.4f}*{w(a, b, 0.18, 0.35)})" for a, b, db in ducks)
    lp_end = hit_t - M0 - s0
    fc = (f"[0:a]atrim=start={s0:.4f}:end={x1 + xf:.4f},asetpts=PTS-STARTPTS[a1];"
          f"[0:a]atrim=start={ENTER:.4f}:end={ENTER + RING + 0.4:.4f},asetpts=PTS-STARTPTS[a2];"
          f"[a1][a2]acrossfade=d={xf}:c1=tri:c2=tri,aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[m1][m2];"
          f"[m1]lowpass=f=1200,lowpass=f=1200,volume=-2dB,afade=t=out:st={lp_end - 0.04:.3f}:d=0.06[lp];"
          f"[m2]afade=t=in:st={lp_end - 0.03:.3f}:d=0.05[full];"
          f"[lp][full]amix=inputs=2:normalize=0,afade=t=in:st=0:d=2.5[mx];"
          + (f"anullsrc=r=48000:cl=stereo,atrim=duration={lead:.4f}[sil];[sil][mx]concat=n=2:v=0:a=1," if lead > 0 else "[mx]anull,")
          + f"volume=eval=frame:volume='{gain}',"
          f"afade=t=out:st={t_end + RING - 2.2:.3f}:d=2.2:curve=qsin,apad,atrim=duration={total:.3f}[out]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC, "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s24le", out], check=True)
    return out


if __name__ == "__main__":
    build(sys.argv[1])
