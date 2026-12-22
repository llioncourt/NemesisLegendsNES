"""Build individual planet poses, debris sprites and text commands from Nemesis."""
import json
import struct
from hashlib import sha256

import numpy as np
from PIL import Image
from assets import BASE, RGB, cartridge, catalogue, encode_background, packed_tile
from hud import meter_tiles


def ending_art(chrrom, db):
    import graficos as g
    msx, raw=cartridge("MSX","gradius")
    vr=bytearray(16384)
    for dest,addr in ((0x2418,0xa0db),(0x0418,0xa3f4)):
        for third in range(3):
            g.descomprime(raw,vr,10,addr,dest+third*2048)
    g.descomprime(raw,vr,10,0xa683,0x1800)
    def packet(offset):
        lines=[]
        while True:
            address=struct.unpack_from("<H",raw,offset)[0]
            offset+=2
            start=offset
            while raw[offset]<254:offset+=1
            lines.append((address,list(raw[start:offset])))
            offset+=1
            if raw[offset-1]==255:return lines
    poses=[[code for _,row in packet(0xfb2) for code in row]]
    poses.extend(raw[0x2340+16*i:0x2350+16*i] for i in range(3))
    canvas=Image.new("RGB",(128,32))
    for i,cells in enumerate(poses):
        if len(cells)!=16:raise ValueError("4x4 ending planet")
        for j,code in enumerate(cells):
            g.dibuja_caracter(canvas.load(),vr,code,32*i+8*(j%4),8*(j//4),(5+j//4)//8)
    tiles,attributes,patterns,pal=encode_background(canvas)
    tile_data=bytearray(patterns[:(int(tiles.max())+1)*16])
    def add(pattern):
        for i in range(0,len(tile_data),16):
            if tile_data[i:i+16]==pattern:return i//16
        tile_data.extend(pattern)
        return len(tile_data)//16-1
    def glyph(char,code):
        if char==" ":return 0
        for key in ("gradius","salamander"):
            cart,_=cartridge("NES",key)
            for asset in catalogue(cart,"fontes"):
                if asset["category"]!="caracteres" or asset.get("group")!=char:continue
                path=BASE/asset["file"]
                if sha256(path.read_bytes()).hexdigest()!=asset["sha256"]:raise ValueError(path)
                im=Image.open(path).convert("RGBA")
                if im.size==(8,8):
                    pix=np.asarray(im)
                    mask=(pix[:,:,3]>0)&(pix[:,:,:3].max(axis=2)>0)
                    if mask.any():return add(packed_tile(mask.astype(np.uint8)))
        if char.isdigit():
            hud=meter_tiles()
            return add(hud[(49+int(char))*16:(50+int(char))*16])
        # MSX has a complete native font, including letters absent from the NES labels.
        for loc in (0x1851,0x185d):
            src=struct.unpack_from("<H",raw,loc+1)[0]-0x4000
            dest=struct.unpack_from("<H",raw,loc+4)[0]&0x7ff
            n=struct.unpack_from("<H",raw,loc+7)[0]
            p=8*code-dest
            if 0<=p<=n-8:return add(raw[src+p:src+p+8]+bytes(8))
        raise ValueError(char)
    nr,nc=3,14
    planet=[];attrs=[]
    for i in range(4):
        planet.extend(tiles[:,4*i:4*i+4].flatten())
        a,b=attributes[:,2*i:2*i+2]
        attrs.extend((int(a[0])*4+int(b[0])*64,int(a[1])+16*int(b[1])))
    msgs=[next(a for a in catalogue(msx,"mensagens") if a["id"].endswith("/textos/volta-1-comum"))]
    ending=msgs[0]["source"]
    cadence=raw[0xeb3]
    steps=[]
    for block,delay in (("packet",raw[0xea8]),("bonus",0)):
        for addr,codes in packet(ending[block]["file_offset"]):
            for j,c in enumerate(codes):
                char=" " if c==0 else chr(ord("0")+c-16) if 16<=c<26 else chr(ord("A")+c-33)
                position=0x2000+32*nr+addr-0x3800+j
                steps.append([position>>8,position&255,glyph(char,c),cadence])
        steps[-1][-1]+=delay
    hud=meter_tiles()
    power=[add(hud[i*16:(i+1)*16]) for i in range(1,49)]
    if len(tile_data)>4096:raise ValueError("Ending BG bank")
    bg=len(chrrom)//1024
    chrrom.extend(tile_data.ljust(4096,b"\0"))
    ob=len(chrrom)//1024
    debris=bytearray()
    for index in (0x2c,0x30,0x34,0x38):
        cells=vr[0x1800+8*index:0x1820+8*index]
        for side in range(2):
            half=cells[16*side:16*side+16]
            debris.extend(half[:8]+bytes(8)+half[8:]+bytes(8))
    assert len(debris)<=1024
    chrrom.extend(debris.ljust(1024,b"\0"))
    dx=[];dy=[]
    for kind in range(2):
        for j in range(16):
            y,x=struct.unpack_from("<hh",raw,0xd3e+4*j)
            dx.append(x>>kind);dy.append(y>>kind)
    particle_ink=np.array(g.PALETA[raw[0xd38]&15],np.int32)
    color=int(np.argmin(((RGB.astype(np.int32)-particle_ink)**2).sum(axis=1)))
    tables={"ending_palette":pal,"ending_planet":planet,"ending_attributes":attrs,
            "ending_text_hi":[s[0] for s in steps],"ending_text_lo":[s[1] for s in steps],
            "ending_text_tile":[s[2] for s in steps],"ending_text_delay":[s[3] for s in steps],
            "ending_meter":power,"ending_meter_time":list(raw[0xc10:0xc16]),
            "debris_dx":[v&255 for v in dx],"debris_dxh":[v>>8&255 for v in dx],
            "debris_dy":[v&255 for v in dy],"debris_dyh":[v>>8&255 for v in dy]}
    text=f"END_BG = {bg}\nEND_SPRITES = {ob}\nEND_GLYPHS = {len(steps)}\nEND_INK = {color}\n"
    local_keys=("debris_dx","debris_dxh","debris_dy","debris_dyh","ending_text_delay","ending_palette")
    local="".join(db(k,tables.pop(k)) for k in local_keys)
    return text+"".join(db(k,v) for k,v in tables.items()), local, {"planet_poses":4,"debris_directions":16,
        "debris_slot_count":32,"rendered_glyph_commands":len(steps),"source_offset":ending["packet"]["file_offset"]}
