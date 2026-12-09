"""Original CPU-only rendering fixture. No stock clips, AI API or credentials."""
import math
import os
import subprocess
import wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W,H,FPS,DURATION=540,960,30,30
OUT=Path("output")
OUT.mkdir(exist_ok=True)
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
font=ImageFont.truetype(FONT,23)
title=ImageFont.truetype(BOLD,30)
rng=np.random.default_rng(19)
stars=[(int(x),int(y),int(r)) for x,y,r in zip(rng.integers(0,W,85),rng.integers(0,510,85),rng.integers(1,3,85))]
sky=Image.new("RGB",(W,H))
d=ImageDraw.Draw(sky)
for y in range(H):
    a=y/H
    d.line((0,y,W,y),fill=(int(8+21*a),int(14+30*a),int(30+28*a)))
def smooth(a,b,t):
    x=max(0,min(1,(t-a)/(b-a)))
    return x*x*(3-2*x)
def caption(draw, words):
    for j,line in enumerate(words.split("|")):
        draw.text((W//2,825+j*31),line,font=font,anchor="mm",fill=(235,239,242),stroke_width=2,stroke_fill=(7,10,15))
def frame(t):
    im=sky.copy(); d=ImageDraw.Draw(im)
    for x,y,r in stars:
        d.ellipse((x,y,x+r,y+r),fill=(105,131,151))
    d.ellipse((365,95,438,168),fill=(188,198,191))
    d.polygon([(0,590),(85,470),(175,568),(270,430),(375,555),(480,460),(540,580),(540,960),(0,960)],fill=(19,32,42))
    d.polygon([(0,650),(105,600),(205,640),(310,585),(450,630),(540,575),(540,960),(0,960)],fill=(12,24,28))
    vanish=smooth(12,18,t)
    for i,(x,y,w,h) in enumerate([(8,620,105,110),(106,650,92,90),(365,620,117,118),(453,667,80,78)]):
        fade=max(0,1-vanish*1.2)
        if fade<=0: continue
        shade=lambda c: tuple(round(c[k]*fade+(12,24,28)[k]*(1-fade)) for k in range(3))
        d.rectangle((x,y,x+w,y+h),fill=shade((81,72,59)))
        d.polygon([(x-10,y),(x+w/2,y-49),(x+w+10,y)],fill=shade((45,42,42)))
        light=1-smooth(8+i*.65,9+i*.65,t)
        for wx in [x+15,x+w-34]:
            d.rectangle((wx,y+32,wx+20,y+57),fill=shade((int(28+185*light),int(29+116*light),int(27+35*light))))
    d.polygon([(218,960),(253,730),(288,730),(330,960)],fill=(33,40,40))
    # Clock survives the disappearance.
    d.rectangle((230,400,310,738),fill=(55,63,65))
    d.polygon([(218,400),(270,343),(322,400)],fill=(25,34,43))
    d.ellipse((240,415,300,475),fill=(190,191,170),outline=(14,20,29),width=3)
    cx,cy=270,445
    for k in range(12):
        a=k*math.pi/6
        d.line((cx+24*math.sin(a),cy-24*math.cos(a),cx+28*math.sin(a),cy-28*math.cos(a)),fill=(44,46,43),width=2)
    angle=2*math.pi*(min(t,8)/8)
    d.line((cx,cy,cx+23*math.sin(angle),cy-23*math.cos(angle)),fill=(42,45,44),width=3)
    d.line((cx,cy,cx,cy-15),fill=(42,45,44),width=4)
    # A traveller walks toward the village, then stops.
    p=smooth(1,11,t); x=270; y=round(910-170*p)
    phase=math.sin(t*10)*(1-smooth(10,11,t))
    s=1-.37*p
    d.ellipse((x-10*s,y-73*s,x+10*s,y-53*s),fill=(5,9,14))
    d.line((x,y-51*s,x,y-22*s),fill=(5,9,14),width=max(1,int(16*s)))
    for dx in [-1,1]:
        d.line((x,y-23*s,x+dx*(10+phase*7)*s,y),fill=(5,9,14),width=max(1,int(6*s)))
    # Fog wave marks the transition, generated procedurally.
    if 10<t<22:
        fog=Image.new("RGBA",im.size); fd=ImageDraw.Draw(fog)
        for k in range(9):
            fy=575+k*35+12*math.sin(t*.8+k)
            fx=(t*78+k*137)%900-250
            fd.ellipse((fx,fy,fx+360,fy+56),fill=(122,149,148,round(42*math.sin(math.pi*(t-10)/12))))
        im=Image.alpha_composite(im.convert("RGBA"),fog).convert("RGB"); d=ImageDraw.Draw(im)
    if t<6: caption(d,"At midnight, he reached|a village nobody remembered.")
    elif t<12: caption(d,"Then every window|went dark.")
    elif t<19: caption(d,"The houses vanished.|Only the clock remained.")
    elif t<25: caption(d,"He heard footsteps.|But he was standing still.")
    else: 
        d.text((270,280),"THE MISSING VILLAGE",font=title,anchor="mm",fill=(220,224,218),stroke_width=2,stroke_fill=(10,12,20))
        caption(d,"The clock began|to tick backwards.")
        a=-2*math.pi*(t-25)
        d.ellipse((240,415,300,475),fill=(190,191,170),outline=(14,20,29),width=3)
        d.line((cx,cy,cx+23*math.sin(a),cy-23*math.cos(a)),fill=(42,45,44),width=3)
    return im

def audio():
    rate=48000
    t=np.arange(rate*DURATION)/rate
    a=.06*np.sin(2*np.pi*55*t)+.025*np.sin(2*np.pi*82.4*t)
    a*=.65+.35*np.sin(2*np.pi*.14*t)
    for sec in list(range(1,9))+[21,22,23,26,27,28,29]:
        u=t-sec
        hit=(u>=0)&(u<.25)
        a[hit]+=.18*np.sin(2*np.pi*(880 if sec<9 else 110)*u[hit])*np.exp(-24*u[hit])
    a+=.045*np.sin(2*np.pi*38*t)*np.exp(-((t-14)/2.2)**2)
    a*=np.minimum(1,np.minimum(t/.3,(DURATION-t)/.5))
    stereo=np.column_stack((a,a*.96))
    with wave.open(str(OUT/"score.wav"),"wb") as f:
        f.setparams((2,2,rate,0,"NONE","not compressed"))
        f.writeframes((np.clip(stereo,-1,1)*32767).astype("<i2").tobytes())

audio()
cmd=["ffmpeg","-y","-hide_banner","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",str(OUT/"score.wav"),"-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","veryfast","-crf","22","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart","-t",str(DURATION),str(OUT/"test-film.mp4")]
p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
try:
    for n in range(DURATION*FPS):
        p.stdin.write(frame(n/FPS).tobytes())
finally:
    p.stdin.close()
if p.wait()!=0:
    raise RuntimeError("FFmpeg rendering failed")
