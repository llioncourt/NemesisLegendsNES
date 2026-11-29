"""Descritores e colisões de Nemesis 2 e 3. Cruza cópias reais do Z80 com os sete bytes de cada tipo."""
import csv
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from common import *
from msx import initialize

def capture(r):
    d=base(r)/"Validation"/r["id"]/"entity-initialization";d.mkdir(parents=True,exist_ok=True)
    f=ROOT/"tools/msx_entities.tcl";sig=sha((r["sha256"]+file_sha(f)).encode())
    if not (d/"capture.json").exists() or read(d/"capture.json")["signature"]!=sig:
        env=dict(os.environ,ENT_OUT=str(d),ENT_GAME=r["game"],OPENMSX_USER_DATA=str(d/"userdata"),OPENMSX_SYSTEM_DATA=str(ROOT/"vendor/openmsx/share"),SDL_AUDIODRIVER="dummy")
        launch([ROOT/"vendor/openmsx/openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",f],env=env,timeout=220,log=ROOT/"logs"/("entity-"+r["game"]+".log"))
        dump(d/"capture.json",{"signature":sig,"source_rom":r["rom"],"frames":12600,"emulator":"openMSX","instrument":rel(f),"register":"IX","record_bytes":64,"trace":rel(d/"initializations.tsv")})
    return d/"initializations.tsv"

def control_table(r,max_type,folder):
    script=ROOT/"tools/msx_type_probe.tcl";dest=folder/"probed";dest.mkdir(exist_ok=True)
    sig=sha((file_sha(script)+r["sha256"]).encode());checkpoint=dest/"profile.json"
    previous=read(checkpoint).get("signature") if checkpoint.exists() else None
    def test(typ):
        recorded=dest/f"type-{typ:02x}.tsv"
        if previous!=sig or not recorded.is_file():
            user=ROOT/"cache"/"msx-type-probes"/r["id"]/f"{typ:02x}";user.mkdir(parents=True,exist_ok=True)
            env=dict(os.environ,ENT_GAME=r["game"],ENT_TYPE=str(typ),ENT_TRACE=str(recorded),OPENMSX_USER_DATA=str(user),OPENMSX_SYSTEM_DATA=str(ROOT/"vendor/openmsx/share"),SDL_AUDIODRIVER="dummy")
            launch([ROOT/"vendor/openmsx/openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",script],env=env,timeout=65,log=ROOT/"logs"/f"actor-{r['game']}-{typ:02x}.log")
        line=recorded.read_text().strip().split("\t");frame,attempts,old,requested,pc,address=map(int,line[:6]);assert requested==typ
        return {"type":typ,"frame":frame,"attempts":attempts,"natural_type_replaced":old,"pc":pc,"IX":address,"record_hex":None if pc<0 else line[6],"source":rel(recorded)}
    with ThreadPoolExecutor(max_workers=3) as pool:observed=list(pool.map(test,range(1,max_type+1)))
    dump(checkpoint,{"signature":sig,"source":rel(script),"method":"Um processo novo por tipo. No ponto de entrada da rotina original, apenas o registrador A recebe o tipo solicitado. A coleta termina após a cópia dos campos, antes do despachador específico. Em caso de recusa conserva-se o número de tentativas e o limite de quadros.","rows":observed})
    return {q["type"]:q for q in observed}

def run(r):
    rom,_=initialize(r);import paginas
    rid=r["id"];d=base(r)/"Entities/Enemies"/rid;d.mkdir(parents=True,exist_ok=True)
    folder=d/"types";folder.mkdir(exist_ok=True)
    second=r["game"]=="gradius2";max_type=65 if second else 74
    bank,table=(0,0x4f45) if second else (19,0xa489)
    init_bank,pointers=(0,0x4df3) if second else (1,0x775c)
    pc=0x4de2 if second else 0x7744
    def offset(b,a):return 8192*b+a-paginas.ORG[b]
    reader=offset(0 if second else 1,0x4d51 if second else 0x769b)
    assert table.to_bytes(2,"little") in rom[reader-5:reader+6]
    obs=defaultdict(list);source=capture(r);controlled=control_table(r,max_type,source.parent)
    with source.open(encoding="ascii",newline="") as f:
        for line,row in enumerate(csv.DictReader(f,delimiter="\t"),2):
            value=bytes.fromhex(row["record_hex"]);typ=int(row["declared_type"]);assert len(value)==64 and 1<=typ<=max_type
            at=offset(bank,table+7*typ);fields=rom[at:at+7]
            checks=bytes([value[0x0b],*value[0x0d:0x10],*value[0x30:0x33]])
            obs[typ].append({"line":line,"frame":int(row["frame"]),"stage":int(row["stage"]),"ram_address":int(row["IX"]),"equal_by_field":[a==b for a,b in zip(checks,fields)]})
    stages=defaultdict(dict)
    if second:
        import enemigos as e
        for stage in range(12):
            members=e.tipos_de_la_fase(stage);drawn=[t for t in sorted(members) if e.se_dibuja(t)]
            sheet=Image.open(d/f"stage-{stage:02d}.png").convert("RGB")
            for typ,reason in sorted(members.items()):
                if not 1<=typ<=max_type:continue
                item={"stage":stage,"source_of_presence":reason}
                if typ in drawn:
                    i=drawn.index(typ);x=(i%12)*28+2;y=(i//12)*34+2
                    tile=sheet.crop((x,y,x+24,y+24))
                    if tile.getbbox():
                        image=folder/f"stage-{stage:02d}-type-{typ:02x}.png";tile.save(image);item["image"]=rel(image)
                stages[typ][stage]=item
    records=[]
    for typ in range(1,max_type+1):
        addr=table+7*typ;at=offset(bank,addr);val=rom[at:at+7]
        ptr=pointers+2*(typ-1);po=offset(init_bank,ptr);handler=int.from_bytes(rom[po:po+2],"little")
        grouping=list(stages[typ].values());examples=obs[typ]
        records.append({"id":f"{rid}:actor-type:{typ:02x}","rom_id":rid,"type":typ,"name":f"Tipo de objeto {typ:02X}","source":{"bank":bank,"cpu":addr,"offset":at,"bytes_hex":val.hex()},"initialization_pointer":{"table_bank":init_bank,"entry_cpu":ptr,"entry_offset":po,"target_cpu":handler},"flags":val[0],"character_graphics":bool(val[0]&64),"initial_sprite_count_field":val[0]&63,"initial_HP_counter":val[1],"collision_extent_y":val[2],"collision_extent_x":val[3],"first_sprite_pattern":val[4],"first_sprite_colour":val[5],"character_picture":val[6],"representation":"limites/contadores iniciais de 8 bits; a rotina específica pode alterá-los","comparison_slots":["IX+0B","IX+0D","IX+0E","IX+0F","IX+30","IX+31","IX+32"],"sample_pc":pc,"observed_initializations":examples,"trace":rel(source),"stages_by_loader":grouping,"image":next((x["image"] for x in grouping if x.get("image")),None)})
    for e in records:
        trial=controlled[e["type"]];record=trial["record_hex"]
        if record:
            state=bytes.fromhex(record);expected=bytes.fromhex(e["source"]["bytes_hex"])
            trial["equal_by_field"]=[state[j]==v for j,v in zip((11,13,14,15,48,49,50),expected)]
        e["controlled_initialization"]=trial
        e["collision_routine_cpu"]="p02:88CE" if second else "p01:64EE"
    assert sum(map(len,obs.values()))>0
    dump(d/"actor-types.json",records)
    print(r["game"],len(records),sum(map(len,obs.values())),"criações observadas",flush=True)

if __name__=="__main__":
    games=[r for r in corpus() if r["platform"]=="MSX" and r["game"] in ("gradius2","nemesis3")]
    if len(sys.argv)>1:run(next(r for r in games if r["game"]==sys.argv[1]))
    else:
        def job(r):return launch([PY,"-X","utf8",__file__,r["game"]],timeout=400).decode("utf8").strip()
        with ThreadPoolExecutor(max_workers=2) as pool:
            for line in pool.map(job,games):print(line)
