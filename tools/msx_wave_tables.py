"""Tabelas dos cartuchos e ondas observadas. As janelas e os registros de ator têm identidades distintas."""
from collections import Counter,defaultdict
from pathlib import Path
import importlib.util
import struct
from common import ROOT,base,corpus,dump,read,rel
from terrain_trace import rows

def hardware(r,s):
    d=base(r)/"Validation"/r["id"]/f"wave-witness-{s:02}"
    a=rows(d/"trace.tsv")
    return rel(d/"trace.tsv"),[(no,{k:(v if k=="event" else int(v,0)) for k,v in row.items()}) for no,row in enumerate(a,2) if int(row["stage"])==s]

def cpu_image(raw):
    f=ROOT/"vendor/msx-gradius/tools/z80run.py"
    spec=importlib.util.spec_from_file_location("wave_z80",f);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    z=mod.Z80();z.carga(raw[:16384],0x4000)
    return z

def fixed_tables(r,raw,z,s,log,live):
    sal=r["game"]=="salamander";n2=r["game"]=="gradius2";packed=sal or n2;bank=14 if packed else 6
    z.carga(raw[bank*8192:(bank+2)*8192],0x8000)
    stage_addr,scroll=(0xe301,0xe302) if sal else (0xe201,0xe203) if n2 else (0xe361,0xe363)
    z.mem[stage_addr]=s
    result=[]
    for table in (0x85d1,0x85df) if sal else (0x9a67,) if n2 else (0x8000,):
        ptr=z._leer16(table+2*(s if packed else s-1));step=4 if packed else 3
        for i in range(90):
            pos=ptr+i*step;off=bank*8192+pos-0x8000
            assert 0x8000<=pos<0xc000
            rec=raw[off:off+step];word=int.from_bytes(rec[:2],"little")
            if word==65535:break
            native_pos=word&1023 if packed else word
            z.mem[scroll:scroll+2]=struct.pack("<H",native_pos);z.mem[0xf008:0xf00a]=struct.pack("<H",scroll)
            z.a=i;z.hl=table
            start,end=(0x7139,0x7165) if sal else (0x6f9a,0x6fc0) if n2 else (0x6dcd,0x6de4)
            z.corre_hasta(start,end,350)
            assert z.de==native_pos and z.hl==native_pos and z.c==rec[2] and (not packed or z.b==rec[3])
            typ=rec[2]&63 if packed else z.mem[0x7157+s]
            coord=rec[3] if packed else (rec[2]&31)*8
            witness=[{"line":n,"frame":v["frame"],"scroll":v["scroll"],"slot":v["ix"],"x":v["x"],"y":v["y"]} for n,v in live if v["event"]=="birth" and v["caller"]==(0x70fa if sal else 0x7148) and v["table"]==table and v["cursor"]==i and v["type"]==typ]
            result.append(dict(id=f"{r['id']}:spawn-table:{s}:{table:04x}:{i}",stage=s,kind="indexed",scroll=native_pos,scroll_px=native_pos*8,
                               axis="secundário" if sal and table==0x85df else "principal",type=typ,count=1,cross=coord,rom_offset=off,bytes=rec.hex(),
                               bank=bank,reader_cpu=start,pointer_table=table,table_index=i,live=witness,trace=log,validation="leitor Z80 e registros de coordenadas e tipo"))
        else:raise ValueError((s,table,"sentinela"))
    if n2:
        # 6F95 immediately calls the allocator after the equality test. Discard
        # collisions of the key if two records could explain the same birth.
        keys=Counter((v["scroll"],v["type"],v["cross"]) for v in result)
        for t in result:
            key=(t["scroll"],t["type"],t["cross"])
            t["live"]=[dict(line=i,frame=v["frame"],scroll=v["scroll"],slot=v["ix"],x=v["x"],y=v["y"])
                       for i,v in live if keys[key]==1 and v["event"]=="birth" and v["caller"]==0x6f98
                       and (v["scroll"],v["type"],v["y"])==key]
    return result

def classic(r,raw,s,log,live):
    recs=[];births=defaultdict(list)
    for n,v in live:
        if v["event"]=="birth" and v["caller"]==0xa4f8:births[v["group_id"]].append((n,v))
    z=cpu_image(raw)
    z.carga(raw[3*8192:4*8192],0xa000)
    observed=set()
    for n,v in live:
        if v["event"]!="group":continue
        g=v["group_id"]
        assert g>0 and g not in observed;observed.add(g)
        initial=0xa5af+s;pair=z.mem[initial]
        assert v["param"]==z.mem[0xa563]==6 and v["type"] in (pair>>4,pair&15)
        source=3*8192+initial-0xa000
        b=births[g]
        assert all(w["type"]==v["type"] and w["x"]==240 and w["y"]==v["y"] for _,w in b)
        recs.append(dict(id=f"{r['id']}:wave-sequence:{s}:{g}",stage=s,kind="group",scroll=v["scroll"],scroll_px=v["scroll"]*8,
                         type=v["type"],count=v["param"],cross=v["y"],live=[dict(line=j,frame=w["frame"],slot=w["ix"],x=w["x"],y=w["y"]) for j,w in b],
                         axis="principal",rom_offset=source,bytes=raw[source:source+1].hex(),reader_cpu=0xa50e,
                         allocation_cpu=0x6a72,group_line=n,frame=v["frame"],trace=log,validation="Z80 registrou grupo, altura e seis vagas previstas; cada criação bem-sucedida possui slot"))
    if s==7:
        off=3*8192+0xf3f
        for i in range(64):
            word=struct.unpack_from("<H",raw,off+2*i)[0]
            if word==65535:break
            sc=word&511;cross=(word>>11)*8
            recs.append(dict(id=f"{r['id']}:spawn-table:7:af3f:{i}",stage=s,kind="indexed",scroll=sc,scroll_px=sc*8,type=13,count=1,cross=cross,axis="principal",
                    rom_offset=off+2*i,bytes=raw[off+2*i:off+2*i+2].hex(),reader_cpu=0xaf2c,variant=(word>>9)&3,
                    live=[dict(line=n,frame=v["frame"],slot=v["ix"],x=v["x"],y=v["y"]) for n,v in live if v["event"]=="birth" and v["type"]==13 and v["scroll"]==sc and v["y"]==cross],
                    trace=log,validation="registro fixo de nove bits de scroll em AF3F"))
        else:raise ValueError("sentinela AF3F")
    return recs

def main():
    for r in corpus():
        if r["platform"]!="MSX":continue
        g=r["game"];d=base(r)/"Stages/Spawns"/r["id"];d.mkdir(parents=True,exist_ok=True)
        raw=(ROOT/r["rom"]).read_bytes();z=cpu_image(raw)
        events=[];routes=[]
        count={"salamander":7,"gradius":12,"nemesis3":11,"gradius2":12}[g]
        for s in range(0 if g=="gradius2" else 1,count if g=="gradius2" else count+1):
            log,live=hardware(r,s);births=[v for _,v in live if v["event"]=="birth"]
            routes.append(dict(stage=s,trace=log,requests=sum(v["event"]=="request" for n,v in live),births=len(births),actor_types=dict(sorted(Counter(v["type"] for v in births).items())),
                               callers=dict(sorted(Counter(f"{v['caller']:04x}" for v in births).items()))))
            if g=="gradius":events.extend(classic(r,raw,s,log,live))
            elif g in ("salamander","nemesis3"):events.extend(fixed_tables(r,raw,z,s,log,live))
            else:
                if s<=8:events.extend(fixed_tables(r,raw,z,s,log,live))
                p=d/f"stage-{s:02}.json";a=read(p)
                for i,(t,x,y,param,loop) in enumerate(a["objects"]):
                    events.append(dict(id=f"{r['id']}:spawn:{s}:{i}",stage=s,kind="object_table",scroll=x//8,scroll_px=x,axis="principal",type=t,count=1,cross=y,
                                parameter=param,second_loop=loop,table=a["table"],reader=a["reader"],source=rel(p),trace=log,live=[],
                                validation="registro na ROM; classe de gerador, vínculo individual com o slot pendente"))
        dump(d/"wave-index.json",{"rom_id":r["id"],"rom_sha256":r["sha256"],"events":events,"routes":routes})
        print(g,len(events),sum(len(x["live"]) for x in events),sum(v["births"] for v in routes),flush=True)
if __name__=="__main__":main()
