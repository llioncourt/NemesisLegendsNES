"""Cenário e validação por distância do primeiro Gradius de MSX, incluindo os quatro desvios."""
import argparse
import csv
import gzip
import json
import os
import struct
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from common import ROOT,base,corpus,dump,launch,read,rel,sha,write

def cartridge():
    return next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius")

def run(r,stage,protected=False):
    subdir=f"classic-{stage:02d}"+("-guard" if protected else "")
    d=base(r)/"Validation"/r["id"]/subdir
    d.mkdir(exist_ok=True,parents=True)
    script=ROOT/("tools/gradius_classic_guard.tcl" if protected else "tools/gradius_classic_world.tcl")
    marker=d/"capture.json"
    fingerprint=sha(script.read_bytes()+r["sha256"].encode()+bytes([stage]))
    if marker.exists() and read(marker)["signature"]==fingerprint and "stage_transitions" in read(marker):return
    tool=ROOT/"vendor/openmsx"
    args=[tool/"openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",script]
    user=d/"userdata";user.mkdir(exist_ok=True)
    env=dict(os.environ,OPENMSX_USER_DATA=str(user),OPENMSX_SYSTEM_DATA=str(tool/"share"),SDL_AUDIODRIVER="dummy",CLASSIC_OUT=str(d),CLASSIC_STAGE=str(stage))
    launch(args,env=env,timeout=350,log=ROOT/"logs"/f"msx-gradius-classic-{stage:02d}.log")
    data=(d/"windows.bin").stat().st_size
    assert data and data%776==0 and (d/"complete.txt").is_file(),d
    rows=list(csv.DictReader((d/"events.tsv").open(),delimiter="\t"))
    assert any(e["event"]=="selected" and int(e["value"])==stage for e in rows)
    dump(marker,{"signature":fingerprint,"rom_id":r["id"],"requested_stage":stage,"frames":int((d/"complete.txt").read_text()),
                 "windows":data//776,"max_scroll_in_capture":max(struct.unpack_from("<H",b,4)[0] for b in blocks(d/"windows.bin",776)),
                 "other_stage_loaded":[int(e["value"]) for e in rows if e["event"]=="reload" and int(e["value"])!=stage],
                 "stage_transitions":[dict(frame=int(e["frame"]),kind=e["event"],destination=int(e["value"])) for e in rows if e["event"] in ("branch","advance")],
                 "controls":"A seleção usa E061 na rotina 414B. Tiro a cada oito quadros. "+("As rotinas de morte 73E8 e 9B7B usam o retorno 418E durante a captura." if protected else "Reposição do escudo em E200/E201.")})
    print("openMSX",stage,read(marker)["max_scroll_in_capture"],flush=True)

def blocks(path,n):
    with path.open("rb") as f:
        while data:=f.read(n):
            assert len(data)==n
            yield data

def cpu_image(raw):
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius/tools"))
    from z80run import Z80
    cpu=Z80()
    for address,bank in [(0x4000,0),(0x6000,1),(0x8000,11),(0xa000,12)]:
        cpu.carga(raw[8192*bank:8192*(bank+1)],address)
    return cpu

def machine_columns(raw,stage,grid):
    cpu=cpu_image(raw);cpu.mem[0xe061]=stage
    start,end,last=struct.unpack_from("<3H",cpu.mem,0x4499+6*stage)
    checkpoint=cpu._leer16(0x4212+2*stage)
    cpu._escribir16(0xec00,0xed1f);equal=0
    for d,want in enumerate(grid.T):
        cpu._escribir16(0xe063,d)
        if start<=d<=end and start!=0xffff:
            cpu.hl=d-start
            cpu.corre(0x46c2)
        else:
            cpu.corre(0x4738)
        actual=bytes(cpu.mem[0xed1f+32*i] for i in range(22))
        norm=actual if start<=d<=end and start!=0xffff else bytes(0xf6 if v==0xf7 else v for v in actual)
        assert np.array_equal(np.frombuffer(norm,np.uint8),want),(stage,d,actual,want)
        equal+=22
    return {"range_table_cpu":0x4499+6*stage,"script_start":start,"script_last":end,
            "stage_limit_from_table":last,"checkpoint_cpu":0x4212+2*stage,"checkpoint_distance":checkpoint,
            "checkpoint_unit":"colunas de oito pixels","tiles_reproduced":equal,"tile_columns":grid.shape[1],
            "map_source":"Bancos 0, 1, 11 e 12. Execução das rotinas 46C2 e 4738 do Z80 com distâncias extraídas de 4499. Os códigos F6 e F7 representam as duas fases da estrela escolhidas pelo registrador de refresh."}

def branch_tests(raw):
    cpu=cpu_image(raw);graph=[]
    for stage in (2,3,4,7,9,10,11,12):
        entry=cpu._leer16(0x6cd5+2*stage)
        for target in ((False,True) if stage<9 else (None,)):
            for edge in (False,True):
                cpu.mem[0xe061]=stage;cpu.mem[0xe107]=int(edge);cpu.mem[0xe1c0]=int(bool(target));cpu.mem[0xe065]=3
                cpu.mem[0xe150]=1;cpu.mem[0xe200]=1;cpu.sp=0xf000;cpu._push(0xfffe);cpu.pc=entry;steps=[]
                for _ in range(110):
                    if cpu.pc in (0x6fc6,0x6fd0,0xfffe) or (target is False and len(steps)>3):break
                    steps.append(cpu.pc);cpu._una()
                destination=cpu.mem[0xe061] if cpu.pc==0x6fc6 else None
                if (target or stage>=9) and edge:assert destination is not None and destination!=stage,(stage,entry,cpu.pc)
                if (target or stage>=9) and not edge:assert cpu.pc==0xfffe
                graph.append({"stage":stage,"target_flag":target,"end_gate":edge,"routine_cpu":entry,"executed_pc":steps,
                              "exit_pc":cpu.pc,"next_stage_written":destination})
    return graph

def real_windows(grid,d):
    tiles=grid.copy();tiles[tiles==0xf7]=0xf6
    ranges=[];seen=set();equal=0;total=0
    for buf in blocks(d/"windows.bin",776):
        frame,scroll,nt=struct.unpack_from("<IHH",buf)
        screen=np.frombuffer(buf,np.uint8,offset=8).copy().reshape(24,32)
        screen[screen==0xf7]=0xf6
        starts=np.arange(max(0,scroll-37),min(tiles.shape[1]-31,scroll+4))
        if not len(starts):continue
        stacks=np.stack([tiles[:,i:i+32] for i in starts])
        occupied=stacks!=0
        best=None
        for top in range(3):
            view=screen[top:top+22]
            hits=(stacks==view)&occupied
            counts=occupied.sum((1,2));matches=hits.sum((1,2))
            idx=np.argmax((matches+1)/(counts+2))
            key=(float((matches[idx]+1)/(counts[idx]+2)),int(matches[idx]))
            if best is None or key>best[0]:
                best=(key,int(starts[idx]),top,int(counts[idx]),int(matches[idx]),int((stacks[idx]==view).sum()))
        key,left,top,n,m,all_match=best
        if n<8 or m<.80*n:continue
        seen.update(range(left,left+32));total+=704;equal+=all_match
        if not ranges or ranges[-1]["left"]!=left:
            ranges.append(dict(frame=frame,scroll=scroll,left=left,VDP_names=nt,top=top,occupied=n,equal_occupied=m,equal_total=all_match))
    return {"source":rel(d/"windows.bin"),"windows_by_new_left":ranges,"confirmed_column_union":len(seen),"frame_tiles_compared":total,"frame_tiles_equal":equal}

def main():
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);p.add_argument("--only",type=int);p.add_argument("--capture-only",action="store_true");a=p.parse_args()
    r=cartridge(); stages=[a.only] if a.only else list(range(1,13));b=base(r);rid=r["id"]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(lambda pair:run(r,*pair),[(i,protected) for protected in (False,True) for i in stages]))
    if a.capture_only:return
    raw=(ROOT/r["rom"]).read_bytes();index=read(b/"Stages/Maps"/rid/"index.json");dest=b/"Stages/Events"/rid
    route_index=[]
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius/tools"))
    import graficos as graphics
    for st in stages:
        d=b/"Validation"/rid/f"classic-{st:02d}";row=index[st-1];extended=d.with_name(d.name+"-guard")
        original=json.loads(gzip.decompress((ROOT/row["data"]).read_bytes()))["data"]
        with (extended/"events.tsv").open() as f:
            event=next(x for x in csv.DictReader(f,delimiter="\t") if int(x["stage"])==st and x["event"] in ("advance","branch"))
        last=int(event["scroll"])
        # A rotina 6FE0 incrementa E061 antes do teste de volta ao título, em 6FE1..6FE6.
        successor=int(event["value"])
        if event["event"]=="advance" and successor==9:successor=1
        grid=[line[:last+1] for line in original]
        for x in range(len(grid[0]),last+1):
            column=graphics.columna_de_estrellas(raw,x)
            for y,v in enumerate(column):grid[y].append(v)
        tiles=np.array(grid,np.uint8)
        proof=machine_columns(raw,st,tiles);hardware=real_windows(tiles,d);guarded=real_windows(tiles,extended)
        region=b/"Stages/Maps"/rid/"percursos";region.mkdir(exist_ok=True)
        foreground=region/f"stage-{st:02d}.png";data=region/f"stage-{st:02d}.json.gz"
        if grid==original:
            write(foreground,(ROOT/row["image"]).read_bytes())
        else:
            vram=(b/"Graphics/Tiles"/rid/f"stage-{st:02d}.vram").read_bytes()
            graphics.dibuja_mapa(vram,grid).save(foreground)
        write(data,gzip.compress(json.dumps({"id":row["id"],"grid_format":"tile_rows","data":grid,"last_observed_scroll":last,"successor":successor},separators=(",",":")).encode(),mtime=0))
        entry=dict(row,image=rel(foreground),data=rel(data),dimensions_px=[8*(last+1),176],source="p00:46C2/4738 e transição Z80 em "+event["event"]+" no openMSX",stored_assembly_map=row["data"],stored_assembly_image=row["image"],event_log=rel(extended/"events.tsv"),end_frame=int(event["frame"]),last_scroll=last,successor=successor,comparison=rel(dest/f"stage-{st:02d}.json"))
        route_index.append(entry)
        dump(dest/f"stage-{st:02d}.json",dict(rom_id=rid,stage=st,map=rel(data),image=rel(foreground),prior_grid=row["data"],terminal=event,next_stage=successor,cpu=proof,VDP=hardware,extended_VDP=guarded,extended_capture=rel(extended/"capture.json"),extended_events=rel(extended/"events.tsv"),extended_actor_stream=rel(extended/"actors.bin"),capture=rel(d/"capture.json"),events=rel(d/"events.tsv"),actor_stream=rel(d/"actors.bin")))
        print(st,proof["tiles_reproduced"],guarded["confirmed_column_union"],flush=True)
    if not a.only:dump(b/"Stages/Maps"/rid/"route-index.json",route_index)
    dump(dest/"bonus.json",{"rom_id":rid,"branches":branch_tests(raw),"normal_restart_table":list(raw[0x18f:0x193]),
          "trigger":"A bifurcação usa E1C0 e a condição de fim usa E107. Os testes entram na rotina de cada fase e executam até a gravação de destino ou até o ramo normal. Eventos de partida têm arquivo separado."})

if __name__=="__main__":main()
