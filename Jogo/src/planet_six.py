"""Cartridge tables for Nemesis 2's living crystal field and its two branch areas."""
import struct

import numpy as np
from PIL import Image
from assets import RGB, compose, sequel_readers, tiles_nes
from asset_rom import sprite16, tms_pose
from enemy_art import book, native_records, verified_picture, video
from planet_colors import field_pages
from planet_one import Planet
from stage4 import descriptors, directory
from stage5 import pack_actors


def crystal_patterns(p,room,lookup,vr,V,db):
    from assets import packed_tile
    near=bytearray(room['chr'])
    far=near[:2048]+bytearray(room['planet_upper'])+near[3072:]
    index={bytes(near[i*16:i*16+16]):i for i in range(190) if near[i*16:i*16+16]==far[i*16:i*16+16]}
    free=[i for i in range(1,190) if not any(near[i*16:i*16+16]+far[i*16:i*16+16])]
    free.extend((192,193,194,195))
    count=p.block(9,0xb979,1)[0]
    groups=[];tiles=[];base=[None]*6
    for i in range(count):
        code,third,*drawing=p.block(9,0xb97a+10*i,10)
        band=0 if third==1 else 1
        group=3*band+code-192
        assert third in (1,6) and 0<=group<6
        tile=lookup[band][code];base[group]=tile
        off=code*8+band*2048
        ink=np.array(vr[V.COLORES+off:V.COLORES+off+8],np.uint8)[:,None]
        src=np.unpackbits(np.array(vr[V.DIBUJOS+off:V.DIBUJOS+off+8],np.uint8)).reshape(8,8)
        dst=np.unpackbits(np.frombuffer(near[tile*16:tile*16+16],np.uint8)).reshape(2,8,8)
        native=np.where(src,ink>>4,ink&15)
        colors=(dst[0]+2*dst[1]);pens=np.zeros(16,np.uint8)
        for c in np.unique(native):
            values=np.unique(colors[native==c]);assert len(values)==1
            pens[c]=values[0]
        dots=np.unpackbits(np.array(drawing,np.uint8)).reshape(8,8)
        bits=packed_tile(pens[np.where(dots,ink>>4,ink&15)])
        if bits not in index:
            if not free:raise ValueError("Crystal animation tile budget")
            n=free.pop(0);index[bits]=n
            near[16*n:16*n+16]=bits;far[16*n:16*n+16]=bits
        groups.append(group);tiles.append(index[bits])
    room['chr']=bytes(near);room['planet_upper']=bytes(far[2048:3072])
    tables=dict(cr_anim_base=base,cr_anim_ids=groups,cr_anim_tiles=tiles)
    buckets={};dirs=[]
    for group in range(6):
        for sector in range(16):
            cells=bytes(v for x in range(sector*32,min(room['width'],(sector+1)*32))
                        for y,row in enumerate(room['grid']) if row[x]==192+group%3 and (y>=8)==(group>=3)
                        for v in (x&63,y))+b'\xff'
            dirs.append(buckets.setdefault(cells,'cr_cells'+str(len(buckets))))
    for b,k in buckets.items():tables[k]=b
    return tables,directory('cr_anim_lanes',dirs)


def compile_crystals(worlds,objects,protected,palette,db):
    p=Planet()
    _,D,_,V=sequel_readers()
    room=worlds[0]
    placements=list(p.records(12,p.word(12,0xba12+2*6),3))
    growth=[(a+256*(b&7),c>>5) for a,b,c in placements if c&31==12]
    ports=[(a+256*(b&7),b>>3,c>>5) for a,b,c in placements if c&31==4]
    forms=p.block(1,0x7417,16)
    targets=list(struct.iter_unpack('8B',p.block(1,0x730e,16)))
    cells=[(x,0,16,21,0) for x,_ in growth]
    # The map reader measures the screen from the leftmost visible column.
    # Target coordinates are the top-left pixel of the 2x2 name-table patch.
    coords=[(room['end']-31+(t[2]//8),t[1]//8) for t in targets]
    cells.extend((x,y,2,2,0) for x,y in coords)
    def variants(i,x,y):
        if i<len(growth):return (0x67,0x69)
        return forms[2*y+x::4]
    lookup,stats=field_pages(room,V.de_la_fase(6),V,D,cells,variants)
    anim,lanes=crystal_patterns(p,room,lookup,V.de_la_fase(6),V,db)
    prize_codes=p.block(8,p.word(8,0x9da5+2*0x38),4)
    prize_tiles=[]
    for r in worlds[1:]:
        st=r['native_stage']
        if st in (10,11):
            records=list(p.records(15,0xa14d if st==10 else 0xa1e0,3))
            sites=[(lo+256*(b&7),b>>3,2,2,k) for k,lo,b in records]
            look,_=field_pages(r,V.de_la_fase(st),V,D,sites,lambda i,x,y:(prize_codes[2*y+x],0),single_bank=True)
            prize_tiles.extend(look[b][c] for b in range(3) for c in prize_codes)
        else:assert st==7  # The stronghold builds its own material lookup.
    masks=[bytes(3)];tables=anim
    for r in worlds:
        stage=r['native_stage']
        r['checkpoint']=max(0,p.word(1,0x694a+stage*2)-31)
        mutable={6:set(range(0x67,0x6b)),10:{0xa0},11:{0xa0},7:set()}[stage]
        changed=[]
        for x,col in enumerate(r['columns']):
            mask=sum((r['grid'][y][x] in mutable)<<y for y in range(22)).to_bytes(3,'little')
            if mask not in masks:masks.append(mask)
            # Raw collisions on the introduction to stage 7 use a lower bound of 9.
            solid=sum((int(stage!=7 or c>=9) and 0<c<r['collision_limit'])<<y for y,c in enumerate(line[x] for line in r['grid']))
            changed.append(col[:22]+solid.to_bytes(3,'little')+col[25:31]+bytes([masks.index(mask)]))
        r['columns']=changed
        # The P6 bank has independent cursors so the earlier one-byte mount index stays valid.
        data=[(a['trigger_scroll_column'],a['flag']) for a in r['mounts']]
        raw=list(p.records(14,p.word(14,0x9554+2*stage),3))
        assert [(p0+256*p1,f) for p0,p1,f in raw]==data
        tables['cr_mount'+str(stage)]=b''.join(raw)+b'\xff\xff'
    tables.update(cr_prize_tiles=prize_tiles,cr_gun_delay=p.block(1,0x66c0,16),cr_points=[int(f'{p.word(2,0x9026+i*2):x}') for i in range(7)],cr_sectors=p.block(14,p.word(14,0x99c7+12),16),
        cr_mask0=[v[0] for v in masks],cr_mask1=[v[1] for v in masks],cr_mask2=[v[2] for v in masks],
        cr_growth=[x for x,_ in growth],cr_port_col=[x&255 for x,_,_ in ports],
        cr_port_y=[32+y*8 for _,y,_ in ports],cr_port_side=[k for _,_,k in ports],
        cr_bricks=[lookup[band][c] for band in range(3) for c in (0x67,0x69)],
        cr_growth_bits=b''.join(p.block(11,p.word(11,0xa566+2*k),44) for _,k in growth),
        cr_reactors=b''.join(bytes(t) for t in targets),cr_bolts=p.block(1,0x73b8,32),
        cr_muzzles=p.block(1,0x73d8,8),cr_fan=p.block(3,0xbc5d,6),cr_split_y=p.block(1,0x70c6,8),
        cr_reactor_tiles=[lookup[(y+j//2)//8][forms[f*4+j]] for x,y in coords for f in range(4) for j in range(4)])
    # Type 0B takes a random initial counter on allocation ($4DA9).
    # Its return-only routine $A711 leaves that byte at zero after firing.
    tables.update(cr_seek_poses=[20+(v-0xa4)//4 for v in p.block(2,0x9b98,7)],
                  cr_open_delay=p.block(0,0x4ea4,16),
                  cr_aim_angles=p.block(2,0x94d9,256),cr_aim_sine=p.block(2,0x95d9,64))
    for axis,addr in (('x',0x4cf6),('y',0x4cd6)):
        for label,shift in (('lo',0),('hi',8)):
            tables['cr_dir_'+axis+label]=[(p.word(0,addr+2*i)*speed>>shift)&255 for speed in (1,2) for i in range(16)]
    for stage,at in ((10,0xa14d),(11,0xa1e0)):
        raw=list(p.records(15,at,3))
        tables['cr_prize'+str(stage)]=b''.join(raw)+b'\xff\xff'
    room['checkpoint']=p.word(1,0x6956)-31
    vr=V.sprites_de_la_fase(6)
    pictures=[];ids=[]
    def add(kind,patterns):
        color=p.block(0,0x4f45+kind*7+5,1)[0]&15
        for pattern in patterns:
            pictures.append(tms_pose([(0,0,sprite16(vr,pattern),color)],D.PALETA))
            ids.append((kind,pattern))
    add(0x16,[0xdc,0xe0,0xe4])
    add(8,range(0xb4,0xdc,4))
    add(0x1f,range(0x74,0x8c,4))
    item=next(v for k,v in native_records().items() if k.endswith('/fase-1-ficha-8a'))
    src=item['source'];raw=book().raw
    assert 16+3*16384+(int.from_bytes(raw[src['pointer_table_entry']:src['pointer_table_entry']+2],'little')&16383)==src['file_offset']
    rec=raw[src['file_offset']:src['file_offset']+3]
    assert rec==bytes([253,0x38,0])
    chr_,pal=video(1,0)
    shot=verified_picture(item,compose([[-8,rec[1],rec[2],-4]],tiles_nes(chr_),pal[16:],RGB))
    canvas=Image.new('RGBA',(16,16));canvas.paste(shot,((16-shot.width)//2,(16-shot.height)//2))
    pictures.append(canvas)
    from g2_sprites import restyle_art
    keys=[f'MSX/06/{k:02x}/{pat:02x}' for k,pat in ids]+['nes-gradius2/fase-1-ficha-8a']
    pictures=[im for _,im in restyle_art(list(zip(keys,pictures)),palette=bytes(palette),flips=True)]
    sheet,poses=pack_actors(room,palette,objects,protected,pictures,background_pairs=[*range(96,112),*range(117,128)])
    room['cr_fourth']=room['chr'][3072:];room['chr']=room['chr'][:3072]+bytes(1024)
    masks_=[np.packbits(np.asarray(im)[:,:,3]>0,axis=1,bitorder='little').T.tobytes() for im in pictures]
    unique={m:'cr_shape_mask'+str(i) for i,m in enumerate(dict.fromkeys(masks_))}
    byte=lambda bank,at:p.block(bank,at,1)[0]
    constants=dict(CR_RETURN_STEP=p.word(1,0x7c76),CR_HOME_X=8+byte(10,0xbac2),
        CR_HOME_Y=40+byte(10,0xbab7),CR_RETRY_X=8+byte(1,0x6968),CR_RETRY_Y=40+byte(1,0x6966),
        CR_AIM_BASE=byte(2,0x9398),CR_AIM_MAX=byte(2,0x939a),
        CR_PAIR_WAIT=byte(1,0x7190),CR_PAIR_LOW=byte(1,0x7192)+40,CR_PAIR_HIGH=byte(1,0x7198)+40,
        CR_SPLIT_FAST=byte(1,0x70d9),CR_SPLIT_WAIT=byte(1,0x70dd),CR_SPLIT_RANK=byte(1,0x70d7))
    assert tuple(constants.values())==(128,56,112,88,114,80,96,80,88,152,64,80,6)
    constants.update(CR_CORE_SWITCH_X=8+byte(1,0x733c),CR_CORE_SWITCH_Y=40+byte(1,0x738b),
                     CR_CORE_NOZZLE_X=8+byte(1,0x738e),CR_CORE_HIGH_Y=40+byte(1,0x738d),
                     CR_CORE_LOW_Y=40+byte(1,0x7392),CR_COLLAPSE_WAIT=byte(1,0x73b1))
    data=''.join(f'{key} = {value}\n' for key,value in constants.items())
    data+=lanes+''.join(db(k,v) for k,v in tables.items())+descriptors('cr_shape',poses,db)
    data+=''.join(db(n,m) for m,n in unique.items())+directory('cr_masks',[unique[m] for m in masks_])
    proof=dict(tables=tables,stats=stats,poses=poses,masks=masks_,origins=ids,bolt=item['id'],digest=p.cart['sha256'])
    return data,proof,sheet


def verify_crystals(rom,labels,rooms,proof):
    from flight_combat import opaque
    from packed_fields import cartridge_column
    def read(bank,pc,n):
        at=16+bank*8192+(pc&8191)
        return rom[at:at+n]
    def val(bank,name,i=0):
        return read(bank,labels[name]+i,1)[0]
    for name,values in proof['tables'].items():
        if read(39,labels[name],len(values))!=bytes(values):raise ValueError(name)
    start=16+rom[4]*16384
    def page(q):
        return rom[start+1024*q:start+1024*(q+1)]
    def background(i):
        a=val(3,'room_tail',i)
        return b''.join(page(q) for q in (val(3,'room_chr',i),a+1,a+2,val(3,'room_field_last',i)))
    objects=b''.join(page(q) for q in read(3,labels['p4_obj_pages']+12,4))
    bg=background(23)
    for i,bits in enumerate(proof['masks']):
        addr=val(39,'cr_shape_lo',i)+256*val(39,'cr_shape_hi',i)
        count=read(39,addr,1)[0]
        parts=list(struct.iter_unpack('<bBBb',read(39,addr+1,4*count)))
        raster=np.zeros((16,16),np.uint8)
        pixels=opaque([s for s in parts if s[1]&1],objects)|opaque([s for s in parts if not s[1]&1],bg)
        for x,y in pixels:raster[y+8,x+8]=1
        assert np.packbits(raster,axis=1,bitorder='little').T.tobytes()==bits
        mask=val(39,'cr_masks_lo',i)+256*val(39,'cr_masks_hi',i)
        assert read(39,mask,32)==bits
    p=Planet()
    _,D,_,V=sequel_readers()
    from functools import lru_cache
    @lru_cache(None)
    def opaque_source(stage,band,tile):
        v=vrams[stage];offset=band*2048+tile*8
        ink=np.array(v[V.COLORES+offset:V.COLORES+offset+8],np.uint8)[:,None]
        pix=np.unpackbits(np.array(v[V.DIBUJOS+offset:V.DIBUJOS+offset+8],np.uint8)).reshape(8,8)
        return np.packbits(np.where(pix,ink>>4,ink&15)>1,axis=1).tobytes()
    vrams={r['native_stage']:V.de_la_fase(r['native_stage']) for r in rooms}
    def pattern_mask(sheet,tile):
        pair=sheet[16*tile:16*tile+16]
        return bytes(a|b for a,b in zip(pair[:8],pair[8:]))
    stage_checks=[]
    for j,r in enumerate(rooms):
        i=23+j
        assert val(3,'exit_normal',i)==(26 if j<3 else 255)
        if j<2:assert val(3,'exit_bonus',i)==24+j
        bank=val(3,'room_sequence_bank',i);addr=val(3,'room_sequence_lo',i)+256*val(3,'room_sequence_hi',i)
        near=background(i);far=near[:2048]+page(proof['upper'])+near[3072:] if j==0 else near
        rasters=[[pattern_mask(sheet,t) for t in range(256)] for sheet in (near,far)]
        mutable=0
        for x in range(r['width']):
            col=cartridge_column(read,bank,addr,x);idx=col[31]
            bits=sum(val(39,'cr_mask'+str(n),idx)<<(8*n) for n in range(3))
            assert col==r['columns'][x]
            for y in range(22):
                original=r['grid'][y][x]
                if x<r['planet_split']+33:
                    assert rasters[0][col[y]]==opaque_source(r['native_stage'],y//8,original),(i,x,y,'near')
                if x>=r['planet_split']:
                    assert rasters[1][col[y]]==opaque_source(r['native_stage'],y//8,original),(i,x,y,'far')
                want=original in ({103,104,105,106} if j==0 else ({160} if j in (1,2) else set()))
                assert bool(bits&(1<<y))==want
                mutable+=want
        stage_checks.append(dict(stage=r['native_stage'],columns=r['width'],mounts=len(r['mounts']),destructible=mutable))
    assert p.block(3,0xbf84,2)==read(61,labels['cr_gate_lo'],1)+read(61,labels['cr_gate_hi'],1)
    assert [val(3,'bonus_end_lo',j)+256*val(3,'bonus_end_hi',j) for j in (23,24)]==[p.word(3,0xbfd7),p.word(3,0xbfd2)]
    for k,method in enumerate(('cr_tick','cr_reset','cr_hit','cr_column','cr_flush','cr_actor','cr_draw','cr_mask','cr_edge','cr_end','cr_gun')):
        assert val(39,'cr_method_lo',k)+256*val(39,'cr_method_hi',k)==labels[method]
    assert [s['destructible'] for s in stage_checks]==[795,1464,848]
    return dict(msx=proof['digest'],worlds=stage_checks,sectors=list(proof['tables']['cr_sectors']),art=proof['stats'],
                animated_pattern_updates=len(proof['tables']['cr_anim_ids']),reconstructed_poses=len(proof['poses']),gradius_ii_bolt=proof['bolt'],reactor_hp=[48,48])


def dissolution():
    """Reapply the p11:$A2A2 sequence to the terminal SCREEN 2 field."""
    p=Planet()
    _,D,_,V=sequel_readers()
    vr=bytearray(V.de_la_fase(6))
    grid=[list(line[-32:]) for line in D.filas_del_mapa(6)]
    for _,y,x,*_ in struct.iter_unpack('8B',p.block(1,0x730e,16)):
        for j in range(4):grid[y//8+j//2][x//8+j%2]=0
    # The first pass visits all four sectors in one update. The second pass
    # returns after each sector and rotates E three places per pattern byte.
    bounds=((31,64),(64,128),(128,192),(192,199))
    def mask_page(layer,lo,hi,mask,rotate):
        for band in range(3):
            ink=mask
            for j in range(lo*8,hi*8):
                addr=layer+2048*band+j
                vr[addr]&=ink
                if rotate:ink=((ink>>3)|(ink<<5))&255
    for lo,hi in bounds:mask_page(V.COLORES,lo,hi,0xf0,False)
    images=[]
    def emit(im,t=1):
        if images and images[-1][0].tobytes()==im.tobytes():
            images[-1]=(im,images[-1][1]+t)
        else:images.append((im,t))
    emit(D.pinta(grid,vr))
    mask=0xfe
    for _ in range(8):
        for lo,hi in bounds:
            mask_page(V.DIBUJOS,lo,hi,mask,True)
            emit(D.pinta(grid,vr))
        mask=(mask<<1)&255
    emit(Image.new('RGB',(256,176)),p.block(11,0xa33f,1)[0])
    return images


def cinematic_panels(images):
    """Adapt the original progressive bit masks to one resident NES CHR deck.

    Keep one attribute map and palette throughout. A weighted farthest-first
    palette of physical tiles minimizes contour errors when the 8-bit PPU
    cannot hold another source drawing. Every cartridge update is represented.
    """
    from collections import Counter
    from assets import encode_background,packed_tile
    surfaces=[]
    for im,_ in images:
        pic=Image.new('RGB',(256,240))
        pic.paste(im.convert('RGB'),(0,32))
        surfaces.append(pic)
    _,attrs,_,pal=encode_background(surfaces[0])
    colors=RGB[np.array(list(pal))].astype(np.int32).reshape(4,4,3)
    field=attrs.repeat(16,axis=0).repeat(16,axis=1)
    g=np.zeros((16,16),np.uint8);g[:15]=attrs
    attr=(g[::2,::2]+4*g[::2,1::2]+16*g[1::2,::2]+64*g[1::2,1::2]).tobytes()
    weights=Counter();frames=[]
    for pic in surfaces:
        a=np.asarray(pic,dtype=np.int32)
        error=(((a[:,:,None,:]-colors[field])**2)*[3,5,2]).sum(3)
        # Preserve every opaque pixel before CHR quantization.
        pix=np.where(a.any(2),1+error[:,:,1:].argmin(2),0).astype(np.uint8)
        cells=pix.reshape(30,8,32,8).transpose(0,2,1,3).reshape(-1,64)
        keys=[t.tobytes() for t in cells]
        weights.update(keys);frames.append(keys)
    words=list(weights);source=np.frombuffer(b''.join(words),np.uint8).reshape(-1,64)
    freq=np.sqrt(np.fromiter(weights.values(),dtype=np.float64))
    idx=words.index(bytes(64));best=np.full(len(words),32767,np.int32)
    remap=np.zeros(len(words),int);deck=[]
    for n in range(min(240,len(words))):
        deck.append(idx)
        delta=(source!=source[idx]).sum(1)+4*((source!=0)!=(source[idx]!=0)).sum(1)
        nearer=delta<best
        best[nearer]=delta[nearer];remap[nearer]=n
        idx=int((best*freq).argmax())
        if not best[idx]:break
    pats=[packed_tile(source[j].reshape(8,8)) for j in deck]
    code=dict(zip(words,remap.tolist()))
    return [(pats,np.array([code[t] for t in frame],np.uint8).reshape(30,32),attr,pal) for frame in frames]
