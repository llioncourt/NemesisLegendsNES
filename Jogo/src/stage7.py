"""Seventh Nemesis field. Read both cartridge programs, their graphics and their spawn streams."""
from functools import lru_cache
import numpy as np
from asset_rom import sprite16, tms_pose
from asset_tile_layers import tile_image
from enemy_art import formation, book
from stage4 import descriptors
from stage5 import native, pack_actors
from stone_field import curve_frames


@lru_cache(maxsize=1)
def scenario():
    row,s,g,_=native()
    op=s.operand
    stage=7
    v=g.caracteres_de_la_fase(s.data,stage)
    for d in (0,3):
        p=op(0x4259,0x21,True)+stage*6+d
        addr=s.word(p)
        g.descomprime(s.data,v,g.banco_de(addr,g.GRAFICOS),addr,0x1800+8*s.byte(p+2))
    addr=op(0x4284,0x11,True)
    g.descomprime(s.data,v,g.banco_de(addr,g.GRAFICOS),addr,op(0x4281,0x21,True))
    def triples(directory):
        ptr=s.word(directory+2*stage);out=[]
        while s.word(ptr)!=65535:
            out.append((s.word(ptr),s.byte(ptr+2)));ptr+=3
        return out
    mounts=triples(op(0x90d4,0x21,True))
    hatches=triples(op(0x62dc,0x21,True))
    chasers=[];p=op(0xaf2c,0x21,True)
    while s.word(p)!=65535:
        a,b=s.block(p,2)
        chasers.append((a+256*(b&1),b&0xf8,(b>>1)&3))
        p+=2
    assert len(chasers)==42 and len(mounts)==15 and hatches==[(134,14),(286,14)]
    assert s.byte(op(0xa531,0x21,True)+stage)==0x22
    assert all(b[0]-a[0]>32 for a,b in zip(hatches,hatches[1:]))
    return row,s,g,bytes(v),mounts,hatches,chasers


def artwork():
    row,s,g,v,_,hatches,_=scenario()
    art=list(curve_frames())
    def nes(actor,record,attr,stage):
        a,im=formation(actor,record,attr,stage)
        art.append((a['id'],im))
    # The tracker's three slopes correspond to down-left, up-left and left.
    for n in (0x16,0x18,0x17):nes(6,n,0x22,1)
    for attr in (0,128):
        for n in range(0x22,0x1d,-1):nes(9,n,attr,2)
    ref,_=formation(0x6d,0x40,0x23,7)
    cycle=ref['source']['selector']
    for addr in cycle['record_files']:
        nes(0x6d,book().raw[addr],0x23,7)
    assert len(art)==24
    def sprite(pat,ink):
        art.append((f"{row['id']}/fase-7/sprite-{pat:02x}-cor-{ink:02x}",
                    tms_pose([(0,0,sprite16(v,pat),ink)],g.PALETA)))
    sprite(s.byte(0xafaf),s.byte(0xafb3))
    # Hatchlings use the native two-by-two character renderer, p00:$48CB,
    # with its character records in bank 5. Their patterns are band invariant
    # for every playfield row reached by this formation.
    tab=s.operand(0x48cb,1,True)
    for n in sorted(set(s.block(s.operand(0x5ef6,0x21,True),8))):
        pos=5*8192+((tab+4*n)&8191)
        cells=np.frombuffer(s.data[pos:pos+4],np.uint8).reshape(2,2)
        pictures=[tile_image(v,cells,y,g.PALETA,True) for y in range(22)]
        assert len({im.tobytes() for im in pictures})==1
        art.append((f"{row['id']}/fase-7/escotilha-filha-{n:02x}",pictures[0]))
    desc=s.operand(0x6af5,0x11,True)+4*16
    sprite(s.byte(desc+1),s.byte(desc+2))
    for state in range(2):
        addr=s.word(s.operand(0x61f7,0x21,True)+2*state)
        cells=np.frombuffer(s.block(addr,16),np.uint8).reshape(4,4)
        im=tile_image(v,cells,hatches[0][1],g.PALETA,True)
        art.append((f"{row['id']}/fase-7/escotilha-{addr:04x}",im))
    return art


def compile_seventh(room,palette,objects,protected,db):
    row,s,g,v,mounts,hatches,chasers=scenario()
    from g2_sprites import restyle_art
    art=restyle_art(artwork(),palette=palette,flips=True)
    # The first set's own sprites fit in the third OBJ page, so its second page stays the ship sheet's.
    obj1,early=pack_actors(room,palette,objects,protected,[im for _,im in art[:8]],allow_background=False,prefer=2)
    obj2,late=pack_actors(room,palette,objects,protected,[im for _,im in art[8:]],allow_background=False)
    obj=obj1+obj2
    poses=early+late
    masks=[]
    for _,im in art[:-2]:
        alpha=np.asarray(im)[:,:,3]!=0
        assert alpha.shape==(16,16)
        masks.append(bytes(sum(int(alpha[y,x+k])<<k for k in range(8)) for x in (0,8) for y in range(16)))
    op=s.operand
    events=sorted([(x,0,y,d) for x,y,d in chasers]+
                  [(x,1,8*(mode&31),mode) for x,mode in mounts]+
                  [(x,2,8*(mode&31),mode) for x,mode in hatches],key=lambda e:(e[0],e[1]))
    rules=s.block(op(0xaff3,0x21,True),16)
    sine=s.block(0x6853,64)
    vel=[v*speed*8//256 for rank,speed in enumerate(rules) if rank>=6 for v in sine]
    tables={'s7_col':[x&255 for x,_,_,_ in events],'s7_page':[x>>8 for x,_,_,_ in events],
            's7_kind':[k for _,k,_,_ in events],'s7_y':[y+40 for _,_,y,_ in events],
            's7_flags':[d for *_,d in events],
            's7_waits':[op(0xb01c,6),op(0xb014,6)],
            's7_bursts':s.block(0xa4aa,16),'s7_seek_low':[a&255 for a in vel],
            's7_seek_high':[a>>8 for a in vel],
            's7_children':[25+n-4 for n in s.block(op(0x5ef6,0x21,True),8)],
            's7_cycle':[18+i for i in range(len(s.block(op(0xb02f,0x21,True),6)))]}
    frag={bytes(3):0}
    lo=op(0x9950,0xd6);n=op(0x9952,0xfe)
    for x,col in enumerate(room['columns']):
        bits=sum(1<<y for y,line in enumerate(room['grid']) if lo<=line[x]<lo+n)
        index=frag.setdefault(bits.to_bytes(3,'little'),len(frag))
        room['columns'][x]=col[:31]+bytes([index])
    for j in range(3):tables['s7_frag_'+str(j)]=[m[j] for m in frag]
    hatch_mask=[]
    for state in range(2):
        matrix=s.block(s.word(op(0x61f7,0x21,True)+2*state),16)
        hatch_mask.extend(sum((0<matrix[4*y+x]<s.byte(0x9903))<<x for x in range(4)) for y in range(4))
    tables['s7_hatch_wall']=hatch_mask
    c={'S7_EVENTS':len(events),'S7_CHASE_TIME':s.byte(0xafa0),'S7_CHASE_LIFE':s.byte(0xafa4),
       'S7_CHASE_HP':s.byte(op(0x6af5,0x11,True)+13*4+3),'S7_STILL':24,'S7_CANNON_BOLT':30,
       'S7_HATCH':31,'S7_FIRST_WAIT':op(0x6310,0x3e),'S7_RESUME_WAIT':op(0x6314,0x3e),
       'S7_HATCH_HP':s.byte(0x6319),'S7_CHILDREN':s.byte(0x6321),'S7_CHILD_GAP':s.byte(0x6044),
       'S7_GUN_POWER':op(0x7750,0x0e),'S7_GUN_LASER':op(0x7749,0x0e),
       'S7_SHOT_POWER':op(0x7ac2,0x0e),'S7_LASER_POWER':op(0x7abb,0x0e)}
    c.update(S7_SHOOT_RANK=op(0xa8b5,0xfe),S7_TURN1=s.byte(0xa8cd),S7_TURN2=s.byte(0xa90a),
             S7_TURN_Y=op(0xa8d1,0xfe),S7_TURN_BACK=op(0xa8f7,0xfe))
    assert len(poses)==33 and c['S7_HATCH_HP']==15 and c['S7_CHASE_HP']==5
    inc=''.join(f'{k} = {v}\n' for k,v in c.items())+''.join(db(k,v) for k,v in tables.items())
    for label,source in [('speed','low'),('high','high')]:
        for suffix,part in [('l','<'),('h','>')]:
            inc+=f's7_{label}_ptr_{suffix}:\n db '+','.join(f'{part}(s7_seek_{source}+{64*i})' for i in range(10))+'\n'
    return obj,inc+descriptors('s7_shapes',poses,db),masks,{'source':row['id'],'graphics':[k for k,_ in art],
            'events':events,'breakable_cells':sum(cell in (lo,lo+1) for r in room['grid'] for cell in r)}
