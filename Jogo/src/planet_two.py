"""Outbound planet two of Nemesis 2. All source addresses are MSX CPU addresses."""
import struct
import numpy as np
from assets import sequel_readers
from asset_rom import sprite16, tms_pose
from enemy_art import formation
from planet_one import Planet
from planet_colors import field_pages
from stage4 import descriptors, directory
from stage5 import pack_actors


def field_source(p):
    objects=[]
    for a,b,c in p.records(12,p.word(12,0xba16),3):
        if c&128:continue
        objects.append((a+256*(b&7),b>>3,c&31,(c>>5)&3))
    forms=[p.block(15,p.word(15,0xb661+2*f),30) for f in range(16)]
    rock=[p.block(11,a,64) for a in (0xa44d,0xa48d)]
    features=[]
    for x,y,kind,flags in objects:
        if kind==1:
            features.append((x,y,5,6,flags))
        elif kind==11:
            n=p.block(11,0xa3c0 if flags&2 else 0xa3bc,1)[0]
            features.append((x,y if flags&1 else y-n+1,4,n,flags))
        else:raise ValueError(('Unknown obstacle',kind))
    def variants(i,x,y):
        _,_,kind,flags=objects[i]
        if kind==1:
            base=8 if objects[i][1]*8<40 else 0
            return {f[5*y+x] for f in forms[base:base+8]}
        return {rock[flags&1][r*4+x] for r in range(features[i][3])}
    return objects,features,forms,rock,variants


def terrain(room,db):
    p=Planet()
    _,D,_,V=sequel_readers()
    objects,fx,forms,rock,variants=field_source(p)
    lut,stats=field_pages(room,V.de_la_fase(2),V,D,fx,variants)
    lanes=[[] for x in range(room['width'])]
    for i,(left,top,w,h,f) in enumerate(fx):
        assert 0<=top and top+h<=22
        for x in range(left,left+w):lanes[x].append(i)
    assert max(map(len,lanes))==2
    masks={};columns=[]
    base=p.block(2,0x8483,1)[0];count=p.block(2,0x8482,1)[0]
    for x,col in enumerate(room['columns']):
        mask=sum(1<<y for y,row in enumerate(room['grid']) if base<=row[x]<base+count)
        columns.append(col[:31]+bytes([masks.setdefault(mask,len(masks))]))
    room['columns']=columns;room['checkpoint']=p.word(1,0x694e)-31
    assert not list(p.records(14,p.word(14,0x9558),3))
    assert not list(p.records(14,p.word(14,0x9a6b),4))
    tables=dict(p2_native_objects=b''.join(p.records(12,p.word(12,0xba16),3)),
                p2_left=[o[0]&255 for o in fx],p2_hi=[o[0]>>8 for o in fx],
                p2_top=[o[1] for o in fx],p2_height=[o[3] for o in fx],
                p2_flags=[o[3] for o in objects],p2_kind=[o[2] for o in objects],
                p2_lane0=[(v+[255])[0] for v in lanes],p2_lane1=[(v+[255,255])[1] for v in lanes],
                p2_rocks=b''.join(rock),p2_boxes=p.block(3,0xb4fb,16),p2_mouth=p.block(3,0xb6d5,12),
                p2_wounds=p.block(3,0xb2fd,24),p2_scatter=p.block(3,0xb6d1,4),
                p2_option_y=p.block(3,0xab72,32)[::2],p2_option_x=p.block(3,0xab72,32)[1::2])
    for i,v in enumerate(lut):tables['p2_ink'+str(i)]=v
    for i in range(3):tables['p2_break'+str(i)]=[(m>>(8*i))&255 for m in masks]
    for i,v in enumerate(forms):tables['p2_form_'+str(i)]=v
    text=''.join(db(k,v) for k,v in tables.items())+directory('p2_form',[f'p2_form_{i}' for i in range(16)])
    text+=directory('p2_inks',[f'p2_ink{i}' for i in range(3)])
    text+=f'P2_OBJECTS = {len(objects)}\nP2_SOLID = {room["collision_limit"]}\n'
    animation,extra=animated_stones(p,room,lut,fx,stats,db)
    return text,animation,dict(**stats,**extra,placements=objects,breakable_cells=sum((c>=base and c<base+count) for line in room['grid'] for c in line))


def animated_stones(p,room,lut,features,stats,db):
    # p01:6A57 rewrites one character per tick in all three SCREEN 2 bands.
    # Assign permanent equivalent NES tiles and update just the visible cells.
    table=p.word(9,0xb901+4);count=p.block(9,table,1)[0]
    frames=[p.block(9,table+1+10*i,10) for i in range(count)]
    assert count==16 and all(r[0]==0xaf+i//4 and r[1]==7 for i,r in enumerate(frames))
    sheet=bytearray(room['chr']);far=bytearray(room['planet_upper'])
    used=max(stats['terrain_patterns'])
    lookup=[];installed={}
    for i,r in enumerate(frames):
        for band in range(3):
            old=lut[band][r[0]]
            initial=sheet[old*16:old*16+16]
            # The four TMS drawings have ink in every row; retain its NES color index.
            planes=bytes(r[2+y%8] if initial[y] else 0 for y in range(16))
            if planes not in installed:
                tile=used+len(installed)
                if not 128<=tile<190:raise ValueError(('Animated stone CHR capacity',tile))
                installed[planes]=tile
                sheet[tile*16:tile*16+16]=planes
                far[(tile-128)*16:(tile-127)*16]=planes
            lookup.append(installed[planes])
    room['chr']=bytes(sheet);room['planet_upper']=bytes(far)
    room['field_references']={name for band in lut for name in band}|set(lookup)
    grid=room['grid']
    cells=[[(x,y) for x in range(room['width']) for y,row in enumerate(grid) if row[x]==k] for k in range(175,179)]
    lo=min(x for group in cells for x,y in group);hi=max(x for group in cells for x,y in group)
    assert hi-lo<=255 and all(not any(l<=x<l+w and t<=y<t+h for l,t,w,h,_ in features) for group in cells for x,y in group)
    limit=max(sum(a<=x<a+33 for x,y in g) for a in range(lo-32,hi+1) for g in cells)
    tables=dict(p2_anim_native=b''.join(frames),p2_anim_tile=lookup,p2_anim_count=[len(g) for g in cells])
    # The regular column writer consumes the existing CHR tile number; only
    # the four breakable IDs are remapped. Each is unambiguous within its band.
    for band in range(3):
        for k in range(175,179):
            key=lut[band][k]
            others={grid[y][x] for y in range(8*band,min(22,8*band+8)) for x in range(room['width']) if lut[band][grid[y][x]]==key}
            if others!={k}:raise ValueError(('Ambiguous animated tile',band,k,others))
    tables['p2_anim_source']=[lut[b][k] for b in range(3) for k in range(175,179)]
    for i,g in enumerate(cells):
        tables[f'p2_acol_{i}']=[x-lo for x,y in g];tables[f'p2_arow_{i}']=[y for x,y in g]
    asm=''.join(db(k,v) for k,v in tables.items())
    asm+=directory('p2_acol',[f'p2_acol_{i}' for i in range(4)])+directory('p2_arow',[f'p2_arow_{i}' for i in range(4)])
    asm+=f'P2_ANIM_FIRST = {lo}\nP2_ANIM_LAST = {hi}\nP2_ANIM_MAX = {limit}\n'
    return asm,dict(animated_cells=sum(map(len,cells)),animated_records=count,animated_tiles=len(installed),max_changes_per_frame=limit)


def power_picture(p,kind):
    from asset_tile_layers import tile_image
    B,D,_,V=sequel_readers();v=bytearray(16384);win=B.Ventana((7,8,9))
    addr=0x9094+4*kind
    for offset,target in ((0,V.DIBUJOS),(2,V.COLORES)):
        V.rachas(v,win,p.word(8,addr+offset),target+8*0xe9)
    return tile_image(v,np.arange(0xe9,0xed,dtype=np.uint8).reshape(2,2),0,D.PALETA,True)


def wave_art(room,palette,sheet,protected,db):
    p=Planet();_,D,_,V=sequel_readers();vram=V.sprites_de_la_fase(2)
    art=[]
    def nes(actor,ids,attr):
        for rec in ids:
            meta,img=formation(actor,rec,attr,1);art.append((meta['id'],img))
    nes(3,(8,9,10),0)                 # $0B opening formation
    nes(6,(0x16,0x18,0x17),0x22)      # $04 tracker
    def native(kind,pats):
        color=p.block(0,0x4f45+7*kind+5,1)[0]
        for pat in pats:
            art.append((f'MSX/02/{kind:02x}/{pat:02x}',tms_pose([(0,0,sprite16(vram,pat),color)],D.PALETA)))
    orbit=p.block(2,0x9beb,6);drift=p.block(2,0x9b48,4)
    native(13,dict.fromkeys(orbit));native(12,dict.fromkeys(drift))
    native(29,[p.block(0,0x4f45+7*29+4,1)[0]])
    spit=len(art)-1
    for kind in (3,5):art.append((f'MSX/02/special/{kind}',power_picture(p,kind)))
    from g2_sprites import restyle_art
    art=restyle_art(art,palette=bytes(palette),flips=True)
    sheet,poses=pack_actors(room,palette,sheet,protected,[im for _,im in art],allow_background=False)
    lookup={name:i for i,(name,_) in enumerate(art)}
    tables=dict(p2_sectors=p.block(14,p.word(14,0x99cb),16),p2_drift_y=p.block(1,0x70c6,8),
                p2_carry=p.block(1,0x6f32,16),p2_orbit_frames=[lookup[f'MSX/02/0d/{v:02x}'] for v in orbit],
                p2_drift_frames=[lookup[f'MSX/02/0c/{v:02x}'] for v in drift],p2_speed=p.block(2,0x9bc1,4))
    # The aiming table uses unsigned 8.8 axis magnitudes and a quadrant sign.
    for n,speed in enumerate([*tables['p2_speed'],p.block(3,0xb6af,1)[0]]):
        vs=[v*speed//32 for v in p.block(2,0x95d9,64)]
        tables['p2_speedlo'+str(n)]=[v&255 for v in vs];tables['p2_speedhi'+str(n)]=[v>>8 for v in vs]
    for axis,a in (('x',0x4cf6),('y',0x4cd6)):
        for part,shift in (('lo',0),('hi',8)):
            tables[f'p2_drift_{axis}{part}']=[((p.word(0,a+2*d)*speed)>>shift)&255 for speed in (1,2) for d in range(16)]
    text=''.join(db(k,v) for k,v in tables.items())+descriptors('p2_shapes',poses,db)
    text+=f'P2_OPEN_END = {p.block(1,0x6ec3,1)[0]}\nP2_SPIT_POSE = {spit}\nP2_PICKUP = {spit+1}\n'
    for i,(_,im) in enumerate(art):
        pixels=np.asarray(im)[:,:,3]
        assert pixels.shape==(16,16)
        text+=db(f'p2_mask_{i}',np.packbits(pixels!=0,axis=1,bitorder='little').T.tobytes())
    text+=directory('p2_masks',[f'p2_mask_{i}' for i in range(len(art))])
    return sheet,text,[name for name,im in art]


def verify_second(rom,labels,end,room,obj_page,upper):
    from functools import lru_cache
    from planet_two_boss import battle_pixels
    p=Planet();B,D,_,V=sequel_readers()
    def read(bank,pc,n):
        a=labels.get(pc,pc)
        assert (a&8191)+n<=8192
        off=16+8192*bank+(a&8191)
        return rom[off:off+n]
    def at(bank,label,index):
        return read(bank,labels[label]+index,1)[0]
    def ptr(bank,label,index):
        return at(bank,label+'_lo',index)+256*at(bank,label+'_hi',index)
    base=16+rom[4]*16384
    def page(n):return rom[base+n*1024:base+(n+1)*1024]
    bg=at(3,'room_chr',14);sheet=b''.join(page(bg+i) for i in range(4))
    sets=(sheet,sheet[:2048]+page(upper)+sheet[3072:])
    v=V.de_la_fase(2)
    @lru_cache(None)
    def ink(c,b):
        a=b*2048+c*8
        pat=np.unpackbits(np.array(v[V.DIBUJOS+a:V.DIBUJOS+a+8],np.uint8)).reshape(8,8)
        col=np.array(v[V.COLORES+a:V.COLORES+a+8])[:,None]
        return np.packbits(np.where(pat,col>>4,col&15)>1,axis=1).tobytes()
    def tile(x,row,code,i):
        for bank,visible in enumerate((x<room['planet_split']+33,x>=room['planet_split'])):
            if visible:
                t=sets[bank][16*i:16*i+16]
                assert bytes(a|b for a,b in zip(t,t[8:]))==ink(code,row//8),(x,row,code,i)
    first,last,stop=struct.unpack('<HHH',p.block(1,0x6992,6))
    def image(a,n):return p.block(13+(a-0x6000)//8192,a,n)
    table=p.word(0,0x555b);threshold=p.block(0,0x494c,1)[0];stars=p.block(0,0x49e8,32)
    sa=p.word(13,0x7904);ea=p.word(13,0x7906);seq=ptr(3,'room_sequence',14)
    seqbank=at(3,'room_sequence_bank',14)
    assert 4*(ea-sa)//6==last-first
    for x in range(stop+1):
        codes=[254+(stars[x%32]&1) if row+1==stars[x%32] else 0 for row in range(22)]
        if first<=x<last:
            j=x-first;codes=[]
            for n in image(sa+6*(j//4),6):
                if n<4:grid=image(0x6000+16*n,16)
                elif n<4+threshold:grid=image(table+16*(n-4),16)
                else:grid=image(table+16*threshold+8*(n-4-threshold),8)+bytes(8)
                codes.extend(grid[j%4::4])
            codes=codes[:22]
        from packed_fields import cartridge_column
        rec=cartridge_column(read,seqbank,seq,x)
        assert int.from_bytes(rec[22:25],'little')==sum((0<c<179)<<y for y,c in enumerate(codes))
        flags=sum(at(end+19,'p2_break'+str(k),rec[31])<<(8*k) for k in range(3))
        assert flags==sum((175<=c<=178)<<y for y,c in enumerate(codes))
        for y,c in enumerate(codes):tile(x,y,c,rec[y])
    objects,fx,forms,rocks,variants=field_source(p)
    assert read(end+19,'p2_native_objects',3*len(objects))==p.block(12,p.word(12,0xba16),3*len(objects))
    for i,(x,y,w,h,flags) in enumerate(fx):
        assert at(end+19,'p2_left',i)+256*at(end+19,'p2_hi',i)==x
        assert (at(end+19,'p2_top',i),at(end+19,'p2_height',i))==(y,h)
        for dy in range(h):
            for dx in range(w):
                assert i in (at(end+19,'p2_lane0',x+dx),at(end+19,'p2_lane1',x+dx))
                for c in variants(i,dx,dy):
                    tile(x+dx,y+dy,c,at(end+19,'p2_ink'+str((y+dy)//8),c))
    assert read(end+18,'p2_sectors',16)==p.block(14,p.word(14,0x99cb),16)
    assert ptr(3,'checkpoint',14)==p.word(1,0x694e)-31
    assert [at(3,'exit_normal',i) for i in (12,13,14,15)]==[14,14,16,16]
    from latis_fields import sequel_objects
    sprite_chr=sequel_objects(rom,labels,1)
    vr=V.sprites_de_la_fase(2)
    sprites=[formation(actor,rec,attr,1)[1] for actor,records,attr in [(3,(8,9,10),0),(6,(0x16,0x18,0x17),0x22)] for rec in records]
    for k,pats in ((13,p.block(2,0x9beb,6)),(12,p.block(2,0x9b48,4)),(29,bytes([p.block(0,0x4f45+7*29+4,1)[0]]))):
        for pat in dict.fromkeys(pats):
            sprites.append(tms_pose([(0,0,sprite16(vr,pat),p.block(0,0x4f45+7*k+5,1)[0])],D.PALETA))
    sprites.extend(power_picture(p,k) for k in (3,5))
    for i,im in enumerate(sprites):
        addr=ptr(end+18,'p2_shapes',i);count=read(end+18,addr,1)[0]
        found=np.zeros((16,16),bool)
        for dy,t,attr,dx in struct.iter_unpack('bBBb',read(end+18,addr+1,4*count)):
            assert t&1
            b=sprite_chr[(t-1)*16:(t+1)*16]
            px=np.unpackbits(np.frombuffer(b,np.uint8)).reshape(2,2,8,8).any(1).reshape(16,8)
            if attr&64:px=px[:,::-1]
            if attr&128:px=px[::-1]
            found[8+dy:24+dy,8+dx:16+dx]|=px
        assert np.array_equal(found,np.asarray(im)[:,:,3]!=0)
        assert read(end+18,ptr(end+18,'p2_masks',i),32)==np.packbits(found,axis=1,bitorder='little').T.tobytes()
    # Cross-check the final NES raster and the target cells for every native animation command.
    bossbank=end+20
    src=p.word(9,0xb905)
    off=p.block(9,src,1)[0]
    assert off==16 and read(bossbank,'p2_anim_native',off*10)==p.block(9,src+1,off*10)
    anim_cols=[]
    first_stone=min(x for line in room['grid'] for x,c in enumerate(line) if 175<=c<=178)
    assert read(bossbank,'p2_anim_column',5)[2:5]==bytes((0x38,0xe9,first_stone))
    for family in range(4):
        xs=read(bossbank,'p2_acol_'+str(family),at(bossbank,'p2_anim_count',family))
        ys=read(bossbank,'p2_arow_'+str(family),len(xs))
        cells=[(x,y) for x in range(stop+1) for y,line in enumerate(room['grid']) if line[x]==0xaf+family]
        anim_cols.append(cells)
        assert [(first_stone+x,y) for x,y in zip(xs,ys)]==cells
    for i in range(off):
        c,mask,*bits=p.block(9,src+1+10*i,10)
        assert mask==7
        for band in range(3):
            a=band*2048+8*c
            colors=v[V.COLORES+a:V.COLORES+a+8]
            expected=bytes((row if color>>4>1 else 0) | ((row^255) if color&15>1 else 0) for row,color in zip(bits,colors))
            t=at(bossbank,'p2_anim_tile',3*i+band)
            for bank in sets:
                pattern=bank[16*t:16*t+16]
                assert bytes(a|b for a,b in zip(pattern[:8],pattern[8:]))==expected
    def op(code,label):return bytes((code,))+struct.pack('<H',labels[label])
    def connected(b,first,last,sequence):
        assert sequence in read(b,first,labels[last]-labels[first]),(first,last,sequence.hex())
    connected(end,'sequel_encounter','core_start',op(0x4c,'p2_start_bridge'))
    connected(bossbank,'p2_boss_step','p2_move_hull',op(0x4c,'p2_board'))
    connected(4,'start_wave','ground_wall',op(0x4c,'planet_column_event'))
    connected(4,'game_nmi','game_rti',op(0x20,'p2_pattern_list'))
    connected(4,'step_world','move_ship',op(0x20,'planet_tick'))
    connected(bossbank,'p2_board','p2_anim_reset',bytes((0xa9,15,0xd0)))
    connected(bossbank,'p2_board','p2_anim_reset',op(0x20,'campaign_exit')+bytes.fromhex('857f'))
    assert at(3,'exit_normal',14)==16 and at(3,'return_exit',14-12)==12
    assert labels['p2_chr_pages']==labels['core_chr_pages']+40
    _,rasters,desc,geometry,hp,step=battle_pixels()
    bossbank=end+20;fxbank=end+4
    layout=read(fxbank,'arena_flower_tiles',192)
    assert read(bossbank,'p2_desc',10)==desc
    for i,pixels in enumerate(rasters):
        registers=read(3,labels['p2_chr_pages']+4*i,4)
        pattern=b''.join(page(j) for j in registers)
        tiles=np.unpackbits(np.frombuffer(pattern,np.uint8)).reshape(256,2,8,8).any(1)
        pic=tiles[np.frombuffer(layout,np.uint8).reshape(16,12)].transpose(0,2,1,3).reshape(128,96)
        assert np.array_equal(pic,pixels.any(-1))
        a=ptr(bossbank,'p2_hull_form',i)
        for y,row in enumerate(pic):
            mask=ptr(bossbank,'p2_hull_ink',read(bossbank,a+y,1)[0])
            assert read(bossbank,mask,12)==np.packbits(row,bitorder='little').tobytes()
    return dict(columns=stop+1,terrain_columns=last-first,placements=len(objects),sprite_poses=len(sprites),
        collision_cells=22*(stop+1),boss_frames=len(rasters),animated_cells=sum(map(len,anim_cols)),animated_commands=off,source=p.cart['sha256'])

