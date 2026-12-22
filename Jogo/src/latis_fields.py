"""Native Salamander fields from RC-758, including the companion-cartridge operation."""
from dataclasses import dataclass
from functools import lru_cache
import struct

import numpy as np
from PIL import Image
from hashlib import sha256
from assets import cartridge, encode_background
from extract_salamander_msx import Extractor, tile_indices, PAL

RIGHT, UP, DOWN, LEFT, BOSS, WAVE, CORE = range(1, 8)


def course(source, stage):
    code = source.game
    def operand(pc, op, width=1):
        if code(pc) != op:
            raise ValueError(("Salamander route instruction", hex(pc)))
        return code(pc+1) if width == 1 else code.word(pc+1)
    _, _, stop = source.route(stage)
    main = UP if source.vertical(stage) else RIGHT
    def forward(pc):
        return main, operand(pc, 0x21, 2)
    def turn(pc, start, end):
        kind = {1: DOWN, 3: LEFT, 4: RIGHT}[operand(pc, 0x3e)]
        return kind, operand(start, 0x2e), operand(end, 0x21, 2)
    def boss(pc):
        return BOSS, operand(pc, 0x2e)
    tail = {
        1: [turn(0x853d,0x8548,0x8542), forward(0x8559), turn(0x8567,0x8572,0x856c), forward(0x8583), boss(0x8591)],
        2: [boss(0x85b1)], 3: [boss(0x85c5), boss(0x85ce)],
        4: [turn(0x85e7,0x85f2,0x85ec), forward(0x8602), (WAVE,operand(0x8610,0xcd,2),operand(0x861a,0xcd,2)), boss(0x8622)],
        5: [boss(0x8632)],
        6: [turn(0x8651,0x865c,0x8656), forward(0x866d), turn(0x867b,0x8686,0x8680), forward(0x8697), boss(0x86a5), boss(0x86af)],
        7: [(CORE,operand(0x86c5,0x3e)), forward(0x86d2), (CORE,operand(0x86e0,0x3e))]
    }
    return [(main,stop),*tail[stage]]


def positions(window, table, stage, stride):
    start = addr = window.word(table + 2 * stage)
    while window.word(addr) != 65535:
        addr += stride
        if addr-start > 4096:
            raise ValueError(("Unterminated spawn list", stage, hex(start)))
    return window.raw(start, addr-start+2)


@dataclass
class Terrain:
    stage: int
    route: list
    cells: dict
    first_camera: tuple
    sectors: bytes
    lists: tuple
    threshold: int
    changes: list
    checkpoint: int


def terrain(src, stage):
    _, rows, _ = src.terrain(stage)
    _, detour = src.detour(stage,{})
    start, end, _ = src.route(stage)
    vertical = src.vertical(stage)
    g, m = src.game, src.maps
    if g.raw(0x88cb,3) != bytes.fromhex("112000") or g.raw(0x88da,3) != bytes.fromhex("3216e6"):
        raise ValueError("Initial scroll and one-bit rotation")
    incoming = g.word(0x88cc)-1
    cx, cy = (0,-incoming) if vertical else (incoming-31,0)
    first = cx,cy
    cells = {}
    def put(x,y,ch,s):
        cells[x,y] = (ch,s)
    def strip(scroll):
        if start <= scroll < end:
            p = scroll-start
            return [c for c,_ in rows[-p-1]] if vertical else [row[p][0] for row in rows]
        where = m((0x9e3f if vertical else 0x9e1f) + (scroll & 31))
        return [0x50+(where&1) if i+1 == where else 0 for i in range(32 if vertical else 24)]
    def advance(s):
        if vertical:
            for x,ch in enumerate(strip(s)):
                put(cx+x,-s,ch,s)
        else:
            for y,ch in enumerate(strip(s)):
                put(s,cy+y,ch,s)
    for s in range(incoming-(20 if vertical else 31),incoming+1):
        advance(s)
    route=course(src,stage)
    for rec in route:
        kind = rec[0]
        if kind in (BOSS,WAVE,CORE):
            continue
        if len(rec)==2:
            for s in range(incoming+1,rec[1]+1):
                advance(s)
            incoming=rec[1]
            if vertical: cy=-incoming
            else: cx=incoming-31
            continue
        _,frm,to=rec
        step=1 if to>frm else -1
        for pos in range(frm+step,to+step,step):
            if kind==DOWN:
                cy+=1
                for i,(ch,_) in enumerate(detour[-pos-1]):
                    put(cx+i,cy+23,ch,incoming)
            else:
                cx+=step
                x=cx if kind==LEFT else cx+31
                for y,line in enumerate(detour):
                    put(x,cy+y,line[pos][0],incoming)
    last = max(rec[1] for rec in route if len(rec)==2 and rec[0] in (RIGHT,UP))
    sector_start = m.word(0x8550+2*stage)
    size = last//32+1
    return Terrain(stage,route,cells,first,m.raw(sector_start,size),
                   (positions(m,0x84ba,stage,3),positions(m,0x85d1,stage,4),positions(m,0x85df,stage,4)),
                   g(0x88e2+stage),src.tranches(stage),g.word(0x88e8+stage*2))


@lru_cache(maxsize=1)
def source():
    return Extractor(cartridge("MSX","salamander")[1], cartridge("MSX","gradius2")[1])


def background(field):
    # Fields listed in latis_style.FIELDS are inked in the Gradius II standard
    # (one pattern per MSX character, palettes fitted to several materials);
    # the others keep the direct conversion of the MSX colours.
    from hud import panel_palette
    from latis_style import FIELDS, background_art
    x0=min(x for x,y in field.cells)//4*4
    y0=min(y for x,y in field.cells)//4*4
    w=(max(x for x,y in field.cells)-x0+4)//4*4
    h=(max(y for x,y in field.cells)-y0+4)//4*4
    codes=np.zeros((h,w),np.uint8)
    colours=np.zeros((h*8,w*8),np.uint8)
    cells={}
    cache={}
    for (x,y),(code,scroll) in field.cells.items():
        codes[y-y0,x-x0]=code
        tranche=max(i for i,(at,_) in enumerate(field.changes) if at<=scroll)
        third=(y%24)//8 if field.route[0][0]==RIGHT else 0
        key=(tranche,third,code)
        if key not in cache:
            cache[key]=tile_indices(field.changes[tranche][1],code,third)
        pixels=cache[key]
        colours[8*(y-y0):8*(y-y0)+8,8*(x-x0):8*(x-x0)+8]=np.frombuffer(pixels,np.uint8).reshape(8,8)
        cells.setdefault(pixels,[]).append((y-y0,x-x0))
    if field.stage in FIELDS:
        grid, attrs, sheet, palette=background_art(colours,cells,FIELDS[field.stage],panel_palette())
    else:
        surface=Image.frombytes("P",(w*8,h*8),colours.tobytes())
        surface.putpalette([ch for color in PAL for ch in color]+[0]*(768-48))
        grid, attrs, sheet, palette=encode_background(surface)
    if grid.shape!=codes.shape: raise ValueError(("Field size",field.stage,grid.shape,codes.shape))
    return (x0,y0),codes,grid,attrs,sheet,palette


def shared_sprite_pages(first, fifth, seventh, eighth):
    return {p: first+edge for base in (fifth,fifth+4,seventh,seventh+4,eighth)
            for edge in (0,3) for p in (base+edge,)}


# Logical OBJ pages that the build maps to another physical page (obj_page_map).
OBJ_ALIAS = {}


def legacy_objects(rom, chr_start, base, canonical):
    return b''.join(rom[chr_start+1024*p:chr_start+1024*(p+1)]
                    for p in (canonical,OBJ_ALIAS.get(base+1,base+1),OBJ_ALIAS.get(base+2,base+2),canonical+3))


def field_spares(rooms):
    # These stationary interiors/bonus fields read their names only from the
    # compiled columns. Protect every other consumer of an aliased window,
    # the blank name, the common explosion pair and all nonblank patterns.
    simple = {8,9,10,11,13,15,17,20,22,24,25}
    # These four fields have materialized their dynamic enemy/effect patterns
    # before this pass. Preserve both halves of every nonempty OBJ pair and the
    # first blank tile in every PPU window, including aliases used by bosses.
    flight = {0,1,3,5}
    per_page = {}
    for i,room in enumerate(rooms):
        named = {t for col in room["columns"] for t in col[:22]}|room.get('field_references',set())
        for reg,page in enumerate((room['chr_page'],room['chr_tail'],room['chr_tail']+1)):
            allow = set()
            if i in simple:
                for n in range(64):
                    t=64*reg+n
                    if 0<t<190 and t not in named and not any(room['chr'][16*t:16*(t+1)]):
                        allow.add(n)
            if i in flight or 'field_references' in room:
                raw=room['chr'][1024*reg:1024*(reg+1)]
                first=next((n for n in range(64) if not any(raw[16*n:16*n+16])),64)
                for n in range(1,64):
                    t=64*reg+n
                    if t>=190 or t in named or n==first:continue
                    if i==5 and 136<=t<152:continue
                    if not any(raw[16*(n&~1):16*(n&~1)+32]):allow.add(n)
            if page in per_page:per_page[page].intersection_update(allow)
            else:per_page[page]=allow
    return {(page,n) for page,slots in per_page.items() for n in slots}


def encode_field(f,atlas,storage):
    (x0,y0),codes,grid,attrs,sheet,palette=background(f)
    tiles=[sheet[16*n:16*(n+1)] for n in range(int(grid.max())+1)]
    placed=atlas.assign(tiles)
    if placed is None:raise ValueError(("Salamander CHR allocation",f.stage,len(tiles)))
    regs,lookup=placed
    mapped=np.array([lookup[t] for t in tiles],np.uint8)[grid]
    blocks,strips,sb,strip_table,block_table=store_grid(mapped,attrs,codes>=f.threshold,storage)
    def add(payload):
        return struct.pack('<BH',*storage.intern(payload))
    paths=bytearray()
    for r in f.route:
        if r[0]==WAVE:paths.extend(struct.pack('<BHH',*r))
        elif len(r)==3:paths.extend(struct.pack('<BBBH',r[0]|128,r[1],r[2],0))
        else:paths.extend(struct.pack('<BHH',*r,0))
    cx,cy=f.first_camera
    header=bytes(regs)+palette+struct.pack('<HHHHB',cx-x0,cy-y0,grid.shape[1],grid.shape[0],sb)
    header+=strip_table+block_table+add(paths+b'\0')+add(f.sectors)+b''.join(add(packet) for packet in f.lists)
    if lookup[tiles[0]]>=0xc0 or any(tiles[0]):raise ValueError(('Salamander empty cell',f.stage))
    header+=struct.pack('<HBBB',f.checkpoint,f.threshold,lookup[tiles[0]],blocks)
    return add(header),dict(source=f,origin=(x0,y0),codes=codes,grid=grid,attributes=attrs,
                            sheet=sheet,palette=palette,regs=regs,blocks=blocks,
                            stripes=strips,header=header)


def store_grid(mapped,attrs,walls,storage):
    blocks={};strips={};stripes=[]
    for x in range(0,mapped.shape[1],4):
        strip=[]
        for y in range(0,mapped.shape[0],4):
            quadrants=attrs[y//2:y//2+2,x//2:x//2+2].flat
            color=sum(int(v)<<(2*i) for i,v in enumerate(quadrants))
            solid=sum(int(wall)<<i for i,wall in enumerate(walls[y:y+4,x:x+4].flat))
            rec=mapped[y:y+4,x:x+4].tobytes()+bytes([color])+struct.pack('<H',solid)
            strip.append(blocks.setdefault(rec,len(blocks)))
        raw=bytes(strip)
        stripes.append(strips.setdefault(raw,len(strips)))
    def add(payload):
        b,a=storage.intern(payload)
        return struct.pack('<BH',b,a)
    # First appearances advance through the strip dictionary. Recurring
    # strips reference their first screen column or repeat the last column.
    sb,sa=storage.intern(b''.join(strips))
    strip_table=pack_stripes(stripes,sa,mapped.shape[0]//4)
    # Four row numbers, two high bits per row, attribute byte, collision mask.
    # All row patterns stay in the same mapper window as their block headers.
    row_ids={};packed=bytearray()
    for record in blocks:
        rows=[row_ids.setdefault(record[i:i+4],len(row_ids)) for i in range(0,16,4)]
        if max(rows)>=1024:raise ValueError('Native field row dictionary')
        packed.extend(n&255 for n in rows)
        packed.append(sum((n>>8)<<(2*i) for i,n in enumerate(rows)))
        packed.extend(record[16:])
    block_table=add(bytes(packed)+b''.join(row_ids))
    return len(blocks),len(strips),sb,add(strip_table),block_table


def pack_stripes(stripes, address, stride):
    if not 0<len(stripes)<=160 or not 0<stride<256:
        raise ValueError(('Field strip directory',len(stripes),stride))
    result=bytearray(struct.pack('<HB',address,stride))
    first={}
    i=0
    while i<len(stripes):
        start=i
        if stripes[i] not in first:
            while i<len(stripes) and stripes[i] not in first and i-start<64:
                if stripes[i]!=len(first):raise ValueError('Strip dictionary order')
                first[stripes[i]]=i
                i+=1
            result.append(0xc0+i-start-1)
        elif i and stripes[i]==stripes[i-1]:
            while i<len(stripes) and stripes[i]==stripes[start] and i-start<32:i+=1
            result.append(0xa0+i-start-1)
        else:
            # Index 159 can only occur at the last column, never as a reference.
            result.append(1+first[stripes[i]])
            i+=1
    result.append(0)
    if len(result)>255:raise ValueError('6502 strip cursor')
    return result


def native_tables(decks,tracks,music_base,db):
    from hud import field_hud
    src=source()
    inc="LAT_HEADER_SIZE = 55\nLAT_CODE_BANK = 36\n"
    for i,k in enumerate(("bank","lo","hi")):
        inc+=db('lat_heads_'+k,[p[i] for p,_ in decks])
    inc+=db('lat_vertical',[int(src.vertical(i)) for i in range(1,8)])
    inc+=db('lat_meter_row',field_hud()[1][1:25])
    # Nemesis 3 bar cells, three per slot: open (empty frame), marked (lit
    # box), full or locked (frame with the bowtie mark), full and marked.
    from gofer_gear import N3_FULL
    inc+=db('gofer_slot_cells',[0xfb,0xfc,0xfd,0xfe,0xff,0xff,0xfb,N3_FULL,0xfd,0xfe,0xff,0xff])
    tunes=[m['request'] for m in tracks]
    for tag,code in (('RADAR',0x2f),('END0',0x30),('END1',0x31)):
        inc+=f"LAT_MUSIC_{tag} = {music_base+tunes.index(code)}\n"
    rows=[src.music(i)['records'] for i in range(1,8)]
    assert all(len(r)==2 and r[1]['until_scroll']==65535 for r in rows)
    inc+=db('lat_track_lo',[r[0]['until_scroll']&255 for r in rows])+db('lat_track_hi',[r[0]['until_scroll']>>8 for r in rows])
    for i in range(2):
        inc+=db('lat_track_'+str(i),[music_base+tunes.index(r[i]['track']) for r in rows])
    from latis_art import sector_types
    g=src.game
    inc+=db('lat_early_limit',g.raw(0x7007,7))+db('lat_early_kind',g.raw(0x704e,7))
    inc+=f"LAT_GROUP_COUNT = {g(0x6fe4)}\nLAT_BURST_TIME = {src.rom[11*8192+(0xb53b&8191)]}\n"
    inc+=db('lat_early_even',[g(0x7040),g(0x703f)])+db('lat_early_odd',[g(0x7045),g(0x7044)])
    for name,k in [('life',1),('width',2),('height',3)]:
        inc+=db('lat_actor_'+name,[0]+[g(0x6c5d+7*t+k) for t in range(1,66)])
    inc+=db('lat_sectors_flat',[t for stage in range(1,8) for t in sector_types(src,stage)])
    inc+=db('lat_sector_offset',[12*i for i in range(7)])
    inc+=db('lat_wave_ports',g.raw(0x71a7,8))
    inc+=db('lat_sector_delay',[0,g(0x7174),24,g(0x736a),g(0x72f8),24,g(0x7312),g(0x72c2)+1,90,g(0x724c),24,g(0x7246)])
    roots=src.rom
    if roots[0x187a:0x187d]!=bytes.fromhex('21c558') or src.special(0xa677)!=0x21:
        raise ValueError("Salamander relic selector")
    slots=[n for n in range(4)]+[n for n in range(5,10)]
    pts=[src.special.word(0xa6fa+i*2) for i in range(9)]
    inc+=db('lat_hidden_seed',roots[0x18c5:0x18e9])
    inc+=db('lat_hidden_slots',slots)+db('lat_hidden_cross',src.special.raw(0xa70c,9))
    inc+=db('lat_hidden_lo',[s&255 for s in pts])+db('lat_hidden_hi',[s>>8 for s in pts])
    vectors=[]
    for v in range(16):
        native=(v&1)*8+(v&2)*2+(v&4)//2+(v&8)//8
        y,x=struct.unpack('<hh',src.gfx.raw(src.game.word(0x8455)+4*native,4))
        vectors.append((x,y))
    # Ship steps. The MSX vectors are separable: the horizontal step depends
    # only on the left/right pad bits and the vertical one only on up/down.
    # So the kernel reads one 32-entry ramp per axis, indexed by speed*4 and
    # the two pad bits of that axis (lat_move_pilot), instead of four
    # 128-entry tables. Every speed and pad pair is checked below.
    steps={}
    for k,axis in enumerate('xy'):
        full=[(v[k]*(1+src.game(0x8471)+level))&0xffff for level in range(8) for v in vectors]
        ramp=[full[level*16+(c if axis=='x' else c<<2)] for level in range(8) for c in range(4)]
        for level in range(8):
            for pad in range(16):
                c=pad&3 if axis=='x' else pad>>2&3
                if full[level*16+pad]!=ramp[level*4+c]:raise ValueError(("Ship step not separable",axis,level,pad))
        steps[axis]=ramp
    inc+=db('lat_mx_lo',[s&255 for s in steps['x']])+db('lat_mx_hi',[s>>8 for s in steps['x']])
    if steps['y']==steps['x']:inc+="lat_my_lo = lat_mx_lo\nlat_my_hi = lat_mx_hi\n"
    else:inc+=db('lat_my_lo',[s&255 for s in steps['y']])+db('lat_my_hi',[s>>8 for s in steps['y']])
    return inc


def fields(atlas,storage):
    decks={};source_rom=source()
    for stage in (7,6,5,3,2,4,1):
        decks[stage]=encode_field(terrain(source_rom,stage),atlas,storage)
    return [decks[s] for s in sorted(decks)]

def sequel_objects(image,labels,index=0):
    chr_at=16+image[4]*16384
    pos=16+3*8192+(labels['sequel_obj_registers']&8191)+4*index
    regs=image[pos:pos+4]
    return b''.join(image[chr_at+p*1024:chr_at+(p+1)*1024] for p in regs)
