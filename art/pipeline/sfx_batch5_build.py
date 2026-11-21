#!/usr/bin/env python3
"""SFX batch 5 (owner 2026-11-20): villager-produced = 'ssh, be quiet' (soft unvoiced shhh) + an exhaled 'ha' (breath, 'neshama'). Builds picker clips + manifest.

Nothing is banked (docs/SOUND_DESIGN.md): this only builds picker options.  Numpy/scipy needed, so it runs on the Spark (CPU, light):
  python sfx_batch5_build.py CB_DIR REAL_DIR OUT_DIR
  CB_DIR   = raw Chatterbox takes from sfx_batch5_gen.py (<ref>_<shh|ha><n>_g<g>_s<s>.wav, 24 kHz) [+ takes.json]
  REAL_DIR = 24 kHz mono wavs decoded (ffmpeg) from CC0 Freesound previews, named <freesound id>.wav (see REAL below for licence and urls)
  OUT_DIR  = gets clips/*.wav, manifest.json, analysis.json
Halves are chosen by measurement (cannot listen): sliding windows over every take, scored by voicing (normalised autocorrelation 70-400 Hz,
share of active 25 ms frames with r>0.5) and band share (3-8 kHz energy / 60-8000 Hz).  shh half: voiced_frac 0, high 3-8 kHz share.
ha half: voiced_frac low, spectral centroid 600-3500 Hz, soft onset and decay.  Halves are cleaned (60 Hz HP, 4-pole 8 kHz LP, 10 ms fades),
shh is set 6 dB below ha, stitched with a 90 ms gap or a 20 ms overlap, then each option is scaled to the same RMS with peak capped at -4 dBFS.
"""
import json, os, sys, glob, re
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sfx_batch5_gen import metrics, SR, SHH, HA, GRID

REAL = {  # Freesound id -> (title, author, role); every page checked 2026-11-21 to state CC0 (creativecommons.org/publicdomain/zero/1.0)
    701175: ("sh sound effect (voice shh)", "connerdrake98", "shh"), 418370: ("sssh.wav", "elliedixon", "shh"), 25320: ("Shhhh_ses2.wav", "freesound", "shh"),
    151224: ("Shush!", "OwlStorm", "shh"), 243374: ("SHHHH SHHH Shush sound", "JohnsonBrandEditing", "shh"), 548378: ("Hush Hush.wav", "Jooshido", "shh"),
    700250: ("hush 1.mp3", "sotanobi", "shh"), 810474: ("Shhh.Quiet", "xcehz", "shh"), 735631: ("Shhhh silence", "SensacionARSM", "shh"), 401383: ("AmCS_CS_TI02_shish-shush-shish.wav", "GCGuest1", "shh"),
    419779: ("01 - Exhale male - effort.wav", "14GPanskaMuzatko_Matej", "ha"), 398944: ("151920_carroll27_exhale_mono.aif", "carroll27", "ha"), 611181: ("exhaling.wav", "leffrank", "ha"),
    345483: ("exhales-01.wav", "isbeorn", "ha"), 345730: ("Deep Exhale 1.wav", "noahpardo", "ha"), 65619: ("Exhale_10115a.wav", "otherthings", "ha"),
    512620: ("exhale5.wav", "foxboyprower", "ha"), 622731: ("Breath.WAV", "eoinot", "ha"), 319246: ("Breath Out", "mooncubedesign", "ha"),
}
# the first (aborted) run used a 3-grid for the plain-ref shh takes; takes named in takes_run2.json come from the reduced second run (GRID in sfx_batch5_gen.py)
GRID_ALL = [(0.3, 0.2, 0.7), (0.45, 0.4, 0.8), (0.25, 0.5, 0.6)]
FSURL = "https://freesound.org/people/{a}/sounds/{i}/"


def clean(w):
    w = sosfilt(butter(2, 60, 'hp', fs=SR, output='sos'), w)
    return sosfilt(butter(4, 8000, 'lp', fs=SR, output='sos'), w).astype(np.float32)


def rms_db(w):
    return 20 * np.log10(np.sqrt(np.mean(w ** 2)) + 1e-9)


def edb(x):
    return 10 * np.log10(np.mean(x ** 2) + 1e-12)


def windows(w, kind):
    """yield (score, start, end, metrics) over sliding windows of w (cleaned)."""
    w = clean(w[: 20 * SR]); env = np.abs(w)
    if env.max() < 1e-4: return
    act = np.nonzero(env > env.max() * 10 ** (-40 / 20))[0]
    if not len(act): return
    a0, a1 = act[0], act[-1]
    lens = (0.30, 0.35, 0.40) if kind == 'shh' else (0.20, 0.25, 0.30)
    hop = int(0.04 * SR)
    for L in lens:
        n = int(L * SR)
        for s in range(max(0, a0 - int(0.02 * SR)), max(1, min(a1, len(w) - n) + 1), hop):
            seg = w[s:s + n]
            if len(seg) < n: continue
            if edb(seg) < edb(w[a0:a1 + 1]) - 14: continue          # window must carry the take's energy, not a tail
            m = metrics(seg); pk = np.abs(seg).max()
            edge0, edge1 = edb(seg[:int(.02 * SR)]) - 20 * np.log10(pk), edb(seg[-int(.03 * SR):]) - 20 * np.log10(pk)
            if kind == 'shh':
                sc = m['hf'] - 3 * m['voiced_frac'] - 1.5 * max(0, m['r_med'] - 0.3) - abs(m['cen'] - 4500) / 8000
            else:
                sc = -3 * m['voiced_frac'] - 1.5 * max(0, m['r_med'] - 0.25) - abs(m['cen'] - 1800) / 2500 - 1.0 * max(0, m['hf'] - 0.35) \
                     - 0.4 * (edge0 > -12) - 0.8 * (edge1 > -14)
            yield sc, s, s + n, m, w


def best_window(w, kind):
    best = None
    for sc, s, e, m, ww in windows(w, kind):
        if best is None or sc > best[0]: best = (sc, ww[s:e].copy(), m)
    return best


def fade(w, fin=0.010, fout=0.010):
    w = w.copy(); a, b = int(fin * SR), int(fout * SR)
    w[:a] *= np.linspace(0, 1, a); w[-b:] *= np.linspace(1, 0, b); return w


def stitch(shh, ha, gap):
    """gap > 0 s of silence, or gap < 0 = overlap (crossfade) seconds."""
    shh = fade(shh) * 10 ** (-6 / 20); ha = fade(ha, 0.008, 0.012)
    n = int(abs(gap) * SR)
    if gap >= 0: return np.concatenate([shh, np.zeros(n, np.float32), ha])
    out = np.zeros(len(shh) + len(ha) - n, np.float32); out[:len(shh)] += shh; out[len(shh) - n:] += ha; return out


def finish(w, rms_target=-23.0, peak_db=-4.0):
    """equal RMS across options (within a few dB); transient peaks above -16 dBFS are soft-limited (tanh knee) to land at -4 dBFS;
    options whose peak ends below -6 dBFS get up to +3 dB extra so peaks stay about -4 dBFS"""
    w = w / (np.abs(w).max() + 1e-9)
    top = 10 ** (peak_db / 20); knee = 10 ** (-16 / 20)
    def lim(x):
        a = np.abs(x); return np.sign(x) * np.where(a > knee, knee + (top - knee) * np.tanh((a - knee) / (top - knee)), a)
    g = rms_target; y = lim(w * 10 ** ((g - rms_db(w[np.abs(w) > 1e-4])) / 20))
    for _ in range(6):
        if 20 * np.log10(np.abs(y).max()) >= -5.0 or g >= rms_target + 3: break
        g += 0.5; y = lim(w * 10 ** ((g - rms_db(w[np.abs(w) > 1e-4])) / 20))
    return y.astype(np.float32)


def main():
    cb, real, out = sys.argv[1:4]; os.makedirs(out + '/clips', exist_ok=True)
    pool = {'cb': {'shh': [], 'ha': []}, 'real': {'shh': [], 'ha': []}}
    tk = {}; run2 = {x['name'] for x in json.load(open(cb + '/takes_run2.json'))} if os.path.exists(cb + '/takes_run2.json') else set()
    if os.path.exists(cb + '/takes.json'): tk = {t['name']: t for t in json.load(open(cb + '/takes.json'))}
    for f in sorted(glob.glob(cb + '/*_*_g*_s*.wav')):
        name = os.path.basename(f)[:-4]; kind = 'shh' if '_shh' in name else 'ha'
        r = best_window(sf.read(f, dtype='float32')[0], kind)
        if r:
            mm = re.match(r'(plain|whisp)_(shh|ha)(\d+)_g(\d)_s(\d)', name); ti, gi, si = int(mm[3]), int(mm[4]), int(mm[5]); ex, cfg, tmp = (GRID if name in run2 else GRID_ALL)[gi]
            pool['cb'][kind].append(dict(score=r[0], name=name, w=r[1], m=r[2], text=(SHH if kind == 'shh' else HA)[ti], asr='',
                                         params=f"exag {ex}, cfg {cfg}, temp {tmp}, seed {2000 + si}"))
    for i, (title, author, role) in REAL.items():
        f = f'{real}/{i}.wav'
        if not os.path.exists(f): continue
        w = sf.read(f, dtype='float32')[0]; w = w if w.ndim == 1 else w.mean(1)
        r = best_window(w, role)
        if r: pool['real'][role].append(dict(score=r[0], name=str(i), w=r[1], m=r[2], title=title, author=author, url=FSURL.format(a=author, i=i)))
    for s in pool.values():
        for k in s: s[k].sort(key=lambda x: -x['score'])
    ana = {src: {k: [dict(name=x['name'], score=round(x['score'], 3), **x['m'], text=x.get('text', ''), asr=x.get('asr', '')) for x in v[:12]] for k, v in s.items()} for src, s in pool.items()}
    json.dump(ana, open(out + '/analysis.json', 'w'), indent=1)
    for src in ana:
        for k in ana[src]:
            print('==', src, k)
            for x in ana[src][k][:6]: print(' ', x)

    def pick(src, kind, i, ref=None):
        lst = pool[src][kind]
        if ref:  # best of the other reference
            lst = [x for x in lst if x['name'].startswith(ref)]
        return lst[i] if len(lst) > i else None

    def cbdesc(x): return f"Chatterbox take {x['name']} (text {x['text']!r}, {x['params']})"
    plan = [  # id, label, desc, shh, ha, gap
        ('cb_a', 'Chatterbox, plain voice A', 'Chatterbox English, vill_m voice; best measured shhh + best measured ha, 90 ms gap', ('cb', 'shh', 0, 'plain'), ('cb', 'ha', 0, 'plain'), 0.09),
        ('cb_b', 'Chatterbox, whisper-style voice', 'Chatterbox English with a whisperised (unvoiced) copy of the vill_m reference, best shhh + best ha, 90 ms gap', ('cb', 'shh', 0, 'whisp'), ('cb', 'ha', 0, 'whisp'), 0.09),
        ('cb_c', 'Chatterbox, tight overlap', 'Chatterbox, runner-up shhh + runner-up ha (plain voice), 20 ms overlap', ('cb', 'shh', 1, 'plain'), ('cb', 'ha', 1, 'plain'), -0.02),
        ('cb_d', 'Chatterbox, mixed voices', 'Chatterbox: best whisper-style shhh + best plain-voice ha, 60 ms gap', ('cb', 'shh', 0, 'whisp'), ('cb', 'ha', 0, 'plain'), 0.06),
        ('real_a', 'Real recording, shush + exhale', 'REAL recordings (CC0): best shush + best exhale, 90 ms gap', ('real', 'shh', 0, None), ('real', 'ha', 0, None), 0.09),
        ('real_b', 'Real recording, second pair', 'REAL recordings (CC0): runner-up shush + runner-up exhale, 20 ms overlap', ('real', 'shh', 1, None), ('real', 'ha', 1, None), -0.02),
        ('mix_a', 'Real shush + Chatterbox ha', 'HYBRID: real CC0 shush + the best Chatterbox ha, 80 ms gap', ('real', 'shh', 0, None), ('cb', 'ha', 0, None), 0.08),
        ('mix_b', 'Chatterbox shhh + real exhale', 'HYBRID: best Chatterbox shhh + real CC0 exhale, 80 ms gap', ('cb', 'shh', 0, None), ('real', 'ha', 0, None), 0.08),
    ]
    opts = []; used = {}
    for oid, label, desc, sa, ha_, gap in plan:
        s, h = pick(*sa), pick(*ha_)
        if not s or not h: print('skip', oid); continue
        w = finish(stitch(s['w'], h['w'], gap))
        sf.write(f'{out}/clips/{oid}.wav', w, SR, subtype='PCM_16')
        srcs = []; kinds = set()
        for part, x, src in (('shhh', s, sa[0]), ('ha', h, ha_[0])):
            if src == 'cb':
                srcs.append(dict(file=f"{part}: {cbdesc(x)}", licence='generated locally with Chatterbox (MIT) from a Kokoro (Apache-2.0) seed voice; no real person cloned', kind='generated')); kinds.add('generated')
            else:
                srcs.append(dict(file=f"{part}: \"{x['title']}\" (Freesound {x['name']}, hq preview)", author=x['author'], licence='CC0 1.0 (stated on the Freesound page)', url=x['url'], kind='recording')); kinds.add('recording')
        opts.append(dict(id=oid, label=label, dur=round(len(w) / SR, 2), desc=desc,
                         measure=dict(shh=dict(voiced=s['m']['voiced_frac'], hf=s['m']['hf'], cen=s['m']['cen'], dur=s['m']['dur']), ha=dict(voiced=h['m']['voiced_frac'], r_med=h['m']['r_med'], cen=h['m']['cen'], dur=h['m']['dur'])),
                         sources=srcs, rms=round(float(rms_db(w)), 1), peak=round(float(20 * np.log10(np.abs(w).max())), 1)))
    man = [dict(cue='villager_spawn', title='Villager created: "ssh" then a breath', options=opts)]
    json.dump(man, open(out + '/manifest.json', 'w'), indent=1)
    print('built', [(o['id'], o['dur'], o['rms'], o['peak']) for o in opts])


if __name__ == '__main__':
    main()
