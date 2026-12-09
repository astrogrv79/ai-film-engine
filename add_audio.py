"""Add audible original score and Hindi narration to the isolated film test."""
import asyncio
import subprocess
import wave
from pathlib import Path
import numpy as np
import edge_tts

OUT=Path("output")
R=48000
D=30
VOICE="hi-IN-MadhurNeural"
SCENES=[
 (0,6,"आधी रात को वह एक ऐसे गाँव पहुँचा, जिसे कोई याद नहीं करता था।","+12%","-2Hz"),
 (6,12,"अचानक... हर खिड़की की रोशनी बुझ गई।","+10%","-4Hz"),
 (12,19,"देखते ही देखते सारे घर गायब हो गए। सिर्फ़ घड़ी बची थी।","+12%","-2Hz"),
 (19,25,"उसे कदमों की आवाज़ सुनाई दी। लेकिन वह खुद रुका हुआ था।","+12%","-3Hz"),
 (25,30,"और फिर... घड़ी उल्टी चलने लगी!","+8%","-5Hz"),
]
def run(args):
    return subprocess.run(args,check=True,stdout=subprocess.PIPE)
def decode(path,tempo=1):
    return np.frombuffer(run(["ffmpeg","-v","error","-i",str(path),"-af",f"atempo={tempo:.5f}","-ar",str(R),"-ac","1","-f","f32le","pipe:1"]).stdout,dtype="<f4").copy()
async def narration():
    track=np.zeros(R*D,dtype=np.float32)
    for i,(start,end,words,rate,pitch) in enumerate(SCENES):
        path=OUT/f"voice-{i}.mp3"
        for attempt in range(3):
            try:
                await edge_tts.Communicate(words,VOICE,rate=rate,pitch=pitch).save(str(path))
                a=decode(path)
                if len(a)<R*.5: raise RuntimeError("Missing speech")
                break
            except Exception:
                if attempt==2: raise
                await asyncio.sleep(2**attempt)
        available=end-start-.35
        if len(a)/R>available:
            tempo=len(a)/R/available
            if tempo>1.45: raise RuntimeError("Narration exceeds scene timing")
            a=decode(path,tempo)
        rms=np.sqrt(np.mean(a*a))
        if rms<.001: raise RuntimeError("Silent narration")
        a*=min(.135/rms,.78/max(np.max(np.abs(a)),1e-6))
        offset=int((start+.12)*R)
        n=min(len(a),int(end*R)-offset)
        track[offset:offset+n]=a[:n]
        print(f"Scene {i+1}: {len(a)/R:.2f}s, RMS {rms:.4f}",flush=True)
    return track
def score():
    t=np.arange(R*D)/R
    # Midrange dissonant string-like pad, audible on phone speakers.
    a=np.zeros_like(t)
    for f,w in [(130.81,1),(138.59,.55),(196,.4),(261.63,.4),(392,.16)]:
        a+=w*(np.sin(2*np.pi*f*t+.12*np.sin(2*np.pi*.35*t))+.24*np.sin(2*np.pi*2*f*t))
    a*=.018*(.7+.3*np.sin(2*np.pi*.18*t))
    # Heartbeat and ticking, then a sting at the disappearance and twist.
    for sec in range(1,30):
        u=t-sec
        mask=(u>=0)&(u<.33)
        a[mask]+=.065*np.sin(2*np.pi*(620 if sec<9 or sec>=25 else 155)*u[mask])*np.exp(-18*u[mask])
    for sec in [8,12,18,25]:
        u=t-sec
        mask=(u>=0)&(u<1.4)
        a[mask]+=.085*(np.sin(2*np.pi*220*u[mask])+ .45*np.sin(2*np.pi*233.08*u[mask]))*np.exp(-3*u[mask])
    a*=np.minimum(1,np.minimum(t/.15,(D-t)/.4))
    return a
def writewav(path,a):
    with wave.open(str(path),"wb") as f:
        f.setparams((1,2,R,0,"NONE","not compressed"))
        f.writeframes((np.clip(a,-1,1)*32767).astype("<i2").tobytes())
voice=asyncio.run(narration())
music=score()
# Keep music under narration, without making it inaudible.
mix=voice+music*.8
peak=np.max(np.abs(mix))
if peak>.89: mix*=.89/peak
assert np.sqrt(np.mean(voice**2))>.02
assert np.sqrt(np.mean(music**2))>.01
writewav(OUT/"narration.wav",voice)
writewav(OUT/"music.wav",music)
writewav(OUT/"mix.wav",mix)
run(["ffmpeg","-y","-v","error","-i",str(OUT/"test-film.mp4"),"-i",str(OUT/"mix.wav"),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","192k","-ac","2","-movflags","+faststart","-t","30",str(OUT/"test-film-v2.mp4")])
print("Narration and music mix exported",flush=True)
