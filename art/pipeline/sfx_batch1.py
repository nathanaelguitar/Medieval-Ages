#!/usr/bin/env python3
"""Medieval Ages sound picker, batch 1: cut/process CC0 recordings into option clips.

Rule (docs/SOUND_DESIGN.md): nothing is banked in the game until the owner picks. This script only builds
the picker clips. Sources are CC0 only (Kenney.nl, OpenGameArt CC0 pages); each is recorded in SRC below
with its page URL. Two options are procedurally generated and labelled so.

Usage: python sfx_batch1.py DL_DIR OUT_DIR   (needs numpy, scipy, ffmpeg)
  DL_DIR = directory holding the unpacked downloads (see fetch_sources.sh), OUT_DIR gets clips/*.wav + manifest.json
Processing: 24 kHz mono, DC/rumble high-pass 60 Hz, 4-pole low-pass 7 kHz, trim silence, 5 ms fades (15 ms on
horns, longer tail fade where a sound is cut), peak -3 dBFS, 16-bit WAV.
"""
import json, os, subprocess, sys, wave
import numpy as np
from scipy.signal import butter, sosfilt

SR = 24000
K = 'https://kenney.nl/assets/'
O = 'https://opengameart.org/content/'
SRC = {  # key: (path under DL_DIR, page URL, licence, author, kind)
 'k_rpg': ('kenney/rpg-audio/Audio/', K + 'rpg-audio', 'CC0 1.0', 'Kenney (kenney.nl), RPG Audio', 'recording'),
 'k_imp': ('kenney/impact-sounds/Audio/', K + 'impact-sounds', 'CC0 1.0', 'Kenney (kenney.nl), Impact Sounds', 'recording'),
 'o_rpg': ('oga/rpg/RPG Sound Pack/', O + 'rpg-sound-pack', 'CC0', 'OpenGameArt RPG Sound Pack (artisticdude)', 'recording'),
 'o_80': ('oga/80-CC0-RPG-SFX_0/', O + '80-cc0-rpg-sfx', 'CC0', 'OpenGameArt 80 CC0 RPG SFX (rubberduck)', 'recording'),
 'o_100': ('oga/100-CC0-SFX_0/', O + '100-cc0-sfx', 'CC0', 'OpenGameArt 100 CC0 SFX (rubberduck)', 'recording'),
 'o_100b': ('oga/sfx_100_v2/', O + '100-cc0-sfx-2', 'CC0', 'OpenGameArt 100 CC0 SFX #2 (rubberduck)', 'recording'),
 'o_ding': ('oga/', O + 'bell-dingschimes', 'CC0', 'OpenGameArt Bell dings/chimes', 'recording'),
 'o_pbell': ('oga/', O + 'pleasing-bell-sound-effect', 'CC0', 'OpenGameArt Pleasing Bell (BjarneK_92)', 'recording'),
 'o_horn': ('oga/', O + 'their-coming-generic-horn-sound', 'CC0', 'OpenGameArt Their Coming (generic horn sound)', 'synth horn (software)'),
 'o_drums': ('oga/', O + 'horde-war-drums-loop', 'CC0', 'OpenGameArt Horde War Drums loop (William Hector)', 'produced drum loop'),
 'o_fan': ('oga/', O + 'classic-fanfare-lick', 'CC0', 'OpenGameArt Classic fanfare lick (MedicineStorm, GarageBand)', 'software brass'),
 'o_win': ('oga/', O + 'win-sound-effect', 'CC0', 'OpenGameArt Win sound effect (Snabisch)', 'software'),
 'o_tongue': ('oga/', O + 'mystery-sting', 'CC0', 'OpenGameArt Mystery Sting (steel tongue drum)', 'recording'),
 'o_lose': ('oga/', O + 'game-over-trumpet-sfx', 'CC0', 'OpenGameArt Game Over Trumpet SFX (Bosca Ceoil)', 'software trumpet'),
 'o_bad': ('oga/', O + 'game-over-bad-chest-sfx', 'CC0', 'OpenGameArt Game Over - Bad chest SFX (Felis Chaus)', 'software'),
}
def L(key, f, t0, t1, at=0.0, gain=1.0, speed=1.0): return dict(key=key, f=f, t0=t0, t1=t1, at=at, gain=gain, speed=speed)
# cue -> [(id, label, layers, extra)]
H = dict(fin=0.015)
CUES = [
 ('select', 'Select (tap a unit or button)', [
  ('select_wood', 'Wood tap', [L('o_100', 'wooden_02.ogg', 0, .25)], {}),
  ('select_leather', 'Leather pat', [L('k_rpg', 'handleSmallLeather.ogg', 0, .3)], {}),
  ('select_soft', 'Soft thud', [L('k_imp', 'impactSoft_medium_001.ogg', 0, .18, gain=1)], {}),
  ('select_book', 'Book tap', [L('k_rpg', 'bookPlace1.ogg', 0, .28)], {}),
 ]),
 ('ok', 'Confirm (order accepted, building placed)', [
  ('ok_knock2', 'Two wood knocks', [L('o_100', 'wooden_02.ogg', 0, .2), L('o_100', 'wooden_02.ogg', 0, .2, at=.15, speed=1.12)], {}),
  ('ok_bell', 'Soft bell ding', [L('o_ding', 'bell_ding2.wav', 0, .9)], dict(fout=.35)),
  ('ok_latch', 'Wooden latch', [L('o_100', 'key_open_02.ogg', 0, .3)], {}),
  ('ok_bookthud', 'Book thud', [L('k_rpg', 'bookPlace2.ogg', 0, .32)], {}),
 ]),
 ('no', 'Denied (cannot do that)', [
  ('no_wood', 'Dull wood knock', [L('o_100b', 'sfx100v2_wood_hit_02.ogg', 0, .35)], {}),
  ('no_thud', 'Heavy soft thud', [L('k_imp', 'impactSoft_heavy_001.ogg', 0, .5)], {}),
  ('no_door', 'Heavy door shut', [L('o_100', 'door_close_04.ogg', 0, .45)], {}),
  ('no_creak', 'Short wood creak', [L('k_rpg', 'creak3.ogg', 0, .34)], {}),
 ]),
 ('coin', 'Coin (resource gained, trade)', [
  ('coin_hand', 'Coins in the hand', [L('o_80', 'item_coins_01.ogg', 0, .41)], {}),
  ('coin_purse', 'Coin purse', [L('k_rpg', 'handleCoins2.ogg', 0, .34, speed=.88)], {}),
  ('coin_pour', 'Coins poured', [L('o_80', 'item_coins_04.ogg', 0, 1.0)], dict(fout=.3)),
  ('coin_leather', 'Leather pouch and coins', [L('k_rpg', 'handleSmallLeather.ogg', 0, .3), L('o_80', 'item_coins_01.ogg', 0, .41, at=.22, gain=.8, speed=.85)], {}),
 ]),
 ('attack', 'Attack command', [
  ('atk_swing', 'Blade swing', [L('o_rpg', 'battle/swing.wav', 0, .23, speed=.6)], {}),
  ('atk_swing_low', 'Low swing', [L('o_rpg', 'battle/swing3.wav', 0, .14, speed=.55)], {}),
  ('atk_drum', 'War drum hit', [L('o_drums', 'horde_war_drums_by_william_hector.wav', 0, .6)], dict(fout=.2)),
  ('atk_cloak', 'Cloak snap and swing', [L('o_rpg', 'inventory/cloth-heavy.wav', 0, .4), L('o_rpg', 'battle/swing2.wav', 0, .15, at=.05)], {}),
 ]),
 ('done', 'Done (building or unit finished)', [
  ('done_bell_a', 'Small bell, long ring', [L('o_ding', 'bell_ding3.wav', 0, 1.3)], dict(fout=.4)),
  ('done_bell_b', 'Hand bell', [L('o_100', 'bell_01.ogg', 0, 1.2)], dict(fout=.4)),
  ('done_bell_soft', 'Soft chime', [L('o_pbell', 'pleasing-bell.wav', 0, .62)], dict(fout=.2)),
  ('done_bell_low', 'Low bell tap', [L('k_imp', 'impactBell_heavy_002.ogg', 0, .65)], dict(fout=.2)),
 ]),
 ('pause', 'Pause', [
  ('pause_cloth', 'Cloth settle', [L('k_rpg', 'cloth3.ogg', 0, .45)], {}),
  ('pause_book', 'Book closing', [L('k_rpg', 'bookClose.ogg', 0, .23)], {}),
  ('pause_gong', 'Low soft gong', [L('o_100', 'gong_02.ogg', 0, 1.0)], dict(fout=.5)),
  ('pause_leather', 'Leather drop', [L('k_rpg', 'dropLeather.ogg', 0, .4)], {}),
 ]),
 ('resume', 'Resume', [
  ('resume_book', 'Book opening', [L('k_rpg', 'bookOpen.ogg', 0, .15)], {}),
  ('resume_cloth', 'Cloth lift', [L('k_rpg', 'cloth1.ogg', 0, .55)], {}),
  ('resume_wood', 'Wood knock', [L('o_100', 'wooden_01.ogg', 0, .37)], {}),
  ('resume_bell', 'Higher bell ding', [L('o_ding', 'bell_ding4.wav', 0, .9, speed=1.25)], dict(fout=.3)),
 ]),
 ('victory', 'Victory (1 to 4 s)', [
  ('vic_fanfare', 'Brass fanfare (software)', [L('o_fan', 'fanfare_3.ogg', 0, 2.4)], dict(fout=.3)),
  ('vic_win', 'Warm win chord (software)', [L('o_win', 'Win_sound.wav', 0, 1.8)], dict(fout=.4)),
  ('vic_bells', 'Three bells rising', [L('o_ding', 'bell_ding2.wav', 0, 1.6), L('o_ding', 'bell_ding3.wav', 0, 1.6, at=.3, speed=1.12), L('o_ding', 'bell_ding1.wav', 0, 1.6, at=.6, speed=1.26)], dict(fout=.6)),
  ('vic_tongue', 'Tongue drum ring', [L('o_tongue', 'mystery_sting.ogg', .05, 2.6)], dict(fout=.6)),
 ]),
 ('defeat', 'Defeat (1 to 4 s)', [
  ('def_trumpet', 'Lone trumpet (software)', [L('o_lose', 'losetrumpet.wav', 0, 1.1)], dict(fout=.15)),
  ('def_gong', 'Gong and low thud', [L('o_100', 'gong_01.ogg', 0, 1.4), L('k_imp', 'impactSoft_heavy_001.ogg', 0, .5)], dict(fout=.4)),
  ('def_bell', 'Low bell toll', [L('k_imp', 'impactBell_heavy_001.ogg', 0, 1.7, speed=.75)], dict(fout=.5)),
  ('def_sad', 'Sinking tone (software)', [L('o_bad', 'game_over_bad_chest.wav', 0, 3.0)], dict(fout=.8)),
 ]),
 ('horn', 'War horn (attack alert)', [
  ('horn_a', 'Long horn blast', [L('o_horn', 'theircoming3.ogg', 0, 2.8)], dict(fin=.03, fout=.5)),
  ('horn_b', 'Short horn note', [L('o_horn', 'theircoming.ogg', 0, 2.0)], dict(fin=.03, fout=.3)),
  ('horn_drums', 'War drums', [L('o_drums', 'horde_war_drums_by_william_hector.wav', 0, 2.8)], dict(fout=.5)),
  ('horn_gen', 'Low horn call (generated)', ['GEN_HORN'], dict(fin=.03, fout=.4)),
 ]),
]

def load(path, t0, t1, speed):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True)
    x = np.frombuffer(r.stdout, dtype=np.float32).copy()
    x = x[int(t0 * SR):int(t1 * SR)]
    if speed != 1.0:
        n = int(len(x) / speed); x = np.interp(np.arange(n) * speed, np.arange(len(x)), x).astype(np.float32)
    return x

def gen_horn():
    """Generated: two low brass-like notes (D2 then G2), additive harmonics, slow swell, mild vibrato."""
    out = np.zeros(int(2.6 * SR), np.float32)
    for f0, st, du in ((73.4, 0.0, 1.3), (98.0, 1.15, 1.45)):
        t = np.arange(int(du * SR)) / SR
        ph = 2 * np.pi * f0 * t + 0.004 * np.sin(2 * np.pi * 5 * t)
        w = sum(np.sin(h * ph) / h ** 1.1 for h in range(1, 14))
        env = np.minimum(t / 0.18, 1) * np.minimum((du - t) / 0.4, 1)
        i = int(st * SR); out[i:i + len(t)] += (w * env).astype(np.float32)
    return out

def process(x, fin=.005, fout=.005):
    sos = butter(2, 60 / (SR / 2), 'high', output='sos'); x = sosfilt(sos, x)
    sos = butter(4, 7000 / (SR / 2), 'low', output='sos'); x = sosfilt(sos, x)
    a = np.abs(x); idx = np.where(a > a.max() * 0.01)[0]
    x = x[idx[0]:idx[-1] + 1]
    x = x * (10 ** (-3 / 20) / np.abs(x).max())
    n = int(fin * SR); x[:n] *= np.linspace(0, 1, n)
    n = min(int(max(fout, .005) * SR), len(x)); x[-n:] *= np.linspace(1, 0, n)
    return x

def hi_frac(x):
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2; f = np.fft.rfftfreq(len(x), 1 / SR)
    return float(X[f > 6000].sum() / X.sum())

def main(dl, out):
    os.makedirs(out + '/clips', exist_ok=True); man = []
    for cue, title, opts in CUES:
        co = dict(cue=cue, title=title, options=[])
        for oid, label, layers, ex in opts:
            if layers == ['GEN_HORN']:
                x = gen_horn(); srcs = [dict(file='generated additive synthesis', url='', licence='generated here (no source)', kind='generated')]
            else:
                end = max(l['at'] + (l['t1'] - l['t0']) / l['speed'] for l in layers)
                x = np.zeros(int(end * SR) + 10, np.float32); srcs = []
                for l in layers:
                    base, url, lic, au, kind = SRC[l['key']]
                    y = load(os.path.join(dl, base + l['f']), l['t0'], l['t1'], l['speed'])
                    y = y / (np.abs(y).max() + 1e-9) * l['gain']
                    i = int(l['at'] * SR); x[i:i + len(y)] += y
                    srcs.append(dict(file=l['f'], url=url, licence=lic, author=au, kind=kind))
            y = process(x, ex.get('fin', .005), ex.get('fout', .005))
            pcm = (np.clip(y, -1, 1) * 32767).astype('<i2')
            with wave.open(f'{out}/clips/{oid}.wav', 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
            co['options'].append(dict(id=oid, label=label, dur=round(len(y) / SR, 2), hi6k_pct=round(hi_frac(y) * 100, 2), sources=srcs))
            print(f'{oid:16s} {len(y)/SR:5.2f}s hi6k={hi_frac(y)*100:5.2f}%')
        man.append(co)
    json.dump(man, open(out + '/manifest.json', 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
