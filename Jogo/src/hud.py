"""The original Gradius USA HUD packets, CHR glyphs and highlight colors."""
from functools import lru_cache
from assets import cartridge

@lru_cache(maxsize=1)
def hud_source():
    _,rom=cartridge("NES","gradius")
    table=1660-2*15
    def offset(n):
        return 16+(int.from_bytes(rom[table+2*n:table+2*n+2],"little")&0x7fff)
    assert rom[offset(15):offset(15)+2]==bytes.fromhex("2384")
    palette=rom[offset(16)+2:offset(16)+10]
    if palette!=bytes.fromhex("0f12300f0f27300f"):raise ValueError("USA playfield HUD palette")
    source=[rom[offset(n)+(2 if n==15 else 0):offset(n)+(2 if n==15 else 0)+4] for n in (15,21,22,23,24,27)]
    unused=rom[offset(25):offset(25)+4]
    if rom[offset(17):offset(17)+2]!=bytes.fromhex("23a2") or rom[offset(18):offset(18)+2]!=bytes.fromhex("23b4"):
        raise ValueError("USA status line layout")
    base=16+rom[4]*16384+8192
    def tile(i,selected=False):
        planes=rom[base+16*i:base+16*(i+1)]
        ink=bytes(x&~y for x,y in zip(planes[:8],planes[8:]))
        light=bytes(y&~x for x,y in zip(planes[:8],planes[8:]))
        return ink+(bytes(x|y for x,y in zip(ink,light)) if selected else light)
    cells=b"".join(source)
    tiles=[bytes(16)]+[tile(i,active) for active in (False,True) for i in cells]
    tiles.extend(tile(i) for i in [*range(0x30,0x3a),0x61,0x66,0x64,0x65])
    tiles.extend(tile(i,active) for active in (False,True) for i in unused)
    return b"".join(tiles).ljust(2048,b"\0"),bytes([palette[0],palette[1],palette[2],palette[5]])


@lru_cache(maxsize=1)
def field_hud():
    # Both rows can share one resident 1 KiB page after identical framed
    # glyphs are deduplicated. Zero stays the field's transparent tile.
    raw=hud_source()[0]
    glyphs=[raw[i:i+16] for i in range(0,71*16,16)]
    unique=list(dict.fromkeys(glyphs[1:]))
    if len(unique)!=64 or bytes(16) in unique:
        raise ValueError("Field HUD must fit in tile IDs $c0..$ff")
    return b"".join(unique),bytes([0]+[192+unique.index(g) for g in glyphs[1:]])


def meter_tiles():
    """First pattern page, shared with the story and menu numeral fonts."""
    return hud_source()[0][:1024]
