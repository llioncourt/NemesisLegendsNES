"""Segunda CPU e APU. Reexecuta cada comando dos cartuchos no Mesen até o mesmo limite de ticks."""
import argparse
import gzip
import os
import struct
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,file_sha,launch,read,rel,sha,write
from mesen_isolated import executable

def events(buf,n,hardware):
    out=[[] for _ in range(n)]
    for tick,addr,val in struct.iter_unpack("<iHB" if hardware else "<IHB",buf):
        s=0 if tick<0 else tick
        assert 0<=s<n
        out[s].append((addr,val))
    if not hardware:
        assert out[0][:2]==[(0x4015,15),(0x4017,64)]
        del out[0][:2]
    return out

def verify(task):
    r,path=task;v=read(path);cmd=v["command"];rid=r["id"];n=v["ticks"];marker=base(r)/"Validation"/rid/"sound-driver"/f"cmd-{cmd:02x}.json"
    h=ROOT/v["nsfe_reader"];native=ROOT/v["native_trace"];lua=ROOT/"tools/driver_oracle.lua"
    signature=sha((file_sha(h)+file_sha(native)+file_sha(lua)+str(n)).encode())
    final=marker.with_suffix(".apu.gz")
    if marker.is_file() and final.is_file() and read(marker)["signature"]==signature:return
    stage=ROOT/"cache"/"audio-oracle"/rid/f"{cmd:02x}";stage.mkdir(exist_ok=True,parents=True)
    raw=stage/"APU.bin";script=stage/"run.lua"
    write(script,f"local TRACE=[[{raw.as_posix()}]]\nlocal INIT={v['driver']['init_cpu']}\nlocal PLAY={v['driver']['tick_cpu']}\nlocal LIMIT={n}\n"+lua.read_text(encoding="utf8"))
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=220",script,h],
            env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=250,log=ROOT/"logs"/f"oracle-{rid}-{cmd:02x}.log")
    data=raw.read_bytes();write(final,gzip.compress(data,mtime=0));reference=events(gzip.decompress(native.read_bytes()),n,False);observed=events(data,n,True)
    gaps=[i for i in range(n) if reference[i]!=observed[i]]
    meta={"signature":signature,"rom_id":rid,"command":cmd,"ticks":n,"ticks_equal":n-len(gaps),"native_writes":sum(map(len,reference)),
          "mesen_writes":sum(map(len,observed)),"exact":not gaps,"first_different_ticks":[{"tick":i,"py65":reference[i],"Mesen":observed[i]} for i in gaps[:8]],
          "driver":v["driver"],"native_trace":rel(native),"hardware_trace":rel(final),"input_reader":rel(h),
          "method":"Mesen executou o driver da ROM dentro do leitor musical. O log começa na rotina nativa de inicialização e indexa cada escrita pela chamada periódica. A comparação exige ordem, registrador e valor idênticos no tick."}
    dump(marker,meta)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=5);p.add_argument("--select",default="");a=p.parse_args()
    roms=[r for r in corpus() if r["platform"]=="NES" and a.select in r["id"]]
    tasks=[(r,p) for r in roms for p in sorted((base(r)/"Audio/Original"/r["id"]/"comandos").glob("cmd-*.json"))]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(verify,tasks))
    for r in roms:
        d=base(r)/"Validation"/r["id"]/"sound-driver";q=[read(p) for p in sorted(d.glob("cmd-*.json"))]
        dump(d/"index.json",{"rom_id":r["id"],"commands":len(q),"exact":sum(v["exact"] for v in q),"ticks":sum(v["ticks"] for v in q),"equal_ticks":sum(v["ticks_equal"] for v in q),"tests":[v["command"] for v in q]})
        print(r["id"],len(q),sum(v["exact"] for v in q),flush=True)
