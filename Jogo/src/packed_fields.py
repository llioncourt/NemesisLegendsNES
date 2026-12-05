"""Eight-column, independently seekable terrain streams for the 6502 field cache."""
from functools import lru_cache


def packed_room(i):
    return i >= 1


def compress(block):
    out=bytearray()
    literals=bytearray()

    def flush():
        while literals:
            size=min(128,len(literals))
            out.append(size-1)
            out.extend(literals[:size])
            del literals[:size]

    pos=0
    while pos<len(block):
        maximum=min(130,len(block)-pos)
        match=0
        # The native copy permits overlap, including a distance-one run.
        lo,hi=3,maximum
        while lo<=hi:
            n=(lo+hi)//2
            found=block.rfind(block[pos:pos+n],max(0,pos-256),pos+n-1)
            if found>=0:
                match,source=n,found
                lo=n+1
            else:
                hi=n-1
        if match:
            flush()
            out.extend((125+match,pos-source-1))
            pos+=match
        else:
            literals.append(block[pos])
            pos+=1
    flush()
    return bytes(out)


def encode(cols,storage):
    cols=tuple(cols)+(bytes(32),)*(8-len(cols))
    if len(cols)!=8 or any(len(c)!=32 for c in cols):raise ValueError("Terrain group size")
    raw=b''.join(cols)
    transpose=bytes(v for line in zip(*cols) for v in line)
    choices=(bytes([0])+raw,bytes([1])+compress(raw),bytes([2])+compress(transpose))
    return storage.add(min(choices,key=len))


def unpack(read,bank,ptr):
    mode=read(bank,ptr,1)[0]
    ptr+=1
    if mode==0:return read(bank,ptr,256)
    if mode not in (1,2):raise ValueError(("Invalid terrain stream",mode))
    out=bytearray()
    while len(out)<256:
        ctrl=read(bank,ptr,1)[0]
        ptr+=1
        if ctrl<128:
            out.extend(read(bank,ptr,ctrl+1))
            ptr+=ctrl+1
        else:
            distance=read(bank,ptr,1)[0]+1
            ptr+=1
            if distance>len(out):raise ValueError(("Terrain back-reference",distance,len(out)))
            for _ in range(ctrl-125):out.append(out[-distance])
    if len(out)!=256:raise ValueError("Terrain group overflow")
    return bytes(out) if mode==1 else bytes(out[row*8+column] for column in range(8) for row in range(32))


@lru_cache(2048)
def read_group(read,bank,ptr):
    return unpack(read,bank,ptr)


def cartridge_column(read,bank,addr,x):
    if bank<128:
        index,b=read(bank,addr+2*x,2)
        return read(b,0xc000+index*32,32)
    b,lo,hi=read(bank&127,addr+3*(x//8),3)
    decoded=read_group(read,b,lo+256*hi)
    start=(x%8)*32
    return decoded[start:start+32]
