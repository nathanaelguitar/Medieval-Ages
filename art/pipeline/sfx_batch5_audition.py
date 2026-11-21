#!/usr/bin/env python3
"""Plain local audition page: python sfx_batch5_audition.py ART_DIR OUT_HTML  (self-contained, <audio> elements, no network)."""
import base64, html, json, sys
d, out = sys.argv[1:3]
man = json.load(open(d + '/manifest.json'))
rows = []
for o in man[0]['options']:
    b = base64.b64encode(open(f"{d}/clips/{o['id']}.wav", 'rb').read()).decode()
    m = o.get('measure', {}); src = '<br>'.join(html.escape(s['file'] + ' | ' + s['licence'] + (' | ' + s['url'] if s.get('url') else '')) for s in o['sources'])
    rows.append(f"<section><h2>{html.escape(o['id'])}: {html.escape(o['label'])} ({o['dur']:.2f} s)</h2><audio controls preload=auto src=\"data:audio/wav;base64,{b}\"></audio>"
                f"<p>{html.escape(o['desc'])}</p><p class=s>shhh voiced {m['shh']['voiced']:.0%}, 3-8 kHz {m['shh']['hf']:.0%}; ha voiced {m['ha']['voiced']:.0%}, centre {m['ha']['cen']} Hz<br>{src}</p></section>")
open(out, 'w').write('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>shh-ha batch 5</title>'
  '<style>body{font:16px system-ui;max-width:720px;margin:20px auto;padding:0 16px}audio{width:100%}section{border-bottom:1px solid #8884;padding:8px 0}.s{font-size:.8rem;opacity:.75}</style>'
  '<h1>Villager: shh + ha, batch 5 audition</h1><p>Plain audition only (no saving). The picker artifact is where you choose.</p>' + ''.join(rows))
print(out)
