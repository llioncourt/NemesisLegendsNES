"""Liga a última formação do campo solar à ave de fogo nas duas plataformas."""
from collections import Counter
import csv
import io
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image,ImageDraw
from common import ROOT,base,corpus,dump,launch,os,read,rel,sha,write
from terrain_trace import rows
from mesen_isolated import executable
from encounters import frames

def capture(r,blocked):
    rid=r["id"];d=base(r)/"Validation"/rid/"solar-wave"/("bloqueio" if blocked else "controle");d.mkdir(parents=True,exist_ok=True)
    waves=read(base(r)/"Stages/Spawns"/rid/"waves.json")["events"]
    event=[e for e in waves if e["stage"]==1][-1]
    assert event["type"]==59 and event["count"]==1
    v=dict(SLOT=0,SELECTOR=0x63,GUARD=0x4f8,CURSOR=0x7c,TRIGGER=0xf93d,JSR=0xf968,ACTIVE=0x5d0,EXIT=0xf9b5,WORLD=0x78,CHUNK=event["chunk"],PRG=event["rom_offset"]-r["prg_start"],BLOCK=int(blocked))
    t=(ROOT/"tools/arena_wave.lua").read_text("utf8").replace("local locked=false","local locked=false;local oldflags")
    t=t.replace("restore=mem(ACTIVE,17","oldflags=rd(0x0c);emu.write(0x0c,0,mt.nesInternalRam);restore=mem(ACTIVE,18").replace("for k=0,16","for k=0,17")
    t=t.replace("if restore then for", "if restore then emu.write(0x0c,oldflags,mt.nesInternalRam);for").replace("JSR+3,JSR+3","0xf9b6,0xf9b6")
    t=t.replace("emu.write(SELECTOR,SLOT,mt.nesInternalRam) end","emu.write(SELECTOR,SLOT,mt.nesInternalRam);emu.write(0x50,SLOT,mt.nesInternalRam) end")
    t=t.replace("emu.write(GUARD,90,mt.nesInternalRam)","emu.write(GUARD,1,mt.nesInternalRam)")
    control=(ROOT/"tools/battle_capture.lua").read_text("utf8");control=control[control.index("emu.addEventCallback(function()"):control.index("step:write")]
    src="local G2=true\n"+"\n".join(f"local {k}={val}" for k,val in v.items())+"\n"+t.replace("CONTROLS",control)
    sig=sha((src+rid).encode());flag=d/"capture.json"
    if flag.is_file() and read(flag)["signature"]==sig:return
    script=d/"run.lua";write(script,"local OUT=[["+d.as_posix()+"]]\n"+src)
    with executable() as exe:
        launch([exe,"--testRunner","--doNotSaveSettings","--enableStdout","--timeout=160",script,ROOT/r["rom"]],timeout=185,env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),log=ROOT/"logs"/f"solar-wave-{int(blocked)}.log")
    a=rows(d/"activation.tsv");assert len(a)==1
    dump(flag,{"rom_id":rid,"sha256":r["sha256"],"signature":sig,"wave":event["id"],"frame":int(a[0]["frame"]),"wire":rel(d/"arena.wire"),"condition":"todos os slots ocupados e bits de substituição desligados durante a consulta de alocação desta onda" if blocked else "alocação original"})

def run():
    roms=corpus();r=next(r for r in roms if r["platform"]=="NES" and r["game"]=="gradius2");m=next(r for r in roms if r["platform"]=="MSX" and r["game"]=="nemesis3")
    with ThreadPoolExecutor(2) as ex:list(ex.map(lambda x:capture(r,x),(False,True)))
    d=base(r)/"Validation"/r["id"]/"solar-wave";control=read(d/"controle/capture.json");exp=read(d/"bloqueio/capture.json");assert control["frame"]==exp["frame"]
    ca=list(frames(ROOT/control["wire"]));ex=list(frames(ROOT/exp["wire"]));assert ca[0][1:7]==ex[0][1:7] and len(ca)==len(ex)
    panel=Image.new("RGB",(1024,432),(18,25,32));draw=ImageDraw.Draw(panel);stats=[]
    for idx,arr in enumerate((ca,ex)):
        for q in arr:
            dt=q[1]-control["frame"]
            if dt not in (0,128,512,1024,1536,2048):continue
            im=Image.open(io.BytesIO(q[7])).convert("RGB")
            yy,xx=np.indices((240,256));rgb=np.asarray(im,dtype=int);rr,gg,bb=rgb.transpose(2,0,1)
            # Warm, bright colored pixels in the playable field are paired with
            # the native actor slot. Identical terrain at entry is the negative control.
            ink=(rr>=150)&(rr>=gg+20)&(gg>=bb+15)&(yy>12)&(yy<208)&(xx>72)
            ys,xs=np.nonzero(ink);bbox=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())] if len(ys) else None
            a=q[4];slot=[k for k in range(18) if a[0x5d0+k] and a[0x684+k]==59]
            stats.append(dict(tick=dt,frame=q[1],condition="blocked" if idx else "control",actual_slots=slot,ink=int(ink.sum()),box=bbox,wire_offset=q[0],png_sha256=sha(q[7])))
            if dt in (128,512,1024,1536):
                left=(128,512,1024,1536).index(dt)*256;top=idx*216;panel.paste(im.crop((0,0,256,198)),(left,top+18))
                draw.text((left+4,top+1),("Alocação suprimida" if idx else "Controle")+f"  +{dt}",fill="#dcebee")
    plate=d/"comparacao.png";panel.save(plate)
    scene_file=base(m)/"Stages/Maps"/m["id"]/"cena-01/cena.json";scene=read(scene_file);route=(ROOT/scene["selected_run"]).parent
    events=rows(route/"events.tsv");seen=[]
    for i,v in enumerate(events[1:],1):
        if int(v["stage"])==1 and int(v["boss"])==6 and int(events[i-1]["boss"])!=6 and int(v["frame"])>400:
            seen.append(dict(frame=int(v["frame"]),line=i+2,scroll=int(v["scroll"]),prior_boss=int(events[i-1]["boss"])))
    assert seen and scene["boss"]["type"]==6
    mfile=base(m)/"Validation"/m["id"]/"solar-wave-entry.json"
    mid=m["id"]+":arena-entry:solar";dump(mfile,{"id":mid,"stage":1,"boss":scene["boss"]["id"],"trace":rel(route/"events.tsv"),"actual_openMSX":seen,"scene":rel(scene_file),"rom_sha256":m["sha256"]})
    proof={"rom_id":r["id"],"stage":1,"msx":mid,"nes":control["wave"],"MSX_activation":rel(mfile),"boss_NES":r["id"]+":boss:arena-01","boss_MSX":scene["boss"]["id"],"plate":rel(plate),"control":control["wire"],"blocked":exp["wire"],"same_pretrigger_state":True,"frames":stats}
    a=[v for v in stats if v["condition"]=="control" and v["tick"]>=512];b=[v for v in stats if v["condition"]=="blocked" and v["tick"]>=512]
    assert len(a)==len(b)==4 and all(v["actual_slots"] and v["ink"]>1000 for v in a) and all(not v["actual_slots"] and v["ink"]<50 for v in b)
    proof.update(qualified=True,classification="ADAPTED",role="entrada da ave de fogo após o campo solar",differential_test=rel(d/"effect.json"))
    dump(d/"effect.json",proof);print([(v["condition"],v["tick"],v["actual_slots"],v["ink"]) for v in stats],flush=True)
if __name__=="__main__":run()
