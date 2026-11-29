"""Auditoria da progressão e dos bancos exibidos em Nemesis 2 de MSX."""
import csv
import struct
from PIL import Image
from common import ROOT,base,read
from audit_character_scenes import PALETTE

def check(r,raw):
    d=base(r)/"Stages/Events"/r["id"];travel=read(d/"viagem.json");checks=travel["independent_hardware_oracle"]
    with (ROOT/checks["trace"]).open() as f:rows=list(csv.DictReader(f,delimiter="\t"))
    flow=[tuple(int(z[k]) for k in ("stage","input","result","other")) for z in rows if z["kind"]=="flow"]
    assert flow==list(map(tuple,travel["advance"])) and len(set((s,v) for s,v,_,_ in flow))==2048
    ret=[z for z in rows if z["kind"]=="return"];assert len(ret)==64
    assert all(int(z["input"])==int(z["result"]) and int(z["auxiliary"])==int(z["other"]) for z in ret)
    bymap={z["stage"]:z for z in travel["maps"]};assert set(bymap)==set(range(12))
    native=0
    for z in rows:
        if z["kind"]!="music":continue
        s,n,v=int(z["stage"]),int(z["input"]),int(z["result"]);edge=next(a for a in bymap[s]["music"] if a["upper_scroll_column"]>=n)
        assert v==(0xf1 if edge["upper_scroll_column"]==n else edge["command_before_threshold"])
        assert int(z["other"])==0x4000+edge["offset"]+2
        native+=1
    stages=[];live_music=0
    for k,row in bymap.items():
        for atom in row["music"]:
            n,a=struct.unpack_from("<HB",raw,atom["ROM_offset"]);assert n==atom["upper_scroll_column"] and a==atom["command_before_threshold"]
        assert struct.unpack_from('<H',raw,row["music_pointer_ROM"])[0]==row["music"][0]["CPU"]
        for path in row["runs"]:
            run=read(ROOT/path);trace=(ROOT/run["name_tables"]).read_bytes();assert len(trace)==run["frames_sampled"]*776
            assert max(struct.unpack_from("<H",trace,i+4)[0] for i in range(0,len(trace),776))==run["rightmost_column"]
            with (ROOT/run["events"]).open() as f:activity=list(csv.DictReader(f,delimiter="\t"))
            assert any(z["kind"]=="selecao" and int(z["stage"])==k for z in activity)
            for mark in [z for z in activity if z["kind"]=="musica"]:
                col=int(mark["scroll"]);e=next(a for a in row["music"] if a["upper_scroll_column"]>=col)
                assert int(mark["value"])==e["command_before_threshold"];live_music+=1
        v=(ROOT/row["VRAM"]).read_bytes();reg=(ROOT/row["VDP"]).read_bytes();nt=(reg[2]&15)<<10
        with Image.open(ROOT/row["image"]) as im:
            assert im.size==(256,192)
            for y in range(192):
                for x in range(256):
                    ch=v[nt+(y//8)*32+x//8];ofs=2048*(y//64)+8*ch+(y%8)
                    pattern=v[(reg[4]&4)*2048+(ofs&((reg[4]&3)*2048+2047))]
                    color=v[(reg[3]&128)*64+(ofs&((reg[3]&127)*64+63))]
                    index=(color>>4 if pattern&(128>>(x%8)) else color&15) or (reg[7]&15)
                    assert im.getpixel((x,y))==PALETTE[index]
        stages.append({"stage":k,"windows":row["name_table_frames"],"last_column_seen":row["rightmost_column"],"music_limits":len(row["music"])})
    return {"advance_cases":len(flow),"special_returns":len(ret),"music_boundaries":native,"calls_during_gameplay":live_music,"maps":stages}
