#!/usr/bin/env python3
"""SFX batch 5, Spark side: Chatterbox attempts at BREATH (not words) for the villager-created 'ssh, be quiet ... ha' (neshama).

The 'shhh' and the 'ha' are generated as SEPARATE takes so each half can be cleaned and the best of each stitched (sfx_batch5_build.py).
Two references for the vill_m recipe (art/pipeline/make_voices.py, sfx_batch3_gen.py): the plain Kokoro am_michael seed, and a
'whisperised' copy of it (same spectral envelope and timing, phases randomised = pure unvoiced excitation) so Chatterbox copies a
breathy delivery.  Chatterbox 0.1.7 has no paralinguistic-tag handling (tags are plain text), the bracket texts are tried anyway.
Every take gets a voicing measure (normalised autocorrelation, 60-400 Hz lags) + band shares, computed here (numpy only).
Run:  ssh spark 'cd ~/voice && ~/bin/spark-claim -g -n "medieval sfx5" -d "villager breath takes" -m 8 -- nice -n 10 venv/bin/python sfx_batch5_gen.py --out ~/voice/sfx5'
"""
import argparse, json
from pathlib import Path
import numpy as np, soundfile as sf

SR = 24000
SHH = ["Shhhhh.", "Shhhh.", "Shh.", "Sh, sh, sh.", "[whisper] Shhhh.", "[breath] Shhhhh.", "Ssshhhhhh!", "Shhhhhhhh..."]  # first run did plain-ref shh0-3 (4 seeds, 3 grids)
HA = ["Haah.", "Ha.", "Haaah...", "[exhale] Ha.", "Hhhaaa.", "[sigh] Haah.", "Hahh."]
GRID = [(0.3, 0.2, 0.7), (0.25, 0.5, 0.6)]
SEEDS = range(3)
SHH_USE = SHH[:5]  # second (reduced) run: GPU queue was slow; skip files that already exist


def frames(w, n=int(0.025 * SR), h=int(0.010 * SR)):
    k = 1 + max(0, (len(w) - n) // h)
    return np.stack([w[i * h:i * h + n] for i in range(k)]) if len(w) >= n else np.zeros((0, n), np.float32)


def metrics(w):
    """voiced_frac: share of active frames with a clear periodicity peak (r>0.5) at 70-400 Hz; r_med its median.
    hf: energy share 3-8 kHz in the 60 Hz-8 kHz band; cen: spectral centroid Hz; dur: active seconds (-35 dB)."""
    w = w.astype(np.float32)
    env = np.abs(w); act = np.nonzero(env > env.max() * 10 ** (-35 / 20))[0]
    if not len(act): return dict(dur=0, voiced_frac=1, r_med=1, hf=0, cen=0)
    w = w[act[0]:act[-1] + 1]
    fr = frames(w)
    if not len(fr): return dict(dur=round(len(w) / SR, 3), voiced_frac=1, r_med=1, hf=0, cen=0)
    e = (fr ** 2).mean(1); keep = e > e.max() * 10 ** (-18 / 10)
    rs = []
    lo, hi = int(SR / 400), int(SR / 70)
    for x in fr[keep]:
        x = x - x.mean(); n = len(x)
        f = np.fft.rfft(x, 2 * n); ac = np.fft.irfft(f * np.conj(f))[:n]
        rs.append(ac[lo:hi].max() / (ac[0] + 1e-12))
    rs = np.array(rs) if rs else np.array([1.0])
    s = np.abs(np.fft.rfft(w * np.hanning(len(w)))) ** 2; fq = np.fft.rfftfreq(len(w), 1 / SR)
    band = (fq >= 60) & (fq <= 8000)
    return dict(dur=round(len(w) / SR, 3), voiced_frac=round(float((rs > 0.5).mean()), 3), r_med=round(float(np.median(rs)), 3),
                hf=round(float(s[(fq >= 3000) & (fq <= 8000)].sum() / (s[band].sum() + 1e-12)), 3),
                cen=round(float((s[band] * fq[band]).sum() / (s[band].sum() + 1e-12))))


def whisperise(w, seed=0):
    from scipy.signal import stft, istft
    f, t, Z = stft(w, SR, nperseg=512)
    ph = np.exp(1j * np.random.default_rng(seed).uniform(0, 2 * np.pi, Z.shape))
    _, y = istft(np.abs(Z) * ph, SR, nperseg=512)
    return (y / (np.abs(y).max() + 1e-9) * 0.7).astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--refs", default=str(Path.home() / "voice/out/refs"))
    a = ap.parse_args()
    import torch, librosa
    from chatterbox.tts import ChatterboxTTS
    from transformers import pipeline
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    seed_wav, sr0 = sf.read(str(Path(a.refs) / "vill_m_seed.wav"), dtype="float32")
    if seed_wav.ndim > 1: seed_wav = seed_wav.mean(1)
    sf.write(out / "ref_whisper.wav", whisperise(seed_wav[: int(10 * sr0)] if sr0 == SR else seed_wav), SR)
    refs = {"plain": str(Path(a.refs) / "vill_m_seed.wav"), "whisp": str(out / "ref_whisper.wav")}
    model = ChatterboxTTS.from_pretrained(device="cuda")
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small.en", device="cuda")
    meta = []
    for kind, texts in (("ha", HA[:5]), ("shh", SHH_USE)):
        for rn, rp in refs.items():
            model.prepare_conditionals(rp, exaggeration=0.4)
            for ti, text in enumerate(texts):
                for gi, (ex, cfg, temp) in enumerate(GRID):
                    for seed in SEEDS:
                        name = f"{rn}_{kind}{ti}_g{gi}_s{seed}"
                        if (out / f"{name}.wav").exists(): continue
                        torch.manual_seed(2000 + seed); torch.cuda.manual_seed_all(2000 + seed)
                        try:
                            w = model.generate(text, exaggeration=ex, cfg_weight=cfg, temperature=temp).squeeze().cpu().numpy().astype(np.float32)
                        except Exception as e:
                            print("fail", rn, kind, text, repr(e)[:80], flush=True); continue
                        tx = asr({"raw": librosa.resample(w, orig_sr=SR, target_sr=16000), "sampling_rate": 16000})["text"].strip()
                        sf.write(out / f"{name}.wav", w, SR)
                        m = metrics(w); m.update(name=name, ref=rn, kind=kind, text=text, exaggeration=ex, cfg_weight=cfg, temperature=temp, seed=2000 + seed, asr=tx[:80])
                        meta.append(m)
                        print(name, repr(text), m["dur"], "v", m["voiced_frac"], "hf", m["hf"], repr(tx[:40]), flush=True)
                        (out / "takes_run2.json").write_text(json.dumps(meta, indent=1))
    (out / "takes.json").write_text(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
