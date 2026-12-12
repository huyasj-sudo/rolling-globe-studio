import sys, os, subprocess, numpy as np
sys.argv=[sys.argv[0],'info']; import render as R
R.setup()
SR=48000; N=int(R.END*SR); W=R.W_DIR
def load(p):
    raw=subprocess.run(['ffmpeg','-v','error','-i',p,'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True).stdout
    return np.frombuffer(raw,np.float32)
voice=np.zeros(N,np.float32)
for i in range(len(R.WORDS)):
    a=load(f'{W}/tts/{i:02d}.mp3')[:int((R.DUR[i]+0.05)*SR)].copy()
    f=int(0.02*SR); a[-f:]*=np.linspace(1,0,f)
    s=int(R.T[i]*SR); voice[s:s+len(a)]+=a[:N-s]
voice*=0.9/np.abs(voice).max()
t=np.arange(N)/SR; rng=np.random.default_rng(3)
def lp(x,a):  # one-pole lowpass
    from scipy.signal import lfilter
    return lfilter([1-a],[1,-a],x).astype(np.float32)
# --- BGM: dark ambient pad + pulse ---
chords=[[57,60,64],[53,57,60],[48,52,55],[55,59,62]]  # Am F C G
bar=60/88*4; bgm=np.zeros(N,np.float32)
for ci in range(int(R.END/bar)+2):
    ch=chords[ci%4]; st=ci*bar
    seg=(t>=st-0.5)&(t<st+bar+1.0); tt=t[seg]-st
    env=np.clip((tt+0.5)/1.2,0,1)*np.clip((bar+1.0-tt)/1.2,0,1)
    for n in ch+[ch[0]-12]:
        fr=440*2**((n-69)/12)
        bgm[seg]+=env*(np.sin(2*np.pi*fr*tt)+0.3*np.sin(2*np.pi*fr*2*tt+0.3)+0.15*np.sin(2*np.pi*fr*3.01*tt))*0.08
beat=60/88; pulse=np.zeros(N,np.float32)
for k in range(int(R.END/beat)):
    st=k*beat
    if st<R.T[1] or st>R.END-1.0: continue
    s=int(st*SR); L=int(0.35*SR); tt=np.arange(L)/SR
    pulse[s:s+L]+=(np.sin(2*np.pi*(55+60*np.exp(-tt*30))*tt)*np.exp(-tt*9))[:N-s]*0.35
bgm=bgm+pulse
# lift intensity in final section
gain=0.55+0.45*np.clip((t-R.T[8])/3,0,1)
bgm*=gain
# --- SFX ---
sfx=np.zeros(N,np.float32)
def add(x,at,g):
    s=int(at*SR); e=min(N,s+len(x)); sfx[s:e]+=x[:e-s]*g
def whoosh(d=0.9):
    L=int(d*SR); n=rng.normal(0,1,L).astype(np.float32); tt=np.linspace(0,1,L)
    env=np.sin(np.pi*tt)**2
    out=np.zeros(L,np.float32); y=0; 
    a=0.97-0.25*np.sin(np.pi*tt)  # sweep brightness
    from scipy.signal import lfilter
    out=lfilter([0.08],[1,-0.92],n).astype(np.float32)
    return out*env*0.9
def pop():
    L=int(0.12*SR); tt=np.arange(L)/SR
    return (np.sin(2*np.pi*(900-500*tt/0.12)*tt)*np.exp(-tt*40)).astype(np.float32)
def boom():
    L=int(1.2*SR); tt=np.arange(L)/SR
    return (np.sin(2*np.pi*(40+80*np.exp(-tt*12))*tt)*np.exp(-tt*3.5)+rng.normal(0,0.3,L)*np.exp(-tt*15)).astype(np.float32)
def thump():
    L=int(0.3*SR); tt=np.arange(L)/SR
    return (np.sin(2*np.pi*(50+40*np.exp(-tt*25))*tt)*np.exp(-tt*14)).astype(np.float32)
WT=R.WT; T=R.T
for at in [WT(0,3)-0.15, T[2]-0.1, T[3]-0.1, T[5]-0.1, T[7]-0.05, T[8]-0.05, T[10]-0.1]:
    add(whoosh(),at,0.5)
for at in [WT(0,2)-0.1, WT(2,9)-0.3, WT(4,5), WT(6,4), WT(11,4)]+[WT(8,min(w,len(R.WORDS[8]['words'])-1))-0.05 for w in (0,3,4,5,7)]:
    add(pop(),at,0.35)
add(boom(), T[9]+0.5+1.05, 0.7)
k=T[11]
while k<R.END-0.5:
    add(thump(),k,0.6); add(thump(),k+0.22,0.4); k+=0.8
# sidechain duck BGM under voice
env=np.abs(voice); env=lp(env,0.9995); duck=1-0.55*np.clip(env/0.05,0,1)
mix=voice*1.0+bgm*0.22*duck+sfx*0.6
fo=int(0.8*SR); mix[-fo:]*=np.linspace(1,0,fo)
mix=mix/np.abs(mix).max()*0.89
mix.astype(np.float32).tofile(f'{W}/mix.f32')
print('ok',len(mix)/SR)
