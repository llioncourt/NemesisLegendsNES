"""Segundo percurso de vídeo e observação dos comandos realmente pedidos aos drivers de áudio."""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,launch,read,rel,sha,write
from cartridge_audio_layout import layout
from terrain_trace import options,rows,stages
from mesen_isolated import executable

# Janelas de captura em quadros obtidas na calibração dos percursos, na ordem interna das fases.
HORIZONS={'nes-gradius2-0f0990bb5410ce29': [14023, 25329, 24513, 43681, 35275, 26967, 17761], 'nes-salamander-978843308bede6f1': [35388, 28441, 14066, 19128, 30662, 53042], 'nes-salamander-a606c6c4c6d81b72': [35388, 22469, 13900, 35038, 29320, 23130], 'nes-salamander-dc6e48dedfe85c7f': [28283, 30216, 14087, 19690, 34216, 49530], 'nes-salamander-fce0e800062bb97f': [26952, 25574, 14771, 17014, 35352, 24430]}

def run(task):
    r,s=task;rid=r["id"];simple=r["game"]=="gradius";g2=r["game"]=="gradius2"
    directory=base(r)/"Validation"/rid;d=directory/f"raster-{s+1:02d}";d.mkdir(parents=True,exist_ok=True)
    lua=ROOT/"tools";paths={n:(lua/n).read_text(encoding="utf8") for n in ("terrain_trace.lua","gauntlet.lua","battle_capture.lua","sound_watch.lua")}
    if simple:
        selector=0x19
        limit=9500
        src="""local mt=emu.memType;local frame=0
local function rd(a) return emu.read(a,mt.nesInternalRam)&255 end
local function mapped(a,m) local v=emu.convertAddress(a,m);return v and v.address or -1 end
"""+paths["sound_watch.lua"]+"""
emu.addEventCallback(function() emu.setInput({start=(frame==145 or frame==320 or frame==465),a=frame>330 and frame%6<3,b=frame>330 and frame%8<4},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame>=97 and frame<=530 then emu.write(SELECTOR,SLOT,mt.nesInternalRam) end
 if frame>=LIMIT then requests:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
        cfg={"SELECTOR":selector,"SLOT":s,"LIMIT":limit}
    else:
        limit=HORIZONS[rid][s]
        setup=paths["terrain_trace.lua"];start=setup.index("emu.addEventCallback(function()\n emu.setInput")
        end=setup.index("emu.addEventCallback(function()\n frame=frame+1",start)
        controls=paths["battle_capture.lua"];middle=controls[controls.index("emu.addEventCallback(function()"):controls.index("step:write")]
        if g2 and s==4:middle=paths["gauntlet.lua"]
        src=(setup[:start]+paths["sound_watch.lua"]+"\n"+middle+"\n"+setup[end:]).replace("frame%96==0","frame%32==0").replace("orderFile:close();","requests:close();orderFile:close();")
        cfg=dict(zip("READER ORDERZP SELECTOR PAGE SUB MODE GUARD THLO THHI".split(),options(r)),SLOT=s,LIMIT=limit)
    _,audio=layout(r);cfg.update(AUDIO_INIT=audio["init_cpu"],AUDIO_PRG=audio["init_PRG"])
    defs="\n".join(f"local {k}={v}" for k,v in cfg.items())+"\nlocal G2="+("true" if g2 else "false")+"\n"
    sig=sha((src+defs+rid).encode());done=d/"capture.json"
    if done.is_file() and read(done)["signature"]==sig:return
    script=d/"session.lua";write(script,"local OUT=[["+d.as_posix()+"]]\n"+defs+src)
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=380",script,ROOT/r["rom"]],
               env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=410,log=ROOT/"logs"/f"raster-{rid}-{s+1:02d}.log")
    req=rows(d/"audio.tsv");assert req
    if not simple:assert rows(d/"order.tsv") and rows(d/"profiles.tsv")
    dump(done,{"rom_id":rid,"requested_stage_zero":s,"signature":sig,"frames":limit,"requests":len(req),"audio_log":rel(d/"audio.tsv"),
               "midframe_raster":not simple,"profiles":rel(d/"profiles.tsv") if not simple else None,"config":cfg})
    print(rid,s+1,len(req),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);p.add_argument("--only",default="");a=p.parse_args()
    tasks=stages()+[(r,s) for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius" for s in range(7)]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(run,[t for t in tasks if a.only in t[0]["id"]]))
