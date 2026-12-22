"""Independently read the flight clock, OAM and nametable records of the finished ROM."""
from hashlib import sha256
import json
import struct

import numpy as np
from PIL import Image, ImageDraw
from assets import BASE, RGB, cartridge, compose, tiles_nes
from enemy_art import book

def verify_revision(rom,labels,end_bank,report,output):
    chr_start=16+rom[4]*16384
    def read(bank,cpu,n):
        off=16+8192*bank+(cpu&8191)
        return rom[off:off+n]
    def table(bank,name,n):
        return read(bank,labels[name],n)
    def actors(name,n):return table(end_bank+1,name,n)
    def fixed(name,n):return table(3,name,n)
    def chr_page(first,n):return rom[chr_start+first*1024:chr_start+first*1024+n]
    def original(asset):
        entry=entries[asset]
        raw=(BASE/entry["file"]).read_bytes()
        if sha256(raw).hexdigest()!=entry["sha256"]:raise ValueError(asset)
        return Image.open(BASE/entry["file"]).convert("RGBA")
    def op(code,name):return bytes([code])+struct.pack("<H",labels[name])
    frame=table(4,"frame_loop",labels["pace_quarters"]-labels["frame_loop"])
    nmi=table(4,"game_nmi",labels["game_rti"]-labels["game_nmi"])
    if not frame.startswith(bytes.fromhex("a510d0fcad8407cd8507f0")) or bytes.fromhex("8e8507") not in frame:
        raise ValueError("Single refresh consumer")
    if not nmi.startswith(bytes.fromhex("488a4898482c02203003")+op(0x4c,"game_rti")+bytes.fromhex("ee8407")):
        raise ValueError("Physical VBlank qualifier")
    if bytes.fromhex("a9a48d0020")!=table(4,"upload_live_column",5):raise ValueError("Live PPUCTRL")
    if frame.count(op(0x20,"music_step"))!=1 or frame.count(op(0x20,"step_world"))!=1:
        raise ValueError("Music/world clock dispatch")
    if frame.index(op(0x20,"music_step"))>frame.index(op(0x7d,"pace_quarters")):raise ValueError("Clock order")
    from vblank_cycles import flight_nmi_cycles
    nmi_bound=flight_nmi_cycles(rom,labels,end_bank+5)
    if nmi_bound>2273:raise ValueError(("NTSC field VBlank bound",nmi_bound))
    arm=table(4,"arm_hud",18)
    if arm[:15]!=bytes.fromhex("a9008d00f0a91b8d10e0a9028d00f0"):
        raise ValueError("HUD timer depends on foreground state")
    from hud_audit import verify_opening
    opening_display=verify_opening(rom,labels,end_bank,output)
    _,nem=cartridge("MSX","gradius")
    schedule=actors("carrier_schedule",16)
    if schedule!=nem[3*8192+0x5c7:3*8192+0x5d7]:
        raise ValueError("Carrier schedule")
    drops=table(end_bank+3,"award_enemy",48)
    if bytes.fromhex('b9046e38e90199046e') not in drops or bytes.fromhex('b9086e2907') not in drops:
        raise ValueError("Per-squad kill count and eighth-squad blue reward")
    fade=table(end_bank,"campaign_step",160)
    if bytes.fromhex("a9608df66e") not in fade or bytes.fromhex("adf76ec906") not in fade:
        raise ValueError("Original MSX music handoff clock")
    from kgc_music import song
    from kgc_native import native_event
    # Follow each compiled stage cue and ending through the game's real SCC+ dispatch table.
    native_index = {track["request"]: i for i, track in
                    enumerate(report["nemesis_sccplus"], len(report["nemesis2_music"]))}
    def verify_route(track, request):
        target = read(end_bank, labels["campaign_fm"] + track, 1)[0]
        if target != (255 if request == 255 else native_index[request]):
            raise ValueError(("Campaign SCC+ selection", request, target))
        return target
    chapter_rooms = len(report["stage_slots"]) - len(report["sequel_maps"])
    for room in range(chapter_rooms):
        slot = report["stage_slots"][room]["slot"]
        ptr = struct.unpack_from("<H", nem, 0x3056 + 2 * slot)[0] - 0x4000
        cue = fixed("cue_offset", chapter_rooms)[room]
        while True:
            column, request = struct.unpack_from("<HB", nem, ptr)
            pos = read(3, labels["cue_lo"] + cue, 1)[0] | (read(3, labels["cue_hi"] + cue, 1)[0] << 8)
            if column != pos:
                raise ValueError(("Campaign music cue position", slot, column, pos))
            target = verify_route(read(3, labels["cue_track"] + cue, 1)[0], 255 if request == 255 else request & 127)
            if room == 0 and cue == fixed("cue_offset", 1)[0]:
                if (request & 127) != 0x2c:
                    raise ValueError("First stage SCC+ opening request")
                opening_track = target + 1
            if column == 65535:
                break
            ptr += 3
            cue += 1
    for track, request in zip(fixed("ending_track", 5), (0x41, 0x38, 0x3b, 0x44, 0x29)):
        verify_route(track, request)
    checked_voices=0
    for i,scc in enumerate(report["nemesis_sccplus"],len(report["nemesis2_music"])):
        source=song(scc["request"])
        for lane in scc["lanes"]:
            ch=lane["lane"]
            from chapter_music import score_directory
            bank,address=score_directory(read,labels,end_bank,i)[ch]
            stream=read(bank,address,lane["length"])
            if sha256(stream).hexdigest()!=lane["native_sha256"]:
                raise ValueError(("Native SCC+ data",i,ch))
            from score_phrases import read_lane
            events,repeat=read_lane(read,bank,address,4,lane["length"])
            origin=source[ch]
            t=pos=0
            starts={}
            for at,n,tone in origin.events:
                if at!=t:raise ValueError("Score gap")
                starts[t]=pos
                while n:
                    duration,pitch,patch,noise=events[pos]
                    if not 0<duration<=n or bytes((pitch,patch,noise))!=native_event(tone,ch,scc["request"]):
                        raise ValueError(("SCC+ event readback",i,ch,t))
                    pos+=1
                    n-=duration
                    t+=duration
            if t!=origin.ticks or pos!=len(events) or repeat!=starts.get(origin.loop):
                raise ValueError(("SCC+ loop",i,ch))
            checked_voices+=1
    if frame.count(op(0x20,"save_motion"))!=1:raise ValueError("Motion snapshot dispatch")
    offsets=actors("motion_offset",128)
    examples=[]
    for delta in (-6,4):
        pixel=offsets[64+delta+12]
        half=pixel if pixel<128 else pixel-256
        if half*2!=delta:raise ValueError("Half-frame OAM offset")
        examples.append([0,half,delta])
    rates=list(table(4,"pace_quarters",3))
    if rates!=[2,3,4]:raise ValueError("World divider")
    runs=[]
    for rate in rates:
        phase=0;world=0
        for video in range(3600):
            phase+=rate
            if phase>=4:phase-=4;world+=1
        if world!=900*rate or phase:raise ValueError("Pace accumulation")
        runs.append(world)
    controls=table(end_bank+2,"forge_root_action",labels["forge_new_page"]-labels["forge_root_action"])
    for dest in ("forge_resume","menu_chapter_load","forge_settings_write"):
        if op(0x4c if dest!="forge_settings_write" else 0x20,dest) not in controls:raise ValueError(("Forge navigation",dest))
    if bytes.fromhex("4c00e0") not in controls:raise ValueError("Forge title dispatch")
    settings=table(end_bank,"forge_save_settings",labels["forge_quiet"]-labels["forge_save_settings"])
    if bytes.fromhex("8d106049ff8d1160") not in settings:raise ValueError("Settings and complement")
    if not settings.startswith(bytes.fromhex("ad86070a0d8a070a0d8907")):
        raise ValueError("Packed pace, music and fire bits")
    load_settings=table(end_bank,"forge_load_settings",labels["forge_save_settings"]-labels["forge_load_settings"])
    if bytes.fromhex("aa29018d89078a4a29018d8a078a4a4a8d8607") not in load_settings:
        raise ValueError("Restore pace, music and fire independently")
    for family,role in (("esquadrao_giratorio",range(3)),("andarilho",range(3,9)),("saltador",range(9,13))):
        if not all(report["encounter_poses"][i].startswith(book().row["id"]+"/inimigos/") for i in role):
            raise ValueError(("Gradius II source priority",family))
    if not all(e.startswith(book().row["id"]+"/") for e in report["second_stage"]["nes_turret_and_projectile_poses"]):
        raise ValueError("Gradius II turret priority")
    if actors("big_stop",1)!=b"\x98" or actors("big_duration",2)!=bytes.fromhex("d002") or actors("big_cadence",1)!=b"\x05" or actors("big_steps",1)!=b"\x0b":
        raise ValueError("MSX Big Core movement operands")

    entries={a["id"]:a for a in json.loads((book().root/"lista.json").read_bytes())["assets"]}
    sprite_page=fixed("ship_axis_page",2)[0]
    patterns=tiles_nes(bytes(4096)+chr_page(sprite_page,4096))
    colors=np.frombuffer(fixed("sprite_palettes",16),np.uint8)
    rows=[]
    if len(report["encounter_poses"])<=24:raise ValueError("Actor directory")
    def oam(i,origin=None):
        ptr=fixed("shape_lo",i+1)[i]+256*fixed("shape_hi",i+1)[i]
        size=read(3,ptr,1)[0]
        parts=np.frombuffer(read(3,ptr+1,4*size),np.uint8).astype(int).reshape(-1,4)
        parts[:,[0,3]]=(parts[:,[0,3]]+128)%256-128
        if origin is not None and tuple(origin)!=(int(parts[:,3].min()),int(parts[:,0].min())):
            raise ValueError(("Option anchor",i,origin,parts.tolist()))
        return compose(parts.tolist(),patterns,colors,RGB).convert("RGBA")
    for label,chosen in (("Esquadrão",[0,1,2]),("Andarilho",[3,4,5,6,7,8]),("Saltador",[9,10,11,12]),
                         ("Aro do moai",[21,22]),("Tiro hostil",[24])):
        pair=[]
        for n in chosen:
            key=report["encounter_poses"][n]
            a,b=original(key),oam(report["ship_pose_count"]+n)
            if a.size!=b.size or a.tobytes()!=b.tobytes():raise ValueError(("Final OAM",key))
            pair.append((a,b))
        rows.append((label,pair))
    from option_art import option_frame,option_source
    cycle,attrs=option_source()
    option_table=table(4,"option_pose",8)
    option_checks=0
    for player in range(2):
        pair=[]
        for step,record in enumerate(cycle):
            index=option_table[player*4+step]
            key,ref=option_frame(player,record)
            if report["encounter_poses"][index-report["ship_pose_count"]]!=key["id"]:raise ValueError("Option directory")
            for stage in range(1,8):
                ref_stage=option_frame(player,record,stage)[1]
                if ref_stage.tobytes()!=ref.tobytes():raise ValueError(("Option source stage",stage,player,step))
            for pal,page in ((fixed("sprite_palettes",16),sprite_page),(fixed("sequel_palette",16),fixed("sequel_sprite_page",1)[0])):
                from latis_fields import sequel_objects
                sheet=chr_page(page,4096) if page==sprite_page else sequel_objects(rom,labels)
                patterns=tiles_nes(bytes(4096)+sheet)
                colors=np.frombuffer(pal,np.uint8)
                render=oam(index,key["details"]["origin"])
                if render.size!=ref.size or render.tobytes()!=ref.tobytes():raise ValueError(("Option CHR/OAM",player,step,page))
                option_checks+=1
            pair.append((ref,render))
        rows.append((f"Option J{player+1}",pair))
    patterns=tiles_nes(bytes(4096)+chr_page(sprite_page,4096))
    colors=np.frombuffer(fixed("sprite_palettes",16),np.uint8)
    bgmeta=report["first_big_core"]
    ref=original(bgmeta["source"]);bigpal=np.frombuffer(actors("big_palette",16),np.uint8)
    nt=np.frombuffer(actors("big_tiles",96),np.uint8).reshape(8,12);at=actors("big_attrs",64)
    rendered=[]
    for pg in actors("big_pages",4):
        patterns=tiles_nes(chr_page(pg,1024)+chr_page(actors("big_pages",1)[0]+1,3072));rgba=np.zeros((64,96,4),np.uint8)
        for y,x in np.ndindex(8,12):
            col,row=19+x,9+y
            group=at[8*(row//4)+col//4]>>(2*((col//2)%2)+4*((row//2)%2))&3
            t=patterns[nt[y,x]]
            patch=rgba[y*8:y*8+8,x*8:x*8+8]
            patch[:,:,:3]=RGB[bigpal[4*group+t]]
            patch[:,:,3]=255*(t!=0)
        rendered.append(Image.fromarray(rgba))
    def visible_equal(a,b):
        aa=np.asarray(a);bb=np.asarray(b);opaque=aa[:,:,3]!=0
        return np.array_equal(aa[:,:,3],bb[:,:,3]) and np.array_equal(aa[:,:,:3][opaque],bb[:,:,:3][opaque])
    if not visible_equal(ref,rendered[0]):raise ValueError("Intact Big Core pixels")
    for frame_id,(a,b) in enumerate(zip(rendered,rendered[1:])):
        diff=np.any(np.asarray(a)!=np.asarray(b),axis=2)
        box=np.argwhere(diff)
        if not len(box) or box[:,0].min()<25 or box[:,0].max()>38 or box[:,1].min()<4+8*frame_id or box[:,1].max()>=12+8*frame_id:
            raise ValueError("Big Core damage region")
    rows.append(("Big Core",[(ref,rendered[0])]))

    # Read the two-level cartridge map, independently of the compiler's tiles.
    i=2
    seq=fixed("room_sequence_lo",3)[i]+256*fixed("room_sequence_hi",3)[i]
    bank=fixed("room_sequence_bank",3)[i]
    pal=np.frombuffer(table(end_bank+6,"room_palettes",48)[32:],np.uint8)
    patterns=tiles_nes(chr_page(fixed("room_chr",3)[2],4096))
    pairs=set();checked=0
    rx=lambda name,n:actors(name,n)
    count=len(report["moais"])
    hi=rx("mo_addr_hi",4*count);lo=rx("mo_addr_lo",4*count)
    shut=rx("mo_shut",4*count);opened=rx("mo_open",4*count)
    statue_rows={}
    changes_x=rx("mo_edit_x",76);changes_y=rx("mo_edit_y",76);changes_tile=rx("mo_edit_tile",76)
    starts=rx("mo_death_start",4);ends=rx("mo_death_end",4)
    if (list(starts),list(ends))!=([0,23,46,61],[23,46,61,76]):raise ValueError("Four native wreck shapes")
    if [rx(n,1)[0] for n in ("mo_hp_native","mo_normal_damage","mo_laser_damage")]!=[15,5,3]:
        raise ValueError("Nemesis moai HP and damage")
    coverage=rx("mo_changed",24);solids=rx("mo_solid",24)
    for k,inst in enumerate(report["moais"]):
        variant=inst["type"];closed_id=inst["closed"];open_id=inst["opened"]
        source=entries[open_id]
        writes=source["source"]["contexts"][0]["writes_xy_tile_file"]
        cells={}
        for t,(dx,dy,_,_) in enumerate(writes):
            n=4*k+t;addr=lo[n]+256*hi[n]-0x2000
            xx=(addr&31)+32*((addr//1024)&1); yy=(addr%1024)//32-4
            world=inst["msx_column"]+((xx-fixed('field_biases',3)[2]-inst["msx_column"])%64)
            if t==0:left=world-dx;top=yy-dy
            if (world,yy)!=(left+dx,top+dy):raise ValueError("Mouth mirrored nametable address")
            cells[dx,dy]=(shut[n],opened[n])
        if not 0<=left-inst["msx_column"]<=4:raise ValueError("Moai island placement")
        kind=variant-3
        edit_cells={(changes_x[n],changes_y[n]):changes_tile[n] for n in range(starts[kind],ends[kind])}
        if [left,top]!=inst["world_tile_origin"]:raise ValueError("Wreck and mouth anchor")
        gate=rx("mo_lanes",432)[inst["msx_column"]+3]
        lanes=rx("mo_lane_ids",152);stop=lanes.index(0,gate)
        if k+1 not in lanes[gate:stop]:raise ValueError("Shot to statue dispatch")
        for (xx,yy),tile in edit_cells.items():
            if not coverage[kind*6+yy]&(1<<xx) or bool(solids[kind*6+yy]&(1<<xx))!=bool(patterns[tile].any()):
                raise ValueError("Wreck collision tiles")
        previews=[]
        for form,ident in enumerate((closed_id,open_id,inst["destroyed"])):
            reference=original(ident);native=np.asarray(reference)
            hh,ww=native.shape[:2];rgb=np.zeros((hh,ww,3),np.uint8)
            valid=np.zeros((hh,ww),bool)
            for xx in range(ww//8):
                from packed_fields import cartridge_column
                c=cartridge_column(read,bank,seq,left+xx)
                for yy in range(hh//8):
                    y=top+yy
                    if not 0<=y<22:continue
                    tile=c[y]
                    if (xx,yy) in cells:
                        closed,opentile=cells[xx,yy]
                        if tile!=closed:raise ValueError(("Moai closed tile",k,xx,yy))
                        tile=opentile if form==1 else closed
                    if form==2:tile=edit_cells.get((xx,yy),tile)
                    x=left+xx;group=c[25+y//4]>>(2*((x//2)%2)+4*((y//2)%2))&3
                    rgb[8*yy:8*yy+8,8*xx:8*xx+8]=RGB[pal[4*group+patterns[tile]]]
                    valid[8*yy:8*yy+8,8*xx:8*xx+8]=True
            ink=(native[:,:,:3]!=RGB[15]).any(axis=2)&(native[:,:,3]!=0)&valid
            if not np.array_equal(rgb[ink],native[:,:,:3][ink]):
                raise ValueError(("Moai source ink",k,ident))
            obj=native.copy();obj[:,:,:3]=rgb;obj[:,:,3]=255*ink
            src=native.copy();src[:,:,3]=255*ink
            previews.append((Image.fromarray(src),Image.fromarray(obj)))
            checked+=1
        if variant not in pairs:
            pairs.add(variant);statue_rows[variant]=(f"Moai {variant-2}",previews)
    rows.extend(statue_rows[k] for k in sorted(statue_rows))
    if pairs!={3,4,5,6}:raise ValueError("Four statue families")
    # Every row compares original source art with decoded final hardware data.
    line_heights=[max(48,max(a.height for a,b in pair)*2+12) for name,pair in rows]
    sheet=Image.new("RGB",(872,49+sum(line_heights)),(19,24,38));draw=ImageDraw.Draw(sheet)
    draw.text((12,16),"INIMIGOS",fill="white")
    draw.text((145,16),"GRADIUS II   /   FAMICOM",fill=(169,210,245))
    draw.text((510,16),"NEMESIS LEGENDS   /   VRC7",fill=(169,210,245))
    y=42
    for (name,pair),h in zip(rows,line_heights):
        draw.line((10,y,862,y),fill=(52,64,84));draw.text((12,y+h//2-6),name,fill="white")
        for col,x in enumerate((144,510)):
            for duo in pair:
                im=duo[col];im=im.resize((im.width*2,im.height*2),Image.Resampling.NEAREST)
                sheet.paste(im,(x,y+(h-im.height)//2),im);x+=im.width+4
        y+=h
    sheet.save(output/"inimigos-gradius-ii.png")
    return {"clock_reference":"NTSC nominal de 60 Hz, cadências calculadas a partir do divisor compilado",
            "sccplus_opening_sound_mode":{"bank":"BGM 2","track":opening_track},"sccplus_streams_read_back":checked_voices,"sccplus_tracks_read_back":len(report["nemesis_sccplus"]),"carrier_schedule":list(schedule),"first_chapter_fade_ticks":576,"hud_irq_latch":27,"opening_display":opening_display,
            "world_steps_per_3600_refreshes":runs,"half_frame_motion_examples_px":examples,
            "field_nmi_conservative_max_cpu_cycles":nmi_bound,"nominal_ntsc_vblank_cpu_cycles":2273,"audio_steps_per_3600_active_refreshes":3600,
            "pace_default":30,"forge_options":table(end_bank+2,"menu_count",2)[1],"exact_common_actor_poses":16,"option_source_cycle":list(cycle),"option_owner_attributes":list(attrs),"option_final_bank_frame_checks":option_checks,
            "big_core_native_px":[96,64],"big_core_damage_drawings":4,
            "moai_positions":count,"moai_verified_closed_open":2*count,"moai_verified_closed_open_destroyed":checked,
            "method":"Leitura estática da PRG e da CHR compiladas"}
