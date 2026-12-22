"""Build the seventh outbound planet from the MSX cartridge, including its return signal."""
import struct
from collections import defaultdict

import numpy as np
from PIL import Image
from assets import RGB, packed_tile, sequel_readers
from asset_rom import sprite16, tms_pose
from asset_tile_layers import assemble, tile_image
from planet_colors import field_pages
from planet_one import Planet
from stage4 import descriptors, directory
from stage5 import pack_actors


def source(p):
    def rows(bank, vector, size):
        return list(p.records(bank, p.word(bank, vector + 2 * 7), size))
    events = rows(14, 0x9a67, 4)
    objects = rows(12, 0xba12, 3)
    concealed = list(p.records(15, 0xa0b7, 3))
    schedule = p.word(14, 0x99c7 + 14)
    return dict(events=events, sites=objects, caches=concealed,
                sectors=p.block(14, schedule, p.word(14, 0x99c7 + 16) - schedule),
                bounds=struct.unpack('<3H', p.block(1, 0x6986 + 42, 6)),
                damage=p.block(2, 0x84ca, 92))


def field(room, src):
    _, D, _, V = sequel_readers()
    grid = room['grid']
    changes = [(x,y,1,1,src['damage'][v-31]) for y,row in enumerate(grid)
               for x,v in enumerate(row) if 31 <= v < 123]
    lut, stats = field_pages(room, V.de_la_fase(7), V, D, changes,
                             lambda i,x,y: (changes[i][4],), single_bank=True)
    # Visually identical tiles may have different hit responses. Allocate a
    # separate name-table index for each material, retaining its exact CHR bits.
    patterns = bytearray(room['chr'])
    # Four rows make an MSX metatile. The same CHR index can safely carry
    # different material responses in different rows of that metatile.
    cases=defaultdict(lambda:defaultdict(set))
    used={lut[y//8][v] for y,row in enumerate(grid) for v in row}
    used.update(lut[y//8][d] for _,y,_,_,d in changes)
    def response(code,y):
        if not 31<=code<123:return 255
        dest=src['damage'][code-31]
        return lut[y//8][dest] | (128 if 9<=dest<room['collision_limit'] else 0)
    for y,row in enumerate(grid):
        for code in set(row):
            base=lut[y//8][code]
            value=response(code,y)
            cases[base][y&3].add(value)
            if value!=255:cases[value&127][y&3].add(255)
    free=iter(i for i in range(1,190) if i not in used)
    aliases={};tables=[bytearray([255]*190) for _ in range(4)]
    for base,lanes in sorted(cases.items()):
        slots=[base]+[next(free) for _ in range(max(map(len,lanes.values()))-1)]
        for idx in slots[1:]:patterns[idx*16:idx*16+16]=patterns[base*16:base*16+16]
        for lane,values in lanes.items():
            # The undamaged base index also names a previously hit tile.
            for idx,value in zip(slots,sorted(values,key=lambda v:(v!=255,v))):
                aliases[base,lane,value]=idx
                tables[lane][idx]=value
    columns=[]
    for x,column in enumerate(room['columns']):
        out=bytearray(column);solid=0
        for y,row in enumerate(grid):
            code=row[x]
            solid|=(9<=code<room['collision_limit'])<<y
            out[y]=aliases[out[y],y&3,response(code,y)]
        out[22:25]=solid.to_bytes(3,'little')
        columns.append(bytes(out))
    room.update(chr=bytes(patterns),columns=columns,end=room['end']+32)
    size=max(aliases.values())+1
    return {'p7_material'+str(i):bytes(values[:size]) for i,values in enumerate(tables)},stats


def actor_art(room, palette, objects, keep, p):
    _, D, _, V = sequel_readers()
    vram = V.de_la_fase(7)
    sprites = V.sprites_de_la_fase(7)
    images = []
    groups = {}
    def add(tag, image):
        # TMS ink 1 is black on the black field. Keep the visible silhouette.
        ink = np.array(image.convert('RGBA'))
        ink[:,:,3] = np.where(ink[:,:,:3].any(2),ink[:,:,3],0)
        im = Image.fromarray(ink)
        padded = Image.new('RGBA',((im.width+7)//8*8,(im.height+15)//16*16))
        padded.paste(im,(0,(padded.height-im.height)//2))
        if padded.getbbox() is None:
            raise ValueError(('Empty MSX sprite',tag))
        groups[tag] = len(images)
        images.append(padded)
    def spr(kind, pat):
        ink = p.block(0,0x4f45+7*kind+5,1)[0]&15
        return tms_pose([(0,0,sprite16(sprites,pat),ink)],D.PALETA)
    for pat in dict.fromkeys(p.block(2,0x9beb,6)):add('ORBIT_%02X'%pat,spr(13,pat))
    add('SEEK',spr(14,p.block(0,0x4f45+14*7+4,1)[0]))
    for name,code,w,h,row in [('CHARGE_R',0x3a,2,2,8),('CHARGE_L',0x39,2,2,8),
                              ('BLOCK',p.block(0,0x4f45+7*0x20+6,1)[0],4,2,4)]:
        a=p.word(8,0x9da5+2*code)
        cells=np.frombuffer(p.block(8,a,w*h),np.uint8).reshape(h,w)
        add(name,tile_image(vram,cells,row,D.PALETA,True))
    # The hidden type $2E turns into the red capsule ($29). This family
    # bypasses the generic character directory at p00:$520A.
    first=p.block(0,0x5265,1)[0]
    add('REWARD',tile_image(vram,np.arange(first,first+4).reshape(2,2),16,D.PALETA,True))
    groups['CACHE']=groups['REWARD']
    for name,form,w,h,row in [('PORT_A',16,4,5,4),('PORT_B',17,4,5,4),('PORT_C',18,4,5,4),
                              ('LOCK',19,4,4,8),('HATCH',29,4,3,17),('HATCH_C',30,4,3,2)]:
        a=p.word(15,0xb661+2*form)
        cells=np.frombuffer(p.block(15,a,w*h),np.uint8).reshape(h,w)
        add(name,tile_image(vram,cells,row,D.PALETA,True))
    add('PORT_SHOT',spr(0x22,p.block(0,0x4f45+7*0x22+4,1)[0]))
    first=p.block(3,0xb83c,1)[0]
    assert first==0x58
    for i in range(4):add('HATCH_SHIP'+str(i),spr(0x10,first+i*4))
    from g2_sprites import restyle_art
    tags = {i: t for t, i in groups.items()}
    images = [im for _, im in restyle_art([(f'MSX/07/{tags[i]}', im) for i, im in enumerate(images)],
                                         palette=bytes(palette), flips=True)]
    sheet, poses = pack_actors(room,palette,objects,keep,images,background_pairs=range(1,95))
    data = { 'p7_width':[im.width for im in images], 'p7_height':[im.height for im in images],
             'p7_orbit_pose':[groups['ORBIT_%02X'%v] for v in p.block(2,0x9beb,6)]}
    silhouettes=[]
    for im in images:
        pixels=np.asarray(im)[:,:,3]!=0
        silhouettes.append(np.packbits(pixels,axis=1,bitorder='little').T.tobytes())
    return sheet,poses,groups,data,silhouettes


def battle(p,room):
    B,D,_,V=sequel_readers()
    v=V.de_la_fase(7)
    window=B.Ventana((13,14,15))
    V.lista_caracteres(v,window,0x556f)
    V.copias(v,window,0x559a,True)
    def form(n):
        ptr=p.word(9,0xbb01+n*2)
        h,w=p.block(9,ptr,2)
        return np.frombuffer(p.block(9,ptr+2,h*w),np.uint8).reshape(h,w)
    desc=p.block(11,0xae58,10)
    dy=p.block(11,0xae89,1)[0]
    dx2,dx=p.block(11,0xae8b,2)
    first,step=p.block(11,0xae91,2)
    hp=p.block(11,0xae4c,1)[0]
    assert (dy,dx,dx2,first,step,hp)==(56,24,24,9,8,55)
    body=form(desc[7])
    levels=[]
    for n in range(hp//step+1):
        cells,_=assemble([(0,0,body),(dx//8,dy//8,form(first+n)),((dx+dx2)//8,dy//8,form(desc[9]))])
        levels.append(np.asarray(tile_image(v,cells,8,D.PALETA,True).convert('RGB')))
    frames=np.stack(levels)
    from itertools import combinations
    inks,weights=np.unique(frames.reshape(-1,3),axis=0,return_counts=True)
    valid=inks.any(1);inks=inks[valid].astype(np.int32);weights=weights[valid]
    legal=np.array([i for i in range(64) if i%16<13 and i%16!=13])
    costs=(((inks[:,None]-RGB[legal].astype(np.int32))**2)*[3,5,2]).sum(2)
    trials=np.array(list(combinations(sorted(set(costs.argmin(1))),3)))
    best=trials[(costs[:,trials].min(2)*weights[:,None]).sum(0).argmin()]
    pal=legal[best];pens=np.zeros(frames.shape[:-1],np.uint8)
    for color,c in zip(inks,costs[:,best].argmin(1)):
        pens[(frames==color).all(-1)] = c+1
    assert np.array_equal(pens!=0,frames.any(-1))
    # Keep the actual star glyphs in place on the stationary frame where the
    # boss enters. No blank frame or nametable reset is needed.
    page=bytearray(3072)
    stars={room['columns'][x][y] for x in range(room['width']-32,room['width']) for y in range(22)}
    patterns={}
    for i in sorted(stars):
        bits=room['chr'][16*i:16*i+16]
        page[16*i:16*i+16]=bits
        patterns.setdefault(bits,i)
    slots=iter(n for n in range(190) if n not in stars)
    tilemap=np.zeros((len(pens),16,16),np.uint8)
    for k,y,x in np.ndindex(tilemap.shape):
        bits=packed_tile(pens[k,8*y:8*y+8,8*x:8*x+8])
        if bits not in patterns:
            j=next(slots);page[j*16:j*16+16]=bits;patterns[bits]=j
        tilemap[k,y,x]=patterns[bits]
    patch=tilemap[:,dy//8:dy//8+2,dx//8:dx//8+3].copy()
    tilemap[:,dy//8:dy//8+2,dx//8:dx//8+3]=patch[0]
    assert (tilemap==tilemap[0]).all()
    sky=[next(((y,room['columns'][x][y]) for y in range(22) if room['columns'][x][y]),(255,0))
         for x in range(room['width']-32,room['width'])]
    # p00:$4B8E selects the last 'width' tiles of each of four 15-wide
    # rows. Its mouth, body and tip all come from this dedicated table.
    ray=p.block(0,0x4be8,4*15)
    spent=form(p.block(11,0xa945,1)[0]).flatten().tobytes()
    glyphs=[]
    for i,code in enumerate(ray+spent):
        row=8+(i//15 if i<len(ray) else 7+(i-len(ray))//3)
        picture=np.asarray(tile_image(v,np.array([[code]],np.uint8),row,D.PALETA,True).convert('RGB'),np.int32)
        err=(((picture[:,:,None]-RGB[pal].astype(np.int32))**2)*[3,5,2]).sum(-1)
        bits=packed_tile(np.where(picture.any(-1),1+err.argmin(2),0))
        if bits not in patterns:
            j=next(slots);page[j*16:j*16+16]=bits;patterns[bits]=j
        glyphs.append(patterns[bits])
    beam=glyphs[:len(ray)]
    end=max(patterns.values())+1
    data=dict(p7_beam_tiles=beam,p7_broken_core=glyphs[len(ray):],p7_hull_bits=bytes(a|b for i in range(end) for a,b in zip(page[i*16:i*16+8],page[i*16+8:i*16+16])),
              p7_hull=tilemap[0].tobytes(),p7_barriers=patch.tobytes(),p7_boss_palette=bytes([15,*pal])*3,
              p7_star_row=[y for y,t in sky],p7_star_tile=[t for y,t in sky],p7_descriptor=desc)
    lanes=bytearray();offsets=[]
    for row in range(22):
        offsets.append(len(lanes))
        for x,(y,tile) in enumerate(sky):
            if y==row:lanes.extend((x,tile))
        lanes.append(255)
    data.update(p7_sky_lanes=lanes,p7_sky_offsets=offsets)
    return bytes(page),data


def compile_seven(room, objects, keep, palette, db):
    p=Planet()
    src=source(p)
    tables,stats=field(room,src)
    boss, boss_tables=battle(p,room)
    sheet,poses,groups,art,masks=actor_art(room,palette,objects,keep,p)
    assert len(src['events'])==20 and len(src['sites'])==7 and len(src['caches'])==11
    names={14:47,0x1b:48,0x20:49}
    events=[(a+256*(b&3),names[c&63],b>>2,y,c>>6) for a,b,c,y in src['events']]
    for a,b,c in src['sites']:
        events.append((a+256*(b&7),{5:50,6:51,10:52}[c&31],c>>5,b&248,0))
    for k,a,b in src['caches']:
        assert k==0
        events.append((a+256*(b&7),53,1,b&248,0))
    events.sort(key=lambda t:t[0])
    for i,name in enumerate(('x','type','side','y','drop')):
        tables['p7_ev_'+name]=[v[i]&255 for v in events]
    tables['p7_ev_hi']=[v[0]>>8 for v in events]
    tables['p7_sectors']=src['sectors']
    tables.update(art,**boss_tables)
    for key,base in (('goal',0x7480),('screen',0x7800)):
        for tag,shift in (('lo',0),('hi',8)):
            tables['p7_'+key+'_'+tag]=[((base+32*y)>>shift)&255 for y in range(22)]
    unique={m:'p7_ink_'+str(i) for i,m in enumerate(dict.fromkeys(masks))}
    asm=''.join(db(k,v) for k,v in tables.items())+descriptors('p7_shape',poses,db)
    asm+=''.join(db(k,m) for m,k in unique.items())+directory('p7_masks',[unique[m] for m in masks])
    asm+=''.join(f'P7_ART_{k} = {i}\n' for k,i in groups.items())
    asm+=directory('p7_material_row',['p7_material'+str(i) for i in range(4)])
    asm+=f'P7_MATERIALS = {len(tables["p7_material0"])}\n'
    asm+=f'P7_EVENTS = {len(events)}\nP7_STOP = {src["bounds"][2]}\nP7_OPEN_END = {p.block(1,0x6ec1+7,1)[0]}\n'
    room['checkpoint']=p.word(1,0x694a+14)-31
    reserved={i:objects[32*i:32*i+32] for i in keep|set(range(96,128))}
    return asm,sheet,boss,dict(tables=tables,source=p.cart['sha256'],art=stats,poses=poses,masks=masks,
                               reserved=reserved)


def verify_seven(rom, labels, room, proof):
    """Decode the published bank layout, nametables, metasprites and boss states."""
    from flight_combat import opaque
    from packed_fields import cartridge_column
    from planet_one import drawings
    def read(bank, address, length):
        if isinstance(address,str):address=labels[address]
        i=16+bank*8192+(address&8191)
        return rom[i:i+length]
    def value(bank, label, index=0):
        return read(bank,labels[label]+index,1)[0]
    def pointer(bank,name,i):
        return value(bank,name+'_lo',i)+256*value(bank,name+'_hi',i)
    def obj_parts(bank,addr):
        return list(struct.iter_unpack('<bBBb',read(bank,addr+1,4*read(bank,addr,1)[0])))
    def chr_page(i):
        at=16+rom[4]*16384+i*1024
        return rom[at:at+1024]
    assert rom[:4]==b'NES\x1a' and (rom[6]>>4|rom[7]&240)==85 and rom[4:6]==bytes((32,32))
    assert len(rom)==16+512*1024+256*1024
    for name,data in proof['tables'].items():
        if read(38,name,len(data))!=bytes(data):raise ValueError(('Seventh planet PRG readback',name))
    p=Planet();_,D,_,V=sequel_readers()
    src=source(p);base=src['bounds'][0]
    field=D.filas_del_mapa(7);vr=V.de_la_fase(7)
    assert room['width']==768 and room['end']==src['bounds'][2]+32==767
    assert list(src['sectors'])==list(read(38,'p7_sectors',24))
    assert len(room['mounts'])==80 and len(src['sites'])==7 and len(src['events'])==20 and len(src['caches'])==11
    raw_mounts=b''.join(p.records(14,p.word(14,0x9554+14),3))
    assert read(39,'cr_mount7',len(raw_mounts)+2)==raw_mounts+b'\xff\xff'
    assert value(3,'end_lo',26)+256*value(3,'end_hi',26)==767
    assert value(3,'exit_normal',26)==23 and value(3,'return_exit',23-12)==21
    assert len(field[0])==640
    bank=value(3,'room_sequence_bank',26)
    seq=pointer(3,'room_sequence',26)
    tail=value(3,'room_tail',26)
    bg=b''.join(chr_page(i) for i in (value(3,'room_chr',26),tail+1,tail+2,value(3,'room_field_last',26)))
    obj=b''.join(chr_page(i) for i in read(3,labels['p4_obj_pages']+16,4))
    # Includes the Life Force pilots, their weapons, the ten Gradius II
    # turret angles, the three shared flight formations and Gradius explosions.
    for pair,bits in proof['reserved'].items():
        assert obj[32*pair:32*pair+32]==bits,('Protected flight sprite pair',pair)
    def alpha(raw,t):
        pic=raw[16*t:16*t+16]
        return bytes(a|b for a,b in zip(pic[:8],pic[8:]))
    from functools import lru_cache
    @lru_cache(None)
    def source_mask(row,code):
        a=(row//8)*2048+code*8
        ink=np.asarray(vr[V.COLORES+a:V.COLORES+a+8],np.uint8)[:,None]
        dots=np.unpackbits(np.asarray(vr[V.DIBUJOS+a:V.DIBUJOS+a+8],np.uint8)).reshape(8,8)
        return np.packbits(np.where(dots,ink>>4,ink&15)>1,axis=1).tobytes()
    mutable=0
    stars=p.block(0,0x49e8,32)
    for x in range(768):
        col=cartridge_column(read,bank,seq,x)
        assert col==room['columns'][x]
        solid=int.from_bytes(col[22:25],'little')
        for y,t in enumerate(col[:22]):
            code=field[y][x-base] if base<=x<736 else (254+(stars[x%32]&1) if y+1==stars[x%32] else 0)
            assert alpha(bg,t)==source_mask(y,code),(x,y,code,t)
            assert bool(solid&(1<<y))==(9<=code<room['collision_limit'])
            table='p7_material'+str(y&3)
            target=value(38,table,t)
            if 31<=code<123:
                raw=src['damage'][code-31]
                assert target!=255 and alpha(bg,target&127)==source_mask(y,raw)
                assert bool(target&128)==(9<=raw<room['collision_limit'])
                assert value(38,table,target&127)==255
                mutable+=1
            else:assert target==255
    def silhouette(parts):
        return opaque([r for r in parts if r[1]&1],obj)|opaque([r for r in parts if not r[1]&1],bg)
    for i,raw in enumerate(proof['masks']):
        addr=pointer(38,'p7_shape',i);parts=obj_parts(38,addr)
        assert tuple(map(tuple,parts))==tuple(map(tuple,proof['poses'][i]))
        w=value(38,'p7_width',i);h=value(38,'p7_height',i)
        raster=np.zeros((h,w),np.uint8)
        for x,y in silhouette(parts):raster[y+h//2,x+w//2]=1
        assert np.packbits(raster,axis=1,bitorder='little').T.tobytes()==raw==read(38,pointer(38,'p7_masks',i),len(raw))
    equivalent=[]
    for i,(name,image) in enumerate(drawings(p)[:18]):
        y,x=np.nonzero(np.asarray(image)[:,:,3])
        assert silhouette(obj_parts(58,pointer(58,'n2_shapes',i)))==set(zip(x-image.width//2,y-image.height//2)),name
        equivalent.append(name)
    boss,rebuilt=battle(p,room)
    boss_chr=b''.join(chr_page(i) for i in read(38,'p7_boss_pages',3))
    for t in set(rebuilt['p7_hull']+rebuilt['p7_barriers']+bytes(rebuilt['p7_beam_tiles'])+bytes(rebuilt['p7_broken_core'])+bytes(rebuilt['p7_star_tile'])):
        assert boss_chr[16*t:16*t+16]==boss[16*t:16*t+16]
    assert read(38,'p7_hull',256)==rebuilt['p7_hull'] and read(38,'p7_barriers',42)==rebuilt['p7_barriers']
    # Decode the final nametable and CHR back to an opacity mask for every
    # barrier state. No source-side NES tile indices enter this comparison.
    B,_,_,_=sequel_readers()
    boss_vram=V.de_la_fase(7);window=B.Ventana((13,14,15))
    V.lista_caracteres(boss_vram,window,0x556f);V.copias(boss_vram,window,0x559a,True)
    def form(n):
        origin=p.word(9,0xbb01+2*n);h,w=p.block(9,origin,2)
        return np.frombuffer(p.block(9,origin+2,h*w),np.uint8).reshape(h,w)
    def check_cells(encoded,cells,row):
        expected=np.asarray(tile_image(boss_vram,cells,row,D.PALETA,True).convert('RGB')).any(2)
        h,w=cells.shape
        decoded=np.stack([np.unpackbits(np.frombuffer(alpha(boss_chr,int(t)),np.uint8)).reshape(8,8)
                          for t in encoded.flat]).reshape(h,w,8,8).transpose(0,2,1,3).reshape(h*8,w*8)
        assert np.array_equal(decoded,expected)
        return decoded
    layout=np.frombuffer(read(38,'p7_hull',256),np.uint8).reshape(16,16).copy()
    barriers=np.frombuffer(read(38,'p7_barriers',42),np.uint8).reshape(7,2,3)
    for level in range(7):
        layout[7:9,3:6]=barriers[level]
        cells,_=assemble([(0,0,form(18)),(3,7,form(9+level)),(6,7,form(20))])
        mask=check_cells(layout,cells,8)
        # There is a horizontal firing line from the left edge to the core.
        assert any(not line[:24].any() for line in mask[56:72])
    ray=np.frombuffer(p.block(0,0x4be8,60),np.uint8).reshape(4,15)
    beam=np.frombuffer(read(38,'p7_beam_tiles',60),np.uint8).reshape(4,15)
    for width in range(1,16):check_cells(beam[:,-width:],ray[:,-width:],8)
    burnt=np.frombuffer(read(38,'p7_broken_core',6),np.uint8).reshape(2,3)
    check_cells(burnt,form(21),15)
    assert boss_chr[190*16:192*16]==bg[190*16:192*16]
    for idx,fn in enumerate(('tick','reset','hit','column','flush','actor','draw','mask','edge','end','gun','wall')):
        assert pointer(38,'p7_methods',idx)==labels['p7_'+fn]
    return dict(msx=proof['source'],columns=768,authored_map_columns=640,sectors=len(src['sectors']),
                mounts=80,authored_actors=20,character_objects=7,hidden_capsules=11,
                damageable_cells=mutable,gradius_ii_poses=equivalent,stage_poses=len(proof['poses']),
                initial_boss_counter=55,hits_to_defeat=56,language_scripts=['return_en','return_jp'],campaign_destination=6)
