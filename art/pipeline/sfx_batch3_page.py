#!/usr/bin/env python3
"""Build the batch-3 picker page: python sfx_batch3_page.py ART_DIR OUT_HTML (ART_DIR = art/source/sfx_batch3)."""
import base64, json, sys
d, out = sys.argv[1], sys.argv[2]
man = json.load(open(d + '/manifest.json'))
clips = {o['id']: base64.b64encode(open(f"{d}/clips/{o['id']}.wav", 'rb').read()).decode() for c in man for o in c['options']}
t = open(d + '/picker.tmpl.html').read().replace('/*DATA*/', json.dumps(man)).replace('/*CLIPS*/', json.dumps(clips))
open(out, 'w').write(t); print(out, len(t) // 1024, 'KB')
