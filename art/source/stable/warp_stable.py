# Stable sprite warp (2026-10-18, from art/source/castle_age/tools/warp.py): stable_matte.png (matte.py output of gen/stable_view.png) -> med_stable.png on a 3-tile @2x footprint (fp_w 576, as med_barracks). L/F/R are the earth-patch corners read off the image.
import numpy as np, json, sys
from PIL import Image, ImageFilter
src=Image.open('stable_matte.png'); A=np.asarray(src).astype(np.float32).copy()
# the matte's opening step eats the thin flag pole (the flag floated): put the pole's own pixels back from the source
S=np.asarray(Image.open('gen/stable_view.png').convert('RGB')).astype(np.float32)
for y in range(126,252):
    for x in range(252,266):
        if np.abs(S[y,x]-172).max()>28: A[y-29,x,:3]=S[y,x]; A[y-29,x,3]=255
L=np.array([6,539.]);F=np.array([553,913.]);R=np.array([1018,603.]);B=L+R-F   # image corners (6,568) (553,942) (1018,632) less the matte crop (dy 29)
FPW=576.0
dst={'L':(-FPW/2,0),'R':(FPW/2,0),'F':(0,FPW/4),'B':(0,-FPW/4)}
P={'L':L,'R':R,'F':F,'B':B}
# x' = a x + c
X=np.array([[P[k][0],1] for k in 'LRFB']);xa=np.linalg.lstsq(X,np.array([dst[k][0] for k in 'LRFB']),rcond=None)[0]
Y=np.array([[P[k][0],P[k][1],1] for k in 'LRFB']);ya=np.linalg.lstsq(Y,np.array([dst[k][1] for k in 'LRFB']),rcond=None)[0]
a,c=xa;d,e,f=ya
ysq=e/a
print('a',a,'e',e,'ysq',ysq,'d',d)
mode=sys.argv[1] if len(sys.argv)>1 else 'blend'
if mode=='blend' and not (0.8<ysq<1.25):
    e2=a*np.sqrt(ysq)
    # keep the ground centre fixed: refit f so diamond centre maps to 0 and keep shear d
    ctr=(L+R)/2
    f=-(d*ctr[0]+e2*ctr[1]); e=e2
print('final e',e,'vertical factor vs x',e/a)
M=np.array([[a,0,c],[d,e,f],[0,0,1]])
# output canvas
H,W=A.shape[:2]
cs=np.array([[0,0,1],[W,0,1],[0,H,1],[W,H,1]]).T
o=M@cs; x0,y0=o[0].min(),o[1].min(); x1,y1=o[0].max(),o[1].max()
T=np.array([[1,0,-x0],[0,1,-y0],[0,0,1]])@M
ow,oh=int(np.ceil(x1-x0)),int(np.ceil(y1-y0))
Ti=np.linalg.inv(T)
# premultiplied warp
pm=A.copy();pm[...,:3]*=pm[...,3:]/255
im=Image.fromarray(np.uint8(0)+np.zeros((1,1),np.uint8))
chans=[Image.fromarray(pm[...,i]).transform((ow,oh),Image.AFFINE,tuple(Ti[:2].flatten()),Image.BICUBIC) for i in range(4)]
out=np.stack([np.asarray(ch) for ch in chans],-1)
al=np.clip(out[...,3],0,255);rgb=np.where(al[...,None]>0.5,out[...,:3]/np.maximum(al[...,None],1e-3)*255,0)
res=np.dstack([np.clip(rgb,0,255),al]).astype(np.uint8)
img=Image.fromarray(res,'RGBA')
bb=img.getbbox();img=img.crop(bb)
ctr=T@np.array([*(L+R)/2,1]);fp_cx=ctr[0]-bb[0];fp_cy=ctr[1]-bb[1]
# soften the dirt patch's outer edge
a_=np.asarray(img).copy();alpha=Image.fromarray(a_[...,3]).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(3))
soft=np.minimum(a_[...,3],np.asarray(alpha));y_top=int(fp_cy-FPW/4-12)   # soften only the earth patch's band: the erosion ate the flag pole
a_[y_top:,:,3]=soft[y_top:];img=Image.fromarray(a_)
img.save('med_stable.png')
man={"file":"med_stable.png","fp_cx":round(float(fp_cx),2),"fp_cy":round(float(fp_cy),2),"fp_w":FPW,"w":img.width,"h":img.height}
json.dump(man,open('med_stable.json','w'),indent=1);print(man)
