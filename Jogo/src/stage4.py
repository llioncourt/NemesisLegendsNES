"""First Nemesis, fourth field. Read the cartridge's producer, object and motion tables."""
import struct
import sys

import numpy as np
from PIL import Image

from assets import BASE, cartridge
from flight_combat import opaque
from stone_field import classic_frames, curve_frames, pack_field_sprites, tracker_frames


def stage_source(raw):
    def b(p):
        return raw[p-0x4000]

    def word(p):
        return struct.unpack_from('<H', raw, p-0x4000)[0]

    def read(p, n):
        return list(raw[p-0x4000:p-0x4000+n])

    def imm(p, opcode):
        if b(p) != opcode:
            raise ValueError(f'Unexpected stage 4 operand at {p:04x}')
        return b(p+1)

    def pointer(p, opcode):
        imm(p, opcode)
        return word(p+1)

    difficulty = 5
    obj = read(pointer(0x8d25,0x11),10)
    count = imm(0x8e95,6)
    entries = read(pointer(0x8e8e,0x21),2*count)
    masks = read(word(pointer(0xa390,0x21)+8),16)
    if word(0x7c41+2*b(0x6e79)) != 0x8ce4:
        raise ValueError('Stage 4 encounter dispatch')
    k = {'S4_NODES':pointer(0x6e6b,0x11), 'S4_STOP':word(0x4499+4*6+4),
         'S4_DURATION':pointer(0x8cf3,0x21), 'S4_GAP':imm(0x8cfd,0xd6)-2*difficulty,
         'S4_SLOTS':imm(0x8d1f,6), 'S4_SHIP_HP':obj[9], 'S4_SHIP_X':obj[5],
         'S4_SHIP_Y':obj[3]+32,
         'S4_NODE_COUNT':count, 'S4_NODE_HP':imm(0x8ea8,0x3e),
         'S4_NODE_PERIOD':imm(0x8e85,0xd6)-4*difficulty, 'S4_NODE_MIN_X':imm(0x8f69,0xfe),
         'S4_MUZZLE':imm(0x8f7a,0xd6), 'S4_BOLT_VX':imm(0x8f88,0x36),
         'S4_WALK_GAP':imm(0xa61d,0xd6)-4*difficulty, 'S4_JUMP_GAP':imm(0xa658,0xd6)-4*difficulty,
         'S4_MIX_GAP':imm(0xa689,0xd6)-4*difficulty, 'S4_JUMP_Y':imm(0xa662,0x1e)+40,
         'S4_JUMP_X':imm(0xa664,0x16), 'S4_MIX_LEVEL':imm(0xa6a9,0xfe)+40,
         'S4_WALK_COUNT':imm(0xa63a,0x36), 'S4_JUMP_COUNT':imm(0xa673,0x36),
         'S4_MIX_COUNT':imm(0xa6ba,0x36), 'S4_NORMAL_DAMAGE':imm(0x7750,0x0e),
         'S4_LASER_DAMAGE':imm(0x7749,0x0e), 'S4_BOSS':pointer(0x6e97,0x21)}
    t = {'s4_sectors':masks, 's4_walk_y':[40+y for y in read(pointer(0xa627,0x21),8)],
         's4_node_x':entries[1::2], 's4_node_y':[32+(y&248) for y in entries[::2]],
         's4_muzzle_y':[32+(y&248)+4 for y in entries[::2]],
         's4_dx':[], 's4_dy':[], 's4_axis':[], 's4_threshold':[]}
    for i in range(10):
        pc = word(0x8d64+2*i)
        pair = pointer(pc,0x11)
        if pointer(pc+3,0xcd) != 0x8e22:
            raise ValueError('Different movement primitive')
        vertical = b(pc+6)==0x7a
        limit = imm(pc+6+vertical,0xfe)
        t['s4_dx'].append(pair&255)
        t['s4_dy'].append(pair>>8)
        t['s4_axis'].append(int(vertical))
        t['s4_threshold'].append(limit+32*vertical)
    return k,t


def source_art(raw,row):
    sys.path.insert(1,str(BASE/'vendor/msx-gradius/tools'))
    import graficos as g
    vram = g.caracteres_de_la_fase(raw,4)

    def word(p):
        return struct.unpack_from('<H',raw,p-0x4000)[0]

    def cells(p, width, height, y, first_tile=None):
        picture = Image.new('RGB',(width*8,((height+1)//2)*16))
        for j in range(height):
            for i in range(width):
                tile = raw[p-0x4000+j*width+i] if first_tile is None else first_tile+i
                g.dibuja_caracter(picture.load(),vram,tile,8*i,8*j,(y//8+j)//8)
        pixels = np.asarray(picture)
        rgba = Image.fromarray(np.dstack((pixels,255*np.any(pixels,axis=2).astype(np.uint8))))
        return f"{row['id']}/p02/{p:04X}",rgba

    from asset_rom import sprite16, tms_pose
    for j in (0,3):
        src,tile = struct.unpack_from('<HB',raw,word(0x425a)-0x4000+24+j)
        g.descomprime(raw,vram,g.banco_de(src,g.GRAFICOS),src,0x1800+8*tile)
    patterns = [raw[p-0x4000] for p in (0xa877,0xa881,0xa89d)]
    tracker = list(tracker_frames(row,raw,patterns))
    colour = raw[word(0x6af6)-0x4000+4*4+2]
    for pattern,(_,image) in zip(patterns,tracker):
        native = tms_pose([(0,0,sprite16(vram,pattern),colour)],g.PALETA)
        if not np.array_equal(native,image):
            raise ValueError(('Different tracker sprite in stage 4',pattern))
    art = [*curve_frames(),*tracker,*classic_frames(range(0x7d,0x81),0)]
    for operand in (0x8e51,0x8e56):
        key,picture = cells(word(operand),4,3,0x18)
        for y in range(0,145,8):
            _,other = cells(word(operand),4,3,y)
            if not np.array_equal(picture,other):
                raise ValueError(('Formation changes graphics in a different screen band',key,y))
        art.append((key,picture))
    for i in range(5):
        counter = 5-i
        native_y = raw[word(0x8e8f)-0x4000+i*2]
        art.append(cells(word(0x902f)+4*counter,2,2 if counter==3 else 1,native_y))
    # p00:$48EA/$48EF select two consecutive characters for object types 4/5.
    for op,node in ((0x48ea,0),(0x48ef,3)):
        if raw[op-0x4000] != 0x0e:
            raise ValueError('Missile tile operand')
        y = raw[word(0x8e8f)-0x4000+2*node]
        _,pic = cells(op,2,1,y,raw[op-0x4000+1])
        art.append((f"{row['id']}/p00/{op:04X}",pic))
    return art


def directory(name, names):
    return ''.join(f'{name}_{part}:\n'+''.join(' db '+','.join(op+key for key in names[i:i+24])+'\n'
                   for i in range(0,len(names),24)) for part,op in (('lo','<'),('hi','>')))


def descriptors(prefix,poses,db):
    names = [f'{prefix}_{i}' for i in range(len(poses))]
    return ''.join(db(name,[len(p),*(v&255 for piece in p for v in piece)]) for name,p in zip(names,poses))+directory(prefix,names)


def compile_stage4(room,palette,raw,row,ink,db):
    constants,tables = stage_source(raw)
    field_palette = bytearray(palette)
    field_palette[14] = ink
    from g2_sprites import restyle_art
    source = source_art(raw,row)
    # Frames of one object keep one ramp: trackers, formation ship, the five
    # extension steps of the cannon and the two shots.
    groups = {key:('tracker' if '/inimigos/' in key else 'formation' if key.endswith(('8E5F','8E6B'))
                   else 'shot' if '/p00/' in key else 'cannon') for key,_ in source if 'msx-' in key}
    art = restyle_art(source,palette=field_palette,groups=groups,shade=False)
    poses = pack_field_sprites(room,field_palette,[im for _,im in art])
    text = ''.join(f'{k} = {v}\n' for k,v in constants.items())
    # The masks live in the shared 'sectors' table that s4_sector_tick indexes by room.
    text += ''.join(db(k,v) for k,v in tables.items() if k != 's4_sectors')
    aligned = []
    for i,pose in enumerate(poses):
        offset = 0 if i<12 else art[i][1].width//2
        x_shift,y_shift = (0,4) if i>=19 else (offset,offset)
        aligned.append([(y+y_shift,t,a,x+x_shift) for y,t,a,x in pose])
    text += descriptors('s4_shapes',aligned,db)
    masks = []
    for i in range(12,19):
        ink_pixels = opaque(aligned[i],room['chr'])
        source = {(x,y) for y,x in zip(*np.asarray(art[i][1])[:,:,3].nonzero())}
        if not source or ink_pixels!=source:
            raise ValueError(('Stage 4 conversion changed silhouette',i,len(source),len(ink_pixels)))
        name = f's4_mask_{i-12}'
        masks.append(name)
        width = art[i][1].width
        text += db(name,[sum(1<<k for k in range(8) if (x+k,y) in source)
                         for y in range(art[i][1].height) for x in range(0,width,8)])
    text += directory('s4_masks',masks)
    report = {'stage':4,'columns':len(room['columns']),'sources':[key for key,_ in art],
              'constants':constants,'tables':tables,'map_and_source':'Nemesis MSX, p01/p02/p03'}
    return text,report
