"""song.json -> audio.wav + timeline.json.  TTS=espeak|piper  PIPER_MODEL=/path/vi.onnx
Hát: tổng hợp từng tiếng, rồi dùng vocoder WORLD đặt lại cao độ theo nốt."""
import json,os,re,subprocess,sys,tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf, pyworld as pw, mido
from scipy.signal import resample_poly
R=44100; FP=5.0
d=sys.argv[1]; song=json.load(open(f"{d}/song.json")); B=60/song["bpm"]; TTS=os.getenv("TTS","espeak")
NM={'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}
midi=lambda n:NM[n[0]]+12*(int(n[1])+1); hz=lambda m:440*2**((m-69)/12)
VO=dict(na=(275,1.10),bong=(205,1.0),sau=(380,1.22),trang=(140,.93)); SOFT=song.get("soft",False)   # (cao độ TB Hz, độ co giãn formant)
_v=None
def tts(text,rate=1.0):
    global _v
    if TTS=="piper":
        from piper_tts import PiperVoice,SynthesisConfig
        _v=_v or PiperVoice.load(os.environ["PIPER_MODEL"],include_alignments=True)
        x=np.concatenate([c.audio_float_array for c in _v.synthesize(text,SynthesisConfig(length_scale=1/rate,noise_scale=.4,noise_w_scale=.4))]); r=_v.config.sample_rate
    else:
        f=tempfile.mktemp(".wav"); subprocess.run(["espeak-ng","-v","vi","-s",str(int(150*rate)),"-w",f,text],check=True); x,r=sf.read(f); os.remove(f)
    x=resample_poly(x,R//100,r//100).astype(float); i=np.where(abs(x)>.012*abs(x).max())[0]
    return x[max(0,i[0]-400):i[-1]+800]
def ana(x):
    f,t=pw.harvest(x,R,f0_floor=70,f0_ceil=500,frame_period=FP); return f,pw.cheaptrick(x,f,t,R),pw.d4c(x,f,t,R)
def warp(sp,k):
    n=sp.shape[1]; src=np.arange(n)/k; i=np.minimum(src.astype(int),n-1); w=np.clip(src-i,0,1); j=np.minimum(i+1,n-1); return sp[:,i]*(1-w)+sp[:,j]*w
def syn(f,sp,ap): return pw.synthesize(f,np.ascontiguousarray(sp),np.ascontiguousarray(ap),R,FP)
def speak(who,text,rate=1.0):
    f,sp,ap=ana(tts(text,rate)); m,k=VO[who]; v=f>0; g=np.exp(np.log(f[v]).mean())
    f2=f.copy(); f2[v]=m*(f[v]/g)**1.15
    y=syn(f2,np.where((f>0)[:,None],warp(sp,k),sp),ap); return y/np.sqrt((y**2).mean())*.12
def line_words(text):
    """Piper: đọc cả câu rồi cắt theo mốc âm vị -> [(f,sp,ap,khung bắt đầu vần)] cho từng tiếng"""
    global _v
    from piper_tts import PiperVoice,SynthesisConfig
    _v=_v or PiperVoice.load(os.environ["PIPER_MODEL"],include_alignments=True)
    x=[];segs=[];pos=0;cur=None
    for c in _v.synthesize(text,SynthesisConfig(length_scale=1.35,noise_scale=.3,noise_w_scale=.2),include_alignments=True):
        sr=c.sample_rate; x.append(c.audio_float_array)
        for q in c.phoneme_alignments:
            e=pos+q.num_samples
            if q.phoneme in " ,.!?;:_^$": cur=None
            else:
                if cur is None: cur=[pos,e,None]; segs.append(cur)
                if q.phoneme=="ˈ" and cur[2] is None: cur[2]=pos
                cur[1]=e
            pos=e
        cur=None
    x=resample_poly(np.concatenate(x),R//100,sr//100).astype(float); f,sp,ap=ana(x); k=1000/FP/sr; out=[]
    for a,b,nu in segs:
        i,j=int(a*k),min(len(f),int(np.ceil(b*k))); out.append((f[i:j],sp[i:j],ap[i:j],int(((nu or a)-a)*k)))
    return out
def sing(word,dur,m,prev,pre=None):
    if pre is None: f,sp,ap=ana(tts(word)); nu=0
    else: f,sp,ap,nu=pre
    n=int(dur*1000/FP); L=len(f); v=np.where(f>0)[0]
    a,b=(v[0],v[-1]) if len(v)>4 else (L//5,L*4//5)
    if pre is not None: a=min(max(a,nu),b-6) if b-6>nu else a
    on=min(a,int(170/FP)); s0=a-on; tail=min(L-1-b,int(90/FP)); body=max(8,n-on-tail)
    head=min(int(.35*(b-a)),body//3)              # giữ nguyên phụ âm/đầu vần, chỉ kéo giãn nguyên âm
    idx=np.r_[np.arange(s0,a+head),np.linspace(a+head,b,body-head),np.arange(b+1,b+1+tail)]
    i=np.clip(np.round(idx).astype(int),0,L-1); t=np.arange(len(i))*FP/1000
    e=np.exp(-np.maximum(0,t-on*FP/1000)/.045); p=m+(np.clip((prev or m)-m,-4,4))*e*.6
    p=p+np.clip((t-.3)/.25,0,1)*.25*np.sin(2*np.pi*5.4*t)
    ton=12*np.log2(np.where(f>0,f,1)/np.median(f[v]) if len(v) else np.ones(L)); ton=np.clip(np.where(f>0,ton,0),-3,3)[i]
    p=p+ton*.35*np.exp(-t/.3)                     # chút dáng thanh điệu để nghe rõ lời
    f2=np.where((f[i]>0)|((np.arange(len(i))>=on)&(np.arange(len(i))<on+body)),hz(p),0)
    y=syn(f2,np.where((f[i]>0)[:,None],warp(sp[i],1.08),sp[i]),np.clip(ap[i],0,1)); y=y/(np.sqrt((y**2).mean())+1e-9)*.13
    k=int(.012*R); y[:k]*=np.linspace(0,1,k); y[-k*3:]*=np.linspace(1,0,k*3); return y,on*FP/1000
# --- timeline
cache={}; t=0; secs=[]; words=[]; talks=[]; jobs=[]
for s in song["sections"]:
    bars=s.get("bars",8); L=bars*4*B; secs.append(dict(id=s["id"],scene=s["scene"],type=s["type"],start=t,end=t+L))
    if s["type"]=="song":
        pv=None
        for li,l in enumerate(s["lines"]):
            ws=l["text"].split(); T=t+li*8*B; du=[1,1,2,1,1,2] if len(ws)==6 else [1,1,1,1,1,1,2]; row=[]
            assert len(ws)==len(l["notes"])==len(du),l
            pre=cache.setdefault(l["text"],line_words(l["text"]) if l["text"] not in cache else None) if TTS=="piper" else [None]*len(ws)
            assert len(pre)==len(ws),(l["text"],len(pre))
            for w,nn,q,pr in zip(ws,l["notes"],du,pre):
                m=midi(nn)+s.get("shift",0); jobs.append((T,re.sub(r"[^\w]","",w),q*B*(.96 if q==1 else .86),m,pv,pr)); pv=m
                row.append(dict(w=w,start=T,end=T+q*B)); T+=q*B
            words.append(dict(section=s["id"],words=row,start=row[0]["start"],end=t+(li+1)*8*B))
    t+=L
N=int((t+.0)*R); vox=np.zeros(N+R)
def put(b,y,at):
    i=max(0,int(at*R)); y=y[:len(b)-i]; b[i:i+len(y)]+=y
with ThreadPoolExecutor(4 if TTS=="espeak" else 1) as ex:
    for (T,*_),(y,on) in zip(jobs,ex.map(lambda j:sing(*j[1:]),jobs)): put(vox,y*next((s.get("quiet",.92 if SOFT else 1) for s,c in zip(song["sections"],secs) if c["start"]<=T<c["end"]),1),T-on)
for s,sc in zip(song["sections"],secs):
    if s["type"]!="talk": continue
    rate=.8 if TTS=="piper" else 1.0
    while True:
        ys=[speak(l["who"],l["text"],rate) for l in s["lines"]]; tot=sum(map(len,ys))/R; room=sc["end"]-sc["start"]-1.0
        if tot+.25*(len(ys)-1)<=room or rate>1.6: break
        rate*=max(1.05,(tot+.5)/room)
    gap=min(1.2,(room-tot)/max(1,len(ys))); T=sc["start"]+.5
    for l,y in zip(s["lines"],ys):
        put(vox,y,T); talks.append(dict(who=l["who"],text=l["text"],start=T,end=T+len(y)/R)); T+=len(y)/R+gap
    print(s["id"],"nói",round(tot,1),"s  tốc độ x",round(rate,2))
shouts=[]; fx=np.zeros(N+R*2); rg=np.random.default_rng(1)
for s,sc in zip(song["sections"],secs):
    for h in s.get("shouts",[]):
        y=speak(h["who"],h["text"],.9 if TTS=="piper" else 1)*(.7 if h.get("quiet") else 1); T=sc["start"]+h["beat"]*B; put(vox,y,T)
        shouts.append(dict(who=h["who"],text=h["text"],start=T,end=T+len(y)/R,quiet=h.get("quiet",False)))
# --- hiệu ứng âm thanh tự tạo
def swp(f0,f1,du,dec,wob=0,wr=0):
    t_=np.arange(int(du*R))/R; f=f0*(f1/f0)**(t_/du)*(1+wob*np.sin(2*np.pi*wr*t_)*np.exp(-t_*4)); return np.sin(2*np.pi*np.cumsum(f)/R)*np.exp(-t_/dec)*np.minimum(1,t_/.004)*np.minimum(1,(du-t_)/.01)
def whoosh():
    q=rg.standard_normal(int(.45*R)); q=np.convolve(q,np.ones(9)/9,'same'); return q*np.sin(np.linspace(0,np.pi,len(q)))**2
FX=dict(boing=lambda:swp(190,330,.5,.18,.35,13)*.16,pop=lambda:swp(420,1300,.09,.05)*.2,whoosh=lambda:whoosh()*.13,up=lambda:swp(420,1500,.7,1.2,.03,7)*.07,down=lambda:swp(1500,300,.8,1.2,.03,7)*.08,drum=lambda:swp(130,58,.35,.12)*.3,ding=lambda:(swp(2093,2093,.8,.25)+swp(3136,3136,.8,.2)+swp(4186,4186,.8,.15))*.04)
def sfx(k,at): put(fx,FX[k](),max(0,at))
for l in talks:
    if SOFT: sfx("ding",l["start"]-.3)
    elif l["who"]=="sau": sfx("boing",l["start"]-.35)
    elif l["start"]>5: sfx("pop",l["start"]-.2)
for s,sc in zip(song["sections"],secs):
    if sc["start"]>0 and not SOFT: sfx("whoosh",sc["start"]-.22)
    if s["scene"] in("mirror","show2","power3","clean4"):
        for b in(16,20,24): sfx("ding",sc["start"]+b*B)
    if s["scene"]=="brush": sfx("up",sc["start"]+24*B)
    if s["scene"]=="count": sfx("down",sc["end"]-1.3)
    if s["scene"] in("tidy4","shelf4"):
        for b in range(2,32,4): sfx("pop",sc["start"]+b*B)
    if s["scene"]=="hook3":
        for b in range(0,12): sfx("drum",sc["start"]+b*B); sfx("drum",sc["start"]+(b+.5)*B) if b%4==3 else None
    if s["scene"]=="dance":
        for b in(8,10,12,14): sfx("up",sc["start"]+b*B)
        sfx("boing",sc["start"]+23*B)
    if s["scene"]=="end": sfx("boing",sc["start"]+.3*B)
# --- hoà âm MIDI
CHD=dict(C=[48,52,55],F=[53,57,60],G=[55,59,62],Am=[57,60,64]); mf=mido.MidiFile(ticks_per_beat=480); ev=[]
def note(ch,m,at,du,ve): ev.extend([(at,1,mido.Message('note_on',channel=ch,note=m,velocity=ve)),(at+du,0,mido.Message('note_off',channel=ch,note=m))])
PR={0:24,1:32,2:9,3:45,4:48,5:61,6:13,7:46,8:10}; b0=0
for s in song["sections"]:
    bars=s.get("bars",8); sg=s["type"]=="song"; ck=s.get("chords") or ("C F G C".split()*2 if s["type"]=="talk" else ["F","C"]); dn=s["type"]=="dance"; full=s["id"].startswith("dk") or dn; sg=sg or dn; sh=s.get("shift",0)
    for b in range(bars):
        c=[x+sh for x in CHD[ck[b]]]; o=b0+b*4
        if SOFT:                                   # hát ru: đàn hạc rải, dàn dây, hộp nhạc, không trống
            for k,x in enumerate([0,1,2,3,4,3,2,1]): note(7,(c+[c[0]+12,c[1]+12])[x],o+k*.5,.9,58 if k==0 else 44)
            for x in c: note(4,x+12,o,3.95,34)
            note(1,c[0]-12,o,3.6,44)
            if not sg and b%2==0:
                for k,x in enumerate([2,1,0]): note(8,c[x]+24,o+k,1.2,46)
            continue
        for q in range(4):
            if sg:
                note(1,c[0]-12 if q%2==0 else c[2]-24+(12 if c[2]<60 else 0),o+q,.8,88)
                for h in(0,.5):
                    for x in c: note(0,x+12,o+q+h,.35,62 if h else 50)
                note(9,42,o+q,.2,48);note(9,42,o+q+.5,.2,60); note(9,36 if q%2==0 else 38,o+q,.2,84)
                if full and q%2: note(9,39,o+q,.2,92)
                for h in range(4): note(9,54 if h%2==0 else 70,o+q+h*.25,.1,52 if h==2 else 34)
                if full and q%2==0:
                    for x in c: note(5,x+12,o+q+.5,.22,74)
            else:
                note(3,c[[0,1,2,1][q]]+12,o+q,.3,62); note(3,c[[2,2,1,2][q]]+12,o+q+.5,.3,50); note(9,42,o+q+.5,.1,40)
                if q%2: note(9,37,o+q,.1,44)
                if q==0: note(1,c[0]-12,o,.9,55)
        if full:
            for x in c: note(4,x+12,o,3.9,42)
    if dn:
        for b in range(8):
            c=CHD[ck[b]]; rf=[0,1,2,1,3,2,1,2] if b%2==0 else [3,2,3,2,1,None,0,None]; pc=c+[c[0]+12]
            for k,x in enumerate(rf):
                if x is not None: note(6,pc[x]+24,b0+b*4+k*.5,.4,88); note(2,pc[x]+24,b0+b*4+k*.5,.4,50)
    if sg:
        for li,l in enumerate(s["lines"]):
            du=[1,1,2,1,1,2] if len(l["notes"])==6 else [1]*6+[2]; o=b0+li*8
            for nn,q in zip(l["notes"],du): note(8 if SOFT else 2,midi(nn)+12+sh,o,q*.9,60 if full else 44); o+=q
        for k in range(0 if SOFT else 4): note(9,[48,47,45,49][k],b0+bars*4-1+k*.25,.2,78)
    b0+=bars*4
tr=mido.MidiTrack(); mf.tracks.append(tr); tr.append(mido.MetaMessage('set_tempo',tempo=mido.bpm2tempo(song["bpm"])))
for ch,p in PR.items(): tr.append(mido.Message('program_change',channel=ch,program=p))
last=0
for at,_,m in sorted(ev,key=lambda e:(e[0],e[1])): k=round(at*480); tr.append(m.copy(time=k-last)); last=k
with tempfile.TemporaryDirectory() as td:
    mf.save(td+"/a.mid"); subprocess.run(["fluidsynth","-ni","-q","-g","0.6","-r",str(R),"-F",td+"/a.wav","/usr/share/sounds/sf2/FluidR3_GM.sf2",td+"/a.mid"],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); mus,_=sf.read(td+"/a.wav")
mus=mus[:N]; mus=np.pad(mus,((0,N-len(mus)),(0,0))); vox=vox[:N]
g=np.ones(N)
for s in secs:
    if s["type"]=="talk": g[int(s["start"]*R):int(s["end"]*R)]=.75
k=int(.1*R); g=np.convolve(np.pad(g,k,mode='edge'),np.ones(k)/k,'same')[k:-k]
mrms=np.sqrt((mus**2).mean()); mus=mus/mrms*.055*g[:,None]
wet=np.zeros(N)
for ms,a in((37,.16),(71,.11),(113,.07)): q=int(ms*R/1000); wet[q:]+=vox[:-q]*a
if os.getenv("VOX"): sf.write(os.environ["VOX"],vox/abs(vox).max()*.8,R)
mix=mus+(vox+wet+fx[:N])[:,None]; mix=np.tanh(mix*1.5)/1.5; fade=int((3.0 if SOFT else 1.0)*R); mix[-fade:]*=np.linspace(1,0,fade)[:,None]; mix*=.89/abs(mix).max()
sf.write(f"{d}/audio.wav",mix,R); sf.write(f"{d}/nhac-nen.wav",mus/abs(mus).max()*.8,R)
fps=24; n=int(t*fps); h=R//fps; env=[float(np.sqrt((vox[int(i*R/fps):int(i*R/fps)+h]**2).mean())) for i in range(n)]; mx=np.percentile(env,97)
json.dump(dict(title=song["title"],ep=song.get("ep",1),soft=SOFT,duration=t,fps=fps,bpm=song["bpm"],sections=secs,lyrics=words,talks=talks,shouts=shouts,env=[round(min(1,e/mx),2) for e in env]),open(f"{d}/timeline.json","w"),ensure_ascii=False)
print("dài",t,"s; tiếng hát",len(jobs),"tiếng")
