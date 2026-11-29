"""Chefes de Salamander MSX na inicialização real do cartucho, com composição em ROM e VDP."""
import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,dump,launch,read,rel,sha,write
from msx import initialize

BOSSES={1:1,2:2,8:3,3:3,4:4,5:5,7:6,6:6}
def one(r,package,boss,stage):
    import jefes,anima
    d=base(r)/"Validation"/r["id"]/f"boss-{boss:02d}";d.mkdir(parents=True,exist_ok=True)
    target=base(r)/"Entities/Bosses"/r["id"]/f"type-{boss:02d}";target.mkdir(parents=True,exist_ok=True)
    script=ROOT/"tools/msx_boss.tcl";base_script=package/"tools/omsx_vram.tcl"
    guard=ROOT/"tools/msx_collision_watch.tcl"
    cfg={"VRAM_TIEMPOS":"410","VRAM_TECLAS":"5:0:2 8:0:2 12:0:2 16:0:2","VRAM_FASE":str(stage),"VRAM_DISPARA":"4",
         "VRAM_BP":f"0x8703:0xE21B:{stage}","BOSS_ID":str(boss),"BOSS_STAGE":str(stage)}
    sig=sha(r["sha256"].encode()+script.read_bytes()+base_script.read_bytes()+guard.read_bytes()+str(sorted(cfg.items())).encode());marker=d/"capture.json"
    if not marker.exists() or read(marker)["signature"]!=sig:
        env=dict(os.environ,VRAM_SALIDA=str(d),BASE_SCRIPT=str(base_script),GUARD_SCRIPT=str(guard),OPENMSX_USER_DATA=str(d/"userdata"),
            OPENMSX_SYSTEM_DATA=str(ROOT/"vendor/openmsx/share"),SDL_AUDIODRIVER="dummy",**cfg)
        launch([ROOT/"vendor/openmsx/openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",script],
               env=env,log=ROOT/"logs"/f"msx-boss-{boss}.log",timeout=235)
        assert (d/"probe.tsv").exists() and (d/"boss-frames.bin").stat().st_size==150*(16384+16),(stage,boss)
        dump(marker,{"signature":sig,"rom_id":r["id"],"stage":stage,"type":boss,"stimulus":cfg,
             "method":"após entrar no controlador 8510 da fase, o Z80 é encaminhado à inicialização comum 8593, com L igual ao tipo indicado. O restante executa no cartucho."})
    evidence=[];options=[]
    for t in (1,2,3,5,8,12,17):
        label=f"boss-{t}";vr,ram=jefes.lee(str(d),label)
        if ram[0xe640]!=boss or ram[0xe301]!=stage:continue
        regs=bytes(int(a.split("=")[1],16) for a in (d/("vdp-"+label+".txt")).read_text().splitlines() if a.startswith("R"))
        model=jefes.modelo(ram);working=bytearray(vr)
        # O VDP fornece a geometria da tela e a lista de sprites. A ROM fornece padrões e cores.
        for start,end in ((0,0x1800),(0x1800,0x2000),(0x2000,0x3800)):working[start:end]=model[start:end]
        real=np.asarray(anima.pinta_vdp(vr,regs,1));rebuilt=np.asarray(anima.pinta_vdp(working,regs,1))
        # Os 24 pixels inferiores pertencem ao HUD.
        eq=(real[:168]==rebuilt[:168]).all(axis=2);out=target/f"t{t:02d}.png";Image.fromarray(rebuilt[:168]).save(out)
        original=target/f"t{t:02d}-vdp.png";Image.fromarray(real[:168]).save(original)
        active=int(np.count_nonzero(np.max(real[:168],axis=2)>32));q=int(eq.sum())
        evidence.append({"t":t,"rom_reconstructed":rel(out),"hardware":rel(original),"VRAM":rel(d/("vram-"+label+".bin")),"RAM":rel(d/("ram-"+label+".bin")),
                         "matching_pixels":q,"canvas_pixels":int(eq.size),"nonblack_pixels":active,"VDP_layout":"VRAM 3800 e SAT 3B00"})
        if t>=3 and active>100 and len(set(vr[0x3800:0x3aa0]))>=3:options.append((q+min(active,3000),t,rel(out)))
    assert evidence and options,(stage,boss)
    clip=d/"boss-frames.bin";frames=[]
    with clip.open("rb") as f:
        for i in range(150):
            vr=f.read(16384);regs=f.read(8);stamp=f.read(8);assert len(stamp)==8
            frames.append(anima.pinta_vdp(vr,regs,1).crop((0,0,256,168)))
    gif=target/"sequence.gif";frames[0].save(gif,save_all=True,append_images=frames[1:],duration=[17,16,17]*50,loop=0,optimize=False,disposal=2)
    return {"id":f"{r['id']}:boss:{boss:02x}","rom_id":r["id"],"name":f"Chefe {boss} da fase {stage}","stage":stage,"type":boss,
            "image":max(options)[2],"animation":rel(gif),"frames_captured":150,"frame_data":rel(clip),"source":rel(marker),
            "initialization":{"bank":2,"cpu":0x8593,"type_RAM":0xe640},"signed_rom_sha256":r["sha256"],"keyframes":evidence}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--select",type=int);p.add_argument("--jobs",type=int,default=3);a=p.parse_args()
    r=next(x for x in corpus() if x["game"]=="salamander" and x["platform"]=="MSX");raw,package=initialize(r)
    import jefes,anima
    tasks=[(boss,s) for boss,s in BOSSES.items() if a.select is None or boss==a.select]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:result=list(pool.map(lambda t:one(r,package,*t),tasks))
    if a.select is None:dump(base(r)/"Entities/Bosses"/r["id"]/"bosses.json",result)
    print([(q["type"],q["frames_captured"],len(q["keyframes"])) for q in result],flush=True)
