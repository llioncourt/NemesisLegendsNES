"""Mede a consequência de impedir apenas a alocação da última onda nas duas primeiras arenas."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import io
from PIL import Image
import numpy as np
from common import ROOT,base,corpus,dump,launch,os,read,rel,sha,write
from cartridge_terrain import Layout
from world_events import settings
from mesen_isolated import executable
from terrain_trace import rows
from encounters import frames

def trace(task):
    r,s,blocked=task;rid=r["id"];b=base(r);m=Layout(r,s);z=settings(m);jp=m.jp
    d=b/"Validation"/rid/f"arena-wave-{s+1:02}"/("bloqueio" if blocked else "controle");d.mkdir(parents=True,exist_ok=True)
    waves=[v for v in read(b/"Stages/Spawns"/rid/"waves.json")["events"] if v["stage"]==s+1];end=waves[-1]
    if s==5:
        # The final arena precedes the scroll-powered escape sequence.
        candidates=[v for v in waves if v["type"]==0x66]
        assert len(candidates)==1;end=candidates[0]
    defs=dict(BLOCK=int(blocked),SLOT=s,SELECTOR=z["SELECTOR"],WORLD=z["SPAWNPAGE"],GUARD=z["GUARD"],ACTIVE=z["ACTIVE"],CURSOR=z["CURSOR"],
              TRIGGER=z["SPAWN"],PRG=end["rom_offset"]-r["prg_start"],CHUNK=end["chunk"],JSR=0xdc05 if jp else 0xded5,EXIT=0xdc47 if jp else 0xdf17)
    ctrl=(ROOT/"tools/battle_capture.lua").read_text("utf8");ctrl=ctrl[ctrl.index("emu.addEventCallback(function()"):ctrl.index("step:write")]
    src="local G2=false\n"+"\n".join(f"local {k}={v}" for k,v in defs.items())+"\n"+(ROOT/"tools/arena_wave.lua").read_text("utf8").replace("CONTROLS",ctrl)
    if s==5:
        src=src.replace("d>=2400","d>=5376")
        if read(b/"Validation"/rid/"battle-06/battle.json")["last_frame"]>30000:src=src.replace("frame>=30000","frame>=64000")
    sig=sha((src+r["sha256"]).encode());flag=d/"capture.json"
    if flag.is_file() and read(flag)["signature"]==sig:return
    script=d/"run.lua";write(script,"local OUT=[["+d.as_posix()+"]]\n"+src)
    with executable() as exe:
        launch([exe,"--testRunner","--doNotSaveSettings","--enableStdout",f"--timeout={480 if s==5 else 220}",script,ROOT/r["rom"]],timeout=505 if s==5 else 245,env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),log=ROOT/"logs"/f"arena-wave-{rid}-{s}-{int(blocked)}.log")
    fired=rows(d/"activation.tsv");assert len(fired)==1
    dump(flag,{"signature":sig,"rom_id":rid,"rom_sha256":r["sha256"],"stage":s+1,"wave":end["id"],"allocator_call":defs["JSR"],"frame":int(fired[0]["frame"]),"suppressed":blocked,"wire":rel(d/"arena.wire")})
    print(rid,s+1,blocked,flush=True)

def analyze(r,s):
    folder=base(r)/"Validation"/r["id"]/f"arena-wave-{s+1:02}";ctl=read(folder/"controle/capture.json");exp=read(folder/"bloqueio/capture.json");assert ctl["frame"]==exp["frame"]
    a=list(frames(ROOT/ctl["wire"]));b=list(frames(ROOT/exp["wire"]));assert a[0][1:7]==b[0][1:7] and len(a)==len(b)
    ref=read(base(r)/"Entities/Bosses"/r["id"]/"bosses.json")
    boss=next(x for x in ref if x["stage"]==s+1)
    # Use opaque clusters in 16-by-16 patches of the independently validated boss
    # masks. Scan at every pixel, so a moving component need not keep its screen coordinates.
    from numpy.lib.stride_tricks import sliding_window_view
    # Exact 16x16 occupancy at all eight possible horizontal alignments.
    def patches(im,step,xrange,yrange):
        arr=np.asarray(im.convert("RGB"),np.uint8);ink=np.max(arr,axis=2)>65
        out=set()
        for x in xrange:
            sub=ink[:,x:];packed=np.packbits(sub,axis=1)
            tiles=sliding_window_view(packed,(16,2))
            for y in yrange:
                for pp in tiles[y,::step]:
                    data=pp.tobytes()
                    if 38<=sum(n.bit_count() for n in data)<=212:out.add(data)
        return out
    dictionary=Counter()
    for val in boss["observations"][::max(1,len(boss["observations"])//12)]:
        with Image.open(ROOT/val["proof_mask"]) as im:
            im=im.convert("RGBA");opaque=im.getchannel("A");blank=Image.new("RGB",im.size);blank.paste(im.convert("RGB"),mask=opaque)
            if blank.width>=16 and blank.height>=16:dictionary.update(patches(blank,2,range(1),range(0,blank.height-15,8)))
    known={k for k,v in dictionary.items() if v>=2}
    def measured(frame):
        im=Image.open(io.BytesIO(frame[7])).convert("RGB").crop((40,12,250,207))
        return known & patches(im,1,range(8),range(0,im.height-15,2))
    pre=measured(a[0])|measured(b[0]);known.difference_update(pre)
    metric=[];never_control=set();never_block=set()
    for x,y in zip(a[1:],b[1:]):
        assert x[1]==y[1]
        rx=measured(x);ry=measured(y);never_control.update(rx);never_block.update(ry)
        metric.append(dict(frame=x[1],since_trigger=x[1]-ctl["frame"],control_shapes=len(rx),blocked_shapes=len(ry),ppu_difference=sum(c!=d for c,d in zip(x[5],y[5]))))
    marker_hits=len(never_control-never_block)
    shared=len(never_control&never_block)
    result={"rom_id":r["id"],"stage":s+1,"wave":ctl["wave"],"boss":boss["id"],"source_reference":boss["ppu_oam_proof"],"same_CPU_RAM_PPU_OAM_before":True,
            "control":ctl["wire"],"blocked":exp["wire"],"eligible_reference_shapes":len(known),"reference_shapes_control_only":marker_hits,"present_in_both":shared,
            "reference_shapes_block_only":len(never_block-never_control),"frames":metric,"qualification":"Contornos binários de 16×16 recorrentes nas máscaras validadas do chefe. Os controles iniciais descartam os contornos já presentes antes do gatilho."}
    dump(folder/"effect.json",result)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);p.add_argument("--effects",action="store_true");args=p.parse_args()
    scoped=[(r,s) for r in corpus() if r["platform"]=="NES" and r["game"]=="salamander" for s in range(2)]
    if args.effects:
        for r,s in scoped:
            v=analyze(r,s);print(r["id"],s+1,v["reference_shapes_control_only"],v["present_in_both"],flush=True)
    else:
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:list(ex.map(trace,[(r,s,b) for r,s in scoped for b in (False,True)]))
