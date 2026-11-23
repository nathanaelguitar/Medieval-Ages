# Harbor sprite warp (2026-11-22; from art/source/monastery/warp_monastery.py): <name>_clean.png (matte.py + harbor_cleanup.py of gen/<name>.png) -> med_harbor*.png on a 3-tile @2x footprint.
# L/F/R are the pile bases of the three visible corner piles (centre x of the pile foot, lowest pixel minus the foot's half height). The corner piles stand 0.1 tile inside the deck edge,
# so the pile diamond is mapped to 520 px (deck outer edge = 576 = the 3x3 footprint, fp_w as every other building). No earth patch: the piles end in transparency, the game's water shows between them.
# usage: warp_harbor.py in_clean.png out.png Lx Ly Fx Fy Rx Ry
import numpy as np, json, sys
from PIL import Image
src = Image.open(sys.argv[1]); A = np.asarray(src.convert('RGBA')).astype(np.float32).copy()
v = [float(x) for x in sys.argv[3:9]]
L = np.array(v[0:2]); F = np.array(v[2:4]); R = np.array(v[4:6]); B = L + R - F
FPW = 576.0; PD = 520.0   # footprint width (fp_w) / pile-diamond width
dst = {'L': (-PD / 2, 0), 'R': (PD / 2, 0), 'F': (0, PD / 4), 'B': (0, -PD / 4)}
P = {'L': L, 'R': R, 'F': F, 'B': B}
X = np.array([[P[k][0], 1] for k in 'LRFB']); xa = np.linalg.lstsq(X, np.array([dst[k][0] for k in 'LRFB']), rcond=None)[0]
Y = np.array([[P[k][0], P[k][1], 1] for k in 'LRFB']); ya = np.linalg.lstsq(Y, np.array([dst[k][1] for k in 'LRFB']), rcond=None)[0]
a, c = xa; d, e, f = ya
print('a', a, 'e', e, 'ysq', e / a, 'd', d)
M = np.array([[a, 0, c], [d, e, f], [0, 0, 1]])
H, W = A.shape[:2]
cs = np.array([[0, 0, 1], [W, 0, 1], [0, H, 1], [W, H, 1]]).T
o = M @ cs; x0, y0 = o[0].min(), o[1].min(); x1, y1 = o[0].max(), o[1].max()
T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]]) @ M
ow, oh = int(np.ceil(x1 - x0)), int(np.ceil(y1 - y0)); Ti = np.linalg.inv(T)
pm = A.copy(); pm[..., :3] *= pm[..., 3:] / 255
chans = [Image.fromarray(pm[..., i]).transform((ow, oh), Image.AFFINE, tuple(Ti[:2].flatten()), Image.BICUBIC) for i in range(4)]
out = np.stack([np.asarray(ch) for ch in chans], -1)
al = np.clip(out[..., 3], 0, 255); rgb = np.where(al[..., None] > 0.5, out[..., :3] / np.maximum(al[..., None], 1e-3) * 255, 0)
img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), al]).astype(np.uint8), 'RGBA')
bb = img.getbbox(); img = img.crop(bb)
ctr = T @ np.array([*(L + R) / 2, 1]); fp_cx = ctr[0] - bb[0]; fp_cy = ctr[1] - bb[1]
img.save(sys.argv[2])
man = {"file": sys.argv[2].split('/')[-1], "fp_cx": round(float(fp_cx), 2), "fp_cy": round(float(fp_cy), 2), "fp_w": FPW, "w": img.width, "h": img.height}
json.dump(man, open(sys.argv[2].replace('.png', '.json'), 'w'), indent=1); print(man)
