"""Controle independente dos percursos, dos segmentos e da seleção da célula de dano."""
import gzip
import json
import struct

import numpy as np
from PIL import Image
from graphics import palette_nes
from py65.devices.mpu6502 import MPU
from common import ROOT,base,read
from verify_terrain import call
from audit_character_scenes import PALETTE

def grid(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def stop(cpu,addresses):
    for _ in range(5000):
        if cpu.pc in addresses:return cpu.pc
        cpu.step()
    raise AssertionError(hex(cpu.pc))

def msx_verify(r):
    d=base(r)/"Entities/Enemies"/r["id"]/"tentaculos";row=read(d/"entidade.json")[0];timeline=grid(ROOT/row["data"])
    raw=(ROOT/timeline["source"]).read_bytes();frames={}
    for frame,scroll,nt,off,codes in timeline["timeline"]:
        assert struct.unpack_from("<IHH",raw,off)==(frame,scroll,nt)
        assert all(raw[off+8+y*32+x]==tile for x,y,tile in codes);frames[frame]=codes
    pixels=0
    for pose in row["poses"]:
        v=(ROOT/pose["VRAM"]).read_bytes();regs=(ROOT/pose["regs"]).read_bytes();cells={(x,y):n for x,y,n in frames[pose["frame"]]}
        with Image.open(ROOT/pose["image"]) as im:
            ncolor=0
            for y in range(192):
                for x in range(256):
                    idx=cells.get((x//8,y//8));actual=(0,0,0,0)
                    if idx is not None:
                        at=(y//64*2048)+(idx*8)+y%8
                        bits=v[(regs[4]&4)*2048+(at&((regs[4]&3)*2048+2047))]
                        col=v[(regs[3]&128)*64+(at&((regs[3]&127)*64+63))]
                        pal=(col>>4 if bits&(128>>(x%8)) else col&15) or (regs[7]&15)
                        if any(PALETTE[pal]):actual=PALETTE[pal]+(255,);ncolor+=1
                    assert im.getpixel((x,y))==actual
            assert ncolor==pose["colored_pixels"];pixels+=ncolor
    return {"VDP_windows":len(frames),"poses":len(row["poses"]),"colored_pixels":pixels}

def camera_verify(r,raw):
    folder=base(r)/"Stages/Maps"/r["id"]/"camera";stages=read(folder/"index.json")
    direct=hardware=pixels=cells=pages=0;master=palette_nes()
    for stage in stages:
        world=read(ROOT/stage["data"]);native=grid(ROOT/world["source_map"])
        ids=np.asarray(native["tiles"],np.uint8);colors=np.asarray(native["attributes"],np.uint8)
        with Image.open(ROOT/world["image"]) as image:
            for i,pg in enumerate(world["pages"]):
                v=(ROOT/pg["PPU"]).read_bytes();video=np.frombuffer(v,np.uint8)
                p=pg["CHR_file_offset"];bank=raw[p:p+4096];assert v[:4096]==bank or v[4096:8192]==bank
                assert (ROOT/pg["RAM"]).read_bytes()[0x19]==stage["stage"]-1
                if stage["stage"]==7 and i==len(world["pages"])-1:
                    ram=(ROOT/pg["RAM"]).read_bytes()
                    assert ram[0x1b]==130 and int.from_bytes(ram[0x3e:0x40],"little")==i*256==pg["camera_pixels"]
                    assert pg["sample_page"]==i and pg["native_4x4_blocks_at_same_PPU_position"]
                am=colors[:,i*32:(i+1)*32].astype(int)*4;block=ids[:,i*32:(i+1)*32].astype(int)*16
                im=np.asarray(image.crop((i*256,0,(i+1)*256,224)));rom=np.frombuffer(bank,np.uint8)
                for fy in range(8):
                    low,hi=rom[block+fy],rom[block+fy+8]
                    for fx in range(8):
                        shift=7-fx;value=(low>>shift&1)+2*(hi>>shift&1)
                        out=video[0x3f00+np.where(value>0,am+value,0)]&63
                        assert np.array_equal(master[out],im[fy::8,fx::8])
                base_nt=0x2000+1024*(i%2)
                for x,y in pg["native_4x4_blocks_at_same_PPU_position"]:
                    att=v[base_nt+960+8*(y//4)+x//4]
                    for dy in range(4):
                        for dx in range(4):
                            assert (att>>(4*(dy//2)+2*(dx//2))&3)==colors[y+dy,32*i+x+dx]
                            assert v[base_nt+32*(y+dy)+x+dx]==ids[y+dy,32*i+x+dx]
                    hardware+=1
                direct+=int(i==pg["sample_page"]);pages+=1;pixels+=224*256
        assert world["native_cells"]==ids.size;cells+=ids.size
    return {"maps":len(stages),"pages":pages,"direct_page_palettes":direct,"same_address_PPU_blocks":hardware,"native_6502_cells":cells,"pixels_reconstructed_again":pixels}

def nes_verify(r,raw):
    b=base(r);rid=r["id"];out=read(b/"Entities/Enemies"/rid/"tentaculos/entidade.json")[0]
    mem=bytearray(32768)+bytearray(raw[r['prg_start']:r['prg_start']+r['prg_size']]);cpu=MPU(memory=mem)
    routes=read(b/"Stages/Events"/rid/"percursos.json")
    for i,stage in enumerate(routes):
        run=read(ROOT/stage['run']);cam=(ROOT/run['camera']).read_bytes();begin,end=stage['frame_interval']
        assert len(cam)//8==int(run['terminal']['frame']) and cam[8*(end-1)]==int(run['transition']['stage'])
        assert int(run['transition']['stage'])==((i+1)%7) and cam[8*(begin-1):8*(end-1):8]==bytes([i])*(end-begin)
    collision=grid(b/"Stages/Collision"/rid/"stage-05.json.gz")
    assert not any(any(row) for row in collision["two_bit_cells"])
    mem[0x19]=4;where=collision["background_gate_cpu"];cpu.pc=where;cpu.step();cpu.step();cpu.step()
    assert cpu.pc==where+6+mem[where+5]
    mem[0x600:0x6c0]=bytes(range(192));call(cpu,collision["player_gate_cpu"])
    assert mem[0x600:0x6c0]==bytes(range(192))
    actor=(ROOT/out["source"]).read_bytes();table=grid(ROOT/out["data"]);checked=positions=observed=0
    for frame,offset,profile,segments in table["samples"]:
        assert struct.unpack_from('<I',actor,offset)[0]==frame
        mem[0x600:0x6c0]=actor[offset+4:offset+196]
        originals=actor[offset+452:offset+708]
        for s in (0,48,96,144):
            if not mem[0x600+s]:continue
            mem[0x9c]=4;mem[0xa8]=s;mem[0x9f]=64;mem[0x200:0x300]=bytes([254])*256
            call(cpu,out["drawing_cpu"]);checked+=1
            emitted=sorted(tuple(mem[0x200+k:0x204+k]) for k in range(0,256,4) if mem[0x200+k:0x204+k]!=bytes([254])*4)
            assert emitted==sorted(tuple(row[2:6]) for row in segments if row[0]==s)
        for group,seg,y,t,a,x,shadow,slot in segments:
            if slot>=0:assert originals[4*slot:4*slot+4]==bytes([y,t,a,x]);observed+=1
            positions+=1
    assert observed==out["OAM_matches"] and positions==out["positions"]
    gate=out["vulnerability_check_cpu"]
    for i in range(6):
        cpu.pc=gate;mem[0xab]=i
        assert stop(cpu,{gate+6,gate+9})==gate+(9 if i==2 else 6)
    for rank,n in enumerate(out["resistance_by_rank"]):
        for current in (n-2,n-1):
            mem[0xa9]=0;mem[0x17]=rank;mem[0x605]=current;cpu.pc=gate+9
            outcome=stop(cpu,{gate+6,gate+24})
            assert mem[0x605]==current+1 and (outcome==gate+24)==(current+1>=n)
    return {"routes":len(routes),"transitions":sum(bool(s["transition"]) for s in routes),"native_draw_calls":checked,"segment_positions":positions,"hardware_positions":observed,"damage_gates":6,"resistance_boundaries":18}
