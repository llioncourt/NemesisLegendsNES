"""Read the fifth playable field back from the finished N8 image, without executing it."""
import struct
from functools import lru_cache

import numpy as np
from PIL import Image

from assets import RGB, SHIP_STATES, encode_background, tiles_nes
from enemy_art import formation
from flight_combat import opaque
from stage5 import background_frames, fifth_art, native, scripts


def verify_fifth(rom,labels,end_bank,report):
    bank_size=8192
    chroff=16+rom[4]*16384
    flight=4
    combat=end_bank+3
    third=end_bank+5
    fifth=end_bank+13
    scenery=fifth+1
    obj0=24
    def read(bank,name,n,offset=0):
        address=(labels[name] if isinstance(name,str) else name)+offset
        pos=16+bank*bank_size+(address&8191)
        if (address&8191)+n>bank_size:raise ValueError(('Bank crossing',name))
        return rom[pos:pos+n]
    def byte(bank,key,index=0):
        return read(bank,key,1,index)[0]
    def pair(bank,key,index):
        return byte(bank,key+'_lo',index)+256*byte(bank,key+'_hi',index)
    def pose(bank,name,i):
        ptr=pair(bank,name,i)
        return list(struct.iter_unpack('bBBb',read(bank,ptr+1,4*byte(bank,ptr))))
    def entry(op,key):
        return bytes([op])+struct.pack('<H',labels[key])
    def contains(bank,start,end,*patterns):
        code=read(bank,start,labels[end]-labels[start])
        for pattern in patterns:
            if pattern not in code:raise ValueError(('Missing stage 5 route',start,pattern.hex()))
    def chrset(page):
        return rom[chroff+page*1024:chroff+(page+4)*1024]

    if (rom[6]>>4|rom[7]&0xf0)!=85 or rom[7]&12 or rom[4]!=32 or rom[5]!=32:
        raise ValueError('Original N8 mapper / memory geometry')
    msx,src,g,vr=native()
    constants,tables,entries=scripts()
    for k,data in tables.items():
        if read(fifth,k,len(data))!=bytes(data):raise ValueError(('Wave data in N8 image',k))
    sector_dir=src.operand(0xa390,0x21,True)
    sectors=src.block(src.word(sector_dir+10),16)
    if read(end_bank+5,'sectors',16,64)!=sectors or list(sectors)!=[0,1,3,3]+[0]*12:
        raise ValueError('Wrong MSX producers')
    contains(third,'s4_sector_tick','s4_walkers',entry(0x20,'field_open_groups'),
             bytes([0xb9])+struct.pack('<H',labels['sectors']+64),entry(0x20,'fourth_fliers'))
    contains(flight,'step_world','move_ship',entry(0x20,'fifth_tick'),entry(0x20,'encounter_end'))
    contains(flight,'fifth_tick','fifth_common',bytes([0xa9,fifth,0x8d,0,0x90])+entry(0x4c,'s5_tick'))
    contains(flight,'fifth_scene_step','fifth_restore',bytes([0xa9,scenery,0x8d,0,0x90])+entry(0x20,'sc5_tick'))
    contains(fifth,'s5_tick','s5_disc_spawn',entry(0x20,'fifth_common'),entry(0x20,'fifth_scene_step'),
             entry(0x20,'s5_disc_spawn'),entry(0x4c,'s5_orbit_spawn'),entry(0x4c,'s5_split_spawn'),
             entry(0xb9,'s5_orbit_time_l'),entry(0xb9,'s5_split_time_l'),
             bytes([0xa9,obj0+4,0x8d,0x2b,0x71]),bytes.fromhex('a9 01 85 e4'))
    contains(scenery,'sc5_tick','sc5_install',entry(0x20,'sc5_install'),entry(0x20,'sc5_mount'),
             entry(0x20,'sc5_publish'),entry(0x4c,'sc5_guns_tick'))
    contains(scenery,'sc5_guns_tick','sc5_gun_left',entry(0x20,'sc5_fan'),entry(0x4c,'sc5_target_list'))
    contains(combat,'special_path','shoot_actors',entry(0x4c,'fifth_sweep'))
    contains(flight,'shot_hits_actor','harm',bytes([0xa9,scenery,0x8d,0,0x90])+entry(0x4c,'sc5_hit'))
    contains(flight,'prepare_column','upload_column',entry(0x4c,'sc5_column'))
    contains(flight,'field_wall','bit_masks',entry(0x4c,'sc5_wall'))
    contains(flight,'transition','draw_all',entry(0x4c,'flow_begin'))
    if byte(3,'exit_normal',3)!=4 or byte(3,'exit_normal',4)!=5 or pair(3,'end',4)!=constants['S5_END']:
        raise ValueError('Broken fourth-to-fifth or fifth-to-sixth warp')

    grid,forms=background_frames(entries)
    w=pair(3,'room_width',4)
    if grid.shape!=(22,w) or w!=520:raise ValueError('Source dimensions')
    seq=pair(3,'room_sequence',4);seqbank=byte(3,'room_sequence_bank',4)
    from latis_fields import legacy_objects
    bg=chrset(byte(3,'room_chr',4))
    objects=[legacy_objects(rom,chroff,p,byte(3,'ship_axis_page')) for p in (obj0,obj0+4)]
    tiles=tiles_nes(bg)
    objpal=bytearray(read(3,'sprite_palettes',16))
    objpal[14]=report['first_nemesis_stage_2']['tracker_ink']
    sprite_colors=RGB[np.array(objpal).astype(int)&63].astype(int).reshape(4,4,3)[:,1:]
    ref=grid.copy()
    for (_,y,_,_,x,width,height),frames in zip(entries,forms):
        ref[y//8:y//8+height,x:x+width]=frames[-1 if len(frames)>3 else 1]
    _,attrs,_,expected_pal=encode_background(g.dibuja_mapa(vr,ref.tolist()))
    palette=read(end_bank+6,'room_palettes',16,4*16)
    if palette!=expected_pal:raise ValueError('Fifth map colour registers')
    colors=RGB[np.frombuffer(palette,np.uint8)].astype(int).reshape(4,4,3)
    @lru_cache(maxsize=None)
    def tile_raster(t,band,group):
        im=Image.new('RGB',(8,8))
        g.dibuja_caracter(im.load(),vr,t,0,0,band)
        delta=np.asarray(im).astype(int)[:,:,None,:]-colors[group]
        return ((delta*delta*[3,5,2]).sum(axis=3)).argmin(axis=2)
    def check_tile(tile,msx_code,x,y):
        group=int(attrs[y//2,x//2])
        if not np.array_equal(tiles[tile],tile_raster(int(msx_code),y//8,group)):
            raise ValueError(('CHR pixels',x,y,tile,msx_code))
    for x in range(w):
        from packed_fields import cartridge_column
        record=cartridge_column(read,seqbank,seq,x)
        solid=int.from_bytes(record[22:25],'little')
        for y,original in enumerate(grid[:,x]):
            if bool(solid>>y&1)!=(0<int(original)<0x77):raise ValueError(('Terrain collision',x,y))
            group=record[25+y//4]>>(2*(x//2&1)+4*(y//2&1))&3
            if group!=attrs[y//2,x//2]:raise ValueError(('Attribute',x,y,group))
            check_tile(record[y],original,x,y)

    records=src.operand(0xb4bf,0x21,True)
    progress=0;reachable=[]
    for distance in range(32,constants['S5_END']+1):
        while progress<len(entries) and src.word(records+4*progress)==distance:
            reachable.append(progress)
            progress+=1
    if len(reachable)!=32 or entries[progress][0]!=444 or entries[progress-1][0]!=450:
        raise ValueError('Native sequential cursor and trailing record')
    turret_table=src.word(src.operand(0x90d4,0x21,True)+10)
    pos=turret_table;mounts=[]
    while src.word(pos)!=0xffff:
        col,flags=struct.unpack('<HB',src.block(pos,3))
        idx=len(mounts)
        data=(byte(fifth,'s5_mount_lo',idx)+256*byte(fifth,'s5_mount_hi',idx),
              byte(fifth,'s5_mount_y',idx),byte(fifth,'s5_mount_side',idx),byte(fifth,'s5_mount_drop',idx))
        if data!=(col,40+8*(flags&31),5 if flags&32 else 0,1+(flags>>7) if flags&64 else 0):
            raise ValueError(('Aimed turret MSX spawn',col,flags))
        mounts.append(col);pos+=3
    if len(mounts)!=14:raise ValueError('Wrong native mount producer')
    contains(fifth,'s5_turrets','s5_mount_init',entry(0x20,'s5_mount_init'))
    contains(fifth,'s5_mount_init','s5_mount_step',entry(0x20,'fifth_alloc'))
    contains(fifth,'s5_enemy','s5_hits_map',entry(0x4c,'s5_mount_step'))
    obs=src.operand(0xb8a1,0x21,True)
    listed=[]
    while src.word(obs)!=0xffff:
        word=src.word(obs)
        listed.append((word&1023,(word>>10)&31))
        obs+=2
    if listed!=[(byte(fifth,'s5_ob_lo',i)+256*byte(fifth,'s5_ob_hi',i),byte(fifth,'s5_ob_type',i)) for i in range(18)]:
        raise ValueError('Moving obstacle schedule')
    overlays=0
    for i,((trigger,y,kind,steps,x,width,height),frames) in enumerate(zip(entries,forms)):
        if byte(scenery,'sc5_trigger',i)+256*byte(scenery,'sc5_trigger_hi',i)!=src.word(records+i*4):
            raise ValueError(('Installation trigger',i))
        if (byte(scenery,'sc5_left',i)+256*byte(scenery,'sc5_left_hi',i),byte(scenery,'sc5_native_row',i),
            byte(scenery,'sc5_kind',i),byte(scenery,'sc5_steps',i))!=(x,y//8,kind,steps):
            raise ValueError(('Installation origin',i))
        first=byte(scenery,'s5_base_frame',i)
        for k,frame in enumerate(frames):
            block=read(scenery,pair(scenery,'s5_frames',first+k),width*height+height)
            for dy,row in enumerate(frame):
                for dx,t in enumerate(row):
                    check_tile(block[dy*width+dx],int(t),x+dx,y//8+dy)
                    if bool(block[width*height+dy]>>dx&1)!=(0<int(t)<0x77):
                        raise ValueError(('Installation collision',i,k,dx,dy))
            overlays+=1
    for x in range(w):
        expected=[i+1 for i,(_,_,_,_,left,width,_) in enumerate(entries) if left<=x<left+width]
        actual=[byte(scenery,'sc5_at_column_'+str(lane),x) for lane in range(2)]
        if [i for i in actual if i]!=expected:raise ValueError(('Scenery collision selector',x))

    def ink(parts,obj):
        return (opaque([p for p in parts if p[1]&1],obj)|
                opaque([p for p in parts if not p[1]&1],bg))
    def source_ink(im):
        y,x=np.asarray(im)[:,:,3].nonzero()
        return set(zip(x-im.width//2,y-im.height//2))
    def check_colors(parts,obj,im):
        sheets=(tiles,tiles_nes(obj));pixels=np.asarray(im)
        for oy,t,attr,ox in parts:
            x=ox+im.width//2;y=oy+im.height//2
            part=pixels[y:y+16,x:x+8]
            visible=part[:,:,3]!=0
            cost=((part[:,:,:3].astype(int)[:,:,None,None,:]-sprite_colors)**2*[3,5,2]).sum(axis=4)
            group=cost.min(axis=3)[visible].sum(axis=0).argmin()
            expected=np.where(visible,1+cost[:,:,group].argmin(axis=2),0)
            actual=np.vstack(sheets[t&1][t&254:(t&254)+2])
            if attr&128:actual=actual[::-1]
            if attr&64:actual=actual[:,::-1]
            if (attr&3)!=group or not np.array_equal(expected,actual):
                raise ValueError(('OAM pixel colours',im.size,t,attr))
    # The ROM is compared with the Gradius II redraw that the build packed.
    art,guns,seqs=fifth_art(bytes(objpal))
    for i,(origin,im) in enumerate(art):
        parts=pose(fifth,'s5_shapes',i);wanted=source_ink(im)
        for page in ((0,1) if i==16 else (int(17<=i<49),)):
            if ink(parts,objects[page])!=wanted:raise ValueError(('Actor readback',origin,page))
            check_colors(parts,objects[page],im)
        m=24+i if i<8 else 32+i if i<12 else 40+i
        bits=read(combat,pair(combat,'ink',m),32)
        silhouette={(x-8,y-8) for y in range(16) for x in range(16) if bits[(x//8)*16+y]>> (x%8)&1}
        if silhouette!=wanted:raise ValueError(('Weapon/cockpit silhouette',i,m))
    for i,im in enumerate(guns):
        gun_parts=pose(scenery,'sc5_guns',i)
        if ink(gun_parts,objects[0])!=source_ink(im):raise ValueError(('Gun clipped pose',i))
        check_colors(gun_parts,objects[0],im)
    for i,seq in enumerate(seqs):
        if seq and list(read(scenery,'sc5_gun_seq',len(seq),byte(scenery,'sc5_gun_seq_start',i)))!=seq:
            raise ValueError(('Telescoping gun sequence',i))
    # Inspect the actual common OAM descriptors in both stage 5 object pages.
    fighter=byte(flight,'flyer_pose')
    fighter_ids=[]
    for i in range(3):
        origin,im=formation(3,8+i,0,1)
        p=pose(3,'shape',fighter+i)
        if any(ink(p,obj)!=source_ink(im) for obj in objects):raise ValueError(('Gradius II fighter',i))
        fighter_ids.append(origin['id'])
    standard=chrset(byte(3,'ship_axis_page'))
    for pose_index in list(range(2*len(SHIP_STATES)))+list(read(flight,'option_pose',8)):
        for _,tile,_,_ in pose(3,'shape',pose_index):
            start=(tile&254)*16
            if not tile&1 or any(obj[start:start+32]!=standard[start:start+32] for obj in objects):
                raise ValueError(('Pilot or option pattern',pose_index,tile))
    if any(obj[3072:]!=standard[3072:] for obj in objects):raise ValueError('Explosion patterns changed')
    star=read(end_bank+6,'flow_draw_stars',labels['flow_move_ship']-labels['flow_draw_stars'])
    at=star.index(bytes.fromhex('99 01 02'))-2
    tile=(star[at+1]&254)*16
    if any(obj[tile:tile+32]!=bytes(8)+b'\x10'+bytes(23) for obj in objects):
        raise ValueError('Warp star absent on stage 5 CHR')
    # Check all source rank durations / launch opportunities, including the first-loop
    # unaided entry and the highest rank with carried upgrades.
    rates=[]
    for rank in range(16):
        row=[]
        for name,base,gap in (('orbit',0xb94e,0xb95c),('split',0xbb9d,0xbbac)):
            duration=byte(fifth,'s5_'+name+'_time_l',rank)+256*byte(fifth,'s5_'+name+'_time_h',rank)
            period=byte(fifth,'s5_'+name+'_delay',rank)
            if duration!=(src.byte(base+1)+rank)*30 or period!=src.byte(gap+1)-rank*(1+(name=='split')):
                raise ValueError(('Native hold clock',rank,name))
            row.append({'ticks':duration,'interval':period,'spawn_requests':(duration-1)//period})
        rates.append(row)
    return {'msx':msx['sha256'],'map_columns_verified':w,'map_cells_and_collision_bits':grid.size,
            'installation_frames_read_from_prg':overlays,'installation_records':len(entries),
            'reachable_installations_from_start':len(reachable),'trailing_native_record':entries[-1][0],
            'oscillator_entries':len(listed),'aimed_turrets':mounts,'turret_poses_from_gradius_ii':[key for key,_ in art[49:]],'object_poses_verified':len(art),'gun_poses_verified':len(guns),
            'squad_fighters_from_gradius_ii':fighter_ids,'big_core_from_gradius_ii':report['first_big_core']['source'],
            'field_stops':[constants['S5_STOP'],constants['S5_END']],'encounter_clocks_by_rank':rates,
            'warp_in_from_stage':4,'warp_out_to_stage':6,'emulator_or_hardware_run':False}
