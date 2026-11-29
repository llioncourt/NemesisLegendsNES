"""PPU nametable alignment, rolling star sprites, and MSX breakable cells."""
import numpy as np

from assets import packed_tile, tiles_nes


def physical_bias(end):
    return (32-((end-31)&~3))&63


def flight_stars(room, art, turret, poses):
    ys=[]
    patterns=tiles_nes(room['chr'])
    for column in room["columns"][:32]:
        occupied=[(r,t) for r,t in enumerate(column[:22]) if t]
        if len(occupied)!=1: raise ValueError("MSX opening star column")
        y,t=occupied[0]
        tile=patterns[t]!=0
        if list(map(tuple,np.argwhere(tile)))!=[(0,3)]:
            raise ValueError("MSX opening star pattern")
        ys.append(32+y*8-1)
    # Keep the small star in the three resident OBJ pages, including the
    # boss arena, where the last OBJ page changes for the explosions.
    used={tile for pose in poses for _,tile,_,_ in pose}
    pair=next(n for n in range(96) if 2*n+1 not in used and
              all(not any(t[n*32:n*32+32]) for t in (*art,turret)))
    dot=packed_tile(tile.astype(np.uint8)*2)+bytes(16)
    def put(table):
        data=bytearray(table.ljust(32*pair+32,b"\0"))
        data[32*pair:32*pair+32]=dot
        return bytes(data)
    return [put(t) for t in art],put(turret),2*pair+1,ys


def breakable_stones(room, raw, db):
    def code(addr, text):
        data=bytes.fromhex(text)
        if raw[addr-0x4000:addr-0x4000+len(data)]!=data:
            raise ValueError(("MSX stone rule",hex(addr)))
    code(0x9945,"0e051ad644fe01c9")
    code(0x9fbf,"fe042805cd2f993815")
    code(0x9fdd,"af1279cdde49")
    code(0xa000,"cd2f99300aaf1279cdde49")
    masks={bytes(3):0}
    pattern=raw[0x9949-0x4000]  # Immediate operand of SUB in the group-five test.
    total=0
    for x,col in enumerate(room["columns"]):
        bits=sum(1<<y for y,line in enumerate(room["grid"]) if line[x]==pattern)
        total+=bits.bit_count()
        idx=masks.setdefault(bits.to_bytes(3,"little"),len(masks))
        room["columns"][x]=col[:31]+bytes([idx])
    return "".join(db("rock_native_"+str(i),[m[i] for m in masks]) for i in range(3)),total
