"""Fichas de inimigos, poses e trajetórias de Salamander MSX. Reproduz a inicialização de cada tipo no Z80."""
import argparse
import os
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from common import ROOT,base,corpus,dump,file_sha,launch,read,rel,sha
from msx import initialize,write_grid

def type_trials(r,jobs):
    dest=base(r)/"Validation"/r["id"]/"salamander-types";dest.mkdir(parents=True,exist_ok=True)
    script=ROOT/"tools/salamander_type.tcl";sig=sha((r["sha256"]+file_sha(script)).encode())
    def one(t):
        name=f"type-{t:02x}";result=dest/(name+".tsv");stamp=dest/(name+".json")
        if not stamp.is_file() or not result.is_file() or read(stamp)["signature"]!=sig:
            user=ROOT/"cache"/"salamander-types"/name;user.mkdir(parents=True,exist_ok=True)
            env=dict(os.environ,ENT_TYPE=str(t),ENT_TRACE=str(result),OPENMSX_USER_DATA=str(user),
                   OPENMSX_SYSTEM_DATA=str(ROOT/"vendor/openmsx/share"),SDL_AUDIODRIVER="dummy")
            launch([ROOT/"vendor/openmsx/openmsx.exe","-machine","C-BIOS_MSX1","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",script],
                   env=env,timeout=100,log=ROOT/"logs"/("salamander-"+name+".log"))
            cells=result.read_text().strip().split("\t");assert len(cells)==7 and bytes.fromhex(cells[-1])[0]==t,(t,cells)
            dump(stamp,{"signature":sig,"type":t,"trace":rel(result),"rom_id":r["id"],"sample_pc":0x66be,"injection_pc":0x65bd})
        return t,result
    with ThreadPoolExecutor(max_workers=jobs) as pool:return dict(pool.map(one,range(1,66)))

def pose(e):
    if e[0] in (0x31,0x3f):return None
    if e[11]&64:
        return ("cell",e[50],e[19],e[20]) if e[50]<56 and 0<e[19]<=8 and 0<e[20]<=12 else None
    count=e[11]&63
    if not 1<=count<=4:return None
    parts=[(0,0,e[48],e[49])]
    for i in range(count-1):
        y,x,t,c=e[52+4*i:56+4*i]
        if y in (0xd0,0xe0):continue
        parts.append(((y-e[4]+128)%256-128,(x-e[6]+128)%256-128,t,c))
    return tuple(parts)

def picture(pose_data,sprites,tiles,snaps):
    import dibuja
    table=dibuja.PALETA
    proof=[]
    if pose_data[0]=="cell":
        import bloques
        _,form,rows,cols=pose_data
        box=Image.new("RGBA",(8*cols,8*rows));win=bloques.ventana_de(14)
        pointer=win.w(0x90a1+2*form)
        for y in range(rows):
            for x in range(cols):
                code=win(pointer+y*cols+x);colors=code*8;bits=0x2000+colors
                proof.append((code,any(v[bits:bits+8]==tiles[bits:bits+8] and v[colors:colors+8]==tiles[colors:colors+8] for v in snaps)))
                for j in range(8):
                    line=tiles[bits+j];color=tiles[colors+j]
                    for i in range(8):
                        tone=(color>>4) if line&(128>>i) else color&15
                        if tone:box.putpixel((8*x+i,8*y+j),(*table[tone],255))
        return box,sorted(set(proof))
    parts=[(dy,dx-(32 if col&128 else 0),index,col&15) for dy,dx,index,col in pose_data if col&15]
    if not parts:return None,[]
    left=min(x for y,x,t,c in parts);upper=min(y for y,x,t,c in parts)
    box=Image.new("RGBA",(max(x for y,x,t,c in parts)+16-left,max(y for y,x,t,c in parts)+16-upper))
    for y,x,t,c in reversed(parts):
        ix=0x1800+(t&252)*8;pattern=sprites[ix:ix+32]
        proof.append((t&252,any(v[ix:ix+32]==pattern for v in snaps)))
        for j in range(16):
            for i in range(16):
                if pattern[16*(i//8)+j]&(128>>(i%8)):box.putpixel((x-left+i,y-upper+j),(*table[c],255))
    return box,sorted(set(proof))

def observed(r):
    import vram,enemigos
    rid=r["id"];base_dir=base(r);per=defaultdict(list);trajectory=base_dir/"Entities/Enemies"/rid
    for s in range(1,8):
        d=base_dir/"Validation"/rid/f"world-{s:02d}";route=read(d/"route.json")
        source=ROOT/route["actors"];raw=source.read_bytes();size=enemigos.REG
        assert len(raw)%size==0
        skins=vram.sprites_de_la_fase(s);tiles=vram.de_la_fase(s)
        snaps=[(ROOT/x["VRAM"]).read_bytes() for x in route["snapshots"] if x["stage"]==s and x["controller"]==5]
        types=defaultdict(lambda:{"samples":[],"poses":{},"states":Counter(),"transitions":Counter()})
        previous={}
        for ordinal in range(len(raw)//size):
            start=ordinal*size;blk=raw[start:start+size]
            if blk[0x401]!=s or any(blk[64*k]>65 for k in range(12)):
                previous.clear();continue
            for k in range(12):
                e=blk[64*k:64*k+64];t=e[0]
                if not t:previous.pop(k,None);continue
                unit=types[t];state=e[1];unit["states"][state]+=1
                p=pose(e);ix=None
                if p is not None:
                    if p not in unit["poses"]:unit["poses"][p]=len(unit["poses"])
                    ix=unit["poses"][p]
                old=previous.get(k)
                if old and old[0]==t and old[1]!=state:unit["transitions"][(old[1],state)]+=1
                previous[k]=(t,state)
                unit["samples"].append([ordinal,k,blk[0x402]+256*blk[0x403],e[6],e[4],state,e[13],e[14],e[15],ix])
        for t,unit in sorted(types.items()):
            asset=trajectory/"poses"/f"s{s:02d}-t{t:02x}";asset.mkdir(parents=True,exist_ok=True)
            poses=[];images=[]
            for p,num in unit["poses"].items():
                bitmap,matched=picture(p,skins,tiles,snaps);image=None
                if bitmap is not None and bitmap.getbbox():
                    image=asset/f"p{num:03d}.png";bitmap.save(image)
                    if all(x[1] for x in matched):images.append(rel(image))
                poses.append({"index":num,"components":p,"image":rel(image) if image else None,"patterns_compared_to_stage_VRAM":matched})
            path=asset/"trajetorias.json.gz"
            write_grid(path,{"stage":s,"type":t,"source":rel(source),"source_record_bytes":size,"period_seconds":0.1,"first_sample_seconds":21,
               "fields":["sample","slot","scroll_units","x","y","IX01","HP","extent_y","extent_x","pose"],"samples":unit["samples"],"poses":poses,
               "state_field":"IX+01. Mudanças observadas na mesma vaga em amostras sucessivas. Objetos recriados entre amostras podem reutilizar uma vaga."})
            per[t].append({"stage":s,"samples":len(unit["samples"]),"state_counts":dict(sorted(unit["states"].items())),
                          "state_changes":[[a,b,n] for (a,b),n in sorted(unit["transitions"].items())],
                          "poses":len(poses),"images_with_all_patterns_verified":len(images),"image":images[0] if images else None,"trajectory":rel(path)})
    return per

def main():
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);p.add_argument("--trials-only",action="store_true");a=p.parse_args()
    r=next(v for v in corpus() if v["platform"]=="MSX" and v["game"]=="salamander");raw,pkg=initialize(r)
    trials=type_trials(r,a.jobs)
    if a.trials_only:return
    samples=observed(r);rid=r["id"];records=[]
    for t,trial in trials.items():
        attempts,natural,stage,ix,override,desc,state=trial.read_text().strip().split("\t")
        data=bytes.fromhex(desc);e=bytes.fromhex(state);cpu=0x6c5d+7*t;offset=8192+cpu-0x6000
        assert data==raw[offset:offset+7] and e[0]==t and e[12]==int(override)
        calculated=[data[0],data[1],data[2],data[3],data[4],8 if int(override) else data[5]&15,data[6]]
        # 6644..66AE copia os sete campos; a cor pode ser substituída em 66B6.
        actual=[e[i] for i in (11,13,14,15,48,49,50)]
        assert calculated==actual,(t,calculated,actual)
        addr=0x66c1+2*(t-1);ptr=8192+addr-0x6000;g=samples.get(t,[])
        destruction_selector=data[5]>>4
        records.append({"id":f"{rid}:actor-type:{t:02x}","rom_id":rid,"type":t,"name":f"Objeto {t:02X} de Salamander",
            "source":{"bank":1,"cpu":cpu,"offset":offset,"bytes_hex":desc},"initialization_pointer":{"bank":1,"cpu":addr,"offset":ptr,"target_cpu":int.from_bytes(raw[ptr:ptr+2],"little")},
            "initial_HP_counter":data[1],"collision_extent_y":data[2],"collision_extent_x":data[3],"hardware_parts_field":data[0]&63,
            "character_graphics":bool(data[0]&64),"initial_pattern":data[4],"initial_colour":data[5]&15,"initial_character_shape":data[6],
            "destruction_sound_selector":destruction_selector,"destruction_sound_command_if_selected":raw[2*8192+0x8ce4-0x8000+destruction_selector] if destruction_selector<5 else None,
            "original_damage_tests":{"collision_cpu":0x8c10,"ordinary_damage_cpu":0x8c67,"special_projectile_0c":0x8c70,"death_sound_cpu":0x8c9c,"group_drop_cpu":0x8ce9},
            "controlled_initialization":{"attempts":int(attempts),"natural_type_replaced":int(natural),"stage":int(stage),"IX":int(ix),"drop_flag":int(override),"evidence":rel(trial),"equal_fields":7},
            "stages_observed":g,"image":next((v["image"] for v in g if v["image"]),None)})
    dump(base(r)/"Entities/Enemies"/rid/"actor-types.json",records)
    print(len(records),"tipos validados,",len(samples),"observados,",sum(x["samples"] for g in samples.values() for x in g),"amostras",flush=True)
if __name__=="__main__":main()
