"""Mapas CNROM. Cada revisão tem os próprios endereços de tabela e capturas."""
import numpy as np
from PIL import Image
from common import *
from graphics import palette_nes,read_state,tiles_nes
from msx import write_grid

def once(blob,needle):
    a=blob.find(needle)
    if a<0 or blob.find(needle,a+1)>=0: raise ValueError("Assinatura ausente ou ambígua: "+needle.hex())
    return 0x8000+a

def unpack(prg,src,fill):
    out=[];p=src-0x8000
    for y in range(4):
        row=[]
        while len(row)<4:
            v=prg[p];p+=1
            if not v or v>=16:row.append(v)
            elif v in (7,8):row.extend([0xed if v==7 else 0]*2)
            elif v in (9,10):row.extend([0x40|((v+i)&1) for i in range(4-len(row))])
            else:row.extend([fill[v]]*(4-len(row)))
        if len(row)!=4: raise ValueError("RLE irregular: "+hex(src))
        out.extend(row)
    return out

def extract(r):
    rid=r["id"];b=base(r);raw=(ROOT/r["rom"]).read_bytes();prg=raw[16:32784]
    master=palette_nes()
    at=lambda a:prg[a-0x8000]
    def word(a):
        assert 0x8000<=a<0xffff
        return at(a)|(at(a+1)<<8)
    lens=once(prg,bytes.fromhex("0e0e0e0e0d0c0d"));boss=once(prg,bytes.fromhex("0c0c0c0c0b0b0c"))
    th=once(prg,bytes.fromhex("4041404040424040"))
    ft=once(prg,bytes.fromhex("00003adc40ddbb00000000edeee3ebe5"));fill=prg[ft-0x8000:ft-0x8000+16]
    tab=[th+8+16*i for i in range(4)]
    reader=once(prg,bytes.fromhex("a5190a8598aa"))-0x8000
    for opcode,t in zip((0xbd,0x7d,0xbd,0xbd),tab):assert bytes((opcode,t&255,t>>8)) in prg[reader:reader+96]
    folder=b/"Stages/Maps"/rid;folder.mkdir(parents=True,exist_ok=True)
    cm=b/"Stages/Collision"/rid;cm.mkdir(parents=True,exist_ok=True)
    stage_rows=[]
    for s in range(7):
        size=at(lens+s);order=word(tab[0]+s*2)
        ids=np.zeros((28,size*32),np.uint8);attrs=np.zeros_like(ids);collision=np.zeros_like(ids)
        data={}
        for page in range(size):
            screen=at(order+page);eff=s
            if s and not screen:eff,screen=0,0
            elif s:screen-=1
            layout=word(tab[1]+2*eff)+56*screen
            blocks=word(tab[2]+2*eff);colors=word(tab[3]+2*eff)
            for j in range(56):
                t=at(layout+j);a=word(blocks+2*t)
                tiles=np.asarray(unpack(prg,a,fill),dtype=np.uint8).reshape(4,4)
                ax=page*32+(j%8)*4;ay=(j//8)*4
                region=np.s_[ay:ay+4,ax:ax+4]
                ids[region]=tiles;attr=at(colors+t)
                ry,rx=np.indices((4,4));attrs[region]=(attr>>(4*(ry//2)+2*(rx//2)))&3
                sub=np.where(tiles>=at(th+eff),0x80,tiles)
                collision[region]=((sub>>7)&1)|((sub>>5)&2)
                data[f"{eff}:{t}"]={"rom_offset":16+a-0x8000,"attribute_offset":16+colors+t-0x8000,"tiles":tiles.flatten().tolist()}
        cap=b/"Validation"/rid/f"stage-{s:02d}"
        if not (cap/"complete.json").exists(): raise ValueError(f"Cenário pendente {cap}")
        snapshots=[]
        for p in sorted(cap.glob("*.ppu")):
            ram=p.with_suffix(".ram").read_bytes()
            if ram[0x19]!=s or int(p.stem[1:])<600:continue
            v=p.read_bytes()
            diversity=len(set(v[0x3f00:0x3f10]))+len(set(v[0x2000:0x23c0]))*.05
            snapshots.append((diversity,p))
        if not snapshots:raise ValueError(f"Sem captura para {s}")
        _,p=max(snapshots);v=p.read_bytes();st=read_state(p.with_suffix(".state"))
        bg=int(st["ppu.control.backgroundPatternAddr"]);tiles=tiles_nes(v[bg:bg+4096]);pix=tiles[ids]
        col=np.frombuffer(v,np.uint8)
        c=np.where(pix==0,col[0x3f00]&63,col[0x3f00+attrs.astype(np.intp)[:,:,None,None]*4+pix]&63)
        rgb=master[c].transpose(0,2,1,3,4).reshape(224,size*256,3)
        png=folder/f"stage-{s+1:02d}.png";Image.fromarray(rgb).save(png)
        grid=folder/f"stage-{s+1:02d}.json.gz"
        write_grid(grid,{"stage":s+1,"page_order":[at(order+i) for i in range(size)],"tiles":ids.tolist(),"attributes":attrs.tolist(),"block_sources":data,
                   "end_page":size,"boss_page":at(boss+s),"palette_ppu":rel(p),"table_cpu":tab,
                   "scroll_base_pixels_per_frame":0.5,"scroll_reader_cpu":once(prg,bytes.fromhex("a98018653d853da9002a"))})
        if s!=4:write_grid(cm/f"stage-{s+1:02d}.json.gz",{"source_cpu":th+s,"two_bit_cells":collision.tolist()})
        stage_rows.append({"id":f"{rid}:stage:{s+1:02d}","rom_id":rid,"category":"stage","slot":s+1,"image":rel(png),"data":rel(grid),"revision_sha256":r["sha256"],"method":"ROM RLE and stage tables; colors/CHR from stage scenario","source":f"PRG at {th:#06x}, {ft:#06x}, {lens:#06x}","dimensions_px":[size*256,224]})
    dump(folder/"index.json",stage_rows)
    entry=once(prg,bytes.fromhex("0ab00aa8"));tail=prg[entry-0x8000:entry-0x8000+32]
    loads=[word(entry+i+1) for i in range(len(tail)-2) if tail[i]==0xbe]
    assert len(loads)==2;low,high=loads
    first=min(word(high+i) for i in range(0,72,2) if high<word(high+i)<high+256)
    count=128+(first-high)//2
    records=[]
    for n in range(count):
        pointer=(high if n>=128 else low)+2*(n&127);addr=word(pointer)
        if addr<0x8000 or at(addr)==0:continue
        k=at(addr);assert addr+1+4*k<=0x10000
        parts=[list(prg[addr-0x8000+1+4*j:addr-0x8000+5+4*j]) for j in range(k)]
        records.append({"id":f"{rid}:metasprite:{n:02x}","rom_id":rid,"logical_index":n,"offset":16+addr-0x8000,"pointer_cpu":pointer,"consumer_cpu":entry,"format":["dy_signed","tile","attributes","dx_signed"],"parts":parts})
    dump(b/"Graphics/Sprites"/rid/"metasprites.json",records)
    dump(b/"Validation"/rid/"terrain-anchors.json",{"threshold":th,"pointer_tables":tab,"end_page":lens,"fill":ft,"metasprite_dispatch":entry,"low":low,"high":high})
    return len(stage_rows),len(records)
if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="NES" and r["game"]=="gradius":print(r["name"],extract(r),flush=True)
