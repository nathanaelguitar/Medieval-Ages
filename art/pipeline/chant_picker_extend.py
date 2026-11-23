#!/usr/bin/env python3
"""Add cards to an already published chant picker page (keeps every existing card) and give cards that carry a
`full` MP3 a 'Full recording' button. Runs on the Spark.
   python3 chant_picker_extend.py live.html out.html clipdir
"""
import base64
import json
import re
import sys
from pathlib import Path

src, out, d = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
html = src.read_text()
m = re.search(r"const CLIPS=(\[.*?\]);\n", html, re.S)
clips = json.loads(m.group(1))
ids = {c["id"] for c in clips}
grp = next((c["group"] for c in clips if c["id"].startswith("b_owner")), "Owner recordings")
B = lambda f: "data:audio/mpeg;base64," + base64.b64encode((d / f).read_bytes()).decode()
NEW = [
    dict(id="f_owner_custodi_hanc_domum", group=grp, title="Custodi hanc domum",
         text="Custodi hanc domum (Guard this house)",
         about="Owner's recording, 2 min 44 s. The loop is 47 s (1:10 to 1:58 of a 163 s piece, from one phrase pause to the next, joined with a 1.2 s crossfade, so it does not click). Low voices on one drone line, steady, no sung climax: the best ambient near the walls. The full piece fades out over its last 1.8 s because the recording stops abruptly.",
         mp3=B("f_owner_custodi_hanc_domum_loop.mp3"), full=B("f_owner_custodi_hanc_domum_full.mp3")),
    dict(id="g_owner_ave_mater_lumen_pacis", group=grp, title="Ave, mater, lumen pacis",
         text="Ave, mater, lumen pacis. Mane nobiscum.",
         about="Owner's recording, 2 min 8 s. Original Latin hymn. The loop is 49 s (0:19 to 1:08), phrase pause to phrase pause, 1.2 s crossfade. The full piece already ends in a soft tail. Higher voices come in around 0:20-0:40; the rest is the low unison.",
         mp3=B("g_owner_ave_mater_lumen_pacis_loop.mp3"), full=B("g_owner_ave_mater_lumen_pacis_full.mp3")),
]
clips += [c for c in NEW if c["id"] not in ids]
html = html[:m.start(1)] + json.dumps(clips) + html[m.end(1):]


def rep(a, b):
    global html
    assert html.count(a) == 1, a
    html = html.replace(a, b)


rep("async function ensure(c){", "async function ensure(c,full){")
rep("if(!buffers[c.id])buffers[c.id]=await ctx.decodeAudioData(b64ToBuf(c.mp3));return buffers[c.id]}",
    "const k=c.id+(full?'_full':'');if(!buffers[k])buffers[k]=await ctx.decodeAudioData(b64ToBuf(full?c.full:c.mp3));return buffers[k]}")
rep("async function play(c,ui,fade){stop();const buf=await ensure(c);const src=ctx.createBufferSource();src.buffer=buf;src.loop=true;",
    "async function play(c,ui,fade,full){stop();const buf=await ensure(c,full);const src=ctx.createBufferSource();src.buffer=buf;src.loop=!full;"
    "if(full)src.onended=()=>{if(current&&current.src===src){current=null;ui.play.textContent='Play loop';ui.play.setAttribute('aria-pressed','false')}};")
rep("<button class=\"fade\">Fade in/out</button>", "<button class=\"fade\">Fade in/out</button><button class=\"full\" hidden>Full recording</button>")
rep("el.querySelector('.fade').addEventListener('click',()=>play(c,ui,true).catch(()=>{}));",
    "el.querySelector('.fade').addEventListener('click',()=>play(c,ui,true).catch(()=>{}));"
    "const fb=el.querySelector('.full');if(c.full){fb.hidden=false;fb.addEventListener('click',()=>play(c,ui,false,true).catch(()=>{}))}")
Path(out).write_text(html)
print(out, round(len(html) / 1e6, 2), "MB", len(clips), "cards")
