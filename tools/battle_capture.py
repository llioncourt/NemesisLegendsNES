"""Capturas das arenas, rolagem parada e mudanças de fase em um segundo roteiro de controle."""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,dump,launch,read,rel,sha,write
from terrain_trace import stages
from mesen_isolated import executable

def run(task,gauntlet=False):
    r,s=task;g2=r["game"]=="gradius2";jp=not g2 and r["region"]=="Japan"
    b=base(r);d=b/"Validation"/r["id"]/(f"gauntlet-{s+1:02d}" if gauntlet else f"battle-{s+1:02d}");d.mkdir(parents=True,exist_ok=True)
    p=read(b/"Stages/Events"/r["id"]/f"progression-{s+1:02d}.json");last=p["progression"]["thresholds"][-1]["page"]
    cfg=dict(SELECTOR=0x63 if g2 else 0x30,GUARD=0x4f8 if g2 else 0x74 if jp else 0x84,
             WORLD=0x78 if g2 else 0x45 if jp else 0x44,PIX=0x77 if g2 else 0x44 if jp else 0x43,
             ORD=p["progression"]["ordinal_register"],SLOT=s,ENDING=last,LIMIT=62000)
    lua=ROOT/"tools/battle_capture.lua";defs="\n".join(f"local {key}={item}" for key,item in cfg.items())+"\nlocal G2="+("true" if g2 else "false")+"\n"
    source=lua.read_text(encoding="utf8")
    if gauntlet:
        start=source.index("emu.addEventCallback(function()");end=source.index("step:write",start)
        source=source[:start]+(ROOT/"tools/gauntlet.lua").read_text(encoding="utf8")+"\n"+source[end:]
    sig=sha((source.encode() if gauntlet else lua.read_bytes())+defs.encode()+r["sha256"].encode());flag=d/"battle.json"
    if flag.exists() and read(flag)["signature"]==sig:return
    script=d/"session.lua";write(script,"local OUT=[["+d.as_posix()+"]]\n"+defs+source)
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=420",script,ROOT/r["rom"]],
               env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=455,log=ROOT/"logs"/f"{d.name}-{r['id']}.log")
    f,changed=map(int,(d/"end.tsv").read_text().split())
    assert f>750 and (d/"late.wire").stat().st_size>0
    dump(flag,{"rom_id":r["id"],"stage":s+1,"signature":sig,"configuration":cfg,"hardware":rel(d/"late.wire"),"timeline":rel(d/"progress.tsv"),
               "last_frame":f,"first_stage_index_change":changed if changed>=0 else None,"wire_format":"igual ao video.wire do ensaio contínuo",
               "stimulus":"seleção e proteção do jogador em RAM; mira segue inimigos ativos e prioriza o olho do chefe cerebral" if gauntlet else "seleção e proteção do jogador em RAM, controle em duas direções e tiro rápido. Captura a cada 64 quadros nas arenas, com amostras espaçadas no restante da rota."})
    print(r["id"],s+1,f,changed,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);p.add_argument("--select",default="");p.add_argument("--gauntlet",action="store_true");a=p.parse_args()
    if a.gauntlet:run(next(t for t in stages() if t[0]["game"]=="gradius2" and t[1]==4),True)
    else:
        with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(run,[t for t in stages() if a.select in t[0]["id"]]))
