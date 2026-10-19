#!/usr/bin/env python3
"""Edit list + music bed for the longbow Short, EN or ES (the HYW recipe, ../hyw/make_edl_hyw.py, with the Wallace
music bed, ../wallace/make_edl_wallace.py; for ../chess/assemble_chess.py via ../bannockburn/assemble_bannockburn.py).

Both cuts use the same pictures; the cut is built on each language's narration (vox_<lang>/pick/<line>.wav): each
line follows the previous one with a set breath, and the cuts land on words inside the lines (pauses found with
silencedetect, the gap nearest a hint given as a fraction of the take).

Music: the game's intro theme, the march of the intro film (art/source/intro/edit/music_march_decoded.m4a, 112.35 BPM,
beat 0.53404 s), NOT the Oriflamme. Placed so its full-range hit (18.112 s) lands on "Crécy" / the cut to the red line
on the ridge; low-passed before it (under the hook, which the SFX carry: the volley, a boom, wind); after it the cuts
snap to its beats. On the cut to the end card it splices (on a beat, 60 ms crossfade) into the track's own final
cadence (122.983 s), faded to true silence. Ducked -9 dB under every VO line. FastH3's own audio is muted on every
take; the scene sound is the Bannockburn SFX set, plus the game's own Franceis cry "Monjoie !" on the gameplay charge.

Usage: make_edl_lbe.py en|es   -> edl_lbe_<lang>.json, out/promo/longbow_epic/<lang>/work/...
Render: render_lbe.py en|es
"""
import json, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
OUTH = os.path.join(ROOT, "art/out/promo/longbow_epic")
MUSIC = os.path.join(ROOT, "art/source/intro/edit/music_march_decoded.m4a")
GEN = os.path.join(OUTH, "gen") + "/"                                  # FastH3 takes (rsynced from ~/fasth3_lbe/out)
STILLS = os.path.join(OUTH, "stills") + "/"                            # fallback: keyframe push-ins (make_stills_lbe.py)
HGEN = os.path.join(ROOT, "art/out/promo/hyw/gen") + "/"               # reused: f_john (Poitiers, the king's surrender)
CAP = os.path.join(OUTH, "clips") + "/"                                # skirmish captures (capture_lbe.py) + the Gemini insert
SFX = os.path.join(ROOT, "art/out/promo/bannockburn/sfx") + "/"
MONJOIE = os.path.join(ROOT, "art/out/voice_fr/game/soldier_fr_attack_1.wav")
BREAK = CAP + "break_9x16.mp4"            # make_break_lbe.py: the charge breaking on the stakes (1.25 s)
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

# line -> breath before it (s)
ORDER = [("l0", 0.35), ("l1", 0.5), ("l2", 0.35), ("l3", 0.35), ("l4", 0.5), ("l5", 0.5), ("l6", 0.35), ("l7", 0.35),
         ("l8", 0.45), ("l9", 0.55)]
# subtitles: line -> (keys, split hints as fractions of the take); l0 is the hook, l1/l5 and l4's place are titles
SUBS = {"l2": (["l2a", "l2b"], {"en": [0.5], "es": [0.72]}), "l3": (["l3"], []), "l6": (["l6"], []),
        "l7": (["l7a", "l7b"], {"en": [0.55], "es": [0.6]}), "l8": (["l8a", "l8b"], {"en": [0.45], "es": [0.4]}),
        "l9": (["l9"], [])}
L4_AT = {"en": 0.42, "es": 0.47}           # l4: "Poitiers, 1356. | The King of France himself was taken."
HOOK_AT = {"en": 0.5, "es": 0.55}          # l0: "They were not knights. | They were archers."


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
    for ln, breath in ORDER:
        if lang == "es" and ln not in ("l0", "l1"): breath *= 0.85     # the Spanish lines are longer: shorter breaths
        d = dur_of(VOX + ln + ".wav"); at = breath if ln == "l0" else t + breath
        V[ln] = {"at": round(at, 3), "dur": d, "end": at + d}; t = at + d
    hint = lambda ln: SUBS[ln][1][lang] if isinstance(SUBS[ln][1], dict) else SUBS[ln][1]
    sp = {ln: [V[ln]["at"] + split(ln, h) for h in hint(ln)] for ln in SUBS}
    hook2 = V["l0"]["at"] + split("l0", HOOK_AT[lang])
    l4b = V["l4"]["at"] + split("l4", L4_AT[lang])
    hit_t = V["l1"]["at"] - 0.1                                    # "Crécy": the red line on the ridge
    M0 = hit_t - HIT
    def kt(k): return hit_t + k * B
    def snap(x): return kt(round((x - hit_t) / B))

    def g(name, i, **kw):
        base = kw.pop("base", GEN)
        if base == GEN and not os.path.exists(GEN + name + ".mp4") and os.path.exists(STILLS + name + ".mp4"):
            base = STILLS; print(f"  {name}: no FastH3 take yet, the keyframe push-in (make_stills_lbe.py)")
        return dict(src=base + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "default"), amb=MUTE, **kw)
    def gp(src, i, **kw): return dict(src=src, **{"in": i}, grade=kw.pop("grade", "game"), amb=MUTE, **kw)
    EDIT = [
        (g("x_sky", 0.0, speed=0.85),                              hit_t),                         # the hook: the sky goes black
        (g("c_ridge", 0.0, speed=0.9),                             snap(sp["l2"][0])),             # Crécy; "They out-shot the Genoese..."
        (g("c_genoese", 0.3, speed=0.9),                           snap(V["l3"]["at"] - 0.1)),     # "...three arrows to every bolt."
        (g("c_charge", 0.0, speed=0.85),                           snap(V["l4"]["at"] - 0.1)),     # charge after charge
        (g("x_sky", 2.4, speed=0.85),                              snap(l4b - 0.05)),              # Poitiers, 1356: the arrows again
        (g("f_john", 0.0, speed=0.85, base=HGEN),                  snap(V["l5"]["at"] - 0.1)),     # Poitiers: the king taken
        (g("a_stakes", 0.0, speed=0.9),                            snap(V["l6"]["at"] + 0.8 * V["l6"]["dur"])),  # Agincourt; mud, stakes
        (gp(BREAK, 0.0, speed=0.7, until=1.22, grade="default", z0=1.0, z1=1.05), snap(V["l7"]["at"] - 0.1)),   # the charge breaks on the stakes
        (g("a_storm", 0.0, speed=0.85),                            snap(sp["l8"][0])),             # sank to their knees; 6,000 fell
        (g("a_legend", 0.0, speed=0.85),                           snap(V["l9"]["at"] - 0.15)),    # the longbow became a legend
    ]
    exit_k = math.ceil((V["l9"]["end"] + 0.6 - hit_t) / B)
    t_end = round(kt(exit_k) * 30) / 30
    # the skirmish: the red line loosing, the blue charge tracked as the volleys bring it down, then the whole field
    # (lbe_break's first 2 s show the map's edge, so it is entered at 2.6 s)
    EDIT.append((gp(CAP + "lbe_line.mp4", 1.0, speed=0.9), kt(exit_k - 7)))
    EDIT.append((gp(CAP + "lbe_break.mp4", 2.6, speed=0.8), kt(exit_k - 3)))
    EDIT.append((gp(CAP + "lbe_wide.mp4", 3.5, speed=0.8), t_end))
    shots, names, overlays, t = [], [], [], 0.0
    for s, end in EDIT:
        end = round(end * 30) / 30
        s = dict(s); d = round(end - t, 4); spd = s.get("speed", 1.0); nm = os.path.basename(s["src"]).split(".")[0]
        if nm in names: nm += "_b"
        names.append(nm)
        if os.environ.get("LBE_DRY") and not os.path.exists(s["src"]): s["src"] = HGEN + "h_archers.mp4"   # before all takes are in
        have = dur_of(s["src"])
        lim = s.pop("until", None)
        if lim and s["in"] + d * spd > lim:                         # stop before a given source time (the clip's next shot)
            s["speed"] = spd = round((lim - s["in"]) / d, 3); print(f"  {nm}: speed -> {spd} (until {lim})")
        if s["in"] + d * spd > have - 0.04:                         # a short take: slow it to fit rather than fail
            s["speed"] = spd = round((have - 0.06 - s["in"]) / d, 3); print(f"  {nm}: speed -> {spd}")
        s["dur"] = d
        assert d > 0.3 and (spd > 0.45 or os.environ.get("LBE_DRY")), (nm, d, spd)
        shots.append(s); t = end
    starts = [0.0]
    for s in shots[:-1]: starts.append(starts[-1] + s["dur"])
    cut = {n: (a, a + s["dur"]) for n, s, a in zip(names, shots, starts)}
    END_DUR = round((RING + 0.35) * 30) / 30
    shots.append({"title": {"bg": TXT + "end_bg.jpg", "text": TXT + "end_text.png", "soon": TXT + "end_cta.png",
                            "dur": round(END_DUR + 0.4, 3), "text_at": 0.5, "soon_at": 1.3}, "xf": 0.4, "xfk": "fadeblack"})
    total = t_end - 0.4 + END_DUR + 0.4

    def ov(png, a, b, fade=0.1): overlays.append({"png": TXT + png, "at": round(a, 3), "dur": round(b - a, 3), "fade": fade})
    ov("hook_1.png", 0.1, hook2 - 0.08, 0)
    ov("hook_2.png", hook2 - 0.08, cut["x_sky"][1] - 0.05, 0)
    ov("place_crecy.png", V["l1"]["at"] - 0.1, V["l1"]["end"] + 0.3, 0.1)
    ov("tag_crecy.png", V["l1"]["at"] - 0.1, cut["c_genoese"][1] - 0.05, 0.1)
    ov("place_poitiers.png", V["l4"]["at"] - 0.1, l4b - 0.05, 0.1)
    ov("tag_poitiers.png", cut["x_sky_b"][0] + 0.1, cut["f_john"][1] - 0.05, 0.1)
    ov("place_agincourt.png", V["l5"]["at"] - 0.1, V["l5"]["end"] + 0.25, 0.1)
    ov("tag_agincourt.png", cut["a_stakes"][0] + 0.1, cut["a_storm"][1] - 0.05, 0.1)
    ov("tag_gameplay.png", cut["lbe_line"][0], cut["lbe_wide"][1], 0.08)
    subs = [["l4b", l4b - 0.05, V["l4"]["end"] + 0.3]]
    for ln, (keys, _) in SUBS.items():
        bnd = [V[ln]["at"] - 0.1] + [x - 0.05 for x in sp[ln]] + [V[ln]["end"] + 0.3]
        for i, k in enumerate(keys): subs.append([k, bnd[i], bnd[i + 1]])
    subs.sort(key=lambda x: x[1])
    for i in range(len(subs) - 1): subs[i][2] = min(subs[i][2], subs[i + 1][1] - 0.06)
    for k, a, b in subs: ov(f"sub_{k}.png", a, b, 0.08)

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
    add(R + "wind_cold.wav", 0.0, -20); add(SFX + "volley.wav", 0.12, -6); add(SFX + "volley.wav", 0.75, -10)   # the hook
    add(SFX + "boom.wav", hook2 - 0.05, -10)
    add(SFX + "boom.wav", hit_t, -5); add(SFX + "volley.wav", hit_t + 0.25, -8); add(SFX + "cheer.wav", hit_t + 0.1, -15)
    add(SFX + "volley.wav", cut["c_genoese"][0] + 0.1, -9); add(R + "sword_draw.wav", cut["c_genoese"][0] + 0.5, -20)
    add(R + "hooves_gallop.wav", cut["c_charge"][0], -9); add(SFX + "hooves.wav", cut["c_charge"][0] + 0.2, -12)
    add(SFX + "volley.wav", cut["c_charge"][0] + 0.6, -10); add(SFX + "volley.wav", cut["c_charge"][0] + 2.8, -12)
    add(SFX + "volley.wav", cut["x_sky_b"][0] + 0.1, -9)
    add(R + "wind_cold.wav", cut["f_john"][0], -19); add(R + "sword_draw.wav", cut["f_john"][0] + 0.4, -18)
    add(R + "rain_heavy.wav", cut["a_stakes"][0], -16); add(R + "wind_cold.wav", cut["a_stakes"][0], -23)
    add(SFX + "volley.wav", cut["a_stakes"][1] - 0.6, -10)
    add(R + "hooves_gallop.wav", cut["break_9x16"][0], -10); add(R + "anvil.wav", cut["break_9x16"][0] + 0.25, -22)
    add(SFX + "boom.wav", cut["break_9x16"][0] + 0.5, -12)
    add(R + "rain_heavy.wav", cut["a_storm"][0], -16); add(SFX + "volley.wav", cut["a_storm"][0] + 0.2, -8)
    add(SFX + "volley.wav", cut["a_storm"][0] + 2.2, -11)
    add(R + "wind_cold.wav", cut["a_legend"][0], -19); add(SFX + "cheer.wav", cut["a_legend"][0] + 0.6, -17)
    add(SFX + "volley.wav", cut["lbe_line"][0] + 0.1, -12); add(R + "hooves_gallop.wav", cut["lbe_line"][0] + 0.3, -16)
    add(MONJOIE, cut["lbe_break"][0] + 0.1, -8); add(R + "hooves_gallop.wav", cut["lbe_break"][0], -13)
    add(SFX + "volley.wav", cut["lbe_break"][0] + 0.4, -12); add(SFX + "volley.wav", cut["lbe_wide"][0] + 0.2, -13)
    sfx = S + [{"path": VOX + ln + ".wav", "at": V[ln]["at"], "db": -1} for ln, _ in ORDER]

    spans = [(V[ln]["at"], V[ln]["end"]) for ln, _ in ORDER]
    bed_p = bed(WORK, total, M0, hit_t, kt(exit_k), t_end, spans)
    cfg = {"amb_db": MUTE, "crf": 18,
           "music": {"path": bed_p, "start": 0, "db": music_db, "fade_in": 0.02, "fade_out": 0.05, "tail": 0.0},
           "shots": shots, "overlays": overlays, "sfx": sfx}
    json.dump(cfg, open(os.path.join(HERE, f"edl_lbe_{lang}.json"), "w"), indent=1)
    tl = {"total": round(total, 3), "hit": round(hit_t, 3), "M0": round(M0, 3), "exit_k": exit_k, "end_card": round(t_end, 3),
          "vo": {k: (v["at"], round(v["end"], 3)) for k, v in V.items()}, "cuts": {k: (round(a, 3), round(b, 3)) for k, (a, b) in cut.items()},
          "subs": [(k, round(a, 3), round(b, 3)) for k, a, b in subs]}
    json.dump(tl, open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
    print(f"[{lang}] {len(shots) - 1} shots + end card -> {total:.2f}s  (hit {hit_t:.2f}, music from {M0:.2f}, end card {t_end:.2f})")
    return cfg, OUTD


def bed(WORK, total, M0, hit_t, x_t, t_end, spans):
    """The march from timeline M0 (if M0 < 0 the track starts -M0 s in): low-passed until the hit, ducked under the
    VO, spliced into the final cadence at the end card, faded to silence (../wallace/make_edl_wallace.py's bed, no drop)."""
    out = os.path.join(WORK, "bed.wav")
    s0 = max(0.0, -M0); lead = max(0.0, M0)
    x1 = x_t - M0; xf = 0.06
    def w(a, b, r1, r2): return f"clip(min((t-({a - r1:.3f}))/{r1},(({b + r2:.3f})-t)/{r2}),0,1)"
    ducks = [(a - 0.1, b + 0.15, -9.0) for a, b in spans]
    gain = "*".join(f"(1-{1 - 10 ** (db / 20):.4f}*{w(a, b, 0.18, 0.35)})" for a, b, db in ducks)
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
