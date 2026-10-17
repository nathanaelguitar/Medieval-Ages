"""Grey-studio matte: flood from the border over near-neutral bright pixels, soft edge, crop.
usage: matte.py in.png out.png [--up N]"""
import sys, numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi
src, dst = sys.argv[1], sys.argv[2]
up = float(sys.argv[sys.argv.index('--up')+1]) if '--up' in sys.argv else 1.0
im = Image.open(src).convert('RGB')
if up != 1: im = im.resize((round(im.width*up), round(im.height*up)), Image.LANCZOS)
a = np.asarray(im).astype(np.float32)
# background model: median of the border, plus a vertical gradient fit
H, W, _ = a.shape
border = np.concatenate([a[:4].reshape(-1,3), a[-4:].reshape(-1,3), a[:, :4].reshape(-1,3), a[:, -4:].reshape(-1,3)])
bg = np.median(border, 0)
chroma = a.max(2) - a.min(2)
lum = a.mean(2)
d = np.abs(a - bg).max(2)
cand = (chroma < float(__import__('os').environ.get('CHR','11'))) & (lum > float(__import__('os').environ.get('LMIN','95')))
def flood(c):
    lab, n = ndi.label(c)
    e = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    return np.isin(lab, e[e > 0])
bright = flood(cand & (lum > bg.mean() - 22))
ys_, xs_ = np.where(~bright)
ymid = ys_.min() + float(__import__('os').environ.get('SHY','0.55')) * (ys_.max() - ys_.min())
low = np.zeros_like(cand); low[int(ymid):] = True
bgmask = bright | flood((cand & low) | bright)
# soft shadow: background pixels darker than bg keep a little alpha as a shadow (dropped here: game draws its own)
fg = ~bgmask
fg = ndi.binary_opening(fg, iterations=1)
fg = ndi.binary_fill_holes(fg) if '--fill' in sys.argv else fg
# keep only big components
lab2, n2 = ndi.label(fg)
if n2:
    sizes = ndi.sum(fg, lab2, range(1, n2+1)); keep = np.isin(lab2, 1 + np.where(sizes > 0.002*fg.size)[0]); fg = keep
alpha = Image.fromarray((fg*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7*max(1,up)))
al = np.asarray(alpha).astype(np.float32)/255
# decontaminate edge colours: un-mix the bg colour from semi-transparent pixels
rgb = a.copy()
m = (al > 0.02) & (al < 0.98)
rgb[m] = np.clip((a[m] - (1-al[m,None])*bg)/al[m,None], 0, 255)
# shadow: bg-connected pixels darker than the backdrop become a soft black shadow
bl = bg.mean()
sh = np.clip((bl - lum)/bl*1.8, 0, 0.55) * bgmask
sh = np.asarray(Image.fromarray((sh*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5*max(1,up)))).astype(np.float32)/255
sh = sh*(1-al)
A = al + sh
rgb = rgb*(al/np.maximum(A,1e-4))[...,None]   # shadow colour = black
al = A
out = np.dstack([rgb, al*255]).astype(np.uint8)
ys, xs = np.where(al > 0.02)
pad = 4
y0, y1, x0, x1 = max(0, ys.min()-pad), min(H, ys.max()+pad+1), max(0, xs.min()-pad), min(W, xs.max()+pad+1)
Image.fromarray(out[y0:y1, x0:x1], 'RGBA').save(dst)
print(dst, x1-x0, y1-y0, 'bg', bg)
