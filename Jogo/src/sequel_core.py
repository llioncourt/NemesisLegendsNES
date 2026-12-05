"""Build the ten barrier/core drawings of the first Nemesis 2 mothership."""
from hashlib import sha256
import json
import struct
from hull import hull_table
import numpy as np
from PIL import Image
from assets import BASE, RGB, cartridge, encode_background, packed_tile


def core_graphics(chrrom,db,prepare=None,hud=None):
    row,raw=cartridge("MSX","gradius2")
    root=BASE/"BaseMSX/AssetsROM"/row["id"]
    index=json.loads((root/"lista.json").read_bytes())["assets"]
    assets=sorted((a for a in index if "/chefes/fase-1-chefe-1-" in a["id"]),key=lambda a:a["id"])
    if len(assets)!=10:raise ValueError("First mothership damage levels")
    source=assets[0]["source"]
    hp=raw[source["hp_instruction"]["file_offset"]+1]
    info=source["descriptor"];descriptor=raw[info["file_offset"]:info["file_offset"]+10]
    if hp!=17 or descriptor[5]!=144:raise ValueError("Mothership battle descriptor")
    screens=[]
    for a in assets:
        p=BASE/a["file"]
        if sha256(p.read_bytes()).hexdigest()!=a["sha256"]:raise ValueError(p)
        art=Image.open(p).convert("RGBA")
        ground=Image.new("RGB",art.size);ground.paste(art,mask=art.getchannel("A"))
        screens.append(np.asarray(ground))
    seq=np.stack(screens);whole=Image.fromarray(np.concatenate(screens))
    _,_,_,palette=encode_background(whole)
    colors=RGB[np.frombuffer(palette,np.uint8)].reshape(4,4,3).astype(np.int32)
    indexed=np.zeros(seq.shape[:3],dtype=np.uint8)
    attrs=np.zeros((16,16),np.uint8)
    # Every damage state must use the same quadrant palette: switching CHR
    # alone can then update the entire boss in one VBlank, independent of size.
    for y in range(0,80,16):
        for x in range(0,96,16):
            area=seq[:,y:y+16,x:x+16].astype(np.int32)
            err=((area[:,:,:,None,None,:]-colors[None,None,None,:3,:,:])**2*[3,5,2]).sum(axis=-1)
            group=int(err.min(axis=-1).sum(axis=(0,1,2)).argmin())
            attrs[6+y//16,9+x//16]=group
            indexed[:,y:y+16,x:x+16]=err[:,:,:,group].argmin(axis=-1)
    artmap=np.zeros((10,12),np.uint8);positions={}
    for y,x in np.ndindex(10,12):
        key=tuple(packed_tile(a[y*8:y*8+8,x*8:x*8+8]) for a in indexed)
        if any(any(p) for p in key):positions.setdefault(key,[]).append((y,x))
    changing=1;stable=64
    tables=[bytearray(4096) for a in assets]
    for key,locations in positions.items():
        if len(set(key))==1:
            tile=stable;stable+=1
        else:
            tile=changing;changing+=1
        if changing>64 or stable>256:raise ValueError("Boss pattern window")
        for y,x in locations:artmap[y,x]=tile
        for frame,pat in enumerate(key):tables[frame][tile*16:tile*16+16]=pat
    attr=(attrs[::2,::2]+4*attrs[::2,1::2]+16*attrs[1::2,::2]+64*attrs[1::2,1::2]).tobytes()
    if prepare:
        patch=prepare(artmap.tobytes(),attr,palette,18,12,1,indexed)
        tables=[patch(bytes(t)) for t in tables]
    first_private=len(chrrom)//1024
    pages={};page_table=[]
    for table in tables:
        for offset in range(0,4096,1024):
            chunk=bytes(table[offset:offset+1024])
            if chunk not in pages:
                pages[chunk]=len(chrrom)//1024;chrrom.extend(chunk)
            page_table.append(pages[chunk])
    attr=(attrs[::2,::2]+4*attrs[::2,1::2]+16*attrs[1::2,::2]+64*attrs[1::2,1::2]).tobytes()
    reg=11*8192
    cannon=[struct.unpack_from("<hbb",raw,reg+0xbba+i*4) for i in range(6)]
    vals={"core_nametable":artmap.tobytes(),"core_attributes":attr,"core_colors":palette,
          "core_desc":descriptor,"core_muzzle_y":[c[0]&255 for c in cannon],
          "core_muzzle_x":[c[1]&255 for c in cannon],"core_muzzle_dir":[c[2] for c in cannon]}
    source_code=hull_table("core_hull",indexed,db)+"".join(db(k,v) for k,v in vals.items())
    source_code+=f"CORE_HP = {hp}\nCORE_WINDOW = {struct.unpack_from('<H',raw,reg+0x94a)[0]}\n"
    from arena import unused_arena_cells
    middle=unused_arena_cells(chrrom,[page_table[i:i+4] for i in range(0,len(page_table),4)],artmap.tobytes(),first_private)
    private_huds=set(page_table[3::4])
    if hud is not None:
        if any(chrrom[p*1024:(p+1)*1024]!=chrrom[hud*1024:(hud+1)*1024] for p in private_huds):raise ValueError("Mothership HUD")
        page_table[3::4]=[hud]*len(page_table[3::4])
    return db("core_chr_pages",page_table),source_code,{"msx_shapes":[a["id"] for a in assets],"hits":hp,
        "muzzles":len(cannon),"boarding_ticks":300,"unique_chr_pages":len(pages),
        "unused_huds":sorted(private_huds-{hud}) if hud is not None else [],
        "spare_cells":middle+[(i,changing,64) for i in sorted(set(page_table[::4]))]}
