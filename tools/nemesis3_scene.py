"""Percursos das duas operações sem faixa de metatiles em Nemesis 3."""
import os
import argparse
import csv
import struct
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageDraw
from common import ROOT,base,corpus,dump,read,rel,sha,write,launch
from graphics import TMS,msx_nt

def capture(r,start,target,aim,signal=False):
    b=base(r);rid=r["id"];d=b/"Validation"/rid/(f"scene-{target:02d}-from-{start:02d}"+("-fecho" if signal==2 else "-sinal" if signal else "-aim" if aim else ""))
    d.mkdir(parents=True,exist_ok=True);main=ROOT/"vendor/msx-nemesis3/tools/omsx_vram.tcl";script=ROOT/"tools/nemesis3_scene.tcl"
    envs={"VRAM_FASE":str(start),"TARGET_STAGE":str(target),"VRAM_TIEMPOS":"1400","VRAM_TECLAS":" ".join(f"{t}:8:1:0.3" for t in range(11,35,2)),"VRAM_INMORTAL":"1","VRAM_JUEGA":"35 900","SCENE_AIM":str(int(aim)),"SCENE_LIMIT":str(58000 if aim else 42000),"VRAM_JEFE":"1 3","VRAM_SONIDOS":"1"}
    condition=ROOT/("tools/nemesis3_defeat.tcl" if signal==2 else "tools/nemesis3_condition.tcl")
    fingerprint=sha(main.read_bytes()+script.read_bytes()+(condition.read_bytes() if signal else b"")+str(sorted(envs.items())).encode()+r["sha256"].encode());done=d/"route.json"
    if done.exists() and read(done)["signature"]==fingerprint:
        existing=read(done)
        existing["timer_gates"]=rel(d/"gates.tsv") if signal==2 else None
        dump(done,existing)
        return
    tool=ROOT/"vendor/openmsx";user=d/"userdata";user.mkdir(exist_ok=True)
    env=dict(os.environ,OPENMSX_USER_DATA=str(user),OPENMSX_SYSTEM_DATA=str(tool/"share"),SDL_AUDIODRIVER="dummy",MAIN_SCRIPT=str(main),VRAM_SALIDA=str(d),**envs)
    runner=script
    if signal:
        runner=d/"run.tcl";write(runner,"source $::env(SCENE_MAIN)\nsource $::env(SCENE_CONDITION)\n");env.update(SCENE_MAIN=str(script),SCENE_CONDITION=str(condition))
    launch([tool/"openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",runner],env=env,timeout=380,log=ROOT/"logs"/f"nemesis3-cena-{target}-{start}-{int(aim)}-{int(signal)}.log")
    assert (d/"finish.txt").is_file(),(d,(d/"error.txt").read_text() if (d/"error.txt").exists() else "Relógio do emulador atingiu o limite sem completar o laço")
    size=(d/"frames.bin").stat().st_size;assert size%16402==0
    with (d/"events.tsv").open() as f: rows=list(csv.DictReader(f,delimiter="\t"))
    active=[i for i,x in enumerate(rows) if int(x["stage"])==target and int(x["state"])==5]
    changes=[q for q in rows[active[0]+1:] if int(q["stage"]) not in (0,target)] if active else []
    dump(done,{"rom_id":rid,"signature":fingerprint,"start":start,"target":target,"samples":size//16402,"start_active":rows[active[0]] if active else None,
               "exit":changes[0] if changes else None,"timer_gates":rel(d/"gates.tsv") if signal==2 else None,"hardware_condition":rel(d/"signals.tsv") if signal else None,"last":rows[-1],"events":rel(d/"events.tsv"),"frames":rel(d/"frames.bin"),"conditions":envs})
    print(target,start,size//16402,rows[-1],flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=3);a=p.parse_args();r=next(r for r in corpus() if r["game"]=="nemesis3")
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:list(ex.map(lambda t:capture(r,*t),[(3,4,False,2),(1,1,False,True),(3,4,False,True),(1,1,True),(3,4,True),(1,1,False),(3,4,False),(4,4,False)]))
if __name__=="__main__":main()
