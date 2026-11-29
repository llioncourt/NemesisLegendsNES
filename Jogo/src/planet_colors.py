"""Allocate two interchangeable 1 KiB terrain pages without approximating tile silhouettes."""
from collections import Counter
from itertools import combinations, permutations
import numpy as np
from assets import RGB, packed_tile, pack_columns


def field_pages(room,vram,V,D,features,variants,*,overflow=False,single_bank=False,resident=()):
    grid=np.asarray(room['grid'])
    height,width=grid.shape
    pictures=[];keys={};ident={}
    def native(c,y):
        key=(int(c),y//8)
        if key not in keys:
            a=key[1]*2048+key[0]*8
            ink=np.array(vram[a+V.COLORES:a+V.COLORES+8],dtype=np.uint8)[:,None]
            dots=np.unpackbits(np.array(vram[a+V.DIBUJOS:a+V.DIBUJOS+8],dtype=np.uint8)).reshape(8,8)
            pixels=np.where(dots,ink>>4,ink&15)
            pixels[pixels==1]=0
            value=pixels.tobytes()
            index=ident.setdefault(value,len(ident))
            if index==len(pictures):pictures.append(pixels)
            keys[key]=index
        return keys[key]
    base=np.array([[native(c,y) for c in line] for y,line in enumerate(grid)])
    by_cell={}
    for i,(left,top,w,h,flag) in enumerate(features):
        for y in range(h):
            for x in range(w):
                by_cell.setdefault((left+x,top+y),set()).update(native(c,top+y) for c in variants(i,x,y))
    always={native(code,8*band) for code in resident for band in range(3)}
    nq=(height//2)*(width//2)
    W=np.zeros((nq,len(pictures)),np.float64)
    needs=[set(always) for _ in range(width)]
    if always:
        W[:,sorted(always)]=1/width
    for y in range(height):
        for x in range(width):
            original=int(base[y,x]);ids=by_cell.get((x,y),{original})
            q=(y//2)*(width//2)+x//2
            for k in ids: W[q,k]+=1/len(ids)
            needs[x].update(ids)
            # Reserve the base map too: tools and the arena handoff can read it independently.
            needs[x].add(original)
    colors=np.asarray(D.PALETA,np.int32);rgb=RGB.astype(np.int32)
    err=(((colors[:,None]-rgb[None,:])**2)*[3,5,2]).sum(2)
    choices=[n for n in range(64) if n%16<13 and n!=0x20]
    legal=sorted({min(choices,key=lambda n:err[c,n]) for c in range(2,16)})
    hist=np.array([np.bincount(im.flatten(),minlength=16) for im in pictures])
    trials=np.array(list(combinations(legal,3)))
    hist[:,0]=0
    costs=(W@hist)@err[:,trials].min(axis=2)
    rows=np.arange(nq)
    chosen=[int(costs.sum(axis=0).argmin())]
    for _ in range(2):
        prev=costs[:,chosen].min(axis=1)
        chosen.append(int(np.minimum(prev[:,None],costs).sum(axis=0).argmin()))
    for _ in range(3):
        groups=costs[:,chosen].argmin(1)
        chosen=[int(costs[groups==g].sum(axis=0).argmin()) if (groups==g).any() else chosen[g] for g in range(3)]
    palettes=trials[chosen]
    luma=rgb@np.array([3,6,1])
    palettes=np.array([p[np.argsort(luma[p],kind='stable')] for p in palettes])
    groups=costs[:,chosen].argmin(1)
    usage=[np.where(row>0)[0] for row in hist]
    # One colour encoding per source drawing. Where the MSX uses at most three
    # opaque inks, all original colour boundaries and every opaque pixel survive.
    options=[]
    for inds in usage:
        n=len(inds)
        if n<=3:
            options.append(np.array(list(permutations(range(3),n)),int).reshape(-1,n) if n else None)
        else:
            options.append(None)
    mappings=np.zeros((len(pictures),16),np.uint8)
    for _ in range(4):
        population=np.stack([W[groups==g].sum(0) for g in range(3)],1)
        e=err[:,palettes]
        colorcost=np.empty((len(pictures),3))
        for k,inds in enumerate(usage):
            if not len(inds):
                colorcost[k]=0;continue
            per=e[inds]*hist[k,inds,None,None]
            pooled=(per*population[k,:,None]).sum(1)
            ix=np.arange(len(inds))
            if options[k] is None:assign=pooled.argmin(1)
            else:
                opts=options[k]
                assign=opts[pooled[ix[None,:],opts].sum(1).argmin()]
            mappings[k,inds]=1+assign
            colorcost[k]=per[ix,:,assign].sum(0)
        groups=(W@colorcost).argmin(1)
    attrs=groups.reshape(height//2,width//2)
    palette=bytes(sum(([15,*map(int,p)] for p in palettes),[]))+room['palette'][12:]
    rasters=[packed_tile(m[pic]) for m,pic in zip(mappings,pictures)]
    for i,pic in enumerate(pictures):
        if not np.array_equal(mappings[i][pic]!=0,pic!=0):
            raise ValueError('Foreground pixel lost in Nemesis 2')
    visible=[{rasters[i] for i in group} for group in needs]
    # A column can be visible on both sides of the switch (including prefetch).
    candidates=[]
    for at in range(32,width-32):
        left=set.union(*visible[:at+33]);right=set.union(*visible[at:])
        candidates.append((max(len(left),len(right)),abs(len(left)-len(right)),at,left,right))
    _,_,split,before,after=min(candidates,key=lambda v:v[:3])
    if single_bank:before=after=set(rasters)
    common=before&after;zero=bytes(16)
    capacity=254 if overflow else 190
    assert zero in common and max(len(before),len(after))<=capacity
    common_order=[zero,*sorted(common-{zero})]
    while len(common_order)<128:
        sel=after if len(after-set(common_order))>len(before-set(common_order)) else before
        rest=sorted(sel-set(common_order))
        if not rest:break
        common_order.append(rest[0])
    banks=[common_order+sorted(used-set(common_order)) for used in (before,after)]
    if max(map(len,banks))>capacity:raise ValueError(('Pattern switch budget',list(map(len,banks))))
    slots={t:i+(2 if i>=190 else 0) for bank in banks for i,t in enumerate(bank)}
    patterns=[(b''.join(bank[:190])+bytes(32)+b''.join(bank[190:])).ljust(4096,b'\0') if overflow else b''.join(bank).ljust(4096,b'\0') for bank in banks]
    if overflow:assert patterns[0][3072:]==patterns[1][3072:]
    assert patterns[0][:2048]==patterns[1][:2048]
    mapped=np.array([slots[t] for t in rasters],np.uint8)[base]
    room.update(chr=patterns[0],palette=palette,planet_upper=patterns[1][2048:3072],planet_split=split,
                columns=pack_columns(mapped,attrs,(grid>0)&(grid<room['collision_limit'])))
    lookup=[bytearray(256) for _ in range(3)]
    for (code,band),k in keys.items():lookup[band][code]=slots[rasters[k]]
    for x,items in enumerate(visible):
        applicable=[j for j,active in enumerate((x<split+33,x>=split)) if active]
        for j in applicable:
            for tile in items:
                i=slots[tile]
                if tile!=patterns[j][16*i:16*i+16]:raise ValueError(('CHR seam',x,j,i))
    return lookup,dict(native_drawings=len(pictures),visible_silhouettes_verified=len(pictures),
                       terrain_patterns=[len(b) for b in banks],first_camera_new_chr=split,
                       distinct_planet_patterns=len(set(rasters)))
