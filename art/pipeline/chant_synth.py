#!/usr/bin/env python3
"""Monastery plainchant audio, synthesised from scratch (no samples, no models, no third-party audio).

Everything here is our own code: a source-filter (formant) male-choir voice, a procedurally generated
stone-church impulse response, and melodies written out as note lists. See docs/CHANT_AUDIO.md for
the licence reasoning. Needs only numpy + scipy; loudness pass and encodes are in chant_make.sh.

    python3 chant_synth.py OUTDIR      # writes <clip>_raw.wav (float, pre-loudness) per clip

Clips (all loopable, church acoustics, male voices, no singing outside monasteries):
  a_monks_unison      Salve Regina, six monks in unison, big stone church
  b_drone_unison      Kyrie, four monks over a three-part D drone
  c_muffled_far       the same kind of chant heard from outside the walls (mono, dark, far)
  d_christ_erstanden  'Christ ist erstanden' (Middle High German), Teutonic-flavoured, unison
  e_te_deum           Te Deum laudamus on a recitation formula, unison, monastery interior
"""
import sys
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.ndimage import uniform_filter1d
from scipy.io import wavfile

SR = 44100
CTRL = 256

# Ecclesiastical-Latin / German vowel formants for a male voice (F1, F2, F3 Hz).
VOWELS = {
    "a": (620, 1050, 2400), "e": (430, 1650, 2450), "i": (290, 1850, 2600),
    "o": (430, 790, 2450), "u": (320, 650, 2450),
}
F_AMP = (1.0, 0.55, 0.22)
F_BW = (90, 110, 160)


def hz(m):
    return 440.0 * 2 ** ((np.asarray(m, dtype=float) - 69) / 12)


def N(m, b, syl):
    return (m, b, syl)


# --- melodies. Syllable text is "onset|vowel|coda"; "~" or "~|coda" continues the previous vowel
# (several notes on one syllable, a neume). Pitches are MIDI; chant is sung a little under its written
# register by men.
# Salve Regina after the simple tone (mode V flavour, final F): own simplified transcription of the
# public-domain melody; verify against a Solesmes/GregoBase source before crediting it as "the" chant.
SALVE = [
    [N(53, 1, "s|a"), N(55, 1, "l|e"), N(57, 1.5, "r|e"), N(57, .5, "~"), N(55, 1, "g|i"), N(57, 2.5, "n|a")],
    [N(57, 1, "m|a"), N(60, 1, "t|e|r"), N(57, 1, "m|i"), N(55, .5, "z|e"), N(57, .5, "~"), N(55, 1, "r|i"),
     N(53, 1, "k|o|r"), N(55, 1, "d|i"), N(53, 3, "|a")],
    [N(53, 1, "v|i"), N(55, 1, "t|a"), N(57, 1, "d|u|l"), N(60, 1.5, "ch|e"), N(57, .5, "d|i"), N(55, 1, "|i"),
     N(57, 1, "n|o|s"), N(53, 3, "tr|a")],
]
# Kyrie / Christe / Kyrie in a mode-I (re) colour: our own modal arrangement, not one catalogued Kyrie.
KYRIE = [
    [N(50, 1.5, "k|i"), N(52, .5, "r|i"), N(53, 1, "|e"), N(52, 1, "|e"), N(50, 2.5, "l|e")],
    [N(53, 1, "|e"), N(55, 1, "l|e"), N(57, 1.5, "|i"), N(55, .5, "s|o"), N(53, 1, "~"), N(52, 1, "~"), N(50, 3, "|o|n")],
    [N(57, 1.5, "k|ri"), N(58, .5, "st|e"), N(57, 1, "|e"), N(55, 1, "|e"), N(53, 2.5, "l|e")],
    [N(55, 1, "|e"), N(57, 1, "l|e"), N(55, 1.5, "|i"), N(53, .5, "s|o"), N(52, 1, "~"), N(50, 3, "|o|n")],
    [N(50, 1.5, "k|i"), N(52, .5, "r|i"), N(53, 1, "|e"), N(55, 1, "|e"), N(57, 2.5, "l|e")],
    [N(55, 1, "|e"), N(53, 1, "l|e"), N(52, 1.5, "|i"), N(53, .5, "s|o"), N(52, 1, "~"), N(50, 4, "|o|n")],
]
# 'Christ ist erstanden': first stanza, D dorian, pitches/rhythm from the public-domain melody as
# printed in the Evangelisches Gesangbuch 99 version (Wikibooks 'Liederbuch/ Christ ist erstanden',
# LilyPond: a2 g4 a c d a2 | a g a f e f d | d g g d c f g a2 | a g a f e f d | e2 c4 d2 d1), sung an
# octave down. Text in a Middle High German spelling after the 14th c. sources (Crist ist erstanden...).
CHRIST = [
    [N(57, 2, "kr|i|st"), N(55, 1, "|i|st"), N(57, 1, "|e|r"), N(60, 1, "st|a"), N(62, 1, "~|n"), N(57, 2, "d|e|n")],
    [N(57, 1, "v|o|n"), N(55, 1, "d|e|r"), N(57, 1, "m|a|r"), N(53, 1, "t|e|r"), N(52, 1, "|a|l"),
     N(53, 1, "~"), N(50, 1.5, "l|e")],
    [N(50, 1, "d|e|s"), N(55, 1, "s|u|l"), N(55, 1, "v|i|r"), N(50, 1, "|a|l"), N(48, 1, "l|e"),
     N(53, 1, "vr|o"), N(55, 1, "~"), N(57, 2, "s|i|n")],
    [N(57, 1, "kr|i|st"), N(55, 1, "v|i|l"), N(57, 1, "|u|n"), N(53, 1, "s|e|r"), N(52, 1, "tr|o"),
     N(53, 1, "~|s t"), N(50, 1.5, "s|i|n")],
    [N(52, 2, "k|i"), N(48, 1, "r|i"), N(50, 2, "|e"), N(50, 4, "l|e|s")],
]


def recite(sylls, tenor=57, intone=None, mediant_at=None, cadence=(55, 53)):
    """Plainchant recitation: sylls on the tenor, optional intonation notes, final syllables on the cadence."""
    notes = []
    k = len(sylls)
    for i, s in enumerate(sylls):
        if intone and i < len(intone):
            m, b = intone[i], 1.0
        elif i >= k - len(cadence):
            m, b = cadence[i - (k - len(cadence))], 1.0
        else:
            m, b = tenor, 0.75
        if i == k - 1:
            b = 3.0
        notes.append(N(m, b, s))
    return notes


# Te Deum laudamus (4th-c. Latin text, public domain) on a simple recitation formula: intonation rising
# to the tenor, a mediant dip, a final cadence. NOT the Solemn Te Deum notation (see the doc).
TE_DEUM = [
    recite(["t|e", "d|e", "|u|m", "l|a", "d|a", "m|u|s"], intone=(50, 53, 57), cadence=(55,)),
    recite(["t|e", "d|o", "m|i", "n|u|m", "k|o|n", "f|i", "t|e", "m|u|r"], cadence=(55, 53)),
    recite(["t|e", "|e", "t|e|r", "n|u|m", "p|a", "tr|e|m"], intone=(50, 53, 57), cadence=(55,)),
    recite(["|o|m", "n|i|s", "t|e", "rr|a", "v|e", "n|e", "r|a", "t|u|r"], cadence=(55, 53)),
    recite(["t|i", "b|i", "|o|m", "n|e|s", "|a|n", "j|e", "l|i"], intone=(50, 53, 57), cadence=(55,)),
    recite(["t|i", "b|i", "ch|e", "l|i", "|e|t", "|u", "n|i", "v|e|r", "s|e", "p|o", "t|e", "st|a", "t|e|s"],
           cadence=(55, 53)),
]


class Voice:
    """One singer: builds control curves (f0, vowel formants, amplitude), then renders them."""

    def __init__(self, rng, cents=0.0, delay=0.0, vib_rate=5.2, vib_depth=0.18, breath=0.05,
                 octave=0, gain=1.0, formant_scale=1.0):
        self.rng, self.cents, self.delay = rng, cents, delay
        self.vib_rate, self.vib_depth, self.breath = vib_rate, vib_depth, breath
        self.octave, self.gain, self.fs = octave, gain, formant_scale
        self.vib_phase = rng.uniform(0, 2 * np.pi)
        self.end_time = 0.0

    def sing(self, phrases, bpm, total_s, start=0.0, rest_beats=1.2):
        n = int(total_s * SR)
        beat = 60.0 / bpm
        t_cursor = start + self.delay
        notes = []
        vowel_now = "a"
        for ph in phrases:
            for (m, b, syl) in ph:
                dur = b * beat * (1 + self.rng.normal(0, 0.012))
                if syl.startswith("~"):
                    onset, coda = "", (syl.split("|")[1].replace(" ", "") if "|" in syl else "")
                else:
                    parts = syl.split("|")
                    onset = parts[0]
                    if len(parts) > 1 and parts[1]:
                        vowel_now = parts[1]
                    coda = parts[2] if len(parts) > 2 else ""
                notes.append((t_cursor, t_cursor + dur, m, vowel_now[-1] if vowel_now[-1] in VOWELS else vowel_now[0],
                              onset, coda, syl.startswith("~")))
                t_cursor += dur
            t_cursor += rest_beats * beat
        self.end_time = t_cursor
        return self._render(notes, n)

    def _render(self, notes, n):
        rng = self.rng
        f0m = np.zeros(n); amp = np.zeros(n); form = np.zeros((3, n))
        have = np.zeros(n, bool); click = np.zeros(n)
        for k, (t0, t1, m, v, onset, coda, tied) in enumerate(notes):
            i0, i1 = int(t0 * SR), min(n, int(t1 * SR))
            if i0 >= n or i1 <= i0:
                continue
            m = m + 12 * self.octave + self.cents / 100.0 + rng.normal(0, 0.03)
            f0m[i0:i1] = m
            have[i0:i1] = True
            form[:, i0:i1] = np.array(VOWELS[v], float)[:, None] * self.fs
            a = np.ones(i1 - i0) * rng.uniform(0.9, 1.0)
            L = a.size
            if not tied:
                att = min(int((0.11 if onset else 0.06) * SR), L)
                a[:att] *= np.linspace(0.0, 1, att) ** 1.5
            if coda:
                c = min(int(.10 * SR), L)
                a[-c:] *= np.linspace(1, 0.35, c)
            nxt_tied = k + 1 < len(notes) and notes[k + 1][6]
            r = min(int(.09 * SR), L)
            a[-r:] *= np.linspace(1, 0.9 if nxt_tied else 0.0, r)
            a *= 0.9 + 0.1 * np.sin(np.linspace(0, np.pi, L))
            amp[i0:i1] = a
            for c, where in ((onset, i0), (coda, max(i0, i1 - int(.05 * SR)))):
                for ch in c:
                    self._consonant(click, ch, where, n)
        idx = np.where(have)[0]
        if idx.size == 0:
            return np.zeros(n)
        grid = np.arange(n)
        f0m = np.interp(grid, idx, f0m[idx])
        for j in range(3):
            form[j] = np.interp(grid, idx, form[j, idx])
        w = int(0.055 * SR) | 1
        ker = np.hanning(w); ker /= ker.sum()
        f0m = signal.fftconvolve(np.pad(f0m, (w, w), mode="edge"), ker, mode="same")[w:-w]
        for j in range(3):
            form[j] = signal.fftconvolve(np.pad(form[j], (w, w), mode="edge"), ker, mode="same")[w:-w]
        w2 = int(0.02 * SR) | 1
        k2 = np.hanning(w2); k2 /= k2.sum()
        amp = signal.fftconvolve(amp, k2, mode="same")
        t = grid / SR
        vib = self.vib_depth * np.sin(2 * np.pi * self.vib_rate * t + self.vib_phase)
        drift = uniform_filter1d(rng.normal(0, 1, n), SR // 2, mode="nearest") * 0.35
        f0 = hz(f0m + vib * 0.9 + drift * 0.15)
        voiced = self._additive(f0, form, amp)
        nz = rng.normal(0, 1, n)
        sos = signal.butter(2, [400, 3200], "band", fs=SR, output="sos")
        nz = signal.sosfilt(sos, nz) * amp * self.breath
        return (voiced + nz + click) * self.gain

    def _consonant(self, click, ch, at, n):
        spec = {"s": (4500, 9000, .09, .35), "t": (2500, 7000, .02, .6), "k": (1500, 4500, .03, .5),
                "p": (500, 2000, .02, .4), "b": (300, 1500, .02, .25), "d": (1500, 4000, .02, .3),
                "g": (900, 2500, .025, .3), "z": (3500, 8000, .06, .2), "c": (1500, 4500, .03, .4),
                "h": (1000, 5000, .06, .15), "v": (2000, 6000, .05, .15), "j": (2000, 5000, .03, .1),
                "f": (2500, 8000, .06, .2)}.get(ch)
        if not spec:
            return
        lo, hi, dur, a = spec
        m = int(dur * SR)
        if at < 0 or at + m >= n:
            return
        x = self.rng.normal(0, 1, m)
        sos = signal.butter(2, [lo, min(hi, SR / 2 - 100)], "band", fs=SR, output="sos")
        click[at:at + m] += signal.sosfilt(sos, x) * np.hanning(m) * a * 0.4

    def _additive(self, f0, form, amp):
        n = f0.size
        phase = np.cumsum(f0 / SR)
        out = np.zeros(n)
        hmax = min(int(6500 / max(f0.min(), 60)), 90)
        ks = np.arange(1, hmax + 1)
        nb = n // CTRL + 1
        pos = np.minimum(np.arange(nb) * CTRL, n - 1)
        fr = f0[pos][:, None] * ks[None, :]
        env = np.zeros_like(fr)
        for j in range(3):
            env += F_AMP[j] / np.sqrt(1 + ((fr - form[j][pos][:, None]) / (F_BW[j] / 2)) ** 2)
        env *= (1.0 / ks[None, :]) ** 0.9
        env *= 1 + 1.2 * np.exp(-((fr - 2900) / 450) ** 2)
        env[fr > SR / 2 - 500] = 0
        env *= amp[pos][:, None]
        for b in range(nb - 1):
            i0, i1 = b * CTRL, min(n, (b + 1) * CTRL)
            if i1 <= i0:
                break
            ramp = np.linspace(0, 1, i1 - i0, endpoint=False)[:, None]
            a = env[b][None, :] * (1 - ramp) + env[b + 1][None, :] * ramp
            out[i0:i1] = np.sum(a * np.sin(phase[i0:i1, None] * ks[None, :] * 2 * np.pi), axis=1)
        return out * 0.045


def church_ir(rt_low=6.2, rt_mid=4.6, rt_high=2.2, length=7.5, seed=1, predelay=0.03):
    """Procedural stone-church impulse response: early reflections + a diffuse tail whose decay speeds up with frequency."""
    rng = np.random.default_rng(seed)
    n = int(length * SR)
    t = np.arange(n) / SR
    chans = []
    for c in range(2):
        noise = rng.normal(0, 1, n)
        tail = 0
        for (lo, hi, rt, g) in ((20, 450, rt_low, 1.0), (450, 3000, rt_mid, 1.0), (3000, 12000, rt_high, 0.6)):
            sos = signal.butter(3, [lo, hi], "band", fs=SR, output="sos")
            tail = tail + signal.sosfilt(sos, noise) * np.exp(-6.91 * t / rt) * g
        tail = tail * np.clip(t / 0.04, 0, 1)
        ir = np.zeros(n)
        pd = int(predelay * SR)
        ir[pd:] = tail[:n - pd]
        for d in (0.011, 0.019, 0.029, 0.041, 0.057, 0.083):
            ir[pd + int(d * SR * (1 + 0.2 * c))] += rng.uniform(0.5, 1.0) * 6.0
        chans.append(ir)
    ir = np.stack(chans, axis=1)
    return ir / np.sqrt((ir ** 2).sum())


def reverb(x, ir, wet, circular_len=None):
    """Mono dry -> stereo. With circular_len the tail folds back onto the start, so the loop is seamless."""
    outs = []
    for c in range(ir.shape[1]):
        y = signal.fftconvolve(x, ir[:, c])
        if circular_len:
            y = np.pad(y, (0, (-y.size) % circular_len)).reshape(-1, circular_len).sum(axis=0)
        outs.append(y)
    w = np.stack(outs, axis=1)
    dry = np.zeros_like(w)
    dry[:x.size] = x[:, None]
    g = np.sqrt((x ** 2).mean() + 1e-12) / (np.sqrt((w ** 2).mean()) + 1e-12)
    return dry * (1 - wet) + w * g * wet


def crossfade_loop(x, L, X):
    body = x[:L].copy()
    fin = np.sin(np.linspace(0, np.pi / 2, X)); fout = np.cos(np.linspace(0, np.pi / 2, X))
    body[:X] = body[:X] * fin + x[L:L + X] * fout
    return body


def to_wav(path, x):
    wavfile.write(path, SR, np.asarray(x, dtype=np.float32))


def choir(rng, n, spread=14, **kw):
    return [Voice(rng, cents=rng.uniform(-spread, spread), delay=rng.uniform(0, 0.045),
                  vib_rate=rng.uniform(4.6, 5.6), vib_depth=rng.uniform(0.10, 0.22),
                  formant_scale=rng.uniform(0.94, 1.06), **kw) for _ in range(n)]


def mix(voices, phrases, bpm, total_s, **kw):
    sig = np.zeros(int(total_s * SR))
    for v in voices:
        sig += v.sing(phrases, bpm, total_s, **kw)[:sig.size]
    return sig


def loop_unison(seed, phrases, bpm, L, voices=6, start=0.8, rest=1.3, wet=0.62, spread=12, ir=None):
    vs = choir(np.random.default_rng(seed), voices, spread)
    dry = mix(vs, phrases, bpm, L, start=start, rest_beats=rest)
    print("  chant ends at", round(max(v.end_time for v in vs), 1), "of", L, "s")
    return reverb(dry, ir, wet=wet, circular_len=int(L * SR))


def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    ir = church_ir()

    print("a"); L = 44.0
    to_wav(out / "a_monks_unison_raw.wav", loop_unison(20261122, SALVE, 52, L, ir=ir))

    print("b"); L = 48.0
    rng = np.random.default_rng(7)
    sig = np.zeros(int((L + 2.2) * SR))
    for v in choir(rng, 4, 10):
        sig += v.sing(KYRIE, 46, L + 2.2, start=1.2, rest_beats=1.4)[:sig.size] * 0.9
    for (midi, g, vowel) in ((38, 1.1, "o"), (45, 0.7, "u"), (50, 0.55, "o")):
        for _ in range(3):
            v = Voice(rng, cents=rng.uniform(-9, 9), vib_rate=rng.uniform(1.8, 3.0), vib_depth=0.07, breath=0.03, gain=g * 0.75)
            sig += v.sing([[(midi, 200.0, "|" + vowel)]], 40, L + 2.2)[:sig.size]
    sig = crossfade_loop(sig, int(L * SR), int(2.0 * SR))
    to_wav(out / "b_drone_unison_raw.wav", reverb(sig, ir, wet=0.58, circular_len=int(L * SR)))

    print("c"); L = 40.0
    far_ir = church_ir(rt_low=7.5, rt_mid=5.5, rt_high=1.5, seed=5, predelay=0.09)
    dry = mix(choir(np.random.default_rng(99), 6, 15), SALVE[::-1], 48, L, start=1.5, rest_beats=1.6)
    far = reverb(dry, far_ir, wet=0.9, circular_len=int(L * SR)).mean(axis=1)
    far = signal.sosfilt(signal.butter(4, 1100, "low", fs=SR, output="sos"), far)
    far = signal.sosfilt(signal.butter(2, 120, "high", fs=SR, output="sos"), far)
    far *= 0.82 + 0.18 * np.sin(2 * np.pi * 3 * np.arange(far.size) / far.size)
    to_wav(out / "c_muffled_far_raw.wav", np.stack([far, far], axis=1))

    print("d"); L = 52.0
    to_wav(out / "d_christ_erstanden_raw.wav",
           loop_unison(1160, CHRIST, 62, L, voices=7, start=1.0, rest=1.0, wet=0.6, spread=11, ir=church_ir(seed=11)))

    print("e"); L = 64.0
    to_wav(out / "e_te_deum_raw.wav",
           loop_unison(386, TE_DEUM, 66, L, voices=6, start=1.0, rest=1.6, wet=0.64, spread=12, ir=church_ir(seed=12)))


if __name__ == "__main__":
    main(sys.argv[1])
