"""Inspeção dos rastros do mapa e desmontagem 6502 por janela física."""
import sys
from collections import Counter
import numpy as np
from py65.devices.mpu6502 import MPU
from py65.disassembler import Disassembler
from common import *
from stream import views

def game(prefix):
    return next(r for r in corpus() if r["platform"]=="NES" and (r["sha256"].startswith(prefix) or (prefix=="g2" and r["game"]=="gradius2")))
FORMAT=np.dtype([("f","<u2"),("op","u1"),("pc","<u2"),("pb","u1"),("a","<u2"),("ab","u1"),("v","u1")])
def bus(prefix,slot,period=None):
    d=ROOT/"cache/map-probes"/game(prefix)["id"]
    p=d/period/"bus.bin" if period else next(d.glob(str(slot)+"-*/bus.bin"))
    return np.fromfile(p,dtype=FORMAT)
def rom(prefix):
    g=game(prefix);return (ROOT/g["rom"]).read_bytes()[g["prg_start"]:g["prg_start"]+g["prg_size"]]
def machine(raw,b,entry):
    m=MPU()
    low=entry&0xe000
    m.memory[low:low+8192]=raw[b*8192:(b+1)*8192]
    return Disassembler(m),m
def dis(prefix,b,lo,hi):
    raw=rom(prefix);obj,m=machine(raw,b,lo);i=lo
    while i<hi:
        n,line=obj.instruction_at(i);print(f'{b:02x}:{i:04x}',bytes(m.memory[i:i+n]).hex(' '),line);i+=n
def report(prefix,slot):
    a=bus(prefix,slot);raw=rom(prefix);print(prefix,slot,len(a),len(np.unique(a["f"])))
    for op in (0,2):
        k=a[a["op"]==op]
        if op==2:k=k[k["a"]==0x2007]
        groups=Counter(zip(k["pb"].tolist(),k["pc"].tolist()))
        for (pb,pc),n in groups.most_common(55 if op==0 else 10):
            d=k[(k["pc"]==pc)&(k["pb"]==pb)];ab,ad=d["ab"],d["a"]
            count=len(set(zip(ab.tolist(),ad.tolist())))
            if op==0 and count<8:continue
            m,cpu=machine(raw,pb,pc);instr=m.instruction_at(pc)[1]
            print(f'{pb:02x}:{pc:04x} {instr:15s} n={n:5} distinct={count:4} frames={len(np.unique(d["f"])):3} banks={np.unique(ab).tolist()} addrs={min(ad):04x}-{max(ad):04x} samples='+" ".join(f"{v:04x}" for v in ad[:6]))
if __name__=="__main__":
    if sys.argv[1]=="dis":dis(sys.argv[2],*[int(k,16) for k in sys.argv[3:]])
    else:report(sys.argv[1],int(sys.argv[2]))
