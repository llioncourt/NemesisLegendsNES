"""Letreiro, menus e mapa de atributos de Gradius II de Famicom."""
import numpy as np
from asset_rom import *
from asset_nes_banked import unpack_ppu,u16
from graphics import tiles_nes,palette_nes

def run():
    r=next(r for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius2")
    b=AssetBook(r,"titulo");raw=b.raw
    def off(bank,cpu):return r["prg_start"]+8192*bank+(cpu&8191)
    def code(bank,cpu,pattern):
        o=off(bank,cpu);data=bytes.fromhex(pattern);assert raw[o:o+len(data)]==data
    code(15,0xe5e0,"a2022006e6a2062006e6")
    code(15,0xe5f7,"a0c020d3e9a908")
    # E5E0: duas listas comprimidas e quatro pacotes da rotina FDF1.
    vr=bytearray(16384);streams=[]
    for index in (1,3):
        ptr=off(15,0xe67d)+2*index;at=off(1,u16(raw,ptr))
        chunks,n=unpack_ppu(raw,at,off(1,0xbfff)+1)
        for dest,data in chunks:
            assert 0x2000<=dest<0x2400
            vr[dest:dest+len(data)]=data
        streams.append({"file_offset":at,"length":n,"pointer_file":ptr,"destinations":[[dest,len(d)] for dest,d in chunks]})
    labels=[]
    for index in (3,2,1,0):
        ptr=off(11,0xbeed)+index*2;start=off(11,u16(raw,ptr));at=start
        while True:
            dest=int.from_bytes(raw[at:at+2],"big");at+=2;codes=[]
            while raw[at] not in (253,254,255):
                codes.append(raw[at]);at+=1
            assert not codes or 0x2000<=dest<0x2400
            vr[dest:dest+len(codes)]=bytes(codes)
            if codes:labels.append({"address":dest,"file_offset":at-len(codes),"tiles":codes,"request":index})
            stop=raw[at];at+=1
            if stop!=253:break
        streams.append({"pointer_file":ptr,"file_offset":start,"length":at-start,"request":index})
    ct=off(15,0xea1d)+raw[off(15,0xe5f8)];banks=list(raw[ct:ct+8]);cstart=r["chr_start"]
    allchr=b"".join(raw[cstart+x*1024:cstart+(x+1)*1024] for x in banks[4:])
    patterns=tiles_nes(allchr)
    palptr=off(7,0xba16)+2*raw[off(15,0xe5fd)];palfile=off(7,u16(raw,palptr));pal=np.full(32,15,np.uint8)
    pal[np.arange(32)%4!=0]=np.frombuffer(raw[palfile:palfile+24],np.uint8)
    nt=np.frombuffer(vr[0x2000:0x23c0],np.uint8).reshape(30,32)
    att=vr[0x23c0:0x2400];sub=np.array([[(att[y//4*8+x//4]>>((y&2)*2+(x&2)))&3 for x in range(32)] for y in range(30)])
    pix=patterns[nt];idx=np.where(pix,pal[sub[:,:,None,None]*4+pix],pal[0])
    rgb=palette_nes()[idx].transpose(0,2,1,3,4).reshape(240,256,3)
    src={"RLE_and_labels":streams,"chr_select_file":ct,"chr_banks_1k":banks,"chr_start":cstart,"palette_table_file":palptr,"palette_file":palfile}
    b.add("telas","titulo","Gradius II · título e menu",Image.fromarray(rgb),src,role="screen.title")
    b.add("glifos","titulo","Gradius II · letreiros do título",labels,src,role="text.native")
    for n,line in enumerate(labels):
        a=line["address"]-0x2000;x=a%32;y=a//32
        if y<30 and x+len(line["tiles"])<=32:
            b.add("legendas",f"titulo-{n}",f"Gradius II · letreiro {n+1}",Image.fromarray(rgb[y*8:y*8+8,x*8:(x+len(line["tiles"]))*8]),{**src,"line":line},role="text.glyphs")
    b.finish()

if __name__=="__main__":run()
