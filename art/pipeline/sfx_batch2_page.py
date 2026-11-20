#!/usr/bin/env python3
"""Build the batch-2 picker page: python sfx_batch2_page.py ART_DIR OUT_HTML (ART_DIR = art/source/sfx_batch2)."""
import base64, json, sys
d, out = sys.argv[1], sys.argv[2]
man = json.load(open(d + '/manifest.json'))
LIC = 'derived from Logic Pro Sound Library content (licence check pending)'
for c in man:
    for o in c['options']:
        o['sources'] = [dict(file=p.split('/Library/Application Support/')[-1], licence=LIC, kind='recording') for p in o['sources']]
clips = {o['id']: base64.b64encode(open(f"{d}/clips/{o['id']}.wav", 'rb').read()).decode() for c in man for o in c['options']}
t = open(d + '/picker.tmpl.html').read().replace('/*DATA*/', json.dumps(man)).replace('/*CLIPS*/', json.dumps(clips))
open(out, 'w').write(t); print(out, len(t) // 1024, 'KB')
