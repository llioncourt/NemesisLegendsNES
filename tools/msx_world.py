"""Percursos de Salamander sem bloquear o laço de atualização de vídeo."""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,launch,read,rel,sha,write

def run(r,s):
    d=base(r)/"Validation"/r["id"]/f"world-{s:02d}";d.mkdir(parents=True,exist_ok=True)
    main=ROOT/"vendor/msx-salamander/tools/omsx_vram.tcl";guard=ROOT/"tools/msx_collision_watch.tcl"
    config={"VRAM_TIEMPOS":"20 45 80 120 165 220 300 360","VRAM_TECLAS":"5:0:2 8:0:2 12:0:2 16:0:2","VRAM_FASE":str(s),
            "VRAM_BP":f"0x8703:0xE21B:{s}","VRAM_JEFE":"2 5","VRAM_DISPARA":"4","VRAM_ENEMIGOS":"0.10"}
    sig=sha(main.read_bytes()+guard.read_bytes()+str(sorted(config.items())).encode()+r["sha256"].encode())
    marker=d/"route.json"
    if marker.exists() and read(marker)["signature"]==sig:return
    script=d/"run.tcl";write(script,"source $::env(BASE_SCRIPT)\nsource $::env(GUARD_SCRIPT)\n")
    closeby=next(q for q in corpus() if q["platform"]=="MSX" and q["game"]=="gradius2")
    args=[ROOT/"vendor/openmsx/openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"]]
    if s==7:args+=["-cartb",ROOT/closeby["rom"],"-romtype",closeby["mapper"]]
    env=dict(os.environ,OPENMSX_USER_DATA=str(d/"userdata"),OPENMSX_SYSTEM_DATA=str(ROOT/"vendor/openmsx/share"),SDL_AUDIODRIVER="dummy",
             BASE_SCRIPT=str(main),GUARD_SCRIPT=str(guard),VRAM_SALIDA=str(d),**config)
    launch(args+["-script",script],env=env,timeout=380,log=ROOT/"logs"/f"msx-world-{s}.log")
    outputs=[]
    for p in sorted(d.glob("ram-*.bin")):
        v=p.read_bytes();tag=p.stem[4:];outputs.append({"tag":tag,"stage":v[0xe301],"scroll_units":int.from_bytes(v[0xe302:0xe304],"little"),
            "leg":v[0xe309],"controller":v[0xe200],"substate":v[0xe201],"boss":v[0xe640],"special":v[0xe6c8],"RAM":rel(p),"VRAM":rel(d/f"vram-{tag}.bin")})
    assert any(o["stage"]==s for o in outputs)
    dump(marker,{"signature":sig,"rom_id":r["id"],"stage":s,"inputs":config,"second_cartridge":closeby["id"] if s==7 else None,"snapshots":outputs,"actors":rel(d/"enemigos.bin"),"music_requests":rel(d/"sound.tsv"),
                 "note":"E6D0 é salvo e restaurado apenas nas três leituras de colisão. O laço de atualização de vídeo em 4230 fica livre."})
    print(s,[(x["scroll_units"],x["boss"]) for x in outputs if x["stage"]==s],flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=3);a=p.parse_args()
    r=next(q for q in corpus() if q["platform"]=="MSX" and q["game"]=="salamander")
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:list(ex.map(lambda s:run(r,s),range(1,8)))
