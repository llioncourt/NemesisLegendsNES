"""Exercita a seleção de fase em RAM. Salva estímulos, RAM e VRAM para reprodução."""
from concurrent.futures import ThreadPoolExecutor
import os
from common import *

def scenario(n):
    r=next(x for x in corpus() if x["platform"]=="MSX" and x["game"]=="salamander")
    pkg=ROOT/"vendor/msx-salamander"; local=pkg/"work"/f"e{n}"
    local.mkdir(parents=True,exist_ok=True)
    dst=base(r)/"Validation"/r["id"]/f"stage-{n}"
    dst.mkdir(parents=True,exist_ok=True)
    neighbor=next(x for x in corpus() if x["platform"]=="MSX" and x["game"]=="gradius2") if n==7 else None
    if (dst/"scenario.json").exists() and (local/"enemigos.bin").exists() and read(dst/"scenario.json").get("second_cartridge")== (neighbor["id"] if neighbor else None): return n
    env=dict(os.environ)
    params={"VRAM_SALIDA":str(local),"VRAM_TIEMPOS":"30 60 90 150 220","VRAM_FASE":str(n),
            "VRAM_FIJO":"0xE6D0:1","VRAM_ENEMIGOS":"0.10","VRAM_DISPARA":"4","VRAM_JEFE":"2 5",
            "VRAM_BP":f"0x8703:0xE21B:{n}","VRAM_TECLAS":"5:0:2 8:0:2 12:0:2 16:0:2"}
    env.update(params,OPENMSX_USER_DATA=str(dst/"userdata"),OPENMSX_SYSTEM_DATA=str(ROOT/"vendor/openmsx/share"),SDL_AUDIODRIVER="dummy")
    args=[ROOT/"vendor/openmsx/openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype","KonamiSCC"]
    if neighbor: args.extend(["-cartb",ROOT/neighbor["rom"],"-romtype","KonamiSCC"])
    launch(args+["-script",pkg/"tools/omsx_vram.tcl"],env=env,timeout=230,log=ROOT/"logs"/f"msx-salamander-stage-{n}.log")
    import shutil
    for p in local.glob("*"):
        if p.is_file(): shutil.copyfile(p,dst/p.name)
    states={p.stem: list(p.read_bytes()[0xE300:0xE304]) for p in local.glob("ram-*.bin")}
    assert any(a[1]==n for a in states.values()),(n,states)
    dump(dst/"scenario.json",{"rom_id":r["id"],"stage":n,"method":"openMSX; seleção de fase e invulnerabilidade na RAM","inputs":params,"second_cartridge":neighbor["id"] if neighbor else None,"states_E300_E303":states,"trace":rel(dst/"enemigos.bin")})
    return n
if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=3) as ex:
        for n in ex.map(scenario,range(1,8)): print("stage",n,flush=True)
