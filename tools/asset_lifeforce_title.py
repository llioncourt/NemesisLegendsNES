"""Títulos e menus de Salamander e Life Force no NES. Quatro revisões, CHR-RAM comprimida na PRG."""
import numpy as np
from asset_rom import *
from asset_nes_banked import u16,unpack_ppu
from graphics import tiles_nes,palette_nes

def run(r):
    b=AssetBook(r,"titulo");raw=b.raw;prg=raw[r["prg_start"]:r["prg_start"]+r["prg_size"]]
    fixed=len(prg)-65536;start=r["prg_start"];jp=r["region"]=="Japan"
    loader=prg.index(bytes.fromhex("8a4aa8b9"))
    banks=fixed+u16(prg,loader+4);pointers=fixed+u16(prg,loader+10)
    data_bank=prg[banks]&7;o=data_bank*16384+(u16(prg,pointers)&16383)
    inputs=[{"type":"CHR","file_offset":o+start,"bank_select_file":start+banks,"pointer_file":start+pointers}]
    chunks,n=unpack_ppu(prg,o,(data_bank+1)*16384);inputs[0]["length"]=n
    video=bytearray(16384)
    for dest,d in chunks:video[dest:dest+len(d)]=d
    reader=prg.index(bytes.fromhex("a200bd"),fixed+0xec00)
    sign=bytes.fromhex("8500bd")
    # Identifica a sequência LDX #0, LDA tabela,X, STA $00, LDA tabela+1,X, STA $01.
    while prg[reader+5:reader+8]!=sign or prg[reader+10:reader+12]!=b"\x85\x01":
        reader=prg.index(bytes.fromhex("a200bd"),reader+1)
    map_table=fixed+u16(prg,reader+3)
    for i in range(2):
        ptr=map_table+2*i;pos=fixed+u16(prg,ptr)
        ranges,n=unpack_ppu(prg,pos,len(prg))
        inputs.append({"type":"nametable","pointer_file":start+ptr,"file_offset":start+pos,"length":n})
        for dest,d in ranges:video[dest:dest+len(d)]=d
    cmd=prg.index(bytes.fromhex("85020aaabd"),fixed+0xef00);table=fixed+u16(prg,cmd+5)
    labels=[]
    for request in ([6,3,2,1] if jp else [6,2,1]):
        ptr=table+2*request;pos=fixed+u16(prg,ptr);init=pos
        while True:
            dst=int.from_bytes(prg[pos:pos+2],"big");pos+=2;tiles=[]
            while prg[pos] not in (253,254,255):
                tiles.append(prg[pos]);pos+=1
            assert not tiles or 0x2000<=dst and dst+len(tiles)<=0x4000
            video[dst:dst+len(tiles)]=bytes(tiles)
            if tiles and 0x2000<=dst<0x23c0:labels.append({"PPU_address":dst,"bytes":tiles,"file_offset":start+pos-len(tiles),"request":request})
            stop=prg[pos];pos+=1
            if stop!=253:break
        inputs.append({"type":"menu_palette_or_label","request":request,"pointer_file":start+ptr,"file_offset":start+init,"length":pos-init})
    nt=np.frombuffer(video[0x2000:0x23c0],np.uint8).reshape(30,32)
    att=video[0x23c0:0x2400]
    sub=np.array([[(att[(y//4)*8+x//4]>>(((y&2)<<1)+(x&2)))&3 for x in range(32)] for y in range(30)])
    patterns=tiles_nes(bytes(video[0x1000:0x2000]))
    pixels=patterns[nt]
    pal=np.frombuffer(video[0x3f00:0x3f20],np.uint8)
    assert max(pal)<64
    rgb=palette_nes()[np.where(pixels,pal[sub[:,:,None,None]*4+pixels],pal[0])].transpose(0,2,1,3,4).reshape(240,256,3)
    src={"streams":inputs,"pattern_table":0x1000,"palette":pal.tolist(),"nametable":0x2000}
    b.add("telas","titulo",r["name"]+" · título",Image.fromarray(rgb),src,role="screen.title",
          detail={"layer":"fundo, logotipo e letreiros estáticos do menu"})
    b.add("glifos","titulo",r["name"]+" · letras do menu",labels,src,role="text.native")
    for j,line in enumerate(labels):
        dest=line["PPU_address"]-0x2000
        if not line["bytes"] or dest//32!=(dest+len(line["bytes"])-1)//32:continue
        left=(dest%32)*8;top=dest//32*8
        area=rgb[top:top+8,left:left+len(line["bytes"])*8]
        b.add("legendas",f"titulo-{j}",f"Menu · letreiro {j+1}",Image.fromarray(area),{"file_offset":line["file_offset"],"bytes":line["bytes"],"chr_and_palette":inputs},role="text.glyphs")
    # The continue/end menu is request 7 in each revision. Its glyphs use the
    # same CHR character numbers as the title menu, with a separate Japanese alphabet.
    alpha=({0:" ",0xb6:"©",0xbc:"K",0x8a:"O",0x7b:"N",0xcf:"A",0xbd:"M",0xb1:"I",0xcc:"1",0xbe:"9",0xbf:"8",0xe6:"7",
            0xcd:"P",0xce:"L",0xdc:"Y",0xdd:"E",0xde:"R",0xdf:"2",0xe2:"S",0x89:"C",0xb0:"T",0xc0:"U",0x8b:"D"} if jp else
           {0:" ",1:"A",3:"C",4:"D",5:"E",7:"I",9:"L",11:"N",12:"O",13:"P",14:"R",15:"S",16:"T",17:"U",18:"Y",19:"1",20:"2"})
    def transcribe(lines):return "\n".join("".join(alpha[n] for n in line["bytes"]) for line in lines)
    b.add("textos","menu-de-titulo","Título · opções e inscrições",transcribe(labels),{"native_lines":labels,"chr":inputs[0]},role="text.menu")
    pos=fixed+u16(prg,table+14);begin=pos;lines=[]
    mask=np.zeros((240,256),np.uint8)
    while True:
        dest=int.from_bytes(prg[pos:pos+2],"big");pos+=2;first=pos
        while prg[pos] not in (0xfd,0xfe,0xff):pos+=1
        digit=list(prg[first:pos]);cursor=dest-0x2000;y,x=divmod(cursor,32)
        assert 0<=y<30 and x+len(digit)<=32
        mask[y*8:y*8+8,x*8:(x+len(digit))*8]=patterns[digit].transpose(1,0,2).reshape(8,-1)
        lines.append({"PPU_address":dest,"file_offset":start+first,"bytes":digit})
        control=prg[pos];pos+=1
        if control!=0xfd:break
    texts=transcribe(lines)
    assert texts.splitlines()==["CONTINUE","END"],texts
    origin={"file_offset":start+begin,"length":pos-begin,"pointer_file":start+table+14,"CHR":inputs[0],"native_lines":lines}
    b.add("textos","menu-continuar","Menu de continuação",texts,origin,role="text.menu")
    # Preserve native positions and glyph masks on a transparent layer.
    ink=np.where(mask!=0,255,0).astype(np.uint8)
    b.add("telas","menu-continuar-letras","CONTINUE / END · camada de letras",Image.fromarray(np.dstack((ink,ink,ink,ink))),
          origin,role="screen.menu.text",detail={"representation":"máscara dos glifos nas posições PPU"})
    b.finish()

if __name__=="__main__":
    import sys
    for row in corpus():
        if len(sys.argv)>1 and sys.argv[1] not in row["id"]:continue
        if row["platform"]=="NES" and row["game"]=="salamander":run(row)
