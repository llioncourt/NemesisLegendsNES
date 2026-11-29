"""Decodificação estática VRC4/VRC3/UxROM de CHR, paletas, páginas e fichas de sprites."""
from functools import lru_cache
import numpy as np
from asset_rom import *
from asset_nes_classic import compose
from graphics import tiles_nes,palette_nes
from cartridge_terrain import Layout
from credit_cards import commands,inspect_grid

def u16(blob,p):
    return int.from_bytes(blob[p:p+2],"little")


def tilesheet(bank):
    cols=16
    return Image.fromarray((bank.reshape(-1,cols,8,8).transpose(0,2,1,3).reshape(-1,8*cols)*85).astype(np.uint8))


def unpack_ppu(raw,pos,limit):
    """Leitor nativo F0BE/ ECDC. 7F reabre o destino, FF termina o recurso."""
    start=pos
    dest=u16(raw,pos);pos+=2
    segments=[]
    out=bytearray()
    while pos<limit:
        c=raw[pos];pos+=1
        if c==0xff or c==0x7f:
            segments.append((dest,bytes(out)))
            if c==0xff:return segments,pos-start
            dest=u16(raw,pos);pos+=2;out.clear()
        elif c&128:
            n=c&127 or 256
            out.extend(raw[pos:pos+n]);pos+=n
        else:
            out.extend(bytes([raw[pos]])*(c or 256));pos+=1
        if len(out)>0x4000:raise ValueError((start,dest,pos))
    raise ValueError(("stream sem FF",start))


def run(row):
    b=AssetBook(row,"bancos")
    raw=b.raw;prg=raw[row["prg_start"]:row["prg_start"]+row["prg_size"]]
    fixed=row["prg_start"]+row["prg_size"]-0x10000
    g2=row["game"]=="gradius2"
    jp=not g2 and row["region"]=="Japan"
    master=palette_nes()
    stages=7 if g2 else 6
    if g2:
        cstart=row["chr_start"]
        for i in range(row["chr_size"]//1024):
            b.add("tiles",f"chr-{i:02x}",f"CHR 0x{i:02X} · 64 tiles",tilesheet(tiles_nes(raw[cstart+i*1024:cstart+(i+1)*1024])),
                  {"file_offset":cstart+1024*i,"length":1024},detail={"palette":"índices 2 bpp em cinza"})
    else:
        entry=prg.index(bytes.fromhex("8a4aa8b9"))
        banktable=fixed+u16(prg,entry+4);ptrtable=fixed+u16(prg,entry+10)
        packs=[]
        for i in range(ptrtable-banktable):
            bank=raw[banktable+i]&7
            addr=u16(raw,ptrtable+2*i);ofs=row["prg_start"]+bank*16384+(addr&16383)
            chunks,size=unpack_ppu(raw,ofs,row["prg_start"]+(bank+1)*16384)
            src={"file_offset":ofs,"length":size,"bank_offset":banktable+i,"pointer_offset":ptrtable+2*i,
                 "destinations":[[a,len(d)] for a,d in chunks]}
            packs.append((chunks,src))
            for z,(a,d) in enumerate(chunks):
                if a<8192:
                    d=d[:8192-a]
                    assert len(d)%16==0
                    padded=d+b"\0"*((-len(d))%256)
                    b.add("tiles",f"rle-{i:02d}-{z}",f"Gráficos {i} · destino PPU 0x{a:04X}",tilesheet(tiles_nes(padded)),src,
                          detail={"palette":"índices 2 bpp em cinza","tile_count":len(d)//16})
        stagecalls=prg.index(bytes.fromhex("a2024a9002e8e8"))
        overlaytable=None if jp else fixed+u16(prg,stagecalls+18)
        if not jp:
            assert prg[stagecalls+17]==0xbe
    anchor=(prg.index(bytes.fromhex("a017a21f8a2903"))+row["prg_start"])
    table=u16(raw,anchor-9)
    table_file=(row["prg_start"]+0xc000+(table&16383)) if g2 else fixed+table
    for s in range(stages):
        model=Layout(row,s)
        a=u16(raw,table_file+2*s)
        palfile=(row["prg_start"]+0xc000+(a&16383)) if g2 else fixed+a
        palette=np.full(32,15,dtype=np.uint8)
        palette[np.arange(32)%4!=0]=np.frombuffer(raw[palfile:palfile+24],np.uint8)
        assert np.max(palette)<64
        graphics=bytearray(8192)
        if g2:
            address=fixed+0xea1d+8*s
            ids=list(raw[address:address+8])
            for j,bank in enumerate(ids):
                graphics[1024*j:1024*(j+1)]=raw[cstart+1024*bank:cstart+1024*(bank+1)]
            chrsource={"bank_table_offset":address,"physical_banks_1k":ids,"chr_start":cstart}
        else:
            use=[1+(s&1),3]
            if overlaytable and raw[overlaytable+s]:
                use.append(raw[overlaytable+s]//2)
            use.append(4+s)
            for idx in use:
                for dest,data in packs[idx][0]:
                    if dest<8192:
                        data=data[:8192-dest]
                        graphics[dest:dest+len(data)]=data
            chrsource={"load_order":use,"streams":[packs[k][1] for k in use]}
        memtiles=tiles_nes(bytes(graphics))
        src={"palette_pointer_offset":table_file+2*s,"palette_file":palfile,"length":24,"chr":chrsource,
             "layout_bank_8k":model.bank,"order_file":model.offset(model.order),"order":model.seq,
             "page_table":model.offset(model.layout),"block_table":model.offset(model.meta),"attributes":model.offset(model.attr)}
        b.add("paletas",f"fase-{s+1}",f"Paleta inicial da fase {s+1}",palette.tolist(),
              {"file_offset":palfile,"length":24,"pointer":table_file+2*s})
        b.add("tiles",f"fase-{s+1}",f"Dois bancos de padrões · fase {s+1}",tilesheet(memtiles),chrsource,
              detail={"palette":"índices 2 bpp em cinza"})
        pages={i:model.render_page(i) for i in model.page_meta}
        order=list(model.seq)
        if g2:
            script=model.fixed_word(0xf338+s*2)
            bank=model.fixed[0xfd62-0xc000]&15
            events=prg[bank*8192:(bank+2)*8192]
            boundary=u16(events,script+2-0x8000)
            count=(boundary-script)//2
            assert 2<=count<=len(order)
            order=order[:count]
        ordered=order[::-1] if model.vertical else order
        def join(j):
            a=[pages[p][j] for p in ordered]
            return np.vstack(a) if model.vertical else np.hstack(a)
        grid,att,mask=join(0),join(1),join(2)
        b.add("mapas",f"fase-{s+1}",f"Mapa de tiles · fase {s+1}",
              {"axis":"Y-" if model.vertical else "X+","order":order,"pages":{str(i):{"tiles":t.tolist(),"attrs":v.tolist(),"mask":m.tolist()} for i,(t,v,m) in pages.items()}},src,group=str(s+1))
        # PPUCTRL B0: BG em $1000, sprites 8x16, banco de sprite ditado pelo bit 0 de cada tile.
        pix=memtiles[256+grid.astype(int)]
        idx=np.where(pix==0,palette[0],palette[att.astype(int)[:,:,None,None]*4+pix])&63
        h,w=grid.shape
        rgb=master[idx].transpose(0,2,1,3,4).reshape(h*8,w*8,3)
        image=Image.fromarray(rgb)
        if not mask.all():
            image.putalpha(Image.fromarray(np.repeat(np.repeat(mask!=0,8,0),8,1).astype(np.uint8)*255))
        b.add("cenarios",f"fase-{s+1}",f"Cenário · fase {s+1} · gráficos iniciais",image,src,role="stage.map",group=str(s+1),
              detail={"graphics_state":"estado inicial de bancos e paletas","pages_reconstructed":len(order),"dimensions_px":list(image.size)})
        # O montador de sprites lê as fichas com o par de bancos 6/7 de 8 KiB (banco de 16 KiB 3).
        base3=row["prg_start"]+3*16384
        bankoff=lambda addr:base3+(addr&16383)
        if g2: common,local,complex_=0x9f55,u16(raw,fixed+0xf2e4+2*s),u16(raw,fixed+0xf2f2+2*s)
        elif jp: common,local,complex_=(u16(raw,fixed+0xc011+4*s),u16(raw,fixed+0xc013+4*s),u16(raw,fixed+0xc029+2*s))
        else: common,local,complex_=(u16(raw,fixed+0xc26f),u16(raw,fixed+0xc263+2*s),u16(raw,fixed+0xc271+2*s))
        ncomplex=(local-complex_)//2
        assert 0<ncomplex<=128 and (local-complex_)%2==0
        heads=[u16(raw,bankoff(complex_)+2*k) for k in range(ncomplex)]
        def storepose(k,parts,offset,length,table):
            if not parts:return
            b.add("metasprites",f"fase-{s+1}-ficha-{k:02x}",f"Metasprite 0x{k:02X} · fase {s+1}",
                  compose(parts,memtiles,palette[16:],master),
                  {"file_offset":offset,"length":length,"pointer_table_entry":table,
                   "stage_palette":palfile,"graphics":"tiles/fase-"+str(s+1)+".png"},
                  group=f"fase-{s+1}",detail={"stage":s+1,"record":k,"parts_y_tile_attr_x":parts,"object_attribute_or":0,"graphics_state":"inicial"})
        for k,head in enumerate(heads):
            if not 0x8000<=head<0xc000:raise ValueError((row["id"],head))
            of=bankoff(head);val=raw[of]
            if val==0:continue
            if (jp and val==0xfd) or (not jp and val>=128):
                parts=[(-8,raw[of+1],raw[of+2],-4)];size=3
            else:
                prefix=2 if jp and val>0xfd else 1
                n=raw[of+1] if prefix==2 else val
                if g2:
                    if n%4:raise ValueError(("número de bytes",n))
                    n//=4
                if n>64:raise ValueError((row["id"],s,k,n))
                size=prefix+4*n
                parts=[(signed(y),t,f,signed(x)) for y,t,f,x in zip(*[iter(raw[of+prefix:of+size])]*4)]
                if prefix==2:parts=[(-16-y,t,f^128,x) for y,t,f,x in parts]
                if g2:parts.reverse()
            storepose(0x80+k,parts,of,size,bankoff(complex_)+2*k)
        # Quatro bytes por pose simples. As partes comuns terminam onde começam as fichas apontadas.
        for block,startid in ((common,0),(local,64)):
            nextaddrs=[addr for addr in heads+[common,local,complex_] if block<addr]
            bound=min(nextaddrs,default=0xc000)
            for k in range(min(64,(bound-block)//4)):
                o=bankoff(block)+4*k;t,a,v,c=raw[o:o+4]
                if (a|c)&0x1c:break
                if not t:continue
                if startid==0 and k==0:continue
                storepose(startid+k,[(-8,t,a,-8)]+([(-8,v,c,0)] if v or g2 or jp else []),o,4,None)
    b.finish()

if __name__=="__main__":
    import sys
    for row in corpus():
        if row["platform"]=="NES" and row["game"]!="gradius" and (len(sys.argv)==1 or sys.argv[1] in row["id"]):run(row)

