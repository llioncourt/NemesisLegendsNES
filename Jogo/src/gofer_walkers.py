"""Reconstruct the three articulated walker assemblies directly from RC-764."""
from functools import lru_cache
import numpy as np
from gofer_fields import source
from extract_nemesis3_msx import BANKS_6


@lru_cache(None)
def steps(variant):
    w=source().win((1,2,3))
    a=w.word(w.word(0xa356)+2*variant)
    result=[]
    while w(a)!=255:
        c=w(a);a+=1
        p=w.word(0xa3c0)+5*(c&15)
        result.append((c>>4,list(w.raw(p,5))))
    return result


@lru_cache(None)
def cells(variant,posture,side):
    w=source().win((1,2,3));g=source().win(BANKS_6)
    state=steps(variant)[posture][1][:]
    if side:state[0],state[1],state[2],state[3]=state[1],state[0],state[3],state[2]
    body=source().win((1,2,8))
    dim=w.word(0xa31f)+2*variant
    height,width=w(dim),w(dim+1)
    shape=w(0xa317) if variant==0 else w(0xa470 if variant==1 else 0xa474)+state[4]
    ptr=body.word(0xb834+2*shape)
    screen={(x,y):body(ptr+y*width+x) for y in range(height) for x in range(width)}
    def paint(pc,k,offset=0):
        a=g.word(w.word(pc)+2*k)
        while g(a):
            b=g(a);a+=1
            if b<=64:offset+=b
            else:
                y=(offset+24)//64;x=offset-64*y
                screen[x,y]=b;offset+=1
    if variant==0:
        paint(0xa37e,state[4])
        for pc,off,part in ((0xa480,0xff44,0),(0xa494,0x0083,1),(0xa49f,0x010d,2),(0xa4aa,0x00fb,3)):
            paint(pc,state[part],off-65536 if off&32768 else off)
    else:
        # The detachable legs are painted by the same p01:6EDA packet reader.
        paint(0xa4b8 if variant==1 else 0xa4c6,state[0],0x83 if variant==1 else -0xbd)
    return screen


def phase(variant,ticks):
    seq=steps(variant);clock=sum(t for t,_ in seq)
    lap,t=divmod(ticks,clock)
    for n,(wait,_) in enumerate(seq):
        if t<wait:return cells(variant,n,lap&1)
        t-=wait
    raise ValueError('RC-764 walking sequence')

def paint_incoming(names,records):
    # The camera advances one 8-pixel column every eight NTSC frames. Sample
    # each walker at the exact age at which that strip enters the right edge.
    for k in range(0,len(records),3):
        lo,flags,obj=records[k:k+3]
        if obj&63!=6:raise ValueError(('RC-764 walking part',obj))
        column=lo+256*(flags&7);row=flags//8;variant=obj>>6
        for x in range(24):
            if column+x>=names.shape[1]:break
            for (dx,dy),tile in phase(variant,8*x).items():
                if dx==x and 0<=row+dy<22:names[row+dy,column+x]=tile
