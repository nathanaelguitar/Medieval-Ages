#!/usr/bin/env python3
"""Villager neshama from ONLY the first ha of the owner's recording (segment 1, 0.10-1.45 s). Stdlib + ffmpeg, run on the Spark:
  python3 neshama_cut_ha.py OWNER.m4a OUT_DIR
Cuts E-H (44.1 kHz mono), each matched to -19.1 LUFS (the old banked vill_spawn) with peak <= -4.4 dBFS; _f = +2.5 semitones (asetrate+atempo)."""
import array, wave, math, subprocess, sys, os, json
src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True); SR = 44100
def ff(*a): subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True)
def meas(p):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', p, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    I = P = None
    for l in r.splitlines():
        t = l.split()
        if t[:1] == ['I:']: I = float(t[1])
        if t[:1] == ['Peak:']: P = float(t[1])
    return I, P
ff('-i', src, '-ac', '1', '-ar', str(SR), f'{out}/src.wav')
CUTS = {  # name: (start, end, fade_in, fade_out, extra filter, gain re matched level)
 'E': (0.08, 1.36, 0.015, 0.15, '', 0.0),    # the whole ha, natural tail
 'F': (0.24, 0.96, 0.025, 0.12, '', 0.0),    # shorter: the peak part
 'G': (0.05, 0.95, 0.015, 0.12, '', 0.0),    # from the first stir of the breath (the file has no room tone before it: -87 dB)
 'H': (0.10, 1.10, 0.015, 0.12, 'highpass=f=120:poles=2,lowshelf=f=250:g=-3', -2.0),  # rumble trimmed, 2 dB under the matched level
}
rep = {}
for k, (a, b, fi, fo, ext, g) in CUTS.items():
    f = 'highpass=f=90:poles=2' + (',' + ext if ext else '')
    ff('-i', f'{out}/src.wav', '-af', f, f'{out}/hp_{k}.wav')
    w = wave.open(f'{out}/hp_{k}.wav'); x = array.array('h'); x.frombytes(w.readframes(w.getnframes())); w.close()
    def zc(t):
        i = int(t * SR)
        for d in range(int(.008 * SR)):
            for j in (i + d, i - d):
                if 0 < j < len(x) and x[j - 1] <= 0 < x[j]: return j
        return i
    i, j = zc(a), zc(b); s = [float(v) for v in x[i:j]]; n = len(s)
    nfi, nfo = int(fi * SR), int(fo * SR)
    for q in range(nfi): s[q] *= 0.5 - 0.5 * math.cos(math.pi * q / nfi)
    for q in range(nfo): s[n - 1 - q] *= 0.5 - 0.5 * math.cos(math.pi * q / nfo)
    m = max(abs(v) for v in s); o = array.array('h', [int(round(v / m * 20000)) for v in s])
    f_ = wave.open(f'{out}/raw_{k}.wav', 'wb'); f_.setnchannels(1); f_.setsampwidth(2); f_.setframerate(SR); f_.writeframes(o.tobytes()); f_.close()
    R = 2 ** (2.5 / 12)
    ff('-i', f'{out}/raw_{k}.wav', '-af', f'asetrate={SR}*{R},aresample={SR},atempo=1/{R}', f'{out}/raw_{k}_f.wav')
    for v in ('m', 'f'):
        p = f'{out}/raw_{k}.wav' if v == 'm' else f'{out}/raw_{k}_f.wav'
        I, P = meas(p); gain = round(-19.1 + g - I, 2)
        ff('-i', p, '-af', f'volume={gain}dB,alimiter=limit=0.6:level=disabled:attack=1:release=20', '-ar', str(SR), '-ac', '1', '-c:a', 'pcm_s16le', f'{out}/cand_{k}_{v}.wav')
        I2, P2 = meas(f'{out}/cand_{k}_{v}.wav')
        rep[f'{k}_{v}'] = dict(dur=round((j - i) / SR, 3), lufs=I2, peak=P2, start=a, end=b)
    # bank version of the male/female (24 kHz like the rest of ui_bank)
    for v in ('m', 'f'): ff('-i', f'{out}/cand_{k}_{v}.wav', '-ar', '24000', '-ac', '1', '-c:a', 'pcm_s16le', f'{out}/bank_{k}_{v}.wav')
json.dump(rep, open(f'{out}/rep_ha.json', 'w'), indent=1); print(json.dumps(rep))
