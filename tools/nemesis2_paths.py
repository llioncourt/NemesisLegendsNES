"""Rotas de ida, volta, mapas condicionais e música por posição de Nemesis 2."""
import argparse
import csv
import importlib.util
import os
import struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
from common import ROOT,base,corpus,dump,launch,read,rel,sha,write
from graphics import msx_nt

def source():
    return next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius2")

def readlog(path):
    with path.open() as f:return list(csv.DictReader(f,delimiter="\t"))

def extremes(d):
    data=(d/"janelas.bin").read_bytes()
    assert data and len(data)%776==0
    return max(struct.unpack_from("<H",data,offset+4)[0] for offset in range(0,len(data),776))

def film(task):
    r,s,guard=task;d=base(r)/"Validation"/r["id"]/(f"percurso-escudo-{s:02d}" if guard else f"percurso-{s:02d}");d.mkdir(parents=True,exist_ok=True)
    src=ROOT/"tools/nemesis2_route.tcl";sig=sha(src.read_bytes()+r["sha256"].encode()+bytes([s,int(guard)]));flag=d/"captura.json"
    if flag.is_file() and read(flag)["signature"]==sig:
        stored=read(flag);stored["rightmost_column"]=extremes(d);dump(flag,stored);return
    tool=ROOT/"vendor/openmsx";user=d/"userdata";user.mkdir(exist_ok=True)
    env=dict(os.environ,OPENMSX_USER_DATA=str(user),OPENMSX_SYSTEM_DATA=str(tool/"share"),SDL_AUDIODRIVER="dummy",N2_OUT=str(d),N2_ROOM=str(s),N2_GUARD=str(int(guard)))
    launch([tool/"openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",src],timeout=160,env=env,log=ROOT/"logs"/f"nemesis2-{d.name}.log")
    rows=readlog(d/"fluxo.tsv");photos=[row for row in rows if row["kind"]=="imagem"]
    assert rows and (d/"fim.txt").exists() and photos,(s,rows[-3:],(d/"erro.txt").read_text() if (d/"erro.txt").exists() else "")
    samples=(d/"janelas.bin").stat().st_size//776
    dump(flag,{"stage":s,"signature":sig,"frames_sampled":samples,"photos":len(photos),"rightmost_column":extremes(d),
        "stage_changes":[k for k in rows if k["kind"]=="saida"],"events":rel(d/"fluxo.tsv"),"name_tables":rel(d/"janelas.bin"),
        "shield_refresh":guard,"setup":"Seleção do índice em E201 antes da carga de gráficos em 6128. A partida usa o primeiro controle e o estado inicial fornecido pela ROM."})
    print(s,samples,len(photos),flush=True)

def logic(r):
    rom=(ROOT/r["rom"]).read_bytes();folder=base(r)/"Stages/Events"/r["id"];rid=r["id"]
    lib=ROOT/"vendor/msx-gradius2/tools/z80run.py";spec=importlib.util.spec_from_file_location("nemesis2_z80",lib);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    cpu=module.Z80();cpu.carga(rom[:16384],0x4000);machine=[]
    for stage in range(8):
        for direction in range(256):
            cpu.a=stage;cpu.mem[0xe20a]=direction;cpu.corre(0x7c59,40)
            alt=(stage==0 if direction&1 else stage==7)
            target=(1 if direction&1 else 6) if alt else stage+(-1 if direction&1 else 1)
            assert cpu.a==target and cpu.mem[0xe20a]==(direction+int(alt))%256
            machine.append([stage,direction,cpu.a,cpu.mem[0xe20a]])
    zones=[];images=base(r)/"Graphics/Backgrounds"/rid/"viagem";images.mkdir(exist_ok=True)
    for stage in range(12):
        tab=0x7ce6+stage*2;pos=int.from_bytes(rom[tab-16384:tab-16382],"little");p=pos;audio=[]
        while True:
            edge,cmd=struct.unpack_from("<HB",rom,p-16384)
            audio.append({"id":rid+f":zona-musical:{stage:02d}-{edge:04x}","name":f"Fase {stage} até a coluna {edge:04X}","stage":stage,"offset":p-16384,"ROM_offset":p-16384,"CPU":p,"upper_scroll_column":edge,"command_before_threshold":cmd,"command_on_equality":0xf1})
            if edge==65535:break
            p+=3;assert len(audio)<12
        root=base(r)/"Validation"/rid
        runs=[root/f"percurso-{stage:02d}",root/f"percurso-escudo-{stage:02d}"]
        d=max(runs,key=lambda p:read(p/"captura.json")["rightmost_column"]);q=read(d/"captura.json");marks=readlog(ROOT/q["events"]);pictures=[row for row in marks if row["kind"]=="imagem"]
        shot=pictures[len(pictures)//2];vp=d/(shot["value"]+".vram");rp=vp.with_suffix('.vdp');im=images/f"fase-{stage:02d}.png"
        Image.fromarray(msx_nt(vp.read_bytes(),rp.read_bytes())).save(im)
        zones.append(dict(stage=stage,music_pointer_ROM=tab-16384,music=audio,capture=rel(d/"captura.json"),runs=[rel(each/"captura.json") for each in runs],seen_music=[int(l["value"]) for l in marks if l["kind"]=="musica"],
            image=rel(im),VDP=rel(rp),VRAM=rel(vp),rightmost_column=q["rightmost_column"],name_table_frames=q["frames_sampled"],origin=rel(d/"fluxo.tsv")))
    from nemesis2_oracle import verify as validated
    result=validated(r)
    game=dict(id=rid+":mechanic:retorno",rom_id=rid,name="Ida e volta entre as fases",offset=0x7c59-0x4000,CPU=0x7c59,direction_counter_RAM=0xe20a,
              stage_RAM=0xe201,source=rel(folder/"viagem.json"),outbound=[1,2,3,4,5,6,7],inbound=[6,5,4,3,2,1,0],image=zones[7]["image"],
              method="A lógica Z80 foi rodada com todos os 256 valores do contador de viagem em cada uma das oito fases principais. A carga das 12 áreas recebeu ensaios próprios no openMSX.")
    dump(folder/"viagem.json",{"rom_sha256":r["sha256"],"selector_bytes":rom[0x3c59:0x3c6e].hex(),"phase_advance_fields":["stage","direction","next_stage","next_direction"],"advance":machine,"maps":zones,"independent_hardware_oracle":result})
    dump(folder/"zonas-musicais.json",[edge for zone in zones for edge in zone["music"]])
    dump(base(r)/"Mechanics"/rid/"viagem.json",[game])
    print(len(machine),len(zones),sum(v["name_table_frames"] for v in zones),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--jobs",type=int,default=3);args=a.parse_args();r=source()
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:list(ex.map(film,[(r,n,g) for g in (True,False) for n in range(12)]))
    logic(r)
