"""Objetos, formações e emissão de metasprites do Gradius CNROM."""
from collections import Counter,defaultdict
from PIL import Image
from common import *
from graphics import read_state,sprite_records
from nes_maps import once

def run(r):
    b=base(r);rid=r["id"];prg=(ROOT/r["rom"]).read_bytes()[16:32784]
    def by(a):
        assert 0x8000<=a<=0xffff
        return prg[a-0x8000]
    def word(a):return by(a)|(by(a+1)<<8)
    loader=once(prg,bytes.fromhex("a5190aa8b9"));table=word(loader+5)
    assert word(loader+10)==table+1
    # Os leitores relativos abaixo têm o mesmo fluxo de opcodes nas quatro revisões.
    refs=(0xa398,0xa3e9,0xa430)
    delta=loader-0xa2d1
    desc,forms,patterns=[word(i+delta) for i in refs]
    assert [by(i-1+delta) for i in refs]==[0xb9,0xbd,0xb9] or all(by(i-1+delta) in (0xbd,0xb9) for i in refs)
    tabs=[word(table+2*i) for i in range(8)]
    sprite_sets=read(b/"Graphics/Sprites"/rid/"metasprites.json")
    byidx={a["logical_index"]:a for a in sprite_sets}
    seen=defaultdict(Counter);contexts={};timeline=[]
    for d in sorted((b/"Validation"/rid).glob("*/complete.json")):
        if d.parent.name!="partida" and not d.parent.name.startswith("stage-"):continue
        for p in sorted(d.parent.glob("*.ram")):
            ram=p.read_bytes();oam=p.with_suffix(".oam").read_bytes()
            if ram[0]!=5:continue
            actors=[]
            for i in range(32):
                idx=ram[0x120+i];obj=byidx.get(idx)
                if not obj:continue
                x,y,mask=ram[0x360+i],ram[0x320+i],ram[0x180+i]
                def parts():
                    for dy,t,f,dx in obj["parts"]:
                        xx=x+(dx if dx<128 else dx-256)
                        if dx<128 and xx>255:continue
                        yield bytes(((y+dy)&255,t,f|mask,xx&255))
                parts_=list(parts())
                if not parts_:continue
                # A DMA pode refletir o quadro anterior. Só aceite o agrupamento se cada
                # peça existe nas coordenadas, com o tile e flags previstos, no mesmo quadro.
                actual=Counter(oam[j:j+4] for j in range(0,256,4) if oam[j]<239)
                complete=not (Counter(parts_)-actual)
                actor={"slot":i,"x":x,"y":y,"type":ram[0x300+i],"visual":idx,"all_parts_in_oam":complete}
                actors.append(actor)
                if complete:
                    seen[idx][str(i)]+=1
                    if idx not in contexts:contexts[idx]=p
            if actors:timeline.append({"source":rel(p),"scenario":d.parent.name,"frame":int(p.stem[1:]),"objects":actors})
    dump(b/"Entities/Enemies"/rid/"slot-observations.json",timeline)
    fallback=next(iter(contexts.values()),b/"Validation"/rid/"partida/f001200.ram")
    atlas=b/"Graphics/Sprites"/rid/"composed";atlas.mkdir(exist_ok=True)
    for n,obj in byidx.items():
        p=contexts.get(n,fallback);v=p.with_suffix(".ppu").read_bytes();s=read_state(p.with_suffix(".state"))
        sprites=[]
        for dy,t,f,dx in obj["parts"]:
            ax,ay=(dx-256 if dx>127 else dx),(dy-256 if dy>127 else dy)
            o=bytes((100,t,f,100))+bytes((255,0,0,0))*63
            rec,pix=next(sprite_records(v,s,o));sprites.append((ax,ay,Image.fromarray(pix)))
        minx=min(x for x,y,z in sprites);miny=min(y for x,y,z in sprites)
        maxx=max(x+z.width for x,y,z in sprites);maxy=max(y+z.height for x,y,z in sprites)
        im=Image.new("RGBA",(maxx-minx,maxy-miny))
        for x,y,z in reversed(sprites):im.alpha_composite(z,(x-minx,y-miny))
        path=atlas/f"{n:02x}.png";im.save(path)
        obj.update(image=rel(path),pattern_palette_snapshot=rel(p.with_suffix(".ppu")),validated_oam_slots=dict(seen[n]),visual_scope="captura coincidente" if n in contexts else "arranjo da ROM, banco e paleta ilustrativos",origin_xy=[minx,miny])
    dump(atlas/"index.json",sprite_sets)
    events=[];enemies=defaultdict(list)
    for s in range(7):
        for ci in range((tabs[s+1]-tabs[s])//2):
            pos=word(tabs[s]+2*ci)
            for step in range(512):
                trig=by(pos)
                if trig==255:break
                cmd=by(pos+1);sz=5 if cmd>=240 else 2
                rec={"id":f"{rid}:wave:{s}:{ci}:{step}","stage":s+1,"chunk":ci,"scroll_px":512*ci+2*trig,"cpu":pos,"offset":16+pos-32768,"command":cmd,"record":list(prg[pos-32768:pos-32768+sz])}
                if sz==5:
                    rec.update(mode="inline",type=0x96 if s==2 else by(pos+3),count=1)
                elif cmd<128:
                    src=word(desc)+3*cmd;val=(by(src)-160)&255
                    rec.update(mode="single",type=val if val<48 else (val-48)&255,x=240 if val<48 else 16,y=by(src+2),style=by(src+1),count=1,descriptor=src)
                else:
                    src=word(desc+2)+((cmd*4)&255);fx=(by(src+2)*2)&255;py=(by(src+3)*3)&255
                    rec.update(mode="formation",type=by(src+1),status=by(src),count=by(forms+fx)&15,x=by(forms+fx)&240,y=by(forms+fx+1),movement_parameters=list(prg[patterns+py-32768:patterns+py-32768+3]),descriptor=src)
                enemies[rec["type"]].append(rec["id"]);events.append(rec);pos+=sz
            else:raise ValueError("Onda sem terminador")
    dump(b/"Stages/Spawns"/rid/"waves.json",{"rom_id":rid,"reader_cpu":loader,"table_cpu":table,"formation_table":forms,"pattern_table":patterns,"events":events})
    types=[{"id":f"{rid}:enemy-type:{n:02x}","rom_id":rid,"type_byte":n,"dispatch_index":n&127,"spawns":xs,"observed_metasprites":dict(Counter(str(a["visual"]) for f in timeline for a in f["objects"] if a["slot"]>=12 and a["type"]&127==n&127 and a["all_parts_in_oam"]))} for n,xs in sorted(enemies.items())]
    dump(b/"Entities/Enemies"/rid/"types.json",types)
    ident=once(prg,bytes.fromhex("a540186902c9109002a910"));anim=once(prg,bytes.fromhex("a59b8d2001a9008d4001a645"))
    player={"id":rid+":player:1","name":"Vic Viper","rom_id":rid,"slot":0,"speed_cpu":ident,"speed_bytes":list(prg[ident-32768:ident-32768+12]),"animation_cpu":anim,"position_ram_xy":[0x360,0x320],"sprite_ram":0x120,"speed_px_per_update":"min((RAM[0x40]+2) mod 256,16)/2","metasprites":[{"id":byidx[i]["id"],"image":byidx[i]["image"],"complete_frame_count":seen[i]["0"]} for i in sorted(seen) if seen[i]["0"]]}
    dump(b/"Entities/Player"/rid/"player.json",player)
    firing=once(prg,bytes.fromhex("a59b8d2001a9008d4001a645"))+0x2b
    assert by(firing)==0xa6 and by(firing+1)==0x44
    assert all(by(firing+i)==0xbd for i in (2,7,12))
    a_type,sound,b_type=[word(firing+i+1) for i in (2,7,12)]
    weapons=[{"id":f"{rid}:weapon:{mode}","rom_id":rid,"name":f"Modo de tiro {mode}","selector_ram":0x44,"fire_handler_cpu":firing,"shot_A_visual":by(a_type+mode),"shot_B_visual":by(b_type+mode),"sfx_request":by(sound+mode),"source":[16+a_type+mode-32768,16+b_type+mode-32768,16+sound+mode-32768]} for mode in range(3)]
    dump(b/"Entities/Weapons"/rid/"weapons.json",weapons)
    missiles=[]
    for label,slots in [("Tiro A",list(range(3,6))),("Tiro B",list(range(6,9))),("Míssil",list(range(9,12)))]:
        observed=[dict(sample=entry["source"],**obj) for entry in timeline for obj in entry["objects"] if obj["slot"] in slots]
        imgs=[byidx[o["visual"]]["image"] for o in observed if o["all_parts_in_oam"] and o["visual"] in byidx]
        missiles.append({"id":f"{rid}:projectile:{slots[0]}","rom_id":rid,"name":label,"slots":slots,"source":f"CPU {firing:04X}, RAM 0120+n,0320+n,0360+n","observed_samples":len(observed),"observations":observed,"image":imgs[0] if imgs else None})
    dump(b/"Entities/Projectiles"/rid/"projectiles.json",missiles)
    print(r["name"],len(events),len(types),sum(bool(x) for x in seen.values()),flush=True)
if __name__=="__main__":
    for row in corpus():
        if row["platform"]=="NES" and row["game"]=="gradius":run(row)
