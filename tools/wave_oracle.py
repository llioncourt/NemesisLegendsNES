"""Segunda CPU para os 6.460 despachos e ensaio de saturação, com as janelas PRG integrais."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import struct
from common import ROOT,base,corpus,dump,launch,os,read,rel,sha,write
from mesen_isolated import executable
from cartridge_terrain import Layout
from world_events import settings

def build_reader(prg,pc,next_member):
    play=b"\xea\xa0\x00\xa2\x00\x20"+struct.pack("<H",pc)
    if next_member:
        play+=bytes.fromhex("addf07f009cedf0720")+struct.pack("<H",next_member)+bytes.fromhex("4ce807")
    play+=b"\x60"
    ram=bytes.fromhex("a9048dfc5f60").ljust(32,b"\xea")+play
    boot=bytes((0xa2,len(ram)-1))+bytes.fromhex("bd0ec09dc007ca10f74cc007")+ram
    banks=bytearray(range(8));banks[4]=8
    info=struct.pack("<HHHBBBB",0x8000,0xc000,0x07e0,0,0,1,0)
    blocks=((b"INFO",info),(b"BANK",bytes(banks)),(b"DATA",prg+boot.ljust(4096,b"\0")),(b"NEND",b""))
    return b"NSFE"+b"".join(struct.pack("<I4s",len(v),k)+v for k,v in blocks)

def run(task):
    r,s=task;rid=r["id"];raw=(ROOT/r["rom"]).read_bytes();prg=raw[r["prg_start"]:r["prg_start"]+r["prg_size"]]
    d=base(r)/"Validation"/rid/f"wave-oracle-{s+1:02}";d.mkdir(parents=True,exist_ok=True);flag=d/"validation.json"
    f=base(r)/"Stages/Spawns"/rid;source=read(f/"waves.json");events=[w for w in source["events"] if w["stage"]==s+1]
    independent={v["id"]:v for v in read(f/"native-dispatch.json")["events"]}
    cn=r["game"]=="gradius";g=r["game"]=="gradius2";jp=not cn and not g and r["region"]=="Japan"
    if cn:
        delta=source["reader_cpu"]-0xa2d1
        defs=dict(STAGE=0x19,TYPE=0x30c,ACTIVE=0x30c,STATE=0x10c,XPOS=0x36c,YPOS=0x32c,VARIANT=0x3ac,SLOTS=10)
        image=prg;pc=0xa2fe+delta;replay=0xa411+delta
        extra="local EXITS={"+",".join(str(i+delta) for i in (0xa3e3,0xa465,0xa4a5,0xa4ff))+"}\n"
    else:
        m=Layout(r,s);z=settings(m);o=events[0]["rom_offset"]-r["prg_start"];bank=o//16384
        assert all((v["rom_offset"]-r["prg_start"])//16384==bank for v in events)
        image=prg[bank*16384:(bank+1)*16384]+prg[-16384:]
        defs=dict(STAGE=z["SELECTOR"],TYPE=z["TYPE"],ACTIVE=z["ACTIVE"],STATE=z["ACTIVE"],XPOS=z["XPOS"],YPOS=z["YPOS"],VARIANT=0x6de if g else 0x529 if jp else 0x483,SLOTS=z["SLOTS"],
            AXIS=0x41 if jp else 0x40,VERT=int(m.vertical),ALLOC=0xf985 if g else 0xdc0a if jp else 0xdeda,FINISH=0xf9ae if g else 0xdc40 if jp else 0xdf10)
        pc=z["SPAWN"];replay=None;extra=""
    defs["SLOT"]=s;nsf=build_reader(image,pc,replay)
    cases=[]
    for v in events:
        a=v["cpu"] if cn else 32768+(v["rom_offset"]-r["prg_start"])%16384
        cases.append(f"{{{a},{v['chunk']},{v['scroll_px']},{v['count']}}}")
    src=(ROOT/"tools/wave_oracle.lua").read_text("utf8")
    config="\n".join(f"local {k}={v}" for k,v in defs.items())+"\n"+extra+"local CN="+str(cn).lower()+"\nlocal CASES={"+",".join(cases)+"}\n"
    signature=sha(nsf+(src+config).encode())
    if flag.is_file() and read(flag)["signature"]==signature:return
    reader=d/"reader.nsfe";script=d/"session.lua";out=d/"results.bin";write(reader,nsf);write(script,"local OUTPUT=[["+out.as_posix()+"]]\n"+config+src)
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=65",script,reader],timeout=90,env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),log=ROOT/"logs"/f"wave-oracle-{rid}-{s+1}.log")
    b=out.read_bytes();i=0;cases={}
    while i<len(b):
        nr,blocked,slot,n=struct.unpack_from("<HBBB",b,i);i+=5
        if n==0:
            assert slot==255 and (nr,blocked) not in cases
            cases[nr,blocked]=[]
        else:
            assert n==6 and b[i]==slot
            cases[nr,blocked].append(list(b[i:i+n]));i+=n
    assert i==len(b) and len(cases)==len(events)*2,(rid,s,len(cases),len(events))
    records=[]
    for j,v in enumerate(events,1):
        actual=cases[j,0];expected=independent[v["id"]]["members"]
        assert actual==expected,(rid,s,v["id"],actual,expected)
        records.append({"id":v["id"],"free_slots":len(actual),"full_slots":len(cases[j,1]),"members_under_pressure":cases[j,1]})
    dump(flag,{"signature":signature,"rom_id":rid,"rom_sha256":r["sha256"],"stage":s+1,"reader":rel(reader),"trace":rel(out),"window_sha256":sha(image),
               "native_rows":len(records),"events":records,"conditions":"O leitor de ensaio restaura os oito bancos de 4 KiB antes de chamar o código dos cartuchos. O segundo caso preenche todos os slots. Estado de jogo, subtipo e coordenadas provêm do despachante original."})
    print(rid,s+1,len(records),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);p.add_argument("--only",default="");p.add_argument("--stage",type=int);a=p.parse_args()
    todo=[(r,s) for r in corpus() if r["platform"]=="NES" and a.only in r["id"] for s in range(6 if r["game"]=="salamander" else 7) if a.stage is None or a.stage==s+1]
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:list(ex.map(run,todo))
