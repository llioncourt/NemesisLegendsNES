"""Executa os drivers diretamente nos bancos dos nove cartuchos e produz transcrições e um leitor NSFe por comando."""
import argparse
import gzip
import hashlib
import os
import struct
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from py65.devices.mpu6502 import MPU
from common import ROOT,PY,base,corpus,dump,file_sha,launch,read,rel,sha,write
from cartridge_audio_layout import layout
from nes_music import Bus,call,chunks,HOME
from music import notes_to_midi,tonal
from terrain_trace import rows

RATES_NTSC=(428,380,340,320,286,254,226,214,190,160,142,128,106,85,72,54)
RATES_PAL=(398,354,316,298,276,236,210,198,176,148,132,118,98,78,66,50)
class OriginalBus:
    def __init__(self,img,pal):
        self.rom=img;self.ram=bytearray(2048);self.apu=bytearray(24);self.read_map=bytearray(32768)
        self.events=[];self.dma=set();self.clock=0;self.end_clock=0;self.cycles=33247 if pal else 29781
        self.dmc_rates=RATES_PAL if pal else RATES_NTSC
    def __getitem__(self,a):
        a&=65535
        if a>=32768:self.read_map[a-32768]=1;return self.rom[a-32768]
        if a<8192:return self.ram[a&2047]
        if a==0x4015:return 16 if self.clock<self.end_clock else 0
        return 0
    def __setitem__(self,a,v):
        a&=65535;v&=255
        if a<8192:self.ram[a&2047]=v;return
        if not 0x4000<=a<=0x4017:return
        self.events.append((a,v));self.apu[a-0x4000]=v
        if a==0x4015:
            if not v&16:self.end_clock=0
            elif self.clock>=self.end_clock:
                start=0xc000+64*self.apu[18];length=1+16*self.apu[19]
                self.dma.update((0x8000+((start-0x8000+i)&0x7fff))//4096 for i in range(length))
                self.end_clock=self.clock+length*8*self.dmc_rates[self.apu[16]&15]
    def state_key(self,cpu):
        return hashlib.sha256(self.ram+self.apu+bytes([cpu.a,cpu.x,cpu.y,cpu.p,cpu.sp])+struct.pack("<I",max(0,self.end_clock-self.clock))).digest()

def library(r):
    return r["game"] if r["game"]!="salamander" else "lifeforce-pal" if r["region"]=="Europe" else "lifeforce"

def candidates(r,img,meta):
    key=library(r);ref=HOME/key;c=chunks((ref/"input.nsfe").read_bytes());b=Bus(c);lib=read(ref/"source.json");names=defaultdict(list)
    table={"gradius":0xec28,"gradius2":0xff10}.get(key,0xff50)
    for k in range(lib["count"]):names[b[table+k]].append({"track":k,"label":lib["labels"][k] if k<len(lib["labels"]) else ""})
    natural=defaultdict(list);rid=r["id"]
    for f in sorted((base(r)/"Validation"/rid).glob("raster-*/audio.tsv")):
        if not (f.parent/"capture.json").is_file():continue
        for i,o in enumerate(rows(f),2):
            t=int(o["command"]);assert int(o["reader_prg"])==meta["init_PRG"]
            natural[t].append([rel(f),i,int(o["frame"]),int(o["stage"]),int(o["caller_cpu"]),int(o["caller_prg"])])
    mem=bytes(32768)+img;first=key=="gradius";g2=key=="gradius2";a=meta["init_cpu"]
    tbl=int.from_bytes(mem[a+0x1d:a+0x1f] if first else mem[0x8001:0x8003] if g2 else mem[a-2:a],"little")
    count=64 if first else 0x88 if g2 else 0x47
    desc=[]
    for i in range(count):
        addr=tbl+3*i;at=meta["source_offsets"][(addr-0x8000)//8192]+addr%8192;raw=mem[addr:addr+3]
        n=None if first else 1+((raw[0]>>3)&3) if g2 else 1+(raw[0]>>6)
        desc.append({"index":i,"cpu":addr,"offset":at,"raw":raw.hex(),"target":int.from_bytes(raw[1:],"little"),"group_size_if_requested":n})
    requested=set(names)|set(natural)
    if not first:
        index=1
        while index<count:
            requested.add(index);index+=desc[index]["group_size_if_requested"]
        requested.add(0)
    return sorted(requested),names,natural,desc

def build_nsfe(rom,driver,cmd,pal,unused):
    # O nono banco é exclusivo do leitor musical. Os oito bancos da janela original seguem intactos.
    bank=bytearray(range(8));bank[unused]=8
    vector=driver["init_cpu"];bootstrap=bytes.fromhex("a90f8d1540a9408d1740a9")+bytes((cmd,0x4c,vector&255,vector>>8))
    frame=struct.pack("<HHHBBBB",0x8000,0x8000+unused*4096,driver["tick_cpu"],int(pal),0,1,0)
    blocks=((b"INFO",frame),(b"BANK",bytes(bank)),(b"DATA",rom+bootstrap.ljust(4096,b"\0")),(b"NEND",b""))
    return b"NSFE"+b"".join(struct.pack("<I4s",len(v),k)+v for k,v in blocks)

def compact_spans(bitmap,offsets):
    out=[]
    for start in range(0,32768,8192):
        cursor=start
        while cursor<start+8192:
            if not bitmap[cursor]:cursor+=1;continue
            end=cursor+1
            while end<start+8192 and bitmap[end]:end+=1
            out.append([offsets[start//8192]+cursor-start,end-cursor]);cursor=end
    return out

def same_initial_execution(img,drv,cmd,pal):
    # The previous reader assigned A directly. Reuse an extraction only if both
    # entry conventions reach identical machine and bus state before branching.
    twins=[]
    for emulate_load in (False,True):
        b=OriginalBus(img,pal);c=MPU(memory=b,pc=drv["init_cpu"]);c.sp=0xfd;c.a=cmd
        if emulate_load:c.FlagsNZ(cmd)
        b[0x4015]=15;b[0x4017]=64;c.stPushWord(0x5eff);twins.append((c,b))
    (a,left),(b,right)=twins
    for _ in range(48):
        if a.pc!=b.pc:return False
        if (a.a,a.x,a.y,a.p,a.sp)==(b.a,b.x,b.y,b.p,b.sp):
            return (left.ram,left.apu,left.events,left.end_clock,left.dma,left.read_map)==(right.ram,right.apu,right.events,right.end_clock,right.dma,right.read_map)
        a.step();b.step()
    return False

def one(r,img,drv,cmd,names,observed,descriptors):
    rid=r["id"];pal=r["region"]=="Europe";hz=50.007 if pal else 60.099;b=base(r);key=f"cmd-{cmd:02x}"
    src=b/"Audio/Original"/rid/"comandos";dst=b/"Audio/Rendered"/rid/"comandos";mids=b/"Audio/MIDI"/rid/"comandos";path=src/(key+".json")
    signature=sha((r["sha256"]+file_sha(__file__)+file_sha(ROOT/"tools/cartridge_audio_layout.py")+str(cmd)).encode())
    if path.is_file():
        cached=read(path)
        previous=sha((r["sha256"]+"c7eb9eb76743407d8b23860fa1434c4a8048584d7524742c391eb3f4aa3ed628"+file_sha(ROOT/"tools/cartridge_audio_layout.py")+str(cmd)).encode())
        canonical=sha((r["sha256"]+"3eaaab2b117483bb0f7887a05190b8f8598a4d6d1717dc74e073aa8a26e96b3b"+file_sha(ROOT/"tools/cartridge_audio_layout.py")+str(cmd)).encode())
        eligible=cached.get("signature") in (signature,canonical)
        if not eligible and cached.get("signature")==previous:
            eligible=same_initial_execution(img,drv,cmd,pal)
        if eligible and all((ROOT/cached[k]).is_file() for k in ("native_trace","audio","midi","nsfe_reader")):
            cached.update(signature=signature,entry_instruction="LDA #comando; A, N e Z reproduzidos na entrada")
            cached.update(observed_requests=observed,labels_from_auxiliary_reference=names,status="pedido observado no jogo" if observed else "entrada de som executada no driver isolado")
            dump(path,dict(sorted(cached.items())));return cached
    bus=OriginalBus(img,pal);cpu=MPU(memory=bus,pc=drv["init_cpu"]);cpu.sp=0xfd;cpu.a=cmd;cpu.FlagsNZ(cmd)
    bus[0x4015]=15;bus[0x4017]=0x40;call(cpu,drv["init_cpu"]);start=bus.events;events=[];seen={};cycle=None;registers=bytearray()
    for f in range(12000):
        bus.clock=f*bus.cycles;bus.events=[];call(cpu,drv["tick_cpu"]);ev=(start+bus.events) if f==0 else bus.events
        events.append(ev)
        for addr,value in ev:registers.extend(struct.pack("<IHB",f,addr,value))
        # O contador do DMC é expresso em ciclos de CPU e faz parte do teste de repetição.
        h=bus.state_key(cpu)
        if h in seen:cycle=[seen[h]+1,f+1];break
        seen[h]=f
    assert events
    spans=compact_spans(bus.read_map,drv["source_offsets"]);used={i//4096 for i,v in enumerate(bus.read_map) if v}
    free=[i for i in range(8) if i not in used and (8+i) not in bus.dma]
    assert free,(rid,cmd,"Todas as páginas foram lidas durante a execução")
    harness=src/(key+".nsfe");write(harness,build_nsfe(img,drv,cmd,pal,free[0]))
    reg=src/(key+".apu.gz");write(reg,gzip.compress(registers,mtime=0))
    notes,_=tonal(events,hz,"NES");mid=mids/(key+".mid");write(mid,notes_to_midi(notes,hz))
    duration=max(1.25,len(events)/hz);file=dst/(key+".flac");file.parent.mkdir(parents=True,exist_ok=True)
    launch([ROOT/"vendor/ffmpeg/ffmpeg.exe","-hide_banner","-loglevel","error","-nostdin","-y","-f","libgme","-i",harness,
            "-map_metadata","-1","-t",f"{duration:.6f}","-c:a","flac",file],timeout=100)
    counter=Counter(addr for frame in events for addr,v in frame);des=cmd&63 if r["game"]=="gradius" else cmd
    item={"id":f"{rid}:native-audio:{cmd:02x}","rom_id":rid,"command":cmd,"entry_instruction":"LDA #comando; A, N e Z reproduzidos na entrada","signature":signature,"driver":drv,
          "labels_from_auxiliary_reference":names,"observed_requests":observed,"observed_request_fields":["trace","line","frame","stage_index","caller_cpu","caller_PRG"],
          "descriptor":descriptors[des] if des<len(descriptors) else None,"native_trace":rel(reg),"notes_by_channel":notes,"midi":rel(mid),
          "audio":rel(file),"nsfe_reader":rel(harness),"fps":hz,"ticks":len(events),"driver_cycle_start_end_exclusive":cycle,
          "stop":"estado do driver e registradores repetidos" if cycle else "limite de 12000 chamadas do driver","pcm_seconds":duration,
          "program_read_spans_file_offset_length":spans,"sound_only_extra_bank_cpu_page":free[0]+8,"possible_DMC_read_pages":sorted(bus.dma),
          "writes_by_APU_address":dict(sorted(counter.items())),"status":"pedido observado no jogo" if observed else "entrada de som executada no driver isolado",
          "pcm_engine":"Game Music Emu sobre a janela física da ROM; o banco auxiliar ocupa uma página livre de leitura do driver e do DMC.",
          "loop_scope":"Repetição do estado lógico do driver em ticks. Fase do oscilador e amostras PCM não participam desse denominador."}
    dump(path,dict(sorted(item.items())));return item

def run(r):
    img,drv=layout(r);commands,names,observed,ds=candidates(r,img,drv)
    src=base(r)/"Audio/Original"/r["id"]/"comandos";dump(src/"descritores.json",{"rom_id":r["id"],"driver":drv,"entries":ds})
    output=[]
    for cmd in commands:
        rec=one(r,img,drv,cmd,names[cmd],observed[cmd],ds)
        output.append({k:rec[k] for k in ("id","command","audio","midi","ticks","status","driver_cycle_start_end_exclusive")}|{"source":rel(src/f"cmd-{cmd:02x}.json")})
    dump(src/"index.json",output);print(r["id"],len(output),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--select");p.add_argument("--jobs",type=int,default=5);a=p.parse_args()
    games=[r for r in corpus() if r["platform"]=="NES"]
    if a.select:run(next(r for r in games if r["id"]==a.select))
    else:
        def work(r):
            return launch([PY,"-X","utf8",__file__,"--select",r["id"]],timeout=5400,log=ROOT/"logs"/("cart-audio-"+r["id"]+".log")).decode("utf8")
        with ThreadPoolExecutor(max_workers=a.jobs) as pool:
            for message in pool.map(work,games):print(message,flush=True)
