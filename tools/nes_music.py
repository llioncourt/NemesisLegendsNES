"""Identifica trechos de drivers no PRG e executa as faixas de contêineres NSFe locais."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor,as_completed
import gzip
import struct
import os
import sys
from py65.devices.mpu6502 import MPU
from common import *
from music import tonal,notes_to_midi

NAMES={"gradius":"Gradius","gradius2":"Gradius II","lifeforce":"Life Force","lifeforce-pal":"Life Force Salamander"}
HOME=ROOT/"BaseNES/Audio/Original/referencias-nsfe"

def chunks(b):
    if b[:4]!=b"NSFE":raise ValueError("assinatura NSFe")
    i=4;out={}
    while i+8<=len(b):
        n,key=struct.unpack_from("<I4s",b,i);end=i+8+n
        if end>len(b):raise ValueError("chunk truncado")
        out[key]=b[i+8:end];i=end
    return out

def mapping(payload,prg):
    spans=[];i=0
    while i+12<=len(payload):
        key=payload[i:i+12];at=prg.find(key)
        if at<0:i+=1;continue
        candidates=[]
        for _ in range(32):
            if at<0:break
            end=12
            while i+end<len(payload) and at+end<len(prg) and payload[i+end]==prg[at+end]:end+=1
            candidates.append((end,at));at=prg.find(key,at+1)
        length,offset=max(candidates,key=lambda x:x[0])
        spans.append([i,offset,length]);i+=length
    return spans

def prepare():
    HOME.mkdir(parents=True,exist_ok=True)
    rows=corpus()
    for code,name in NAMES.items():
        folder=HOME/code;folder.mkdir(exist_ok=True);path=folder/"input.nsfe";source=Path("R:/nintendo/famicom/!NSFE!")/(name+".nsfe")
        if not path.exists():write(path,source.read_bytes())
        c=chunks(path.read_bytes())
        head=struct.unpack("<HHHBBBB",c[b"INFO"]);count=head[5];tracks=c.get(b"tlbl",b"").decode("cp1252",errors="replace").split("\0")
        times=list(struct.unpack("<"+"i"*(len(c.get(b"time",b""))//4),c.get(b"time",b"")))
        alltracks=b"NSFE"+b"".join(struct.pack("<I",len(v))+k+v for k,v in c.items() if k!=b"plst")
        write(folder/"all-tracks.nsfe",alltracks)
        dump(folder/"source.json",{"file":str(source),"sha256":file_sha(path),"load_init_play":head[:3],"region":head[3],"expansion":head[4],"count":count,"playlist":list(c.get(b"plst",b"")),"labels":tracks[:count],"duration_ms":times,"authors":c.get(b"auth",b"").decode("latin1").split("\0")})
        targets=[r for r in rows if r["platform"]=="NES" and (r["game"]==code or (code.startswith("lifeforce") and r["game"]=="salamander"))]
        for r in targets:
            raw=(ROOT/r["rom"]).read_bytes();start=r["prg_start"];p=raw[start:start+r["prg_size"]]
            spans=mapping(c[b"DATA"],p)
            for nsf,prg,length in spans:assert p[prg:prg+length]==c[b"DATA"][nsf:nsf+length]
            dump(folder/(r["id"]+".json"),{"rom_id":r["id"],"reference":code,"rom_sha256":r["sha256"],"reference_sha256":file_sha(path),"prg_file_offset":start,"source_spans_nsf_prg_length":spans,"matching_bytes":sum(s[2] for s in spans),"reference_data_bytes":len(c[b"DATA"]),"method":"exact contiguous spans >=12 bytes, longest of first 32 PRG occurrences. Position may be ambiguous in repeated tables."})

class Bus:
    def __init__(self,c):
        load,_,_,_,_,_,_=struct.unpack("<HHHBBBB",c[b"INFO"]);self.payload=c[b"DATA"]
        self.bank=list(c[b"BANK"]) if b"BANK" in c else None
        self.pad=load&4095;self.load=load;self.ram=bytearray(32768)
        self.used=bytearray(len(self.payload));self.events=[];self.apureads=0
    def __getitem__(self,a):
        a&=65535
        if a<0x2000:return self.ram[a&2047]
        if a<0x8000:
            if a==0x4015:self.apureads+=1
            return self.ram[a]
        off=(self.bank[(a-0x8000)>>12]<<12)+(a&4095)-self.pad if self.bank is not None else a-self.load
        if 0<=off<len(self.payload):
            self.used[off]=1
            return self.payload[off]
        return 0
    def __setitem__(self,a,v):
        v&=255
        if self.bank is not None and 0x5ff8<=a<0x6000:self.bank[a-0x5ff8]=v
        elif a<0x2000:self.ram[a&2047]=v
        elif a<0x8000:
            self.ram[a]=v
            if 0x4000<=a<=0x4017:self.events.append((a,v))

def call(cpu,pc):
    cpu.stPushWord(0x5eff);cpu.pc=pc
    for i in range(40000):
        if cpu.pc==0x5f00:return
        cpu.step()
    raise RuntimeError(f"driver não retornou, PC {cpu.pc:#x}")

def one(key,track):
    src=HOME/key;meta=read(src/"source.json");c=chunks((src/"input.nsfe").read_bytes());load,init,play=meta["load_init_play"]
    label=meta["labels"][track] if track<len(meta["labels"]) else ""
    filekey=f"{track:02d}";out=src/"tracks"/(filekey+".json")
    if out.is_file():return
    hz=50.007 if meta["region"]&1 else 60.099
    ms=meta["duration_ms"][track] if track<len(meta["duration_ms"]) else -1
    secs=(ms/1000 if ms>0 else 30)
    if secs>240:secs=240
    sec=max(1,secs);frames=round(sec*hz)
    bus=Bus(c);cpu=MPU(memory=bus,pc=init);cpu.sp=0xfd;cpu.a=track;cpu.x=int(meta["region"]&1);cpu.y=0
    bus[0x4015]=0x0f
    call(cpu,init);initial=bus.events[:];all_events=[];logs=bytearray()
    for f in range(frames):
        bus.events=[];call(cpu,play);events=(initial+bus.events) if f==0 else bus.events
        all_events.append(events)
        for a,v in events:logs.extend(struct.pack("<IHB",f,a,v))
    reg=src/"tracks"/(filekey+".regs.gz");write(reg,gzip.compress(logs,mtime=0))
    used=src/"tracks"/(filekey+".used.gz");write(used,gzip.compress(bus.used,mtime=0))
    notes,_=tonal(all_events,hz,"NES")
    mid=ROOT/"BaseNES/Audio/MIDI/referencias-nsfe"/key/(filekey+".mid");write(mid,notes_to_midi(notes,hz))
    audio=ROOT/"BaseNES/Audio/Rendered/referencias-nsfe"/key/(filekey+".flac");audio.parent.mkdir(parents=True,exist_ok=True)
    launch([ROOT/"vendor/ffmpeg/ffmpeg.exe","-loglevel","error","-nostdin","-y","-f","libgme","-track_index",track,"-i",src/"all-tracks.nsfe","-t",str(sec),"-c:a","flac",audio],timeout=90)
    touched=sum(bus.used);cover={}
    for candidate in src.glob("nes-*.json"):
        doc=read(candidate);mapped=sum(sum(bus.used[i:i+n]) for i,j,n in doc["source_spans_nsf_prg_length"])
        cover[doc["rom_id"]]={"matched_touched_bytes":mapped,"touched_bytes":touched}
    dump(out,{"id":f"nsfe:{key}:{track}","auxiliary":True,"label":label,"track":track,"catalog":key,"driver_touched_PRG":cover,"duration_ms_reference":ms,"captured_frames":frames,"fps":hz,"synthesis":"Game Music Emu, independent of the py65 register trace","apu_status_reads_py65":bus.apureads,"register_trace":rel(reg),"used_reference_bytes":rel(used),"midi":rel(mid),"audio":rel(audio),"notes_by_channel":notes,"reference_sha256":meta["sha256"]})

def main():
    p=argparse.ArgumentParser();p.add_argument("--one",nargs=2);p.add_argument("--jobs",type=int,default=7);args=p.parse_args()
    if args.one:return one(args.one[0],int(args.one[1]))
    prepare()
    tasks=[(k,i) for k in NAMES for i in range(read(HOME/k/"source.json")["count"])]
    def work(t):
        k,n=t
        launch([PY,"-X","utf8",__file__,"--one",k,n],timeout=480,log=ROOT/"logs"/f"nsfe-{k}-{n:02d}.log")
        return t
    errors=[]
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futures={ex.submit(work,t):t for t in tasks}
        for f in as_completed(futures):
            try:print(f.result(),flush=True)
            except Exception as e:errors.append([futures[f],str(e)]);print(errors[-1],flush=True)
    dump(ROOT/"logs/nsfe-errors.json",errors)
    return int(bool(errors))
if __name__=="__main__":sys.exit(main())
