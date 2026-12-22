"""Build the fifth field from Nemesis' native map, object scripts and graphics tables."""
import struct
import sys
from functools import lru_cache

import numpy as np
from PIL import Image

from assets import BASE, RGB, cartridge, encode_background, pack_columns, packed_tile
from asset_rom import sprite16, tms_pose
from stage4 import descriptors, directory
from stone_field import classic_frames, curve_frames
from field_effects import FIRST_PAIR
from flight_combat import opaque


class Source:
    def __init__(self, data):
        self.data=data

    def byte(self, at):
        return self.data[at-0x4000]

    def word(self, at):
        return struct.unpack_from('<H',self.data,at-0x4000)[0]

    def block(self, at, n):
        return self.data[at-0x4000:at-0x4000+n]

    def operand(self, at, opcode, wide=False):
        if self.byte(at)!=opcode:
            raise ValueError(('Stage 5 MSX opcode',hex(at),hex(opcode)))
        return self.word(at+1) if wide else self.byte(at+1)


@lru_cache(maxsize=1)
def native():
    row,raw=cartridge('MSX','gradius')
    sys.path.insert(1,str(BASE/'vendor/msx-gradius/tools'))
    import graficos as g
    src=Source(raw)
    vram=g.caracteres_de_la_fase(raw,5)
    base=src.operand(0x4259,0x21,True)+5*6
    for pos in (base,base+3):
        addr=src.word(pos)
        g.descomprime(raw,vram,g.banco_de(addr,g.GRAFICOS),addr,0x1800+8*src.byte(pos+2))
    addr=src.operand(0x4284,0x11,True)
    g.descomprime(raw,vram,g.banco_de(addr,g.GRAFICOS),addr,src.operand(0x4281,0x21,True))
    return row,src,g,vram


def flying_art():
    row,src,g,vr=native()
    desc=src.operand(0x6af5,0x11,True)
    def sprite(kind, pat, col=None):
        if col is None:
            col=src.byte(desc+4*kind+2)
        return (f"{row['id']}/fase-5/TMS/{pat:02X}/{col}",
                tms_pose([(0,0,sprite16(vr,pat),col)],g.PALETA))
    art=[*curve_frames(),*[sprite(4,src.byte(pc)) for pc in (0xa877,0xa881,0xa89d)],
         *classic_frames(range(0x7d,0x81),0)]
    # 12..15 oscillating obstacle, 16 aimed projectile, 17..28 the three colours
    # of the four-frame spiral, 29..46 the two poses of the three-piece enemy,
    # 47..48 the two individual forms after it separates.
    art += [sprite(27,p) for p in dict.fromkeys(src.block(src.operand(0xb918,0x21,True),8))]
    art += [sprite(28,src.byte(desc+28*4+1))]
    spiral=src.block(src.operand(0xba0a,0x21,True),4)
    for ink in (src.byte(desc+4*29+2),src.operand(0xba2f,6),src.operand(0xba2f,6)+1):
        art += [sprite(29,p,ink) for p in spiral]
    triple=src.block(src.operand(0xbc6c,0x21,True),3)+src.block(src.operand(0xbc71,0x21,True),3)
    for ink in (src.byte(desc+4*30+2),src.operand(0xbc8b,0x3e),src.operand(0xbc8f,0x3e)):
        art += [sprite(30,p,ink) for p in triple]
    if src.block(0xbd3e,3)!=bytes.fromhex('dd 36 0c'):
        raise ValueError('Native split animation initializer')
    art += [sprite(31,src.byte(0xbd41)^i) for i in (0,4)]
    from enemy_art import formation
    for attr in (0,128):
        for record in range(0x22,0x1d,-1):
            origin,image=formation(9,record,attr,2)
            art.append((origin['id'],image))
    return art


def scripts():
    _,s,_,_=native()
    turret_ptr=s.word(s.operand(0x90d4,0x21,True)+10)
    mounts=[]
    while s.word(turret_ptr)!=0xffff:
        mounts.append((s.word(turret_ptr),s.byte(turret_ptr+2)))
        turret_ptr+=3
    floor=s.operand(0xb8a1,0x21,True)
    obstacles=[]
    while s.word(floor)!=0xffff:
        a,b=s.block(floor,2)
        obstacles.append((a+256*(b&3),(b>>2)&31))
        floor+=2
    ptr=s.operand(0xb4bf,0x21,True)
    installations=[]
    while s.word(ptr)!=0xffff:
        col,y,flags=struct.unpack('<HBB',s.block(ptr,4))
        kind=(flags&15)+1
        start=s.operand(0xb501,0x36) if kind<5 else s.operand(0xb4af,0x3e)
        left=col-31+start//8
        if kind<5:
            width,height=5,5
        else:
            address=s.word(s.operand(0xb420,0x21,True)+2*(kind-5))
            height,width=s.block(address,2)
        installations.append((col,y,kind,flags>>4,left,width,height))
        ptr+=4
    # Normal entry sets E111 to (stage - 1) on the first loop, at $41A3.
    if s.block(0x41aa,9)!=bytes.fromhex('3d 47 3a 6a e0 87 87 80 fe'):
        raise ValueError('MSX stage difficulty initializer')
    d=5-1
    p=s.operand(0xa390,0x21,True)
    constants={'S5_STOP':s.word(0x4499+5*6+4),'S5_END':s.operand(0x6edf,0x21,True),
               'S5_ORBIT_TIME':(d+s.operand(0xb94e,0xc6))*s.operand(0xb951,0x1e),
               'S5_SPLIT_TIME':(d+s.operand(0xbb9d,0xc6))*s.operand(0xbba0,0x1e),
               'S5_ORBIT_GAP':s.operand(0xb95c,0xd6)-d,'S5_SPLIT_GAP':s.operand(0xbbac,0xd6)-2*d,
               'S5_OBSTACLES':len(obstacles),'S5_INSTALLATIONS':len(installations),'S5_MOUNTS':len(mounts)}
    ts={'s5_sectors':s.block(s.word(p+10),16),
        's5_ob_lo':[x&255 for x,_ in obstacles],'s5_ob_hi':[x>>8 for x,_ in obstacles],
        's5_ob_type':[v for _,v in obstacles],
        's5_ob_y':s.block(0xb89e,3),'s5_disc_cycle':[(p-0xf0)//4+12 for p in s.block(0xb93e,8)]}
    ts.update(s5_mount_lo=[col&255 for col,_ in mounts],s5_mount_hi=[col>>8 for col,_ in mounts],
              s5_mount_y=[40+8*(flags&31) for _,flags in mounts],
              s5_mount_side=[5 if flags&32 else 0 for _,flags in mounts],
              s5_mount_drop=[1+(flags>>7) if flags&64 else 0 for _,flags in mounts],
              s5_mount_clock=s.block(s.operand(0x9181,0x21,True),64))
    for key,add_pc,scale_pc in (('orbit',0xb94e,0xb951),('split',0xbb9d,0xbba0)):
        durations=[(rank+s.operand(add_pc,0xc6))*s.operand(scale_pc,0x1e) for rank in range(16)]
        ts['s5_'+key+'_time_l']=[v&255 for v in durations]
        ts['s5_'+key+'_time_h']=[v>>8 for v in durations]
    ts['s5_orbit_delay']=[s.operand(0xb95c,0xd6)-rank for rank in range(16)]
    ts['s5_split_delay']=[s.operand(0xbbac,0xd6)-2*rank for rank in range(16)]
    ts['s5_squad_delay']=[s.operand(0xa4a0,0xd6)-2*rank for rank in range(16)]
    ts['s5_tracker_count']=s.block(0xa4aa,16)
    ts['s5_shot_delay']=s.block(s.operand(0x6b88,0x21,True),16)
    ts['s5_rest_delay']=[s.operand(0xb1f5,0x3e)-(rank>>1) for rank in range(16)]
    speed=s.operand(0xb8f6,0x21,True)
    vel=[s.word(speed+2*(i>>1))*(-1 if i&1 else 1)&65535 for i in range(8)]
    ts['s5_disc_vyl']=[v&255 for v in vel]
    ts['s5_disc_vyh']=[v>>8 for v in vel]
    for name,pc,n in [('orbit_entry',0xb991,8),('split_entry',0xbbdc,4)]:
        table=s.operand(pc,0x21,True)
        ts['s5_'+name+'_x']=s.block(table,2*n)[1::2]
        ts['s5_'+name+'_y']=s.block(table,2*n)[::2]
    table=s.operand(0xb9c9,0x21,True)
    for k,name in enumerate(('cy','cx','period','dir')):
        ts['s5_orbit_'+name]=s.block(table,40)[k::4]
    for name,table,n in [('orbit',0xbb6d,10),('split',0xbc43,4),('shard',0xbd71,3),('fan',0xb26a,16)]:
        for k,name2 in enumerate(('vyl','vyh','vxl','vxh')):
            ts['s5_'+name+'_'+name2]=s.block(table,n*4)[k::4]
    for k,name in enumerate(('dy','dx')):
        ts['s5_gun_'+name]=s.block(0xb3c7,8)[k::2]
    for i,name in enumerate(('trigger','y','kind','steps','left','width','height')):
        vs=[e[i] for e in installations]
        ts['s5_'+name]=[v&255 for v in vs]
        if name in ('trigger','left'):
            ts['s5_'+name+'_hi']=[v>>8 for v in vs]
    return constants,ts,installations


def background_frames(entries):
    _,s,g,vr=native()
    grid=np.array(g.mapa_de_la_fase(s.data,5),dtype=np.uint8)
    frames=[]
    for col,y,kind,_,left,w,h in entries:
        shape=(h,w)
        under=grid[y//8:y//8+h,left:left+w].copy()
        if under.shape!=shape:
            raise ValueError(('Installation outside native field',col,shape))
        form=[under]
        if kind<5:
            for i in range(6):
                ptr=s.word(0xb537+2*(6*(kind-1)+i))
                form.append(np.frombuffer(s.block(ptr,w*h),np.uint8).reshape(shape))
        else:
            for variation in (0,4):
                ptr=s.word(0xb749+2*(kind-5+variation))
                nh,nw=s.block(ptr,2)
                if (nh,nw)!=shape:
                    raise ValueError(('Native destroyed mount dimensions',col))
                form.append(np.frombuffer(s.block(ptr+2,nw*nh),np.uint8).reshape(shape))
        frames.append(form)
    return grid,frames


def tile_encoder(room, entries, frames, grid):
    _,s,g,vr=native()
    reference=grid.copy()
    for (_,y,_,_,x,w,h),variants in zip(entries,frames):
        reference[y//8:y//8+h,x:x+w]=variants[-1 if len(variants)>3 else 1]
    _,attributes,_,palette=encode_background(g.dibuja_mapa(vr,reference.tolist()))
    colors=RGB[np.asarray(list(palette))].astype(np.int32).reshape(4,4,3)
    patterns={bytes(16):0}
    @lru_cache(maxsize=None)
    def tile(msx,band,group):
        canvas=Image.new('RGB',(8,8))
        g.dibuja_caracter(canvas.load(),vr,msx,0,0,band)
        difference=np.asarray(canvas).astype(np.int32)[:,:,None,:]-colors[group]
        out=packed_tile(((difference**2*[3,5,2]).sum(axis=3)).argmin(axis=2))
        return patterns.setdefault(out,len(patterns))
    def mapped(local,left,top):
        return np.array([[tile(int(t),int((y+top)//8),int(attributes[(top+y)//2,(left+x)//2]))
                          for x,t in enumerate(row)] for y,row in enumerate(local)],dtype=np.uint8)
    base=mapped(grid,0,0)
    converted=[]
    for (_,py,kind,_,x,w,h),variants in zip(entries,frames):
        pack=[]
        for v in variants:
            ids=mapped(v,x,py//8).tobytes()
            solid=bytes(sum(int(0<t<0x77)<<k for k,t in enumerate(row)) for row in v)
            pack.append(ids+solid)
        converted.append(pack)
    if len(patterns)>190:
        raise ValueError(('Field CHR exceeds the HUD boundary',len(patterns)))
    room.update(palette=palette,chr=b''.join(patterns).ljust(4096,b'\0'),
                columns=pack_columns(base,attributes,(grid>0)&(grid<0x77)))
    return converted


def compile_background(room,db):
    k,t,entries=scripts()
    grid,frames=background_frames(entries)
    compiled=tile_encoder(room,entries,frames,grid)
    names=[];blocks={};first=[];ptrs=[]
    for group in compiled:
        first.append(len(ptrs))
        for block in group:
            key=blocks.setdefault(block,f's5_cells_{len(blocks)}')
            ptrs.append(key)
    text=''.join(db(key,block) for block,key in blocks.items())
    text+=directory('s5_frames',ptrs)+db('s5_base_frame',first)
    return text,k,t,entries


def guns_art():
    _,s,g,vr=native()
    def picture(offset,top,rows,first):
        pic=Image.new('RGB',(32,32))
        for y in range(rows):
            for x in range(4):
                tile=s.byte(offset+4*(first+y)+x)
                g.dibuja_caracter(pic.load(),vr,tile,8*x,8*y,(top+y)//8)
        rgb=np.asarray(pic)
        return Image.fromarray(np.dstack((rgb,255*np.any(rgb,axis=2).astype(np.uint8))))
    # The MSX tile pages can differ by height. Keep the visible band at each
    # extension position, including when a moving gun crosses a page boundary.
    cache={};images=[];lookup=[]
    for entry in scripts()[2]:
        _,y,kind,travel,*_=entry
        if not 5<=kind<=8:
            lookup.append(None)
            continue
        top=y//8+int.from_bytes(bytes([s.byte(0xb3c7+2*(kind-5))]),'little',signed=True)//8
        ascending=kind&1
        seq=[]
        for step in range(4+travel):
            rows=min(4,1+step)
            at=top-step if ascending else top+max(0,step-3)
            first=0 if ascending or rows==4 else 4-rows
            pic=picture(0xb729,at,rows,first)
            ident=cache.get(pic.tobytes())
            if ident is None:
                ident=len(images);cache[pic.tobytes()]=ident;images.append(pic)
            seq.append(ident)
        for ptr in (0xb729,0xb739):
            # In state 1 the last count changes mode without the final 8px step.
            at=top-(3+travel-1) if ascending else top+travel-1
            pic=picture(ptr,at,4,0)
            ident=cache.get(pic.tobytes())
            if ident is None:
                ident=len(images);cache[pic.tobytes()]=ident;images.append(pic)
            seq.append(ident)
        lookup.append(seq)
    return images,lookup

def pack_actors(room,palette,objects,protected,pictures,*,allow_background=True,background_pairs=None,prefer=None):
    """An 8x16 OAM entry may select either resident 4 KiB pattern table.

    prefer: an OBJ page (0-2) whose free pairs are filled before the others, so
    that a set whose own sprites fit in it leaves the other pages equal to the
    sheet it was copied from (build.py then maps them to that sheet)."""
    bg=bytearray(room['chr'])
    obj=bytearray(objects)
    sheets=(bg,obj)
    palettes=RGB[np.array(list(palette))&63].astype(np.int32).reshape(4,4,3)[:,1:]
    free=[];installed={}
    for which,sheet in enumerate(sheets):
        choices=background_pairs if which==0 and background_pairs is not None else range(FIRST_PAIR if which==0 else 96)
        if which==1 and prefer is not None:choices=sorted(choices,key=lambda pair:(pair//32!=prefer,pair))
        for pair in choices:
            segment=bytes(sheet[pair*32:pair*32+32])
            if (which==0 and allow_background and not any(segment) and pair>0) or (which==1 and pair not in protected):
                free.append((which,pair))
            else:
                if which or allow_background:
                    installed.setdefault(segment,pair*2+which)
    poses=[]
    for image in pictures:
        pixels=np.asarray(image);pose=[]
        for y in range(0,image.height,16):
            for x in range(0,image.width,8):
                part=pixels[y:y+16,x:x+8];visible=part[:,:,3]>0
                if not visible.any():continue
                err=((part[:,:,:3].astype(np.int32)[:,:,None,None,:]-palettes)**2*[3,5,2]).sum(axis=4)
                pal=int(err.min(axis=3)[visible].sum(axis=0).argmin())
                indices=np.where(visible,1+err[:,:,pal].argmin(axis=2),0)
                for flip,raster in ((0,indices),(64,indices[:,::-1]),(128,indices[::-1]),(192,indices[::-1,::-1])):
                    key=packed_tile(raster[:8])+packed_tile(raster[8:])
                    if key in installed:break
                else:
                    if not free:raise ValueError(('No more field sprite pairs',len(poses),len(pictures)))
                    which,pair=free.pop(0);flip=0;key=packed_tile(indices[:8])+packed_tile(indices[8:])
                    installed[key]=pair*2+which;sheets[which][pair*32:pair*32+32]=key
                pose.append((y-image.height//2,installed[key],pal|flip,x-image.width//2))
        if not pose:raise ValueError('Blank fifth-field actor pose')
        poses.append(pose)
    for pose,image in zip(poses,pictures):
        splat=set()
        for b,sheet in enumerate(sheets):
            splat|=opaque([v for v in pose if v[1]&1==b],sheet)
        y,x=np.asarray(image)[:,:,3].nonzero()
        if splat!=set(zip(x-image.width//2,y-image.height//2)):raise ValueError('Stage 5 OAM silhouette')
    room['chr']=bytes(bg)
    return bytes(obj),poses

def fifth_art(palette):
    """MSX actors and rising guns of the field, redrawn in the Gradius II style.

    The redraw is voted per stored 8x16 piece (flips included), so the field
    needs no more sprite patterns than the nearest-colour conversion.
    """
    from g2_sprites import restyle_art
    art=flying_art()
    guns,indices=guns_art()
    gun_keys=[(f"msx-gradius/fase-5/gun-{i}",im) for i,im in enumerate(guns)]
    # One ramp per object and MSX ink: the spiral and the three-piece enemy
    # keep their colour variants apart, every gun extension shares one ramp.
    def group(key):
        if '/gun-' in key:return 'gun'
        pat,ink=key.split('/')[-2:]
        return {0xa:'spiral',0xb:'tracker',0xc:'shot',0xd:'triple',0xe:'triple',0xf:'obstacle'}[int(pat,16)>>4]+'/'+ink
    groups={key:group(key) for key,_ in art+gun_keys if 'msx-' in key}
    redrawn=restyle_art(art+gun_keys,palette=palette,flips=True,groups=groups)
    return redrawn[:len(art)],[im for _,im in redrawn[len(art):]],indices

def compile_fifth(room,palette,objects,protected,db):
    bg,c,t,entries=compile_background(room,db)
    art,guns,indices=fifth_art(palette)
    early_images=[im for _,im in art[:17]+art[49:]]
    obj,early=pack_actors(room,palette,objects,protected,early_images+guns)
    # An aimed projectile from the last organic wall may enter the first hold.
    carried={t//2 for _,t,_,_ in early[16] if t&1}
    late_base=bytearray(objects)
    for pair in carried:late_base[pair*32:pair*32+32]=obj[pair*32:pair*32+32]
    # The later hold's own sprites fit in the third OBJ page, so its second page stays the ship sheet's.
    late,formation=pack_actors(room,palette,late_base,protected|carried,[im for _,im in art[17:49]],prefer=2)
    poses=early[:17]+formation+early[17:]
    shapes=descriptors('s5_shapes',poses,db)
    gs=[];starts=[]
    for seq in indices:
        starts.append(len(gs))
        if seq:gs.extend(len(art)+i for i in seq)
    t['s5_gun_seq']=gs;t['s5_gun_seq_start']=starts
    _,src,_,_=native()
    # 8.8 steering by the independent X/Y distance magnitudes (p02:$95EB).
    turn=struct.unpack('<256H',src.block(0x9657,512))
    t['s5_steer_lo']=[w&255 for w in turn];t['s5_steer_hi']=[w>>8 for w in turn]
    t['s5_native_row']=[y//8 for _,y,*_ in entries]
    t['s5_stride']=[w*h for _,_,_,_,_,w,h in entries]
    t['s5_mouth_dx']=src.block(0xb368,8)[1::2]
    txt=''.join(f'{k} = {v}\n' for k,v in c.items())
    txt+=''.join(db(k,v) for k,v in t.items())
    txt+=shapes
    # Resident scenery data has its own $C000 window during tile/collision lookups.
    for k in ('trigger','trigger_hi','kind','steps','left','left_hi','width','height','y','native_row','stride','gun_dx','gun_dy','mouth_dx','gun_seq_start','fan_vyl','fan_vyh','fan_vxl','fan_vxh'):
        bg+=db('sc5_'+k,t['s5_'+k])
    bg+=db('sc5_gun_seq',[v-len(art) for v in gs])+descriptors('sc5_guns',poses[len(art):],db)
    lanes=[[] for _ in range(room['width'])]
    for i,(_,_,_,_,left,w,_) in enumerate(entries):
        for x in range(left,left+w):lanes[x].append(i+1)
    if max(map(len,lanes))!=2:raise ValueError('Stage 5 column candidate capacity')
    for i in range(2):bg+=db('sc5_at_column_'+str(i),[(v+[0,0])[i] for v in lanes])
    # The two central columns of the rising gun use solid MSX characters.
    for addr in (0xb729,0xb739):
        if any(sum(int(0<v<0x77)<<i for i,v in enumerate(src.block(addr+4*r,4)))!=6 for r in range(4)):
            raise ValueError('Stage 5 turret collision changes inside its pattern')
    for i in range(5):
        txt+=db(f's5_radius_{i}',[(v*(255-i))>>8 for v in range(256)])
    txt+=directory('s5_radius',[f's5_radius_{i}' for i in range(5)])
    masks=[]
    for _,im in art[12:]:
        alpha=np.asarray(im)[:,:,3]!=0
        masks.append(bytes(sum(int(alpha[y,x+k])<<k for k in range(8)) for x in (0,8) for y in range(16)))
    return (obj,late),txt,bg,masks,{'sources':[k for k,_ in art],'constants':c,'installations':[list(x) for x in entries]}
