"""Traça pedidos e slots em openMSX por jogo, com a ROM original montada e controles em RAM."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,launch,os,read,rel,sha,write
from terrain_trace import rows

def run(task):
    r,s=task;g=r["game"];d=base(r)/"Validation"/r["id"]/f"wave-witness-{s:02}";d.mkdir(parents=True,exist_ok=True)
    core=ROOT/"vendor/openmsx";lua=ROOT/"tools"
    env=dict(OPENMSX_USER_DATA=str(d/"userdata"),OPENMSX_SYSTEM_DATA=str(core/"share"),SDL_AUDIODRIVER="dummy",WAVE_OUT=str(d),WAVE_GAME=g,WAVE_STAGE=str(s))
    args=[core/"openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"]]
    hooks=(lua/"msx_wave_slots.tcl").read_text("utf8")
    if g=="gradius":
        code=(lua/"msx_wave_classic.tcl").read_text("utf8")
        env.update(CLASSIC_OUT=str(d),CLASSIC_STAGE=str(s))
    elif g=="gradius2":
        code=(lua/"nemesis2_route.tcl").read_text("utf8")
        start=code.index("set names ");end=code.index("proc step_n2",start)
        code=code[:start]+"proc sample {} {}\n"+code[end:]
        code=code.replace("close $::names;","")
        env.update(N2_ROOM=str(s),N2_OUT=str(d),N2_GUARD="1")
        code=hooks+"\n"+code
    else:
        code=(ROOT/("vendor/msx-"+g)/"tools/omsx_vram.tcl").read_text("utf8")
        env.update(VRAM_SALIDA=str(d),VRAM_FASE=str(s))
        if g=="nemesis3":
            env.update(VRAM_TIEMPOS="250",VRAM_TECLAS=" ".join(f"{t}:8:1:0.3" for t in range(11,35,2)),VRAM_INMORTAL="1",VRAM_JUEGA="35 180")
        else:
            env.update(VRAM_TIEMPOS="360",VRAM_TECLAS="5:0:2 8:0:2 12:0:2 16:0:2",VRAM_BP=f"0x8703:0xE21B:{s}",VRAM_DISPARA="4")
            guard=(lua/"msx_collision_watch.tcl").read_text("utf8")
            code+="\n"+guard[:guard.index("# Comando")]
            if s==7:
                other=next(x for x in corpus() if x["platform"]=="MSX" and x["game"]=="gradius2")
                args+=["-cartb",ROOT/other["rom"],"-romtype",other["mapper"]]
        code=code.replace('after time $t "vuelca $t"','after time $t {flush $::wf}').replace("after time [expr {[lindex $::TIEMPOS end] + 1}] exit","after time [expr {[lindex $::TIEMPOS end] + 1}] {close $::wf;exit}")
        code=hooks+"\n"+code
    sig=sha((code+str(s)+r["sha256"]+str({k:v for k,v in env.items() if k.startswith("VRAM_") and k!="VRAM_SALIDA"})).encode())
    flag=d/"capture.json"
    if flag.exists() and read(flag)["signature"]==sig:return
    script=d/"session.tcl";write(script,code)
    launch(args+["-script",script],env=dict(os.environ,**env),timeout=540,log=ROOT/"logs"/f"wave-msx-{g}-{s}.log")
    data=rows(d/"trace.tsv")
    births=[x for x in data if x["event"]=="birth" and int(x["stage"])==s]
    if g=="gradius":assert data[-1]["event"]=="end"
    elif g=="gradius2":assert (d/"fim.txt").exists()
    dump(flag,{"rom_id":r["id"],"rom_sha256":r["sha256"],"stage":s,"signature":sig,"rows":len(data),"births":len(births),"trace":rel(d/"trace.tsv"),"controls":"seleção de fase, disparo e proteção do jogador; ROM original","slot_observation":"inicializador específico após alocação"})
    print(g,s,len(births),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--jobs",type=int,default=4);ap.add_argument("--only",default="");a=ap.parse_args()
    ranges={"gradius":range(1,13),"gradius2":range(12),"salamander":range(1,8),"nemesis3":range(1,12)}
    todo=[(r,s) for r in corpus() if r["platform"]=="MSX" and a.only in r["game"] for s in ranges[r["game"]]]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(run,todo))
