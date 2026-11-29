"""Coleta o barramento durante quadros delimitados, na revisão indicada do NES."""
import argparse,os
from concurrent.futures import ThreadPoolExecutor
from common import *
from mesen_isolated import executable
def record(r,s,periods):
    area=ROOT/"cache/map-probes"/r["id"]/(str(s)+"-"+'_'.join(f'{a}-{z}' for a,z in periods))
    area.mkdir(parents=True,exist_ok=True)
    config=(f"local OUT=[[{area.as_posix()}]]\nlocal SLOT={s}\nlocal WINDOWS="+ "{"+",".join("{%d,%d}"%p for p in periods)+"}"
        +("\nlocal GUARD,GUARDVAL=0x4f8,1\nlocal SELECTORS={0x50,0x63}" if r["game"]=="gradius2" else "\nlocal GUARD,GUARDVAL=%d,90\nlocal SELECTORS={0x30}"%(0x74 if r["region"]=="Japan" else 0x84))+"\n")
    src=ROOT/"tools/map_probe.lua";sig=sha((r["sha256"]+config).encode()+src.read_bytes())
    flag=area/"complete.json"
    if not flag.exists() or read(flag)["signature"]!=sig:
        script=area/"session.lua";write(script,config+src.read_text(encoding="utf8"))
        with executable() as exe:launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=250",script,ROOT/r["rom"]],env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=290,log=area/"emulator.log")
        bus=area/"bus.bin";assert bus.stat().st_size>0 and bus.stat().st_size%10==0
        dump(flag,{"signature":sig,"rom_id":r["id"],"zero_based_stage":s,"windows":periods,"file":rel(bus),"format":"<H B H B H B B: frame, operation, CPU PC, PC physical 8K PRG bank, bus address, bus physical bank (255 for RAM), value"})
    print(rel(area),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--games",nargs="+",required=True);p.add_argument("--slots",type=int,nargs="+",default=[0]);p.add_argument("--windows",nargs="+",default=["1150:1190","2600:2640","4800:4840"]);args=p.parse_args()
    aliases={"g2":"nes-gradius2-0f0990bb5410ce29"};roms=[r for r in corpus() if r["platform"]=="NES" and any(r["id"].startswith(aliases.get(k,k)) or r["sha256"].startswith(k) for k in args.games)]
    assert len(roms)==len(args.games)
    periods=[tuple(map(int,w.split(':'))) for w in args.windows]
    with ThreadPoolExecutor(max_workers=5) as pool:list(pool.map(lambda rs:record(*rs,periods),[(r,s) for r in roms for s in args.slots]))
