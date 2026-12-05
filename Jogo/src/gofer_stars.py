"""RC-764 p28:BBE9 star tunnel. The NES supplies a reproducible refresh-register sequence."""
import struct
import numpy as np
from assets import RGB,packed_tile
from extract_nemesis3_msx import BANKS_26,PAL
from gofer_fields import source


def source_material():
    src=source();scene=src.win(BANKS_26);logic=src.win((1,2,3));angles=src.win((1,2,22))
    center=scene.word(0xbbea)
    cy,cx=center&255,center>>8
    edges=list(struct.iter_unpack('BB',scene.raw(0xbca7,32)))
    colors=scene.raw(0xbd07,8)
    state=0x763
    def refresh():
        nonlocal state
        state=((state>>1)^(0xb400 if state&1 else 0))&65535
        return state&127
    seeds=[]
    for y,x in edges:
        x+=refresh()&scene(0xbc9d);y+=refresh()&scene(0xbca3)
        speed=(refresh()&scene(0xbcca))+scene(0xbccc)
        angle=angles(0xbb06+(abs(y-cy)&240)+(abs(x-cx)>>4))
        amplitude=logic.word(0x63cf)
        def step(a,d):return (logic(amplitude+a)*speed//32)*(1 if d>=0 else -1)
        seeds.append((y,x,step(angle,y-cy),step(63-angle,x-cx),colors[refresh()&7]))
    v=bytearray(16384);src.rle_with_address(v,scene,scene.word(0xbe35))
    masks=[]
    for at in (0xbcf5,0xbdb1,0xbd9d):
        n=scene(at);raw=v[0x1800+8*n:0x1800+8*n+32]
        bits=np.unpackbits(np.frombuffer(raw,np.uint8)).reshape(2,16,8)
        if np.any(bits[1]):raise ValueError('Star exceeds a native 8x16 sprite')
        masks.append(bits[0])
    return (cy,cx),seeds,masks


def star_tables(atlas,pilot_palette,db):
    (cy,cx),seeds,masks=source_material()
    pairs=[packed_tile(pattern[:8]*ink)+packed_tile(pattern[8:]*ink) for ink in (1,3) for pattern in masks]
    def placements(page,pending):
        free=atlas.free[page];cells=atlas.pages[page];placed=[];total=0
        for idx in pending:
            p=pairs[idx]
            options=[]
            for n in range(0,64,2):
                if any(slot==n for _,slot in placed):continue
                costs=[cells[n+i]!=p[16*i:16*i+16] for i in range(2)]
                if all(not changed or n+i in free for i,changed in enumerate(costs)):
                    options.append((sum(costs),sum(n+i in free for i in range(2)),n))
            if options:
                added,_,n=min(options);total+=added;placed.append((idx,n))
        return -len(placed),total,page,placed
    pending=list(range(len(pairs)));pages=[];tiles=[0]*len(pairs)
    while pending and len(pages)<4:
        _,_,page,placed=min(placements(page,pending) for page in range(len(atlas.pages)) if page not in pages)
        if not placed:break
        for idx,n in placed:
            pair=pairs[idx];tiles[idx]=64*len(pages)+n+1;pending.remove(idx)
            for i in range(2):
                t=n+i;p=pair[16*i:16*i+16];at=page*1024+16*t
                atlas.pages[page][t]=p;atlas.cart[at:at+16]=p;atlas.free[page].discard(t)
        pages.append(page)
    if pending:raise ValueError(('Native RC-764 star windows',pages,pending))
    pages.extend([pages[0]]*(4-len(pages)))
    ys,xs,vy,vx,colors=zip(*seeds)
    original=(14,4,6,10,15)
    def color(msx):
        delta=RGB.astype(np.int32)-PAL[msx]
        return int(np.argmin(np.sum(delta*delta*np.array([3,5,2]),axis=1)))
    inks=[color(k) for k in original]
    inks[-1]=0x30  # the NES has identical white entries
    out=f'GOFER_STAR_X = {cx}\nGOFER_STAR_Y = {cy}\n'
    out+=db('gofer_star_pages',pages)+db('gofer_star_tiles',tiles)
    for k,p in enumerate((1,5,9,13,3)):
        out+=f'GOFER_TUNNEL_INK_{k} = {inks[k]}\nGOFER_PILOT_INK_{k} = {pilot_palette[p]}\n'
    for name,data in (('sx',xs),('sy',ys),('dx',vx),('dy',vy)):
        out+=db('gofer_star_'+name,[d&255 for d in data])
        if name.startswith('d'):out+=db('gofer_star_'+name+'hi',[(d>>8)&255 for d in data])
    out+=db('gofer_star_color',[original.index(c) for c in colors])
    return out
