"""Team-colour mask from the blue cloth + a red recolour (preview of runtime tinting).
usage: tint.py in.png out_red.png out_mask.png"""
import sys, numpy as np
from PIL import Image
import colorsys
im=np.asarray(Image.open(sys.argv[1]).convert('RGBA')).astype(np.float32)/255
rgb=im[...,:3];mx=rgb.max(-1);mn=rgb.min(-1);c=mx-mn
r,g,b=rgb[...,0],rgb[...,1],rgb[...,2]
# hue in degrees
h=np.zeros_like(mx);m=c>1e-4
hb=(60*((r-g)/np.maximum(c,1e-4))+240)
h=np.where(m&(mx==b),hb,np.where(m&(mx==r),(60*((g-b)/np.maximum(c,1e-4)))%360,60*((b-r)/np.maximum(c,1e-4))+120))
sat=c/np.maximum(mx,1e-4)
mask=np.clip((sat-0.25)/0.2,0,1)*np.clip(1-np.abs(h-228)/30,0,1)*(im[...,3]>0)
# red: rotate hue of masked pixels to ~2 deg, keep value/saturation (slightly darken like SIDE_C red)
lum=mx
red=np.stack([lum, lum*(1-sat*0.85), lum*(1-sat*0.9)],-1)
out=rgb*(1-mask[...,None])+red*mask[...,None]
Image.fromarray((np.dstack([out,im[...,3]])*255).astype(np.uint8)).save(sys.argv[2])
Image.fromarray((mask*255).astype(np.uint8)).save(sys.argv[3])
print('mask px',int((mask>0.5).sum()))
