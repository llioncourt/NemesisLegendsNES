"""Verifica diretamente os ponteiros, as tabelas e as cores do VDP das operações com personagens de fundo."""
import csv
import hashlib
import struct
from PIL import Image
from common import ROOT,base,read

PALETTE=[(0,0,0),(0,0,0),(33,200,66),(94,220,120),(84,85,237),(125,118,252),(212,82,77),(66,235,245),(252,85,84),(255,121,120),(212,193,84),(230,206,128),(33,176,59),(201,91,186),(204,204,204),(255,255,255)]
def verify(r,raw):
    totals={"scenes":0,"name_layer_frames":0,"boss_types":0,"boss_poses":0,"boss_pixels":0,"stage_changes":0,"assisted_stage_changes":0}
    for s in (1,4):
        record=read(base(r)/"Stages/Maps"/r["id"]/f"cena-{s:02d}/cena.json")
        assert struct.unpack_from("<3H",raw,record["static_range_file_offset"])==tuple(record["range_and_limit"])
        assert record["range_and_limit"][:2]==[65535,65535] and list(raw[0x1428:0x1448])==record["star_rows"]
        if s==4:assert list(raw[record["boss_selector_ROM_offset"]:record["boss_selector_ROM_offset"]+4])==record["boss_order_ROM"]
        route=read(ROOT/record["selected_run"]);n=record["frames_sampled"];fpath=ROOT/record["raw_frames"]
        if route["exit"]:
            assert int(route["exit"]["stage"])!=s
            totals["stage_changes"]+=1
            if record["conditional_exit_input"]:
                with (ROOT/record["conditional_exit_input"]).open() as fp:inputs=list(csv.DictReader(fp,delimiter="\t"))
                assert inputs and int(inputs[0]["stage"])==s;totals["assisted_stage_changes"]+=1
        if record["interboss_timer_inputs"]:
            assert s==4 and [int(x["boss"]) for x in inputs]==record["boss_order_ROM"]
            with (ROOT/record["interboss_timer_inputs"]).open() as fp: gates=list(csv.DictReader(fp,delimiter="\t"))
            assert [int(g["selector"]) for g in gates]==[1,2,3,4]
            for i,(signal,gate) in enumerate(zip(inputs,gates)):
                assert int(signal["frame"])<int(gate["frame"])<int(route["exit"]["frame"])
                assert int(signal["called_pc"],16)==0xa0d1 and int(gate["pc"],16)==(0x6231 if i<3 else 0x626f)
                assert int(gate["new_timer"])==1
            assert sorted(boss["type"] for boss in record["bosses"])==sorted(record["boss_order_ROM"])
        assert fpath.stat().st_size==16402*n
        with fpath.open("rb") as f:
            for item in record["proofs"]:
                f.seek(item["raw_offset"]);buf=f.read(18)
                assert int.from_bytes(buf[:4],"little")==item["frame"] and buf[10:].hex()==item["VDP_registers_hex"]
            for boss in record["bosses"]:
                for pose in boss["observations"]:
                    f.seek(pose["raw_offset"]);header=f.read(18);v=f.read(16384);regs=header[10:]
                    assert header[9]==boss["type"] and regs.hex()==pose["registers"]
                    l,t,rr,bb=pose["bbox_px"];rgb=bytearray()
                    with Image.open(ROOT/pose["image"]) as im:
                        assert im.size==(rr-l,bb-t)
                        for y in range(t,bb):
                            for x in range(l,rr):
                                code=v[1024*(regs[2]&15)+(y//8)*32+x//8]
                                ofs=(y//64)*2048+code*8+y%8
                                bits=v[(regs[4]&4)*2048+(ofs&((regs[4]&3)*2048+2047))]
                                color=v[(regs[3]&128)*64+(ofs&((regs[3]&127)*64+63))]
                                index=(color>>4 if bits&(128>>(x%8)) else color&15) or (regs[7]&15)
                                pixel=PALETTE[index];rgb.extend(pixel)
                                assert im.getpixel((x-l,y-t))==pixel+(255 if any(pixel) else 0,)
                    assert hashlib.sha256(rgb).hexdigest()==pose["composed_pixels_sha256"]
                    totals["boss_pixels"]+=len(rgb)//3;totals["boss_poses"]+=1
                totals["boss_types"]+=1
        totals["name_layer_frames"]+=n;totals["scenes"]+=1
    return totals
