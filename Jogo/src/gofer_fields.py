"""RC-764 world maps, collision selectors, formation sectors and routes."""
from dataclasses import dataclass
from functools import lru_cache
import struct

import numpy as np
from PIL import Image
from assets import cartridge, encode_background
from asset_nemesis3_terrain_motion import pixel_grid
from extract_nemesis3_msx import Extractor, BANKS_6, BANKS_19, PAL, secret_entrances
from gofer_style import STYLED, field_background


@lru_cache(1)
def source():
    return Extractor(cartridge('MSX','nemesis3')[1])


def encounters(src, stage):
    w=src.win(BANKS_19)
    branch=w.word(0x60fc+2*(stage-1))
    if branch==0x611a:
        return [w(w.word(0x612c)+stage)]
    if branch==0x6163:
        return []
    if branch==0x61f5:
        return list(w.raw(w.word(0x6237),w(0x6256)))
    if branch==0x617c:
        return [w(0x6192)]
    if branch==0x619d:
        return [w(0x61b2),w(0x61be)]
    if branch==0x61c2:
        return [w(0x61d4)]
    raise ValueError(('Stage controller',stage,branch))


def records(window,table,index,step):
    p=begin=window.word(table+2*index)
    while window.word(p)!=65535:
        p+=step
        if p-begin>4096:raise ValueError(('Unterminated RC-764 events',table,index))
    return window.raw(begin,p-begin)


@dataclass
class Course:
    number:int
    start:int
    end:int
    stop:int
    last:int
    codes:np.ndarray
    walls:np.ndarray
    image:Image.Image
    graphics:list
    animations:list
    checkpoint:int
    ground:bytes
    mobiles:bytes
    loose:bytes
    groups:bytes
    doors:bytes
    pieces:bytes
    bosses:list


def course(stage):
    src=source()
    w=src.win(BANKS_19)
    meta,rows,_=src.terrain(stage)
    limits=src.limits(stage)
    start,end,stop=(limits[k] for k in ('map_start','map_end','word_e425'))
    # Stage 4's camera runs behind the boss rush, over the recurring star
    # field. Stage 11 restarts the scroll after the boss (p01:61E1).
    last=max(end-1 if meta['has_map'] else 0, w.word(0x61e2) if stage==11 else 0,
             stop if stop!=65535 else 31)
    width=(last+4)//4*4
    ids=np.zeros((24,width),np.uint8)
    for x in range(width):
        if start<=x<end:
            ids[:22,x]=[row[x-start] for row in rows]
        else:
            row=w(w.word(0x540a)+(x&31))
            if 1<=row<=22:ids[row-1,x]=w(0x5422)+(row&1)
    if stage==1:
        from gofer_walkers import paint_incoming
        paint_incoming(ids,records(w,0xa696,0,3))
    gfx=src.stage_vram(stage)
    changes=src.stage_changes(stage)
    _,anim=src.animation_list(stage)
    intervals={0,width}
    intervals.update(p for p,_ in gfx if 0<p<width)
    intervals.update(p for _,p in anim if 0<p<width)
    switches=sorted(intervals)
    index=np.zeros((192,width*8),np.uint8)
    walls=np.zeros_like(ids,bool)
    thirds=np.minimum(np.arange(24)//8,2)[:,None,None]
    for a,b in zip(switches,switches[1:]):
        j=max(i for i,(x,_) in enumerate(gfx) if x<=a)
        program=next(ptr for ptr,until in anim if a<until)
        vram=src.vram_at_step(gfx[j][1],src.animation(program),0)
        index[:,8*a:8*b]=pixel_grid(vram,ids[:,a:b],thirds)
        threshold=changes[j-1]['background_char'] if j else w(w.word(0x5cec)+stage)
        walls[:22,a:b]=ids[:22,a:b]>=threshold
    picture=Image.fromarray(np.asarray(PAL,np.uint8)[index])
    count=(last//32)+1
    ground=records(src.win(BANKS_6),0x8000,stage-1,3)
    mob=records(w,0xa000,stage-1,4)
    loose=w.raw(w.word(0xa27c+2*(stage-1)),count) if stage!=4 else b''
    # The terminal warp starts on reaching the stop. The table read is still
    # recorded at that boundary even for a boss-only or otherwise idle tick.
    grp=w.raw(w.word(0xa347+2*(stage-1)),count) if 3<=stage<=9 else b''
    addr,doors=secret_entrances(src,stage)
    doorbytes=w.raw(addr,len(doors)*4)
    return Course(stage,start,end,stop,last,ids,walls,picture,changes,anim,w.word(w.word(0xa963)+2*stage),ground,mob,loose,grp,
                  doorbytes,records(w,0xa696,stage-1,3),encounters(src,stage))


def compile_courses(atlas,storage):
    from latis_fields import store_grid
    def add(material):
        return struct.pack('<BH',*storage.intern(material))
    fields={}
    material=[]
    for stage in range(1,12):
        f=course(stage)
        grid,attrs,sheet,palette=encode_background(f.image,max_tiles=None)
        if stage in STYLED:
            # Gradius II restyle (gofer_style). Its patterns are new in CHR,
            # so it gets 90% of the direct conversion's tile count (all of it
            # for the star-only fields): the bands then take fewer free slots
            # than before.
            n=int(grid.max())+1
            grid,attrs,sheet,palette=field_background(f,n if n<32 else n*9//10)
        mapped=np.empty_like(grid,dtype=np.uint8)
        decks=[None]*12
        for band in range(12):
            rows=grid[2*band:2*band+2]
            ids=sorted(set(map(int,rows.flat))|{0})
            patterns=[sheet[16*n:16*n+16] for n in ids]
            material.append((stage,band,ids,patterns))
        fields[stage]=dict(source=f,grid=grid,attributes=attrs,sheet=sheet,palette=palette,
                           mapped=mapped,regs=decks)
    # Each two-row band has its own mapper IRQ. Allocate the densest
    # hardware windows first, independently of their adjacency in the map.
    def blank_zero(p):
        return not any(atlas.pages[p][0])
    for stage,band,ids,patterns in sorted(material,key=lambda q:-len(q[-1])):
        field=fields[stage]
        placement=atlas.assign(patterns)
        if placement is None:
            raise ValueError(('RC-764 field CHR',stage,band,len(patterns),sum(map(len,atlas.free))))
        regs,lut=placement
        if band==10 and len(set(regs))==4 and not any(map(blank_zero,regs)):
            # Band 10 needs a page with a blank tile 0 (see below): fit the
            # band in three pages and give the first register to such a page.
            three=atlas.assign(patterns,3)
            if three is None:
                raise ValueError(('RC-764 band 10 in three pages',stage,len(patterns)))
            z=next(p for p in range(len(atlas.pages)) if blank_zero(p) and 0 not in atlas.free[p])
            regs=[z]+list(three[0])
            lut={pat:64+i for pat,i in three[1].items()}
        field['regs'][band]=regs
        rows=slice(2*band,2*band+2)
        trans=np.zeros(int(field['grid'].max())+1,np.uint8)
        for name,raw in zip(ids,patterns):trans[name]=lut[raw]
        field['mapped'][rows]=trans[field['grid'][rows]]
    for field in fields.values():
        # Nametable rows 22-23 stay at tile 0 (the column writer stops at row
        # 21), and their first line is drawn before the panel split with
        # band 10's pages. Put a page whose tile 0 is blank in band 10's first
        # register, or that tile shows as a dotted line above the panel.
        regs=list(field['regs'][10])
        k=next((i for i,p in enumerate(regs) if blank_zero(p)),None)
        if k is not None:
            order=[regs[k]]+[p for i,p in enumerate(regs) if i!=k]
        elif len(set(regs))<4:
            # A spare register (the band needs fewer than four pages) takes
            # any page with a blank tile 0.
            z=next(p for p in range(len(atlas.pages)) if blank_zero(p) and 0 not in atlas.free[p])
            order=[z]+list(dict.fromkeys(regs))
            order+=[order[1]]*(4-len(order))
        else:
            raise ValueError(('RC-764 band 10 has no blank tile 0',field['source'].number,regs))
        atlas.free[order[0]].discard(0)
        where=[order.index(p) for p in regs]
        rows=field['mapped'][20:22]
        rows[:]=np.asarray(where,np.int32)[rows//64]*64+rows%64
        field['regs'][10]=order
    for f in fields.values():
        src=f['source'];stage=src.number;regs=f['regs']
        blocks,strips,sb,upper,dictionary=store_grid(f['mapped'],f['attributes'],src.walls,storage)
        paths=[]
        if stage==4:paths=[(5,b) for b in src.bosses]
        elif stage==9:paths=[(1,source().win(BANKS_19).word(0x618a)),(8,src.bosses[0]),(1,src.stop)]
        else:
            paths=[(1,src.stop)]+[(5,b) for b in src.bosses]
            if stage==11:paths.append((1,src.last))
        def packet(records):
            return add(b''.join(struct.pack('<BHH',kind,param,0) for kind,param in records)+b'\0')
        blank=int(f['mapped'][23,0])
        # Page B row 5 shows this cell with band 10's patterns, then with the
        # panel's blank pages (lat_floor_column, lat_irq).
        # lat_floor_column puts this cell on page B row 4, shown under the
        # panel's blank pages (lat_irq): it must be below the panel page.
        if blank>=0xc0:raise ValueError(('RC-764 empty cell',stage,blank))
        head=bytes(regs[0])+f['palette']+struct.pack('<HHHHB',0,0,src.codes.shape[1],24,sb)
        head+=upper+dictionary+packet(paths)+add(src.loose or b'\0')
        head+=add(src.ground+b'\xff\xff')+add(src.mobiles+b'\xff\xff')+add(src.doors+b'\xff\xff')
        head+=struct.pack('<HBBB',src.checkpoint,source().win(BANKS_19)(0x5cf4+stage),blank,blocks)
        head+=bytes(regs[4])+bytes(regs[8])+add(src.groups or b'\0')+add(src.pieces+b'\xff\xff')
        head+=bytes(regs[2])+bytes(regs[6])+bytes(regs[10])
        head+=b''.join(bytes(regs[i]) for i in range(1,12,2))
        assert len(head)==105
        f.update(address=add(head),paths=paths,header=head,strips=strips,blocks=blocks)
    return [fields[n] for n in range(1,12)]
