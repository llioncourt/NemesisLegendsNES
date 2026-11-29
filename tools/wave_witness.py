"""Observa o disparo de registros e as alocações concluídas pelo cartucho durante os 59 percursos do NES."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,launch,os,read,rel,sha,write
from mesen_isolated import executable
from world_events import settings
from cartridge_terrain import Layout
from world_raster import HORIZONS
from terrain_trace import rows

def run(task):
    r,s=task;rid=r["id"];d=base(r)/"Validation"/rid/f"wave-witness-{s+1:02}"
    d.mkdir(parents=True,exist_ok=True)
    rom=(ROOT/r["rom"]).read_bytes();prg=rom[r["prg_start"]:r["prg_start"]+r["prg_size"]]
    lua=ROOT/"tools";hook=(lua/"wave_witness.lua").read_text("utf8")
    cn=r["game"]=="gradius";gv=r["game"]=="gradius2"
    cfg=dict(SLOT=s);extra=""
    if cn:
        src=(lua/"cnrom_route.lua").read_text("utf8")
        branch=bytes.fromhex("a51bc9819004a9008560a978854ca9028d0001")
        assert prg.count(branch)==1
        origin=prg.index(branch)+32768
        origin_load=read(base(r)/"Stages/Spawns"/rid/"waves.json")["reader_cpu"]
        delta=origin_load-0xa2d1
        exits=[a+delta for a in (0xa3e3,0xa465,0xa4a5,0xa4ff)]
        assert all(prg[a-32768]==0x60 for a in exits) and prg[0xa346+delta-32768]==0xc8
        cfg.update(LIMIT=28000,DEATH=origin,DEATH_TAIL=origin+36,SELECTOR=0x19,TRIGGER=0xa346+delta,TYPE=0x30c,ACTIVE=0x10c,XPOS=0x36c,YPOS=0x32c,VARIANT=0x3ac)
        adv=[32768+i for i in range(len(prg)-1) if prg[i:i+2]==bytes.fromhex("e619")]
        extra+="local ADVANCES={"+",".join(map(str,adv))+"}\nlocal RETURNS={"+",".join(map(str,exits))+"}\n"
        src=src[:src.index("local function note(")]+ "local function note() end\n"+hook+"\n"+src[src.index("local protected="):src.index(" local key=state+")]+"""
 if (changed and frame>=changed+3) or frame>=LIMIT then close_waves();emu.stop(0) end
end,emu.eventType.endFrame)
"""
        src=src[:src.index("local camera=")]+src[src.index("local function rd("):]
    else:
        m=Layout(r,s);sett=settings(m)
        cfg.update(SELECTOR=sett["SELECTOR"],GUARD=sett["GUARD"],TRIGGER=sett["SPAWN"],TYPE=sett["TYPE"],ACTIVE=sett["ACTIVE"],XPOS=sett["XPOS"],YPOS=sett["YPOS"],WORLD=sett["SPAWNPAGE"],CURSOR=sett["CURSOR"],
                   ALLOC=0xf985 if gv else 0xdc0a if m.jp else 0xdeda,FINISH=0xf9ae if gv else 0xdc40 if m.jp else 0xdf10,VARIANT=0x6de if gv else 0x529 if m.jp else 0x483,LIMIT=HORIZONS[rid][s])
        fixed=prg[-16384:]
        assert fixed[cfg["FINISH"]-49152:cfg["FINISH"]-49152+2]==bytes.fromhex("c609")
        controls=(lua/"battle_capture.lua").read_text("utf8")
        controls=controls[controls.index("emu.addEventCallback(function()"):controls.index("step:write")]
        if gv and s==4:controls=(lua/"gauntlet.lua").read_text("utf8")
        extra+="local VERT="+str(m.vertical).lower()+"\n"
        src="""local mt=emu.memType
local frame=0
local function rd(a) return emu.read(a,mt.nesInternalRam)&255 end
"""+hook+"\n"+controls+"""
emu.addEventCallback(function()
 frame=frame+1
 if frame>96 and frame<=530 then
  emu.write(SELECTOR,SLOT,mt.nesInternalRam)
  if G2 then emu.write(0x50,SLOT,mt.nesInternalRam) end
 end
 if frame>330 then emu.write(GUARD,G2 and 1 or 90,mt.nesInternalRam) end
 if frame>=LIMIT then close_waves();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    defs="\n".join(f"local {k}={v}" for k,v in cfg.items())+"\nlocal CN="+str(cn).lower()+"\nlocal G2="+str(gv).lower()+"\n"+extra
    flag=d/"capture.json";sig=sha((defs+src+r["sha256"]).encode())
    if flag.is_file() and read(flag)["signature"]==sig:return
    script=d/"session.lua";write(script,"local OUT=[["+d.as_posix()+"]]\n"+defs+src)
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=440",script,ROOT/r["rom"]],env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=470,log=ROOT/"logs"/f"wave-witness-{rid}-{s+1}.log")
    tr=rows(d/"triggers.tsv");birth=rows(d/"members.tsv")
    assert tr and birth,(rid,s,len(tr),len(birth))
    for t in tr:
        off=int(t["prg"]);assert list(prg[off:off+2])==[int(t["first"]),int(t["command"])]
    assert all(1<=int(t["seq"])<=len(tr) for t in birth)
    dump(flag,{"signature":sig,"rom_id":rid,"rom_sha256":r["sha256"],"stage":s+1,"trigger_cpu":cfg["TRIGGER"],"controls":"seleção de fase e proteção em RAM","triggers":len(tr),"births":len(birth),"events_file":rel(d/"triggers.tsv"),"members_file":rel(d/"members.tsv")})
    print(rid,s+1,len(tr),len(birth),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--jobs",type=int,default=4);ap.add_argument("--only",default="");a=ap.parse_args()
    tasks=[(r,s) for r in corpus() if r["platform"]=="NES" and a.only in r["id"] for s in range(6 if r["game"]=="salamander" else 7)]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(run,tasks))
