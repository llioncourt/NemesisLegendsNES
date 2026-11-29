"""Conferência dos chefes pelos índices das ROMs, sem usar as rotinas de desenho dos extratores."""
from collections import defaultdict
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,dump,read
from graphics import palette_nes


def verify_brain(r,raw,folder):
    assets=read(folder/"index-chefes-de-fundo.json")["assets"]
    anim=next(x for x in assets if x["role"]=="boss.reveal.animation")
    source=anim["source"]
    initial=bytearray(8192)
    for stream in source["chr"]["streams"]:
        p=stream["file_offset"];stop=p+stream["length"]
        while True:
            dest=raw[p]+256*raw[p+1];p+=2
            while raw[p] not in (127,255):
                op=raw[p];p+=1
                if op&128:
                    size=op&127 or 256;block=raw[p:p+size];p+=size
                else:
                    size=op or 256;block=bytes([raw[p]])*size;p+=1
                for k,v in enumerate(block):
                    if dest+k<8192:initial[dest+k]=v
                dest+=size
            op=raw[p];p+=1
            if op==255:break
        assert p==stop
    before=np.frombuffer(initial[4096:],np.uint8).reshape(256,2,8)
    target=before.copy()
    q=source["brain_source"]["file_offset"]
    target[160:199]=np.frombuffer(raw[q:q+624],np.uint8).reshape(39,2,8)
    q=source["wall_source"]["file_offset"]
    target[44:48]=np.frombuffer(raw[q:q+16],np.uint8).reshape(2,8)
    m=read(folder/"mapas/fase-1.json")["pages"][str(source["native_page"])]
    t,a=np.asarray(m["tiles"],int),np.asarray(m["attrs"],int)
    palette=read(folder/"paletas/fase-1.json")
    array=np.asarray(palette);master=palette_nes()
    ordered=[*range(44,48),*range(160,199)]
    trace=read(folder/"sequencias-chefes/fase-1-cerebro.json")
    assert len(trace["updates"])==704 and len(set(t.flatten())&set(ordered))==43
    indices=trace["visible_start_ticks"];rate=trace["reference_hz"]
    previous=None;index=0;sweep_masks=[]
    for sweep in range(65):
        mask=np.zeros(8,np.uint8)
        for k in range(sweep):
            y,xx=divmod(k*19%64,8)
            mask[y]|=128>>xx
        sweep_masks.append(mask)
    with Image.open(ROOT/anim["file"]) as png:
        duration=0
        for k in range(705):
            s,partial=divmod(k,11)
            stencil=np.zeros((256,1,8),np.uint8)
            stencil[ordered,0]=sweep_masks[s]
            if partial:
                y,xx=divmod(s*19%64,8);stencil[ordered[:partial*4],0,y]|=128>>xx
            now=(target&stencil)|(before&~stencil)
            bits=np.unpackbits(now[:,:,:,None],axis=3)
            colour=bits[:,0]+2*bits[:,1]
            tex=colour[t];mapped=np.where(tex!=0,array[4*a[:,:,None,None]+tex],array[0])
            rgb=master[mapped].transpose(0,2,1,3,4).reshape(t.shape[0]*8,t.shape[1]*8,3)
            if previous is not None and np.array_equal(previous,rgb):continue
            assert indices[index]==k
            png.seek(index)
            assert np.array_equal(np.array(png.convert("RGB")),rgb),(r["id"],k,index)
            duration+=png.info["duration"]
            previous=rgb;index+=1
        assert index==png.n_frames==len(indices)
        assert abs(duration-round(705000/rate))<=1
    return {"native_updates":704,"logical_frames_checked":705,"stored_frames":index,"tile_pixel_writes":64*len(ordered),
            "different_native_body_tiles":39,"frequency":rate,"duration_ms":duration}


def verify_moai(raw,folder):
    assets=read(folder/"index-moais.json")["assets"];events={}
    for a in assets:
        if not a["role"].startswith("enemy.moai.") or a["category"]!="inimigos":continue
        for e in a["details"]["instances"]:
            p=e["wave_file"];assert list(raw[p:p+5])==e["wave_bytes"] and raw[p+1]-240==e["variant"]
            events[p]=e
        src=a["source"];pos=src["chr_file"]
        table=np.frombuffer(raw[pos:pos+4096],np.uint8).reshape(256,16)
        cells=np.array(a["details"]["tiles"],int);attrs=np.array(a["details"]["attribute_indices"],int)
        p,q=[t["file_offset"] for t in src["palettes"]]
        pal=list(raw[p+2:p+10]+raw[q:q+8]);master=palette_nes()
        with Image.open(ROOT/a["file"]) as im:pix=np.array(im.convert("RGB"))
        for dy in range(8):
            for dx in range(8):
                value=((table[cells,dy]>>(7-dx))&1)+2*((table[cells,dy+8]>>(7-dx))&1)
                idx=np.where(value,np.array(pal)[4*attrs+value],pal[0])
                assert np.array_equal(pix[dy::8,dx::8],master[idx&63])
    assert len(events)==45
    return {"moai_wave_records":len(events),"images_checked":sum(a["category"]=="inimigos" for a in assets),
            "variants":sorted({e["variant"] for e in events.values()})}


def verify_shapes(raw,folder):
    index=read(folder/"index-chefes-do-cartucho.json")["assets"];n=0;encounters=set();cycles=[]
    for a in index:
        if a["role"]=="boss.assembly":
            encounters.add((a["details"]["stage"],a["details"]["boss"]))
            continue
        if a["role"]=="boss.cycle":
            with Image.open(ROOT/a["file"]) as im:
                for k in range(im.n_frames):im.seek(k);im.load()
                cycles.append(im.n_frames)
            continue
        if a["role"]!="boss.tilemap":continue
        model=read(ROOT/a["file"]);src=a["source"];rr=src["data"];p=rr["file_offset"];end=p+rr["length"]
        pointer=src["pointer"]["file_offset"]
        assert int.from_bytes(raw[pointer:pointer+2],"little")==rr["cpu"]
        raw_field=raw[p:end]
        if model["packed"]:
            i=0;j=0;decoded=bytearray(1024)
            while raw_field[i]:
                op=raw_field[i];i+=1
                if op==128:j=int.from_bytes(raw_field[i:i+2],"little")-0xca00;i+=2;continue
                if op>128:length=op&127;values=raw_field[i:i+length];i+=length
                else:length=op;values=bytes([raw_field[i]])*length;i+=1
                decoded[j:j+length]=values;j+=length
            assert i+1==len(raw_field)
        else:decoded=raw_field
        assert model["rows"]==decoded[0] and model["columns"]==decoded[1]
        assert np.asarray(model["tiles"],np.uint8).tobytes()==decoded[2:2+decoded[0]*decoded[1]]
        n+=1
    assert n==214 and len(encounters)==14 and len(cycles)==4
    return {"matrices_checked":n,"boss_encounters":len(encounters),"stored_cycle_lengths":cycles}


def verify_spawn_poses(row,raw,folder):
    pictures={a["id"]:a for a in read(folder/"index-bancos.json")["assets"]}
    entries=read(folder/"index-inimigos-por-onda.json")["assets"]
    checked=set()
    for a in entries:
        d=a["details"];src=a["source"];template=pictures[src["metasprite_asset"]]
        ptr=src["state_pointer_file"];pc=int.from_bytes(raw[ptr:ptr+2],"little")
        assert src["actor_state_file"]%8192==((row["prg_start"]+pc)%8192)
        assert src["visible_state_pointer_file"]==ptr+2*(d["actor_state"]-1)
        for h in src["occurrences"]:
            n=h["wave_file"];member=h["member_file"];p=h["page_pointer_file"]
            assert int.from_bytes(raw[p:p+2],"little")>=0x8000
            assert raw[n]==h["trigger"] and raw[member:member+2]==bytes((h["cross"],h["parameter"]))
            assert n+2<=member<n+2+2*(1+(raw[n+1]>>6))
            assert raw[n+1]&63==d["actor"]&63
            assert all(raw[x]==0x9d for x in h["selector_stores"])
            checked.add((n,member))
        flag=d["attribute"];japan=row["region"]=="Japan" and row["game"]=="salamander"
        marker=raw[template["source"]["file_offset"]]
        ordinary=row["game"]=="gradius2" or d["record"]<128 or (marker==253 if japan else marker>=128)
        native=template["details"]["parts_y_tile_attr_x"];parts=d["pieces"]
        assert len(parts)==len(native)
        for (y,t,c,x),(ny,nt,nc,nx) in zip(parts,native):
            assert (x,y,t)==(nx,ny,nt)
            expected=(nc|flag) if ordinary or not flag else (nc&252)|flag
            assert c==expected
        if flag==0 and not d["graphics_scroll"]:
            with Image.open(ROOT/a["file"]) as lh, Image.open(ROOT/template["file"]) as rh:
                assert np.array_equal(np.array(lh.convert("RGBA")),np.array(rh.convert("RGBA")))
    return {"entry_poses_checked":len(entries),"spawn_members":len(checked)}


def run():
    report={}
    for row in corpus():
        folder=base(row)/"AssetsROM"/row["id"];raw=(ROOT/row["rom"]).read_bytes()
        game=row["game"];plat=row["platform"]
        if plat=="NES" and game=="salamander":
            report[row["id"]]=verify_brain(row,raw,folder)
            arm=read(folder/"index-tentaculo.json")["assets"]
            selectors=next(x for x in arm if x["role"]=="boss.arm.selectors");table=read(ROOT/selectors["file"]);src=selectors["source"]
            q=src["startup_waits_file"];assert list(raw[q:q+7])==table["waits"]
            q=src["default_angles_file"];assert raw[q+2]==raw[q+3]==16 and table["angles_to_record"][16]==0x4d
            q=src["extension_xy_table_file"];assert raw[q+4:q+8]==bytes((0,255,0,255))
            for a in arm:
                if a["role"]!="boss.arm.extension":continue
                d=a["details"];x=d["reach_px"]
                assert d["centers_xy"]==[[i,0] for i in range(-x,1,16)]
                with Image.open(ROOT/a["file"]) as im:
                    assert im.size==(x+16,16)
            report[row["id"]]["arm_reaches_checked"]=[a["details"]["reach_px"] for a in arm if a["role"]=="boss.arm.extension"]
        elif plat=="NES" and game=="gradius":report[row["id"]]=verify_moai(raw,folder)
        elif game=="nemesis3":report[row["id"]]=verify_shapes(raw,folder)
        elif game=="gradius" and plat=="MSX":
            cases=read(folder/"index-big-core.json")["assets"]
            for a in cases:
                if a["role"]!="boss.bigcore":continue
                off=lambda pc:8192+(pc&8191)
                tiles=np.frombuffer(raw[off(0x7ee6):off(0x7f3e)],np.uint8).copy().reshape(8,11)
                for n,key,addr,x in ((6,"shield_graphic",0x7f3e,1),(3,"core_graphic",0x7f62,4)):
                    k=a["details"][key];p=off(addr)+6*k;assert k<n
                    tiles[3:5,x:x+3]=np.frombuffer(raw[p:p+6],np.uint8).reshape(2,3)
                assert tiles.tolist()==a["details"]["tilemap"]
            report[row["id"]]={"big_core_states_checked":sum(a["role"]=="boss.bigcore" for a in cases)}
            msmoai=read(folder/"mapas/fase-03-moais.json");refs=msmoai["objects"]
            assert msmoai["stop_distances"]==[415,431] and np.asarray(msmoai["tiles"]).shape==(22,432)
            assert len(refs)==44 and len({q["file_offset"] for q in refs})==len(refs)
            for q in refs:
                p=q["file_offset"];assert raw[p:p+3]==q["distance"].to_bytes(2,"little")+bytes([q["flag"]])
                assert q["type"]==3+(raw[p+2]>>6) and q["row"]==raw[p+2]&31
            report[row["id"]]["moai_placements_checked"]=len(refs)
        elif game=="gradius2" and plat=="MSX":
            entries=read(folder/"index-inimigos-de-cenario.json")["assets"];linked=set()
            for a in entries:
                if a["role"]=="enemy.turret.aim":
                    for inst in a["details"]["instances"]:
                        p=inst["file"];assert raw[p+2]==inst["flags"] and int.from_bytes(raw[p:p+2],"little")==inst["scroll_column"]
                        linked.add(p)
                if a["role"]=="boss.damage":
                    p=a["source"]["hp_instruction"]["file_offset"]
                    assert raw[p]==0x3e and all(h<=raw[p+1] for h in a["details"]["health_counter"])
            report[row["id"]]={"turret_record_offsets_checked":len(linked),"damage_images":sum(a["role"]=="boss.damage" for a in entries)}
        elif game=="gradius2":
            rows=read(folder/"index-ave-de-fogo.json")["assets"]
            assert len(rows)==15
            for a in rows:
                d=a["details"];src=a["source"];h=src["head_selectors_file"];p=src["feet_selectors_file"]
                assert (d["head"]==0 and d["feet"] in raw[p:p+4]) or (d["feet"]==0 and d["head"] in raw[h:h+2])
                for stream in src["static_patches"]+[src["head_patch"],src["feet_patch"]]:
                    pos=stream["file_offset"];assert (1 if raw[pos]==255 else raw[pos]+1)==stream["length"]
            report[row["id"]]={"bird_selection_states":len(rows),"boss_rush_bodies":len(read(folder/"index-chefes-de-fundo.json")["assets"])}
        elif game=="salamander":
            entries=read(folder/"index-cerebro.json")["assets"];poses=[a for a in entries if "angles" in a.get("details",{})]
            for i,a in enumerate(poses):
                assert a["details"]["angles"]==[136 if k<i or k==4 else 128 for k in range(5)]
                assert len(a["details"]["pieces_x_y_cpu"])==5
            report[row["id"]]={"initial_arm_poses":len(poses),"eye_states":sum("eye_origin" in a.get("details",{}) for a in entries)}
        if plat=="NES" and game!="gradius":report[row["id"]].update(verify_spawn_poses(row,raw,folder))
    assert len(report)==13
    dump(ROOT/"Comparacao/verificacao-chefes.json",{"method":"conferência estática dos arquivos e dos dados originais","roms":report})
    print("Conferência de chefes e inimigos",len(report),"ROMs",flush=True)

if __name__=="__main__":run()

