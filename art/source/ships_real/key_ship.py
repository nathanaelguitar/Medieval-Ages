"""Key a magenta-background concept image to a padded 1024 RGBA cut-out (TRELLIS input): key_ship.py in.png out.png [preview.png]"""
import sys
import numpy as np
from PIL import Image
im = np.array(Image.open(sys.argv[1]).convert('RGB')).astype(float)
r, g, b = im[..., 0], im[..., 1], im[..., 2]
mag = np.clip(((r + b) / 2 - g - 40) / 120, 0, 1)
a = 1 - np.clip((mag - 0.35) / 0.4, 0, 1)
spill = np.clip(((r + b) / 2 - g) / 255, 0, 1) * (1 - a)
out = im.copy(); out[..., 0] -= spill * 120; out[..., 2] -= spill * 120
I = Image.fromarray(np.dstack([np.clip(out, 0, 255), a * 255]).astype('uint8'), 'RGBA')
bb = I.getbbox(); I = I.crop(bb); s = max(I.size); pad = int(s * 0.08)
C = Image.new('RGBA', (s + 2 * pad, s + 2 * pad), (0, 0, 0, 0))
C.paste(I, ((s - I.size[0]) // 2 + pad, (s - I.size[1]) // 2 + pad)); C = C.resize((1024, 1024), Image.LANCZOS); C.save(sys.argv[2])
if len(sys.argv) > 3:
    bg = Image.new('RGB', C.size, (70, 70, 70)); bg.paste(C, mask=C.split()[3]); bg.save(sys.argv[3])
