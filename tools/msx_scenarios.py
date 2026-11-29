"""Execução independente de áudio, fases e quadros consecutivos em openMSX."""
import argparse
import re
import shlex
import os
from concurrent.futures import ThreadPoolExecutor
from common import *
from msx import initialize

def probe(row,slot=None):
    pkg=ROOT/"vendor"/("msx-"+row["game"]);core=ROOT/"vendor/openmsx"
    dest=base(row)/"Validation"/row["id"]/("audio-openmsx" if slot is None else f"route-{slot:02d}")
    dest.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,OPENMSX_USER_DATA=str(dest/"userdata"),OPENMSX_SYSTEM_DATA=str(core/"share"),SDL_AUDIODRIVER="dummy")
    if slot is None:
        envcmd=launch([PY,"-X","utf8",pkg/"tools/musica.py","emu"]).decode()
        for line in envcmd.splitlines():
            for item in shlex.split(line.removeprefix("export ")):
                if "=" in item:
                    k,v=item.split("=",1);env[k]=v
        cmd={"gradius":0x32,"gradius2":0x28,"salamander":0x2b,"nemesis3":0x06}[row["game"]]
        inputs=dict(PSG_OUT=str(dest),PSG_FIN="48",PSG_SIEMPRE=str(cmd))
        machine=env["EMU_MAQUINA"];script="omsx_psg.tcl"
    else:
        inputs=dict(VRAM_SALIDA=str(dest),VRAM_TIEMPOS="31 44 53 65 79 100 125",VRAM_TECLAS=" ".join(f"{t}:8:1:0.3" for t in range(11,35,2)),VRAM_FASE=str(slot),VRAM_INMORTAL="1",VRAM_JUEGA="35 180",VRAM_JEFE="1 3",VRAM_SONIDOS="1",VRAM_CUADROS="49 50")
        machine="C-BIOS_MSX1";script="omsx_vram.tcl"
    env.update(inputs)
    if not (dest/"result.json").is_file():
        launch([core/"openmsx.exe","-machine",machine,"-cart",ROOT/row["rom"],"-romtype",row["mapper"],"-script",pkg/"tools"/script],env=env,timeout=180,log=ROOT/"logs"/(row["id"]+"-"+dest.name+".log"))
    if slot is None:
        data=launch([PY,"-X","utf8",pkg/"tools/coteja_psg.py",dest/"psg.txt","fusiona"],timeout=150)
        write(dest/"comparison.txt",data)
        dump(dest/"result.json",{"rom_id":row["id"],"input":inputs,"reference_command":cmd,"emulator_script":rel(pkg/"tools"/script),"trace":rel(dest/"psg.txt"),"comparison":data.decode("utf8",errors="replace").splitlines()})
    else:
        sys.path.insert(0,str(pkg/"tools"));import coteja_vram as cv,anima
        results=[]
        for p in sorted(dest.glob("ram-*.bin")):
            tag=p.stem[4:];ram=p.read_bytes();note={"tag":tag,"phase":ram[0xE361],"mode":ram[0xE300],"boss":ram[0xE440],"scroll":int.from_bytes(ram[0xe363:0xe365],"little")}
            if note["phase"]==slot and note["mode"]==5 and slot not in (1,4):
                check=cv.coteja(*cv.lee(str(dest),tag));note["map_check"]={"agree":check[2],"overlay_or_different":check[3],"patterns":check[4],"different_patterns":check[5]}
            results.append(note)
        animation=base(row)/"Graphics/Animations"/row["id"]/f"route-{slot:02d}.gif";animation.parent.mkdir(parents=True,exist_ok=True)
        n,secs=anima.gif(str(dest),49,50,str(animation),1,1)
        dump(dest/"result.json",{"rom_id":row["id"],"requested_index":slot,"observations":results,"inputs":inputs,"hardware_frame_file":rel(dest/"cuadros.bin"),"animation":rel(animation),"distinct_consecutive_frames":n,"seconds":secs,"emulator_script":rel(pkg/"tools"/script)})
    print(row["id"],dest.name,flush=True)
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--one",nargs="+");args=ap.parse_args()
    if args.one:
        r=next(r for r in corpus() if r["id"]==args.one[0]);initialize(r);probe(r,int(args.one[1]) if len(args.one)>1 else None)
    else:
        tasks=[[r["id"]] for r in corpus() if r["platform"]=="MSX"]
        rid=next(r["id"] for r in corpus() if r["game"]=="nemesis3")
        tasks.extend([[rid,str(i)] for i in range(1,12)])
        def work(a):
            return launch([PY,"-X","utf8",__file__,"--one",*a],timeout=400).decode().strip()
        with ThreadPoolExecutor(max_workers=4) as pool:
            for result in pool.map(work,tasks):print(result,flush=True)
