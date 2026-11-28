#!/usr/bin/env python3
"""Pack the four monastery chant loops into ios/WebGame/audio/chant_bank.js.

    python3 art/pipeline/pack_chant.py
    python3 art/pipeline/pack_chant.py --src /tmp/chant-src

The source recordings live in art/source/chant/ (the owner's tree; they are not copied into
this repo by the import). Only the four loop files named in ios/WebGame/chant.js are packed.
The game's AudioContext decodes them once, like the sfx/voice banks (art/pipeline/pack_audio.py):
WKWebView blocks fetch() under file://, so base64 inside a classic script is the shipping form.
Missing sources are named, not invented.
"""
import argparse
import base64
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TRACKS = [
    ("a_monks_unison_loop", "a_monks_unison_loop.ogg"),
    ("a_monks_unison_logic_loop", "a_monks_unison_logic_loop.ogg"),
    ("b_drone_unison_loop", "b_drone_unison_loop.ogg"),
    ("b_drone_unison_logic_loop", "b_drone_unison_logic_loop.ogg"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(ROOT, "art", "source", "chant"))
    ap.add_argument("--out", default=os.path.join(ROOT, "ios", "WebGame", "audio", "chant_bank.js"))
    a = ap.parse_args()
    missing = [f for _, f in TRACKS if not os.path.isfile(os.path.join(a.src, f))]
    if missing:
        sys.exit("missing from %s: %s" % (a.src, ", ".join(missing)))
    out, total = {}, 0
    for key, name in TRACKS:
        data = open(os.path.join(a.src, name), "rb").read()
        total += len(data)
        out[key] = {"vol": 1.0, "clips": [base64.b64encode(data).decode("ascii")]}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as fh:
        fh.write("/* chant loops packed by art/pipeline/pack_chant.py from art/source/chant/ */\n")
        fh.write("window.PE_AUDIO=window.PE_AUDIO||{};\n")
        fh.write("window.PE_AUDIO['chant']=%s;\n" % json.dumps(out))
    print("%s: %d loops, %.0f KB of audio" % (a.out, len(out), total / 1024.0))


if __name__ == "__main__":
    main()
