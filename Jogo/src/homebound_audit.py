"""Independent cartridge readback of the first homeward flight in Nemesis 2."""
import struct
from functools import lru_cache
from hashlib import sha256
import json

import numpy as np

from assets import BASE
from enemy_art import actor_picture, book, formation
from flight_combat import opaque
from packed_fields import cartridge_column
from planet_one import Planet


def terrain(p, stage=6):
    # $48A0 indexes six metatile IDs per four columns. The final metatile
    # contributes only two rows to the 22-row SCREEN 2 playfield.
    first, last, stop = struct.unpack('<3H', p.block(1, 0x6986 + 6 * stage, 6))
    pointers = sorted(p.word(13, 0x7900 + 2*i) for i in range(12))
    start = p.word(13, 0x7900 + 2*stage)
    end = (pointers+[0x91a8])[pointers.index(start) + 1]
    # The directory spans the $6000/$8000 media windows. A single map
    # (planet three) also crosses their physical 8 KiB boundary.
    blocks = bytes(p.block(13+(a-0x6000)//8192,a,1)[0] for a in range(start,end))
    table = p.word(0, 0x5557 + 2*stage)
    threshold = p.block(0, 0x494a + stage, 1)[0]

    @lru_cache(None)
    def meta(code):
        if stage not in (0,8) and code < 4:
            address, size = 0x6000 + 16*code, 16
        else:
            index = code if stage in (0,8) else code - 4
            address = table + 16*min(index, threshold) + 8*max(0, index-threshold)
            size = 16 if index < threshold else 8
        return p.block(13 + (address-0x6000)//8192, address, size).ljust(16, b'\0')

    columns = [bytes(meta(record[row//4])[4*(row%4)+x] for row in range(22))
               for record in struct.iter_unpack('6B', blocks) for x in range(4)]
    assert len(columns) == last-first
    return first, last, stop, columns


def verify_homebound(rom, labels, room, turret_base, gun_assets, cinema, end_bank):
    p = Planet()
    native = book()
    gate = p.word(3, 0xbfd7)
    first, last, stop, field = terrain(p)
    stars = p.block(0, 0x49e8, 32)
    limit = p.block(1, 0x697a + 6, 1)[0]
    flow = end_bank + 6

    def read(bank, address, size):
        if isinstance(address, str):
            address = labels[address]
        assert size <= 8192 - (address & 8191)
        offset = 16 + bank*8192 + (address & 8191)
        return rom[offset:offset+size]

    def value(bank, name, i):
        return read(bank, labels[name]+i, 1)[0]

    def pointer(bank, name, i):
        return value(bank, name+'_lo', i) + 256*value(bank, name+'_hi', i)

    def code(bank, start, end):
        return read(bank, start, labels[end] - labels[start])

    def op(opcode, label):
        return bytes([opcode]) + struct.pack('<H', labels[label])

    width = pointer(3, 'room_width', 23)
    seq = pointer(3, 'room_sequence', 23)
    bank = value(3, 'room_sequence_bank', 23)
    assert (first, last, stop, gate, width) == (96, 448, 447, 479, 480)
    assert pointer(3, 'end', 23) == stop and pointer(3, 'bonus_end', 23) == gate
    assert pointer(3, 'checkpoint', 23) + 31 == p.word(1, 0x6956)
    for x in range(width):
        if first <= x < last:
            column = field[x-first]
        else:
            star = stars[x%32]
            column = bytes(254+(star&1) if y+1 == star else 0 for y in range(22))
        assert column == bytes(row[x] for row in room['grid']), ('MSX stage 6 column', x)
        target = cartridge_column(read, bank, seq, x)
        collision = sum((0 < v < limit) << i for i, v in enumerate(column))
        assert target[22:25] == collision.to_bytes(3, 'little')

    sectors = p.block(14, p.word(14, 0x99c7+12), 16)
    mounts = list(p.records(14, p.word(14, 0x9554+12), 3))
    authored = list(p.records(14, p.word(14, 0x9a67+12), 4))
    sites = list(p.records(12, p.word(12, 0xba12+12), 3))
    assert read(39, 'cr_sectors', 16) == sectors
    assert read(39, 'cr_mount6', 3*len(mounts)+2) == b''.join(mounts)+b'\xff\xff'
    assert len(mounts) == 33 and not authored
    assert all(s[2] & 128 == 0 for s in sites)
    growth = bytes(a for a,b,c in sites if c & 31 == 12)
    ports = [(a,b,c) for a,b,c in sites if c & 31 == 4]
    assert len(growth) == 3 and len(ports) == 8 and len(sites) == len(growth)+len(ports)
    assert read(39,'cr_growth',3) == growth
    assert read(39,'cr_port_col',8) == bytes(a for a,b,c in ports)
    assert read(39,'cr_port_y',8) == bytes(32+(b&248) for a,b,c in ports)
    assert read(39,'cr_port_side',8) == bytes(c>>5 for a,b,c in ports)
    assert value(61,'cr_gate_lo',0) + 256*value(61,'cr_gate_hi',0) == p.word(3,0xbf84)

    assert read(39,'cr_open_delay',16) == p.block(0,0x4ea4,16)
    assert read(39,'cr_gun_delay',16) == p.block(1,0x66c0,16)
    assert read(39,'cr_aim_angles',256) == p.block(2,0x94d9,256)
    assert read(39,'cr_aim_sine',64) == p.block(2,0x95d9,64)
    assert read(58,'n2_count',16) == p.block(1,0x700a,16)
    assert read(58,'n2_seek_y',8) == p.block(1,0x7240,8)
    assert read(39,'cr_fan',6) == p.block(3,0xbc5d,6)
    assert read(39,'cr_muzzles',8) == p.block(1,0x73d8,8)
    assert read(39,'cr_reactors',16) == p.block(1,0x730e,16)
    assert read(39,'cr_bolts',32) == p.block(1,0x73b8,32)
    arena = read(39,'cr_battle',labels['cr_prizes']-labels['cr_battle'])
    def immediate(bank, address, bias=0):
        return bytes([0xa9,p.block(bank,address,1)[0]+bias])
    assert immediate(1,0x73b1) + bytes.fromhex('8daa62') in arena
    assert immediate(1,0x738e,8) in arena and immediate(1,0x738d,40) in arena
    assert immediate(1,0x7392,40) in arena
    assert p.block(3,0xb891,4) == bytes.fromhex('dd360dff')
    assert p.block(2,0x8a87,5) == bytes.fromhex('dd7e0db7f8')
    assert read(39,'cr_split_y',8) == p.block(1,0x70c6,8)
    assert p.block(3,0xa662,7) == bytes.fromhex('3a0ae2a7c411a7')
    assert p.block(3,0xa711,10) == bytes.fromhex('dd3515c0cd934ec344bb')
    assert p.block(0,0x4da9,4) == bytes.fromhex('cd934e12')
    assert p.block(1,0x6ef2+6,1) == b'\x0b'
    opening = code(39,'cr_actor','cr_brake')
    assert bytes.fromhex('c917') in opening and op(0x20,'cr_open_shot') in opening
    assert op(0x4c,'cr_fire_from_actor') in code(39,'cr_open_shot','cr_fire_from_actor')
    assert op(0x20,'cr_aimed') in code(39,'cr_fire_from_actor','cr_seeker')
    assert code(39,'cr_seeker','cr_set_cooldown').count(op(0x20,'cr_fire_from_actor')) == 2
    assert op(0x20,'cr_fire_from_actor') in code(39,'cr_brake','cr_split')
    assert op(0x20,'cr_aimed') in code(39,'cr_gun','cr_same_side')
    assert op(0x20,'bolt_slot') in code(39,'cr_aimed','cr_component')
    assert op(0x79,'cr_open_delay') in code(39,'cr_open_shot','cr_aimed')
    assert op(0xb9,'cr_gun_delay') in code(39,'cr_gun_reload','cr_open_shot')
    assert op(0xb9,'cr_aim_angles') in code(39,'cr_aimed','cr_component')
    assert op(0x20,'cr_component') in code(39,'cr_aimed','cr_component')

    # Decode the OAM entries in the selected four 1K OBJ banks. Center each
    # verified donor image at the same origin as the game's 8x16 renderer.
    chr0 = 16 + 16384 * rom[4]
    obj = b''.join(rom[chr0+1024*i:chr0+1024*(i+1)] for i in read(3,labels['p4_obj_pages']+12,4))
    asset_list = json.loads((native.root/'lista.json').read_bytes())
    entries = {v['id']:v for v in asset_list['assets']}
    equivalents = []
    def check_pose(bank, name, i, asset, image):
        at = pointer(bank,name,i)
        pieces = list(struct.iter_unpack('<bBBb',read(bank,at+1,read(bank,at,1)[0]*4)))
        assert all(t&1 for _,t,_,_ in pieces)
        ys,xs = np.nonzero(np.asarray(image)[:,:,3])
        assert opaque(pieces,obj) == set(zip(xs-image.width//2,ys-image.height//2)), asset['id']
        equivalents.append(asset['id'])
    for i, record in enumerate((8,9,10)):
        entry, image = formation(3,record,0,1)
        check_pose(58,'n2_shapes',i,entry,image)
    for i, name in enumerate(gun_assets):
        entry = entries[name]
        check_pose(3,'shape',turret_base+i,entry,actor_picture(entry,2,0))
    assert len(equivalents) == 17

    # A live transmission commits the route. The Theater preview exits before
    # the first write, for both language variants and the Play All itinerary.
    assert p.block(1,0x7c66,8) == bytes.fromhex('3cfe08d83e0634c9')
    assert p.block(10,0xbad0,6) == bytes.fromhex('cdb6bacd805d')
    assert p.word(1,0x7c76) == 128
    route = code(flow,'cin_route','cin_enter_next')
    rank_update = route.index(bytes.fromhex('ad30651869809d6c60'))
    # The room-7 branch lands at LDX player immediately before the rank capture.
    opcode = route.index(bytes.fromhex('c907f0'))
    assert opcode+4+int.from_bytes(route[opcode+3:opcode+4],'little',signed=True) == rank_update-2
    assert bytes.fromhex('e017d005a90a') + op(0x4c,'cin_start') in route
    assert bytes.fromhex('a904ae4560f0') in route[rank_update:]
    assert bytes.fromhex('a907d0') in route[rank_update:]
    native_stages = read(flow,'cin_msx_stage',15)
    for origin,dest in ((26,23),(23,21),(24,21),(25,21)):
        directory = 'exit_normal' if origin==26 else 'return_exit'
        i = origin if origin==26 else origin-12
        assert value(3,directory,i)==dest
        assert native_stages[dest-12] == (6 if origin==26 else 5)
    assert value(3,'exit_bonus',23)==24 and value(3,'exit_bonus',24)==25
    finish = code(flow,'cin_finished','cin_menu')
    commit = bytes.fromhex('a9019d68609d6e60') + op(0x4c,'cin_enter_next')
    assert finish.index(op(0x4c,'cin_preview_done')) < finish.index(commit)
    assert finish.index(op(0x4c,'theater_next_bridge')) < finish.index(commit)
    handoff = code(flow,'cin_enter_next','cin_capture')
    assert op(0x20,'save_progress') + op(0x4c,'enter_room') in handoff
    assert op(0x4c,'flow_travel_begin') not in handoff
    spawn = code(4,'warm_room','read_column')
    assert spawn.index(op(0x20,'home_place_bridge')) < spawn.index(op(0x20,'set_options'))
    assert op(0x20,'home_loss_bridge') in code(4,'lose_life','start_wave')
    save = code(4,'cin_store_slot','combat_draw')
    load = code(39,'cr_load_return','cr_place_ship')
    assert bytes.fromhex('b96a6009a09d3860') in save
    assert bytes.fromhex('b96c609d39605d38605d036049569d3a60') in save
    assert bytes.fromhex('bd386029f0c9a0') in load
    assert bytes.fromhex('bd38605d39605d03604956dd3a60') in load
    assert bytes.fromhex('bd3860290f8d6a60') in load
    assert bytes((0xa9,8+p.block(10,0xbac2,1)[0],0xa0,40+p.block(10,0xbab7,1)[0])) in code(39,'cr_place_ship','cr_return_loss')
    order = list(cinema['scripts'])
    clips = cinema['theater']['native_routes']
    for key in ('return_en','return_jp','crystal'):
        assert ['cin_begin_bridge',order.index(key)] in [list(pair) for pair in clips]
        assert cinema['scripts'][key]['clock_ticks'] > 0
    return dict(msx_sha256=p.cart['sha256'], gradius_ii_sha256=native.row['sha256'],
                normal_route=[7,6,5], optional_route=[6,10,11,5], checkpoint_incoming=p.word(1,0x6956),
                terrain_columns=len(field), verified_columns=width, normal_last=stop, secret_last=gate,
                terrain_sha256=sha256(b''.join(field)).hexdigest(), sectors_hex=sectors.hex(),
                turrets=len(mounts), hatches=len(ports), growing_crystals=len(growth),
                opening_type=11, generators=sorted({v for s in sectors for v in (s>>4,s&15) if v}),
                gradius_ii_poses=equivalents, theater=['return_en','return_jp','crystal'])


def verify_return_five(rom, labels, room, cinema, flow):
    """Compare the published PPU/PRG layout with the two selected cartridges."""
    from assets import sequel_readers
    from asset_rom import sprite16

    p = Planet()
    nes = book()
    _, _, _, video = sequel_readers()
    vram = video.de_la_fase(5)
    start_chr = 16 + rom[4]*16384

    def read(bank, address, length):
        pc = labels[address] if isinstance(address, str) else address
        assert (pc & 8191)+length <= 8192
        start = 16 + 8192*bank + (pc & 8191)
        return rom[start:start+length]

    def byte(bank, name, i):
        return read(bank, labels[name]+i, 1)[0]

    def pointer(bank, name, i):
        return byte(bank,name+'_lo',i) + 256*byte(bank,name+'_hi',i)

    def code(bank, start, end):
        return read(bank, start, labels[end]-labels[start])

    def op(opcode, label):
        return bytes([opcode])+struct.pack('<H',labels[label])

    def page(i):
        return rom[start_chr+1024*i:start_chr+1024*(i+1)]

    def parts(bank, name, i):
        at = pointer(bank,name,i)
        return list(struct.iter_unpack('<bBBb',read(bank,at+1,4*read(bank,at,1)[0])))

    tail = byte(3,'room_tail',21)
    bg = b''.join(page(i) for i in (byte(3,'room_chr',21),tail+1,tail+2,byte(3,'room_field_last',21)))
    obj = b''.join(page(i) for i in read(3,labels['p4_obj_pages']+8,4))
    assert room['planet_upper'][:992] == bg[2048:3040]

    @lru_cache(None)
    def msx_tile(band, tile):
        offset = band*2048+tile*8
        cols = vram[video.COLORES+offset:video.COLORES+offset+8]
        dots = vram[video.DIBUJOS+offset:video.DIBUJOS+offset+8]
        return bytes((d if c>>4>1 else 0) | (d^255 if c&15>1 else 0) for c,d in zip(cols,dots))

    nes_mask = [bytes(a|b for a,b in zip(bg[t*16:t*16+8],bg[t*16+8:t*16+16])) for t in range(256)]
    first, last, stop, terrain_columns = terrain(p,5)
    width = pointer(3,'room_width',21)
    assert (first,last,stop,width)==(128,416,415,448)
    assert pointer(3,'checkpoint',21)+31 == p.word(1,0x6954)
    assert room['end'] == stop+p.word(1,0x7b51)
    seq = pointer(3,'room_sequence',21)
    bank = byte(3,'room_sequence_bank',21)
    stars = p.block(0,0x49e8,32)
    solid = p.block(1,0x697f,1)[0]
    for x in range(width):
        star = stars[x%32]
        column = terrain_columns[x-first] if first<=x<last else bytes(
            254+(star&1) if y+1==star else 0 for y in range(22))
        packed = cartridge_column(read,bank,seq,x)
        assert packed[22:25] == sum((0<v<solid)<<y for y,v in enumerate(column)).to_bytes(3,'little')
        for y,v in enumerate(column):
            assert nes_mask[packed[y]]==msx_tile(y//8,v),(x,y,v,packed[y])
    placements = list(p.records(12,p.word(12,0xba1c),3))
    points = [(lo+256*(b&7),b>>3,c>>7) for lo,b,c in placements]
    for i,(x,y,flag) in enumerate(points):
        assert byte(56,'p5_xlo',i)+256*byte(56,'p5_xhi',i)==x
        assert (byte(56,'p5_top',i),byte(56,'p5_flags',i))==(y,flag)
    assert [v[:2] for v in points if v[2]]==[(300,15),(332,1)]
    for frame in range(16):
        raw = p.block(15,p.word(15,0xb661+2*(31+frame)),48)
        for row in range(6):
            tile_row = read(55,pointer(55,'p5_gates',6*frame+row),9)
            source = raw[row*8:row*8+8]
            band = ((1 if frame<8 else 15)+row)//8
            assert tile_row[8]==sum((0<v<solid)<<i for i,v in enumerate(source))
            assert [nes_mask[t] for t in tile_row[:8]]==[msx_tile(band,t) for t in source]
    pillars = [int.from_bytes(r,'little') for r in p.records(11,p.word(11,0xb433),2)]
    assert len(pillars)==5
    for i,x in enumerate(pillars,14):
        assert byte(56,'p5_xlo',i)+256*byte(56,'p5_xhi',i)==x
    for i,(y,x) in enumerate(struct.iter_unpack('BB',p.block(3,p.word(3,0xa0e9),12)),8):
        assert byte(56,'p5_xlo',i)+256*byte(56,'p5_xhi',i)==stop-31+x//8
        assert byte(56,'p5_top',i)==y//8
    sectors = p.block(14,p.word(14,0x99d1),16)
    assert read(56,'p5_sectors',16)==sectors
    assert not list(p.records(14,p.word(14,0x955e),3))
    assert not list(p.records(14,p.word(14,0x9a71),4))
    assert [i for i,v in enumerate(sectors) if v==0x55]==[2,7]
    assert p.word(1,0x6e0f)==0x71ea and p.block(1,0x7211,2)==bytes([0x3e,15])
    tick = code(56,'p5_tick','p5_generator')
    assert op(0x20,'p5_generator') in tick and op(0x4c,'p5_generator') in tick
    assert bytes([0xe0,p.block(1,0x6df5,1)[0]]) in tick
    assert op(0x4c,'p5_flyer_wave') in code(56,'p5_generator','p5_flyer_wave')
    wave = code(56,'p5_flyer_wave','p5_entry_y')
    for address in (0x71f5,0x71ff,0x720f):
        assert bytes([0xa9,p.block(1,address,1)[0]]) in wave
    assert bytes([0xa9,p.block(1,0x720d,1)[0]+7]) in wave
    assert read(56,'p5_entry_y',2)==bytes(p.block(1,i,1)[0]+40 for i in (0x7207,0x720b))
    assert wave[:4]==bytes.fromhex('ce c7 62 10') and bytes.fromhex('ee c8 62 ad c8 62 29 03') in wave
    # Compare an event schedule from the packed sector bytes with the closed-form
    # cycle of p01:$71EA. Inactive sectors preserve the outstanding countdown.
    def loaded_store(register):
        marker=bytes([0xa9,register,0x8d,0xc7,0x62])
        assert marker in wave
        return wave[wave.index(marker)+1]
    short=loaded_store(p.block(1,0x71f5,1)[0])
    long_gap=p.block(1,0x71ff,1)[0]
    assert bytes([0xa9,long_gap,0x38,0xed,0xc7,0x62,0x8d,0xc7,0x62]) in wave
    for rank in range(16):
        gap=count=0
        emitted=[]
        opportunities=[]
        for frame in range(900):
            code5=sectors[(2,3,7)[frame//300]]
            calls=[code5>>4]+([code5&15] if rank>=p.block(1,0x6df5,1)[0] else [])
            for gen in calls:
                if gen!=5: continue
                opportunities.append(frame)
                gap-=1
                if gap>=0: continue
                count+=1
                if count%4:
                    emitted.append((frame,read(56,'p5_entry_y',2)[count&1]))
                    gap=short
                else:
                    gap=long_gap-2*rank
        period=3*(1+p.block(1,0x71f5,1)[0])+1+p.block(1,0x71ff,1)[0]-2*rank
        expected=[(opportunities[t],40+p.block(1,(0x720b,0x7207,0x720b)[k],1)[0])
                  for batch in range(0,len(opportunities),period) for k in range(3)
                  if (t:=batch+k*(p.block(1,0x71f5,1)[0]+1))<len(opportunities)]
        assert emitted==expected,('return generator schedule',rank)
    assert read(56,'p5_shot_delay',16)==p.block(0,0x4ea4,16)
    fly = code(56,'p5_flyer_step','p5_pose')
    assert bytes([0xc9,p.block(2,0x9c44,1)[0]]) in fly
    assert bytes([0x69,p.word(2,0x9c23)]) in fly and bytes([0xe9,p.word(2,0x9c23)]) in fly
    assert byte(56,'p5_calls_bank',11)==39 and pointer(56,'p5_calls',11)==labels['cr_fire_from_actor']
    for delay in (p.word(3,0xa03e),p.word(3,0xa047)):
        assert bytes([0xa9,delay&255,0x8d,0xe1,0x62,0xa9,delay>>8,0x8d,0xe2,0x62]) in code(56,'p5_stop','p5_tick')
    assert bytes.fromhex('cc c9 62') in code(56,'p5_event','p5_near')
    assert bytes.fromhex('bd') + struct.pack('<H',labels['p5_flags']) + bytes.fromhex('cd c6 62') in code(56,'p5_reset','p5_stop')
    gate_step = code(56,'p5_gate_step','p5_spawn_spore')
    for at in (0xa1f0,0xa1f4):
        assert bytes([0xa0,p.block(3,at,1)[0]]) in gate_step

    donor,_ = formation(4,11,0x22,1)
    records = [nes.raw[o] for o in donor['source']['selector']['record_files']]
    donor_ids=[]
    for name,attr in (('p4_open_poses',0x22),('p4_flash_poses',0x21)):
        for idx,record in enumerate(records):
            asset,img=formation(4,record,attr,1)
            pixels=opaque(parts(1,'p4_shapes',byte(1,name,idx)),obj)
            yy,xx=np.nonzero(np.array(img)[:,:,3])
            assert pixels==set(zip(xx-img.width//2,yy-img.height//2)),asset['id']
            donor_ids.append(asset['id'])
    assert len(donor_ids)==16
    vram_obj = video.sprites_de_la_fase(5)
    source_poses = p.block(2,0x9c3c,4)
    for i,pat in enumerate(source_poses):
        raw=sprite16(vram_obj,pat)
        expect={(x-8,y-8) for y in range(16) for x in range(16) if raw[16*(x//8)+y] & (128>>(x&7))}
        pose=parts(56,'p5_shapes',byte(56,'p5_flyer',i))
        assert opaque([o for o in pose if o[1]&1],obj)|opaque([o for o in pose if not o[1]&1],bg)==expect
    ray_tiles=read(56,'p5_ray_tiles',5)
    ray_codes=[p.block(2,0x980a,1)[0]+i for i in range(4)]+[p.block(2,0x9860,1)[0]]
    for band in range(3):
        assert [nes_mask[v] for v in ray_tiles]==[msx_tile(band,v) for v in ray_codes]
    assert op(0x20,'beam_reflection') + op(0x20,'shoot_actors') in code(43,'move_beam','beam_terrain')
    assert op(0x4c,'p5_reflect_bridge') in read(43,'beam_reflection',16)
    assert op(0x20,'p5_reflect_hit') in read(63,'p5_reflect_bridge',14)
    assert pointer(56,'p5_calls',12)==labels['actor_test'] and pointer(56,'p5_calls',13)==labels['kill_actor']
    assert op(0x20,'p5_ray_dirty') in code(56,'p5_ray_step','p5_ray_dirty')
    assert [byte(3,'return_exit',r-12) for r in (23,24,25,21,22)]==[21,21,21,19,19]
    assert op(0x20,'home_handoff_bridge') in code(flow,'cin_enter_next','cin_capture')
    assert op(0x20,'p5_handoff') in read(3,'home_handoff_bridge',14)
    route=code(flow,'cin_route','cin_enter_next')
    # A valid return destination goes straight to cin_enter_next. The relative
    # BNE is checked against its actual address in the linked flight ROM.
    flag=bytes.fromhex('bd6860d0')
    branch=route.index(flag)
    assert labels['cin_route']+branch+5+int.from_bytes(route[branch+4:branch+5],'little',signed=True)==labels['cin_enter_next']
    assert route[branch+5:branch+8]==op(0x4c,'flow_travel_begin')
    enter_rank=code(1,'p4_reset','p4_field_objects')
    assert bytes.fromhex('bd6a608d0365bd6c608d3065') in enter_rank
    leave=code(56,'p5_handoff','p5_ray_step')
    assert bytes.fromhex('bd6c6069809d6c60bd6a606900c910') in leave
    assert p.word(1,0x7c4c)==p.word(1,0x7c76)==128
    assert 22 in cinema['boarding_and_capture_slots']
    assert [i for fn,i in cinema['theater']['native_routes'] if fn=='theater_capture']==list(range(14))
    return dict(msx_sha256=p.cart['sha256'],gradius_ii_sha256=nes.row['sha256'],
                stages=[6,5,4],optional_approach=[6,10,11,5],map_columns=width,terrain_columns=len(terrain_columns),
                terrain_sha256=sha256(b''.join(terrain_columns)).hexdigest(),checked_background_cells=width*22,
                sector_bytes=sectors.hex(),return_wave_sectors=[2,7],wave_ranks_checked=16,return_flyer_patterns=list(source_poses),
                return_gates=[[x,y] for x,y,flag in points if flag],regenerating_columns=pillars,
                terminal_gate_slots=6,max_simultaneous_gates=3,terminal_ticks=p.word(3,0xa047),
                return_reopen_ticks=p.block(3,0xa1f4,1)[0],reflected_laser_tiles=ray_codes,
                opening_gradius_ii_poses=donor_ids,boarding_room=22,theater_capture_outcomes=cinema['theater']['capture_outcomes'],
                validation='static PRG, CHR, collision and route readback',emulator_run=False)
