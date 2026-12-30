"""Rebuild RC-758 actor and encounter shapes from the bytes selected by each native driver."""
from collections import Counter
from functools import lru_cache
from types import SimpleNamespace
import struct

import numpy as np
from PIL import Image

from assets import BASE, RGB, cartridge, catalogue, packed_tile
from latis_fields import source, terrain
from extract_salamander_msx import PAL, tile_indices
from asset_rom import tms_pose


def tiles_image(v,names,y0=0):
    names=np.asarray(names,dtype=np.uint8)
    img=np.zeros((8*len(names),8*names.shape[1],4),np.uint8)
    rgb=np.asarray([(*c,255 if i else 0) for i,c in enumerate(PAL)],np.uint8)
    for y,x in np.ndindex(names.shape):
        if not names[y,x]:continue
        pixels=tile_indices(v,int(names[y,x]),((y+y0)%24)//8)
        img[y*8:y*8+8,x*8:x*8+8]=rgb[np.frombuffer(pixels,np.uint8).reshape(8,8)]
    return Image.fromarray(img)


def cell_shape(src,v,form,width,height,y=0):
    a=src.maps.word(0x90a1+2*form)
    return tiles_image(v,np.frombuffer(src.maps.raw(a,width*height),np.uint8).reshape(height,width),y)


def fusion_shapes(axis):
    row,raw=cartridge('MSX','salamander')
    s=source();poses=[]
    for item in catalogue(row,'naves-duplas'):
        slug=item['id'].rsplit('/',1)[-1]
        if item['role']!='player.combined' or not slug.startswith('combinada-'+axis+'-'):continue
        if 'escudo' in slug:continue
        rec=item['source'][0];record=raw[rec['file_offset']:rec['file_offset']+rec['length']]
        table=s.game.word(0x60b0)+(record[0]&127)*8
        layers=[]
        for i in range(4):
            y,x,_,ink=record[1+4*i:5+4*i]
            pat=s.maps.raw(s.maps.word(table+2*i),32)
            layers.append((int.from_bytes(bytes([x]),'little',signed=True),
                           int.from_bytes(bytes([y]),'little',signed=True),pat,ink&15))
        poses.append(tms_pose(layers,PAL).convert('RGBA'))
    if len(poses)!=3:raise ValueError(("Fusion ship poses",axis,len(poses)))
    return poses


def sector_types(src,stage):
    p=src.game
    return [0,p(0x719a),p(0x71b5 if stage==7 else 0x71b9),p(0x73b7),p(0x7303),
            p(0x71c7),p(0x7344),p(0x72ea),p(0x73f6),p(0x724e),p(0x71c0),p(0x7248)]


# Field 2 allocates its gun (MSX type 1) in place of the old picture, so that the
# CHR layout does not move (gun_placeholder). Field 1 keeps its old picture for the
# allocation: there it is the first pose of the growing cell (type 3, same pairs).
GUN_FIELDS={2}
# Fields whose guns turn the barrel to the pilot (gun_poses, latis_guns.asm).
AIM_FIELDS=(1,2)
# The second ship window ($C010) of the Salamander fields: the late kernel draws only
# pairs 0-9 of the horizontal ship page 33 and pair 0 of the vertical page 37 there
# (lat_ship_pose), so a page with a copy of those pairs takes its place and keeps
# the rest for the guns and the weapons. The pages are reserved and empty until
# install_late_obj_pages writes them, after every CHR allocation: nothing else,
# not even the Nemesis 3 pictures that borrow tiles from all of CHR, sees them.
# Slots per axis (tile pairs start at even slots):
#   page 29, horizontal: 0-19 ship, 20-31 guns of field 1, 32-63 weapons
#   page 65, vertical:   0-1 ship, 2-3 gun of field 2, 4-15 weapons, 16-63 the
#                        two-player panel (BG $C0-$FF of the panel band)
LATE_OBJ_PAGE=(29,65)
LATE_SHIP_PAIRS=(10,1)
GUN_SLOTS=(range(20,32,2),range(2,4,2))


def gun_shapes(s,stage,base):
    # MSX type 1 is the gun of the first event list (p02:804C), in fields 1 and 2.
    # Its type record names drawing 0, which the game never shows: the start routine
    # (p02:8077) takes the drawing from the table at p02:81AE, a row per side and
    # colour (bits 5 and 6 of the event byte; bit 6 is the red gun that leaves a
    # capsule), a column per stage, plus an aim of 0 to 2 that follows the pilot
    # every 4 frames (p02:80AC). The port draws one aim: left in horizontal fields,
    # down in vertical ones, where the pilot usually is. Pose n is the event byte >> 5
    # (lat_draw_actors).
    table=s.game.raw(0x81ae,32);aim=2 if s.vertical(stage) else 0
    return [(cell_shape(s,base,table[8*((2 if n&1 else 0)+(0 if n&2 else 1))+stage]+aim,2,2),(0,0))
            for n in range(4)]


def gun_placeholder(s,stage):
    # What the port drew for the gun before: drawing 0 of the type record, read from
    # the characters of the field (garbage in field 2). Its two pairs are still
    # allocated and then overwritten with the gun, so that the CHR layout does not
    # move: the Nemesis 3 pictures borrow tiles from anywhere in CHR.
    desc=s.game.raw(0x6c5d+7,7)
    return cell_shape(s,s.vram(stage),desc[6],max(1,desc[2]//8),max(1,desc[3]//8))


def gun_poses(s,stage,pal,lut,writes):
    # Twelve poses, 3 * (event byte >> 5) + aim: the MSX drawing of side and colour
    # (p02:81AE) plus the aim 0-2 (p02:80D0). The red gun takes the pairs of the
    # green one with its own palette, as gun_shapes. Pairs the field windows already
    # hold (field 2: the aim 2 pairs, and their flips for aim 0) keep their tiles;
    # the others go to the gun slots of LATE_OBJ_PAGE at $C010 (tile 65 + slot).
    table=s.game.raw(0x81ae,32);base=s.vram(stage);axis=int(s.vertical(stage))
    art=[[pair_art(cell_shape(s,base,table[8*((2 if n&1 else 0)+(0 if n&2 else 1))+stage]+aim,2,2),pal,(0,0))
          for aim in range(3)] for n in range(4)]
    free=list(GUN_SLOTS[axis]);page=LATE_OBJ_PAGE[axis];poses=[]
    for n in range(4):
        for aim in range(3):
            green,own=art[n&1][aim],art[n][aim]
            if len(green)!=len(own):raise ValueError(('Salamander gun poses',stage,n,aim))
            pose=[]
            for (y,pat,attr,x),mine in zip(green,own):
                if pat not in lut:
                    if not free:raise ValueError(('Salamander gun slots',stage,axis))
                    slot=free.pop(0);lut[pat]=65+slot;writes[(page,slot)]=pat
                pose.append((y,pat,attr&~3|mine[2]&3,x))
            poses.append(pose)
    return poses


def gun_aim_table(s,db):
    # lat_gun_aims (latis_guns.asm): per 16-pixel cell (|dx| / 16 * 16 + |dy| / 16,
    # p01:75E6), the aim of the MSX for each case, two bits each: case 0 horizontal
    # field, pilot right of the gun; 1 the same, pilot left; 2 vertical field, pilot
    # below; 3 the same, pilot above. The MSX path, read back from the cartridge:
    # the angle of p01:7594 (cell table p01:763A, then the quadrant: 0 down, 0x40
    # right, 0x80 up, 0xC0 left), a quarter turn in horizontal fields (p02:80B5),
    # the fold (p02:80C0) and the cuts at 0x2A and 0x54 (p02:80C6). The case is
    # enough: the other sign never changes the aim (checked for every cell).
    g=s.game
    if (g.raw(0x75b9,9)!=bytes.fromhex('3a00f0933003ed4434') or g.raw(0x75c8,9)!=bytes.fromhex('3a01f0923003ed4434')
            or g.raw(0x75df,11)!=bytes.fromhex('7a1f1f1f1fe60f83213a76')
            or g.raw(0x75f5,15)!=bytes.fromhex('7c0600a728020680bd792802ed4480')
            or g.raw(0x80b5,27)!=bytes.fromhex('3a20e61f3a18f03002d640fe803802ed44010202d62a38030d10f9')):
        raise ValueError('MSX gun aim code')
    cells=g.raw(0x763a,256);quarter=g(0x80bf);cut=g(0x80ca);table=[]
    for C in cells:
        byte=0
        for case in range(4):
            aims=set()
            for other in (0,1):
                horizontal=case<2
                sx,sy=(case&1,other) if horizontal else (other,case&1)
                a=((C if sx==sy else -C)+(0x80 if sy else 0))&255
                if horizontal:a=(a-quarter)&255
                if a>=0x80:a=(-a)&255
                aim=2
                for _ in range(2):
                    if a<cut:break
                    a-=cut;aim-=1
                aims.add(aim)
            if len(aims)!=1:raise ValueError(('MSX gun aim depends on both signs',C,case))
            byte|=aims.pop()<<(2*case)
        table.append(byte)
    return db('lat_gun_aims',table)


def install_late_obj_pages(chrrom,ship_page,ship_poses,writes):
    # After every CHR allocation. LATE_OBJ_PAGE[axis] gets the pairs of the ship's
    # second page that the late kernel draws, in the same slots, plus the gun pairs.
    from assets import SHIP_STATES
    n=len(SHIP_STATES);report=[]
    for axis,page in enumerate(LATE_OBJ_PAGE):
        used={t//2 for pose in ship_poses[2*n*axis:2*n*(axis+1)] for _,t,_,_ in pose}
        if max(used)>=32+LATE_SHIP_PAIRS[axis]:
            raise ValueError(('Late kernel ship pairs beyond the copy',axis,max(used)))
        src=1024*(ship_page[axis]+1);dst=1024*page;size=32*LATE_SHIP_PAIRS[axis]
        if any(chrrom[dst:dst+size]):raise ValueError(('Late OBJ page not empty',page))
        chrrom[dst:dst+size]=chrrom[src:src+size]
        report.append({'axis':('horizontal','vertical')[axis],'page':page,'copy_of':ship_page[axis]+1,
                       'ship_pairs':LATE_SHIP_PAIRS[axis],'gun_slots':[k[1] for k in sorted(writes) if k[0]==page]})
    for (page,slot),pat in sorted(writes.items()):
        at=1024*page+16*slot
        if any(chrrom[at:at+32]):raise ValueError(('Late OBJ slot not empty',page,slot))
        chrrom[at:at+32]=pat
    return report


def actor_shapes(s,stage):
    row,_=cartridge('MSX','salamander');sheet=s.sprites(stage,bytes(16384));base=s.vram(stage)
    field=terrain(s,stage)
    def sprite(layers):
        return tms_pose([(x,y,sheet[8*(pattern&252):32+8*(pattern&252)],ink&15)
                         for x,y,pattern,ink in layers],PAL).convert('RGBA')
    result={};sectors=sector_types(s,stage)
    kinds={1,s.game(0x704d+stage)}|{sectors[n] for b in field.sectors for n in (b>>4,b&15)}
    kinds.update(packet[i]&63 for packet in field.lists[1:] for i in range(2,len(packet)-2,4))
    kinds.discard(0)
    for t in sorted(kinds):
        if t==1 and stage in GUN_FIELDS:
            result[t]=gun_shapes(s,stage,base);continue
        pictures=[]
        for a in catalogue(row,'encontros'):
            d=a.get('details',{})
            if d.get('stage')!=stage or d.get('actor')!=t or a['category']!='inimigos':continue
            if 'planes_xy_pattern_colour' in d:
                im=sprite(d['planes_xy_pattern_colour'])
            else:
                src=a['source'];h=len(src['tiles']);w=len(src['tiles'][0])
                im=cell_shape(s,base,src['shape'],w,h,src['screen_row'])
            pictures.append((im,tuple(d.get('origin',(0,0)))))
        if not pictures:
            desc=s.game.raw(0x6c5d+7*t,7)
            # IX+0B bit 6 chooses a character matrix instead of TMS sprite planes.
            if desc[0]&64:
                w=max(1,desc[2]//8);h=max(1,desc[3]//8)
                im=cell_shape(s,base,desc[6],w,h)
            else:im=sprite([(0,0,desc[4],desc[5]&15)])
            pictures.append((im,(0,0)))
        result[t]=pictures
    result[64]=[(im,(0,0)) for im in fusion_shapes('vertical' if s.vertical(stage) else 'horizontal')]
    return result


def boss_image(stage,boss):
    s=source();row,_=cartridge('MSX','salamander')
    if boss in (1,2,7):
        from asset_nes_boss_layers import palette_and_chr,tile_picture,crop_grid,Layout
        game,world,page={1:('gradius2',5,2),2:('salamander',2,1),7:('gradius2',5,4)}[boss]
        donor,raw=cartridge('NES',game)
        book=SimpleNamespace(raw=raw,root=BASE/'BaseNES/AssetsROM'/donor['id'])
        layout=Layout(donor,world-1);empty=layout.render_page(0);grid=layout.render_page(page)
        mask=(grid[0]!=empty[0])&grid[2].astype(bool)&(grid[0]!=0)
        cropped,box=crop_grid(grid,mask)
        left=list(layout.seq).index(page)*256+8*box[0]
        patterns,pal,_=palette_and_chr(book,world,left)
        return tile_picture(*cropped,patterns,pal,True).convert('RGBA'),donor['id']
    if boss in (9,10):
        a=s.special.word(0xa02e)
        return tiles_image(s.tranches(7)[-1][1],np.frombuffer(s.special.raw(a,4),np.uint8).reshape(2,2)),row['id']
    a=next(a for a in catalogue(row,'camadas-chefes') if a['role']=='boss.layout' and a['details']['boss']==boss)
    d=a['source'];maps=[]
    for (x,y),shape in zip(a['details']['pieces_xy_tiles'],d['shape_ids']):
        form=int(shape.rsplit('-',1)[1],16);at=s.gfx.word(0x6079+2*form)
        if form<4:h,w=2,2
        else:h,w=s.gfx.raw(at,2);at+=2
        grid=np.frombuffer(s.gfx.raw(at,h*w),np.uint8).reshape(h,w)
        maps.append((x,y,grid))
    mode=d['drawing_mode']
    if mode in (4,7,8):
        pc={4:(0xad00,0xad05),7:(0xaf69,0xaf6e),8:(0xaeed,0xaef2)}[mode]
        read=lambda a:s.rom[11*8192+(a&8191)]
        plane=maps[0][2];n=read(pc[1])+1-plane.shape[1]
        mirror=plane[:,:n][:,::-1];other=np.where(mirror,(mirror.astype(int)+read(pc[0]))&255,0)
        maps=[(0,0,np.hstack((plane,other)))]
    w=max(x+m.shape[1] for x,y,m in maps);h=max(y+m.shape[0] for x,y,m in maps)
    names=np.zeros((h,w),np.uint8)
    for x,y,m in maps:names[y:y+m.shape[0],x:x+m.shape[1]]=m
    v=s.boss_vram(stage,boss,s.tranches(stage)[-1][1])
    return tiles_image(v,names),row['id']


def pair_art(im,palette,origin):
    rgba=np.asarray(im.convert('RGBA'));h,w=rgba.shape[:2]
    rgba=np.pad(rgba,((0,(-h)%16),(0,(-w)%8),(0,0)))
    inks=RGB[np.frombuffer(palette,np.uint8).reshape(4,4)[:,1:]].astype(np.int32)
    records=[]
    for y in range(0,h,16):
        for x in range(0,w,8):
            a=rgba[y:y+16,x:x+8];mask=(a[:,:,3]>0)&(a[:,:,:3].max(axis=2)>12)
            if not mask.any():continue
            cost=(((a[:,:,:3].astype(np.int32)[None,:,:,None,:]-inks[:,None,None,:,:])**2)*[3,5,2]).sum(axis=-1)
            group=int((cost.min(axis=-1)*mask).sum(axis=(1,2)).argmin())
            indexed=np.where(mask,cost[group].argmin(axis=-1)+1,0).astype(np.uint8)
            choices=[]
            for flags,v in ((0,indexed),(64,indexed[:,::-1]),(128,indexed[::-1]),(192,indexed[::-1,::-1])):
                choices.append((packed_tile(v[:8])+packed_tile(v[8:]),flags))
            pat,flags=min(choices)
            records.append((y+origin[1],pat,group|flags,x+origin[0]))
    return records


def assign_pairs(atlas,patterns):
    needed=set(patterns);page_pairs=[];free=[]
    for p,row in enumerate(atlas.pages):
        found={};vacant=[]
        for i in range(0,64,2):
            if i in atlas.free[p] and i+1 in atlas.free[p]:vacant.append(i)
            elif i not in atlas.free[p] and i+1 not in atlas.free[p]:
                pair=b''.join(row[i:i+2])
                if pair in needed:found.setdefault(pair,i)
        page_pairs.append(found);free.append(vacant)
    choices=[]
    for i in range(len(atlas.pages)):
        for j in range(i+1,len(atlas.pages)):
            known=needed.intersection(page_pairs[i].keys()|page_pairs[j].keys());n=len(needed-known)
            if n<=len(free[i])+len(free[j]):choices.append((n,len(free[i])+len(free[j])-n,i,j))
    if not choices:raise ValueError(("Salamander sprite pair windows",len(needed),max(map(len,free))))
    _,_,i,j=min(choices);banks=[i,j];lookup={}
    for reg,p in enumerate(banks):
        for pair,pos in page_pairs[p].items():lookup.setdefault(pair,129+64*reg+pos)
    for pat in patterns:
        if pat in lookup:continue
        reg=next(k for k,p in enumerate(banks) if free[p]);p=banks[reg];slot=free[p].pop(0)
        lookup[pat]=129+64*reg+slot
        atlas.free[p].difference_update((slot,slot+1))
        atlas.pages[p][slot:slot+2]=[pat[:16],pat[16:]]
        dst=1024*p+16*slot;atlas.cart[dst:dst+32]=pat
    return banks,lookup


def actor_tables(atlas,storage,db,palettes,writes):
    s=source();out=db('lat_obj_second',list(LATE_OBJ_PAGE));heads=[];sheets=[];ref=[]
    for stage in range(1,8):
        axis=int(s.vertical(stage));pal=palettes[axis]
        shapes=actor_shapes(s,stage)
        groups={t:[pair_art(im,pal,origin) for im,origin in pictures] for t,pictures in shapes.items()}
        guns=held=None
        if stage in GUN_FIELDS:
            # The guns differ only in colour: the red poses 2 and 3 take the pairs of
            # poses 0 and 1 with their own palette, two pairs per field as before. The
            # green gun's pairs have no dark ink, so the red one stays bright (orange);
            # the other way round the green gun would be dark teal on black.
            g=groups[1]
            if any(len(g[n])!=len(g[n|2]) for n in (0,1)):raise ValueError(('Salamander gun poses',stage))
            groups[1]=[[(y,pat,attr&~3|own[2]&3,x) for (y,pat,attr,x),own in zip(g[n&1],g[n])] for n in range(4)]
            guns=list(dict.fromkeys(pat for pose in groups[1] for _,pat,_,_ in pose))
            held=list(dict.fromkeys(pat for _,pat,_,_ in pair_art(gun_placeholder(s,stage),pal,(0,0))))
            others={pat for t,poses in groups.items() if t!=1 for pose in poses for _,pat,_,_ in pose}
            if len(guns)!=len(held) or others&set(held+guns):raise ValueError(('Salamander gun pairs',stage))
        patterns=list(dict.fromkeys(pat for poses in groups.values() for pose in poses for _,pat,_,_ in pose))
        if guns:patterns=[held[guns.index(p)] if p in guns else p for p in patterns];free=[set(f) for f in atlas.free]
        regs,lut=assign_pairs(atlas,patterns);sheets.extend(regs)
        if guns:
            for pat,old in zip(guns,held):
                tile=lut[old]-129;p=regs[tile//64];slot=tile%64
                if not {slot,slot+1}<=free[p]:raise ValueError(('Salamander gun placeholder already in CHR',stage,p,slot))
                atlas.pages[p][slot:slot+2]=[pat[:16],pat[16:]];atlas.cart[1024*p+16*slot:1024*p+16*slot+32]=pat
                lut[pat]=lut.pop(old)
        if stage in AIM_FIELDS:
            # After the allocation, so that it does not move: the twelve aimed poses.
            groups[1]=gun_poses(s,stage,pal,lut,writes)
        data=bytearray(); directory=[];indices={};rows=[]
        for t,poses in groups.items():
            first=len(rows)
            for pose in poses:
                rec=bytes([len(pose)])+b''.join(bytes([y&255,lut[pat],attr,x&255]) for y,pat,attr,x in pose)
                if rec not in indices:indices[rec]=len(data);data.extend(rec)
                rows.append(indices[rec])
            directory.append((t,first,len(poses)))
        offset=1+3*len(directory)+1+2*len(rows)
        payload=bytearray([len(directory)])
        for t,first,count in directory:payload.extend((t,first,count))
        payload.append(len(rows)); bank,start=storage.add(bytes(offset+len(data)))
        for idx in rows:payload.extend(struct.pack('<H',start+offset+idx))
        storage.write(bank,start,payload+data)
        heads.append((bank,start&255,start>>8));ref.append({'stage':stage,'registers':regs,'types':list(groups),'poses':len(rows)})
    for k,label in enumerate(('bank','lo','hi')):out+=db('lat_art_'+label,[h[k] for h in heads])
    for k in range(2):out+=db('lat_sprites_'+str(k),sheets[k::2])
    return out,ref

def boss_records():
    src=source();row,raw=cartridge('MSX','salamander')
    records={}
    selectors={1:0xa921,2:0xa6de,3:0xad42,4:0xab75,5:0xb1f0,6:0xafbe,7:0xaf29,8:0xb499}
    for item in catalogue(row,'camadas-chefes'):
        if item['role']!='boss.layout':continue
        b=item['details']['boss'];pos=item['source']['descriptor_file'];n=raw[pos+8]
        pc=11*8192+(selectors[b]&8191)
        if raw[pc]!=0x21 or raw[pc+3:pc+6]!=bytes([0xd9,6,n]):raise ValueError(('Boss collision selector',b))
        addr=11*8192+(int.from_bytes(raw[pc+1:pc+3],'little')&8191)
        points=[]
        for i in range(n):
            dy,dx=raw[addr+2*i:addr+2*i+2]
            h,w=raw[pos+9+2*i:pos+11+2*i]
            hp=raw[pos+9+2*n+i]
            points.append((dx-257 if dx&1 else dx,dy+255 if dy&1 else dy,w,h,hp))
        records[b]=points
    hp=src.special(0xa025)
    for b in (9,10):records[b]=[(0,0,16,16,hp)]
    return records


def arenas(atlas,storage,db):
    from assets import encode_background
    src=source();records=boss_records();headers=[];checks=[]
    stages=(1,2,3,4,5,6,6,3,7,7)
    result={}
    for b in (7,1,4,6,3,2,5,8,9,10):
        stage=stages[b-1]
        im,donor=boss_image(stage,b);w,h=im.size
        if b in (9,10):x,y=src.special(0xa01a),src.special(0xa017)
        elif src.vertical(stage):x,y=((256-w)//16)*8,0
        else:x,y=min(160,((256-w)//8)*8),max(0,((168-h)//16)*8)
        height=max(176,(y+h+15)//16*16)
        canvas=Image.new('RGB',(256,height))
        canvas.paste(im,(x,y),im)
        grid,attr,sheet,ink=encode_background(canvas)
        tiles=[sheet[16*i:16*(i+1)] for i in range(int(grid.max())+1)]
        assigned=atlas.assign(tiles)
        if assigned is None:raise ValueError(('Boss CHR budget',b,len(tiles)))
        regs,lookup=assigned;ngrid=np.asarray([lookup[t] for t in tiles],np.uint8)[grid]
        views=[];rows=(max(0,grid.shape[0]-22),)
        offsets=list(range(0,rows[0]+1,8))
        if offsets[-1]!=rows[0]:offsets.append(rows[0])
        # Row eight of the hidden nametable is the top of the arena; rows zero
        # through five belong to the original Gradius USA HUD on the same page.
        for top in offsets:
            table=np.full((30,32),lookup[tiles[0]],np.uint8)
            table[8:29]=ngrid[top:top+21]
            attrs=np.zeros((16,16),np.uint8);attrs[4:15]=attr[top//2:top//2+11]
            attrs=attrs[::2,::2]+4*attrs[::2,1::2]+16*attrs[1::2,::2]+64*attrs[1::2,1::2]
            from gofer_art import packed_line
            screen=b''.join(packed_line(row) for row in table[8:29])+packed_line(attrs[2:].tobytes())
            bank,ptr=storage.add(screen)
            views.append((top,bank,ptr&255,ptr>>8))
        pts=records[b]; head=bytearray(regs)+ink+bytes([len(views),len(pts)])
        head.extend(c for view in views for c in view)
        for dx,dy,ww,hh,hp in pts:
            head.extend(struct.pack('<hHBBB',x+dx,y+dy,ww,hh,hp))
        bank,ptr=storage.add(bytes(head));result[b]=(bank,ptr&255,ptr>>8)
        checks.append(dict(id=b,stage=stage,donor=donor,shape=[w,h],pages=offsets,parts=pts,chr=regs,
                           tiles=len(tiles),header=list(head),origin=(x,y)))
    headers=[result[b] for b in range(1,11)]
    inc=''
    for k,name in enumerate(('bank','lo','hi')):inc+=db('lat_arena_'+name,[p[k] for p in headers])
    return inc,checks
