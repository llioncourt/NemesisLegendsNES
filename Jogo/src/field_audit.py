"""Independent readback of the shipped OAM, APU streams and anchored arena tiles."""
import gzip
import struct
from hashlib import sha256

import numpy as np
from PIL import Image, ImageDraw
from assets import BASE, RGB, cartridge, catalogue, tiles_nes
from field_effects import SOUNDS


def verify_motion_bank(table, labels, actor_bank, effects_bank):
    """Check both exits of the resident dispatcher against the actual banked code."""
    def block(bank, start, end):
        return table(bank, start, labels[end] - labels[start])

    def transfer(opcode, target):
        return bytes([opcode]) + struct.pack("<H", labels[target])

    call = transfer(0x20, "smooth_anchor")
    draw = block(4, "draw_all", "smooth_anchor")
    choose_effects = bytes([0xa9, effects_bank, 0x8d, 0x00, 0x90])
    effects = choose_effects + transfer(0x20, "field_draw_blasts")
    enemy = b"\xa9\x0c" + call
    if effects not in draw or enemy not in draw[draw.index(effects) + len(effects):]:
        raise ValueError("Missing explosion-to-enemy draw path")

    gate = block(4, "smooth_anchor", "pilot_shape")
    if gate[:4] != bytes.fromhex("ac f0 07 f0"):
        raise ValueError("Missing interpolation flag and native branch")
    native = 5 + int.from_bytes(gate[4:5], "little", signed=True)
    # LDY/STY leaves the object type in A and the slot in X. On a native
    # frame the branch must return without touching the caller's bank.
    select_actor = bytes([0xa0, actor_bank, 0x8c, 0x00, 0x90])
    if gate[5:native] != select_actor + transfer(0x4c, "mix_anchor") or gate[native:] != b"\x60":
        raise ValueError(f"Enemy motion can fetch instructions from effects bank {effects_bank} instead of actor bank {actor_bank}")

    motion = block(actor_bank, "mix_anchor", "field_pose")
    if not motion.startswith(bytes.fromhex("8e f3 07 8d f4 07")) or motion.count(transfer(0xbd, "motion_offset")) != 2:
        raise ValueError("Actor bank does not contain both coordinate lookups")

    # Any caller that itself executes in the $C000 window must resume in
    # that same bank after RTS. All other callers below execute in resident PRG.
    sites = ((4, "draw_all", "smooth_anchor", (0, 1, 10, 12)),
             (3, "lava_draw", "brief_load", (35,)),
             (4, "bolts_draw", "arms_clear", (24,)),
             (4, "arms_draw", "arm_draw_limb", (47,)),
             (4, "arm_draw_limb", "init_gun", (49,)),
             (actor_bank, "draw_drops", "build_meter", (73,)))
    count = 0
    for bank, start, end, kinds in sites:
        code = block(bank, start, end)
        if 0xc000 <= labels[start] < 0xe000 and bank != actor_bank:
            raise ValueError(("Banked motion caller cannot return", start))
        for kind in kinds:
            if code.count(bytes([0xa9, kind]) + call) != 1:
                raise ValueError(("Missing object motion call", start, kind))
            count += 1
    return {"effects_bank": effects_bank, "actor_bank": actor_bank,
            "object_calls_checked": count, "native_path_preserves_bank": True}


def verify_field(rom, labels, end_bank, rooms, routes, output):
    chr_start=16+rom[4]*16384
    donor,original=cartridge("NES","gradius")
    bank=end_bank+4
    def read(b,addr,size):
        start=16+b*8192+(addr&8191)
        return rom[start:start+size]
    def table(b,name,size):
        return read(b,labels[name],size)
    def u8(name,index=0):
        return read(bank,labels[name]+index,1)[0]
    def pointer(low,high,index):
        return u8(low,index)+256*u8(high,index)
    def get_bg(pages):
        return b"".join(rom[chr_start+p*1024:chr_start+(p+1)*1024] for p in pages)
    def pages4(first):
        return range(first,first+4)
    def branches(b,start,size,op,dest):
        if bytes([op])+struct.pack("<H",labels[dest]) not in table(b,start,size):
            raise ValueError(("Missing gameplay dispatch",start,dest))
    fixed=rom[4]*2-1
    motion_bank=verify_motion_bank(table,labels,end_bank+1,bank)
    for b,src,dest,opcode,span in (
        (end_bank+3,"award_enemy","blast_actor",0x20,6),(bank,"field_visual_tick","blast_core",0x4c,150),
        (end_bank,"core_hit","blast_core",0x20,135),(4,"gun_step","blast_spawn",0x20,130),
        (end_bank+1,"moai_hit","blast_impact",0x20,350),(end_bank+17,"s8_finish_block","blast_spawn",0x20,130),
        (end_bank+1,"big_camera","arena_moved",0x4c,3),(end_bank,"core_camera","arena_moved",0x4c,3),
        (4,"frame_loop","field_audio",0x20,135),(4,"draw_all","field_draw_blasts",0x20,320),
        (4,"draw_all","arena_prepare",0x20,64),(3,"forge_audio_tick","fx_preview",0x20,32),
        (fixed,"live_enter","arena_still",0x20,32)):
        branches(b,src,span,opcode,dest)
    if table(fixed,"arena_still",10)!=bytes.fromhex("a900852a85298d6f0760"):
        raise ValueError("Boss camera changed its screen origin")
    # Read both levels of sound tables as the cartridge does, without calling
    # the compiler's driver decoder. Preserve register order within each lane.
    sound_counts={}
    for i,cmd in enumerate(SOUNDS):
        fixture=BASE/"BaseNES/Audio/Original"/donor["id"]/"comandos"/f"cmd-{cmd:02x}.apu.gz"
        trace=list(struct.iter_unpack("<IHB",gzip.decompress(fixture.read_bytes())))
        n=0
        for lane in range(4):
            ptr=pointer("fx_sound_lo","fx_sound_hi",i*4+lane)
            if not ptr:
                if any(addr&0xfffc==0x4000+4*lane for _,addr,_ in trace):
                    raise ValueError(("Missing SFX lane",cmd,lane))
                continue
            tick=0;output_writes=[]
            for _ in range(512):
                delay,fmt=read(bank,ptr,2)
                if delay==0:break
                fmtptr=pointer("fx_format_lo","fx_format_hi",fmt)
                ptr+=2
                for reg in read(bank,fmtptr,20):
                    if reg==255:break
                    if reg>3:raise ValueError("APU field format")
                    value=read(bank,ptr,1)[0];ptr+=1
                    output_writes.append((tick,0x4000+4*lane+reg,value))
                tick+=delay
            else:raise ValueError(("Nonterminating preview",cmd))
            want=[event for event in trace if event[1]&0xfffc==0x4000+4*lane and (cmd!=15 or event[0]<tick)]
            if output_writes!=want:raise ValueError(("Final APU stream mismatch",cmd,lane))
            n+=len(want)
        sound_counts[f"{cmd:02X}"]=n
    # All four sprite scripts must survive every bank selected in the field.
    big=table(end_bank+1,"big_pages",4)
    cp=table(3,"core_chr_pages",40)
    variants=[[get_bg([r["chr_page"],*range(r["chr_tail"],r["chr_tail"]+3)]) for r in rooms[:12]],
              [get_bg([r['chr_page'],r['chr_tail'],r['chr_tail']+1,r['hud_page']]) for r in rooms[12:]],
              [get_bg([p,big[0]+1,big[0]+2,rooms[0]['hud_page']]) for p in big]+[get_bg(cp[i:i+4]) for i in range(0,40,4)]]
    variants[0].extend(get_bg([p,p+1,p+2,table(3,"dissolve_hud",1)[0]]) for p in table(3,"dissolve_chr",16))
    first_pal=table(3,"sprite_palettes",16)
    boss_pal=table(bank,"arena_obj_inks",8)
    palettes=[np.frombuffer(p,np.uint8) for p in (first_pal,table(3,"sequel_palette",16),first_pal[:8]+boss_pal)]
    ship=table(3,"ship_axis_page",1)[0]
    sequel=table(3,"sequel_sprite_page",1)[0]
    select=table(end_bank+5,"live_burst_page",5)
    if select[0]!=0xa9 or select[2:]!=bytes.fromhex("8d10d0"):
        raise ValueError("Arena burst OBJ page")
    sprite_sets=[get_bg(pages4(ship)),get_bg(table(3,"sequel_obj_registers",4)),get_bg([ship,ship+1,ship+2,select[1]])]
    variants=[[bg+sprite_sets[i] for bg in group] for i,group in enumerate(variants)]
    art=[tiles_nes(v[0]) for v in variants]
    records=catalogue(donor,"cnrom")
    cycles=[];sprite_count=0
    sheet=Image.new("RGB",(510,288),(12,15,22))
    draw=ImageDraw.Draw(sheet)
    for column in range(6):
        draw.text((125+64*column,7),str(5*column+1)+"-"+str(5*column+5),fill=(159,181,201))
    for kind,(script,title) in enumerate(((0,"Esquadrao"),(1,"Inimigo"),(4,"Chefe"),(2,"Inimigo grande"))):
        ptr=struct.unpack_from("<H",original,16+0xae71-0x8000+2*script)[0]
        pos=16+ptr-0x8000
        seq=original[pos:original.index(0,pos)]
        duration=u8("blast_lengths",kind)
        if duration!=len(seq)*5:raise ValueError(("Explosion cadence",kind))
        cycles.append(list(seq))
        row_y=26+65*kind
        draw.text((10,row_y+17),title,fill=(224,232,240))
        draw.text((10,row_y+34),f"{len(seq)} quadros",fill=(141,158,177))
        for j,record in enumerate(seq):
            for style,pal in enumerate(palettes):
                frame=u8("blast_frames",kind*6+j)+12*style
                src=next(a for a in records if a["category"]=="metasprites" and a["details"]["record"]==record)
                addr=pointer("blast_lo","blast_hi",frame)
                count=read(bank,addr,1)[0]
                oam=np.frombuffer(read(bank,addr+1,count*4),np.uint8).reshape(-1,4).astype(int)
                oam[:,[0,3]]=(oam[:,[0,3]]+128)%256-128
                donorpos=src["source"]["file_offset"]
                if original[donorpos]!=count:raise ValueError(("Sprite count",record))
                tilebank=2 if script in (2,4) else 0
                inkmap={}
                pixels=np.zeros((64,64,3),np.uint8)
                for k in reversed(range(count)):
                    dy,t,attr,dx=map(int,oam[k])
                    sy,st,sa,sx=original[donorpos+1+4*k:donorpos+5+4*k]
                    center=16 if tilebank else 8
                    if (dy,dx)!=(((sy+128)%256)-128-center,((sx+128)%256)-128-center) or attr&0xfc!=sa&0xfc:
                        raise ValueError(("Explosion OAM placement",record,k))
                    start=16+original[4]*16384+tilebank*8192+((st&1)*256+(st&254))*16
                    source=tiles_nes(original[start:start+32]).reshape(16,8)
                    t=(t&254)+(t&1)*256
                    built=art[style][t:t+2].reshape(16,8)
                    if any(v[16*t:16*t+32]!=variants[style][0][16*t:16*t+32] for v in variants[style]):
                        raise ValueError(("Explosion missing in a field CHR bank",record,t))
                    if not np.array_equal(source!=0,built!=0):raise ValueError(("Explosion silhouette",record,k))
                    for ink in set(source.ravel()):
                        color=np.unique(built[source==ink])
                        if len(color)!=1:raise ValueError(("Lost source ink",record))
                        key=(sa&3,int(ink))
                        val=(attr&3,int(color[0]))
                        if inkmap.setdefault(key,val)!=val:raise ValueError(("Unstable source ink",record))
                    if len(set(inkmap.values()))!=len(inkmap):raise ValueError(("Merged explosion colors",record))
                    if style==2:
                        original_colors=np.frombuffer(boss_pal,dtype=np.uint8)[4*(sa&3)+source]
                        if not np.array_equal(RGB[original_colors],RGB[pal[4*(attr&3)+built]]):
                            raise ValueError(("Arena explosion palette",record,k))
                    if attr&64:built=built[:,::-1]
                    if attr&128:built=built[::-1]
                    yy,xx=32+dy,32+dx
                    area=pixels[yy:yy+16,xx:xx+8]
                    area[built!=0]=RGB[pal[4*(attr&3)+built[built!=0]]]
                    sprite_count+=1
                if style==(2 if script==4 else 0):
                    sheet.paste(Image.fromarray(pixels),(108+64*j,row_y))
    sheet.resize((1020,576),Image.Resampling.NEAREST).save(output/"explosoes-gradius.png")
    # Collision-free empty space is part of the proof: a missing border or
    # duplicated HUD row is visible in this byte-by-byte screen coordinate check.
    anchored={}
    transitions=0
    max_writes=0
    for i,slot in enumerate((0,1,2,3,4,5,12)):
        r=rooms[slot]
        end=r["end"] if slot==12 else routes["end_lo"][slot]+256*routes["end_hi"][slot]
        source=tiles_nes(r["chr"])
        arena=tiles_nes(get_bg(cp[:4] if slot==12 else pages4(big[0])))
        decoded=bytearray();ptr=pointer("arena_map_lo","arena_map_hi",i)
        while len(decoded)<=32*26:
            length,val=read(bank,ptr,2);ptr+=2
            if not length:break
            decoded.extend([val]*length)
        if len(decoded)!=832 or any(decoded[:128]):raise ValueError(("Arena map length",slot))
        field_ink=np.frombuffer(read(bank,pointer("arena_ink_lo","arena_ink_hi",i),4),np.uint8)
        count=0
        for x,col in enumerate(r["columns"][end-31:end+1]):
            for y,t in enumerate(col[:22]):
                g=col[25+y//4]>>(((end-31+x)&2)+2*(y&2))&3
                palette=np.frombuffer(r["palette"][g*4:g*4+4],np.uint8)
                src=palette[source[t]]!=15
                dest=field_ink[arena[decoded[(y+4)*32+x]]]!=15
                if not np.array_equal(src,dest):raise ValueError(("Anchored arena pixel",slot,x,y))
                count+=int(src.sum())
        anchored[str(slot)]={"visible_terrain_pixels":count,"field_cells_checked":32*22}
        # Walk in both directions through every accessible tile position, also
        # covering the clipped entry. Only old/new tile and attribute spans
        # are uploaded by the NMI. A full independent repaint is the oracle.
        style="core" if slot==12 else "big"
        height=10 if slot==12 else 8
        hull=np.frombuffer(table(bank,"arena_"+style+"_tiles",height*12),np.uint8).reshape(height,12)
        attrs=np.frombuffer(table(bank,"arena_"+style+"_attrs",256),np.uint8).reshape(4,4,4,4)
        base=np.frombuffer(decoded,np.uint8).reshape(26,32)
        plain=np.zeros((8,8),np.uint8);plain[6]=240;plain[7]=255
        current=base.copy();groups=plain.copy()
        left=4 if slot==12 else 19
        right=20 if slot==12 else 31
        route=[(x,y) for y in range(4,30) for x in
               (range(left,right+1) if y%2==0 else range(right,left-1,-1))]
        old_x,old_y=route[0]
        for x,y in route+route[::-1]:
            full=base.copy();new_groups=plain.copy()
            w=min(12,32-x);h=max(0,min(height,26-y))
            if h:
                obj=hull[:h,:w]
                np.copyto(full[y:y+h,x:x+w],obj,where=obj!=0)
                ax,ay=x//4,y//4
                aw=(x+w+3)//4-ax;ah=(y+h+3)//4-ay
                new_groups[ay:ay+ah,ax:ax+aw]=attrs[y%4,x%4,:ah,:aw]
                new_groups[6]=(new_groups[6]&15)|240
            x0,x1=min(x,old_x),min(32,max(x,old_x)+12)
            y0,y1=min(y,old_y),min(26,max(y,old_y)+height)
            ax0,ax1=x0//4,(x1+3)//4;ay0,ay1=y0//4,(y1+3)//4
            current[y0:y1,x0:x1]=full[y0:y1,x0:x1]
            groups[ay0:ay1,ax0:ax1]=new_groups[ay0:ay1,ax0:ax1]
            if not np.array_equal(full,current) or not np.array_equal(new_groups,groups):
                raise ValueError(("Boss left a tile or palette on the fixed scenery",slot,x,y))
            writes=max(0,y1-y0)*(2+x1-x0)+max(0,ay1-ay0)*(2+ax1-ax0)
            max_writes=max(writes,max_writes)
            transitions+=1;old_x,old_y=x,y
        # Erasing the last hull restores the terminal map and HUD attributes.
        current[y:y+height,x:x+12]=base[y:y+height,x:x+12]
        groups[y//4:(min(26,y+height)+3)//4,x//4:(min(32,x+12)+3)//4]=plain[y//4:(min(26,y+height)+3)//4,x//4:(min(32,x+12)+3)//4]
        if not np.array_equal(current,base) or not np.array_equal(groups,plain):
            raise ValueError(("Arena after boss destruction",slot))
    if max_writes>189 or bytes.fromhex("200072") not in table(4,"game_nmi",labels["game_rti"]-labels["game_nmi"]):
        raise ValueError("Native arena upload budget")

    return {"final_rom_sha256":sha256(rom).hexdigest(),"motion_dispatch":motion_bank,"apu_writes_by_command":sound_counts,
            "apu_writes_checked":sum(sound_counts.values()),"explosion_sequences":cycles,
            "explosion_oam_pieces_checked":sprite_count,"flight_chr_configurations_checked":sum(map(len,variants)),
            "fixed_arena_terrain":anchored,"arena_placements_checked":transitions,
            "max_ppu_writes_on_checked_moves":max_writes,"hardware_run":False}
