"""Final Nemesis field. Read the original MSX spawn programs and both cartridge art sets."""
from functools import lru_cache
import numpy as np
from asset_tile_layers import tile_image
from enemy_art import formation
from stage4 import descriptors
from stage5 import native, pack_actors
from stone_field import curve_frames, stone_frames


@lru_cache(maxsize=1)
def source():
    row, s, graphics, _ = native()
    op = s.operand
    records = []
    for kind, pc in enumerate((0x90d4, 0x62dc)):
        ptr = s.word(op(pc, 0x21, True) + 16)
        while s.word(ptr) != 0xffff:
            records.append((s.word(ptr), kind, s.byte(ptr + 2)))
            ptr += 3
    records.sort(key=lambda entry: entry[:2])
    mode, count = s.block(0xac0e, 2)
    assert mode == 1 and s.byte(0xac0d) == 1
    ptr = op(0xac0a, 0x21, True)
    stones = [s.word(ptr + 2*i) for i in range(count)]
    repeat = op(0xac54, 0x21, True)
    height_table = op(0xac5b, 0x21, True) + (repeat & 255) - 1
    heights = [s.byte(height_table+i)+40 for i in range((repeat >> 8)+1)]
    assert len(records) == 33 and len(stones) == 17 and heights[1:][::-1] == [84,116,148]
    vram = graphics.caracteres_de_la_fase(s.data,8)
    child_ids = s.block(op(0x5ef6,0x21,True),8)
    art = list(curve_frames())
    def add(actor, record, flags, stage):
        asset,image = formation(actor,record,flags,stage)
        art.append((asset['id'],image))
    for record in (0x16,0x18,0x17):
        add(6,record,0x22,1)
    art.extend(stone_frames())
    for flags in (0,128):
        for record in range(0x22,0x1d,-1):
            add(9,record,flags,2)
    tab = op(0x48cb,1,True)
    for n in sorted(set(child_ids)):
        pos = 5*8192 + ((tab+4*n)&8191)
        cells = np.frombuffer(s.data[pos:pos+4],np.uint8).reshape(2,2)
        pictures = [tile_image(vram,cells,y,graphics.PALETA,True) for y in range(3,21)]
        assert len({im.tobytes() for im in pictures}) == 1
        art.append((f"{row['id']}/fase-8/escotilha-filha-{n:02x}",pictures[0]))
    return row,s,records,stones,heights,child_ids,art


def compile_eighth(room,palette,objects,protected,db):
    row,s,events,stones,heights,child_ids,art = source()
    from g2_sprites import restyle_art
    art = restyle_art(art,palette=palette,flips=True)
    op = s.operand
    obj,poses = pack_actors(room,palette,objects,protected,[im for _,im in art])
    masks = []
    for _,im in art:
        alpha = np.asarray(im)[:,:,3] != 0
        assert alpha.shape == (16,16)
        masks.append(bytes(sum(int(alpha[y,x+k])<<k for k in range(8)) for x in (0,8) for y in range(16)))
    # The six terminal actors use the MSX character renderer in front of their background.
    # Render each in its own SCREEN 2 band for native weapon and cockpit masks.
    _,_,g,_=native()
    vr=g.caracteres_de_la_fase(s.data,8)
    for i in range(6):
        p=0x88f8+3*i
        y,pat=s.block(p+1,2)
        base=5*8192+((op(0x48cb,1,True)+4*pat)&8191)
        cells=np.frombuffer(s.data[base:base+4],np.uint8).reshape(2,2)
        ink=np.asarray(tile_image(vr,cells,y//8,g.PALETA,True))[:,:,3]!=0
        masks.append(bytes(sum(int(ink[y,x+k])<<k for k in range(8)) for x in (0,8) for y in range(16)))
    # A mounted gun is an actor. Each ceiling hatch has its own producer timer.
    hatch = [x for x,kind,_ in events if kind]
    tables = {
        's8_col': [x&255 for x,_,f in events], 's8_page': [x>>8 for x,_,f in events],
        's8_flags': [f for x,k,f in events], 's8_top': [8*(f&31)+40 for x,k,f in events],
        's8_install': [1+hatch.index(x) if k else 0 for x,k,_ in events],
        's8_rock_col': [v&255 for v in stones], 's8_rock_page': [(v>>8)&127 for v in stones],
        's8_rock_x': [op(0xac45 if v&0x8000 else 0xac40,0x3e)+8 for v in stones],
        's8_rock_y': heights, 's8_children': [22+n-min(child_ids) for n in child_ids],
        's8_bursts':list(s.block(0xa4aa,16)),
        's8_walk_gap': [op(0xa61d,0xd6)-4*r for r in range(16)],
        's8_shot_start': [s.byte(0x881a),s.byte(0x882a)],
        's8_turn_start': [s.byte(0x8819),s.byte(0x8829)],
        's8_hatch_col': [x&255 for x in hatch],
        's8_hatch_y': [8*(f&31)+32 for x,k,f in events if k],
    }
    angles = s.block(0x6853,64)
    base = op(0xad21,0xc6)
    speed = [v*(base+rank)*8//256 for rank in range(7,16) for v in angles]
    tables['s8_rock_speed_lo'] = [v&255 for v in speed]
    tables['s8_rock_speed_hi'] = [v>>8 for v in speed]
    constants = {'S8_EVENTS':len(events),'S8_STONES':len(stones),'S8_ROCK_COUNT':len(heights)-1,
                 'S8_STARTUP':op(0x420e,0x3e),'S8_OPEN_END':op(0xa520,0x1e),'S8_HATCH_X_LIMIT':op(0x78ed,0xfe),
                 'S8_BLOCK_HP':s.byte(op(0x6af5,0x11,True)+4*17+3)}
    inc = ''.join(f'{k} = {v}\n' for k,v in constants.items()) + ''.join(db(k,v) for k,v in tables.items())
    for which in ('lo','hi'):
        for half,sign in [('l','<'),('h','>')]:
            inc += f's8_speed_{which}_{half}:\n db '+','.join(f'{sign}(s8_rock_speed_{which}+{64*i})' for i in range(9))+'\n'
    entry = s.word(0x6f51)
    return obj,inc+descriptors('s8_shapes',poses,db),masks,{
        'source':row['id'],'columns':room['width'],'rows':len(room['grid']),
        'installations':events,'stone_markers':stones,'stone_spawn_y':heights[1:][::-1],
        'stone_markers_before_boss':sum((v&0x7fff)<entry for v in stones),
        'sector_masks':list(s.block(s.word(s.word(0xa391)+16),16)),'object_art':[k for k,_ in art]}
