"""Original RC-764 enemy SAT layers, packed for the native 8x16 OBJ renderer."""
from functools import lru_cache
import struct

import numpy as np
from assets import RGB
from extract_nemesis3_msx import BANKS_19,PAL
from gofer_fields import course,source


def little_signed(value):
    return value-256 if value&128 else value


def actor_frames(stage):
    f=course(stage);src=source();w=src.win((1,2,3));desc=src.win(BANKS_19)
    selectors={1:0x72b4,2:0x72f4,3:0x7331,4:0x7365,6:0x73c1,7:0x7418,8:0x73eb,10:0x7223,11:0x7279,12:0x72b4}
    kinds=set(f.mobiles[2::4])|{w(selectors[v>>4]) for v in f.loose if v>>4 in selectors}
    kinds.update(v for v in f.groups if 0x13<=v<=0x16)
    sets={}
    for kind in sorted(kinds):
        descriptor=desc.raw(0xa489+7*kind,7)
        count=descriptor[0]&15
        if not count:continue
        pat,ink=descriptor[4:6]
        singles=[pat]
        if kind==6:
            if w.raw(0xa2be,3)!=bytes.fromhex('21d1a2') or w.raw(0xa2e0,3)!=bytes.fromhex('21f3a2'):
                raise ValueError('RC-764 two-layer wing')
            sets[kind]=[]
            for body_ink in (ink,w(0x774d)):
                for i in range(6):
                    a,b=w.raw(w.word(0xa2bf)+2*i,2)
                    dy,dx=map(little_signed,w.raw(w.word(0xa2e1)+2*(i+1),2))
                    sets[kind].append([(0,0,a,body_ink),(dx,dy,b,w(0xa26f))])
            continue
        if kind==2:
            singles=list(w.raw(w.word(0xad77),3))
            cycle=w.raw(w.word(0xad47),w(0xad3f))
            sets[kind]=[[(0,0,p,c)] for c in cycle for p in singles]
            continue
        elif kind==43:singles=list(w.raw(w.word(0xa620),3))
        elif kind==48:
            if w.raw(0xb3bb,2)!=bytes.fromhex('ee04'):raise ValueError('RC-764 patch cycle')
            singles=[w(0xb368),w(0xb368)^w(0xb3bc),w(0xb36c),w(0xb36c)^w(0xb3bc)]
        elif kind==46:singles=[w(0x8913)]
        elif kind==10:singles=[w(0x9307),w(0x9312)]
        if count==1 and ink&15 and all(q%4==0 for q in singles):
            sets[kind]=[[(0,0,q,ink)] for q in singles]
    return sets


REVERSED=bytes(int(f'{b:08b}'[::-1],2) for b in range(256))


@lru_cache(65536)
def orientation(pair,flip):
    upper,lower=pair[:16],pair[16:]
    if flip&128:
        upper,lower=lower[:8][::-1]+lower[8:][::-1],upper[:8][::-1]+upper[8:][::-1]
    merged=upper+lower
    return merged.translate(REVERSED) if flip&64 else merged


def monochrome(bits,index):
    zero=bytes(8)
    return b''.join((part if index&1 else zero)+(part if index&2 else zero) for part in (bits[:8],bits[8:]))


def styled_pose(pose,sprite,inks):
    """8x16 pieces (y, 32-byte pair, palette, x) of a pose drawn by gofer_style."""
    from gofer_style import msx_pose,sprite_tones,sprite_palette,sprite_slots
    from assets import packed_tile
    pic,x0,y0=msx_pose(pose,sprite)
    group=sprite_palette(pic,inks)
    slots=sprite_slots(sprite_tones(pic),inks[group])
    h,w=slots.shape
    grid=np.zeros(((h+15)//16*16,(w+7)//8*8),np.uint8);grid[:h,:w]=slots
    out=[]
    for ty in range(0,grid.shape[0],16):
        for tx in range(0,grid.shape[1],8):
            tile=grid[ty:ty+16,tx:tx+8]
            if tile.any():
                out.append((y0+ty,packed_tile(tile[:8])+packed_tile(tile[8:]),group,x0+tx))
    return out


def install_actors(atlas,storage,db,palette,registers):
    src=source();colors=np.asarray(PAL,int)
    choices=RGB[np.frombuffer(palette,np.uint8)].astype(int);dist=(((colors[:,None,:]-choices[None,:,:])**2)*[3,5,2]).sum(axis=2)
    dist[:,::4]=1<<28
    ink=dist.argmin(axis=1)
    inks=[tuple(palette[4*i+1:4*i+4]) for i in range(4)]
    sheets=[];heads=[]
    for stage in range(1,12):
        sprite=src.sprites(stage);kinds=actor_frames(stage);frames={};need=set()
        for kind,poses in kinds.items():
            frames[kind]=[]
            for pose in poses:
                # Gradius II restyle (gofer_style): the MSX layers merge into
                # one sprite of three tones in one of the chapter's palettes.
                pieces=[]
                for y,pair,group,x in styled_pose(pose,sprite,inks):
                    key,flip=min((orientation(pair,v),v) for v in (0,64,128,192))
                    pieces.append((y,key,group|flip,x));need.add(key)
                frames[kind].append(pieces)
        # The Life Force player, Gradius II turret and its shot keep their
        # original register numbers. The fourth OBJ window varies by field.
        candidates=[];slots=[]
        for page,row in enumerate(atlas.pages):
            known={};vacant=[]
            for j in range(0,64,2):
                if j in atlas.free[page] and j+1 in atlas.free[page]:vacant.append(j);continue
                if j in atlas.free[page] or j+1 in atlas.free[page]:continue
                raw=row[j]+row[j+1]
                for flip in (0,64,128,192):
                    q=orientation(raw,flip)
                    if q in need:known.setdefault(q,(j,flip))
            candidates.append(known);slots.append(vacant)
        assigned={}
        for i,page in enumerate(registers[:3]):
            for key,(slot,flip) in candidates[page].items():assigned.setdefault(key,(1+64*i+slot,flip))
        rest=need-set(assigned)
        viable=[(len(rest-candidates[p].keys()),-len(rest&candidates[p].keys()),p)
                for p in range(len(atlas.pages)) if len(rest-candidates[p].keys())<=len(slots[p])]
        if not viable:raise ValueError(('RC-764 stage OBJ art',stage,len(rest),max(map(len,slots))))
        _,_,page=min(viable,key=lambda z:(*z[:2],z[2]!=registers[3],z[2]))
        for key,(j,flip) in candidates[page].items():assigned.setdefault(key,(193+j,flip))
        for key in sorted(need-set(assigned)):
            j=slots[page].pop(0);atlas.free[page].difference_update((j,j+1))
            atlas.pages[page][j:j+2]=[key[:16],key[16:]]
            pos=page*1024+j*16;atlas.cart[pos:pos+32]=key;assigned[key]=(193+j,0)
        rows=[];types=[];bytes_at={};art=bytearray()
        for kind,poses in frames.items():
            types.extend((kind,len(rows),len(poses)))
            for pose in poses:
                native=bytes([len(pose)])+b''.join(bytes((y&255,assigned[key][0],attr^assigned[key][1],x&255)) for y,key,attr,x in pose)
                if native not in bytes_at:bytes_at[native]=len(art);art.extend(native)
                rows.append(bytes_at[native])
        size=1+len(types)+1+2*len(rows)
        bank,base=storage.add(bytes(size+len(art)))
        payload=bytes([len(types)//3,*types,len(rows)])+b''.join(struct.pack('<H',base+size+r) for r in rows)+art
        storage.write(bank,base,payload)
        heads.append((bank,base&255,base>>8));sheets.append(page)
    w=src.win((1,2,3))
    velocity=w.word(0xa28d);limit=velocity
    acceleration=struct.unpack('<h',w.raw(0xa290,2))[0]
    if not velocity or not acceleration or velocity%abs(acceleration):raise ValueError('RC-764 wing integrator')
    y=0;cycle=[0]
    for tick in range(4*limit//abs(acceleration)):
        velocity+=acceleration
        if abs(velocity)==limit:acceleration=-acceleration
        y+=velocity
        cycle.append((y//256)&255)
    if len(cycle)!=33 or y or velocity!=limit:raise ValueError('RC-764 wing period')
    out=db('gofer_wing_curve',cycle[:-1])
    out+=f'GOFER_WING_CHANGE = {w.word(0xa27e)}\n'
    for name,pc in (('EARLY',0xa282),('LATE',0xa287)):
        speed=struct.unpack('<h',w.raw(pc,2))[0]
        if speed%256:raise ValueError('Fractional RC-764 wing speed')
        out+=f'GOFER_WING_{name} = {-speed//256}\n'
    out+=db('gofer_obj_bank3',sheets)
    for i,suffix in enumerate(('bank','lo','hi')):out+=db('gofer_art_'+suffix,[p[i] for p in heads])
    return out
