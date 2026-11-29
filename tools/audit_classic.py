"""Auditor independente para a geometria, o caminho da câmera e as entidades do Gradius de MSX."""
import csv
import gzip
import json
import struct
from PIL import Image
from common import ROOT,base,read

def verify(r,raw):
    b=base(r);rid=r["id"];maps=b/"Stages/Maps"/rid
    proof={"stages":0,"native_tiles":0,"observed_ends":0,"extended_VDP_cells":0,"equal_extended_VDP_cells":0,"star_only_stages":[],"bonus_returns":{},"actor_types":0,"actor_observations":0,"hardware_sprite_poses":0}
    def word(buf,i):return int.from_bytes(buf[i:i+2],"little")
    for row in read(maps/"route-index.json"):
        st=row["slot"];p=ROOT/row["comparison"];c=read(p)
        g=json.loads(gzip.decompress((ROOT/row["data"]).read_bytes()));grid=g["data"];width=len(grid[0]);assert width==g["last_observed_scroll"]+1 and len(grid)==22
        with Image.open(ROOT/row["image"]) as img:assert img.size==(width*8,176)
        start,end,lim=struct.unpack_from("<3H",raw,0x499+6*st);table=11*8192+0x17de+2*st
        ptr=word(raw,table);dictionary=11*8192+(0xff0 if st in (5,9,10,12) else 0)
        for x in range(width):
            if start<=x<=end:
                src=(11 if ptr<0xa000 else 12)*8192+(ptr&0x1fff)+6*((x-start)//4)
                ids=raw[src:src+6];expect=[raw[dictionary+16*ids[y//4]+4*(y%4)+((x-start)%4)] for y in range(22)]
            else:
                index=raw[0x78e+x%32]-1;expect=[246 if y==index else 0 for y in range(22)]
            assert expect==[line[x] for line in grid],(rid,st,x)
        events=list(csv.DictReader((ROOT/row["event_log"]).open(),delimiter="\t"))
        end_event=next(x for x in events if int(x["stage"])==st and x["event"] in ("branch","advance"))
        assert int(end_event["frame"])==row["end_frame"] and width==int(end_event["scroll"])+1
        dest=int(end_event["value"]);assert row["successor"]==(1 if end_event["event"]=="advance" and dest==9 else dest)
        if st>=9:proof["bonus_returns"][st]=row["successor"]
        if start==end==65535:proof["star_only_stages"].append(st)
        proof["native_tiles"]+=22*width;proof["stages"]+=1;proof["observed_ends"]+=1
        proof["extended_VDP_cells"]+=c["extended_VDP"]["frame_tiles_compared"];proof["equal_extended_VDP_cells"]+=c["extended_VDP"]["frame_tiles_equal"]
    assert proof["bonus_returns"]=={9:3,10:4,11:5,12:8}
    for a in read(b/"Entities/Enemies"/rid/"actor-types.json"):
        i=a["type_byte"];assert word(raw,0x1dfd+2*(i-1))==a["update_entry_cpu"] and word(raw,0x2b46+2*(i-1))==a["init_entry_cpu"]
        t=raw[0x2ba3+4*i:0x2ba7+4*i];assert t.hex()==a["template"]
        for attempt in a["initialization"]:
            slot=bytes.fromhex(attempt["bytes"]);assert (slot[0],slot[4],slot[6],slot[11],slot[12],slot[15])==(i,0x61,0x88,t[0],t[1],t[3])
        observations=json.loads(gzip.decompress((ROOT/a["trajectories"]).read_bytes()))["observations"];assert len(observations)==a["observations"]
        for pose in a["poses"]:
            data=(ROOT/pose["source_VRAM"]).read_bytes();vdp=(ROOT/pose["registers"]).read_bytes()
            descriptor=bytes.fromhex(pose["descriptor"]);sat=(vdp[5]&127)*128
            assert any(data[sat+4*y:sat+4*y+4]==descriptor for y in range(32))
            size=16 if vdp[1]&2 else 8;mul=2 if vdp[1]&1 else 1;offset=pose["pattern_offset"]
            with Image.open(ROOT/pose["image"]) as im:
                assert im.size==(size*mul,size*mul)
                for y in range(size):
                    for x in range(size):
                        actual=im.getpixel((x*mul,y*mul))[3]
                        expected=bool(data[offset+y+(x//8)*16]&(128>>(x%8))) and bool(descriptor[3]&15)
                        assert bool(actual)==expected
            proof["hardware_sprite_poses"]+=1
        proof["actor_types"]+=1;proof["actor_observations"]+=len(observations)
    assert proof["actor_types"]==31 and proof["observed_ends"]==12
    return proof
