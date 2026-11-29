"""Lossless random-access packing for the long MSX fields. Each record has a
32-byte anchor and up to 32 replacement bytes, grouped by eight presence bits."""
import struct
import numpy as np


def packed_room(i):
    return i>=1


def encode(cols,storage):
    rows=list(dict.fromkeys(cols))
    pix=np.array([list(row) for row in rows],dtype=np.uint8)
    distances=np.count_nonzero(pix[:,None]!=pix[None,:],axis=2)
    closest=np.full(len(rows),33)
    anchors=[]
    while True:
        gain=np.maximum(closest[:,None]-distances,0).sum(0)
        choice=int(gain.argmax())
        if anchors and gain[choice]<=32:break
        anchors.append(choice);closest=np.minimum(closest,distances[:,choice])
    best=distances[:,anchors].argmin(1)
    starts=[];packets=[]
    for i,row in enumerate(rows):
        base=rows[anchors[best[i]]]
        mask=sum((a!=b)<<j for j,(a,b) in enumerate(zip(row,base)))
        packets.append(mask.to_bytes(4,'little')+bytes(b for j,b in enumerate(row) if mask>>j&1))
    size=2*len(cols)+32*len(anchors)+sum(2+len(p) for p in packets)+32
    bank,start=storage.add(bytes(size))
    body=bytearray().join(rows[i] for i in anchors)
    for i,packet in enumerate(packets):
        starts.append(start+2*len(cols)+len(body))
        body+=struct.pack('<H',start+2*len(cols)+32*int(best[i]))+packet
    offsets=dict(zip(rows,starts))
    storage.write(bank,start,b''.join(struct.pack('<H',offsets[c]) for c in cols)+body+bytes(32))
    return bank,start


def cartridge_column(read,bank,addr,x):
    if bank<128:
        index,b=read(bank,addr+2*x,2)
        return read(b,0xc000+index*32,32)
    h=read(bank&127,addr+3*(x//128),3)
    b=h[0];root=int.from_bytes(h[1:],'little')
    ptr=int.from_bytes(read(b,root+2*(x%128),2),'little')
    info=read(b,ptr,6)
    raw=bytearray(read(b,int.from_bytes(info[:2],'little'),32))
    mask=int.from_bytes(info[2:],'little')
    delta=iter(read(b,ptr+6,mask.bit_count()))
    for k in range(32):
        if mask>>k&1:raw[k]=next(delta)
    return bytes(raw)
