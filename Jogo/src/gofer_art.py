"""RC-764 boss character layers and target parameters, addressed from the cartridge."""
from functools import lru_cache
from types import SimpleNamespace
from PIL import Image
import numpy as np
from assets import cartridge, catalogue, encode_background
from asset_nemesis3_bosses import shapes
from asset_tile_layers import assemble
from asset_nemesis3_terrain_motion import pixel_grid
from extract_nemesis3_msx import BANKS_6,BANKS_20,PAL
from gofer_fields import source


class ShapeWindow:
    def __init__(self,w):
        self.w=w.word
        self.read=w

    def __call__(self,p):
        return self.read(p)


@lru_cache(1)
def shapes_from_rom():
    w=source().win((1,4,5))
    graph=ShapeWindow(source().win(BANKS_6))
    return {i:grid for i,_,_,_,_,grid in shapes(graph,w.word(0x7e20),w.word(0x7de2))}


@lru_cache(None)
def boss_vram(stage,kind):
    src=source()
    ram=bytearray(src.stage_vram(stage)[-1][1])
    w=src.win(BANKS_20)
    if kind!=13:
        at=w.word(0x6b1f+2*kind)
        src.graphics_list(ram,w,w.word(at))
        src.copies(ram,w,w.word(at+2),'guard')
    return ram


@lru_cache(1)
def boss_cards():
    row,raw=cartridge('MSX','nemesis3')
    material=catalogue(row,'chefes-do-cartucho')
    cards={}
    for a in material:
        d=a.get('details',{})
        if a['category'] not in ('chefes','formacoes-chefes') or d.get('hardware')!='msx1':continue
        k=d['boss']
        if k in cards:continue
        # The curated list selects the layers. Every matrix and pattern used
        # for the NES picture is decoded again from the selected cartridge.
        src=a['source'];ds=src['initial_descriptor'];start=ds['file_offset']
        rec=raw[start:start+10];base_y=rec[3]
        layers=d['layers_shape_x_y']
        grid,anchor=assemble([(x//8,y//8,shapes_from_rom()[t]) for t,x,y in layers],0 if k==7 else None)
        third=np.clip((np.arange(grid.shape[0])+base_y//8+anchor[1])//8,0,2)[:,None,None]
        pix=pixel_grid(boss_vram(d['stage'],k),grid,third)
        rgb=np.asarray(PAL,np.uint8)[pix]
        im=Image.fromarray(rgb)
        # Defeat conditions and multiple vulnerable components are represented
        # separately from the visual hull.
        cards[k]=(d['stage'],im,anchor,rec,a['id'])
    return cards

def packed_line(row):
    """Run and literal packets with an implicit output length supplied by PPU row."""
    row=bytes(row);out=bytearray();i=0
    def run(i):
        j=i+1
        while j<len(row) and row[j]==row[i]:j+=1
        return j-i
    while i<len(row):
        n=run(i)
        if n>=3:
            out.extend((n,row[i]));i+=n
        else:
            j=i+n
            while j<len(row) and run(j)<3:j+=run(j)
            out.append(128+j-i);out.extend(row[i:j]);i=j
    return bytes(out)


def battle_program(atlas,storage,db,final_field):
    import struct
    from gofer_tiles import NativePictures
    w=source().win((1,4,5));ink=NativePictures(atlas)
    inits={1:0xa10c,3:0xa2fa,4:0xa40a,6:0xa527,7:0xa737,8:0xb293,9:0xb01c,11:0xaa46,
           12:0xac8d,13:0xaf22,15:0xb58d,16:0xbd9f,17:0xb767}
    boxes={1:0xa158,3:0xa34a,4:0xa46b,15:0xb5d4,17:0xb7fb}
    refs={};report=[];final_tables=None
    for k,(stage,im,anchor,desc,origin) in boss_cards().items():
        # Keep the original tile scale. Large multipart hulls enter the screen
        # from the right. Their initial source origin can also be negative.
        left=max(0,min(160,((256-im.width)//8)*8))
        top=max(0,min(160,desc[3]+anchor[1]*8))
        if im.height+top>176:top=max(0,(176-im.height)//8*8)
        frame=Image.new('RGB',(256,176));frame.paste(im,(left,top))
        if k==16:
            from gofer_final import final_screen
            grid,attrs,pal,regs,changed,final_parts,final_tables=final_screen(final_field,db)
        else:
            grid,attrs,pal,regs,changed=ink.picture(frame,8,7)
        at=np.zeros((16,16),np.uint8);at[4:15]=attrs
        flags=at[::2,::2]+4*at[::2,1::2]+16*at[1::2,::2]+64*at[1::2,1::2]
        block=b''.join(packed_line(row) for row in grid)+packed_line(flags[2:].tobytes())
        def far(blob):return struct.pack('<BH',*storage.intern(blob))
        if k==14:hp=w(0xbacf)
        else:
            pos=inits[k]
            request=pos-2 if w(pos-2)==0x3e else pos+3
            if w(request)!=0x3e:raise ValueError(('Boss HP operand',k))
            hp=w(request+1)
        if k==8:hp=w(0xb2ab)
        # The common RC-764 collision routine checks a weak point relative to
        # the actor origin. Keep it distinct from the extents of the whole hull.
        if k in boxes:
            pc=boxes[k];dx=w(pc+4);dy=w(pc+1)
            px=left-anchor[0]*8+dx;py=top-anchor[1]*8+dy
        else:
            # Individual bosses set IX+13/14 (Y/X) in their initialization.
            start={14:0xbac7}.get(k,inits.get(k))
            raw=w.raw(start,110)
            def offset(index,fallback):
                pos=raw.find(bytes((0xdd,0x36,index)))
                return raw[pos+3] if pos>=0 else fallback
            dx=offset(0x14,im.width//2+anchor[0]*8)
            dy=offset(0x13,im.height//2+anchor[1]*8)
            px=left-anchor[0]*8+dx;py=top-anchor[1]*8+dy
        px=max(left,min(240,px));py=max(top,min(152,py))
        parts=[(px,py,16,16,hp)]
        if k==14:
            starts=w.word(0xbb22)
            parts=[]
            for i in range(3):
                d=w.word(starts+2*i)
                yy=w.word(d+3);xx=w.word(d+5)
                parts.append((max(40,min(232,xx-40)),yy+16,16,16,hp))
        if k==16:parts=final_parts
        head=bytes(regs[0])+pal+bytes([1,len(parts),0])+far(block)+bytes(regs[1])+bytes(regs[2])
        head+=b''.join(struct.pack('<hHBBB',*p) for p in parts)
        refs[k]=storage.intern(head);report.append(dict(id=k,stage=stage,source=origin,rows=grid.shape[0],
              columns=grid.shape[1],source_size=im.size,source_cells=im.width*im.height//64,
              regs=regs,parts=parts,changed_pixels=changed,header=head,rows_native=grid,attributes=flags))
    out=''
    for j,n in enumerate(('bank','lo','hi')):
        out+=db('gofer_guard_'+n,[([refs[i][0],refs[i][1]&255,refs[i][1]>>8][j] if i in refs else 0) for i in range(18)])
    by_id={r['id']:len(r['header'])-1 for r in report}
    out+=db('gofer_guard_size',[by_id.get(k,0) for k in range(18)])
    return out,report,final_tables


def native_actor_tables(db):
    from extract_nemesis3_msx import BANKS_19
    w=source().win(BANKS_19)
    out=db('gofer_gun',w.raw(0x7158,11))
    for i,key in ((1,'hp'),(2,'height'),(3,'width')):
        out+=db('gofer_actor_'+key,[0]+[w(0xa489+7*t+i) for t in range(1,75)])
    out+=db('gofer_wing_y',w.raw(0x7442,8))+db('gofer_wing_drop',w.raw(0x743a,8))
    retry=source().win(BANKS_19)
    out+=f'GOFER_FIRST_COLUMN = {retry.word(0xa970)}\n'
    out+=f'GOFER_VORTEX_COLUMN = {w.word(0x62ec)}\nGOFER_VORTEX_BEGIN = {w.word(0x85cf)}\n'
    out+=db('gofer_formation_time',w.raw(0x7088,4))
    out+=f'GOFER_GROUP_SIZE = {w(0x7066)}\nGOFER_METER_SIZE = {w(0x6a07)-1}\n'
    logic=source().win((1,2,3))
    timings=[logic(0x8fd4)]+[logic(logic.word(0x9006)+3*i) for i in range(1,logic(0x9000))]
    out+=f'GOFER_EXPLOSION_TICKS = {sum(timings)}\n'
    immune={logic(a) for a in (0x6a49,0x6a4d,0x6a51,0x6a55,0x6a59)}
    for pos in (0x6a3a,0x6a41):
        immune.update(range(logic(pos+1),logic(pos+1)+logic(pos+3)))
    out+=db('gofer_blue_target',[int(i not in immune) for i in range(75)])
    types=[0,w(0x72b4),w(0x72f4),w(0x7331),w(0x7365),0,w(0x73c1),w(0x7418),w(0x73eb),0,w(0x7223),w(0x7279),w(0x72b4)]
    out+=db('gofer_loose_actor',types)+db('gofer_loose_delay',[0,112,4,144,10,1,6,48,64,1,1,96,112])
    out+=db('gofer_opening_y',w.raw(0x73c5,8))+db('gofer_sweep_y',w.raw(0x72d3,8))
    return out

def shot_contacts(db):
    src=source();w=src.win((1,2,3));s=src.win((1,4,5))
    if any(w(pc)!=0xfe for pc in (0x65cb,0x65cf,0x65d3,0x65d6,0x65d9,0x65dc)) or w(0x65e0)!=0xd6:
        raise ValueError('RC-764 projectile impact branches')
    ignite=(w(0x65cc),w(0x65d0))
    pierce={w(0x65d4),w(0x65d7),w(0x65da)}|set(range(w(0x65e1),w(0x65e1)+w(0x65e3)))
    pierce.discard(w(0x65dd))
    lifetime=s(0x9262);size=s(0x9266)
    if size!=s(0x926a) or s(0x925a)!=15:raise ValueError('RC-764 flame dimensions')
    pattern_count=(s(0x92c2)-s(0x92c6))//s(0x92c0)
    if pattern_count!=3:raise ValueError('RC-764 flame pattern sequence')
    out=db('gofer_impact_rules',[2 if i in ignite else int(i in pierce) for i in range(25)])
    out+=f'GOFER_FLAME_LIFE = {lifetime}\nGOFER_FLAME_SIZE = {size}\n'
    out+=db('gofer_fire_offset',s.raw(s.word(0x92a0),8))
    out+=db('gofer_fire_slot',[2*((t//pattern_count)%4) for t in range(lifetime)])
    return out+db('gofer_fire_pose',[12+t%pattern_count for t in range(lifetime)])
