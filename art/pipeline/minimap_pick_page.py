#!/usr/bin/env python3
"""Build the minimap options picker (Artifact page): python minimap_pick_page.py OUT_DIR.

Decodes the baked world (ios/WebGame/world_inline.js, same format as world_decode.js: zlib layers, elev delta-x),
downsamples 2x2 cells to one pixel and embeds a terrain+hillshade+region-border PNG, a region-id PNG and the
settlement list into art/source/minimap_pick/picker.tmpl.html -> OUT_DIR/index.html. Stdlib only.
"""
import base64, json, math, re, struct, sys, zlib
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
tmpl = root / 'art/source/minimap_pick/picker.tmpl.html'

src = (root / 'ios/WebGame/world_inline.js').read_text()
o = json.loads(src[src.index('=') + 1:].rstrip().rstrip(';'))
man = o['manifest']; W, H = man['grid']['width'], man['grid']['height']
b = lambda s: base64.b64decode(s)
terrain = zlib.decompress(b(o['layers']['terrain'])); region = zlib.decompress(b(o['layers']['region']))
el = bytearray(zlib.decompress(b(o['layers']['elev'])))
for y in range(H):
    r = y * W
    for x in range(1, W): el[r + x] = (el[r + x] + el[r + x - 1]) & 255
assert len(terrain) == W * H

w2, h2 = W // 2, H // 2
COL = {0: (24, 44, 58), 1: (36, 66, 82), 2: (44, 84, 104), 3: (124, 148, 84), 4: (62, 98, 58),
       5: (142, 138, 88), 6: (130, 116, 98), 7: (216, 222, 226)}
T = [[0] * w2 for _ in range(h2)]; E = [[0.0] * w2 for _ in range(h2)]; R = [[0] * w2 for _ in range(h2)]
for y in range(h2):
    for x in range(w2):
        cnt = {}; es = 0; rc = {}
        for dy in (0, 1):
            for dx in (0, 1):
                i = (2 * y + dy) * W + 2 * x + dx
                cnt[terrain[i]] = cnt.get(terrain[i], 0) + 1; es += el[i]; rc[region[i]] = rc.get(region[i], 0) + 1
        t = max(cnt, key=lambda k: (cnt[k], k >= 3)); T[y][x] = t; E[y][x] = es / 4
        # a pixel with any land is land for region purposes
        R[y][x] = max(rc, key=lambda k: rc[k])

rows = []
for y in range(h2):
    row = bytearray()
    for x in range(w2):
        t = T[y][x]; c = list(COL[t])
        if t >= 3:
            e = lambda xx, yy: E[min(h2 - 1, max(0, yy))][min(w2 - 1, max(0, xx))]
            sh = (e(x - 1, y - 1) - e(x + 1, y + 1)) * 0.55 + (E[y][x] - 60) * 0.18
            f = 1 + max(-0.35, min(0.35, sh / 90))
            c = [max(0, min(255, int(v * f))) for v in c]
            rid = R[y][x]
            nb = [R[min(h2 - 1, y + 1)][x], R[y][min(w2 - 1, x + 1)]]
            if rid and any(n != rid and n != 0 and T[min(h2 - 1, y + 1)][x] >= 3 for n in nb[:1]) or \
               rid and nb[1] != rid and nb[1] != 0 and T[y][min(w2 - 1, x + 1)] >= 3:
                c = [int(v * 0.55 + g * 0.45) for v, g in zip(c, (201, 162, 74))]
        row += bytes(c)
    rows.append(bytes(row))

def png(w, h, rows, ctype, bpp):
    raw = b''.join(b'\x00' + r for r in rows)
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, ctype, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw, 9)) + ch(b'IEND', b'')

terr_png = png(w2, h2, rows, 2, 3)
reg_png = png(w2, h2, [bytes(r) for r in R], 0, 1)
data = {
    'w': w2, 'h': h2,
    'terrain': 'data:image/png;base64,' + base64.b64encode(terr_png).decode(),
    'region': 'data:image/png;base64,' + base64.b64encode(reg_png).decode(),
    'regions': [{'id': r['id'], 'name': r['name'], 'color': r['color']} for r in man['regions']],
    # t: 1 capital .. 4 small; keep towns up to t3 plus the two start sites
    'cities': [{'id': n['id'], 'n': n['n'], 'x': round(n['x'] / 2, 1), 'y': round(n['y'] / 2, 1), 't': n['t'], 'port': n['port']}
               for n in o['nodes']['nodes'] if n['t'] <= 3 or n['id'] in ('sc-stirling',)],
    'cell_km': man['grid']['cell_km'] * 2,
}
html = tmpl.read_text().replace('/*DATA*/', json.dumps(data, ensure_ascii=False, separators=(',', ':')))
(out / 'index.html').write_text(html)
print('wrote', out / 'index.html', len(html), 'bytes;', len(data['cities']), 'cities; map', w2, 'x', h2)
