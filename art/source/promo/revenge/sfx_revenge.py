#!/usr/bin/env python3
"""Ambience and accents for the revenge short: Stable Audio 3 medium-base (via art/pipeline/make_sfx.py's
engine loader) + CLAP ranking. Runs in the sa3-sfx image on the Spark:

    scp art/pipeline/make_sfx.py art/source/promo/revenge/sfx_revenge.py spark:~/sfx/
    ssh spark 'HF_HUB_OFFLINE=1 ~/sfx/run.sh python /work/sfx_revenge.py gen --out /work/out_revenge --seeds 4'
    ssh spark 'HF_HUB_OFFLINE=1 ~/sfx/run.sh python /work/sfx_revenge.py rank --out /work/out_revenge'
    rsync -a spark:~/sfx/out_revenge/pick/ art/out/promo/revenge/sfx/

rank: every candidate is scored by CLAP (laion/clap-htsat-unfused) as similarity to its description
minus the best of the negatives (electronic beeps, a voice, music), and rejected outright if it has a
narrow tonal spike (the 172 Hz arrow_flesh beep that shipped once) unless the sound is meant to be
tonal (the horn). The best take of each sound is written to pick/<sound>.wav (48 kHz stereo,
-1 dBFS peak, 12 ms fade at both ends so no edge clicks). arrow_flesh is never used.
"""
import argparse, glob, json, os, sys, time
from pathlib import Path
import numpy as np

sys.path.insert(0, "/work")
# name: (prompts, seconds, CLAP description, tonal allowed)
SOUNDS = {
    "fire_roar": (["A large timber house burning at night, a roaring fire with crackling and popping wood, close, no music, no voices",
                   "Big bonfire roaring and crackling, burning thatch and timber, intense fire sound, outdoors, no music"],
                  9, "a large fire roaring and crackling", False),
    "fire_embers": (["Smouldering embers crackling softly after a fire, quiet pops and hiss, still morning, no music",
                     "Quiet crackle of a dying fire, a few soft pops, calm, outdoors, no music"],
                    8, "a quiet fire crackling softly", False),
    "hooves_gallop": (["A group of horses galloping fast past the camera on muddy ground, thundering hooves, no music, no voices",
                       "Cavalry charge, many horses galloping on wet earth, heavy hoofbeats passing by, no music"],
                      6, "many horses galloping on muddy ground", False),
    "hooves_walk": (["Many horses walking slowly on a dirt road, chain mail jingling and leather harness creaking, no music",
                     "Mounted knights riding at a walk, slow hoofbeats, armour clinking, outdoors, no music"],
                    7, "horses walking slowly with armour jingling", False),
    "rain_heavy": (["Heavy rain pouring down on a muddy farmyard, steady downpour, no thunder, no music",
                    "Torrential rain falling on mud and a wooden barn roof, constant heavy rain, no music"],
                   8, "heavy rain pouring down", False),
    "wind_cold": (["Cold desolate wind blowing over an empty burned field at dawn, soft gusts, no birds, no music",
                   "Bleak quiet wind, soft and hollow, outdoors, no music, no voices"],
                  8, "a cold soft wind blowing", False),
    "anvil": (["A blacksmith hammer striking a hot iron bar on an anvil, two clear ringing strikes, close, dry, no music",
               "Smith's hammer hitting an anvil twice, metallic ring, forge foley, no music"],
              3, "a hammer striking an anvil", False),
    "village_dusk": (["A quiet medieval village at dusk: distant sheep bleating, a dog barking far away, evening birds, gentle, no music",
                      "Peaceful countryside evening ambience, sheep in the distance, a few birds, calm, no music"],
                     8, "a quiet village in the evening with sheep and birds", False),
    "army_march": (["A large army of soldiers marching in step on a dirt road, heavy boots and chain mail clinking rhythmically, no music",
                    "Hundreds of armoured soldiers marching, rhythmic footsteps and jingling mail, outdoors, no music"],
                   7, "an army marching with boots and chain mail", False),
    "war_horn": (["A single deep medieval war horn blowing one long low note across a valley, outdoors, natural, no music",
                  "One long low call of an animal horn in the distance, echoing over hills, no music"],
                 5, "a deep war horn blowing in the distance", True),
    "sword_draw": (["A steel sword drawn slowly from its scabbard with a long metallic ring, close, dry, no music",
                    "Sword unsheathed, a scrape of steel and a bright ring, foley, no music"],
                   2.5, "a sword being drawn from its scabbard", False),
    "collapse_big": (["A large burning timber hall collapsing, beams cracking and crashing down, a deep rumble, no music",
                      "Huge wooden building falling in, splintering timber and crashing debris, no music"],
                     5, "a large wooden building collapsing", False),
}
NEG = ["electronic beeps and synthesizer tones", "a human voice speaking", "music with a melody", "static hiss and digital noise"]


def gen(a):
    import soundfile as sf
    import make_sfx
    eng_args = argparse.Namespace(engine="sa3", model="medium-base", steps=None, cfg=None, half=False, negative=False)
    model_id, tag, g, params = make_sfx.make_engine(eng_args)
    for name in a.sounds:
        prompts, sec, _, _ = SOUNDS[name]
        d = Path(a.out) / "cand" / name; d.mkdir(parents=True, exist_ok=True)
        for pi, pr in enumerate(prompts):
            for s in range(1, a.seeds + 1):
                f = d / f"{name}_p{pi}_s{s}.wav"
                if f.exists(): continue
                t0 = time.time(); w, sr = g(pr, sec, s)
                sf.write(f, w.astype(np.float32), sr)
                print(f"{f.name} {time.time() - t0:.0f}s", flush=True)


def tonal_spike(w, sr):
    """Largest narrow-band peak over the local median in the long-term spectrum (dB): a beep sticks out 25+ dB."""
    n = 1 << 15; x = w[: len(w) // n * n].reshape(-1, n) if len(w) >= n else np.pad(w, (0, n - len(w)))[None]
    S = np.mean(np.abs(np.fft.rfft(x * np.hanning(n), axis=1)) ** 2, 0); L = 10 * np.log10(S + 1e-12)
    f = np.fft.rfftfreq(n, 1 / sr); band = (f > 60) & (f < 8000)
    from scipy.ndimage import median_filter
    med = median_filter(L, size=301)
    return float((L - med)[band].max())


def rank(a):
    import soundfile as sf, librosa, torch
    from transformers import ClapModel, ClapProcessor
    T = lambda x: x if torch.is_tensor(x) else (x.pooler_output if getattr(x, "pooler_output", None) is not None else x[0])
    m = ClapModel.from_pretrained("laion/clap-htsat-unfused").eval(); p = ClapProcessor.from_pretrained("laion/clap-htsat-unfused")
    pick = Path(a.out) / "pick"; pick.mkdir(parents=True, exist_ok=True); report = {}
    for name, (_, _, desc, tonal_ok) in SOUNDS.items():
        fs = sorted(glob.glob(f"{a.out}/cand/{name}/*.wav"))
        if not fs: continue
        ti = p(text=[desc] + NEG, return_tensors="pt", padding=True)
        with torch.no_grad(): te = T(m.get_text_features(**ti)); te = te / te.norm(dim=-1, keepdim=True)
        rows = []
        for f in fs:
            w, sr = sf.read(f, dtype="float32"); mono = w.mean(1) if w.ndim > 1 else w
            if not np.isfinite(mono).all() or np.abs(mono).max() < 1e-4: continue
            ai = p(audio=[librosa.resample(mono, orig_sr=sr, target_sr=48000)], sampling_rate=48000, return_tensors="pt")
            with torch.no_grad(): ae = T(m.get_audio_features(**ai)); ae = ae / ae.norm(dim=-1, keepdim=True)
            s = (ae @ te.T)[0].numpy(); spike = tonal_spike(mono, sr)
            clip = float(np.mean(np.abs(mono) > 0.99))
            sc = float(s[0] - s[1:].max()) - (0 if tonal_ok or spike < 22 else 1.0) - clip * 20
            rows.append((sc, float(s[0]), spike, os.path.basename(f)))
        rows.sort(reverse=True); report[name] = rows[:5]
        print(name); [print(f"  {r[0]:+.3f} pos {r[1]:.3f} spike {r[2]:4.1f} dB  {r[3]}") for r in rows[:5]]
        w, sr = sf.read(f"{a.out}/cand/{name}/{rows[0][3]}", dtype="float32")
        if w.ndim == 1: w = np.stack([w, w], 1)
        if sr != 48000: w = librosa.resample(w.T, orig_sr=sr, target_sr=48000).T; sr = 48000
        w = w / (np.abs(w).max() + 1e-9) * 10 ** (-1 / 20)
        k = int(0.012 * sr); ramp = np.linspace(0, 1, k, dtype=np.float32)[:, None]
        w[:k] *= ramp; w[-k:] *= ramp[::-1]
        sf.write(pick / f"{name}.wav", w.astype(np.float32), sr, subtype="PCM_16")
    json.dump(report, open(f"{a.out}/rank.json", "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("stage", choices=["gen", "rank"]); ap.add_argument("--out", default="/work/out_revenge")
    ap.add_argument("--seeds", type=int, default=4); ap.add_argument("--sounds", nargs="*", default=list(SOUNDS))
    a = ap.parse_args(); gen(a) if a.stage == "gen" else rank(a)
