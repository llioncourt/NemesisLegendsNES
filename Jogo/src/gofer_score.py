"""Compile the original RC-764 conductor and independent PSG/SCC voices."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json
import struct

from assets import BASE,cartridge,catalogue
from gofer_fields import source
from score import timeline


def conductor():
    w=source().win((1,2,3))
    if w.raw(0x5759,6)!=bytes.fromhex('3a61e3fe04c8') or w(0x5773)!=0x28:
        raise ValueError('RC-764 scroll conductor')
    tables=[w.word(0x5792+2*i) for i in range(1,12)]
    cuts=[]
    for stage,base in enumerate(tables,1):
        if stage==4:
            cuts.append([]);continue
        end=min([p for p in tables if p>base]+[0x57ea])
        cues=[]
        while base+1<end:
            cues.append((w(base),w.word(base+1)));base+=3
        if base!=end-1:raise ValueError(('RC-764 final track',stage))
        cues.append((w(base),65535));cuts.append(cues)
    return cuts


@lru_cache(1)
def voices():
    row,raw=cartridge('MSX','nemesis3')
    requests={cue for stage in conductor() for cue,_ in stage}|{9,10,11,0x3e,0x3f,0x40,0x41,0x42,0x49,0x4a,0x4d,0x4f,0x52}
    scores={int(a['id'][-2:],16):a for a in catalogue(row,'audio') if a['category']=='partituras'}
    result={}
    for request in sorted(requests):
        a=scores[request];info=a['source'];header=bytes.fromhex(info['header'])
        payload=(BASE/a['file']).read_bytes();start=info['header_file']
        if raw[start:start+len(header)]!=header or sha256(payload).hexdigest()!=a['sha256']:
            raise ValueError(('RC-764 conductor bank',request))
        lanes=[None]*8
        for ch in json.loads(payload)['channels']:
            for _,pc,hexcode in ch['original_events_tick_cpu_bytes']:
                bank=info['bank_6000_8000_a000'][(pc-0x6000)//8192]
                pos=8192*bank+(pc&8191);op=bytes.fromhex(hexcode)
                if raw[pos:pos+len(op)]!=op:raise ValueError(('RC-764 stream',request,bank,hex(pc)))
            events,loop=timeline(ch);events=bytes(events)
            if events:
                lanes[ch['channel']]=(events if loop is None else events[:loop],b'' if loop is None else events[loop:])
        result[request]=lanes
    return result


@lru_cache(None)
def compact(buf):
    """Eight flag bits select literals or distance/length in a 128-event ring."""
    work=bytearray();seen=defaultdict(list);i=0
    while i<len(buf):
        mask=len(work);work.append(0)
        for bit in range(8):
            if i==len(buf):break
            size=0;distance=0
            if i+3<=len(buf):
                for pos in reversed(seen[buf[i:i+3]]):
                    if i-pos>128:break
                    n=3
                    while n<min(255,len(buf)-i) and buf[pos+n]==buf[i+n]:n+=1
                    if n>size:size=n;distance=i-pos
            if size:
                work[mask]|=1<<bit;work.extend((distance,size))
            else:
                size=1;work.append(buf[i])
            for pos in range(i,i+size):seen[buf[pos:pos+3]].append(pos)
            i+=size
    return bytes(work)


def pitch_delta(stream):
    last=0;out=bytearray()
    for pitch in stream:
        out.append(255 if pitch==255 else (pitch-last)&127)
        if pitch!=255:last=pitch
    return bytes(out)


def compile_score(storage,db):
    stored={};segments={b'':bytes(3)};songs=[];material={}
    def far(data):
        if data not in stored:stored[data]=struct.pack('<BH',*storage.intern(data))
        return stored[data]
    for request,lanes in voices().items():
        deck=bytearray()
        for lane in lanes:
            a,b=lane or (b'',b'')
            for stream in (a or b,b):
                if stream not in segments:
                    times=stream[::2];notes=stream[1::2];delta=pitch_delta(notes)
                    relative=len(compact(delta))<len(compact(notes))
                    p=far(compact(delta if relative else notes));d=far(compact(times))
                    segments[stream]=far(struct.pack('<HB',len(times),relative)+d+p)
                deck.extend(segments[stream])
        ref=far(bytes(deck));songs.append((request,ref));material[request]=struct.unpack('<BH',ref)
    requests=sorted(material)
    # Song headers use compact sequential IDs internally. Keep the original
    # request numbers in the source conductor and story scripts.
    out=db('gofer_song_id',requests)+f'GOFER_SONG_COUNT = {len(requests)}\n'
    for i,suffix in enumerate(('bank','lo','hi')):
        out+=db('gofer_song_'+suffix,[p[i] for _,p in songs])
    cues=conductor();offsets=[];entries=[]
    for stage in cues:
        offsets.append(len(entries));entries.extend(stage)
    out+=db('gofer_tune_offset',offsets)+db('gofer_tune_request',[n for n,_ in entries])
    out+=db('gofer_tune_lo',[p&255 for _,p in entries])+db('gofer_tune_hi',[p>>8 for _,p in entries])
    return out,material

@lru_cache(1)
def scc_epilogue():
    """Request 53 streams one signed, 32-sample SCC wave and a new period per tick."""
    import math
    import numpy as np
    src=source();code=src.win((10,11,25))
    if code.raw(0x633f,5)!=bytes.fromhex('1919228098') or code.word(0x6349)!=32:
        raise ValueError('RC-764 sampled-wave playback')
    start=code.word(0x6321);p=start;segments=[];history=[0,0,0]
    while code(p) or code(p+1):
        period=(3*int.from_bytes(code.raw(p,2),'big'))&4095
        wave=np.frombuffer(code.raw(p+2,32),np.int8).astype(float)
        harmonics=np.abs(np.fft.rfft(wave-wave.mean()))/16
        eligible=[(float(harmonics[i]),i) for i in range(1,17)
                  if 3579545*i/(32*(period+1))<=511*(3579545/72)/4096 and harmonics[i]>=0.65]
        chosen=sorted(eligible,reverse=True)[:3]
        gains={h:a for a,h in chosen}
        voices=[h if h in gains else 0 for h in history]
        for _,h in chosen:
            if h not in voices:voices[voices.index(0)]=h
        samples=bytearray()
        for h in voices:
            if not h:samples.extend((15,0,0));continue
            freq=3579545*h/(32*(period+1))
            block=next(b for b in range(8) if round(freq*2**(19-b)/(3579545/72))<=511)
            number=round(freq*2**(19-block)/(3579545/72))
            loss=min(15,max(0,round(-20*math.log10(gains[h]/128)/3)))
            samples.extend((loss,number&255,16+2*block+(number>>8)))
        segments.append(samples);history=voices;p+=34
        if p+2>0xc000:raise ValueError('Missing terminal SCC waveform')
    return start,code.raw(start,p-start+2),b''.join(segments)


def compile_epilogue_sound(storage,db):
    start,raw,frames=scc_epilogue();bank,addr=storage.intern(frames)
    return (f'GOFER_VOICE_FRAMES = {len(frames)//9}\n'+db('gofer_voice_reference',struct.pack('<BH',bank,addr))
            +db('gofer_voice_patch',[0x21,0x21,0x3f,0,0xf0,0xf0,0,0]))
