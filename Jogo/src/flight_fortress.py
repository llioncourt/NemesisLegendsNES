"""Compile the fortress gun's original two-cell edits on the converted map."""
import struct

import numpy as np
from PIL import Image
from assets import RGB, packed_tile


def dissolve_pages(raw, chrrom, rooms, stops):
    # The MSX rotates its pattern mask three bits per byte, and shifts FE
    # by one bit on each completed pass. Apply the same mask to both NES planes.
    if raw[0x670c:0x670e] != bytes([0x36,0xfe]):
        raise ValueError("MSX dissolve mask")
    pages=[]
    stored={}
    live={}
    for room,stop in zip(rooms,stops):
        original=room["chr"]
        mask=0xfe
        for step in range(8):
            data=bytes(v & (((mask >> (3*(i%8)%8)) | (mask << (8-3*(i%8)%8))) & 255)
                       for i,v in enumerate(original))
            from field_effects import FIRST_PAIR
            limit=FIRST_PAIR*32
            frame=data[:limit]+original[limit:3072]
            if frame not in stored:
                stored[frame]=len(chrrom)//1024
                chrrom.extend(frame)
            page=stored[frame]
            pages.append(page)
            # Shooting stops the camera at the terminal event. Warp consumes
            # 32 more horizontal pixels per mask. Each new column is blank.
            # Keep the two neighboring columns for fine scroll and NMI latency.
            left=max(0,stop-31+step*4-2)
            names={t for column in room['columns'][left:stop+3] for t in column[:22]}
            for x,editable in room['dissolve_columns'].items():
                if left<=x<stop+3:names.update(editable)
            names.update((0,190,191))
            for t in names:
                if t<192:live.setdefault(page+t//64,set()).add(t%64)
            mask=(mask<<1)&255
    spares=[]
    for page in sorted({p+d for p in pages for d in range(3)}):
        for tile in sorted(set(range(1,64))-live.get(page,set())):
            pos=page*1024+tile*16
            chrrom[pos:pos+16]=bytes(16)
            spares.append((page,tile,tile+1))
    return pages,spares


def fortress_gun(raw, room):
    import graficos
    vram=graficos.caracteres_de_la_fase(raw, 7)
    limit=struct.unpack_from("<H",raw,0x499+7*6+4)[0]
    cell=struct.unpack_from("<H",raw,0x47d0)[0]-0xed00
    row,x=divmod(cell,32)
    world=limit-31+x
    record=room["columns"][world]
    palette=room["palette"]
    patterns=bytearray(room["chr"])
    # Allocate after every tile referenced anywhere in this room.
    used=max(max(c[:22]) for c in room["columns"])+1
    ids=[]
    for pos in (0x473d,0x4799,0x479e):
        if raw[pos]!=0x11:raise ValueError("Unexpected gun graphics operand")
        top,bottom=raw[pos+2],raw[pos+1]
        for i,code in enumerate((top,bottom)):
            yy=row+i
            q=((world//2)&1)*2+((yy//2)&1)*4
            attr=(record[25+yy//4]>>q)&3
            colors=RGB[np.frombuffer(palette[4*attr:4*attr+4],dtype=np.uint8)].astype(np.int32)
            im=Image.new("RGB",(8,8))
            graficos.dibuja_caracter(im.load(),vram,code,0,0,yy//8)
            diff=np.asarray(im).astype(np.int32)[:,:,None,:]-colors
            pattern=packed_tile((diff**2*[3,5,2]).sum(axis=3).argmin(axis=2))
            which=next((t for t in range(used) if patterns[t*16:t*16+16]==pattern),used)
            if which==used:
                if which>=256:raise ValueError("Fortress background CHR full")
                patterns[which*16:which*16+16]=pattern
                used+=1
            ids.append(which)
    room["chr"]=bytes(patterns)
    room["dissolve_columns"]={world:set(ids)}
    ppu=0x2000+((world//32)&1)*0x400+(row+4)*32+world%32
    speed=struct.unpack_from("<16H",raw,0x47af)
    velocity=tuple(speed)+tuple((-v)&65535 for v in speed)
    return {"gun_tiles":ids,"gun_ppu":[ppu>>8,ppu&255],
            "gun_vel_lo":[v&255 for v in velocity],"gun_vel_hi":[v>>8 for v in velocity],
            "gun_duration":raw[0x472d:0x472f],"gun_delay":[raw[0x47a5]],
            "gun_position":[raw[0x474d]+8,raw[0x474b]+40],"gun_hp":[raw[0x4751]],
            "gun_shot_x":[raw[0x4778]],"gun_shot_y":[raw[0x4777]+40,raw[0x477e]+40]}
