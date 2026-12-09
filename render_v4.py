"""V4 hybrid film prototype. Optional AI plates; no paid calls by default."""
import os, asyncio, math, subprocess, base64, json, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
import edge_tts
import render_v3 as v3

O=Path("output-v4"); O.mkdir(exist_ok=True)
W,H,FPS,D,R=720,1280,30,60,48000
VOICE=os.getenv("VOICE_GENDER","Male")
MODE=os.getenv("VISUAL_MODE","Procedural")
assert VOICE in ("Male","Female") and MODE in ("Procedural","AI backgrounds")
VOICE_ID={"Male":"hi-IN-MadhurNeural","Female":"hi-IN-SwaraNeural"}[VOICE]
# Each shot has an original bilingual beat; 15 x 4 seconds.
S=[
("कभी किसी ने सोचा था?","Could anyone imagine","a tiny light saving a life?",0),
("एक नन्हा जुगनू था।","There lived","a tiny firefly.",0),
("सब उसे बेकार समझते थे।","Everyone thought","he was useless.",0),
("फिर एक रात तूफ़ान आया।","Then one night,","a storm arrived.",1),
("एक चिड़िया रास्ता भूल गई।","A little bird","lost her way.",1),
("बिजली चमकी। वह डर गई।","Lightning flashed.","She was terrified.",1),
("अँधेरे में कोई रास्ता नहीं था।","In the darkness,","there was no way out.",2),
("तभी एक छोटी रोशनी चमकी।","Then a tiny light","appeared.",2),
("जुगनू बोला, मेरे साथ चलो।","The firefly said,","Follow me.",2),
("बारिश बढ़ती जा रही थी।","The rain grew","heavier and heavier.",3),
("मगर वह रुका नहीं।","But he refused","to give up.",3),
("उसने चिड़िया को रास्ता दिखाया।","He guided the bird","through the forest.",3),
("सुबह हुई। घर सामने था।","At dawn,","home was in sight.",4),
("चिड़िया अपने परिवार से मिली।","The bird reunited","with her family.",4),
("एक छोटी रोशनी भी काफ़ी है।","Even the smallest light","can make a difference.",5),
]
# Use the matching original English hook for the first Hindi sentence.
S[0]=("क्या एक छोटी रोशनी जान बचा सकती है?","Can one tiny light","save a life?",0)
FONT=ImageFont.truetype(v3.F,39)
SMALL=ImageFont.truetype(v3.F,24)
def run(args):
    return subprocess.run(args,check=True,stdout=subprocess.PIPE)
def decode(path,tempo=1):
    return np.frombuffer(run(["ffmpeg","-v","error","-i",str(path),"-af",f"atempo={tempo:.6f}","-ar",str(R),"-ac","1","-f","f32le","pipe:1"]).stdout,dtype="<f4").copy()
# AI mode only: generate six illustrated scene background plates. No character art is sent.
def plates():
    if MODE=="Procedural": return
    key=os.environ.get("OPENAI_API_KEY","")
    if not key:raise RuntimeError("AI backgrounds requires OPENAI_API_KEY repository secret; use Procedural otherwise.")
    moods=["warm sunset woodland with branch","violent nighttime forest storm","dark wet forest clearing with branch","deep rainy forest path","golden sunrise woodland with thick branch","warm sunlit forest canopy with branch"]
    for i,mood in enumerate(moods):
        prompt=f"Vertical cinematic hand-painted children's animated film background, {mood}, richly textured foliage, layered depth, atmospheric perspective, painterly soft light, warm amber and blue-green palette, clear central staging space for animated bird and firefly, no animals, no people, no letters, no text. Consistent art direction."
        body=json.dumps({"model":os.getenv("IMAGE_MODEL","gpt-image-2.5-sunburst"),"prompt":prompt,"size":"1024x1536","quality":"medium","n":1}).encode()
        req=urllib.request.Request("https://api.openai.com/v1/images/generations",data=body,headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=180) as resp: data=json.load(resp)
        path=O/f"ai-plate-{i}.png";path.write_bytes(base64.b64decode(data["data"][0]["b64_json"]))
        with Image.open(path) as im:v3.BGS[i]=ImageOps.fit(im.convert("RGB"),(W,H),method=Image.Resampling.LANCZOS)
async def voice():
    a=np.zeros(D*R,dtype=np.float32); timing=[]
    for i,(hi,*_) in enumerate(S):
        path=O/f"voice-{i:02d}.mp3"
        rate={0:"+4%",3:"+8%",5:"+15%",7:"-3%",8:"+4%",10:"+13%",13:"+2%",14:"-4%"}.get(i,"+7%")
        pitch=({0:"-3Hz",3:"-4Hz",5:"+2Hz",7:"-3Hz",13:"+1Hz",14:"-5Hz"}.get(i,"-2Hz") if VOICE=="Male" else "+0Hz")
        for attempt in range(3):
            try:
                await edge_tts.Communicate(hi,VOICE_ID,rate=rate,pitch=pitch).save(str(path))
                x=decode(path)
                if len(x)<R*.4:raise RuntimeError("No speech")
                break
            except Exception:
                if attempt==2:raise
                await asyncio.sleep(2**attempt)
        if len(x)>3.55*R:
            ratio=len(x)/(3.55*R)
            if ratio>1.55:raise RuntimeError(f"Shot {i} speech too long")
            x=decode(path,ratio)
        rms=np.sqrt(np.mean(x*x));assert rms>.001
        x*=min(.15/rms,.8/max(np.max(np.abs(x)),1e-6))
        start=i*4+.17; n=min(len(x),int(3.7*R)); a[int(start*R):int(start*R)+n]=x[:n]
        timing.append((start,start+n/R))
        print(f"Shot {i+1}: {VOICE_ID}, {n/R:.2f}s",flush=True)
    return a,timing
# Remove old captions before camera transforms by masking its caption function.
# V3 draws captions directly in frame, so draw new scenes with its reusable primitives.
rng=np.random.default_rng(417)
particles=rng.random((85,4))
yy,xx=np.mgrid[0:H,0:W]
vig=(1-.20*np.minimum(1,((xx-W/2)/(W*.73))**2+((yy-H*.45)/(H*.75))**2))[...,None]
grain=rng.normal(0,1.3,(H,W,1))
def shot(t,timing):
    i=min(14,int(t/4)); q=t-i*4; p=v3.ease(q/4)
    phase=S[i][3]; im=v3.BGS[phase].copy();d=ImageDraw.Draw(im)
    # Vary composition and camera for each shot.
    k=i%3
    if phase==0:
        v3.branch(d,360,760)
        v3.bird(im,260,625,.9,t,False,1)
        v3.flylight(im,510+35*math.sin(t*2),600+25*math.sin(t*1.6),t,.95)
    elif phase==1:
        v3.bird(im,540-340*p,460+240*p,1 if k==2 else .77,t,True,-1,True)
        if k==2 and .8<q<1.0: im=Image.blend(im,Image.new("RGB",im.size,(200,216,230)),.45)
    elif phase==2:
        v3.branch(d,360,805);v3.bird(im,265,680,1.08,t,False,1,True)
        if i>=7:v3.flylight(im,600-125*p,470+140*p,t,1.15)
    elif phase==3:
        v3.flylight(im,510+70*p,455+24*math.sin(t*2),t,1.1)
        v3.bird(im,180+145*p,590+25*math.sin(t*2),.91,t,True,1)
    else:
        v3.branch(d,360,760);d.ellipse((380,700,650,775),fill=(113,78,45))
        for j in range(8):d.arc((380,685+j*5,650,780+j*3),0,180,fill=(167,125,73),width=4)
        v3.bird(im,488,640,.64,t,False,-1);v3.bird(im,575,646,.48,t,False,-1)
        v3.bird(im,150+210*p if i==12 else 340,620,.86,t,i==12 and p<.8,1)
        v3.flylight(im,190+20*math.sin(t*2),490,t,1)
    d=ImageDraw.Draw(im)
    if phase in (1,2,3):
        for a,b,c,_ in particles:
            x=(a*W-t*140*(.5+c))%W;y=(b*H+t*750*(.5+c))%H
            d.line((x,y,x-17,y+43),fill=(114,145,161),width=1+int(c*2))
    else:
        for a,b,c,e in particles[:30]:
            x=a*W+10*math.sin(t+a*9);y=b*H
            r=1+c*2;d.ellipse((x-r,y-r,x+r,y+r),fill=(208,183,108))
    # Close-ups and gentle dolly; alternate cuts instead of one repeating zoom.
    z=(1.04,1.22,1.12)[k]+.055*p
    nw,nh=round(W*z),round(H*z)
    cx=(.5,.46,.56)[k];cy=(.5,.49,.52)[k]
    im=im.resize((nw,nh),Image.Resampling.BICUBIC)
    left=max(0,min(nw-W,round(cx*nw-W/2)));top=max(0,min(nh-H,round(cy*nh-H/2)))
    im=im.crop((left,top,left+W,top+H))
    arr=(np.asarray(im,dtype=np.float32)*vig+grain).clip(0,255).astype(np.uint8);im=Image.fromarray(arr)
    # Safe-area captions: phrase timing follows actual Hindi speech duration,
    # not a false claim of translated word-level alignment.
    start,end=timing[i]
    if start-.10<=t<=end+.30:
        d=ImageDraw.Draw(im,"RGBA")
        d.rounded_rectangle((30,977,690,1098),radius=24,fill=(9,18,25,195))
        line1,line2=S[i][1:3]
        split=(start+end)/2
        for j,txt in enumerate((line1,line2)):
            f=FONT
            while f.getlength(txt)>615:f=ImageFont.truetype(v3.F,f.size-1)
            color=(255,225,125,255) if (t<split)==(j==0) else (255,255,255,255)
            d.text((360,1010+48*j),txt,font=f,anchor="mm",fill=color,stroke_width=1,stroke_fill=(8,15,22))
    return im
def audio(speech):
    t=np.arange(D*R)/R;n=len(t);music=np.zeros(n);fx=np.zeros(n)
    chords=[(130.81,164.81,196),(110,130.81,164.81),(146.83,174.61,220),(130.81,155.56,196),(130.81,164.81,196)]
    for k,c in enumerate(chords):
        m=(t>=k*12)&(t<(k+1)*12);u=t[m]-k*12
        env=np.minimum(1,np.minimum(u/.8,(12-u)/.8))
        for f in c:
            music[m]+=.018*env*(np.sin(2*np.pi*f*u+.17*np.sin(u*3))+.16*np.sin(4*np.pi*f*u))
        for j in range(14):
            at=k*12+j*.78;z=t-at;sel=(z>=0)&(z<1.5);v=z[sel];f=c[j%3]*2
            music[sel]+=.04*np.exp(-3.3*v)*(np.sin(2*np.pi*f*v)+.2*np.sin(4*np.pi*f*v))
    noise=rng.normal(0,1,n);low=np.convolve(noise,np.ones(40)/40,mode="same")
    storm=np.clip((t-12)/2,0,1)*np.clip((48-t)/2,0,1)
    fx+=.018*noise*storm+.075*low*storm
    for at in [12.8,20.8]:
        z=t-at;m=(z>=0)&(z<2);u=z[m];fx[m]+=.22*np.exp(-2.8*u)*np.sin(2*np.pi*(70*u-10*u*u))+.14*low[m]*np.exp(-2*u)
    for at in [0.4,28.2,32.2,44.2,48.3,56.4]:
        z=t-at;m=(z>=0)&(z<1.3);u=z[m];fx[m]+=.07*np.exp(-4*u)*(np.sin(2*np.pi*880*u)+.35*np.sin(2*np.pi*1318*u))
    env=np.sqrt(np.convolve(speech.astype(float)**2,np.ones(240)/240,mode="same"))
    # Smooth 50ms gain estimate via cumulative sum, no pumping at syllable level.
    pad=np.pad(env,(1200,1200),mode="edge");cs=np.r_[0,np.cumsum(pad)]
    env=(cs[2401:]-cs[:-2401])/2401
    g=1-.65*np.clip(env/.075,0,1)
    fade=np.clip((D-t)/.7,0,1)*np.clip(t/.2,0,1)
    stereo=np.column_stack((speech+(music*g+fx*.68)*fade,speech+(music*g*.94+fx*.61)*fade))
    stereo*=min(1,.88/max(np.max(np.abs(stereo)),1e-6))
    v3.wav(O/"narration.wav",speech);v3.wav(O/"score.wav",music);v3.wav(O/"effects.wav",fx);v3.wav(O/"mix.wav",stereo)
def main():
    plates();speech,timing=asyncio.run(voice());audio(speech)
    (O/"settings.json").write_text(json.dumps({"voice":VOICE_ID,"visual_mode":MODE,"duration":D,"shots":len(S),"captions":"phrase-aligned translation"},indent=2))
    cmd=["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",str(O/"mix.wav"),"-vf","scale=1080:1920:flags=lanczos","-af","loudnorm=I=-14:TP=-1.5:LRA=7","-ar","48000","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart","-t",str(D),str(O/"film-v4.mp4")]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for n in range(D*FPS):proc.stdin.write(shot(n/FPS,timing).tobytes())
    finally:proc.stdin.close()
    if proc.wait():raise RuntimeError("Render failed")
if __name__=="__main__":main()
