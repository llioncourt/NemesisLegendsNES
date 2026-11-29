"""Render the SCC+ score and PSG percussion from ROM tables at the score's 60 Hz rate."""
from functools import lru_cache
import numpy as np
from kgc_music import song, wave_data

RATE=44100
FRAME=RATE//60


def contour(tone,n):
    level=tone.level
    if not tone.envelope or not level:
        return [level]*n
    op,shape,times=tone.envelope
    fall,step=(shape>>4&7)+1,(shape&7)+1
    sustain,release=times>>4,times&15
    floor=min(level,tone.minimum)
    levels=[max(floor,min(level,tone.attack)) if shape&128 else level]
    elapsed=0
    for t in range(1,n):
        last=levels[-1]
        if n-t<=release and op==0xeb:
            value=last-1
        elif shape&128 and t<=level-levels[0]:
            value=last+1
        else:
            elapsed+=1
            if elapsed<=fall:value=last-1
            elif op==0xdd:
                # $4D1E precalculates a fractional decay across the programmed interval.
                value=level-min(fall,level)-round(max(0,elapsed-fall)*max(0,sustain-release)/max(1,shape&15))
            elif shape&8 and elapsed<=fall+sustain:value=last-step
            elif not shape&8 and elapsed<=fall+sustain*step and (elapsed-fall)%step==0:value=last-1
            else:value=last
        levels.append(max(floor,min(level,value)))
    return levels


def lane_frames(lane, ticks):
    frames=[]
    for start,n,tone in lane.events:
        if start!=len(frames):raise ValueError(("Missing SCC+ score event",start,len(frames)))
        modulation,depth,delay=tone.vibrato or (0,0,0)
        for i,lvl in enumerate(contour(tone,n)):
            per=tone.period
            if modulation and i>=max(1,delay or modulation):
                phase=(i-max(1,delay or modulation))//modulation
                if phase%2==0:per=max(1,per-depth)
            frames.append((per,lvl,tone.wave,tone.noise,tone.tone))
    if len(frames)!=lane.ticks:raise ValueError("Incomplete SCC+ lane")
    if lane.loop is None:
        return (frames+[(0,0,0,-1,False)]*max(0,ticks-len(frames)))[:ticks]
    repeat=frames[lane.loop:]
    return (frames+repeat*((max(0,ticks-len(frames))+len(repeat)-1)//len(repeat)))[:ticks]


@lru_cache(None)
def waves(index):
    return np.frombuffer(wave_data(index),dtype=np.int8).astype(float)/128.


def ay_noise():
    shift=0x1ffff
    values=np.empty(131071)
    for i in range(len(values)):
        values[i]=shift&1
        feedback=(shift^(shift>>3))&1
        shift=(shift>>1)|(feedback<<16)
    return values


def render_kgc():
    voices=song(0x2c)
    if tuple(voices)!=(0,1,4,5,6,7) or [v.address for v in voices.values()]!=[0x8877,0x88c6,0x8986,0x8a29,0x8af0,0x8ba7]:
        raise ValueError("Opening arrangement directory")
    mixed=np.zeros((528+2*1024+90)*FRAME)
    ticks=len(mixed)//FRAME
    noise=ay_noise()
    # Integrate the signed wavetable and square wave over two sub-samples.
    oversample=2
    samples=np.arange(FRAME*oversample)+1
    for lane,stream in voices.items():
        pos=noise_pos=0.
        audio=np.zeros_like(mixed)
        for i,(period,vol,table,noise_div,tone_on) in enumerate(lane_frames(stream,ticks)):
            p=max(1,period)
            freq=3579545/(32*(p+1)) if lane>=3 else 1789772.5/(16*p)
            phases=pos+samples*freq/(RATE*oversample)
            pos=phases[-1]%1.
            if not vol:continue
            if lane>=3:
                x=waves(table)[(phases*32).astype(int)&31] if tone_on else 0.
                gain=vol/15
            else:
                gate=phases%1.<.5 if tone_on else np.ones(len(samples),bool)
                if noise_div>=0:
                    seq=noise_pos+samples*(1789772.5/(16*max(1,noise_div)))/(RATE*oversample)
                    gate=gate & (noise[seq.astype(int)%len(noise)]!=0)
                    noise_pos=seq[-1]%len(noise)
                x=gate*2.-1. if tone_on or noise_div>=0 else np.zeros(len(samples))
                gain=10.**((vol-15)*.15)
            if np.isscalar(x):continue
            audio[i*FRAME:(i+1)*FRAME]=x.reshape(-1,oversample).mean(axis=1)*gain
        if np.sqrt(np.mean(audio**2))<.008:raise ValueError(("Inaudible source lane",lane))
        mixed+=audio
    mixed[-90*FRAME:]*=np.linspace(1,0,90*FRAME)
    mixed*=.81/np.max(np.abs(mixed))
    return RATE,np.rint(mixed*32767).astype("<i2")
