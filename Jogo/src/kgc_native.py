"""Compile SCC+ score events to pitched APU, noise and keyed VRC7 instruments."""
from functools import lru_cache
from hashlib import sha256
from math import log2
import struct
import numpy as np
from kgc_music import DIGEST, song, wave_data, word

# Native preset for each pitched SCC+ wave used in Beginning Of The History.
# Refit at the source pitches, note lengths and volumes with fit_opening_patches.py.
OPENING_PATCHES = {0x02: 0x0c, 0x0b: 0x03, 0x0d: 0x07, 0x15: 0x03, 0x23: 0x07}


@lru_cache(None)
def instrument(index, request=None):
    if request == 0x2c and index in OPENING_PATCHES:
        return OPENING_PATCHES[index]
    # Select a native preset by the measured spectrum of the original 32 samples.
    src=np.frombuffer(wave_data(index),dtype=np.int8).astype(float)
    amp=np.abs(np.fft.rfft(src-src.mean()))
    total=amp[1:].sum()
    if total==0:return 1
    high=amp[5:].sum()/total
    even=amp[2::2].sum()/total
    if high>.48:return 8       # brass
    if even>.32:return 4       # reed/clarinet
    if high>.19:return 12      # vibraphone
    if high>.09:return 2       # guitar
    return 1                   # bell-like fundamental

def native_event(tone,lane,request=None):
    level=tone.level if (tone.tone or tone.noise>=0) else 0
    patch=instrument(tone.wave,request) if lane>=3 else 0
    if tone.noise>=0 and level:
        freq=1789772.5/(16*max(1,tone.noise))
        periods=(4,8,16,32,64,96,128,160,202,254,380,508,762,1016,2034,4068)
        noise=128+min(range(16),key=lambda i:abs(log2(1789773/periods[i]/freq)))
    else:noise=0
    return bytes((tone.midi(),patch*16+(15-min(15,level)),noise))


def packed(lane,number,request=None):
    seq=bytearray()
    loop=None
    for start,duration,tone in lane.events:
        if start==lane.loop:loop=len(seq)
        tone_data=native_event(tone,number,request)
        for i in range(0,duration,255):
            seq.append(min(255,duration-i))
            seq.extend(tone_data)
    if lane.loop is not None and loop is None:raise ValueError("Missing KGC loop boundary")
    return seq,loop


def compile_scores(storage,refs,requests):
    from score_phrases import store_scores
    report=[];streams=[];slots=[]
    for request in requests:
        chans=song(request)
        if not chans:raise ValueError(("Empty KGC score",hex(request)))
        lanes=[]
        for n in range(8):
            if n not in chans:
                refs.append((0,0))
                continue
            voice=chans[n]
            seq,loop=packed(voice,n,request)
            slots.append((len(refs),len(report),len(lanes)))
            refs.append(None);streams.append((seq,loop))
            lanes.append(dict(lane=n,stream_cpu=voice.address,ticks=voice.ticks,loop_tick=voice.loop,
                              expanded_bytes=len(seq)+3))
        report.append(dict(source_sha256=DIGEST,request=request,header=word(0x4e01+2*request),lanes=lanes))
    # All SCC+ lanes share four-page token banks (score_phrases.store_scores).
    for (ref,track,lane),(b,address,payload) in zip(slots,store_scores(storage,streams,4)):
        refs[ref]=(b,address)
        report[track]['lanes'][lane].update(bank=b,address=address,length=len(payload),
                                             native_sha256=sha256(payload).hexdigest())
    return report
