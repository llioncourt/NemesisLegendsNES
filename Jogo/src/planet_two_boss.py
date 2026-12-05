"""Reconstruct the type-four mothership's barrier states directly from three MSX banks."""
import hashlib
import numpy as np
from PIL import Image
from assets import RGB, encode_background, packed_tile, sequel_readers
from asset_tile_layers import assemble, tile_image
from planet_one import Planet
from hull import hull_table


def battle_pixels(stage=2):
    p=Planet();B,D,_,V=sequel_readers()
    vr=V.de_la_fase(stage);window=B.Ventana((13,14,15))
    V.lista_caracteres(vr,window,0x556f);V.copias(vr,window,0x559a,True)
    def shape(n):
        a=p.word(9,0xbb01+2*n);h,w=p.block(9,a,2)
        return np.frombuffer(p.block(9,a+2,h*w),np.uint8).reshape(h,w)
    desc=p.block(11,0xad53,10)
    dy=p.block(11,0xad89,1)[0];dx2,dx=p.block(11,0xad8b,2)
    start,step=p.block(11,0xad91,2);hp=p.block(11,0xad46,1)[0]
    states=[]
    for i in range(hp//step+2):
        barrier=start+i if i<=hp//step else start
        core=desc[9] if i<=hp//step else p.block(11,0xa945,1)[0]
        cells,_=assemble([(0,0,shape(desc[7])),(dx//8,dy//8,shape(barrier)),((dx+dx2)//8,dy//8,shape(core))])
        states.append(np.asarray(tile_image(vr,cells,8,D.PALETA,True).convert('RGB')))
    return p,np.stack(states),desc,(dx,dy,dx2),hp,step


def mothership(chrrom,db,prepare,hud=None):
    p,frames,desc,(dx,dy,dx2),hp,step=battle_pixels()
    n,h,w,_=frames.shape
    assert (n,h,w)==(10,128,96)
    _,_,_,palette=encode_background(Image.fromarray(np.concatenate(frames)))
    groups=RGB[np.frombuffer(palette,np.uint8)].reshape(4,4,3).astype(int)
    normal=np.zeros((n,h,w),np.uint8);attrs=np.zeros((16,16),np.uint8)
    for y in range(0,h,16):
        for x in range(0,w,16):
            area=frames[:,y:y+16,x:x+16].astype(int)
            err=(((area[:,:,:,None,None,:]-groups[None,None,None,:3,:,:])**2)*[3,5,2]).sum(-1)
            opaque=area.any(axis=-1);err[:,:,:,:,0]=np.where(opaque[:,:,:,None],1<<29,0)
            g=err.min(-1).sum((0,1,2)).argmin()
            normal[:,y:y+16,x:x+16]=err[:,:,:,g].argmin(-1)
            attrs[y//16,x//16]=g
    assert np.array_equal(normal!=0,frames.any(axis=-1))
    pages=[bytearray(4096) for _ in frames];ids={};moving=1;fixed=64
    tiles=[]
    for y,x in np.ndindex(16,12):
        pats=tuple(packed_tile(f[8*y:8*y+8,8*x:8*x+8]) for f in normal)
        if not any(map(any,pats)):tiles.append(0);continue
        if pats not in ids:
            if len(set(pats))==1:tile=fixed;fixed+=1
            else:tile=moving;moving+=1
            if moving>64 or fixed>160:raise ValueError('Type-four boss CHR budget')
            ids[pats]=tile
            for f,pat in zip(pages,pats):f[tile*16:tile*16+16]=pat
        tiles.append(ids[pats])
    attr=(attrs[::2,::2]+4*attrs[::2,1::2]+16*attrs[1::2,::2]+64*attrs[1::2,1::2]).tobytes()
    B,D,_,V=sequel_readers()
    vr=V.de_la_fase(2);win=B.Ventana((13,14,15))
    V.lista_caracteres(vr,win,0x556f);V.copias(vr,win,0x559a,True)
    if fixed>156:raise ValueError("Boss and beam tile allocation")
    for j in range(4):
        addr=(0xc7+j)*8
        bits=np.unpackbits(np.array(vr[V.DIBUJOS+addr:V.DIBUJOS+addr+8],np.uint8)).reshape(8,8)
        ink=np.array(vr[V.COLORES+addr:V.COLORES+addr+8],np.uint8)
        pat=packed_tile(np.where(ink[:,None],1+bits,0))
        for page in pages:page[(156+j)*16:(157+j)*16]=pat
    patch=prepare(bytes(tiles),attr,palette,0,0,2,normal)
    first_private=len(chrrom)//1024
    installed={bytes(chrrom[k:k+1024]):k//1024 for k in range(0,len(chrrom),1024)};regs=[]
    for page in pages:
        decorated=patch(bytes(page))
        for k in range(0,4096,1024):
            pat=decorated[k:k+1024]
            if pat not in installed:installed[pat]=len(chrrom)//1024;chrrom.extend(pat)
            regs.append(installed[pat])
    # AE1F[1..4] are the four offsets, indexed by B=4 down through 1.
    muzzles=[p.block(11,0xae1f+2*i,2) for i in range(1,5)]
    assert hp==26 and step==3 and (dx,dy,dx2)==(24,56,32)
    data=hull_table('p2_hull',normal,db)
    data+=''.join(db(k,v) for k,v in dict(p2_desc=desc,p2_colors=palette,p2_damage=[max(0,z-1)//step for z in range(hp+2)],
        p2_muzzle_y=[v[0] for v in muzzles],p2_muzzle_x=[v[1] for v in muzzles]).items())
    data+=f'P2_HP = {hp+1}\nP2_DOOR_Y = {dy}\nP2_BARRIER_X = {dx}\nP2_CORE_X = {dx+dx2}\n'
    from arena import unused_arena_cells
    middle=unused_arena_cells(chrrom,[regs[i:i+4] for i in range(0,len(regs),4)],tiles,first_private,range(156,160))
    if hud is not None:
        if any(chrrom[p*1024:(p+1)*1024]!=chrrom[hud*1024:(hud+1)*1024] for p in regs[3::4]):raise ValueError('Second mothership HUD')
        regs[3::4]=[hud]*len(regs[3::4])
    return db('p2_chr_pages',regs),data,dict(source=p.cart['sha256'],descriptor=desc.hex(),full_hits=hp+1,
        damage_frames=n,muzzles=[list(v) for v in muzzles],raster_hash=hashlib.sha256(frames.tobytes()).hexdigest(),
        spare_cells=middle+[(i,moving,64) for i in sorted(set(regs[::4]))])
