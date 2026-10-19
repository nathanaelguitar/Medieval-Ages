#!/usr/bin/env python3
"""Edit list + music bed for the Hundred Years' War short, EN or ES (the Wallace recipe: ../wallace/make_edl_wallace.py,
for ../chess/assemble_chess.py via ../bannockburn/assemble_bannockburn.py).

Both cuts use the same pictures; the cut is built on each language's narration (vox_<lang>/pick/<line>.wav): each
line follows the previous one with a set breath, and the cuts land on words inside the lines (pauses found with
silencedetect, the gap nearest a hint given as a fraction of the take).

Music: the user's own French war song, art/source/music/suno/oriflamme.mp3 (156.2 s; a pulse every 1.0 s on
x.15, half-beats on x.65; measured with ../beats.py / ../onsets.py). Sections (Whisper, track time): instrumental
intro 0-50; sung verse "Monjoie! Ferez, barons..." 51-67; instrumental 67-75; chorus 75-88; instrumental 88-92, a
dip 92.2-94.1 and the full-band hit at 94.147; steady drums 94-110; chant and the war cry "Monjoie" 110-135; a
silent break 135.2-138.1; the return hit at 138.143; the last two hits at 150.148 / 151.146, silence by 152.6.
The bed (one WAV for the whole timeline) is the track from (94.147 - hit) to 138.143 played straight, so the hit
at 94.147 lands on the cut to the ranks of gendarmes ("Its heavy cavalry..." / "Su caballería pesada...") and the
break runs under the last line, the return hit on the end card; if a cut's narration is longer or shorter than the
44 s between the two hits, whole pulses are repeated or skipped in the steady-drum stretch before 102.144. On the
end card it splices (on a pulse, 30 ms) from 140.140 into 149.149, so the song's own last two hits and decay close
the film to true silence. It ducks under every VO line, deeper where the track is sung. After the hit, cuts snap
to its half-beat grid. FastH3's own audio is muted on every take; the scene sound is the Bannockburn SFX set, plus
the game's own Franceis cry "Monjoie !" (art/out/voice_fr/game/soldier_fr_attack_1.wav) on the gameplay charge.

Usage: make_edl_hyw.py en|es   -> edl_hyw_<lang>.json, out/promo/hyw/<lang>/work/...
Render: render_hyw.py en|es
"""
import json, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
OUTH = os.path.join(ROOT, "art/out/promo/hyw")
MUSIC = os.path.join(ROOT, "art/source/music/suno/oriflamme.mp3")
GEN = os.path.join(OUTH, "gen") + "/"                                  # FastH3 takes (rsynced from ~/fasth3_hyw/out)
CAP = os.path.join(OUTH, "clips") + "/"                                # skirmish captures (capture_hyw.py)
SFX = os.path.join(ROOT, "art/out/promo/bannockburn/sfx") + "/"
MONJOIE = os.path.join(ROOT, "art/out/voice_fr/game/soldier_fr_attack_1.wav")
# one shot from the user's Agincourt clip, arrows glancing off a breastplate in sparks, pre-cropped to 9:16 and
# warmed by make_glance_hyw.py (its source time 3.0-4.4 s; the clip's other shots break the colour rule)
GLANCE = CAP + "glance_9x16.mp4"
B = 0.5                                   # half-beat of the 1.0 s pulse
T_HIT, T_RET = 94.147, 138.143            # the full-band hit after the dip; the return after the silent break
T_OUT, T_FIN, T_END = 140.140, 149.149, 152.9   # end card: leave on this pulse, enter the last bars, the end of the decay
P_LOOP = 102.144                          # whole pulses repeated/skipped just before here (steady drums)
SUNG = [(50.5, 67.0), (75.0, 88.3), (110.0, 137.0), (140.0, 145.6)]
RING = 5.2                                # end card: the song's last two hits and their decay
MUTE = -90

def dur_of(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)

def gaps(p):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "silencedetect=n=-38dB:d=0.04", "-f", "null", "-"], capture_output=True, text=True)
    s = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]; e = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(s, e))

# line -> breath before it (s)
ORDER = [("l0", 0.4), ("l1", 0.55), ("l2", 0.4), ("l3", 0.45), ("l4", 0.35), ("l5", 0.6), ("l6", 0.35), ("l7", 0.7), ("l8", 0.45),
         ("l9", 0.45), ("l10", 0.45), ("l11", 0.4), ("l12", 0.6), ("l13", 0.55), ("l14", 0.3)]
# subtitles: line -> (keys, split hints as fractions of the take); l0, l1, l3 and l2's place are shown as titles
SUBS = {"l4": (["l4"], []), "l5": (["l5"], []), "l6": (["l6a", "l6b"], {"en": [0.36], "es": [0.45]}),
        "l7": (["l7a", "l7b"], {"en": [0.5], "es": [0.52]}), "l8": (["l8"], []),
        "l9": (["l9a", "l9b", "l9c"], {"en": [0.2, 0.6], "es": [0.22, 0.72]}),
        "l10": (["l10a", "l10b", "l10c"], {"en": [0.2, 0.62], "es": [0.24, 0.74]}),
        "l11": (["l11"], []), "l12": (["l12a", "l12b"], {"en": [0.5], "es": [0.4]}), "l13": (["l13"], []), "l14": (["l14"], [])}
L2_AT = {"en": 0.5, "es": 0.47}            # l2: "Poitiers, 1356. | The French king himself is captured."
HOOK_AT = {"en": 0.55, "es": 0.6}          # l0: "The longbow won the battles. | France won the war."
GLANCE_DUR = 1.6                          # the glance, cut in under the end of l4 ("...shattered the French knights.")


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
        if lang == "es" and ln not in ("l0", "l7"): breath *= 0.85     # the Spanish lines are longer: shorter breaths
        d = dur_of(VOX + ln + ".wav"); at = breath if ln == "l0" else t + breath
        V[ln] = {"at": round(at, 3), "dur": d, "end": at + d}; t = at + d
    hint = lambda ln: SUBS[ln][1][lang] if isinstance(SUBS[ln][1], dict) else SUBS[ln][1]
    sp = {ln: [V[ln]["at"] + split(ln, h) for h in hint(ln)] for ln in SUBS}
    hook2 = V["l0"]["at"] + split("l0", HOOK_AT[lang])
    l2b = V["l2"]["at"] + split("l2", L2_AT[lang])
    hit_t = V["l7"]["at"] - 0.08                                   # the ranks of gendarmes
    def kt(k): return hit_t + k * B
    def snap(x): return kt(round((x - hit_t) / B))

    def g(name, i, **kw): return dict(src=GEN + name + ".mp4", **{"in": i}, grade=kw.pop("grade", "default"), amb=MUTE, **kw)
    def gp(src, i, **kw): return dict(src=src, **{"in": i}, grade=kw.pop("grade", "game"), amb=MUTE, **kw)
    EDIT = [
        (g("h_archers", 0.0, speed=0.85),                         hook2 - 0.05),                  # "The longbow won the battles."
        (g("f_banner", 0.0, speed=0.8),                           V["l1"]["at"] - 0.1),           # "France won the war."
        (g("f_crecy", 0.0, speed=0.85),                           V["l2"]["at"] - 0.1),
        (g("f_john", 0.0, speed=0.85),                            V["l3"]["at"] - 0.1),
        (g("f_mud", 0.0, speed=0.85),                             V["l5"]["at"] - 0.1 - GLANCE_DUR),
        (gp(GLANCE, 0.15, speed=0.7, until=1.3, grade="default", z0=1.0, z1=1.05), V["l5"]["at"] - 0.1),
        (g("c_ordinance", 0.0, speed=0.85),                       hit_t),
        (g("g_muster", 0.0),                                      snap(V["l8"]["at"] - 0.1)),
        (g("a_field", 0.0, speed=0.9),                            snap(sp["l9"][1])),             # "...and the cavalry"
        (g("g_charge", 0.0, speed=0.9),                           snap(V["l10"]["at"] - 0.1)),
        (g("a_guns", 0.0, speed=0.9),                             snap(V["l12"]["at"] - 0.1)),
        (g("f_banner", 2.2),                                      snap(V["l13"]["at"] - 0.15)),
    ]
    exit_k = 2 * math.ceil(V["l14"]["end"] + 0.6 - hit_t)              # whole pulses (the bed repeats/skips whole pulses)
    t_end = round(kt(exit_k) * 30) / 30
    # the skirmish: the longbowmen loosing as the knights come into view, then the knights' charge, tracked; both
    # end before contact ("until": the last source second used), so no hit splashes or blood
    EDIT.append((gp(CAP + "hyw_volley.mp4", 1.2, speed=0.8, until=3.9), kt(exit_k - 10)))
    EDIT.append((gp(CAP + "hyw_charge.mp4", 0.2, speed=0.8, until=3.6), t_end))
    shots, names, overlays, t = [], [], [], 0.0
    for s, end in EDIT:
        end = round(end * 30) / 30
        s = dict(s); d = round(end - t, 4); spd = s.get("speed", 1.0); nm = os.path.basename(s["src"]).split(".")[0]
        if nm in names: nm += "_b"
        names.append(nm)
        if os.environ.get("HYW_DRY") and not os.path.exists(s["src"]): s["src"] = GEN + "h_archers.mp4"   # before all takes are in
        have = dur_of(s["src"])
        lim = s.pop("until", None)
        if lim and s["in"] + d * spd > lim:                         # stop before a given source time (contact)
            s["speed"] = spd = round((lim - s["in"]) / d, 3); print(f"  {nm}: speed -> {spd} (until {lim})")
        if s["in"] + d * spd > have - 0.04:                         # a short take: slow it to fit rather than fail
            s["speed"] = spd = round((have - 0.06 - s["in"]) / d, 3); print(f"  {nm}: speed -> {spd}")
        s["dur"] = d
        assert d > 0.3 and (spd > 0.45 or os.environ.get("HYW_DRY")), (nm, d, spd)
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
    ov("hook_2.png", hook2 - 0.08, cut["f_banner"][1] - 0.05, 0)
    ov("place_crecy.png", V["l1"]["at"] - 0.1, cut["f_crecy"][1] - 0.05, 0.1)
    ov("tag_crecy.png", V["l1"]["at"] - 0.1, cut["f_crecy"][1] - 0.05, 0.1)
    ov("place_poitiers.png", V["l2"]["at"] - 0.1, l2b - 0.05, 0.1)
    ov("tag_poitiers.png", cut["f_john"][0] + 0.1, cut["f_john"][1] - 0.05, 0.1)
    ov("place_agincourt.png", V["l3"]["at"] - 0.1, V["l3"]["end"] + 0.25, 0.1)
    ov("tag_agincourt.png", cut["f_mud"][0] + 0.1, cut["f_mud"][1] - 0.05, 0.1)
    ov("tag_ordonnance.png", V["l6"]["at"] - 0.1, cut["c_ordinance"][1] - 0.05, 0.1)
    ov("tag_formigny.png", cut["a_field"][0] + 0.15, cut["g_charge"][1] - 0.05, 0.1)
    ov("tag_castillon.png", cut["a_guns"][0] + 0.15, cut["a_guns"][1] - 0.05, 0.1)
    ov("tag_gameplay.png", cut["hyw_volley"][0], cut["hyw_charge"][1], 0.08)
    subs = [["l2b", l2b - 0.05, V["l2"]["end"] + 0.3]]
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
    add(R + "wind_cold.wav", 0.0, -20); add(SFX + "volley.wav", 0.15, -8); add(SFX + "boom.wav", hook2 - 0.05, -10)
    add(R + "wind_cold.wav", cut["f_banner"][0], -22)
    add(SFX + "hooves.wav", cut["f_crecy"][0], -12); add(SFX + "volley.wav", cut["f_crecy"][0] + 0.3, -11)
    add(R + "wind_cold.wav", cut["f_john"][0], -20); add(R + "sword_draw.wav", cut["f_john"][0] + 0.4, -18)
    add(R + "rain_heavy.wav", cut["f_mud"][0], -16); add(SFX + "volley.wav", cut["f_mud"][0] + 0.8, -12)
    add(R + "anvil.wav", cut["glance_9x16"][0] + 0.12, -22)
    add(R + "village_dusk.wav", cut["c_ordinance"][0], -24)
    add(SFX + "boom.wav", hit_t, -5); add(R + "hooves_walk.wav", hit_t, -15); add(SFX + "march.wav", hit_t + 0.05, -12)
    add(SFX + "boom.wav", cut["a_field"][0] + 0.5, -8)
    add(R + "hooves_gallop.wav", cut["g_charge"][0], -9); add(SFX + "cheer.wav", cut["g_charge"][0] + 0.2, -14)
    add(SFX + "boom.wav", cut["a_guns"][0] + 0.3, -7); add(SFX + "boom.wav", cut["a_guns"][0] + 2.4, -9)
    add(R + "wind_cold.wav", cut["f_banner_b"][0], -21); add(SFX + "cheer.wav", cut["f_banner_b"][0] + 0.8, -16)
    add(SFX + "volley.wav", cut["hyw_volley"][0] + 0.1, -13); add(R + "hooves_gallop.wav", cut["hyw_volley"][0] + 1.0, -16)
    add(R + "hooves_gallop.wav", cut["hyw_charge"][0], -13); add(MONJOIE, cut["hyw_charge"][0] + 0.2, -6)
    sfx = S + [{"path": VOX + ln + ".wav", "at": V[ln]["at"], "db": -1} for ln, _ in ORDER]

    spans = [(V[ln]["at"], V[ln]["end"]) for ln, _ in ORDER]
    bed_p, segs = bed(WORK, total, hit_t, t_end, spans)
    cfg = {"amb_db": MUTE, "crf": 18,
           "music": {"path": bed_p, "start": 0, "db": music_db, "fade_in": 0.02, "fade_out": 0.05, "tail": 0.0},
           "shots": shots, "overlays": overlays, "sfx": sfx}
    json.dump(cfg, open(os.path.join(HERE, f"edl_hyw_{lang}.json"), "w"), indent=1)
    tl = {"total": round(total, 3), "hit": round(hit_t, 3), "bed_segments": segs, "exit_k": exit_k, "end_card": round(t_end, 3),
          "vo": {k: (v["at"], round(v["end"], 3)) for k, v in V.items()}, "cuts": {k: (round(a, 3), round(b, 3)) for k, (a, b) in cut.items()},
          "subs": [(k, round(a, 3), round(b, 3)) for k, a, b in subs]}
    json.dump(tl, open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
    print(f"[{lang}] {len(shots) - 1} shots + end card -> {total:.2f}s  (hit {hit_t:.2f}, end card {t_end:.2f}); bed {segs}")
    return cfg, OUTD


def bed(WORK, total, hit_t, t_end, spans):
    """oriflamme.mp3 laid on the timeline (see the module doc): straight from T_HIT - hit_t to T_RET, whole pulses
    repeated/skipped before P_LOOP so T_RET lands on t_end, then T_RET..T_OUT, spliced into T_FIN..T_END. Ducked
    -9 dB under each VO line, -15 dB where the song is sung. Returns (wav, [(track_in, track_out), ...])."""
    out = os.path.join(WORK, "bed.wav")
    n = round(t_end - hit_t); assert abs((t_end - hit_t) - n) < 0.02, (t_end, hit_t)
    delta = n - round(T_RET - T_HIT)                         # + repeat, - skip (whole pulses)
    a0 = T_HIT - hit_t; assert a0 > 0
    if delta >= 0: segs = [(a0, P_LOOP)] + [(P_LOOP - delta, P_LOOP)] * (1 if delta else 0) + [(P_LOOP, T_RET)]
    else: segs = [(a0, P_LOOP), (P_LOOP - delta, T_RET)]
    segs = [x for x in segs if x[1] - x[0] > 0.01] + [(T_RET, T_OUT), (T_FIN, T_END)]
    xf = 0.03
    # timeline -> track map, to duck deeper where the song is sung
    tmap, t = [], 0.0
    for a, b in segs: tmap.append((t, a, b)); t += b - a
    def track_at(x):
        for t0, a, b in tmap:
            if t0 <= x < t0 + (b - a): return a + (x - t0)
        return T_END
    def sung(x0, x1):
        return any(lo < track_at(x) < hi for x in (x0, (x0 + x1) / 2, x1) for lo, hi in SUNG)
    def w(a, b, r1, r2): return f"clip(min((t-({a - r1:.3f}))/{r1},(({b + r2:.3f})-t)/{r2}),0,1)"
    ducks = [(a - 0.1, b + 0.15, -15.0 if sung(a, b) else -9.0) for a, b in spans]
    gain = "*".join(f"(1-{1 - 10 ** (db / 20):.4f}*{w(a, b, 0.18, 0.35)})" for a, b, db in ducks)
    parts, chain = [], ""
    for i, (a, b) in enumerate(segs):
        last = i == len(segs) - 1
        parts.append(f"[0:a]atrim=start={a:.4f}:end={b + (0 if last else xf):.4f},asetpts=PTS-STARTPTS,"
                     f"aformat=sample_rates=48000:channel_layouts=stereo[s{i}]")
    cur = "s0"
    for i in range(1, len(segs)):
        parts.append(f"[{cur}][s{i}]acrossfade=d={xf}:c1=tri:c2=tri[x{i}]"); cur = f"x{i}"
    fc = ";".join(parts) + (f";[{cur}]afade=t=in:st=0:d=1.2,volume=eval=frame:volume='{gain}',"
                            f"afade=t=out:st={total - 0.25:.3f}:d=0.25,apad,atrim=duration={total:.3f}[out]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", MUSIC, "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s24le", out], check=True)
    return out, [(round(a, 3), round(b, 3)) for a, b in segs]


if __name__ == "__main__":
    build(sys.argv[1])
