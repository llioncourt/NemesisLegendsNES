"""Read back the N8's terrain, handoff code and MSX stage-two damage map."""
import struct
from packed_fields import cartridge_column


def verify_handoffs(rom, labels, end_bank, rooms):
    flow=end_bank+6
    fixed=rom[4]*2-1
    def data(bank, name, size):
        addr=labels[name] if isinstance(name,str) else name
        at=16+bank*8192+(addr&8191)
        return rom[at:at+size]
    def block(bank, start, stop):
        return data(bank,start,labels[stop]-labels[start])
    def op(code, arg):
        return bytes([code])+struct.pack('<H',labels.get(arg,arg))
    def expect(code, *parts):
        for part in parts:
            if part not in code:
                raise ValueError(('Missing transition or collision instruction',part.hex()))
    def column(i,x):
        seq=data(3,labels['room_sequence_lo']+i,1)[0]+256*data(3,labels['room_sequence_hi']+i,1)[0]
        b=data(3,labels['room_sequence_bank']+i,1)[0]
        return cartridge_column(data,b,seq,x)

    # Verify the exact transfer points, hue latch and live controls.
    expect(block(4,'transition','draw_all'),op(0x4c,'flow_begin'))
    expect(block(4,'frame_loop','pace_quarters'),op(0x20,'flow_refresh')+op(0x20,'draw_all'))
    expect(block(4,'step_world','move_ship'),op(0x20,'move_ship')+op(0x20,'position_options')+
           op(0x20,'weapons')+op(0x4c,'move_shots'))
    expect(block(3,'flow_mount','flow_erase_vblank'),op(0x20,'warm_room'))
    warm=block(4,'warm_room','read_column')
    expect(warm,bytes.fromhex('ad2071f00160'),op(0xbd,'field_biases')+op(0x8d,0x7130))
    # Follow the warm-entry branch across the cold spawn and follower reset.
    spawn_gate=warm.index(bytes.fromhex('856a856b'))-5
    if warm[spawn_gate:spawn_gate+4]!=bytes.fromhex('ad2071d0'):
        raise ValueError('Missing live-entry branch around the cold spawn')
    jump=spawn_gate+5+int.from_bytes(warm[spawn_gate+4:spawn_gate+5],'little',signed=True)
    cold_spawn=warm[spawn_gate+5:jump]
    expect(cold_spawn,op(0xad,'entry_x')+bytes.fromhex('851a'),op(0xad,'entry_y')+bytes.fromhex('851b'),
           op(0x20,'set_options'),op(0x9d,0x440))
    if warm[jump:jump+2]!=bytes.fromhex('a611'): raise ValueError('Warm entry must retain the pilot and followers')
    expect(block(flow,'flow_approach','flow_scroll'),bytes.fromhex('4920'),
           op(0xbd,0x7d00)+op(0x9d,0x7d20))
    scroll=block(flow,'flow_scroll','flow_right')
    expect(scroll,op(0x4c,'flow_mount'),op(0x4c,'flow_arrived'),op(0x4c,'flow_column'),
           op(0xae,0x7127)+op(0x9d,0x7131)+op(0xee,0x7127),
           bytes.fromhex('c9e8'),bytes.fromhex('c9f8'),bytes.fromhex('c908'),
           bytes.fromhex('a9048d2a71'),bytes.fromhex('a9028d2a71'))
    nmi=block(4,'game_nmi','game_rti')
    expect(nmi,op(0x20,'flow_erase_vblank'),op(0x20,'upload_live_column'),
           op(0x20,'write_scene_palette')+op(0x20,'flow_set_obj'))
    eraser=block(3,'flow_erase_vblank','flow_set_obj')
    expect(eraser,bytes.fromhex('a9a48d0020'),bytes.fromhex('291f09808d0620'),
           bytes.fromhex('8d0720e8e016'),bytes.fromhex('c002'))
    for bank,first,last in ((3,'flow_begin','flow_set_obj'),(flow,'flow_depart','flow_move_ship'),
                            (fixed,'live_enter','live_music'),(end_bank+5,'live_show','live_open_oam')):
        code=block(bank,first,last)
        if op(0x20,'blank_field') in code or op(0x8d,0x2001) in code:
            raise ValueError(('Rendering disabled during continuous flight',first))

    # Model coarse/fine scrolling against a physical 64-column ring, including
    # both sides of every nametable boundary. A retained edge must never be erased.
    def visible(pixel):
        return {(x&63) for x in range(pixel//8,(pixel+255)//8+1)}
    def frames(incoming):
        n=0
        while n<(256 if incoming else 264):
            step=(4 if n<232 else 2 if n<248 else 1) if incoming else (1 if n<8 else 2 if n<24 else 4)
            yield n, step
            n+=step
    for origin in range(512):
        cleared=set()
        for n,step in frames(False):
            a=origin+n
            b=a+step
            left,right=a//8&63,(a+255)//8&63
            new_left,new_right=b//8&63,(b+255)//8&63
            writes=set()
            if new_right!=right: writes.add(new_right)
            if new_left!=left: writes.add(left)
            if writes&visible(a)&visible(b): raise ValueError(('Outgoing visible overwrite',a,b))
            cleared.update(writes)
        if len(cleared)!=64: raise ValueError(('Old level survived CHR bank change',origin))
    biases=data(3,'field_biases',len(rooms))
    chr_start=16+rom[4]*16384
    star=data(flow,'flow_star_y',32)
    if len(set(star))<2: raise ValueError('Missing starfield during handoff')
    for page in (*data(3,'ship_axis_page',2),data(3,'sequel_sprite_page',1)[0]):
        code=block(flow,'flow_draw_stars','flow_move_ship')
        pos=code.index(op(0x99,0x201))-2
        if code[pos]!=0xa9 or not code[pos+1]&1: raise ValueError('Missing 8x16 scrolling star')
        tile=code[pos+1]&254
        register=tile//64
        physical=(data(3,'sequel_obj_registers',4)[register] if page==data(3,'sequel_sprite_page',1)[0] else page+register)
        addr=chr_start+1024*physical+(tile%64)*16
        if rom[addr:addr+32]!=bytes(8)+b'\x10'+bytes(23): raise ValueError('MSX star pattern changed')
    for i,bias in enumerate(biases):
        if bias&3: raise ValueError(('Unaligned attributes',i))
        page=data(3,labels['room_chr']+i,1)[0]
        if any(rom[chr_start+page*1024:chr_start+page*1024+16]): raise ValueError(('Opaque empty tile',i))
        ring=[None]*64
        origin=((bias+32)&63)*8
        next_x=0
        for n,step in frames(True):
            p=origin+n
            right=(p+255)//8&63
            new=(p+step+255)//8&63
            if right!=new:
                if new!=(next_x+bias)&63: raise ValueError(('Incoming column address',i,next_x,new))
                ring[new]=column(i,next_x)
                next_x+=1
        if next_x!=32 or any(ring[(bias+x)&63]!=rooms[i]['columns'][x] for x in range(32)):
            raise ValueError(('Opening field differs from ROM at the join',i))

    # Decode all three breakable masks from the independent N8 PRG directory.
    # Every set bit must point to a visible, solid MSX $44, including repeated columns.
    terrain=rooms[1]
    grid=terrain['grid']
    total=0
    for x in range(terrain['width']):
        record=column(1,x)
        bits=sum(data(3,labels['rock_native_'+str(k)]+record[31],1)[0]<<(8*k) for k in range(3))
        expected=sum((grid[y][x]==0x44)<<y for y in range(22))
        solid=int.from_bytes(record[22:25],'little')
        if bits!=expected or bits&~solid: raise ValueError(('Original rock/solid bits',x))
        for y in range(22):
            if bits&(1<<y) and not record[y]: raise ValueError(('Invisible rock',x,y))
        total+=bits.bit_count()
    expect(block(4,'field_wall','bit_masks'),op(0x4c,'rock_solid'))
    expect(block(end_bank+3,'move_bullet','stone_bullet_path'),op(0x20,'stone_bullet_path'))
    expect(block(end_bank+3,'stone_bullet_path','signed_offset'),op(0x20,'rock_bullet_sample'))
    expect(block(4,'combat_scenery','combat_wall'),op(0x20,'field_wall'),op(0x20,'rock_break'))
    expect(block(3,'rock_break','rock_paint'),bytes.fromhex('a01fb125'),op(0x99,0x6300),
           op(0x9d,0x6200),op(0x9d,0x6100))
    expect(nmi,op(0x20,'rock_paint'))
    return {'arena_and_stage_fade_frames':0,'outgoing_start_positions_checked':512,
            'incoming_fields_checked':len(rooms),'incoming_columns_checked':32*len(rooms),
            'rock_stage':2,'rock_msx_tile':0x44,'breakable_cells_read_from_n8':total,
            'ship_and_options_retain_position':True,'emulator_or_hardware_run':False}
