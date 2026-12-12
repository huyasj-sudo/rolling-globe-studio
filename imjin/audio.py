import sys, os, subprocess, numpy as np
from scipy.signal import lfilter
sys.argv=[sys.argv[0],'info']
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import imjin as R
SR=48000; N=int(R.END*SR); D=R.HERE
def load(p): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True).stdout,np.float32)
voice=np.zeros(N,np.float32)
for i in range(len(R.WORDS)):
    a=load(f'{D}/tts/{i:02d}.mp3')[:int((R.DUR[i]+0.05)*SR)].copy(); f=int(0.02*SR); a[-f:]*=np.linspace(1,0,f)
    s=int(R.T[i]*SR); voice[s:s+len(a)]+=a[:N-s]
voice*=0.9/np.abs(voice).max()
t=np.arange(N)/SR; rng=np.random.default_rng(5)
# BGM: D minor war drone + taiko-like pulse
chords=[[50,53,57],[46,50,53],[48,52,55],[45,49,52]]  # Dm Bb C A
bar=60/84*4; bgm=np.zeros(N,np.float32)
for ci in range(int(R.END/bar)+2):
    ch=chords[ci%4]; st=ci*bar; seg=(t>=st-0.5)&(t<st+bar+1.0); tt=t[seg]-st
    env=np.clip((tt+0.5)/1.2,0,1)*np.clip((bar+1.0-tt)/1.2,0,1)
    for n in ch+[ch[0]-12]:
        fr=440*2**((n-69)/12)
        bgm[seg]+=env*(np.sin(2*np.pi*fr*tt)+0.35*np.sin(2*np.pi*fr*2*tt+0.4)+0.12*np.sin(2*np.pi*fr*3.02*tt))*0.075
beat=60/84; drum=np.zeros(N,np.float32)
def taiko(L=0.6,f0=70):
    n=int(L*SR); tt=np.arange(n)/SR
    return (np.sin(2*np.pi*(f0+50*np.exp(-tt*25))*tt)*np.exp(-tt*7)+rng.normal(0,0.15,n)*np.exp(-tt*40)).astype(np.float32)
for k in range(int(R.END/beat)):
    st=k*beat
    if st<R.T[1] or st>R.T[10]: continue
    g=0.4 if k%4==0 else (0.22 if k%2==0 else 0.0)
    if R.T[5]<st<R.T[7]: g*=1.6
    if g: s=int(st*SR); x=taiko(); drum[s:s+len(x)]+=x[:N-s]*g
bgm=(bgm+drum)*(0.6+0.4*np.clip((t-R.T[5])/2,0,1))
sfx=np.zeros(N,np.float32)
def add(x,at,g): s=int(at*SR); e=min(N,s+len(x)); sfx[s:e]+=x[:e-s]*g
def whoosh(d=0.9):
    L=int(d*SR); return lfilter([0.08],[1,-0.92],rng.normal(0,1,L)).astype(np.float32)*np.sin(np.pi*np.linspace(0,1,L))**2*0.9
def pop():
    L=int(0.12*SR); tt=np.arange(L)/SR; return (np.sin(2*np.pi*(900-500*tt/0.12)*tt)*np.exp(-tt*40)).astype(np.float32)
def boom(L=1.2):
    n=int(L*SR); tt=np.arange(n)/SR
    return (np.sin(2*np.pi*(40+80*np.exp(-tt*12))*tt)*np.exp(-tt*3.5)+rng.normal(0,0.3,n)*np.exp(-tt*15)).astype(np.float32)
T,WT=R.T,R.WT
for at in [T[5]+0.1, T[6]+0.2, T[7]-0.05, T[8]-0.05, T[9]-0.05, T[10]-0.2]: add(whoosh(),at,0.5)
for at in [R.HOOK, T[1], WT(2,5), WT(3,2), WT(5,6)-0.2, WT(6,2), T[7]+1.2, T[9]]: add(pop(),at,0.35)
for k in range(10): add(boom(0.8), WT(6,3)+k*0.12, 0.25)
add(boom(), WT(6,6), 0.8)
for k in range(6): add(boom(0.5), T[8]+0.7+k*0.38, 0.3)
add(boom(1.6), T[11], 0.6)
env=lfilter([1-0.9995],[1,-0.9995],np.abs(voice)).astype(np.float32); duck=1-0.55*np.clip(env/0.05,0,1)
# Gemini/B-roll clip sound (waves, cannon) under the narration
import json as _j
amb=np.zeros(N,np.float32)
_cj=os.path.join(D,'clips.json')
for c in (_j.load(open(_cj)) if os.path.exists(_cj) else []):
    src=os.path.join(D,c['file'])
    if not os.path.exists(src): continue
    a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-ss',str(c.get('src',0)),'-t',str(c['dur']+0.4),'-i',src,'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True).stdout,np.float32).copy()
    if not len(a): continue
    a=a/max(1e-6,np.abs(a).max())
    fi,fo=int(0.05*SR),int(0.4*SR); a[:fi]*=np.linspace(0,1,fi); a[-fo:]*=np.linspace(1,0,fo)
    s0=int(c['at']*SR); amb[s0:s0+len(a)]+=a[:N-s0]*c.get('audio',0.4)
    add(whoosh(0.7), c['at']+c['dur']-0.35, 0.45)

mix=voice+bgm*0.22*duck+sfx*0.6+amb*(0.5+0.5*duck)
fo=int(1.0*SR); mix[-fo:]*=np.linspace(1,0,fo)
mix=mix/np.abs(mix).max()*0.89
sys.path.insert(0, os.path.dirname(D)); import ambience as AM
mix=AM.soft_limit(mix+AM.cues(D, N, SR)); mix.astype(np.float32).tofile(f'{D}/mix.f32'); print('audio ok', round(len(mix)/SR,2))
