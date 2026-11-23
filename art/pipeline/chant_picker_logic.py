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
    "a_monks_unison": "Six men in unison (two half-choirs), free rhythm, one phrase of about 11 s and one of 6 s, then 3 s of rest in the stone church. The plain default for a monastery.",
    "b_drone_unison": "Six men in unison over a very soft low D drone, three phrases of about 9 s. Kyrie text.",
    "c_muffled_far": "The same kind of chant from outside the walls: mono, dark, distant, level slowly breathing. For the approach.",
    "d_christ_erstanden": "Six men in unison, Middle High German, three phrases. The Order sang it after Kaunas (1362) and before Grunwald (1410).",
    "e_te_deum": "Six men reciting on one note with the rising intonation, three long phrases. For a Teutonic army arriving at a monastery.",
}


def main(src, out):
    src = Path(src)
    data = []
    for c in cp.CLIPS:
        f = src / f"{c['id']}_logic_loop.mp3"
        c = dict(c, id=c["id"] + "_logic", about=ABOUT[c["id"]])
        c["mp3"] = "data:audio/mpeg;base64," + base64.b64encode(f.read_bytes()).decode()
        data.append(c)
    f = src / "d_owner_christ_erstanden_loop.mp3"
    if f.exists():   # owner's own recording, for A/B against the rendered d clip
        i = [k for k, c in enumerate(data) if c["id"].startswith("d_christ")][0] + 1
        data.insert(i, dict(id="d_owner_christ_erstanden", group="Teutonic monastery", title="Christ ist erstanden (your recording)",
                            text="Crist ist erstanden von der marter alle ... Kyrieleis, Halleluja",
                            about="Your own recording, whole song (65 s), loudness matched to the others, 1.5 s of silence before it loops.",
                            mp3="data:audio/mpeg;base64," + base64.b64encode(f.read_bytes()).decode()))
    g = src / "b_owner_kyrie_eleison_loop.mp3"
    if g.exists():
        i = [k for k, c in enumerate(data) if c["id"].startswith("b_drone")][0] + 1
        data.insert(i, dict(id="b_owner_kyrie_eleison", group="Monastery chant", title="Kyrie eleison (your recording)",
                            text="Kyrie eleison, Christe eleison, Kyrie eleison",
                            about="Your own recording, whole piece (97 s), loudness matched, 2.5 s of rest before it loops.",
                            mp3="data:audio/mpeg;base64," + base64.b64encode(g.read_bytes()).decode()))
    t = cp.TEMPLATE
    t = t.replace("<title>Monastery Chant Picker</title>", "<title>Logic Monastery Chants</title>")
    t = t.replace("<h1>Monastery Chant Picker</h1>", "<h1>Logic Monastery Chants</h1>")
    t = t.replace("Five candidate loops for the monasteries.", "Five male-choir loops for the monasteries, rendered from the choir sounds in Logic Pro.")
    t = t.replace("Everything here is synthesised from scratch for the game, so there is no recording to license. The melodies are public domain.",
                  "Second render. Men only, unison, free rhythm, legato, no vibrato added, from Logic's male choir recordings. Listen for: does it sound like monks reciting rather than a choir holding chords, and is the church tail right. The melodies are our own arrangements (not checked against the Vatican edition).")
    t = t.replace("chant-picks", "chant-logic-picks").replace("chant-notes", "chant-logic-notes").replace("chant-general", "chant-logic-general")
    html = t.replace("/*CLIPS*/", json.dumps(data))
    Path(out).write_text(html)
    print(out, round(len(html) / 1e6, 2), "MB")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
