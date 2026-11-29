"""Execução do driver Z80 original, transcrição tonal por canal e exportação MIDI."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import gzip
import json
import math
import os
import struct
import sys
import wave
from common import *
from msx import initialize

def vlq(n):
    out=[n&127];n>>=7
    while n:
        out.append(128|(n&127));n>>=7
    return bytes(reversed(out))

def notes_to_midi(notes,hz):
    tracks=[]
    for ch,seq in enumerate(notes):
        events=bytearray();prev=0
        if ch==0:events.extend(b"\x00\xff\x51\x03\x07\xa1\x20")
        for start,end,note in seq:
            a=round(start*6000/hz);z=max(a+1,round(end*6000/hz))
            events.extend(vlq(max(0,a-prev))+bytes((0x90|ch,note,78)))
            events.extend(vlq(z-a)+bytes((0x80|ch,note,0)));prev=z
        events.extend(b"\0\xff\x2f\0")
        tracks.append(b"MTrk"+struct.pack(">I",len(events))+events)
    return b"MThd"+struct.pack(">IHHH",6,1,len(tracks),3000)+b"".join(tracks)

def tonal(frames,hz,mode,init=None):
    count=8 if mode=="MSX" else 3; reg=[0]*512
    if mode=="MSX":
        reg[7]=0xb8
        for k,v in (init or {}).items():reg[k]=v
    notes=[[] for _ in range(count)]; current=[None]*count; start=[0]*count
    waves=set()
    for f,events in enumerate(frames):
        change=False
        for addr,v in events:
            if mode=="NES":
                if not 0x4000<=addr<=0x4017:continue
                addr-=0x4000
            if addr<len(reg):reg[addr]=v
            if mode=="MSX" and 0x100<=addr<0x180:change=True
        if change:
            for j in range(4):
                w=bytes(reg[0x100+32*j:0x120+32*j]);waves.add(w.hex())
        for ch in range(count):
            freq=0
            if mode=="MSX":
                if ch<3:
                    period=reg[ch*2]+256*(reg[ch*2+1]&15)
                    if period and not (reg[7]>>ch)&1 and reg[8+ch]&31:freq=1789772.5/(16*period)
                else:
                    c=ch-3;period=reg[0x180+c*2]+256*(reg[0x181+c*2]&15)
                    if reg[0x18f]&(1<<c) and reg[0x18a+c]&15:freq=3579545/(32*(period+1))
            else:
                k=ch*4;period=reg[k+2]+256*(reg[k+3]&7)
                if period>7 and reg[0x15]&(1<<ch) and (ch==2 or reg[k]&15):
                    clock=1662607 if hz<55 else 1789773
                    freq=clock/((32 if ch==2 else 16)*(period+1))
            pitch=round(69+12*math.log2(freq/440)) if 20<freq<12544 else None
            if pitch!=current[ch]:
                if current[ch] is not None and 0<=current[ch]<=127:notes[ch].append([start[ch],f,current[ch]])
                current[ch]=pitch;start[ch]=f
    for ch,p in enumerate(current):
        if p is not None and 0<=p<=127:notes[ch].append([start[ch],len(frames),p])
    return notes,sorted(waves)

def one(rid,number):
    r=next(x for x in corpus() if x["id"]==rid)
    rom,pkg=initialize(r)
    import musica
    m=musica.motor_musica;cfg=musica.CFG
    entry=next(x for x in cfg["piezas"] if x[0]==number)
    key=f"cmd-{number:02x}";b=base(r)
    dest=b/"Audio/Original"/rid/key
    if dest.with_suffix(".json").exists() and (b/"Audio/Rendered"/rid/(key+".wav")).exists():return
    frames,loop=m.ejecuta(cfg,rom,number)
    events=bytearray()
    for i,frame in enumerate(frames):
        for addr,value in frame:events.extend(struct.pack("<IHB",i,addr,value))
    write(dest.with_suffix(".regs.gz"),gzip.compress(events,mtime=0))
    notes,waves=tonal(frames,cfg["hz"],"MSX",cfg.get("psg0"))
    mid=b/"Audio/MIDI"/rid/(key+".mid");write(mid,notes_to_midi(notes,cfg["hz"]))
    dump(b/"Audio/Instruments"/rid/(key+".json"),{"scc_waveforms_hex":waves,"psg_initial":cfg.get("psg0",{})})
    wav=b/"Audio/Rendered"/rid/(key+".wav");wav.parent.mkdir(parents=True,exist_ok=True)
    pcm=m.sintetiza(frames,cfg["hz"],cfg.get("psg0"))
    temp=wav.with_suffix(".wav.part")
    with wave.open(str(temp),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(m.MUESTREO);w.writeframes(pcm.astype("<i2").tobytes())
    os.replace(temp,wav)
    dump(dest.with_suffix(".json"),{"id":rid+":audio:"+key,"rom_id":rid,"cmd":number,"name":entry[4],"reference_context":entry[6],
        "request_cpu":cfg.get("pide"),"frame_cpu":cfg["frame"],"banks":cfg.get("bancos_frame"),"fps":cfg["hz"],"frames":len(frames),
        "loop_candidate_frame":loop,"limit_frames":cfg["hz"]*cfg.get("max_s",300),"notes_by_channel":notes,"events":rel(dest.with_suffix(".regs.gz")),
        "method":"driver Z80 do cartucho executado com registradores de PSG/SCC; síntese digital documentada",
        "midi_method":"aproximação tonal. Um período estável de hardware é uma nota MIDI. Ruído e envoltória estão nos registradores",
        "wav":rel(wav),"midi":rel(mid),"register_event_count":len(events)//7})
    print(rid,key,len(frames),flush=True)

def list_job(r):
    rom,p=initialize(r)
    import musica
    print(json.dumps([x[0] for x in musica.CFG["piezas"]]))

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--list");ap.add_argument("--one",nargs=2);ap.add_argument("--jobs",type=int,default=6)
    a=ap.parse_args()
    if a.list:return list_job(next(x for x in corpus() if x["id"]==a.list))
    if a.one:return one(a.one[0],int(a.one[1]))
    tasks=[]
    for r in corpus():
        if r["platform"]=="MSX":
            nums=json.loads(launch([PY,"-X","utf8",__file__,"--list",r["id"]]))
            tasks.extend((r["id"],n) for n in nums)
    def work(t):
        rid,n=t
        launch([PY,"-X","utf8",__file__,"--one",rid,n],timeout=480,log=ROOT/"logs"/f"audio-{rid}-{n:02x}.log")
        return t
    errors=[]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        futures={pool.submit(work,t):t for t in tasks}
        for f in as_completed(futures):
            try:print(worked:=f.result(),flush=True)
            except Exception as e:errors.append([futures[f],str(e)]);print(errors[-1],flush=True)
    dump(ROOT/"logs/music-errors.json",errors)
    return int(bool(errors))
if __name__=="__main__":
    sys.exit(main())
