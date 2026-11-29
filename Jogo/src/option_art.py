"""Gradius II (Famicom) trailing Option, including its owner-dependent colors."""
from functools import lru_cache
from assets import RGB, compose, tiles_nes
from enemy_art import book, native_records, video

@lru_cache(maxsize=1)
def option_source():
    b=book();rom=b.raw
    def prg(cpu,size):return rom[16+cpu-0x8000:16+cpu-0x8000+size]
    if prg(0xa025,12)!=bytes.fromhex("20db9fa203bd1005f00bca10"):
        raise ValueError("Option pickup and free slot")
    if prg(0xa0ff,6)!=bytes.fromhex("20f2a1bc1405") or prg(0xa111,16)!=bytes.fromhex("b90004186d07059d9504b901049dbb04"):
        raise ValueError("Draw selector and trailing position")
    if prg(0xa1f2,14)!=bytes.fromhex("8a1865622903a8b900a29d6f0460"):
        raise ValueError("Option slot plus four-phase counter")
    if prg(0xa1b5,8)!=bytes.fromhex("a421b9879f9de104"):
        raise ValueError("Owner attribute on the cleared Option slot")
    ticker=16+0x1e6b7
    if rom[ticker:ticker+8]!=bytes.fromhex("a51b2903d002e662"):raise ValueError("Option clock")
    cycle=tuple(prg(0xa200,4));attrs=tuple(prg(0x9f87,2))
    if cycle!=(4,0x89,0x8a,0x89) or attrs!=(9,0):raise ValueError("Option ROM selectors")
    return cycle,attrs

@lru_cache(maxsize=None)
def option_frame(player,record,stage=1):
    row=book().row
    attr=option_source()[1][player]
    key=f"{row['id']}/metasprites/fase-{stage}-ficha-{record:02x}"
    entry=native_records()[key];origin=entry["source"];rom=book().raw
    offset=origin["file_offset"];raw=rom[offset:offset+origin["length"]]
    if origin["pointer_table_entry"] is None:
        parts=[[-8,raw[0],raw[1]|attr,-8],[-8,raw[2],raw[3]|attr,0]]
    else:
        ptr=origin["pointer_table_entry"]
        addr=int.from_bytes(rom[ptr:ptr+2],"little")
        if offset!=16+3*16384+(addr&16383) or raw[0]!=0xfd:raise ValueError(key)
        parts=[[-8,raw[1],raw[2]|attr,-4]]
    if parts!=[[y,t,a|attr,x] for y,t,a,x in entry["details"]["parts_y_tile_attr_x"]]:raise ValueError(key)
    page,palette=video(stage,0)
    im=compose(parts,tiles_nes(page),palette[16:],RGB)
    item={"id":f"{row['id']}/satelites/option-j{player+1}-ficha-{record:02x}",
          "details":{"parts_y_tile_attr_x":parts,"origin":[min(p[3] for p in parts),-8]}}
    return item,im
