"""Camadas de fundo das sequências de encerramento de Salamander e Life Force no NES."""
import sys
import numpy as np
from asset_rom import *
from asset_nes_banked import u16,unpack_ppu
from graphics import tiles_nes,palette_nes

def run(r):
    b=AssetBook(r,"encerramento");start=r["prg_start"];prg=b.raw[start:start+r["prg_size"]];fix=len(prg)-65536
    load=prg.index(bytes.fromhex("8a4aa8b9"));lo=load-fix
    seq=bytes((0xa2,20,0x20,lo&255,lo>>8,0xa2,22,0x20,lo&255,lo>>8))
    init=prg.index(seq,fix+0xc000)
    bank_index=fix+u16(prg,load+4);pointers=fix+u16(prg,load+10)
    title=next(x for x in read(b.root/"index-titulo.json")["assets"] if x["role"]=="screen.title")
    ptr=(next(x["pointer_file"] for x in title["source"]["streams"] if x["type"]=="nametable")-start)
    jp=r["region"]=="Japan"
    goto=init+len(seq)+ (5 if jp else 4)
    assert prg[goto]==0x4c
    enter=fix+u16(prg,goto+1)
    assert prg[enter+5]==0x4c
    bank=1
    mapped=lambda p:fix+p if p>=0xc000 else bank*16384+(p&16383)
    entry=mapped(u16(prg,enter+6))
    assert prg[entry+3:entry+6]==bytes([0xa2,4,0x20]) and prg[entry+11:entry+14]==bytes([0xa9,6,0x20])
    getpal=fix+u16(prg,entry+14);idx=prg.index(bytes.fromhex("a5080aa8b9"),getpal,getpal+48)
    palptr=fix+u16(prg,idx+5);paloff=fix+u16(prg,palptr+2*prg[entry+12])
    palette=np.full(32,15,np.uint8);palette[np.arange(32)%4!=0]=np.frombuffer(prg[paloff:paloff+24],np.uint8)
    assert max(palette)<64
    current=bytearray(8192);src=[]
    def loadpack(i):
        bk=prg[bank_index+i]&7;at=bk*16384+(u16(prg,pointers+2*i)&16383)
        chunks,n=unpack_ppu(prg,at,(bk+1)*16384)
        for d,buf in chunks:
            if d<8192:
                buf=buf[:8192-d];current[d:d+len(buf)]=buf
        src.append({"pack":i,"bank_selector_file":start+bank_index+i,"pointer_file":start+pointers+2*i,
                    "file_offset":start+at,"length":n})
    def scene(idx,key,label,pal,extra):
        cpu=u16(prg,ptr+2*idx);at=mapped(cpu);chunks,n=unpack_ppu(prg,at,(at//16384+1)*16384)
        names=bytearray(1024)
        for d,data in chunks:
            assert d==0x2000 and len(data)==1024
            names[:]=data
        nt=np.frombuffer(names,np.uint8)[:960].reshape(30,32);attr=np.frombuffer(names,np.uint8)[960:]
        yy,xx=np.indices(nt.shape)
        sub=(attr[(yy//4)*8+xx//4]>>(((yy&2)<<1)+(xx&2)))&3
        pixels=tiles_nes(bytes(current[4096:]))[nt]
        colour=np.where(pixels,pal[4*sub[:,:,None,None]+pixels],pal[0])
        pic=Image.fromarray(palette_nes()[colour].transpose(0,2,1,3,4).reshape(240,256,3))
        origin={"nametable_pointer_file":start+ptr+2*idx,"file_offset":start+at,"length":n,"chr":list(src),**extra}
        b.add("cenas",key,label,pic,origin,role="scene.ending.background",detail={"layer":"fundo e atributos PPU; sprites móveis têm composição própria"})
        b.add("quadros",key,label+" · grade",{"tiles":nt.tolist(),"attributes":attr.tolist(),"palette":pal.tolist()},origin,role="scene.ending.tiles")
    initial=next(x for x in read(b.root/"index-bancos.json")["assets"] if x["category"]=="mapas" and x["group"]=="6")
    for i in initial["source"]["chr"]["load_order"]:loadpack(i)
    for i in (prg[init+1]//2,prg[init+6]//2):loadpack(i)
    scene(prg[entry+4]//2,"final-cenario",r["name"]+" · cenário do encerramento",palette,
          {"initial_chr_stage":initial["id"],"load_code_file":start+init,"ending_init_file":start+entry,
           "palette_file":start+paloff,"palette_pointer_file":start+palptr+12})
    if not jp:
        method=u16(prg,entry+6)
        call=bytes((0xa2,8,0x20,method&255,method>>8))
        use=prg.index(call,bank*16384,(bank+1)*16384)
        assert prg[use-22:use-20]==bytes((0xa2,0))
        current[:]=bytes(8192);src.clear();loadpack(0)
        scene(4,"final-cartela",r["name"]+" · cartela final",np.asarray(title["source"]["palette"]),
              {"nametable_instruction_file":start+use,"title_palette_asset":title["id"]})
    b.finish()

if __name__=="__main__":
    for row in corpus():
        if row["platform"]=="NES" and row["game"]=="salamander" and (len(sys.argv)==1 or sys.argv[1] in row["id"]):run(row)

