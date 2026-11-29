"""Créditos NES de Gradius II. Reconstrói a camada de letras da ROM de cartucho."""
import numpy as np
from asset_rom import *
from credit_cards import commands,inspect_grid
from graphics import tiles_nes,palette_nes

def run():
    r=next(i for i in corpus() if i["platform"]=="NES" and i["game"]=="gradius2")
    b=AssetBook(r,"creditos");raw=b.raw
    bank=r["prg_start"]+9*8192;fixed=r["prg_start"]+15*8192
    table=raw.index(bytes.fromhex("30ae30aeadae20af05b0"),bank,bank+8192)
    assert raw[bank+0xacc:bank+0xad1]==bytes.fromhex("a0f820d3e9")
    selector=raw[bank+0xacd];ct=fixed+(0xea1d&8191)+selector
    banks=list(raw[ct:ct+8]);basechr=r["chr_start"]
    bg=b"".join(raw[basechr+1024*x:basechr+1024*(x+1)] for x in banks[4:])
    tiles=tiles_nes(bg);master=np.asarray(palette_nes())
    palette=[0x0f,*raw[table-4:table-1]]
    shades=np.array([list(master[p])+[255 if j else 0] for j,p in enumerate(palette)],np.uint8)
    def store(k,nt,src):
        title=f"Créditos · cartão {k+1}";lines,_=inspect_grid(nt)
        label="\n".join(l["text"] for l in lines)
        cells=np.frombuffer(bytes(nt),np.uint8).reshape(30,32)
        pixels=tiles[cells].transpose(0,2,1,3).reshape(240,256)
        details={"layer":"letreiro, com o índice zero transparente","lines":lines,"canvas":[256,240]}
        src.update({"CHR_selector_instruction":bank+0xacc,"chr_table":ct,"chr_banks":banks[4:],
                    "CHR_start":basechr,"palette_file":table-4,"palette":palette})
        group=f"credito-{k:02d}"
        b.add("cenas",group,title,Image.fromarray(shades[pixels]),src,role="scene.credit",group=group,detail=details)
        b.add("textos",group,label.splitlines()[0],label,src,role="text.credits",group=group)
    # Primeiro letreiro já consta da imagem de fundo compactada em dois blocos.
    staff=bytes.fromhex("8e8fa0a14a4b64656465")
    a=raw.index(staff,bank,bank+8192);other=raw.index(staff,a+10,bank+8192)
    bottom=raw[a+15:a+25]
    assert bottom==bytes(x+16 for x in staff)
    # O primeiro cartão é uma peça isolada (a origem da imagem começa no canto superior esquerdo).
    grid=bytearray(960);grid[:10]=raw[a:a+10];grid[32:42]=bottom
    store(0,grid,{"top_offsets":[a,other],"bottom_offsets":[a+15,other+15],"layout":"letreiro STAFF isolado na origem"})
    for k in range(1,9):
        loc=table+2*k;cpu=int.from_bytes(raw[loc:loc+2],"little")
        start=bank+(cpu&8191);cmd,end=commands(raw,start);grid=bytearray(960)
        for entry in cmd:
            i=entry["PPU_address"]-0x2000;n=entry["length"]
            assert 0<=i and i+n<=960
            grid[i:i+n]=bytes(entry["tiles"])
        store(k,grid,{"pointer_file":loc,"file_offset":start,"length":end-start+1,"writes":cmd})
    b.finish()

if __name__=="__main__":run()
