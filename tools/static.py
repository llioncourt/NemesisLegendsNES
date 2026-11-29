"""Listagens por banco, cobertura dinâmica, textos literais e diferenças regionais."""
from collections import Counter,defaultdict
import csv
import gzip
import io
import re
import struct
import numpy as np
from py65.devices.mpu6502 import MPU
from py65.disassembler import Disassembler
from common import *
from music import tonal,notes_to_midi

def strings(r,raw):
    hits=[]
    for m in re.finditer(rb"[\x20-\x7e]{4,}",raw):
        s=m[0].decode("ascii")
        if not re.search(r"[A-Za-z]{3}",s):continue
        ident=f"{r['id']}:ascii:{m.start():06x}"
        lexical=bool(re.search(r"\b(?:KONAMI|PLAYER|START|GAME|SCORE|STAGE|GRADIUS|NEMESIS|SALAMANDER|FORCE|SELECT|OVER|CONTINUE|OPTION|LASER|PUSH|PRESS|MISSILE|SPEED|POWER|WEAPON|GOFER|VIPER|SHIELD|PILOT)\b",s,re.I))
        hits.append({"id":ident,"rom_id":r["id"],"offset":m.start(),"byte_length":len(m[0]),"text":s,"encoding":"ASCII","status":"lexical-candidate" if lexical else "unclassified-printable-bytes","visible_context":None})
    dump(base(r)/"Text/Original"/r["id"]/"ascii.json",hits)
    return len(hits)

def analyze(r):
    b=base(r);rid=r["id"];raw=(ROOT/r["rom"]).read_bytes();ntext=strings(r,raw)
    if r["platform"]!="NES":return
    folder=b/"ReverseEngineering"/rid;folder.mkdir(parents=True,exist_ok=True)
    prg=raw[r["prg_start"]:r["prg_start"]+r["prg_size"]];nb=len(prg)//8192
    obs=[p.parent for p in (b/"Validation"/rid).glob("*/complete.json") if (p.parent/"prg.cdl").is_file() and (p.parent.name=="partida" or p.parent.name.startswith("stage-"))]
    flags=np.zeros(len(prg),dtype=np.uint8);mapped=defaultdict(Counter)
    for d in obs:
        aa=np.frombuffer((d/"prg.cdl").read_bytes(),np.uint8)
        if aa.size!=len(prg):raise ValueError(d)
        flags|=aa
        for row in csv.DictReader((d/"banks.csv").open(encoding="ascii")):
            for j,c in enumerate(("cpu8000","cpuA000","cpuC000","cpuE000")):
                offset=int(row[c])
                if offset>=0:mapped[offset//8192][0x8000+8192*j]+=1
    new_runs=sorted((b/"Validation"/rid).glob("world-*/runtime.cdl"))
    for p in new_runs:
        assert (p.parent/"capture.json").is_file()
        aa=np.frombuffer(p.read_bytes(),np.uint8);assert len(aa)==len(prg)
        flags|=aa
    write(folder/"prg.cdl",flags.tobytes())
    ops=MPU();dis=Disassembler(ops);ports=defaultdict(list);ninst=0;banks=[]
    for i in range(nb):
        chunk=prg[8192*i:8192*(i+1)];valid=flags[8192*i:8192*(i+1)]
        windows=mapped[i]
        addr=windows.most_common(1)[0][0] if windows else 0x8000
        ops.memory[addr:addr+8192]=chunk
        listing=[f"; {rid} / PRG {i:02d}; CPU windows seen: {dict(windows)}",
                 "; file offset / CPU / bytes / 6502. Dashes = raw bytes, no executed instruction boundary established."]
        j=0
        while j<len(chunk):
            cpu=addr+j;physical=r["prg_start"]+8192*i+j
            size,text=dis.instruction_at(cpu)
            if (valid[j]&1) and size and j+size<=8192 and all(v&1 for v in valid[j:j+size]) and not any(v&12 for v in valid[j+1:j+size]) and "???" not in text:
                cells=chunk[j:j+size]
                listing.append(f"{physical:06X}  {cpu:04X}  {cells.hex(' '):8s}  {text}")
                ninst+=1
                if size==3:
                    operand=int.from_bytes(cells[1:],"little")
                    if 0x2000<=operand<0x2008 or 0x4000<=operand<=0x4017:
                        ports[f"{operand:04x}"].append({"file_offset":physical,"cpu":cpu,"asm":text,"bank":i})
                j+=size
            else:
                z=j+1
                while z<len(chunk) and z-j<16 and not (valid[z]&1):z+=1
                listing.append(f"{physical:06X}  {cpu:04X}  --        .byte "+chunk[j:z].hex(" "));j=z
        write(folder/f"prg-{i:02d}.asm","\n".join(listing)+"\n");write(folder/f"prg-{i:02d}.bin",chunk)
        banks.append({"bank":i,"offset":r["prg_start"]+8192*i,"sha256":sha(chunk),"cpu_windows":dict(windows),"listing":rel(folder/f"prg-{i:02d}.asm"),"executed_bytes":int(np.count_nonzero(valid&1)),"data_read_bytes":int(np.count_nonzero(valid&2))})
    dump(folder/"banks.json",banks);dump(folder/"hardware-io.json",ports)
    totals={"rom_id":rid,"scenarios":sorted([p.name for p in obs]+[p.parent.name for p in new_runs]),"prg_bytes":len(prg),"flagged_code_bytes":int(np.count_nonzero(flags&1)),"flagged_data_bytes":int(np.count_nonzero(flags&2)),"union_code_or_data":int(np.count_nonzero(flags&3)),"instruction_rows":ninst,"lexical_and_other_ascii_candidates":ntext,"remaining_prg_without_either_flag":int(np.count_nonzero((flags&3)==0))}
    dump(b/"Validation"/rid/"code-coverage.json",totals)
    d=b/"Validation"/rid/"partida";events=[[] for _ in range(int((d/"frames.txt").read_text())+1)]
    for frame,address,val in struct.iter_unpack("<IHB",(d/"apu.bin").read_bytes()):events[frame].append((address,val))
    hz=50.007 if r["region"]=="Europe" else 60.099;notes,_=tonal(events,hz,"NES")
    write(b/"Audio/MIDI"/rid/"partida.mid",notes_to_midi(notes,hz))
    dump(b/"Audio/Original"/rid/"partida.json",{"rom_id":rid,"registers":rel(d/"apu.bin"),"format":"<IHB: frame,u16 CPU register,u8 value","notes_by_channel":notes,"fps":hz,"origin":"Mesen executando a ROM","note":"transcrição tonal aproximada dos pulsos/triângulo, preservados todos os eventos incluindo ruído e DPCM na trilha original"})
    print(rid,totals["union_code_or_data"],"/",len(prg),flush=True)

def diffs():
    from itertools import combinations
    for platform in ("NES","MSX"):
        results=[]
        for a,b in combinations([r for r in corpus() if r["platform"]==platform],2):
            if a["game"]!=b["game"]:continue
            x=(ROOT/a["rom"]).read_bytes();y=(ROOT/b["rom"]).read_bytes();m=min(len(x),len(y));runs=[];i=0
            while i<m:
                if x[i]==y[i]:i+=1;continue
                j=i+1
                while j<m and x[j]!=y[j]:j+=1
                runs.append([i,j]);i=j
            results.append({"left":a["id"],"right":b["id"],"different_same_offset":sum(z-i for i,z in runs),"different_length":abs(len(x)-len(y)),"same_offset_ranges_half_open":runs})
        dump(ROOT/("Base"+platform)/"Metadata/revision-differences.json",results)
if __name__=="__main__":
    for r in corpus():analyze(r)
    diffs()
