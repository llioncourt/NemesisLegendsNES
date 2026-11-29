"""Resolve the graphic actually used by a Gradius II actor from its PRG/CHR banks."""
from functools import lru_cache
from types import SimpleNamespace

import numpy as np
from PIL import Image
from assets import BASE, RGB, cartridge, catalogue, compose, tiles_nes
from asset_nes_boss_layers import crop_grid, palette_and_chr, tile_picture
from cartridge_terrain import Layout

@lru_cache(maxsize=1)
def book():
    row, raw = cartridge("NES", "gradius2")
    return SimpleNamespace(row=row, raw=raw, root=BASE/"BaseNES/AssetsROM"/row["id"])

@lru_cache(maxsize=None)
def video(stage, scroll):
    page, palette, context = palette_and_chr(book(), stage, scroll)
    selector=context["chr"]
    if not context["scroll_changes"]:
        begin=selector["bank_table_offset"]
        if list(book().raw[begin:begin+8])!=selector["physical_banks_1k"]:
            raise ValueError("Native CHR bank directory")
    return bytes(page), palette

def verified_picture(asset, picture):
    picture = picture.convert("RGBA")
    reference = Image.open(BASE/asset["file"]).convert("RGBA")
    if picture.size != reference.size or picture.tobytes() != reference.tobytes():
        raise ValueError(("CHR/PRG disagreement", asset["id"]))
    return picture

@lru_cache(maxsize=1)
def formation_index():
    return {a["id"].split("/")[-1]: a for a in catalogue(book().row,"formacoes") if a["category"]=="inimigos"}

def formation(actor, record, attribute, stage):
    asset=formation_index()[f"ator-{actor:02x}-ficha-{record:02x}-cor-{attribute:02x}-fase-{stage}-scroll-0000"]
    return asset, actor_picture(asset,stage,0)

@lru_cache(maxsize=1)
def native_records():
    return {a["id"]:a for a in catalogue(book().row,"bancos") if a["category"]=="metasprites"}

def actor_picture(asset,stage,scroll):
    source=asset["source"]
    record=source.get("record")
    if record is None:
        record=native_records()[source["contexts"][0]["record_asset"]]["source"]
    raw=book().raw
    offset=record["file_offset"]
    data=raw[offset:offset+record["length"]]
    attr=asset["details"]["attribute"]
    if record["pointer_table_entry"] is None and len(data)==4:
        t1,a1,t2,a2=data
        pieces=[[-8,t1,a1|attr,-8],[-8,t2,a2|attr,0]]
    elif len(data)==3 and data[0]==0xfd:
        ptr=record["pointer_table_entry"]
        cpu=int.from_bytes(raw[ptr:ptr+2],"little")
        if 16+3*16384+(cpu&16383)!=offset:raise ValueError("Single sprite pointer")
        pieces=[[-8,data[1],data[2]|attr,-4]]
    else:
        raise ValueError(("Unsupported actor record",asset["id"]))
    if pieces!=asset["details"]["parts_y_tile_attr_x"]:raise ValueError(("PRG actor coordinates",asset["id"]))
    page,pal=video(stage,scroll)
    return verified_picture(asset,compose(pieces,tiles_nes(page),pal[16:],RGB))

@lru_cache(maxsize=None)
def layout(stage):return Layout(book().row,stage-1)

@lru_cache(maxsize=None)
def stage_tiles(stage):
    maps=layout(stage)
    pages=[maps.render_page(page) for page in maps.seq]
    return tuple(np.hstack([page[i] for page in pages]) for i in range(3))

def background(asset, stage, scroll):
    page,pal=video(stage,scroll)
    detail=asset["details"]
    boss="tile_ids" in detail
    if boss:
        maps=layout(stage);grid=maps.render_page(asset["source"]["native_page"])
        mask=(grid[0]!=maps.render_page(0)[0]) & grid[2].astype(bool) & (grid[0]!=0)
        (ids,attrs,mask),box=crop_grid(grid,mask)
        if list(box)!=detail["box_tiles"]:raise ValueError("Boss crop from PRG")
    else:
        context=asset["source"]["contexts"][0]
        l,t,r,b=context["world_tile_box"]
        ids,attrs,mask=[v[t:b,l:r].copy() for v in stage_tiles(stage)]
        for x,y,expected,offset in context["writes_xy_tile_file"]:
            if book().raw[offset]!=expected:raise ValueError("Moai PRG packet")
            ids[y,x]=book().raw[offset];mask[y,x]=1
        if context["written_attributes"]:raise ValueError("Unexpected moai palette override")
    if not np.array_equal(ids,detail.get("tile_ids",detail.get("native_tile_matrix"))) or not np.array_equal(attrs,detail.get("attribute_indices",detail.get("palette_indices"))):
        raise ValueError(("Native map cells",asset["id"]))
    picture=tile_picture(ids,attrs,mask.astype(bool),page,pal,boss)
    return verified_picture(asset,picture),ids,attrs
