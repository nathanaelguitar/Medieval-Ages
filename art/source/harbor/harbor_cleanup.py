# Harbor matte cleanup (2026-11-22): matte.py leaves enclosed pockets of the studio grey (under the deck between braces, inside the crane's jib triangle) opaque,
# because it floods only from the image border. Make every compact, flat, background-coloured pocket transparent so the game's water shows between the piles.
# usage: harbor_cleanup.py in_matte.png out.png [x0,y0,x1,y1]   (the optional fractional rectangle is PROTECTED: grey-ish masonry there is never cleared; med_harbor's stone base needs [0.04,0.36,0.30,0.56])
import sys, numpy as np
from PIL import Image
from scipy import ndimage as ndi
A = np.asarray(Image.open(sys.argv[1]).convert('RGBA')).astype(np.float32)
rgb, al = A[..., :3], A[..., 3]
bg = np.array([188., 187., 187.])
chroma = rgb.max(2) - rgb.min(2)
cand = (al > 200) & (chroma < 12) & (np.abs(rgb.mean(2) - bg.mean()) < 38)
# grow a little so the dark rim of the pocket goes too
H, W = al.shape
PROT = [float(v) for v in sys.argv[3].split(',')] if len(sys.argv) > 3 else None
lab, n = ndi.label(cand)
kill = np.zeros_like(cand)
for i in range(1, n + 1):
    m = lab == i
    a = int(m.sum())
    if a < 60: continue
    sd = rgb[m].mean(1).std()
    if sd < 14 and a < 60000:
        if PROT is not None:
            ys, xs = np.where(m)
            if PROT[0] * W <= xs.mean() <= PROT[2] * W and PROT[1] * H <= ys.mean() <= PROT[3] * H: continue
        kill |= m
kill = ndi.binary_dilation(kill, iterations=2) & (al > 0)
# keep dark pixels (real timber) that the dilation grazed: only clear pixels that are still grey-ish
grey = (chroma < 22) & (rgb.mean(2) > 95)
kill &= grey | ndi.binary_dilation(kill, iterations=0)
A[..., 3] = np.where(kill, 0, al)
A[..., :3] = np.where(kill[..., None], 0, A[..., :3])
Image.fromarray(A.astype(np.uint8)).save(sys.argv[2]); print('cleared px', int(kill.sum()), 'comps', n)
