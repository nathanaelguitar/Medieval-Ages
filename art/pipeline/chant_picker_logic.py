#!/usr/bin/env python3
"""Picker for the Logic-choir chants only (male voices, rendered by chant_render_logic.py).

    python3 chant_picker_logic.py art/source/chant picker_logic.html

Embeds only the finished performance MP3s (never the Logic samples). Reuses the page template of chant_picker.py.
"""
import base64
import json
import sys
from pathlib import Path

import chant_picker as cp

ABOUT = {
    "a_monks_unison": "Men's choir in unison with a second line an octave below, slow, big stone church. The plain default for walking up to any monastery.",
    "b_drone_unison": "Two men's lines over a low D drone, long church tail. Fuller and more solemn; the drone keeps the loop from feeling empty.",
    "c_muffled_far": "The same chant from outside the walls: dark, mono, distant, level slowly breathing. For the approach, before you are close.",
    "d_christ_erstanden": "Men in unison, Middle High German. The Order sang it after Kaunas (1362) and before Grunwald (1410).",
    "e_te_deum": "Men on a recitation formula, monastery interior. For a Teutonic army arriving at a monastery.",
}


def main(src, out):
    src = Path(src)
    data = []
    for c in cp.CLIPS:
        f = src / f"{c['id']}_logic_loop.mp3"
        c = dict(c, id=c["id"] + "_logic", about=ABOUT[c["id"]])
        c["mp3"] = "data:audio/mpeg;base64," + base64.b64encode(f.read_bytes()).decode()
        data.append(c)
    t = cp.TEMPLATE
    t = t.replace("<title>Monastery Chant Picker</title>", "<title>Logic Monastery Chants</title>")
    t = t.replace("<h1>Monastery Chant Picker</h1>", "<h1>Logic Monastery Chants</h1>")
    t = t.replace("Five candidate loops for the monasteries.", "Five male-choir loops for the monasteries, rendered from the choir sounds in Logic Pro.")
    t = t.replace("Everything here is synthesised from scratch for the game, so there is no recording to license. The melodies are public domain.",
                  "Men's voices only, from Logic's own male choir recordings, sung to public-domain melodies. A first render, so tell me what to change: the vowels follow the words, and the church tail is shared by all five.")
    t = t.replace("chant-picks", "chant-logic-picks").replace("chant-notes", "chant-logic-notes").replace("chant-general", "chant-logic-general")
    html = t.replace("/*CLIPS*/", json.dumps(data))
    Path(out).write_text(html)
    print(out, round(len(html) / 1e6, 2), "MB")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
