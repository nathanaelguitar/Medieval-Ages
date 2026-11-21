#!/usr/bin/env python3
"""SFX batch 3 (owner request 2026-11-20): villager-created 'ssh-ha' and queue tap. Builds picker clips + manifest.

Rule (docs/SOUND_DESIGN.md): nothing is banked until the owner picks. This only builds picker options.
Inputs:
  RAW   = dir with raw Chatterbox takes from sfx_batch3_gen.py (RAW/vill_m/*.wav, RAW/vill_f/*.wav, RAW/takes.json)
  CC0   = new empty dir with the unpacked OpenGameArt 'Male Grunt/Yelling sounds' zip (CC0, megaboots/Kistol,
          https://opengameart.org/content/male-gruntyelling-sounds); never executed, only read as audio
  ART   = art/source/sfx_batch3 (gets clips/*.wav, manifest.json, analysis.json)
Usage: python sfx_batch3_build.py analyze RAW CC0      -> prints ranked candidates
       python sfx_batch3_build.py build RAW CC0 ART --pick m1=vill_m/NAME,m2=...,f1=...,f2=... --cc0 3grunt3.wav
Processing: 24 kHz mono, 60 Hz high-pass, 4-pole 8 kHz low-pass, trim at -38 dB, 7 ms fade in, 9 ms fade out,
peak -3 dBFS (taps -6 dBFS, they must stay quiet), 16-bit WAV.
"""
import json, os, re, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly

SR = 24000
HERE = os.path.dirname(os.path.abspath(__file__))
B1 = os.path.join(HERE, '../source/sfx_batch1')


def load(p):
    w, sr = sf.read(p, dtype='float32')
    if w.ndim > 1:
        w = w.mean(1)
    if sr != SR:
        from math import gcd
        g = gcd(sr, SR); w = resample_poly(w, SR // g, sr // g).astype(np.float32)
    return w


def trim(w, db=-38, pad=0.012):
    env = np.abs(w); thr = env.max() * 10 ** (db / 20)
    idx = np.nonzero(env > thr)[0]
    if not len(idx):
        return w
    a, b = max(0, idx[0] - int(pad * SR)), min(len(w), idx[-1] + int(pad * SR))
    return w[a:b]


def shape(w, peak_db=-3.0, fin=0.007, fout=0.009, maxdur=None, tail=None):
    w = sosfilt(butter(2, 60, 'hp', fs=SR, output='sos'), w)
    w = sosfilt(butter(4, 8000, 'lp', fs=SR, output='sos'), w)
    w = trim(w)
    if maxdur and len(w) > maxdur * SR:
        w = w[:int(maxdur * SR)]
    n_in, n_out = int(fin * SR), int((tail or fout) * SR)
    w = w.copy(); w[:n_in] *= np.linspace(0, 1, n_in); w[-n_out:] *= np.linspace(1, 0, n_out)
    return (w / (np.abs(w).max() + 1e-9) * 10 ** (peak_db / 20)).astype(np.float32)


def feats(w):
    """dur (s), early/late spectral centroid (Hz), rms dB, high-band (>6k) share before the 8k low-pass."""
    v = shape(w)
    d = len(v) / SR
    third = len(v) // 3
    def cen(x):
        s = np.abs(np.fft.rfft(x * np.hanning(len(x)))); f = np.fft.rfftfreq(len(x), 1 / SR)
        return float((s * f).sum() / (s.sum() + 1e-9))
    s = np.abs(np.fft.rfft(v)); f = np.fft.rfftfreq(len(v), 1 / SR)
    return dict(dur=round(d, 3), cen_early=round(cen(v[:third]) if third > 64 else 0), cen_late=round(cen(v[-third:]) if third > 64 else 0),
                rms=round(float(20 * np.log10(np.sqrt(np.mean(v ** 2)) + 1e-9)), 1),
                hi6=round(float((s[f > 6000] ** 2).sum() / ((s ** 2).sum() + 1e-9)), 4))


def asr_ok(tx):
    t = re.sub(r'[^a-z ]', '', tx.lower()).split()
    return 0 < len(t) <= 3 and all(len(x) <= 6 for x in t)


def rank(raw):
    takes = json.load(open(raw + '/takes.json')); out = []
    for t in takes:
        w = load(f"{raw}/{t['voice']}/{t['name']}.wav"); f = feats(w); f.update(voice=t['voice'], name=t['name'], text=t['text'], asr=t['asr'])
        ok = 0.30 <= f['dur'] <= 0.60 and asr_ok(t['asr']) and f['hi6'] < 0.08
        f['score'] = (1.0 if ok else 0.0) + (f['cen_early'] - f['cen_late']) / 4000 * (1 if t['text'].lower().startswith(('sh', 'ssh')) else 0.3) - abs(f['dur'] - 0.45)
        f['ok'] = ok; out.append(f)
    return sorted(out, key=lambda x: -x['score'])


def tap_options():
    m = {o['id']: o for c in json.load(open(B1 + '/manifest.json')) for o in c['options']}
    spec = [('tap_wood', 'Wood tap', 'select_wood', 'Soft wood tap'),
            ('tap_wood2', 'Wood tap, lower', 'resume_wood', 'Lower, rounder wood tap'),
            ('tap_leather', 'Leather pat', 'select_leather', 'Pat on a leather pouch'),
            ('tap_soft', 'Soft thud', 'select_soft', 'Padded thud, the softest'),
            ('tap_latch', 'Latch click', 'ok_latch', 'Small wooden latch click')]
    return spec, m


def main():
    mode, raw, cc0 = sys.argv[1], sys.argv[2], sys.argv[3]
    if mode == 'analyze':
        for f in rank(raw)[:40]:
            print(f"{f['score']:+.2f} {'OK ' if f['ok'] else '-- '}{f['voice']}/{f['name']:14s} {f['dur']:.2f}s cen {f['cen_early']:>5}->{f['cen_late']:<5} rms{f['rms']:6.1f} hi6 {f['hi6']:.3f} {f['text']!r} -> {f['asr']!r}")
        d = cc0 + '/yelling sounds'
        for fn in sorted(os.listdir(d)):
            if fn.startswith('3grunt') or fn.startswith('yell'):
                f = feats(load(f'{d}/{fn}')); print('CC0', fn, f)
        return
    art = sys.argv[4]; os.makedirs(art + '/clips', exist_ok=True)
    args = dict(a.split('=', 1) for a in sys.argv[5:] if '=' in a and not a.startswith('--'))
    picks = dict(x.split('=') for x in sys.argv[sys.argv.index('--pick') + 1].split(','))
    cc0file = sys.argv[sys.argv.index('--cc0') + 1]
    takes = {(t['voice'], t['name']): t for t in json.load(open(raw + '/takes.json'))}
    labels = {'m1': ('male', 'Male villager A'), 'm2': ('male', 'Male villager B'), 'f1': ('female', 'Female villager A'), 'f2': ('female', 'Female villager B')}
    opts = []
    for k, ref in picks.items():
        v, n = ref.split('/'); t = takes[(v, n)]
        w = shape(load(f'{raw}/{v}/{n}.wav'), maxdur=0.6, fout=0.03)
        oid = f"spawn_{k}"; sf.write(f'{art}/clips/{oid}.wav', w, SR, subtype='PCM_16')
        gender, lab = labels[k]
        opts.append(dict(id=oid, label=f"{lab} “{t['text']}”", gender=gender, dur=round(len(w) / SR, 2), desc=f"{gender}, breathy, local Chatterbox ({'vill_m' if v == 'vill_m' else 'vill_f'} voice), take {n}",
                         sources=[dict(file=f"Chatterbox {v} seed take {n} (exag {t['exaggeration']}, cfg {t['cfg_weight']}, seed {t['seed']})", licence='generated locally with Chatterbox (MIT) on a Kokoro (Apache-2.0) seed voice; no real person cloned', kind='generated')]))
    w = shape(load(f'{cc0}/yelling sounds/{cc0file}'), maxdur=0.6, fout=0.03)
    sf.write(f'{art}/clips/spawn_cc0.wav', w, SR, subtype='PCM_16')
    opts.append(dict(id='spawn_cc0', label='Real male grunt (recording)', gender='male', dur=round(len(w) / SR, 2), desc='male, a real recorded exhale-grunt, not a spoken "ha"',
                     sources=[dict(file=cc0file + ' from "Male Grunt/Yelling sounds" (megaboots / Kistol)', licence='CC0 (page also lists OGA-BY 3.0; CC0 is stated)', url='https://opengameart.org/content/male-gruntyelling-sounds', kind='recording')]))
    spec, m = tap_options(); topts = []
    for oid, lab, src, desc in spec:
        w = load(f'{HERE}/../source/sfx_batch1/clips/{src}.wav')
        w = shape(w, peak_db=-6.0, fin=0.004, fout=0.02, maxdur=0.15 if src in ('resume_wood', 'ok_latch') else 0.2, tail=0.03)
        sf.write(f'{art}/clips/{oid}.wav', w, SR, subtype='PCM_16')
        topts.append(dict(id=oid, label=lab, dur=round(len(w) / SR, 2), desc=desc + ', trimmed and kept quiet (peak -6 dBFS)',
                          sources=[dict(file=s['file'], licence=s['licence'], url=s['url'], author=s['author'], kind=s['kind']) for s in m[src]['sources']]))
    man = [dict(cue='villager_spawn', title='Villager created (finishes training)', options=opts),
           dict(cue='queue_tap', title='Queue tap (tap Villager or a unit to queue it)', options=topts)]
    json.dump(man, open(art + '/manifest.json', 'w'), indent=1)
    print('built', [o['id'] for c in man for o in c['options']])


if __name__ == '__main__':
    main()
