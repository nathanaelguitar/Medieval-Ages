import sys,subprocess,glob,os,numpy as np
def load(p):
    r=subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar','24000','-f','f32le','-'],capture_output=True)
    return np.frombuffer(r.stdout,dtype=np.float32)
for p in sys.argv[1:]:
    x=load(p)
    if len(x)<100: print(p,'empty');continue
    pk=np.abs(x).max(); act=np.where(np.abs(x)>pk*0.03)[0]
    dur=(act[-1]-act[0])/24000 if len(act) else 0
    X=np.abs(np.fft.rfft(x*np.hanning(len(x))))**2; f=np.fft.rfftfreq(len(x),1/24000)
    hi=X[f>6000].sum()/X.sum(); cen=(f*X).sum()/X.sum()
    print(f"{os.path.relpath(p,'/tmp/sfx_batch1/dl'):70s} dur={len(x)/24000:6.2f} act={dur:5.2f} pk={pk:.2f} hi6k={hi*100:5.1f}% cen={cen:6.0f}")
