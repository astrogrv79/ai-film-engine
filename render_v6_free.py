"""V6 free development fixture: independently animated consistent character and 10-shot edit.
No Gemini requests, no publishing, no source stock clips."""
import argparse, math, json, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter, ImageEnhance
import cv2

O=Path("output-v6-free"); O.mkdir(exist_ok=True)
SRC=Path("source-v5")
W,H,FPS,R,D=720,1280,30,48000,30
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
B=[
("एक जुगनू ने उसकी जान कैसे बचाई?","A FIREFLY SAVED","HER LIFE?",0),
("तूफान में चिड़िया रास्ता भूल गई।","LOST IN","THE STORM",0),
("बिजली गिरी। वह काँप उठी।","LIGHTNING STRUCK.","SHE TREMBLED.",0),
("तभी अँधेरे में कुछ चमका।","THEN SOMETHING","GLOWED.",1),
("जुगनू बोला, मेरे साथ चलो।","FOLLOW ME.","DON'T BE AFRAID.",1),
("वह छोटी रोशनी के पीछे चली।","SHE FOLLOWED","THE LITTLE LIGHT.",2),
("बारिश थमी, मगर रास्ता लंबा था।","THE RAIN STOPPED.","THE JOURNEY WASN'T OVER.",2),
("अचानक उसे अपना घर दिखा।","THEN SHE SAW","HER HOME.",3),
("वह खुशी से घर लौट आई।","FINALLY,","SHE WAS HOME.",3),
("कभी अपनी रोशनी को छोटा मत समझना।","NEVER UNDERESTIMATE","YOUR OWN LIGHT.",3)]
def ff(args):return subprocess.run(["ffmpeg","-hide_banner","-loglevel","error",*args],check=True,stdout=subprocess.PIPE)
def wav(path,x,rate=R):
    with wave.open(str(path),"wb") as f:
        f.setparams((1 if x.ndim==1 else x.shape[1],2,rate,0,"NONE","not compressed"))
        f.writeframes((np.clip(x,-1,1)*32767).astype("<i2").tobytes())
def decode(path,tempo=1):
    return np.frombuffer(ff(["-i",str(path),"-af",f"atempo={tempo:.5f}","-ar",str(R),"-ac","1","-f","f32le","pipe:1"]).stdout,dtype="<f4").copy()
def narration(gender):
    import torch
    from kokoro import KPipeline
    torch.set_num_threads(4)
    pipe=KPipeline(lang_code="h",device="cpu")
    voice={"Male":"hm_omega","Female":"hf_alpha"}[gender]
    full=np.zeros(D*R,dtype=np.float32); timing=[]
    for i,(hi,*_) in enumerate(B):
        speed=[1.06,1.12,1.10,1.02,.98,1.10,1.12,1.02,1.02,.98][i]
        chunks=[np.asarray(a,dtype=np.float32) for _,_,a in pipe(hi,voice=voice,speed=speed)]
        if not chunks:raise RuntimeError(f"No speech for shot {i+1}")
        raw=O/f"voice-{i:02d}.wav";wav(raw,np.concatenate(chunks),24000)
        a=decode(raw)
        if len(a)>2.62*R:
            ratio=len(a)/(2.62*R)
            if ratio>2.5:raise RuntimeError("Speech exceeds timing")
            while ratio>2:
                # ffmpeg accepts atempo up to 100, but avoid extreme acceleration.
                break
            a=decode(raw,ratio)
        if not .35*R<len(a)<2.83*R:raise RuntimeError(f"Bad speech duration: {i+1}")
        rms=np.sqrt(np.mean(a*a));assert rms>.001
        a*=min(.14/rms,.82/max(np.max(np.abs(a)),1e-6))
        off=round((i*3+.12)*R);full[off:off+len(a)]=a
        timing.append((off/R,(off+len(a))/R))
        print(f"Shot {i+1}: {len(a)/R:.2f}s narration",flush=True)
    return full,timing,voice
def mix_audio(voice):
    t=np.arange(D*R)/R;n=len(t);rng=np.random.default_rng(63)
    music=np.zeros(n);fx=np.zeros(n)
    # Original harmonic score: tense minor, suspended reveal, warm major resolution.
    for at,end,chord in [(0,6,(110,130.81,164.81)),(6,12,(98,130.81,155.56)),(12,18,(130.81,164.81,196)),(18,24,(146.83,174.61,220)),(24,30,(130.81,164.81,196))]:
        m=(t>=at)&(t<end);u=t[m]-at
        env=np.clip(u/.4,0,1)*np.clip((end-at-u)/.55,0,1)
        for f in chord:
            music[m]+=.019*env*(np.sin(2*np.pi*f*u+.14*np.sin(3*u))+.22*np.sin(4*np.pi*f*u))
        for j in range(8):
            z=t-at-j*.72;s=(z>=0)&(z<1.6);v=z[s];f=chord[j%3]*2
            music[s]+=.042*np.exp(-3.8*v)*(np.sin(2*np.pi*f*v)+.25*np.sin(4*np.pi*f*v))
    noise=rng.normal(0,1,n);low=np.convolve(noise,np.ones(48)/48,mode="same")
    storm=np.clip((21-t)/4,0,1)
    fx+=(.024*noise+.095*low)*storm
    def impact(at,amp):
        z=t-at;m=(z>=0)&(z<1.5);u=z[m]
        fx[m]+=amp*np.exp(-3*u)*(np.sin(2*np.pi*(83*u-15*u*u))+.6*low[m])
    for at,amp in [(0,.18),(6.28,.24),(9.1,.10),(21.2,.10)]:impact(at,amp)
    for at in [1.2,2.05,3.7,4.55,5.4,7.1,7.9]:
        z=t-at;m=(z>=0)&(z<.3);u=z[m];fx[m]+=.075*np.sin(2*np.pi*105*u)*np.exp(-14*u)
    for at in [9.7,12.25,15.2,21.2,24.1,27.1]:
        z=t-at;m=(z>=0)&(z<1.3);u=z[m];fx[m]+=.065*np.exp(-3.8*u)*(np.sin(2*np.pi*880*u)+.45*np.sin(2*np.pi*1320*u))
    for at in range(3,30,3):
        z=t-at;m=(z>=-.16)&(z<.22);u=(z[m]+.16)/.38;fx[m]+=.04*noise[m]*np.sin(np.pi*u)**2
    # Deliberate audio pause immediately before the firefly's reveal.
    dip=1-.86*np.exp(-((t-9.32)/.27)**2);music*=dip;fx*=dip
    win=2401;p=np.pad(voice.astype(float)**2,(win//2,win//2),mode="edge");cs=np.r_[0,np.cumsum(p)]
    env=np.sqrt(np.maximum(0,(cs[win:]-cs[:-win])/win));duck=1-.65*np.clip(env/.085,0,1)
    fade=np.clip((D-t)/.8,0,1)
    stereo=np.column_stack((voice+(music*duck+fx*.72)*fade,voice+(music*duck*.94+fx*.65)*fade))
    stereo*=min(1,.88/max(np.max(np.abs(stereo)),1e-6))
    wav(O/"narration.wav",voice);wav(O/"music.wav",music);wav(O/"effects.wav",fx);wav(O/"mix.wav",stereo)
def extract_bird():
    # Segment the *same* blue bird from V5 shot 2, rather than generating mismatched birds.
    im=Image.open(SRC/"scene-02.png").convert("RGB");a=np.array(im);h,w=a.shape[:2]
    r,g,b=a.astype(np.int16).transpose(2,0,1)
    blue=((b-r>25)&(b-g>12)&(b>75)).astype(np.uint8)
    n,labels,stats,_=cv2.connectedComponentsWithStats(blue,8)
    if n<2:raise RuntimeError("No blue character detected")
    k=1+int(np.argmax(stats[1:,4]));x,y,bw,bh,area=stats[k]
    if area<.012*w*h:raise RuntimeError("Character segmentation too small")
    seed=(labels==k).astype(np.uint8)
    x0=max(0,x-int(bw*.28));x1=min(w,x+bw+int(bw*.38));y0=max(0,y-int(bh*.20));y1=min(h,y+bh+int(bh*.30))
    roi=np.zeros((h,w),np.uint8);roi[y0:y1,x0:x1]=1
    close=cv2.morphologyEx(seed,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))
    probable=cv2.dilate(close,np.ones((17,17),np.uint8))*roi
    mask=np.full((h,w),cv2.GC_BGD,np.uint8);mask[roi>0]=cv2.GC_PR_BGD;mask[probable>0]=cv2.GC_PR_FGD;mask[seed>0]=cv2.GC_FGD
    cv2.grabCut(cv2.cvtColor(a,cv2.COLOR_RGB2BGR),mask,None,np.zeros((1,65),np.float64),np.zeros((1,65),np.float64),4,cv2.GC_INIT_WITH_MASK)
    fg=np.isin(mask,[cv2.GC_FGD,cv2.GC_PR_FGD]).astype(np.uint8)
    n,l,s,_=cv2.connectedComponentsWithStats(fg,8)
    kk=1+int(np.argmax(s[1:,4]));fg=(l==kk).astype(np.uint8)
    if fg.sum()<area*.7 or fg.sum()>.55*w*h:raise RuntimeError("Character matte failed size check")
    alpha=cv2.GaussianBlur(fg*255,(5,5),.8)
    sprite=im.convert("RGBA");sprite.putalpha(Image.fromarray(alpha))
    sprite=sprite.crop(sprite.getbbox());sprite.save(O/"character.png")
    return sprite
def ease(p):return p*p*(3-2*p)
def resize_cover(im,size):return ImageOps.fit(im.convert("RGB"),size,Image.Resampling.LANCZOS)
def glow(im,x,y,r,strength=1):
    r=int(r);n=2*r+1
    yy,xx=np.ogrid[-r:r+1,-r:r+1]
    a=(np.exp(-4*(xx*xx+yy*yy)/(r*r))*190*strength).clip(0,255).astype(np.uint8)
    layer=Image.new("RGBA",(n,n),(255,183,55,0));layer.putalpha(Image.fromarray(a));im.paste(layer,(int(x-r),int(y-r)),layer)
def firefly(im,x,y,t,size=1):
    glow(im,x,y,85*size,.9+.14*math.sin(t*10));d=ImageDraw.Draw(im,"RGBA")
    w=(10+7*abs(math.sin(t*24)))*size
    for dx in [-1,1]:
        d.ellipse((x+dx*10*size-9*size,y-w,x+dx*10*size+9*size,y+4*size),fill=(255,236,177,185))
    d.ellipse((x-6*size,y-5*size,x+6*size,y+12*size),fill=(255,235,109,255))
    d.ellipse((x-4*size,y-10*size,x+4*size,y-3*size),fill=(130,98,42,255))
def render(timing):
    sprite=extract_bird()
    forest=resize_cover(Image.open(SRC/"scene-03.png"),(900,1600))
    dawn=resize_cover(Image.open(SRC/"scene-05.png"),(900,1600))
    dark=Image.blend(ImageEnhance.Brightness(forest).enhance(.48),Image.new("RGB",forest.size,(8,25,43)),.22)
    backgrounds=[dark,dark,ImageEnhance.Brightness(forest).enhance(.75),dawn]
    rng=np.random.default_rng(42);drops=rng.random((110,4)); motes=rng.random((30,3))
    font=ImageFont.truetype(FONT,44);small=ImageFont.truetype(FONT,23)
    yy,xx=np.mgrid[0:H,0:W];vig=(1-.23*np.minimum(1,((xx-W/2)/(W*.72))**2+((yy-H*.48)/(H*.8))**2))[...,None]
    # Shot-specific composition: foreground bird moves independently of background.
    # x start/end, y start/end, character height, tilt, camera zoom.
    moves=[(315,325,650,625,590,-5,1.15),(225,285,685,675,420,3,1.02),(345,330,650,678,615,-8,1.15),
           (255,270,650,650,450,2,1.04),(275,295,650,620,490,-4,1.12),(120,375,650,560,320,-12,1.05),
           (195,430,690,490,300,-9,1.06),(120,360,640,565,290,-6,1.05),(275,330,670,660,395,0,1.04),(335,342,630,620,500,1,1.12)]
    def frame(t):
        i=min(9,int(t/3));q=t-i*3;p=ease(q/3);phase=B[i][3]
        x0,x1,y0,y1,sh,tilt,z=moves[i]
        zoom=z+.045*p;cw,ch=round(900/zoom),round(1600/zoom)
        cx=.50+.025*math.sin(i+q*.6);cy=.49+.01*p
        left=max(0,min(900-cw,round(900*cx-cw/2)));top=max(0,min(1600-ch,round(1600*cy-ch/2)))
        im=backgrounds[phase].crop((left,top,left+cw,top+ch)).resize((W,H),Image.Resampling.BICUBIC)
        d=ImageDraw.Draw(im,"RGBA")
        # Foreground staging: branch during perch, nest at reunion.
        bx=x0+(x1-x0)*p;by=y0+(y1-y0)*p
        airborne=i in (5,6,7)
        by+=math.sin(q*(8 if airborne else 3))* (16 if airborne else 5)
        if not airborne:
            perch=by+sh*.39
            d.line((-30,perch+47,750,perch-32),fill=(52,39,27,255),width=25)
            d.line((-30,perch+40,750,perch-39),fill=(127,94,58,255),width=5)
            if i>=8:
                d.ellipse((bx-115,perch-18,bx+115,perch+50),fill=(115,78,42,255))
                for j in range(10):
                    d.arc((bx-115,perch-25+j*4,bx+115,perch+65+j*2),0,180,fill=(167,120,65,255),width=3)
        bh=int(sh*(1+.017*math.sin(q*4)));bw=round(sprite.width*bh/sprite.height)
        obj=sprite.resize((bw,bh),Image.Resampling.LANCZOS)
        angle=tilt+math.sin(q*7)*(7 if airborne else 2)
        obj=obj.rotate(angle,Image.Resampling.BICUBIC,expand=True)
        im.paste(obj,(round(bx-obj.width/2),round(by-obj.height/2)),obj)
        if i>=3:
            fx=550+35*math.sin(t*2.5);fy=420+45*math.sin(t*2.1)
            if i==3:fx=715-165*p;fy=430+60*p
            if i==4:fx=485+70*p;fy=450-30*p
            if i in (5,6,7):fx=min(650,bx+145+45*math.sin(t*3));fy=by-105+20*math.sin(t*4)
            if i>=8:fx=540+20*math.sin(t*2);fy=by-135
            for k in range(1,5):
                glow(im,fx-k*12,fy+math.sin(t*3-k)*13,22,.15*(1-k/5))
            firefly(im,fx,fy,t,1.05 if i in (3,4,9) else .8)
        d=ImageDraw.Draw(im,"RGBA")
        if i<7:
            strength=1 if i<5 else max(0,1-(t-15)/6)
            for a,b,c,e in drops:
                px=(a*W-t*(100+c*150))%W;py=(b*H+t*(530+c*650))%H
                d.line((px,py,px-13,py+22+c*35),fill=(170,210,231,int((55+60*c)*strength)),width=1+int(c*2))
        else:
            for a,b,c in motes:
                px=a*W+15*math.sin(t+a*5);py=(b*H-12*t)%H;r=1+c*2
                d.ellipse((px-r,py-r,px+r,py+r),fill=(255,218,128,95))
        if i==2 and .20<q<.36:
            im=Image.blend(im,Image.new("RGB",im.size,(196,219,240)),.46)
        im=Image.fromarray((np.asarray(im,dtype=np.float32)*vig).clip(0,255).astype(np.uint8))
        d=ImageDraw.Draw(im,"RGBA")
        # Compact caption treatment. Highlight phrases by spoken timing, not fabricated word alignment.
        start,end=timing[i]
        if t>=start-.12 and t<=min((i+1)*3,end+.38):
            for j,txt in enumerate(B[i][1:3]):
                f=font
                while f.getlength(txt)>620:f=ImageFont.truetype(FONT,f.size-1)
                color=(255,218,104,255) if (t<(start+end)/2)==(j==0) else (255,255,255,255)
                d.text((360,975+j*55),txt,font=f,anchor="mm",fill=color,stroke_width=4,stroke_fill=(8,14,21,255))
        if i==0:
            d.rounded_rectangle((42,120,229,157),radius=17,fill=(9,20,30,190))
            d.text((135,139),"A SHORT STORY",font=small,anchor="mm",fill=(255,225,147))
        return im
    for i in range(10):frame(i*3+1.5).resize((180,320)).save(O/f"preview-{i:02d}.jpg")
    cmd=["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",str(O/"mix.wav"),"-vf","scale=1080:1920:flags=lanczos","-af","loudnorm=I=-14:TP=-1.5:LRA=7","-ar","48000","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart","-t",str(D),str(O/"film-v6-free.mp4")]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for n in range(FPS*D):proc.stdin.write(frame(n/FPS).tobytes())
    finally:proc.stdin.close()
    if proc.wait():raise RuntimeError("Render failed")
def main():
    p=argparse.ArgumentParser();p.add_argument("--voice",choices=["Male","Female"],default="Male");args=p.parse_args()
    for i in (2,3,5):
        if not (SRC/f"scene-{i:02d}.png").is_file():raise RuntimeError("Missing V5 illustration artifact")
    v,timing,voice=narration(args.voice);mix_audio(v);render(timing)
    (O/"settings.json").write_text(json.dumps({"duration":D,"shots":len(B),"voice":voice,"paid_api_calls":0,"visuals":"V5 AI illustrations with one segmented character and independently animated firefly","motion":"2.5D sprite translation, tilt and camera movement; no full articulated animation","captions":"phrase-level timing"},indent=2))
if __name__=="__main__":main()
