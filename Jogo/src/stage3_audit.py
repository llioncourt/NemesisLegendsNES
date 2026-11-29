"""Read the two native fields from the finished N8 cartridge, without running it."""
import struct

import numpy as np
from PIL import Image

from assets import RGB, cartridge, tiles_nes
from flight_combat import opaque
from moai_waves import script_data, source_art


def verify_encounters(rom, labels, end_bank, report, output):
    actors, combat, fx, third = (end_bank+i for i in (1,3,4,5))
    fixed = 2*rom[4]-1
    chr_start = 16+16384*rom[4]
    def read(bank, addr, n=1):
        if isinstance(addr,str):
            addr=labels[addr]
        off=16+8192*bank+(addr&8191)
        return rom[off:off+n]
    def directory(bank, name, i):
        return read(bank,labels[name+"_lo"]+i)[0]+256*read(bank,labels[name+"_hi"]+i)[0]
    def chr_bank(page):
        offset=chr_start+1024*page
        return rom[offset:offset+4096]
    def instruction(op, target):
        return bytes([op])+struct.pack("<H",labels.get(target,target))
    def check_calls(bank, begin, end, *calls):
        block=read(bank,begin,labels[end]-labels[begin])
        for op, label in calls:
            if instruction(op,label) not in block:
                raise ValueError(("Missing encounter instruction",begin,label))
    def field_column(room, x):
        seq=directory(3,"room_sequence",room)
        seqbank=read(3,labels["room_sequence_bank"]+room)[0]
        from packed_fields import cartridge_column
        return cartridge_column(read,seqbank,seq,x)
    def room_width(room):
        return directory(3,"room_width",room)

    # Before the flip, $2400 is displayed with one tile of $2000 at the
    # extreme right. Decode the actual LDA / STA instructions from each list.
    def decode_commands(bank,addr):
        value=dest=0
        high=True
        stride=1
        writes={}
        while True:
            op=read(bank,addr)[0]
            if op==0x60:
                if not high or stride!=1: raise ValueError("Incomplete PPU address or increment")
                return writes
            if op==0xa9:
                value=read(bank,addr+1)[0]
                addr+=2
            elif op==0x8d:
                reg=int.from_bytes(read(bank,addr+1,2),"little")
                if reg==0x2000 and value in (0xa0,0xa4):
                    stride=32 if value&4 else 1
                elif reg==0x2006:
                    dest=value<<8 if high else (dest&0xff00)|value
                    high=not high
                elif reg==0x2007 and 0x2000<=dest<0x2400 and high:
                    if dest in writes: raise ValueError("Duplicate nametable write")
                    writes[dest]=value
                    dest+=stride
                else:
                    raise ValueError(("Unsafe boss-entry PPU write",reg,dest))
                addr+=3
            else:
                raise ValueError(("Invalid boss-entry list opcode",op))
    # The real ring selects NT1 on approach. Keep the surviving edge of NT0
    # and its attribute column for the same VBlank that changes the camera.
    arena_rooms=(0,1,2,3,4,12)
    for variant,room in enumerate(arena_rooms):
        bank=third+2+variant
        if read(third,labels["live_stage_slot"]+room)[0]!=variant:
            raise ValueError(("Wrong live arena bank",room))
        end=directory(3,"end",room)
        cam=end-31
        bias=read(3,labels["field_biases"]+room)[0]
        phys=(cam+bias)&63
        if phys not in (32,33) or bias%4 or directory(third,"live_prep",variant)!=end-1:
            raise ValueError(("Unsafe hidden nametable alignment",room,phys))
        edge_col=0 if phys==33 else 31
        ptr=directory(third,"live_dir_ptr_lo",variant)
        if ptr!=labels[f"live_{room}_ptr_lo"]: raise ValueError("Wrong PRG display list directory")
        writes={}
        for i in range(5):
            label=f"live_{room}_"+("edge" if i==4 else f"batch_{i}")
            target=directory(third,f"live_{room}_ptr",i)
            size=directory(third,f"live_{room}_size",i)
            nxt=labels[f"live_{room}_end"] if i==4 else directory(third,f"live_{room}_ptr",i+1)
            if target!=labels[label] or size!=nxt-target or not 0<size<=1024:
                raise ValueError(("RAM transfer bounds",room,i,size))
            segment=decode_commands(bank,target)
            for addr,v in segment.items():
                col=(addr-0x2000)%32 if addr<0x23c0 else (addr-0x23c0)%8
                side=edge_col if addr<0x23c0 else edge_col//4
                if (col==side)!=(i==4) or addr in writes:
                    raise ValueError(("Live arena overwrites the visible edge",room,i,hex(addr)))
                writes[addr]=v
        ptr=directory(fx,"arena_map",room if room<12 else 6)
        scene=bytearray()
        while True:
            n,v=read(fx,ptr,2)
            ptr+=2
            if not n: break
            scene.extend(bytes([v])*n)
        expected={0x2000+p:scene[p] for p in range(128,832)}
        expected.update({0x23c0+8*y+x:(240 if y==6 else 0) for y in range(1,7) for x in range(8)})
        if writes!=expected: raise ValueError(("Live arena lost a tile or attribute",room))
        if not room: first_cam,first_scene=cam,scene
    cam,scene=first_cam,first_scene
    field_tiles=tiles_nes(chr_bank(read(3,"room_chr")[0]))
    hull_tiles=tiles_nes(chr_bank(read(actors,"big_pages")[0]))
    old_palette=np.frombuffer(read(end_bank+6,"room_palettes",16),np.uint8)
    ink=np.frombuffer(read(fx,directory(fx,"arena_ink",0),4),np.uint8)
    for x in range(32):
        col=field_column(0,cam+x)
        for y in range(22):
            g=(col[25+y//4]>>(((cam+x)&2)+2*(y&2)))&3
            old=old_palette[4*g+field_tiles[col[y]]]
            new=ink[hull_tiles[scene[(y+4)*32+x]]]
            if not np.array_equal(RGB[old],RGB[new]):
                raise ValueError(("First arena changed visible color or pixel",x,y))
    check_calls(actors,"big_start","big_camera",(0x4c,"live_enter"))
    check_calls(fixed,"live_enter","live_music",(0x20,"arena_memory"),(0x20,"draw_all"),(0x4c,"live_show"))
    check_calls(actors,"big_step","big_volley",(0x4c,"big_explode"),(0x0d,0x7091),(0x0d,0x7093))
    check_calls(actors,"big_hit","big_explode",(0x20,"big_explode"))
    check_calls(fx,"field_visual_tick","field_draw_blasts",(0x4c,"blast_core"),(0x20,"arena_moved"))
    check_calls(4,"game_nmi","game_rti",(0x20,"big_presented"),(0x20,"live_vblank"))
    check_calls(4,"transition","draw_all",(0x4c,"flow_begin"))
    check_calls(3,"live_publish","actor_pose",(0x20,0x7200),(0xee,0x7111))
    check_calls(third,"live_maybe_prepare","live_read_chunk",
                (0xdd,"live_prep_hi"),(0xdd,"live_prep_lo"),(0x20,"live_read_chunk"))
    check_calls(4,"live_copy","actor_pose",(0xad,0x7114),(0x8d,0x9000))
    initial=read(actors,"big_entry",13)
    if initial[5]!=248 or initial[3]+32!=96:
        raise ValueError("First-hull VBlank budget changed")
    check_calls(third,"live_first_hull","s3_group_types",(0x20,0x7200),(0x8d,0x4014))
    check_calls(fx,"field_visual_tick","field_draw_blasts",(0xcd,0x7093))
    check_calls(fixed,"big_presented","live_enter",(0xad,0x7092),(0x8d,0x7093))
    # Shoot horizontally from the left at every native damage state. Find
    # a clear 2-pixel beam path to each barrier and the exposed core.
    openings=[]
    for damage in range(4):
        rows=read(actors,directory(actors,"big_hull_form",damage),64)
        start_x=read(actors,labels["big_target"]+damage)[0]
        end_x=read(actors,labels["big_target_end"]+damage)[0]
        exposed=[]
        for y in range(25,39):
            bits=read(actors,directory(actors,"big_hull_ink",rows[y]),12)
            first=next((x for x in range(96) if bits[x//8]&(1<<(x&7))),96)
            if start_x<=first<end_x:
                exposed.append(y)
        if not any(y+1 in exposed for y in exposed):
            raise ValueError(("Unreachable Big Core barrier or core",damage))
        openings.append(exposed)
    main=read(fx,"blast_lengths",4)[2]
    secs=list(read(fx,"big_burst_time",5))
    if main!=30 or not all(75>=c>main+2 for c in secs) or sorted(set(secs),reverse=True)!=secs:
        raise ValueError("Native core blast and preceding bursts overlap the next room")

    stage=report["first_nemesis_stage_3"]
    _,msx=cartridge("MSX","gradius")
    schedule,tables=script_data(msx)
    for key,values in tables.items():
        if bytes(values)!=read(third,key,len(values)): raise ValueError(("MSX field operands",key))
    check_calls(4,"step_world","move_ship",(0x20,"third_field_tick"),(0xad,0x7d40))
    check_calls(fixed,"third_field_tick","third_field_hit",(0x20,"moai_step"),(0x4c,"s3_tick"))
    check_calls(third,"s3_tick","s3_member",(0x20,"third_squad"),(0xb9,"s3_sector_mask"),(0xb9,"s3_flock_y"))
    check_calls(third,"s3_rush","s3_spawn_body",(0x20,"s3_spawn_body"),(0x20,"s3_body_step"))
    check_calls(third,"s3_gun","s3_draw_shape",(0x4c,"s3_volley"),(0x20,"third_alloc"),(0xb9,labels["s3_volley_vy"]-1))
    art=source_art()
    pattern=chr_bank(read(3,labels["room_chr"]+2)[0])
    for i,(key,image) in enumerate(art):
        ptr=directory(third,"s3_shapes",i)
        count=read(third,ptr)[0]
        pieces=list(struct.iter_unpack("bBBb",read(third,ptr+1,count*4)))
        drawn=opaque(pieces,pattern)
        shift=8 if i<10 else 0
        reference={(int(x)-shift,int(y)-shift) for y,x in zip(*np.nonzero(np.array(image)[:,:,3]))}
        if drawn!=reference: raise ValueError(("Stage 3 source silhouette",key))
        if i<10:
            mask=read(combat,directory(combat,"ink",36+i),32)
            hits={(x-8,y-8) for y in range(16) for x in range(16) if mask[(x//8)*16+y]&(1<<(x&7))}
        else:
            mask=read(third,"s3_fleet_mask_"+str(i-10),128)
            hits={(x,y) for y in range(32) for x in range(32) if mask[y*4+x//8]&(1<<(x&7))}
        if drawn!=hits: raise ValueError(("Stage 3 graphics/collision disagreement",key))

    width=room_width(2)
    if width!=schedule["S3_BOSS_COLUMN"]+1 or width!=stage["map_columns"]:
        raise ValueError("Stage three map width does not match the MSX boss trigger")
    stones=report["moais"]
    for i,entry in enumerate(stones):
        x=directory(actors,"mo_left",i)
        y=read(actors,labels["mo_top"]+i)[0]
        kind=read(actors,labels["mo_kind"]+i)[0]
        if [x,y]!=entry["world_tile_origin"] or kind+3!=entry["type"] or not all("nes-gradius2-" in entry[k] for k in ("closed","opened","destroyed")):
            raise ValueError(("Famicom stone head on its MSX island",i))
    atlas=np.zeros((176,width*8,3),np.uint8)
    tiles=tiles_nes(pattern)
    colors=np.frombuffer(read(end_bank+6,labels["room_palettes"]+32,16),np.uint8)
    for x in range(width):
        col=field_column(2,x)
        for y in range(22):
            group=(col[25+y//4]>>((x&2)+2*(y&2)))&3
            atlas[y*8:(y+1)*8,x*8:(x+1)*8]=RGB[colors[4*group+tiles[col[y]]]]
    Image.fromarray(atlas).save(output/"nemesis-fase-3.png")
    return {"source":"final N8 iNES PRG and CHR", "stage1_terminal_pixels_rgb_checked":256*176,
            "live_arena_rooms_checked":list(arena_rooms),"stage1_hidden_vblank_batches":4,"stage1_entry_fade":False,"stage1_setup_during_gameplay":True,"first_boss_damage_rows":openings,
            "boss_outlying_blasts":len(secs),"boss_center_frames":main//5,"last_frame_requires_oam_dma":True,"all_core_poses_clocked_by_displayed_oam":True,"field_presented_after_blast_before_scroll":True,
            "stage3_world_columns":width,"stage3_moais":len(stones),"stage3_flight_silhouettes_checked":len(art),
            "stage3_squad_columns":list(range(32,schedule["S3_LIMIT"],schedule["S3_GRID_MASK"]+1)),
            "stage3_rush_at":schedule["S3_RUSH_START"],"stage3_big_core_at":schedule["S3_BOSS_COLUMN"],
            "hardware_test":False}
