"""Executa o despachante 6502 com a ROM e slots livres, por ocorrência e revisão."""
from collections import Counter
import struct
from py65.devices.mpu6502 import MPU
from common import ROOT,base,corpus,dump,read,rel
from world_events import settings
from cartridge_terrain import Layout

def execute(cpu,entry,watch,limit=7000):
    cpu.sp=0xff;cpu.stPushWord(0x7ef);cpu.pc=entry;cpu.p=0x20
    for _ in range(limit):
        if cpu.pc==0x7f0:return
        if cpu.pc in watch:watch[cpu.pc](cpu)
        cpu.step()
    raise ValueError(("despacho sem retorno",hex(entry),hex(cpu.pc)))

def stage(r,s,events,prg,source):
    cn=r["game"]=="gradius";g2=r["game"]=="gradius2"
    jp=not g2 and not cn and r["region"]=="Japan"
    if cn:
        delta=source["reader_cpu"]-0xa2d1
        exits={pc+delta for pc in (0xa3e3,0xa465,0xa4a5,0xa4ff)}
        fix=dict(TYPE=0x30c,XPOS=0x36c,YPOS=0x32c,ACTIVE=0x10c,VARIANT=0x3ac)
    else:
        m=Layout(r,s);fix=settings(m)
        fix["VARIANT"]=0x6de if g2 else 0x529 if jp else 0x483
        alloc,finish=(0xf985,0xf9ae) if g2 else (0xdc0a,0xdc40) if jp else (0xdeda,0xdf10)
    out=[]
    for e in events:
        off=e["offset"] if cn else e["rom_offset"]
        ptr=off-r["prg_start"]
        assert prg[ptr:ptr+len(e["record"])]==bytes(e["record"])
        mem=bytearray(65536);cpu=MPU(memory=mem);born=[]
        def record(slot):
            born.append([slot,*[mem[fix[f]+slot] for f in ("TYPE","XPOS","YPOS","ACTIVE","VARIANT")]])
        if cn:
            mem[0x8000:]=prg;pc=0xa2fe+delta;mem[0x19]=s;mem[0x1b]=0x80;mem[0x61]=2*e["chunk"]
            struct.pack_into("<H",mem,0x6a,e["cpu"]);struct.pack_into("<H",mem,0x3e,e["scroll_px"])
            watch={p:(lambda c:record(c.x)) for p in exits}
            execute(cpu,pc,watch)
            if e["mode"]=="formation":
                for _ in range(e["count"]-1):execute(cpu,0xa411+delta,watch)
            assert struct.unpack_from("<H",mem,0x6a)[0]==e["cpu"]+len(e["record"])
        else:
            bank=ptr//16384;mem[0x8000:0xc000]=prg[bank*16384:(bank+1)*16384];mem[0xc000:]=prg[-16384:]
            addr=0x8000+ptr%16384
            struct.pack_into("<H",mem,10,addr)
            mem[fix["SELECTOR"]]=s;mem[0x41 if jp else 0x40]=int(m.vertical)
            cpu.y=0;slot=[]
            def begin(c):slot.append(c.x)
            def end(c):
                if slot:record(slot.pop())
            execute(cpu,fix["SPAWN"],{alloc:begin,finish:end})
            assert mem[fix["CURSOR"]]==len(e["record"])
        if len(born)!=e["count"]:raise AssertionError((r["id"],e["id"],"alocações",len(born),e["count"]))
        out.append(dict(id=e["id"],source_offset=off,count=len(born),members=born))
    return out

def main():
    for r in corpus():
        if r["platform"]!="NES":continue
        d=base(r)/"Stages/Spawns"/r["id"];source=read(d/"waves.json");events=source["events"];raw=(ROOT/r["rom"]).read_bytes();prg=raw[r["prg_start"]:r["prg_start"]+r["prg_size"]]
        result=[]
        for s in range(6 if r["game"]=="salamander" else 7):
            result.extend(stage(r,s,[e for e in events if e["stage"]==s+1],prg,source))
        dump(d/"native-dispatch.json",{"rom_id":r["id"],"rom_sha256":r["sha256"],"mode":"ensaio controlado do leitor original 6502, com espaço livre para atores, scroll transversal e contadores auxiliares em zero","fields":["slot","type","x","y","state","variant"],"events":result})
        print(r["id"],len(result),sum(v["count"] for v in result),flush=True)
if __name__=="__main__":main()
