"""Ensaios das entradas de áudio adicionais identificadas nas tabelas dos cartuchos."""
import gzip
import struct
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from common import *
from msx import initialize
from music import notes_to_midi,tonal

def run(r):
    rom,pkg=initialize(r);import musica,paginas
    cfg=musica.CFG;engine=musica.motor_musica;rid=r["id"];b=base(r);target=b/"Audio/SFX"/rid
    known={x[0] for x in cfg["piezas"]};game=r["game"];items=[]
    if game=="nemesis3":
        ns=sorted({2,*range(0x0f,0x38),0x4d,0x52,0x53});ptr=None
    else:
        bank,table,limit={"gradius":(7,0x8328,79),"gradius2":(4,0x6612,67),"salamander":(4,0x663e,89)}[game]
        ns=range(1,limit+1);ptr=bank*8192+table-paginas.ORG[bank]
    for n in ns:
        item={"cmd":n,"rom_id":rid,"dispatch_cpu":cfg["pide"]}
        if ptr is not None:
            offset=ptr+2*n;addr=int.from_bytes(rom[offset:offset+2],"little")
            item.update(pointer_offset=offset,header_cpu=addr)
            if game=="gradius" and n>=77:item["status"]="entrada aponta para enchimento p08:A3DE";items.append(item);continue
        if n in known:
            item["status"]="driver catalogado";item["metadata"]=rel(b/"Audio/Original"/rid/f"cmd-{n:02x}.json");items.append(item);continue
        dst=target/f"cmd-{n:02x}.json";target.mkdir(parents=True,exist_ok=True)
        if not dst.exists():
            limit=1800;frames,loop=engine.ejecuta(cfg,rom,n,maximo=limit)
            writes=b"".join(struct.pack("<IHB",i,addr,v) for i,fr in enumerate(frames) for addr,v in fr)
            trace=target/f"cmd-{n:02x}.regs.gz";write(trace,gzip.compress(writes,mtime=0))
            notes,waves=tonal(frames,cfg["hz"],"MSX",cfg.get("psg0"))
            mid=b/"Audio/MIDI"/rid/f"sweep-{n:02x}.mid";write(mid,notes_to_midi(notes,cfg["hz"]))
            pcm=engine.sintetiza(frames,cfg["hz"],cfg.get("psg0"));audio=b/"Audio/Rendered"/rid/f"sweep-{n:02x}.wav";audio.parent.mkdir(parents=True,exist_ok=True)
            with wave.open(str(audio.with_suffix(".part")),"wb") as w:
                w.setparams((1,2,engine.MUESTREO,0,"NONE",""));w.writeframes(pcm.astype("<i2").tobytes())
            os.replace(audio.with_suffix(".part"),audio)
            kind="efeito" if ((game=="gradius" and n<0x16) or (game=="gradius2" and n<0x28) or (game=="nemesis3" and (n==2 or 0x0f<=n<=0x37))) else "comando de áudio"
            dump(dst,dict(item,id=f"{rid}:sweep:{n:02x}",category=kind,name=f"{kind.capitalize()} {n:02X}",frames=len(frames),limit_frames=limit,loop_candidate_frame=loop,events=rel(trace),notes_by_channel=notes,waveforms_hex=waves,wav=rel(audio),midi=rel(mid),fps=cfg["hz"],register_event_count=len(writes)//7))
        item["status"]="executado";item["metadata"]=rel(dst);items.append(item)
    dump(target/"index.json",items);print(rid,len(items),flush=True)
if __name__=="__main__":
    if len(sys.argv)>1:run(next(r for r in corpus() if r["id"]==sys.argv[1]))
    else:
        def task(r):return launch([PY,"-X","utf8",__file__,r["id"]],timeout=1500,log=ROOT/"logs"/(r["id"]+"-sweep.log")).decode().strip()
        with ThreadPoolExecutor(max_workers=4) as pool:
            for x in pool.map(task,[r for r in corpus() if r["platform"]=="MSX"]):print(x,flush=True)
