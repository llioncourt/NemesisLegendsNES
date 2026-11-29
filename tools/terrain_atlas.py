"""Atlas por página, diferenças regionais e verificação independente dos limiares de evento."""
import csv
import gzip
import io
import json
import struct
from collections import Counter,defaultdict
from html import escape
from pathlib import Path
import numpy as np
from PIL import Image
from py65.devices.mpu6502 import MPU
from common import ROOT,base,corpus,dump,read,rel,sha,write
from terrain_trace import dest,rows,stages

def grid(path):return json.loads(gzip.decompress(path.read_bytes()))
def table(out,heads,records):
    f=io.StringIO(newline="");w=csv.writer(f);w.writerow(heads);w.writerows(records);write(out,f.getvalue())

def native_conditions(r,record):
    prg=(ROOT/r["rom"]).read_bytes()[r["prg_start"]:r["prg_start"]+r["prg_size"]];bank=record["bank"]
    m=MPU(memory=bytearray(65536));mem=m.memory
    mem[0x8000:0xc000]=prg[(bank//2)*16384:(bank//2+1)*16384]
    mem[0xc000:]=prg[-16384:]
    pc=record["cpu"];page=mem[pc+1];sub=0x77 if r["game"]=="gradius2" else page-1
    # O destino de BCC é o ramo que dispara o evento. O outro ramo retorna ao jogo.
    target=pc+4+(mem[pc+3]-256 if mem[pc+3]>=128 else mem[pc+3])
    successes=0
    for e in record["thresholds"]:
        idx=e["ordinal"];point=256*e["page"]+e["pixel"]
        for dx in (-1,0,1):
            v=point+dx;mem[page]=v//256;mem[sub]=v%256;m.y=idx*2;m.pc=pc-3;m.p=0x20
            for k in range(22):
                if m.pc==target:trigger=True;break
                if mem[m.pc]==0x60:trigger=False;break
                m.step()
            else:raise ValueError((r["id"],idx,dx,hex(m.pc)))
            assert trigger==(dx>0),(r["id"],idx,dx,trigger)
            successes+=1
    assert mem[record["table"]+2*len(record["thresholds"])]==255
    return successes

def wave_audit(r,events,progress):
    raw=(ROOT/r["rom"]).read_bytes()
    for p in progress["page_event_lists"]:
        assert raw[p["terminator_rom_offset"]]==255
        l=struct.unpack_from("<H",raw,p["pointer_rom_offset"])[0]
        assert l==p["list_cpu"]
        seq=[events[k] for k in p["event_ids"]]
        cursor=0
        for e in seq:
            a=e["rom_offset"];packet=raw[a:a+len(e["record"])]
            assert packet==bytes(e["record"]) and 2*(1+(packet[1]>>6))+2==len(packet)
            assert e["count"]==len(e["members"])==1+(packet[1]>>6)
            assert a+len(packet)<=p["terminator_rom_offset"]
            assert e["trigger_subpixel"]==packet[0] and e["trigger_page"]==p["page"]
            assert cursor==int(e["id"].split(":")[-1],16)
            cursor+=len(packet)
        if seq:assert seq[-1]["rom_offset"]+len(seq[-1]["record"])==p["terminator_rom_offset"]

def regional(jobs):
    results=[]
    for s in range(1,7):
        atoms=[(r,j) for r,n,j in jobs if n==s and r["game"]=="salamander"]
        for index,(r,j) in enumerate(atoms):
            for other,k in atoms[index+1:]:
                a,b=np.asarray(j["tiles"],np.uint8),np.asarray(k["tiles"],np.uint8)
                h,w=min(len(a),len(b)),min(a.shape[1],b.shape[1]);assert j["axis"]==k["axis"]
                ca,cb=np.array(j["attributes"],np.uint8)[:h,:w],np.array(k["attributes"],np.uint8)[:h,:w]
                delta_tiles=a[:h,:w]!=b[:h,:w];delta_attr=ca!=cb
                totals={"tile_indices_different":int(delta_tiles.sum()),"quadrant_selectors_different":int(delta_attr.sum()),
                    "cells_in_common":h*w,"extra_cells_left":int(a.size-h*w),"extra_cells_right":int(b.size-h*w)}
                n=0;by=[]
                for p,(u,v) in enumerate(zip(j["page_order"],k["page_order"])):
                    if j["axis"]=="Y-":
                        y=(len(j["page_order"])-1-p)*30;chunk=np.s_[y:y+30,:]
                    else:chunk=np.s_[:,32*p:32*(p+1)]
                    by.append([p,int(delta_tiles[chunk].sum()),int(delta_attr[chunk].sum())])
                results.append({"stage":s,"left":r["id"],"right":other["id"],"same_screen_order":j["order_storage"]==k["order_storage"],
                        "left_dictionary_size":len(j["metatile_dictionary"]),"right_dictionary_size":len(k["metatile_dictionary"]),
                        **totals,"page_tile_deltas_palette_deltas":by})
    return results

def main():
    out=ROOT/"Comparacao";db=[];jobs=[];roms={};comparative=[];event_index={}
    for r,s in stages():
        rid=r["id"];b=base(r)
        if rid not in roms:
            roms[rid]=read(b/"Stages/Maps"/rid/"index.json");event_index[rid]={x["id"]:x for x in read(b/"Stages/Spawns"/rid/"waves.json")["events"]}
        m=roms[rid][s];j=grid(ROOT/m["data"]);jobs.append((r,s+1,j));v=read(dest(r,s)/"validation.json")
        prog=b/"Stages/Events"/rid/f"progression-{s+1:02d}.json";p=read(prog);thresholds=p["progression"]["thresholds"];native=native_conditions(r,p["progression"]);wave_audit(r,event_index[rid],p)
        events=[x for x in event_index[rid].values() if x["stage"]==s+1]
        bypage=defaultdict(list)
        for e in events:bypage[e["trigger_page"]].append([e["trigger_subpixel"],e["type"],e["count"],e["rom_offset"],e["first_observed_trigger_frame"]])
        row={"id":m["id"],"rom":rid,"name":r["name"],"stage":s+1,"axis":j["axis"],"size":m["dimensions_px"],"order":j["page_order"],"dictionary_pages":m["page_definitions"],
             "png":m["image"],"data":m["data"],"collision":m["collision"],"progression":rel(prog),"validation":rel(dest(r,s)/"validation.json"),
             "thresholds":[[e["page"],e["pixel"],e["first_observed_next_ordinal"]] for e in thresholds],"spawns":bypage,
             "tail":j["order_tail"],"tail_png":m.get("order_tail_image"),"reads":j["observed_order_reads"],"end_event_page":thresholds[-1]["page"],
             "next_stage":p["stage_transitions_after_entry"],"observed_profile_pages":sorted({e["profile_page"] for e in j["profile_selections"]}),
             "edge_captures":{str(e["page"]):e["display_condition"] for e in j["profile_selections"] if "display_condition" in e},
             "validated_tiles":v["native_tile_cells_checked"],"validated_pixels":v["rendered_pixels_checked"],"ppu_anchors":v["continuous_PPU"]["distinct_page_placements"],
             "event_boundary_tests":native,"waves":len(events),"waves_observed":sum(e["first_observed_trigger_frame"] is not None for e in events),"out_of_table_waves":p["outside_static_table"]}
        battle=base(r)/"Validation"/rid/f"battle-{s+1:02d}"/"battle.json"
        if battle.is_file():
            battle_meta=read(battle);row["additional_battle_trial"]=rel(battle)
            row["additional_trial_stage_change"]=battle_meta["first_stage_index_change"]
            if not row["next_stage"] and battle_meta["first_stage_index_change"] is not None:
                row["next_stage"]=[[battle_meta["first_stage_index_change"],None]]
        if r["game"]=="gradius2" and s==4:
            aim=base(r)/"Validation"/rid/"gauntlet-05"/"battle.json";data=read(aim)
            row["aimed_battle_trial"]=rel(aim)
            if data["first_stage_index_change"] is not None:row["next_stage"]=[[data["first_stage_index_change"],None]]
        encounter_file=base(r)/"Entities/Bosses"/rid/("bosses.json" if r["game"]=="salamander" and s<2 else "late-encounters.json")
        unit=next(q for q in read(encounter_file) if q["stage"]==s+1)
        row["encounter"]={"source":rel(encounter_file),"id":unit["id"],"name":unit["name"],"image":unit["image"],"animation":unit["animation"]}
        db.append(row)
        comparative.append([rid,r["name"],s+1,j["axis"],*m["dimensions_px"],len(j["page_order"]),len(j["order_storage"]),m["page_definitions"],m["metatiles"],
                            row["validated_tiles"],row["ppu_anchors"],len(j["observed_order_reads"]),len(events),row["waves_observed"],len(thresholds),native,rel(prog),m["image"],m["data"]])
    regions=regional(jobs);dump(out/"terreno-regional.json",regions)
    fields=["rom","edicao","fase","eixo","largura_px","altura_px","paginas_mapa","entradas_ordem","telas_distintas","metatiles","celulas_testadas_6502","blocos_distintos_confirmados_PPU","indices_lidos_Mesen","ondas","ondas_observadas","limiares_de_evento","testes_de_limiar","progressao","imagem","dados"]
    table(out/"atlas-fases.csv",fields,comparative)
    dump(out/"atlas-fases.json",db)
    doc=(ROOT/"tools/terrain_atlas.html").read_text(encoding="utf8")
    write(out/"atlas-fases.html",doc.replace("/*ATLAS*/[]",json.dumps(db,separators=(",",":"),ensure_ascii=False).replace("<","\\u003c")))
    info={"stages":len(db),"pages":sum(len(x["order"]) for x in db),"stored":sum(len(x["order"])+len(x["tail"]) for x in db),
          "native_cells":sum(x["validated_tiles"] for x in db),"pixels":sum(x["validated_pixels"] for x in db),"ppu_anchors":sum(x["ppu_anchors"] for x in db),
          "waves":sum(x["waves"] for x in db),"waves_observed":sum(x["waves_observed"] for x in db),"thresholds":sum(len(x["thresholds"]) for x in db),
          "boundary_tests":sum(x["event_boundary_tests"] for x in db),"stage_change_seen":sum(bool(x["next_stage"]) for x in db),
          "direct_profile_pages":sum(len(set(x["observed_profile_pages"])&set(range(len(x["order"])))) for x in db),
          "edge_capture_modes":dict(Counter(mode for x in db for mode in x["edge_captures"].values())),
          "native_order_read_pages":sum(len(set(x["reads"])&set(range(len(x["order"])))) for x in db),
          "regions":len(regions),"ROMs":len(roms)}
    dump(out/"atlas-cobertura.json",info);print(info,flush=True)

if __name__=="__main__":main()
