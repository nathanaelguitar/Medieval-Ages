#!/usr/bin/env python3
"""Render the monastery chants OFFLINE from the male-choir multisamples that ship with Logic Pro
(/Library/Application Support/Logic/Alchemy Samples/Vocals/Choir/Choir Male *).

Licence (Logic Pro Software License Agreement 2.C, see docs/CHANT_AUDIO.md): Sample Content may be used royalty-free
to create our own original soundtracks; we may distribute those soundtracks but NOT the samples. So this script reads
the samples in place from the Logic install and writes only finished performances; no sample, converted instrument or
SFZ is ever copied into the repo or published.

Method: for each note pick the take (ff/pp take per singer layer) of the vowel the syllable needs, the nearest root
(the files are named by root note, Logic octave naming: F1 = MIDI 41), resample to the target pitch, hold the sustain
by crossfade-looping the file's own loop points, raised-cosine attack/release (overlapping releases give legato),
3 unison layers + one an octave lower, humanised timing/pitch/level, then the procedural church reverb from
chant_synth.py folded onto the loop start so the loop is seamless.

    python3 chant_render_logic.py OUTDIR      # needs numpy scipy; writes <clip>_logic_raw.wav
"""
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy import signal

sys.path.insert(0, str(Path(__file__).parent))
import chant_synth as cs

SR = 44100
import os
BASE = Path(os.environ.get("CHOIR_DIR", "/Library/Application Support/Logic/Alchemy Samples/Vocals/Choir"))
VOWEL = {"a": "Ah", "e": "Eh", "i": "Ee", "o": "Oh", "u": "Oo"}
ROOTS = {"F1": 41, "G#1": 44, "B1": 47, "D2": 50, "F2": 53, "G#2": 56, "B2": 59, "D3": 62, "F3": 65}
_cache, _raw = {}, {}


def takes(vowel):
    """Folders of male takes for a vowel, e.g. 'Choir Male Ah ff1' ..."""
    return sorted(p for p in BASE.glob(f"Choir Male {VOWEL[vowel]} *") if p.is_dir())


def load(folder, root_name):
    key = (str(folder), root_name)
    if key not in _raw:
        f = next(folder.glob(f"* {root_name}.wav"))
        sr, x = wavfile.read(f)
        assert sr == SR and x.dtype == np.int16
        x = (x.astype(np.float32) / 32768.0)
        if x.ndim == 1:
            x = np.stack([x, x], axis=1)
        d = f.read_bytes()
        i, ls, le = 12, 0, len(x)
        while i < len(d) - 8:
            c, n = d[i:i + 4], struct.unpack("<I", d[i + 4:i + 8])[0]
            if c == b"smpl" and struct.unpack("<I", d[i + 36:i + 40])[0] > 0:
                ls, le = struct.unpack("<2I", d[i + 52:i + 60])
            i += 8 + n + (n & 1)
        _raw[key] = (x, ls, min(le, len(x)))
    return _raw[key]


def shifted(folder, root_name, semis):
    """Sample resampled so it sounds `semis` semitones higher; loop points scale with it."""
    key = (str(folder), root_name, round(semis * 20) / 20)   # 5-cent steps keep the cache small
    semis = key[2]
    if len(_cache) > 60:
        _cache.pop(next(iter(_cache)))
    if key not in _cache:
        x, ls, le = load(folder, root_name)
        r = 2 ** (semis / 12)
        y = signal.resample(x, int(round(x.shape[0] / r)), axis=0).astype(np.float32)   # FFT resample: exact ratio
        s = y.shape[0] / x.shape[0]
        _cache[key] = (y, int(ls * s), int(le * s))
    return _cache[key]


def sustain(y, ls, le, need, xf=int(0.35 * SR)):
    """Return `need` samples: the file up to its loop end, then the loop region crossfaded around."""
    if need <= le:
        return y[:need].copy()
    out = y[:le].copy()
    region = y[ls:le]
    xf = min(xf, region.shape[0] // 3)
    fi = np.sin(np.linspace(0, np.pi / 2, xf))[:, None]
    fo = np.cos(np.linspace(0, np.pi / 2, xf))[:, None]
    while out.shape[0] < need:
        out[-xf:] = out[-xf:] * fo + region[:xf] * fi
        out = np.concatenate([out, region[xf:]])
    return out[:need]


def nearest_root(m):
    n = min(ROOTS, key=lambda k: abs(ROOTS[k] - m))
    return n, m - ROOTS[n]


def note(buf, t0, dur, midi, vowel, take, cents, gain, attack=0.22, release=0.7, tied=False):
    rn, semis = nearest_root(midi)
    y, ls, le = shifted(take, rn, semis + cents / 100.0)
    i0 = int(t0 * SR)
    n = int((dur + release) * SR)
    seg = sustain(y, ls, le, n)
    a = int((0.1 if tied else attack) * SR)
    env = np.ones(seg.shape[0])
    env[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 1.3
    r = int(release * SR)
    env[-r:] = np.cos(np.linspace(0, np.pi / 2, r)) ** 1.3
    seg = seg * env[:, None] * gain
    j = min(buf.shape[0], i0 + seg.shape[0])
    if i0 < buf.shape[0]:
        buf[i0:j] += seg[:j - i0]


def sing(buf, phrases, bpm, start, rest, layer, shift_oct, rng, gain=1.0):
    t = start + rng.uniform(0.0, 0.05)
    cents = rng.uniform(-9, 9)
    vowel = "a"
    for ph in phrases:
        for (m, b, syl) in ph:
            tied = syl.startswith("~")
            if not tied:
                parts = syl.split("|")
                if len(parts) > 1 and parts[1]:
                    v = parts[1][-1]
                    vowel = v if v in VOWEL else parts[1][0]
            dur = b * 60.0 / bpm * (1 + rng.normal(0, 0.01))
            tk = takes(vowel)
            take = tk[layer % len(tk)]
            on = t + rng.normal(0, 0.012 * 60.0 / bpm)
            note(buf, max(on, 0), dur, m + 12 * shift_oct, vowel, take, cents,
                 gain * rng.uniform(0.85, 1.0), tied=tied)
            t += dur
        t += rest * 60.0 / bpm
    return t


def drone(buf, total, rng):
    for midi, g in ((38, 1.0), (45, 0.6), (50, 0.5)):
        for k, take in enumerate(takes("u")[:2]):
            note(buf, 0.0, total, midi, "u", take, rng.uniform(-8, 8), g * 0.7, attack=2.5, release=2.0)


def church(mono_send, ir, circ):
    ch = []
    for c in range(ir.shape[1]):
        y = signal.fftconvolve(mono_send, ir[:, c])
        y = np.pad(y, (0, (-y.size) % circ)).reshape(-1, circ).sum(axis=0)
        ch.append(y)
    return np.stack(ch, axis=1)


def finish(dry, circ, ir, wet):
    """dry: (n, 2) possibly longer than circ (tail past the loop end folds back onto the start)."""
    dry = np.pad(dry, ((0, (-dry.shape[0]) % circ), (0, 0))).reshape(-1, circ, 2).sum(axis=0)
    w = church(dry.mean(axis=1), ir, circ)
    g = np.sqrt((dry ** 2).mean() + 1e-12) / (np.sqrt((w ** 2).mean()) + 1e-12)
    return dry * (1 - wet) + w * g * wet


def clip(out, name, phrases, bpm, start, rest, layers, seed, ir, wet, with_drone=False, far=False):
    rng = np.random.default_rng(seed)
    # length: melody end + room for the stone-church tail, rounded up to whole seconds
    t = start
    for ph in phrases:
        t += sum(b for _, b, _ in ph) * 60.0 / bpm + rest * 60.0 / bpm
    L = int(np.ceil(t + (5.0 if with_drone else 6.5)))
    n = int((L + 10) * SR)
    buf = np.zeros((n, 2), np.float32)
    for k in range(layers):
        sing(buf, phrases, bpm, start, rest, k, 0, rng, gain=1.0)
    sing(buf, phrases, bpm, start, rest, layers, -1, rng, gain=0.8)   # octave below
    if with_drone:
        drone(buf, L, rng)
        buf[:int((L + 2.2) * SR)] = buf[:int((L + 2.2) * SR)]
        xf = int(2.0 * SR)
        body = buf[:int(L * SR)].copy()
        fin = np.sin(np.linspace(0, np.pi / 2, xf))[:, None]; fout = np.cos(np.linspace(0, np.pi / 2, xf))[:, None]
        body[:xf] = body[:xf] * fin + buf[int(L * SR):int(L * SR) + xf] * fout
        buf = body
    circ = int(L * SR)
    mix = finish(buf, circ, ir, wet)
    if far:   # heard from outside the walls: mono, dark, slow level breathing
        m = mix.mean(axis=1)
        m = signal.sosfilt(signal.butter(4, 1100, "low", fs=SR, output="sos"), m)
        m = signal.sosfilt(signal.butter(2, 120, "high", fs=SR, output="sos"), m)
        m *= 0.82 + 0.18 * np.sin(2 * np.pi * 3 * np.arange(m.size) / m.size)
        mix = np.stack([m, m], axis=1)
    wavfile.write(Path(out) / f"{name}_raw.wav", SR, mix.astype(np.float32))
    print(name, "loop", L, "s")


def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    ir = cs.church_ir()
    clip(out, "a_monks_unison_logic", cs.SALVE, 52, 0.8, 1.3, 3, 20261122, ir, 0.45)
    clip(out, "b_drone_unison_logic", cs.KYRIE, 46, 1.2, 1.4, 2, 7, ir, 0.42, with_drone=True)
    far_ir = cs.church_ir(rt_low=7.5, rt_mid=5.5, rt_high=1.5, seed=5, predelay=0.09)
    clip(out, "c_muffled_far_logic", cs.SALVE[::-1], 48, 1.5, 1.6, 3, 99, far_ir, 0.9, far=True)
    clip(out, "d_christ_erstanden_logic", cs.CHRIST, 62, 1.0, 1.0, 3, 1160, cs.church_ir(seed=11), 0.45)
    clip(out, "e_te_deum_logic", cs.TE_DEUM, 66, 1.0, 1.6, 3, 386, cs.church_ir(seed=12), 0.45)


if __name__ == "__main__":
    main(sys.argv[1])
