#!/usr/bin/env python3
"""Write the chant melodies from chant_synth.py as Standard MIDI Files (no dependencies beyond numpy,
which chant_synth already needs). One file per candidate, at the chant tempo, with layers for male choir
patches in a DAW (unison, octave below, optional drone). Timing/velocity are lightly humanised (seeded).

    python3 chant_midi.py OUTDIR        # default art/source/chant/midi
"""
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import chant_synth as cs

PPQ = 480


def vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def track(events, name):
    """events: (tick, order, bytes); returns an MTrk chunk."""
    events = sorted(events, key=lambda e: (e[0], e[1]))
    data = b"\x00\xff\x03" + vlq(len(name)) + name.encode()
    last = 0
    for t, _, b in events:
        data += vlq(t - last) + b
        last = t
    data += b"\x00\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(data)) + data


def layer(phrases, bpm, start, rest, ch, transpose=0, rng=None, human=0.012, vel=72, lift=0):
    """Notes of one layer. Same sequencing as Voice.sing (start, notes in order, rest after each phrase)."""
    ev = []
    t = start * bpm / 60.0  # beats
    for ph in phrases:
        for (m, b, _syl) in ph:
            on = t + (rng.normal(0, human) if rng is not None else 0.0)
            off = t + b * 0.97
            v = int(np.clip(vel + (rng.normal(0, 5) if rng is not None else 0) + lift, 40, 100))
            ev.append((int(max(on, 0) * PPQ), 1, bytes([0x90 | ch, int(m) + transpose, v])))
            ev.append((int(off * PPQ), 0, bytes([0x80 | ch, int(m) + transpose, 0])))
            t += b
        t += rest
    return ev, t


def write(path, bpm, tracks, bars_note=""):
    tempo = b"\x00\xff\x51\x03" + int(60_000_000 / bpm).to_bytes(3, "big")
    meta = track([(0, 0, tempo[1:])], "tempo")  # tempo meta only
    chunks = [meta] + [track(ev, nm) for nm, ev in tracks]
    hdr = b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), PPQ)
    Path(path).write_bytes(hdr + b"".join(chunks))


def clip(out, name, phrases, bpm, start, rest, singers=3, drone=None, seed=1):
    rng = np.random.default_rng(seed)
    tr = []
    for k in range(singers):  # unison layers, each humanised differently (men's choir patches)
        ev, end = layer(phrases, bpm, start + rng.uniform(0, 0.04), rest, 0, 0, rng, vel=70 + 4 * k)
        tr.append((f"men unison {k+1}", ev))
    ev, _ = layer(phrases, bpm, start + 0.02, rest, 1, -12, rng, vel=66)
    tr.append(("men octave below", ev))
    if drone:
        ev = []
        total = end
        for m, g in drone:
            ev += [(0, 1, bytes([0x92, m, g])), (int(total * PPQ), 0, bytes([0x82, m, 0]))]
        tr.append(("drone D (hold)", ev))
    write(out / f"{name}.mid", bpm, tr)
    print(name, bpm, "bpm,", len(tr), "tracks, melody ends beat", round(end, 1))


def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    clip(out, "a_monks_unison_logic", cs.SALVE, 52, 0.8, 1.3, seed=20261122)
    clip(out, "b_drone_unison_logic", cs.KYRIE, 46, 1.2, 1.4, singers=2, drone=[(38, 80), (45, 62), (50, 56)], seed=7)
    clip(out, "c_muffled_far_logic", cs.SALVE[::-1], 48, 1.5, 1.6, seed=99)
    clip(out, "d_christ_erstanden_logic", cs.CHRIST, 62, 1.0, 1.0, singers=3, seed=1160)
    clip(out, "e_te_deum_logic", cs.TE_DEUM, 66, 1.0, 1.6, seed=386)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "source/chant/midi")
