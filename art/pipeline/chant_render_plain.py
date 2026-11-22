#!/usr/bin/env python3
"""Plainchant render v2 from Logic's male choir multisamples (read in place or from a private temp copy; only the
finished performances ever leave the machine, see docs/CHANT_AUDIO.md).

What differs from chant_render_logic.py (rejected as 'too choral / pad-like'):
- FREE RHYTHM: syllable lengths by rule (unaccented 0.35-0.55 s, accented/neume 0.75-1.4 s, phrase-final 1.6-2.8 s),
  a 0.6-1.2 s breath between phrases, short phrases merged to 6-14 s. No metre, no beat.
- UNISON only (6 singers = two half-choirs of 3), no octave layer, no pad: each note is the SUSTAIN LOOP of a sample
  (start at a random loop offset, so no sample attack is re-triggered), notes join by 80-150 ms raised-cosine
  crossfades; only the phrase start has a ~120 ms attack plus a consonant puff.
- pitch: nearest sample root (<= 1.5 semitones of shift), per-sample measured tuning removed, singer detune +-6 cents,
  slow independent drift (<3 cents/s), NO vibrato added, timing scatter +-20 ms per note per singer.
- soft swell (+2.5 dB) to 55 % of the phrase and a taper at the end; consonant noise at -32 dB; breath bed; warm tilt.
- stereo: half-choirs panned +-13 %, 12 ms Haas on the right; church IR RT60 ~5.8 s low / 5 s mid / 2 s high,
  30 ms pre-delay, 30 % wet; far clip mono, 2.5 kHz low-pass, 80 % wet, 6 s RT, +-2 dB 0.1 Hz level breathing.
- loop: the chant ends and ~3 s of rest + tail fold onto the loop start. Kyrie: soft D drone at -30 dB.

    CHOIR_DIR=<private copy of 'Choir Male *' folders> python3 chant_render_plain.py OUTDIR [clip...]
Writes <clip>_logic_raw.wav (+ <clip>_logic_dry.wav and <clip>_logic_plan.json for chant_check.py).
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).parent))
import chant_synth as cs
from chant_render_logic import ROOTS, VOWEL, takes, load  # sample access (reads CHOIR_DIR)

SR = 44100
_tune = {}
CONS = {"s": (4500, 9000, .09, 1.0), "t": (2500, 7000, .02, 1.3), "k": (1500, 4500, .03, 1.1), "c": (1500, 4500, .03, 1.1),
        "p": (500, 2000, .02, .9), "b": (300, 1500, .02, .6), "d": (1500, 4000, .02, .7), "g": (900, 2500, .025, .8),
        "z": (3500, 8000, .06, .5), "h": (1000, 5000, .06, .4), "v": (2000, 6000, .05, .4), "f": (2500, 8000, .06, .5),
        "j": (2000, 5000, .03, .3), "r": (300, 1200, .05, .5), "m": (150, 600, .07, .6), "n": (150, 700, .06, .5),
        "l": (250, 900, .05, .4)}


def mono(folder, root):
    x, ls, le = load(folder, root)
    return x.mean(axis=1).astype(np.float32), ls, le


def tuning_cents(folder, root):
    """Measured deviation (cents) of the sample's loop region from its nominal root, from its harmonic peaks."""
    key = (str(folder), root)
    if key in _tune:
        return _tune[key]
    m, ls, le = mono(folder, root)
    seg = m[ls + SR // 4: ls + SR // 4 + SR * 2]
    n = 1 << 19
    sp = np.abs(np.fft.rfft(seg * np.hanning(seg.size), n))
    f0 = 440.0 * 2 ** ((ROOTS[root] - 69) / 12)
    ests = []
    for h in range(1, 7):
        c = h * f0
        lo, hi = int(c * 0.97 * n / SR), int(c * 1.03 * n / SR)
        ests.append(np.argmax(sp[lo:hi]) + lo)
        ests[-1] = ests[-1] * SR / n / h
    cents = 1200 * np.log2(np.median(ests) / f0)
    _tune[key] = float(cents)
    return _tune[key]


def src_from(m, ls, le, start0, need, xf=int(0.3 * SR)):
    out = m[start0:le].copy()
    region = m[ls:le]
    xf = min(xf, region.size // 3)
    fi = np.sin(np.linspace(0, np.pi / 2, xf)); fo = np.cos(np.linspace(0, np.pi / 2, xf))
    while out.size < need:
        out[-xf:] = out[-xf:] * fo + region[:xf] * fi
        out = np.concatenate([out, region[xf:]])
    return out[:need]


def voice_note(root_midi_target, vowel, take_i, singer_cents, drift_fn, t0, n, rng):
    """One sustained, pitched segment of n samples starting at absolute time t0 (for the drift curve)."""
    tk = takes(vowel)
    folder = tk[take_i % len(tk)]
    rn = min(ROOTS, key=lambda k: abs(ROOTS[k] - root_midi_target))
    m, ls, le = mono(folder, rn)
    semis = root_midi_target - ROOTS[rn]
    base = semis - tuning_cents(folder, rn) / 100.0 + singer_cents / 100.0
    tt = t0 + np.arange(n) / SR
    ratio = 2.0 ** ((base + drift_fn(tt) / 100.0) / 12.0)
    pos = np.cumsum(ratio)
    start0 = ls + int(rng.uniform(0.0, min(0.6 * SR, (le - ls) / 3)))
    s = src_from(m, ls, le, start0, int(pos[-1]) + 4)
    y = np.interp(pos, np.arange(s.size), s).astype(np.float32)
    # even out the ensemble's own level swells (70 % flatten, ~3 Hz envelope) so notes join at one level
    en = np.sqrt(signal.sosfilt(signal.butter(2, 3, "low", fs=SR, output="sos"), y ** 2) + 1e-8)
    y = y / np.maximum(en, 1e-3) ** 0.7 * 0.1 ** 0.3
    return y.astype(np.float32), abs(semis)


def drift_curve(rng, dur):
    """Slow pitch wander in cents: ~0.15 Hz noise, std 1.3 cents (max slope about 1.3 cents/s)."""
    r = 100
    x = rng.normal(0, 1, int(dur * r) + 400)
    sos = signal.butter(2, 0.15, "low", fs=r, output="sos")
    y = signal.sosfilt(sos, x)
    y = y / y.std() * 1.3
    return lambda t: np.interp(t, np.arange(y.size) / r, y)


# ---- free-rhythm plan -----------------------------------------------------------------
def plan(phrases, rng):
    """phrases: chant_synth note lists (midi, beats, 'onset|vowel|coda'). Returns merged phrases of
    dict(midi, dur, vowel, onset, tied) with free-rhythm durations in seconds."""
    out = []
    for ph in phrases:
        notes, vowel = [], "a"
        for k, (m, b, syl) in enumerate(ph):
            tied = syl.startswith("~")
            onset = ""
            if not tied:
                parts = syl.split("|")
                onset = parts[0]
                if len(parts) > 1 and parts[1]:
                    v = parts[1][-1]
                    vowel = v if v in VOWEL else parts[1][0]
            last = k == len(ph) - 1
            if last:
                d = rng.uniform(1.6, 2.1) + 0.35 * min(b, 3) / 3 + rng.uniform(0, 0.4)
            elif b >= 1.5:
                d = rng.uniform(0.8, 1.3)
            elif b >= 1.0:
                d = rng.uniform(0.45, 0.6)
            else:
                d = rng.uniform(0.35, 0.5)
            notes.append(dict(midi=m, dur=d, vowel=vowel, onset=onset, tied=tied, last=last))
        out.append(notes)
    # merge short phrases (target 6-14 s)
    merged = []
    for ph in out:
        if merged and sum(n["dur"] for n in merged[-1]) < 6.5 and sum(n["dur"] for n in merged[-1] + ph) < 13.5:
            merged[-1][-1]["dur"] = rng.uniform(0.9, 1.3)
            merged[-1][-1]["last"] = False
            merged[-1].extend(ph)
        else:
            merged.append(ph)
    return merged


def consonant(buf, at, chars, rng):
    t = at
    for ch in chars:
        spec = CONS.get(ch)
        if not spec:
            continue
        lo, hi, dur, a = spec
        m = int(dur * SR)
        i = int(t * SR)
        if i < 0 or i + m >= buf.size:
            continue
        x = rng.normal(0, 1, m)
        sos = signal.butter(2, [lo, min(hi, SR / 2 - 100)], "band", fs=SR, output="sos")
        buf[i:i + m] += signal.sosfilt(sos, x) * np.hanning(m) * a
        t += dur * 0.6


def render_dry(phrases, rng, singers=6):
    """Return (L, R dry stereo, consonant mono, plan_json). Time zero is a short lead-in."""
    ph = plan(phrases, rng)
    lead = 0.8
    t = lead
    sched = []          # (start, end, note, phrase index)
    pstart = []
    for pi, notes in enumerate(ph):
        pstart.append(t)
        for n in notes:
            sched.append([t, t + n["dur"], n, pi])
            t += n["dur"]
        t += rng.uniform(0.6, 1.2)
    chant_end = sched[-1][1]
    total = chant_end + 3.0 + 1.0
    N = int((total + 8.0) * SR)
    dryL = np.zeros(N, np.float32); dryR = np.zeros(N, np.float32); cons = np.zeros(N, np.float32)
    half = singers // 2
    for s in range(singers):
        srng = np.random.default_rng(int(rng.integers(1 << 30)))
        cents = srng.uniform(-6, 6)
        drift = drift_curve(srng, total + 10)
        buf = np.zeros(N, np.float32)
        for i, (t0, t1, n, pi) in enumerate(sched):
            first = n["onset"] != "" and (i == 0 or sched[i - 1][3] != pi)
            phr_first = i == 0 or sched[i - 1][3] != pi
            phr_last = i == len(sched) - 1 or sched[i + 1][3] != pi
            on = t0 + srng.uniform(-0.02, 0.02)
            off = t1 + srng.uniform(-0.02, 0.02)
            xin = 0.12 if phr_first else srng.uniform(0.08, 0.15)
            xout = 0.55 if phr_last else srng.uniform(0.08, 0.15)
            a = on - (0 if phr_first else xin / 2)
            b_ = off + (xout if phr_last else xout / 2)
            nn = int((b_ - a) * SR)
            if nn < 64:
                continue
            seg, _ = voice_note(n["midi"], n["vowel"], s, cents, drift, a, nn, srng)
            env = np.ones(nn)
            ni = int(xin * SR)
            env[:ni] = np.sin(np.linspace(0, np.pi / 2, ni)) ** (1.6 if phr_first else 1)
            no = int(xout * SR)
            env[-no:] = np.cos(np.linspace(0, np.pi / 2, no)) ** (2 if phr_last else 1)
            i0 = int(a * SR)
            buf[i0:i0 + nn] += seg * env
            if n["onset"] and not n["tied"]:
                consonant(cons, on - 0.03 + srng.uniform(-0.01, 0.01), n["onset"].replace("ch", "s"), srng)
        # half-choirs: left (-0.13) and right (+0.13, 12 ms Haas)
        pan = -0.13 if s < half else 0.13
        th = (pan + 1) * np.pi / 4
        if s < half:
            dryL += buf * np.cos(th); dryR += buf * np.sin(th)
        else:
            d = int(0.012 * SR)
            sh = np.concatenate([np.zeros(d, np.float32), buf[:-d]])
            dryL += sh * np.cos(th); dryR += sh * np.sin(th)
    # phrase dynamics: swell to 55 % (+2.5 dB), taper (-4 dB) at the phrase end
    g = np.ones(N)
    for pi, notes in enumerate(ph):
        a = pstart[pi]; b = sched[[k for k, s in enumerate(sched) if s[3] == pi][-1]][1]
        i0, i1 = int(a * SR), int((b + 0.6) * SR)
        x = (np.arange(i1 - i0) / SR) / (b - a + 0.6)
        db = np.where(x < 0.55, 2.5 * np.sin(x / 0.55 * np.pi / 2) ** 2, 2.5 - 4.5 * ((x - 0.55) / 0.45) ** 2)
        g[i0:i1] = 10 ** ((db - 1.0) / 20)
    dryL *= g; dryR *= g
    rms = np.sqrt(((dryL ** 2 + dryR ** 2) / 2)[int(lead * SR):int(chant_end * SR)].mean())
    # consonants at -32 dB re the chant, breath bed at -42 dB shaped by the phrase activity
    cr = np.sqrt((cons[cons != 0] ** 2).mean() + 1e-12)
    cons *= rms * 10 ** (-32 / 20) / cr * 2.2
    act = np.abs(dryL) + np.abs(dryR)
    act = signal.sosfilt(signal.butter(2, 3, "low", fs=SR, output="sos"), act)
    act /= act.max() + 1e-9
    bed = signal.sosfilt(signal.butter(2, [200, 2400], "band", fs=SR, output="sos"), rng.normal(0, 1, N)) * act
    bed *= rms * 10 ** (-42 / 20) / (np.sqrt((bed ** 2).mean()) + 1e-12) * 3
    dryL += cons * 0.7 + bed * 0.7; dryR += cons * 0.7 + bed * 0.7
    # warm tilt: gentle 2-pole low-pass at 2.3 kHz, high-pass at 70 Hz
    sos = np.vstack([signal.butter(2, 2300, "low", fs=SR, output="sos"), signal.butter(2, 70, "high", fs=SR, output="sos")])
    dryL = signal.sosfilt(sos, dryL); dryR = signal.sosfilt(sos, dryR)
    timeline = [dict(t0=s[0], t1=s[1], midi=s[2]["midi"], vowel=s[2]["vowel"], tied=s[2]["tied"], phrase=s[3],
                     final=s[2]["last"]) for s in sched]
    meta = dict(notes=timeline, chant_end=chant_end, phrases=[[pstart[i], sched[[k for k, s in enumerate(sched) if s[3] == i][-1]][1]] for i in range(len(ph))])
    return np.stack([dryL, dryR], axis=1), meta, chant_end


def church(send, ir, circ):
    ch = []
    for c in range(ir.shape[1]):
        y = signal.fftconvolve(send, ir[:, c])
        y = np.pad(y, (0, (-y.size) % circ)).reshape(-1, circ).sum(axis=0)
        ch.append(y)
    return np.stack(ch, axis=1)


def fold(dry, circ, ir, wet):
    dry = np.pad(dry, ((0, (-dry.shape[0]) % circ), (0, 0))).reshape(-1, circ, 2).sum(axis=0)
    w = church(dry.mean(axis=1), ir, circ)
    g = np.sqrt((dry ** 2).mean() + 1e-12) / (np.sqrt((w ** 2).mean()) + 1e-12)
    return dry * (1 - wet) + w * g * wet


def drone(L, rng):
    """Soft D drone (D2 region) built from the same sustain sources, 2 s crossfaded loop."""
    n = int((L + 2.2) * SR)
    buf = np.zeros(n, np.float32)
    for k, take in enumerate(takes("u")[:2]):
        drift = drift_curve(rng, L + 3)
        seg, _ = voice_note(38, "u", k, rng.uniform(-5, 5), drift, 0.0, n, rng)
        buf += seg * 0.5
    xf = int(2.0 * SR)
    body = buf[:int(L * SR)].copy()
    body[:xf] = body[:xf] * np.sin(np.linspace(0, np.pi / 2, xf)) + buf[int(L * SR):int(L * SR) + xf] * np.cos(np.linspace(0, np.pi / 2, xf))
    return body


def clip(out, name, phrases, seed, ir, wet, far=False, with_drone=False):
    rng = np.random.default_rng(seed)
    dry, meta, chant_end = render_dry(phrases, rng)
    L = int(np.ceil(chant_end + 3.0))
    circ = int(L * SR)
    wavfile.write(Path(out) / f"{name}_dry.wav", SR, dry[: int((L + 2) * SR)].astype(np.float32))
    (Path(out) / f"{name}_plan.json").write_text(json.dumps(meta))
    if with_drone:
        d = drone(L, rng)
        rmsd = np.sqrt((dry[:int(chant_end * SR)] ** 2).mean())
        d *= rmsd * 10 ** (-30 / 20) / (np.sqrt((d ** 2).mean()) + 1e-12)
        dry = dry.copy()
        dry[:d.size, 0] += d; dry[:d.size, 1] += d
    if far:
        m = dry.mean(axis=1, keepdims=True)
        dry = np.repeat(m, 2, axis=1)
    mix = fold(dry, circ, ir, wet)
    if far:
        m = mix.mean(axis=1)
        m = signal.sosfilt(signal.butter(4, 2500, "low", fs=SR, output="sos"), m)
        m = signal.sosfilt(signal.butter(2, 90, "high", fs=SR, output="sos"), m)
        t = np.arange(m.size) / SR
        m *= 10 ** (2.0 * np.sin(2 * np.pi * 0.1 * t) / 20)
        mix = np.stack([m, m], axis=1)
    wavfile.write(Path(out) / f"{name}_raw.wav", SR, mix.astype(np.float32))
    print(name, "loop", L, "s; chant ends", round(chant_end, 1), "phrases", [round(b - a, 1) for a, b in meta["phrases"]], flush=True)


def main(out, only=None):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    ir = cs.church_ir(rt_low=5.8, rt_mid=5.0, rt_high=2.0, predelay=0.03)
    far_ir = cs.church_ir(rt_low=6.3, rt_mid=6.0, rt_high=2.5, seed=5, predelay=0.09)
    jobs = {
        "a_monks_unison_logic": (cs.SALVE, 20261122, ir, 0.30, {}),
        "b_drone_unison_logic": (cs.KYRIE, 7, ir, 0.30, dict(with_drone=True)),
        "c_muffled_far_logic": (cs.SALVE[::-1], 99, far_ir, 0.80, dict(far=True)),
        "d_christ_erstanden_logic": (cs.CHRIST, 1160, cs.church_ir(rt_low=5.8, rt_mid=5.0, rt_high=2.0, seed=11, predelay=0.03), 0.30, {}),
        "e_te_deum_logic": (cs.TE_DEUM, 386, cs.church_ir(rt_low=5.8, rt_mid=5.0, rt_high=2.0, seed=12, predelay=0.03), 0.30, {}),
    }
    for name, (ph, seed, i, w, kw) in jobs.items():
        if only and not any(name.startswith(o) for o in only):
            continue
        clip(out, name, ph, seed, i, w, **kw)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or None)
