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


def terrain(p):
    # $48A0 indexes six metatile IDs per four columns. The final metatile
    # contributes only two rows to the 22-row SCREEN 2 playfield.
    first, last, stop = struct.unpack('<3H', p.block(1, 0x6986 + 6 * 6, 6))
    pointers = sorted(p.word(13, 0x7900 + 2*i) for i in range(12))
    start = p.word(13, 0x790c)
    end = pointers[pointers.index(start) + 1]
    blocks = p.block(14, start, end - start)
    table = p.word(0, 0x5557 + 12)
    threshold = p.block(0, 0x494a + 6, 1)[0]

    @lru_cache(None)
    def meta(code):
        if code < 4:
            address, size = 0x6000 + 16*code, 16
        else:
            index = code - 4
            address = table + 16*min(index, threshold) + 8*max(0, index-threshold)
            size = 16 if index < threshold else 8
        return p.block(13 + (address-0x6000)//8192, address, size).ljust(16, b'\0')

    columns = [bytes(meta(record[row//4])[4*(row%4)+x] for row in range(22))
               for record in struct.iter_unpack('6B', blocks) for x in range(4)]
    assert len(columns) == last-first and stop == last-1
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
