"""Tabela dupla de despacho, inicialização e trajetórias dos 31 tipos do Gradius de MSX."""
from collections import Counter,defaultdict
import struct
from PIL import Image
from classic_world import blocks,cartridge,cpu_image
from common import ROOT,base,dump,rel,sha
from graphics import TMS
from msx import write_grid

def original(r,t,raw):
    result=[]
    for mark in (0,1):
        cpu=cpu_image(raw);cpu.a=t;cpu.c=mark;cpu.de=0x8861
        cpu.corre_hasta(0x6a72,0x6b43,2400);ix=cpu.ix;slot=bytes(cpu.mem[ix:ix+32])
        assert slot[0]==t and slot[4]==0x61 and slot[6]==0x88
        origin=0x6ba3+4*t
        expected=bytes(cpu.mem[origin:origin+4]);assert slot[11:13]==expected[:2] and slot[15]==expected[3]
        if mark==0:assert slot[13]==expected[2]
        result.append(dict(mark=mark,slot_cpu=ix,bytes=slot.hex(),instructions=cpu.pasos))
    return {"id":f"{r['id']}:actor:{t:02x}","type_byte":t,"name":f"Tipo {t:02X}","initialization":result,
            "template_offset":origin-0x4000,"template":expected.hex(),"init_dispatch_cpu":0x6b46+2*(t-1),
            "init_entry_cpu":cpu._leer16(0x6b46+2*(t-1)),"update_dispatch_cpu":0x5dfd+2*(t-1),"update_entry_cpu":cpu._leer16(0x5dfd+2*(t-1)),
            "source":"p00:5DFA, p01:6A72/6B43, inicialização até a chamada do despachante específico"}

def sprite(v,regs,tile,color):
    # TMS9918. Em modo 16x16, a coluna esquerda precede a direita nos 32 bytes.
    size=16 if regs[1]&2 else 8;address=((regs[6]&7)<<11)+8*(tile&(~3 if size==16 else 255))
    im=Image.new("RGBA",(size,size));rgb=tuple(int(c) for c in TMS[color&15])
    for x in range(size):
        for y in range(size):
            if color&15 and v[address+y+16*(x//8)]&(0x80>>(x%8)):im.putpixel((x,y),rgb+(255,))
    if regs[1]&1:im=im.resize((2*size,2*size),Image.Resampling.NEAREST)
    return im,address

def main():
    r=cartridge();rid=r["id"];b=base(r);raw=(ROOT/r["rom"]).read_bytes();out=b/"Entities/Enemies"/rid
    rows={n:original(r,n,raw) for n in range(1,32)}
    stats=defaultdict(Counter);seen=defaultdict(set);poses=defaultdict(dict);langs=defaultdict(list);trans=defaultdict(Counter)
    for d in sorted((b/"Validation"/rid).glob("classic-*-guard")):
        st=int(d.name[8:10]);previous={};snaps={int(p.stem):p for p in d.glob("*.vram")}
        for data in blocks(d/"actors.bin",2310):
            f,x=struct.unpack_from("<IH",data)
            registers=snaps[f].with_suffix(".vdp").read_bytes() if f in snaps else None
            if registers:
                v=snaps[f].read_bytes();sat=(registers[5]&127)<<7;active=set()
                for i in range(32):
                    entry=v[sat+4*i:sat+4*i+4]
                    if entry[0]==208:break
                    active.add(entry)
            for k in range(12):
                obj=data[6+32*k:38+32*k];t=obj[0]
                if t not in rows:previous.pop(k,None);continue
                state=obj[1];stats[t][(st,state)]+=1;seen[t].add((obj[11],obj[12],obj[13]))
                tx=previous.get(k)
                if tx and tx[0]==t and tx[1]!=state:trans[t][(tx[1],state)]+=1
                previous[k]=(t,state)
                langs[t].append([st,f,x,k,state,obj[6],obj[4],int.from_bytes(obj[7:9],"little",signed=True),int.from_bytes(obj[9:11],"little",signed=True),obj[11],obj[12],obj[13],obj[27]])
                match=bytes((obj[4],obj[6],obj[12],obj[13]))
                if registers and not obj[11] and t!=0x19 and match in active:
                    im,addr=sprite(v,registers,obj[12],obj[13])
                    if im.getbbox():
                        tag=sha(im.tobytes()+bytes(im.size))[:16]
                        if tag not in poses[t]:
                            px=out/"poses"/f"t{t:02x}-{tag}.png";px.parent.mkdir(exist_ok=True);im.save(px)
                            poses[t][tag]=dict(image=rel(px),source_VRAM=rel(snaps[f]),registers=rel(snaps[f].with_suffix(".vdp")),frame=f,stage=st,SAT_offset=sat,slot=k,pattern_offset=addr,descriptor=match.hex())
    for t,row in rows.items():
        p=out/f"trajetoria-{t:02x}.json.gz";write_grid(p,{"fields":["stage","frame","scroll","slot","state","x","y","vy_8_8","vx_8_8","char_mode","pattern","color","flags"],"observations":langs[t]})
        row.update(observations=len(langs[t]),poses=list(poses[t].values()),image=next((v["image"] for v in poses[t].values()),None),
                   states=[{"stage":s,"state":a,"samples":v} for (s,a),v in sorted(stats[t].items())],transitions=[dict(prior=x,next=y,samples=z) for (x,y),z in sorted(trans[t].items())],
                   drawing_parameters=[list(x) for x in sorted(seen[t])],trajectories=rel(p),rom_id=rid,rom_sha256=r["sha256"])
    dump(out/"actor-types.json",list(rows.values()));print(len(rows),sum(v["observations"] for v in rows.values()),sum(len(v) for v in poses.values()),flush=True)
if __name__=="__main__":main()
