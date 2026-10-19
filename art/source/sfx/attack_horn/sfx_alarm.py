#!/usr/bin/env python3
"""The under-attack alarm (in game: candidate p0_s4, trimmed to 2.1 s, 44.1 kHz mono, -3 dBFS, as art/source/sfx/attack_horn/attack_horn.wav, packed into audio/sfx_bank.js) (attack_horn: AoE2 sounds a horn when you are attacked): Stable Audio 3 medium-base (via art/pipeline/make_sfx.py's
engine loader) + CLAP ranking. Runs in the sa3-sfx image on the Spark:

    scp art/pipeline/make_sfx.py art/source/promo/revenge/sfx_alarm.py spark:~/sfx/
    ssh spark 'HF_HUB_OFFLINE=1 ~/sfx/run.sh python /work/sfx_alarm.py gen --out /work/out_alarm --seeds 4'
    ssh spark 'HF_HUB_OFFLINE=1 ~/sfx/run.sh python /work/sfx_alarm.py rank --out /work/out_alarm'
    rsync -a spark:~/sfx/out_alarm/pick/ art/out/promo/revenge/sfx/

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
    "attack_horn": (["A medieval brass war trumpet sounding a short urgent alarm call, three quick rising blasts, bright and loud, outdoors, no drums, no voices",
                     "An army bugle horn blaring a short call to arms, two sharp blasts and a held note, medieval battlefield alarm, no music, no voices",
                     "A loud medieval herald trumpet fanfare, short and urgent, a call to battle, solo brass, no drums, no voices"],
                    2.5, "a medieval trumpet sounding an alarm", True),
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
    ap = argparse.ArgumentParser(); ap.add_argument("stage", choices=["gen", "rank"]); ap.add_argument("--out", default="/work/out_alarm")
    ap.add_argument("--seeds", type=int, default=4); ap.add_argument("--sounds", nargs="*", default=list(SOUNDS))
    a = ap.parse_args(); gen(a) if a.stage == "gen" else rank(a)
