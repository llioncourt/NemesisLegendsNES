"""The first world of Nemesis 2, using its MSX map reader and its NES counterparts."""
from hashlib import sha256
import json
import struct
import numpy as np
from PIL import Image
from assets import BASE, RGB, cartridge, encode_background, pack_columns, packed_tile, sequel_readers


def sequel_world(stage=None,slot=13,*,last_incoming=None):
    row,raw=cartridge("MSX","gradius2")
    b,graphics,_,vram=sequel_readers()
    if bytes(b.ROM)!=raw:raise ValueError("Sequel map source")
    root=BASE/"BaseMSX/AssetsROM"/row["id"]
    # The program copies lives and the actual first internal world to E200/E201.
    first_stage=raw[0x1ad9]
    if stage is None:stage=first_stage
    if raw[0x1ab1:0x1aba]!=bytes.fromhex("21d85a1100e2010200") or first_stage!=1:
        raise ValueError("Starting world at p00:5AD9")
    grid=graphics.filas_del_mapa(stage)
    if grid!=json.loads((root/f"mapas/fase-{stage:02d}.json").read_bytes()):
        raise ValueError("Sequel metatiles")
    first,last,stop=struct.unpack_from("<HHH",raw,8192+(0x6986&8191)+6*stage)
    if min(last,stop+1)-first>len(grid[0]):raise ValueError("Map boundaries")
    stars=raw[0x9e8:0xa08]
    width=stop+1 if last_incoming is None else (last_incoming+4)&~3
    grid=[[line[x-first] if first<=x<last else
           (0xfe+(stars[x%32]&1) if y+1==stars[x%32] else 0) for x in range(width)]
          for y,line in enumerate(grid)]
    original=graphics.pinta(grid,vram.de_la_fase(stage))
    tiles,attrs,patterns,palette=encode_background(original)
    ids=np.asarray(grid)
    solid_limit=raw[8192+(0x697a&8191)+stage]
    solid=(ids>=(9 if stage in (0,7,8) else 1))&(ids<solid_limit)
    mounts=json.loads((root/f"ondas/montagens-torretas-fase-{stage:02d}.json").read_bytes())["placements"]
    for a in mounts:
        column,bits=struct.unpack_from("<HB",raw,a["source"]["file_offset"])
        if (column,bits)!=(a["trigger_scroll_column"],a["flag"]):raise ValueError("Turret placement")
    addr=struct.unpack_from("<H",raw,8192+(0x7ce6&8191)+2*stage)[0]
    cues=[]
    while True:
        col,request=struct.unpack_from("<HB",raw,8192+(addr&8191));addr+=3
        cues.append((col,request))
        if col==65535:break
    return dict(slot=slot,native_stage=stage,rom=row["sha256"],columns=pack_columns(tiles,attrs,solid),chr=patterns,
                palette=palette,width=width,grid=grid,end=stop,mounts=mounts,cues=cues,
                mount_delay=raw[8192+(0x66c0&8191)],tile_start=first,tile_stop=last,
                collision_limit=solid_limit)


def gun_art(table,base_palette):
    row,_=cartridge("NES","gradius2")
    root=BASE/"BaseNES/AssetsROM"/row["id"]
    entries={e["id"]:e for e in json.loads((root/"lista.json").read_bytes())["assets"]}
    r=json.loads((root/"ataques/mira-da-torreta.json").read_bytes())
    shots=json.loads((root/"ataques/tiro-da-torreta.json").read_bytes())["graphics_contexts"][0]["frames"]
    # Native color-00 floor poses and color-80 ceiling poses, five angles each.
    names=r["frame_assets"][5:10]+r["frame_assets"][:5]+shots
    colors=[]
    images=[]
    from enemy_art import actor_picture
    for name in names:
        entry=entries[name];path=BASE/entry["file"]
        if sha256(path.read_bytes()).hexdigest()!=entry["sha256"]:raise ValueError(path)
        im=actor_picture(entry,2,0);images.append(im)
        for rgba in im.getdata():
            if rgba[3] and rgba[:3] not in colors:colors.append(rgba[:3])
    # Each actor uses its original NES colors. Two sprite palettes are reserved
    # for the common player ships and their projectiles.
    indices=[]
    for color in colors:
        found=np.flatnonzero((RGB==color).all(axis=1))
        if not len(found):raise ValueError(color)
        indices.append(int(found[0]))
    buckets=[list(base_palette[4*n+1:4*n+4]) for n in range(4)]
    pairs={table[i:i+32]:i//32 for i in range(0,len(table),32)}
    poses=[]
    for im in images:
        pix=np.asarray(im)
        used={indices[colors.index(tuple(p))] for p in pix[:,:,:3][pix[:,:,3]>0]}
        slot=next((i for i,v in enumerate(buckets) if used<=set(v)),None)
        if slot is None:raise ValueError("Original turret colors cannot share the current flight palettes")
        w=(im.width+7)//8*8;h=(im.height+15)//16*16;grid=np.zeros((h,w),np.uint8)
        for k,code in enumerate(buckets[slot]):
            mask=(pix[:,:,:3]==RGB[code]).all(axis=2)&(pix[:,:,3]!=0)
            grid[:im.height,:im.width][mask]=k+1
        pose=[]
        for y in range(0,h,16):
            for x in range(0,w,8):
                part=grid[y:y+16,x:x+8]
                if not part.any():continue
                for flag,chunk in ((0,part),(0x40,part[:,::-1]),(0x80,part[::-1]),(0xc0,part[::-1,::-1])):
                    packed=packed_tile(chunk[:8])+packed_tile(chunk[8:])
                    if packed in pairs:break
                else:
                    flag=0;packed=packed_tile(part[:8])+packed_tile(part[8:])
                pair=pairs.setdefault(packed,len(pairs))
                if pair>=128:raise ValueError("Sequel sprite page")
                pose.append((y-im.height//2,2*pair+1,slot+flag,x-im.width//2))
        poses.append(pose)
    return b"".join(pairs).ljust(4096,b"\0"),base_palette,poses,names
