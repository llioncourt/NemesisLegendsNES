"""Compile the Big Core of the Gradius II boss rush as a full-size NES background."""
import numpy as np
from assets import cartridge, catalogue, packed_tile, tiles_nes
from hull import hull_table
from enemy_art import book, background, video

def big_core(chrrom,db,prepare=None):
    source=next(a for a in catalogue(book().row,"chefes-de-fundo") if a["id"].endswith("/fase-5-big-core"))
    image, ids, attrs=background(source,5,source["source"]["first_world_pixel"])
    raw,palette=video(5,source["source"]["first_world_pixel"])
    tiles=tiles_nes(raw[4096:])[ids].copy()
    tiles[~np.asarray(source["details"]["cell_mask"],bool)]=0
    intact=tiles.transpose(0,2,1,3).reshape(64,96)
    groups=np.zeros((15,16),np.uint8)
    used={}
    for y,x in np.argwhere(tiles.any(axis=(2,3))):
        cell=((9+y)//2,(19+x)//2)
        if cell in used and used[cell]!=attrs[y,x]:raise ValueError("Boss quadrant alignment")
        used[cell]=int(attrs[y,x]);groups[cell]=attrs[y,x]
    from hud import panel_palette
    if 3 in used.values():raise ValueError("HUD palette overlaps Big Core")
    palette=bytes(palette[:12])+panel_palette()
    groups=np.pad(groups,((0,1),(0,0)));groups[13:,:]=3
    attributes=(groups[::2,::2]+4*groups[::2,1::2]+16*groups[1::2,::2]+64*groups[1::2,1::2]).tobytes()
    frames=[]
    for damage in range(4):
        field=intact.copy()
        for left,right in ((4,12),(12,20),(20,24))[:damage]:
            field[25:39,left:right]=0
        frames.append(field)
    tile_ids=np.zeros((8,12),np.uint8);unique={tuple([bytes(16)]*4):0}
    for y,x in np.ndindex(tile_ids.shape):
        key=tuple(packed_tile(frame[8*y:8*y+8,8*x:8*x+8]) for frame in frames)
        tile_ids[y,x]=unique.setdefault(key,len(unique))
    patch = prepare(tile_ids.tobytes(), attributes, palette, 19, 9, 0, np.stack(frames)) if prepare else lambda table: table
    pages=[]
    intact_page=None
    for i in range(4):
        sheet=patch(b"".join(key[i] for key in unique).ljust(4096,b"\0"))
        pages.append(len(chrrom)//1024)
        if intact_page is None:
            intact_page=sheet;chrrom.extend(sheet)
        else:
            assert sheet[1024:]==intact_page[1024:]
            chrrom.extend(sheet[:1024])
    _,msx=cartridge("MSX","gradius")
    def native(cpu,length):return msx[8192+(cpu&8191):8192+(cpu&8191)+length]
    table={"big_tiles":tile_ids.tobytes(),"big_attrs":attributes,"big_palette":palette[:16],
           "big_pages":pages,"big_entry":native(0x7ed9,13),"big_stop":native(0x7ced,1),
           "big_duration":native(0x7cf0,2),"big_cadence":native(0x7e38,1),"big_steps":native(0x7e48,1),
           "big_muzzle_y":native(0x7e03,8)[::2],"big_muzzle_x":native(0x7e03,8)[1::2]}
    from arena import unused_arena_cells
    from stage6 import SKY_TILE
    middle=unused_arena_cells(chrrom,[(p,pages[0]+1,pages[0]+2) for p in pages],tile_ids.tobytes(),pages[0],range(SKY_TILE,SKY_TILE+16))
    middle.extend((p,i,64) for p in pages for i in [len(unique)] if i<64)
    return hull_table("big_hull",frames,db)+"".join(db(k,v) for k,v in table.items()),{"source":source["id"],"file":source["file"],
            "size":list(image.size),"barriers":3,"chr_pages":pages,"spare_cells":middle,"intact_cells":source["details"]["used_cells"]}
