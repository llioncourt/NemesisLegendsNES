"""Compose the terminal map in screen coordinates; CHR banks contain hull damage only."""
import numpy as np
from assets import RGB, packed_tile, tiles_nes
from live_arena import live_batches

ARENA_TILE = 160


def compile_arena(rooms, routes, tiles, attributes, palette, ox, oy, style, frames, db):
    out = ""
    height = len(tiles)//12
    # Minimize color error for the actual opaque pixels across damage states.
    colors = RGB[np.frombuffer(palette[:16], dtype=np.uint8)].reshape(4,4,3).astype(int)
    candidates = [1,2] if style==0 else [0,1,2]
    errors=np.zeros((height,12,len(candidates)),dtype=np.int64)
    occupied=np.zeros((height,12),dtype=bool)
    for y,x in np.ndindex(height,12):
        sy,sx=oy+y,ox+x
        group=attributes[sy//4*8+sx//4]>>((sy&2)*2+(sx&2))&3
        sample=frames[:,8*y:8*y+8,8*x:8*x+8]
        hist=np.bincount(sample.ravel(),minlength=4)
        hist[0]=0
        occupied[y,x]=bool(hist.sum())
        for i,dest in enumerate(candidates):
            errors[y,x,i]=((((colors[group]-colors[dest])**2)*[3,5,2]).sum(axis=1)*hist).sum()
    poses = []
    for dy in range(4):
        for dx in range(4):
            scores=np.zeros((10 if style==2 else 8,8,len(candidates)),dtype=np.int64)
            mask=np.zeros(scores.shape[:2],dtype=bool)
            for y,x in np.ndindex(height,12):
                q=((y+dy)//2,(x+dx)//2)
                scores[q]+=errors[y,x]
                mask[q]|=occupied[y,x]
            a=np.where(mask,np.asarray(candidates)[scores.argmin(axis=2)],0).astype(np.uint8)
            poses.extend((a[::2,::2]+4*a[::2,1::2]+16*a[1::2,::2]+64*a[1::2,1::2]).ravel())
    prefix = ("arena_big","arena_core","arena_flower")[style]
    out+=db(prefix+"_tiles",tiles)+db(prefix+"_attrs",poses)
    patterns={}
    handoff={}
    for slot in (range(6) if style==0 else (12,) if style==1 else (14,16)):
        r=rooms[slot]
        start=(routes["end_hi"][slot]*256+routes["end_lo"][slot] if slot<12 else r["end"])-31
        scene=bytearray(32*26)
        field=tiles_nes(r["chr"])
        cells=[]
        counts=np.zeros(64,dtype=int)
        for x,record in enumerate(r["columns"][start:start+32]):
            for y,t in enumerate(record[:22]):
                shift=2*(((start+x)//2)&1)+4*((y//2)&1)
                group=record[25+y//4]>>shift&3
                inks=np.frombuffer(r["palette"][4*group:4*group+4],dtype=np.uint8)
                pixels=inks[field[t]]
                counts+=np.bincount(pixels.ravel(),minlength=64)
                cells.append((x,y,pixels))
        counts[15]=0
        if style==0:
            # The Big Core uses groups 1 and 2 only. Group 0 can retain this
            # room's real terrain colors, including the last rocks in stage 5.
            inks=[i for i in counts.argsort()[::-1] if counts[i]][:3]
            terrain=r['palette'][:4] if slot==5 else bytes([15]+inks+[15]*(3-len(inks)))
        else:
            terrain=bytes(palette[:4])
        out+=db("arena_ink_"+str(slot),terrain)
        colors=RGB[np.frombuffer(terrain,dtype=np.uint8)].astype(int)
        dist=((RGB.astype(int)[:,None,:]-colors[None,:,:])**2*[3,5,2]).sum(axis=2)
        dist[:,0]=1<<28
        for i in range(1,4):
            if terrain[i]==15:
                dist[:,i]=1<<28
        lut=dist.argmin(axis=1).astype(np.uint8)
        lut[15]=0
        for x,y,pixels in cells:
            pattern=packed_tile(lut[pixels])
            if any(pattern):
                scene[32*(y+4)+x]=ARENA_TILE+patterns.setdefault(pattern,len(patterns))
        if slot in (0,1,2,3,4,12,14,16):
            handoff[slot]=live_batches(scene,start,slot)
        name="arena_field_"+str(slot)
        # Pairs of (run length, tile), bounded to a byte.
        runs=[]; p=0
        while p<len(scene):
            end=p+1
            while end<len(scene) and end<p+255 and scene[end]==scene[p]:
                end+=1
            runs.extend((end-p,scene[p]));p=end
        out+=db(name,[*runs,0])
    if ARENA_TILE+len(patterns)>190:
        raise ValueError("Arena scenery overlaps explosion tiles")
    return b"".join(patterns), out, handoff


def unused_arena_cells(cart, windows, hull, first_private, reserved=()):
    """Free only blank, unnamed cells in private middle windows of these arenas."""
    occupied=set(hull)|set(reserved)|{0,190,191}
    cells=set()
    for regs in windows:
        for reg in (1,2):
            page=regs[reg]
            if page<first_private:continue
            for slot in range(1,64):
                tile=reg*64+slot
                start=1024*page+16*slot
                # Every named scenery pattern is nonempty in the compiled atlas.
                if tile not in occupied and not any(cart[start:start+16]):
                    cells.add((page,slot,slot+1))
    return sorted(cells)


def arena_patterns(table,scenery):
    start=ARENA_TILE*16
    if any(table[start:start+len(scenery)]):
        raise ValueError("Static arena terrain overlaps hull")
    return table[:start]+scenery+table[start+len(scenery):]
