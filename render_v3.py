"""V3: original illustrated story, scene-aligned Hindi narration and English captions.
CPU-only quality prototype. No source-video assets or publishing."""
import asyncio, math, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import edge_tts

W,H,FPS,D,R=720,1280,30,36,48000
O=Path("output-v3"); O.mkdir(exist_ok=True)
F="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT=ImageFont.truetype(F,36); SMALL=ImageFont.truetype(F,22)
SC=[
("सब कहते थे, जंगल का सबसे छोटा जुगनू किसी काम का नहीं था।","Everyone thought the smallest","firefly was useless."),
("लेकिन उस रात एक भयंकर तूफ़ान आया। एक नन्ही चिड़िया रास्ता भूल गई।","But a storm came that night.","A little bird lost her way."),
("घने अँधेरे में वह काँप रही थी। तभी एक छोटी सी रोशनी चमकी।","She trembled in the darkness.","Then a tiny light appeared."),
("जुगनू ने हार नहीं मानी। वह उसे धीरे-धीरे घर की ओर ले चला।","The firefly refused to give up.","He guided her toward home."),
("सुबह होते ही चिड़िया अपने परिवार से मिली। जंगल फिर मुस्कुराया।","At dawn, she found her family.","The forest smiled again."),
("याद रखना... अँधेरा कितना भी बड़ा हो, एक छोटी रोशनी काफ़ी है।","Remember: no darkness is too big","for one small light."),
]
rng=np.random.default_rng(42)
trees=[(float(rng.uniform(-.12,1.12)),float(rng.uniform(.45,1.1)),float(rng.uniform(.65,1.2))) for _ in range(22)]
leaves=[(float(rng.random()),float(rng.random()),float(rng.uniform(.4,1.4))) for _ in range(120)]
rain=[(float(rng.random()),float(rng.random()),float(rng.uniform(.65,1.45))) for _ in range(120)]
stars=[(float(rng.random()),float(rng.uniform(.03,.48)),float(rng.uniform(1,3))) for _ in range(70)]
def lerp(a,b,k): return tuple(round(x+(y-x)*k) for x,y in zip(a,b))
def ease(x): x=max(0,min(1,x)); return x*x*(3-2*x)
def grad(c1,c2):
    y=np.linspace(0,1,H)[:,None,None]
    v=np.array(c1)[None,None,:]*(1-y)+np.array(c2)[None,None,:]*y
    return Image.fromarray(np.tile(v,(1,W,1)).astype(np.uint8))
def glow(im,x,y,r,color,strength=1):
    n=int(r*2)+1
    if n<3:return
    yy,xx=np.ogrid[-r:r+1,-r:r+1]
    a=(np.exp(-4*(xx*xx+yy*yy)/(r*r))*165*strength).clip(0,255).astype(np.uint8)
    layer=Image.new("RGBA",(n,n),(*color,0));layer.putalpha(Image.fromarray(a))
    im.paste(layer,(int(x-r),int(y-r)),layer)
def tree(d,x,y,s,c,canopy):
    x,y,s=int(x),int(y),float(s)
    d.polygon([(x-23*s,y),(x-11*s,y-380*s),(x-44*s,y-460*s),(x-14*s,y-425*s),(x+17*s,y-510*s),(x+18*s,y-345*s),(x+45*s,y)],fill=c)
    for dx,dy,r in [(-55,-460,105),(46,-500,108),(0,-575,115),(-90,-530,72),(100,-550,70)]:
        d.ellipse((x+(dx-r)*s,y+(dy-r)*s,x+(dx+r)*s,y+(dy+r)*s),fill=canopy)
def bg(scene):
    dusk=scene==0; dawn=scene>=4
    top=(26,46,80) if dusk else ((91,122,156) if dawn else (12,24,44))
    bot=(202,150,96) if dusk else ((246,192,111) if dawn else (43,69,84))
    im=grad(top,bot);d=ImageDraw.Draw(im)
    if dawn or dusk: glow(im,540,300,215,(255,204,119),.85);d=ImageDraw.Draw(im);d.ellipse((500,260,580,340),fill=(255,223,169))
    else:
        for x,y,r in stars:d.ellipse((x*W,y*H,x*W+r,y*H+r),fill=(129,153,174))
    for j in range(3):
        pts=[(-50,H),(0,650-j*60)]
        for x in range(0,W+81,80):pts.append((x,600-j*90+math.sin(x*.012+j)*70))
        pts.extend([(W+60,H)])
        d.polygon(pts,fill=lerp((35,66,72),(92,111,87),(.25*j+.28*dawn)))
    for j,(x,y,s) in enumerate(trees[:14]):
        c=lerp((18,41,48),(69,88,66),.48*dawn)
        tree(d,x*W,830+120*y,s*.73,c,lerp(c,(108,130,83),.22))
    d.polygon([(0,890),(190,820),(370,865),(540,805),(720,860),(720,H),(0,H)],fill=lerp((18,42,40),(79,97,61),.65*dawn))
    return im
BGS=[bg(i) for i in range(6)]
def bird(im,x,y,s,t,fly=False,face=1,sad=False):
    # Draw a hand-illustrated bird with articulated feathered wings on transparent layer.
    n=360; p=Image.new("RGBA",(n,n));d=ImageDraw.Draw(p)
    d.polygon([(115,187),(26,212),(53,169),(27,151),(128,165)],fill=(70,85,112))
    d.ellipse((66,123,245,260),fill=(98,119,147),outline=(44,57,76),width=3)
    d.ellipse((118,174,235,259),fill=(207,176,125))
    w=math.sin(t*15)*60 if fly else -4+math.sin(t*2)*4
    d.polygon([(162,162),(58,145+w),(30,97+w),(91,113+w),(124,105+w),(202,163),(177,203)],fill=(61,82,116))
    for k in range(4):
        d.line((153,176,52+15*k,119+w+12*k),fill=(101,124,154),width=3)
    d.ellipse((160,79,269,190),fill=(107,133,161),outline=(57,72,94),width=3)
    d.polygon([(256,124),(302,141),(257,157)],fill=(218,153,70))
    d.ellipse((224,112,244,133),fill=(14,25,36));d.ellipse((228,115,235,122),fill=(250,245,219))
    if sad:d.line((216,106,241,100),fill=(44,55,67),width=4)
    if not fly:
        for dx in (132,185):
            d.line((dx,249,dx-3,276,dx+15,276),fill=(174,120,75),width=5)
    p=p.resize((round(n*s),round(n*s)),Image.Resampling.LANCZOS)
    if face<0:p=p.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    im.paste(p,(round(x-p.width/2),round(y-p.height/2)),p)
def flylight(im,x,y,t,s=1):
    glow(im,x,y,int(92*s),(255,205,83),.8+.12*math.sin(t*9))
    d=ImageDraw.Draw(im);w=10+8*abs(math.sin(t*22))
    d.ellipse((x-18*s,y-w*s-4*s,x-1*s,y+2*s),fill=(206,216,179))
    d.ellipse((x+1*s,y-w*s-4*s,x+18*s,y+2*s),fill=(206,216,179))
    d.ellipse((x-6*s,y-8*s,x+6*s,y+13*s),fill=(255,235,126))
    d.ellipse((x-4*s,y-13*s,x+4*s,y-5*s),fill=(83,72,47))
def branch(d,x,y):
    d.line((x-260,y+35,x+260,y-20),fill=(64,51,44),width=28)
    d.line((x-260,y+28,x+260,y-27),fill=(104,77,53),width=6)
def frame(t):
    i=min(5,int(t//6)); q=t-i*6; p=ease(q/6)
    im=BGS[i].copy();d=ImageDraw.Draw(im)
    # Foreground layers and shot-specific blocking.
    if i==0:
        branch(d,360,755);bird(im,275,640,.87,t,False,1);flylight(im,545+12*math.sin(t*2),615+22*math.sin(t*1.8),t,.85)
    elif i==1:
        bird(im,620-490*p,480+270*p+25*math.sin(q*3),.8,t,True,-1,True)
        if 1.6<q<1.85 or 3.1<q<3.25:
            flash=Image.new("RGB",im.size,(194,208,219));im=Image.blend(im,flash,.27)
    elif i==2:
        branch(d,360,805);bird(im,280,680,1.02,t,False,1,True)
        flylight(im,690-200*p,480+145*p+10*math.sin(t*4),t,1)
    elif i==3:
        flylight(im,550-70*p,470+26*math.sin(t*2),t,1.1)
        bird(im,215+100*p,580+30*math.sin(t*2),.83,t,True,1)
        # small trail makes movement direction legible
        for j in range(5):
            x=550-70*p-j*28;y=470+26*math.sin(t*2-j*.4)
            glow(im,x,y,20,(250,201,91),.25*(1-j/5))
    else:
        branch(d,375,730)
        # nest and family reunion
        d.ellipse((368,672,650,765),fill=(104,70,45))
        for j in range(10):
            d.arc((370+j%3*6,668+j*4,650-j%3*7,780+j*2),0,180,fill=(151,112,68),width=4)
        bird(im,480,622,.61,t,False,-1);bird(im,566,630,.50,t,False,-1)
        bird(im,145+215*p if i==4 else 360,600+14*math.sin(t*2),.81,t,i==4 and p<.75,1)
        flylight(im,195+20*math.sin(t*1.6),485+18*math.sin(t*2),t,.92)
    if i in (1,2,3):
        d=ImageDraw.Draw(im)
        for x,y,s in rain:
            xx=(x*W-q*100*s)%W; yy=(y*H+q*680*s)%H
            d.line((xx,yy,xx-14*s,yy+43*s),fill=(100,128,143),width=max(1,int(s*2)))
    d=ImageDraw.Draw(im)
    for x,y,s in leaves[:45]:
        xx=x*W+math.sin(t*1.1+x*12)*6; yy=1035+y*245
        d.line((xx,yy,xx+12*s,yy-32*s),fill=(39,65,48),width=2)
    # Shot-specific gentle camera move, then stable screen-space captions.
    zoom=1.0+.075*p
    nw,nh=int(W*zoom),int(H*zoom)
    im=im.resize((nw,nh),Image.Resampling.BICUBIC).crop(((nw-W)//2,(nh-H)//2,(nw+W)//2,(nh+H)//2))
    shade=Image.new("RGBA",(W,H)); a=np.zeros((H,W),dtype=np.uint8)
    a[880:]=np.linspace(0,190,H-880,dtype=np.uint8)[:,None]
    shade.putalpha(Image.fromarray(a));im.paste(shade,(0,0),shade)
    d=ImageDraw.Draw(im)
    # Captions are English translations, two lines, high contrast, within mobile safe area.
    for j,txt in enumerate(SC[i][1:]):
        d.text((W//2,1010+j*48),txt,font=FONT,anchor="mm",fill=(255,238,178) if j==1 else (255,255,255),stroke_width=2,stroke_fill=(12,20,26))
    if i==5 and q>3:
        d.text((360,340),"ONE SMALL LIGHT",font=FONT,anchor="mm",fill=(255,228,153),stroke_width=2,stroke_fill=(60,59,46))
    # brief scene fade-in (no caption flicker)
    return im

def run(args):return subprocess.run(args,check=True,stdout=subprocess.PIPE)
def decode(path,tempo=1):
    return np.frombuffer(run(["ffmpeg","-v","error","-i",str(path),"-af",f"atempo={tempo:.5f}","-ar",str(R),"-ac","1","-f","f32le","pipe:1"]).stdout,dtype="<f4").copy()
async def voice():
    track=np.zeros(R*D,dtype=np.float32)
    for i,scene in enumerate(SC):
        path=O/f"speech-{i}.mp3"
        for a in range(3):
            try:
                await edge_tts.Communicate(scene[0],"hi-IN-MadhurNeural",rate="+12%",pitch="-2Hz").save(str(path))
                v=decode(path)
                if len(v)<R*.5:raise RuntimeError("No speech")
                break
            except Exception:
                if a==2:raise
                await asyncio.sleep(2**a)
        if len(v)>5.65*R:v=decode(path,len(v)/(5.65*R))
        if len(v)>5.78*R:raise RuntimeError("Speech did not fit scene")
        rms=np.sqrt(np.mean(v*v));assert rms>.001
        v*=min(.12/rms,.8/max(np.max(np.abs(v)),1e-6))
        start=int((i*6+.13)*R);track[start:start+len(v)]=v
        print(f"Scene {i+1}: speech {len(v)/R:.2f}s",flush=True)
    return track
def wav(path,a):
    with wave.open(str(path),"wb") as f:
        f.setparams((1 if a.ndim==1 else 2,2,R,0,"NONE","not compressed"))
        f.writeframes((np.clip(a,-1,1)*32767).astype("<i2").tobytes())
def music_fx():
    t=np.arange(D*R)/R; n=len(t);music=np.zeros(n);fx=np.zeros(n)
    # Original score: sparse piano-like plucks, cinematic harmonic pad, warm resolution.
    chords=[(130.81,164.81,196),(110,130.81,164.81),(146.83,174.61,220),(130.81,155.56,196),(130.81,164.81,196),(146.83,185,220)]
    for k,c in enumerate(chords):
        m=(t>=k*6)&(t<(k+1)*6);u=t[m]-k*6
        env=np.minimum(1,np.minimum(u/.6,(6-u)/.7))
        for f in c:music[m]+=.016*env*(np.sin(2*np.pi*f*u)+.24*np.sin(2*np.pi*f*2*u))
        for j in range(6):
            at=k*6+j*.78;v=t-at;sel=(v>=0)&(v<1.6);z=v[sel];f=c[j%3]*2
            music[sel]+=.045*np.exp(-3.4*z)*(np.sin(2*np.pi*f*z)+.36*np.sin(2*np.pi*2*f*z))
    noise=rng.normal(0,1,n);low=np.convolve(noise,np.ones(45)/45,mode="same")
    rainenv=np.clip((t-6)/1.3,0,1)*np.clip((24-t)/2,0,1)
    fx+=.014*noise*rainenv+.08*low*rainenv
    for at in [7.6,9.1]:
        u=t-at;m=(u>=0)&(u<1.6);z=u[m]
        fx[m]+=.20*np.exp(-3*z)*np.sin(2*np.pi*(65*z-8*z*z))+.17*low[m]*np.exp(-2*z)
    for at in [0.8,12.8,18.3,24.3,30.6]:
        u=t-at;m=(u>=0)&(u<1.0);z=u[m]
        fx[m]+=.045*np.exp(-5*z)*(np.sin(2*np.pi*880*z)+.45*np.sin(2*np.pi*1320*z))
    for at in np.arange(6.2,11.8,.65).tolist()+np.arange(18.2,23.7,.65).tolist():
        u=t-at;m=(u>=0)&(u<.22);z=u[m];fx[m]+=.1*low[m]*np.sin(np.pi*z/.22)**2
    fade=np.minimum(1,np.minimum(t/.3,(D-t)/.7));return music*fade,fx*fade
def main():
    speech=asyncio.run(voice());music,fx=music_fx()
    # Duck score around spoken words using smoothed envelope.
    env=np.sqrt(np.convolve(speech.astype(float)**2,np.ones(480)/480,mode="same"))
    gain=1-.58*np.clip(env/.08,0,1)
    mono=speech+music*gain+fx*.68
    stereo=np.column_stack((mono, speech+music*gain*.92+fx*.62))
    peak=np.max(np.abs(stereo));stereo*=min(1,.89/max(peak,1e-6))
    wav(O/"narration.wav",speech);wav(O/"score.wav",music);wav(O/"effects.wav",fx);wav(O/"mix.wav",stereo)
    cmd=["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",str(O/"mix.wav"),"-vf","scale=1080:1920:flags=lanczos","-af","loudnorm=I=-14:TP=-1.5:LRA=7","-ar","48000","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart","-t",str(D),str(O/"one-small-light-v3.mp4")]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for n in range(D*FPS):p.stdin.write(frame(n/FPS).tobytes())
    finally:p.stdin.close()
    if p.wait():raise RuntimeError("Render failed")
if __name__=="__main__":main()
