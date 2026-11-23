import array, wave, math, subprocess, json, sys
SR=44100
subprocess.run(['ffmpeg','-v','error','-y','-i','src.wav','-af','highpass=f=90:poles=2','hp.wav'],check=True)
w=wave.open('hp.wav'); x=array.array('h'); x.frombytes(w.readframes(w.getnframes()))
def zc(t, d):  # nearest zero crossing to t seconds within +-8 ms, direction d=+1 rising
    i=int(t*SR); best=None
    for k in range(0,int(.008*SR)):
        for j in (i+k,i-k):
            if 0<j<len(x) and x[j-1]<=0<x[j]: return j
    return i
def seg(a,b,fin=0.012,fout=0.06,gain_db=0.0):
    i,j=zc(a,1),zc(b,1); s=[float(v) for v in x[i:j]]; n=len(s)
    fi,fo=int(fin*SR),int(fout*SR)
    for k in range(fi): s[k]*=0.5-0.5*math.cos(math.pi*k/fi)
    for k in range(fo): s[n-1-k]*=0.5-0.5*math.cos(math.pi*k/fo)
    g=10**(gain_db/20); return [v*g for v in s]
def peak(s): return max(abs(v) for v in s)
def rms(s): return math.sqrt(sum(v*v for v in s)/len(s))
SHH={'S1':(2.27,2.77),'S2':(2.40,2.85),'S3':(2.28,2.63),'S4':(2.30,2.86)}
HA={'H1':(4.28,4.73),'H2':(4.30,4.62),'H3':(0.30,0.75),'H4':(4.40,4.88)}
CAND={'A':('S1','H1',0.09),'B':('S3','H2',0.07),'C':('S4','H3',0.11),'D':('S2','H4',0.08)}
rep={}
for k,(s,h,gap) in CAND.items():
    a=seg(*SHH[s],fout=0.06); b=seg(*HA[h],fout=0.09)
    g=20*math.log10(rms(b)/rms(a))-3.0   # shh sits 3 dB (RMS) below the ha
    a=[v*10**(g/20) for v in a]
    out=a+[0.0]*int(gap*SR)+b
    m=max(abs(v) for v in out); out=[v/m*20000 for v in out]
    o=array.array('h',[int(round(v)) for v in out])
    f=wave.open(f'out/raw_{k}.wav','wb'); f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes(o.tobytes()); f.close()
    rep[k]=dict(shh=s,ha=h,gap_ms=int(gap*1000),dur=round(len(out)/SR,3),shh_dur=round(len(a)/SR,3),ha_dur=round(len(b)/SR,3),shh_gain_db=round(g,1))
json.dump(rep,open('out/rep.json','w'),indent=1); print(json.dumps(rep))
