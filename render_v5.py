"""V5: independent AI illustration + camera animation quality fixture.
No paid API, no publishing. Open model inference on CPU or a user-provided GPU.
This is a fixed 30-second development test, not an unattended production service.
"""
import argparse, asyncio, math, json, os, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance
import edge_tts

O=Path("output-v5"); O.mkdir(exist_ok=True)
R=48000; W=720; H=1280; FPS=30; D=30
BASE="stable-diffusion-v1-5/stable-diffusion-v1-5"
LORA="latent-consistency/lcm-lora-sdv1-5"
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SC=[
("उस रात एक नन्ही चिड़िया जंगल में रास्ता भूल गई।","That night, a little bird","lost her way in the forest.","a frightened small blue songbird with cream belly perched alone on a mossy branch, dark ancient woodland in heavy rain, distant lightning"),
("तूफ़ान बढ़ रहा था। तभी एक सुनहरी रोशनी चमकी।","The storm grew stronger.","Then a golden light appeared.","a small blue songbird with cream belly looks toward a tiny golden glowing firefly, close-up, raindrops on leaves, dark teal forest"),
("जुगनू ने कहा, डरो मत। मेरे पीछे आओ।","Do not be afraid,","said the firefly. Follow me.","a tiny bright golden firefly leading a small blue songbird with cream belly through wet forest, winding trail, magical warm light beams"),
("सुबह होते ही चिड़िया अपने घर पहुँच गई।","At dawn, the little bird","finally reached home.","small blue songbird with cream belly near a cozy woven nest on a tree branch, golden sunrise, dew, green woodland"),
("याद रखना, एक छोटी रोशनी भी अँधेरा मिटा सकती है।","Even the smallest light","can push back the darkness.","small blue songbird with cream belly and tiny golden firefly in peaceful golden morning woodland, hopeful ending, lush ferns, warm cinematic rim light")
]
def ff(args):
    return subprocess.run(["ffmpeg","-hide_banner","-loglevel","error",*args],check=True,stdout=subprocess.PIPE)
def decode(path,tempo=1):
    return np.frombuffer(ff(["-i",str(path),"-af",f"atempo={tempo:.5f}","-ar",str(R),"-ac","1","-f","f32le","pipe:1"]).stdout,dtype="<f4").copy()
def writewav(path,a,rate=R):
    with wave.open(str(path),"wb") as f:
        f.setparams((1 if a.ndim==1 else 2,2,rate,0,"NONE","not compressed"))
        f.writeframes((np.clip(a,-1,1)*32767).astype("<i2").tobytes())
def illustrations():
    import torch
    from diffusers import StableDiffusionPipeline,LCMScheduler
    device="cuda" if torch.cuda.is_available() else "cpu"
    torch.set_num_threads(min(4,os.cpu_count() or 2))
    pipe=StableDiffusionPipeline.from_pretrained(BASE,torch_dtype=torch.float16 if device=="cuda" else torch.float32,use_safetensors=True)
    pipe.scheduler=LCMScheduler.from_config(pipe.scheduler.config)
    pipe.load_lora_weights(LORA,weight_name="pytorch_lora_weights.safetensors")
    pipe.fuse_lora()
    pipe=pipe.to(device)
    pipe.enable_attention_slicing()
    style="beautiful cinematic illustrated animated storybook film still, detailed painterly feathers and foliage, atmospheric perspective, soft volumetric light, expressive subject, sophisticated color grading, richly textured, carefully composed vertical frame, no text"
    for i,scene in enumerate(SC):
        out=O/f"scene-{i+1:02d}.png"
        if out.exists():continue
        print("Generating AI illustration",i+1,device,flush=True)
        result=pipe(style+", "+scene[3],width=384,height=640,num_inference_steps=6,guidance_scale=1.0,generator=torch.Generator(device=device).manual_seed(4517+i))
        if result.nsfw_content_detected and result.nsfw_content_detected[0]:raise RuntimeError("Image flagged by model safety checker")
        im=result.images[0]
        if np.std(np.asarray(im))<5:raise RuntimeError("Image appears blank")
        im.save(out)
    del pipe
    if device=="cuda":torch.cuda.empty_cache()
    return device
async def speech(engine,gender):
    voice={"Male":"hi-IN-MadhurNeural","Female":"hi-IN-SwaraNeural"}[gender]
    if engine=="Kokoro":
        from kokoro import KPipeline
        pipeline=KPipeline(lang_code="h",device="cpu")
        voice={"Male":"hm_omega","Female":"hf_alpha"}[gender]
    a=np.zeros(D*R,dtype=np.float32); timing=[]
    for i,(hi,*_) in enumerate(SC):
        raw=O/f"speech-{i:02d}.mp3"
        speed=[1.04,1.10,1.0,1.06,.98][i]
        if engine=="Kokoro":
            chunks=[np.asarray(audio,dtype=np.float32) for _,_,audio in pipeline(hi,voice=voice,speed=speed)]
            if not chunks:raise RuntimeError("Kokoro returned no speech")
            raw=raw.with_suffix(".wav");writewav(raw,np.concatenate(chunks),24000)
        else:
            for attempt in range(3):
                try:
                    await edge_tts.Communicate(hi,voice,rate=f"{round((speed-1)*100):+d}%",pitch="-2Hz" if gender=="Male" else "+0Hz").save(str(raw))
                    break
                except Exception:
                    if attempt==2:raise
                    await asyncio.sleep(2**attempt)
        x=decode(raw)
        if len(x)>5.55*R:x=decode(raw,len(x)/(5.55*R))
        if not (.4*R<len(x)<5.8*R):raise RuntimeError("Narration duration out of range")
        rms=float(np.sqrt(np.mean(x*x)))
        if rms<.001:raise RuntimeError("Silent voice")
        x*=min(.13/rms,.8/max(np.max(np.abs(x)),1e-6))
        start=i*6+.15;off=round(start*R);a[off:off+len(x)]=x
        timing.append([start,start+len(x)/R])
    return a,timing,voice
def score_and_fx(speech):
    t=np.arange(D*R)/R; rng=np.random.default_rng(23)
    music=np.zeros_like(t); fx=np.zeros_like(t)
    for i,chord in enumerate([(146.83,174.61,220),(110,130.81,164.81),(146.83,174.61,220),(130.81,164.81,196),(130.81,164.81,220)]):
        m=(t>=i*6)&(t<(i+1)*6); u=t[m]-i*6
        fade=np.clip(u/.6,0,1)*np.clip((6-u)/.7,0,1)
        for f in chord:music[m]+=.018*fade*(np.sin(2*np.pi*f*u+.13*np.sin(u*4))+.19*np.sin(4*np.pi*f*u))
        for j in range(7):
            z=t-(i*6+j*.78);m=(z>=0)&(z<1.7);u=z[m];f=chord[j%3]*2
            music[m]+=.04*np.exp(-3*u)*(np.sin(2*np.pi*f*u)+.25*np.sin(4*np.pi*f*u))
    noise=rng.normal(0,1,len(t)); low=np.convolve(noise,np.ones(36)/36,mode="same")
    rain=np.clip((18-t)/2,0,1)*np.clip(t/.6,0,1)
    fx+=(.014*noise+.09*low)*rain
    for at in [1.4,7.0]:
        z=t-at;m=(z>=0)&(z<1.8);u=z[m]
        fx[m]+=.18*np.exp(-2.5*u)*np.sin(2*np.pi*(70*u-9*u*u))+.12*low[m]*np.exp(-2*u)
    for at in [8.4,12.4,18.4,24.2]:
        z=t-at;m=(z>=0)&(z<1.4);u=z[m]
        fx[m]+=.065*np.exp(-4*u)*(np.sin(2*np.pi*880*u)+.4*np.sin(2*np.pi*1320*u))
    # 50ms moving RMS sidechain for smooth music ducking.
    win=2401; p=np.pad(speech.astype(float)**2,(win//2,win//2),mode="edge")
    c=np.r_[0,np.cumsum(p)];env=np.sqrt(np.maximum(0,(c[win:]-c[:-win])/win))
    gain=1-.62*np.clip(env/.09,0,1)
    fade=np.clip((D-t)/.7,0,1)*np.clip(t/.2,0,1)
    stereo=np.column_stack((speech+(music*gain+fx*.7)*fade,speech+(music*gain*.95+fx*.65)*fade))
    stereo*=min(1,.88/max(np.max(np.abs(stereo)),1e-6))
    writewav(O/"narration.wav",speech);writewav(O/"music.wav",music);writewav(O/"effects.wav",fx);writewav(O/"mix.wav",stereo)
def render(timing):
    plates=[]
    for i in range(len(SC)):
        with Image.open(O/f"scene-{i+1:02d}.png") as im:
            im=ImageOps.fit(im.convert("RGB"),(810,1440),method=Image.Resampling.LANCZOS)
            plates.append(ImageEnhance.Contrast(im).enhance(1.04))
    font=ImageFont.truetype(FONT,38)
    rng=np.random.default_rng(42);particles=rng.random((80,4))
    yy,xx=np.mgrid[0:H,0:W]
    vig=(1-.17*np.minimum(1,((xx-W/2)/(W*.77))**2+((yy-H*.5)/(H*.76))**2))[...,None]
    def frame(t):
        i=min(4,int(t/6));q=t-i*6;p=q/6;p=p*p*(3-2*p)
        # Deliberate camera reframing and independent moving atmospheric overlays.
        zoom=1.02+.10*(p if i%2==0 else 1-p)
        cw,ch=round(810/zoom),round(1440/zoom)
        cx=.5+.025*math.sin(i+p);cy=.48+.02*p
        x=max(0,min(810-cw,round(cx*810-cw/2)));y=max(0,min(1440-ch,round(cy*1440-ch/2)))
        im=plates[i].crop((x,y,x+cw,y+ch)).resize((W,H),Image.Resampling.BICUBIC)
        im=Image.fromarray((np.asarray(im)*vig).clip(0,255).astype(np.uint8))
        d=ImageDraw.Draw(im,"RGBA")
        if i<3:
            for a,b,c,e in particles:
                px=(a*W-t*100*(.5+c))%W;py=(b*H+t*650*(.5+c))%H
                d.line((px,py,px-11,py+30*c+12),fill=(180,204,216,65+int(c*50)),width=1+int(c*2))
        else:
            for a,b,c,e in particles[:26]:
                px=a*W+12*math.sin(t+a*9);py=(b*H-t*13)%H;r=1+c*2
                d.ellipse((px-r,py-r,px+r,py+r),fill=(255,220,136,100))
        if i==0 and abs(q-1.4)<.12:im=Image.blend(im,Image.new("RGB",(W,H),(196,214,230)),.28)
        start,end=timing[i]
        if start-.12<=t<=end+.30:
            d=ImageDraw.Draw(im,"RGBA")
            d.rounded_rectangle((34,968,686,1098),radius=24,fill=(9,18,25,210))
            for j,txt in enumerate(SC[i][1:3]):
                f=font
                while f.getlength(txt)>610:f=ImageFont.truetype(FONT,f.size-1)
                color=(255,224,120,255) if (t<(start+end)/2)==(j==0) else (255,255,255,255)
                d.text((360,1004+j*48),txt,font=f,anchor="mm",fill=color,stroke_width=1,stroke_fill=(9,14,20))
        return im
    cmd=["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",str(O/"mix.wav"),"-vf","scale=1080:1920:flags=lanczos","-af","loudnorm=I=-14:TP=-1.5:LRA=7","-ar","48000","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart","-t",str(D),str(O/"film-v5.mp4")]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for n in range(FPS*D):p.stdin.write(frame(n/FPS).tobytes())
    finally:p.stdin.close()
    if p.wait():raise RuntimeError("Render failed")
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--voice",choices=["Male","Female"],default="Male")
    parser.add_argument("--tts",choices=["Edge","Kokoro"],default="Edge")
    args=parser.parse_args()
    device=illustrations()
    a,timing,voice=asyncio.run(speech(args.tts,args.voice));score_and_fx(a);render(timing)
    (O/"settings.json").write_text(json.dumps({"model":BASE,"adapter":LORA,"device":device,"source_resolution":"384x640","output_resolution":"1080x1920","duration":D,"voice":voice,"tts":args.tts,"animation":"camera and atmosphere, no articulated character animation","shots":len(SC)},indent=2))
if __name__=="__main__":main()
