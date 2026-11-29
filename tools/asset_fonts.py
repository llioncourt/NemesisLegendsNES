"""Glifos tipográficos isolados a partir dos padrões do cartucho e dos leitores de texto."""
import numpy as np
from asset_rom import *
from japanese import cartridge_font
from graphics import tiles_nes
from classic_screens import ALPHA
from credit_cards import FONT

def run(r):
    b=AssetBook(r,"fontes");raw=b.raw;g=r["game"]
    def record(ch,pixels,src):
        if not pixels.any():raise ValueError((r["id"],ch,"glifo vazio"))
        # O conteúdo deste asset é o contorno tipográfico. Os bitplanes originais permanecem na fonte.
        mask=(np.asarray(pixels)>0).astype(np.uint8)*255
        b.add("caracteres",f"letra-{ord(ch):02x}","Glifo "+ch,Image.fromarray(mask),src,
              group=ch,role="font.glyph",detail={"character":ch,"representation":"máscara de tinta no tamanho nativo"})
    if r["platform"]=="MSX":
        if g=="salamander":
            bits,ofs=cartridge_font(raw,1)
            for i in range(26):
                x=(24+i)*8;record(chr(65+i),np.unpackbits(np.frombuffer(bits[x:x+8],np.uint8)).reshape(8,8),
                                   {"file_offset":ofs[x],"glyph_bytes_offsets":ofs[x:x+8],"font_loader":0xb9bf})
        else:
            bank,addr={"gradius":(0,0x5976),"gradius2":(11,0xb824),"nemesis3":(20,0x6070)}[g]
            for i in range(26):
                s=msx_source(bank,addr+i*8,8);x=s["file_offset"]
                record(chr(65+i),np.unpackbits(np.frombuffer(raw[x:x+8],np.uint8)).reshape(8,8),s)
    elif g=="gradius":
        stage=next(a for a in read(b.root/"index-cnrom.json")["assets"] if a["category"]=="cenarios" and a["group"]=="7")
        o=stage["source"]["chr_file"];data=tiles_nes(raw[o:o+4096])
        alph={i:c for i,c in ALPHA.items() if 1<=i<=17 or i in (0x1c,)}
        alph.update({0x1d:"W",0x1f:"X",0xbe:"Z"}) if r["region"]=="Japan" else None
        for i,ch in alph.items():
            record(ch,data[i],{"file_offset":o+16*i,"length":16,"tile":i,"chr_bank":stage["source"]["chr_bank"],"context":"banco da última fase"})
    elif g=="gradius2":
        c=read(b.root/"index-creditos.json")["assets"][0]["source"];locations=c["chr_banks"];o=r["chr_start"]
        patterns=tiles_nes(b"".join(raw[o+n*1024:o+(n+1)*1024] for n in locations))
        for i,(ch,width) in FONT.items():
            ids=np.array([[i+j for j in range(width)],[i+16+j for j in range(width)]])
            pix=patterns[ids].transpose(0,2,1,3).reshape(16,width*8)
            record(ch,pix,{"chr_offsets":[o+locations[k//64]*1024+(k%64)*16 for k in ids.flatten().tolist()],
                           "credit_map_table":c["chr_table"],"glyph_tiles":ids.tolist()})
    else:
        from asset_nes_banked import unpack_ppu
        src=read(b.root/"index-titulo.json")["assets"];title=src[0]["source"];labels=read(ROOT/src[1]["file"])
        words=["1 PLAYER","2 PLAYERS"];menu=[line for line in labels if line["request"] in (1,2)]
        ct=title["streams"][0];start=ct["file_offset"];chunks,n=unpack_ppu(raw,start,start+ct["length"])
        mem=bytearray(8192)
        for a,data in chunks:
            if a<8192:mem[a:min(8192,a+len(data))]=data[:8192-a]
        patterns=tiles_nes(mem[4096:]);seen=set()
        for line in sorted(menu,key=lambda l:l["request"]):
            word=words[line["request"]-1];assert len(word)==len(line["bytes"])
            for j,(ch,i) in enumerate(zip(word,line["bytes"])):
                if ch==" " or ch in seen:continue
                seen.add(ch);record(ch,patterns[i],{"CHR_stream":ct,"glyph_tile":i,"label_offset":line["file_offset"]+j,"label":word})
            b.add("textos","menu-"+str(line["request"]),word,word,{"source_glyph_codes":line["bytes"],"file_offset":line["file_offset"],"CHR":ct},role="text.label")
    b.finish()

if __name__=="__main__":
    import sys
    for r in corpus():
        if len(sys.argv)>1 and sys.argv[1] not in r["id"]:continue
        run(r)
