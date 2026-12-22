"""Cartridge data for the sixth Nemesis field, its mobile batteries and the live sky."""
from functools import lru_cache
import heapq
import math
import numpy as np
from hud import panel_palette
from assets import RGB, cartridge, pack_columns, packed_tile
from enemy_art import book, formation
from flight_combat import opaque
from stage4 import descriptors
from stage5 import native
from stone_field import classic_frames, curve_frames, pack_field_sprites

SKY_TILE = 136   # sixteen star tiles in the otherwise unused Big Core CHR window


@lru_cache(maxsize=1)
def source():
    row, s, g, _ = native()
    op = s.operand
    root = s.block(op(0x8013,0x21,True),10)
    limbs = [s.block(op(pc,0x21,True),12) for pc in (0x8038,0x8033)]
    end = op(0x7fe1,0x11,True)
    rows = s.block(op(0x473d,0x21,True),op(0x473b,0xe6)+1)
    sectors = s.block(s.word(op(0xa390,0x21,True)+12),16)
    group = s.byte(op(0xa531,0x21,True)+6)
    masks = s.block(op(0x7ffe,0x21,True),16)
    assert s.block(0x4499+36,6)==b'\xff'*6
    assert s.word(s.word(0x9262+12)) == s.word(s.word(0x64fa+12)) == 65535
    assert group==0xca and set(sectors)=={0,1} and s.block(0x6f10,9)==bytes.fromhex('2a63e02205e1c3436d')
    # The last spawn can occur on the update before the stop column. Roots
    # cannot stay on screen beyond this number of ten-update horizontal steps.
    stride, retire = op(0x8169,0xd6), op(0x816b,0xfe)
    lifetime = ((root[5]-retire)//stride+1)*root[8]
    c = {'S6_BEGIN':op(0x6efd,0x11,True),'S6_STOP':end,'S6_WIDTH':end+(lifetime+7)//8+2,
         'S6_RESTART':op(0x7f99,0x11,True),'S6_SEED':op(0x7f9f,0x3e),
         'S6_CHAIN_GAP':op(0xa4d0,0x06),'S6_WAVE_KIND':group>>4,'S6_ARC_KIND':group&15,
         'S6_X1':op(0xae3e,0xfe),'S6_X2':op(0xae5c,0xfe),'S6_X3':op(0xae7c,0xfe),
         'S6_X4':op(0xae8b,0xfe),'S6_X5':op(0xaea3,0xfe),'S6_X6':op(0xaec3,0xfe),
         'S6_WAIT1':s.byte(0xae65),'S6_WAIT2':s.byte(0xaeac),'S6_SPEED':op(0xae44,0x11,True)>>8,
         'S6_LAUNCH':op(0x808f,0x3e),'S6_DRIFT':stride,'S6_LEAVE':retire,
         'S6_FOLLOW':op(0x8176,0xc6),'S6_LOW':op(0x8182,0x06),'S6_LOW_ARM':op(0x8186,0x06),
         'S6_HIGH_ARM':op(0x8197,0x06),'S6_POSE_WAIT':op(0x8123,0xc6),
         'S6_ROOT_MID':op(0x77fe,0xfe),'S6_ROOT_SMALL':op(0x77f9,0xfe),
         'S6_HIT_POWER':op(0x7750,0x0e),'S6_LASER_POWER':op(0x7749,0x0e),
         'S6_NATIVE_FRAMES':op(0xaed0,1,True)&255,'S6_FRAME_MASK':op(0xaed0,1,True)>>8}
    tables={'s6_rows':[y-1 for y in rows], 's6_sectors':sectors,
            's6_y':[op(pc,0x3e)+40 for pc in (0xa5a8,0xa5ad,0xa5a0,0xa5a5)],
            's6_seed_pose':[v[6] for v in limbs],'s6_first_reload':[v[7] for v in limbs],
            's6_turn_init':[v[10] for v in limbs],'s6_first_turn':[v[8] for v in limbs],
            's6_shoot_gap':s.block(op(0x6b88,0x21,True),16),
            's6_curve_gap':[op(0xa4a0,0xd6)-2*i for i in range(16)],
            's6_phase_pose':s.block(op(0x8139,0x21,True),40),
            's6_aim':s.block(op(0x8219,0x21,True),32)+s.block(op(0x81fc,0x21,True),32),
            's6_fallback':[s.byte(0x8229),s.byte(0x820c)]}
    # $661C..$6628 caps hostile shot speed before the fixed-point sine multiply.
    factors=[min(op(0x6622,0xfe),op(0x6620,0xc6)+2*rank) for rank in range(5,16)]
    speeds=list(dict.fromkeys(factors))
    tables['s6_rank_speed']=[0]*5+[64*speeds.index(n) for n in factors]
    vectors=[v*n*8//256 for n in speeds for v in s.block(0x6853,64)]
    tables['s6_speed_low']=[v&255 for v in vectors]
    tables['s6_speed_high']=[v>>8 for v in vectors]
    return row,s,g,c,tables,root,limbs,masks


def sky(room):
    _,s,g,c,t,_,_,_=source()
    v=g.caracteres_de_la_fase(s.data,6)
    rows=t['s6_rows']
    base=s.operand(0x4754,0xc6)
    # Both native refresh-register outcomes have the same dot geometry.
    # Use alternating outcomes per incoming column so the N8 image is reproducible.
    codes=(base,base+1)
    patterns=[]
    colors=[]
    for ink,code in enumerate(codes,1):
        def tile(band):
            i=band*2048+code*8
            bits=np.unpackbits(np.array(v[g.PATRONES+i:g.PATRONES+i+8],np.uint8)).reshape(8,8)
            attrs=np.array(v[g.COLORES+i:g.COLORES+i+8],np.uint8)
            return bits,attrs
        bits,attrs=tile(0)
        if any(not all(np.array_equal(a,b) for a,b in zip((bits,attrs),tile(j))) for j in (1,2)):
            raise ValueError('Star changes by SCREEN 2 band')
        assert np.argwhere(bits).tolist()==[[0,3]] and not any(attrs&15)
        color=g.PALETA[int(attrs[0]>>4)]
        delta=RGB.astype(int)-np.array(color,dtype=int)
        error=((delta*delta)*[3,5,2]).sum(axis=1)
        colors.append(min((n for n in range(64) if n%16<13 and n!=32),key=lambda n:error[n]))
        patterns.append(packed_tile(bits*ink))
    width=c['S6_WIDTH'];tiles=np.zeros((22,width),np.uint8)
    codes_grid=np.zeros_like(tiles)
    for x in range(width):
        y=rows[x&31]
        tiles[y,x]=1+(x&1);codes_grid[y,x]=codes[x&1]
    room.update(width=width,grid=codes_grid.tolist(),columns=pack_columns(tiles,np.zeros((11,(width+1)//2),np.uint8),np.zeros_like(tiles)),
                chr=(bytes(16)+b''.join(patterns)).ljust(4096,b'\0'),palette=bytes([15,*colors,15])*3+panel_palette())
    # With the fixed boss camera, the dot may be anywhere inside a tile.
    # Reserve immutable versions for all eight horizontal subpixel phases.
    variants=[]
    for ink in (1,2):
        for fine in range(8):
            shape=np.zeros((8,8),np.uint8);shape[0,(3-fine)&7]=ink
            variants.append(packed_tile(shape))
    room['boss_sky_chr']=b''.join(variants)
    return colors


def arm_paths(s,t):
    """Map each MSX arm matrix to the six articulated Gradius hardpoints."""
    bank=s.operand(0x82d5,0x3e)
    def record(table, i):
        def far(a,n):
            p=bank*8192+(a&8191)
            return s.data[p:p+n]
        addr=int.from_bytes(far(table+2*i,2),'little')
        w,h,anchor=far(addr,3)
        return np.array(list(far(addr+3,w*h)),int).reshape(h,w),anchor
    bodytab=s.operand(0x82cc,0x21,True);armtab=s.operand(0x82d1,0x21,True)
    bodies=[record(bodytab,i) for i in range((armtab-bodytab)//2)]
    shifts=s.block(s.operand(0x8365,0x21,True),40)
    muzzles=s.block(s.operand(0x809d,0x21,True),80)
    signed=lambda x:(x+128)%256-128
    # The intact assembly alternates frames 0 and 1. Reduced cores have
    # their own anchors after losing the attached arms.
    if [(m.shape,n) for m,n in bodies] != [((4,4),8),((4,4),8),((2,2),0),((2,2),0),((2,1),0)]:
        raise ValueError('Articulated body anchors vary by pose')
    body_h,anchor=bodies[0][0].shape[0]*8,bodies[0][1]
    xx=[];yy=[];hx=[];hy=[];angles=[];offsets=[]
    # There are twenty legal drawings per side. Initializers use native
    # poses 0x21 (upper) and 0x16 (lower), both explicitly compiled below.
    for side in range(2):
        for pose in range(40):
            mat,_=record(armtab,pose);h,w=mat.shape
            ax=anchor+signed(shifts[pose]);ay=body_h if side else -8*h
            mx=ax+signed(muzzles[2*pose+1]);my=ay+signed(muzzles[2*pose])+s.byte(0x661a)
            hx.append(mx&255);hy.append(my&255)
            # Walk occupied native character cells from the root toward the
            # muzzle. Distances follow adjacent cells instead of a straight
            # line between endpoints, retaining bent silhouettes.
            cells={tuple(xy) for xy in np.argwhere(mat)}
            center=lambda n:(ax+8*n[1]+4,ay+8*n[0]+4)
            def nearest(x,y):
                return min(cells,key=lambda n:((center(n)[0]-x)**2+(center(n)[1]-y)**2,n))
            start=nearest(anchor+8,body_h if side else 0);end=nearest(mx,my)
            queue=[(0,start)];cost={start:0};prev={}
            while queue:
                d,n=heapq.heappop(queue)
                if n==end:break
                if d!=cost[n]:continue
                for v in sorted(cells):
                    dr,dc=abs(v[0]-n[0]),abs(v[1]-n[1])
                    if max(dr,dc)!=1:continue
                    nd=d+(14 if dr and dc else 10)
                    if nd<cost.get(v,10000):
                        cost[v]=nd;prev[v]=n;heapq.heappush(queue,(nd,v))
            nodes=[end]
            while nodes[-1]!=start:nodes.append(prev[nodes[-1]])
            poly=[center(n) for n in reversed(nodes)]
            # NES nodes are 8x8 objects with top-left anchors.
            points=[]
            lengths=[0.0]
            for a,b in zip(poly,poly[1:]):lengths.append(lengths[-1]+math.dist(a,b))
            for i in range(6):
                target=lengths[-1]*i/5
                j=next((j for j in range(1,len(poly)) if lengths[j]>=target),0)
                if j:
                    u=(target-lengths[j-1])/(lengths[j]-lengths[j-1])
                    px,py=[round(a+(b-a)*u) for a,b in zip(poly[j-1],poly[j])]
                else:px,py=poly[0]
                points.append((px-4,py-4))
            # Gradius's 16 head pictures follow its own signed segment vectors.
            dx=points[-1][0]-points[-2][0];dy=points[-1][1]-points[-2][1]
            xx.extend(x&255 for x,y in points);yy.extend(y&255 for x,y in points)
            offsets.append(len(xx)-6)
            angles.append((dx,dy))
    from assets import catalogue
    nes,raw=cartridge('NES','gradius')
    sched=next(a for a in catalogue(nes,'bracos-fase-5') if a['id'].endswith('/tentaculos-fase-5'))['source']
    def nesvec(key):
        pos=sched[key]['file_offset']
        q=[signed(b) for b in raw[pos:pos+32]]
        return q+[-v for v in q]
    vx,vy=nesvec('delta_x'),nesvec('delta_y')
    # NES code shifts its native 64-step segment orientation twice for the head.
    ang=[max(range(0,64,4),key=lambda j:(vx[j]*x+vy[j]*y)/max(1,math.hypot(vx[j],vy[j]))) for x,y in angles]
    t.update(s6_nodes_x=xx,s6_nodes_y=yy,s6_muzzle_x=hx,s6_muzzle_y=hy,s6_head=ang,
             s6_node_lo=[a&255 for a in offsets],s6_node_hi=[a>>8 for a in offsets])


def compile_sixth(room,palette,db):
    row,s,g,c,base,_,_,masks=source()
    tables=dict(base);colors=sky(room)
    art=[*curve_frames(),*classic_frames(range(0x7d,0x81),0)]
    first,_=formation(4,11,0x22,1)
    selector=first['source']['selector'];raw=book().raw
    seq=[raw[p] for p in selector['record_files']]
    for rec in seq:
        a,im=formation(4,rec,0x22,1);art.append((a['id'],im))
    c=dict(c,S6_NES_FRAME_RELOAD=raw[selector['duration_file']],S6_ANIM_COUNT=raw[selector['last_file']]+1,
           S6_SKY_TILE=SKY_TILE)
    if len(seq)!=c['S6_ANIM_COUNT']: raise ValueError('Gradius II fighter cycle')
    poses=pack_field_sprites(room,palette,[im for _,im in art])
    hit=[]
    for pose in poses:
        pix=opaque(pose,room['chr'])
        assert pix and all(-8<=x<8 and -8<=y<8 for x,y in pix)
        hit.append(bytes(sum(1<<(x&7) for x in range(x0,x0+8) if (x,y) in pix)
                         for x0 in (-8,0) for y in range(-8,8)))
    arm_paths(s,tables)
    # A fixed-size RAM display list runs entirely within one VBlank. X and
    # Y hold the two possible star tiles. Only the new row and ink vary.
    upload=[0xa2,0]
    def write_cell(row,col,store):
        addr=0x2000+(row+4)*32+col
        return [0xa9,addr>>8,0x8d,6,0x20,0xa9,addr&255,0x8d,6,0x20,store,7,0x20]
    for x,y in enumerate(tables['s6_rows']):upload.extend(write_cell(y,x,0x8e))
    c['S6_INKS']=len(upload)
    upload.extend((0xa2,0,0xa0,0))
    for x in range(32):upload.extend(write_cell(0,x,0x8e))
    upload.append(0x60)
    assert 768<len(upload)<1024
    c['S6_LIST_TAIL']=len(upload)-768
    tables.update(s6_sky_program=upload,s6_sky_lo=[((y+4)*32)&255 for y in tables['s6_rows']],
                  s6_sky_hi=[(y+4)//8 for y in tables['s6_rows']])
    code=''.join(f'{k} = {v}\n' for k,v in c.items())+''.join(db(k,v) for k,v in tables.items())
    code+=descriptors('s6_shapes',poses,db)
    return code,hit,{'msx':row['id'],'map_columns':room['width'],'star_inks':colors,'schedule':c,
                     'sectors':list(tables['s6_sectors']),'masks':list(masks),'sprites':[k for k,_ in art]}
