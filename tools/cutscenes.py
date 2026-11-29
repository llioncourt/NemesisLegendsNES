"""Sequências programadas de Salamander. Reproduz escritas em VRAM e verifica os pixels."""
import os,re
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from common import *
from msx import initialize

def one(r,label):
    raw,pkg=initialize(r);import repite,anima,pantalla
    area=base(r)/"Validation"/r["id"]/(("scene-verified-" if label.startswith("ending") else "scene-")+label);area.mkdir(parents=True,exist_ok=True)
    target=base(r)/"Graphics/Animations"/r["id"]/label;target.mkdir(parents=True,exist_ok=True)
    intro=label.startswith("intro")
    good=label=="ending-good";japan=label.endswith("jp")
    times=[5,10,14,20,28,36,46,55,68,80,94,108,120,130,140] if intro else [27,31,35,40,48,56,65,78,90,101,113,128]
    clip=(12,16) if intro else (45,49)
    neighbor=next(a for a in corpus() if a["platform"]=="MSX" and a["game"]=="gradius2") if good else None
    params={"VRAM_SALIDA":str(area),"VRAM_TIEMPOS":" ".join(map(str,times)),"VRAM_ESCRITURAS":"1","VRAM_CUADROS":" ".join(map(str,clip))}
    if not intro:
        params.update(VRAM_TECLAS="5:0:2 8:0:2 12:0:2 16:0:2",VRAM_FASE="6",VRAM_BP="0x8703:0xE21B:6",VRAM_POKES="30:0xE200:10 30:0xE201:5 30:0xE226:1"+(" 30:0xE30A:1" if good else ""))
    machine="C-BIOS_MSX1_JP" if japan else "C-BIOS_MSX1"
    src=pkg/"tools/omsx_vram.tcl";sig=sha(src.read_bytes()+str((label,times,params)).encode())
    if not (area/"capture.json").exists() or read(area/"capture.json")["signature"]!=sig:
        env=dict(os.environ,OPENMSX_USER_DATA=str(area/"userdata"),OPENMSX_SYSTEM_DATA=str(ROOT/"vendor/openmsx/share"),SDL_AUDIODRIVER="dummy",**params)
        args=[ROOT/"vendor/openmsx/openmsx.exe","-machine",machine,"-carta",ROOT/r["rom"],"-romtype",r["mapper"]]
        if neighbor:args+=["-cartb",ROOT/neighbor["rom"],"-romtype",neighbor["mapper"]]
        monitor=src
        if not intro:
            monitor=area/"endings.tcl"
            tracer='set branchlog [open [file join $::env(VRAM_SALIDA) branches.txt] w]\n'
            for addr in ("8F8B","8FB2"):
                tracer+='debug set_bp 0x'+addr+' {[peek 0xF0F2] == 10} {puts $::branchlog "'+addr+' [machine_info time]"; flush $::branchlog}\n'
            write(monitor,tracer+src.read_text(encoding="utf8"))
        launch(args+["-script",monitor],env=env,timeout=280,log=ROOT/"logs"/("scene-"+label+".log"))
        dump(area/"capture.json",{"signature":sig,"rom_id":r["id"],"machine":machine,"second_cartridge":neighbor["id"] if neighbor else None,"inputs":params,"script":rel(src),"ending_condition":"sinal de chefe final derrotado em E226, com E30A para o desfecho alternativo" if not intro else None})
    if not intro:
        branches=(area/"branches.txt").read_text().splitlines()
        assert any(v.startswith("8F8B" if good else "8FB2") for v in branches),label+" sem execução do ramo esperado"
    images=[]
    for t in times:
        actual=(area/f"vram-{t}.bin").read_bytes();mem=(area/f"ram-{t}.bin").read_bytes()
        regs=bytes(int(ln.split("=")[1],16) for ln in (area/f"vdp-{t}.txt").read_text().splitlines() if ln.startswith("R"))
        rebuilt,_=repite.rehace(str(area),t)
        a=np.asarray(anima.pinta_vdp(actual,regs,1));b=np.asarray(anima.pinta_vdp(rebuilt,regs,1));agree=int((a==b).all(axis=2).sum())
        path=target/f"t{t:03d}.png";Image.fromarray(a).save(path)
        rp=target/f"t{t:03d}-replay.png";Image.fromarray(b).save(rp)
        images.append({"t":t,"actual":rel(path),"replayed":rel(rp),"equal_screen_pixels":agree,"pixels_tested":int(a.shape[0]*a.shape[1]),"vram_source":rel(area/f"vram-{t}.bin"),"RAM_E226":mem[0xe226],"RAM_E30A":mem[0xe30a],"bios_region_byte":mem[0x2b]})
    gif=target/"sequence.gif";frames,duration=anima.gif(str(area),*clip,str(gif),1,1)
    dump(target/"index.json",{"id":r["id"]+":scene:"+label,"rom_id":r["id"],"name":label,"stimulus":rel(area/"capture.json"),"write_trace":rel(area/"escrituras.txt"),"keyframes":images,"animation":rel(gif),"seconds_interval":clip,"distinct_consecutive_frames":frames,"duration":duration})
    print(label,[(x["t"],x["equal_screen_pixels"]) for x in images],flush=True)
if __name__=="__main__":
    r=next(x for x in corpus() if x["platform"]=="MSX" and x["game"]=="salamander")
    if len(sys.argv)>1:one(r,sys.argv[1])
    else:
        def job(k):return launch([PY,"-X","utf8",__file__,k],timeout=900).decode().strip()
        with ThreadPoolExecutor(max_workers=4) as pool:
            for x in pool.map(job,("intro-jp","intro-en","ending-good","ending-other")):print(x,flush=True)
