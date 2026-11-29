"""Painéis da história de Gradius 2. Lê padrões, cores, listas de glifos e mapas do cartucho MSX."""
import sys
from asset_rom import *
from asset_msx_scenes import Reads


def run():
    row=next(r for r in corpus() if r["game"]=="gradius2" and r["platform"]=="MSX")
    book=AssetBook(row,"historia")
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius2/tools"))
    import bloques as B, vram as V, titulo as T, dibuja as D
    assert B.ROM==book.raw
    rom=Reads(book.raw);rom.reset();B.ROM=rom
    v={j:B.ventana_de(j) for j in (0,1,9,10,11,12)}
    def copy(vr,bank,ptr,to,count):
        block=bytes(v[bank](ptr+j) for j in range(count))
        for third in range(3):
            dst=to+2048*third;vr[dst:dst+count]=block
    def clone(vr,src,dst,n,thirds):
        data=bytes(vr[src:src+n])
        for t in range(thirds):
            start=dst+t*2048;vr[start:start+n]=data
    def basefont():
        vr=bytearray(16384)
        copy(vr,11,0xb7b4,0x2080,0x68)
        copy(vr,11,0xb81c,0x2100,0xd8)
        clone(vr,0x30a0,0x2008,0x30,3);clone(vr,0x2108,0x2038,0xd0,3)
        for bank,ptr,to,n in [(9,0xaff8,0x2130,0x3d8),(12,0xbc09,0x2508,0x2e8),(12,0xbef1,0x2108,0x28)]:
            copy(vr,bank,ptr,to,n)
        for t in range(3):
            start=t*2048+8;vr[start:start+0x7f0]=b"\xf0"*0x7f0
        return vr
    def draw(vr):return D.pinta([vr[i:i+32] for i in range(0x3800,0x3b00,32)],vr)
    def localized(vr,ptr):
        i=ptr;lines=[];cmd=v[10]
        while True:
            dst=cmd.w(i);i+=2;line=[]
            while cmd(i) not in (254,255):line.append(cmd(i));i+=1
            lines.append({"nametable":dst,"tiles":line})
            c=cmd(i);i+=1
            if c==255:break
        T.lista_vram(vr,cmd,ptr)
        return lines
    def ascii_text(lines):
        punctuation={0:" ",0x21:".",0x22:",",0x23:"'",0x24:"!",0x25:"-"}
        def char(c):
            if c>=0x61:c-=0x60
            if 7<=c<=32:return chr(65+c-7)
            if 1<=c<=6:return str(c+3)
            return punctuation.get(c,"⟦%02X⟧"%c)
        return "\n".join("".join(char(c) for c in ln["tiles"]).rstrip() for ln in lines)
    def character_copies(vr,ptr):
        while v[10](ptr):
            orig,dest=v[10](ptr)*8,v[10](ptr+1)*8;ptr+=2
            clone(vr,0x2800+orig,0x2800+dest,8,2)
            for t in (0x800,0x1000):vr[t+dest:t+dest+8]=b"\xf0"*8
    def ship(vr,jp):
        V.lista_caracteres(vr,v[9],0xa214)
        V.copias(vr,v[9],0xa228,False);V.copias(vr,v[9],0xa22f,True)
        if not jp:V.lista_caracteres(vr,v[9],0xa221)
        for t in (0,0x800):vr[t+0x170:t+0x178]=bytes(8)
        T.filas_a_vram(vr,v[10],0xaf6d,0x3885,23)
    def palette_and_map(vr,number,jp):
        if number in (1,2,3,4):
            pk,table,pairs={1:(9,0xa16d,[(0xa174,False),(0xa187,True)]),2:(9,0xa18b,[(0xa204,False)]),
                            3:(12,0xb223,[]),4:(12,0xac44,[])}[number]
            V.lista_caracteres(vr,v[pk],table)
            for a,up in pairs:V.copias(vr,v[pk],a,up)
            commands={1:[(0xacab,0x3843,27)],2:[(0xadbd,0x3866,21)],3:[(0xae67,0x382e,14),(0xae96,0x3902,8),(0xaea8,0x394a,6)],4:[(0xafe6,0x3801,31)]}
            for src,dest,width in commands[number]:T.filas_a_vram(vr,v[10],src,dest,width)
        if number in (5,8,9,10):
            if number==5:
                character_copies(vr,0xab29)
                if not jp:clone(vr,0x3008,0x2b08,0x128,2)
            ship(vr,jp)
        if number in (6,7):
            if jp:character_copies(vr,0xab02)
            else:clone(vr,0x3008,0x2b08,0x128,2)
            V.lista_caracteres(vr,v[9],0xa18b);V.copias(vr,v[9],0xa204,False)
        if number==11:
            V.lista_caracteres(vr,v[9],0xb3d0)
            V.copias(vr,v[9],0xb3ea,False);V.copias(vr,v[9],0xb3fb,True)
            T.filas_a_vram(vr,v[10],0xb586,0x3906,20)
    # Os números 9 e 10 só trocam a legenda na edição japonesa.
    addresses={0:(0xa8b9,None),1:(0xa933,0xb151),2:(0xa981,0xb1aa),3:(0xa9cd,0xb214),4:(0xaa0f,0xb24e),
               5:(0xaa50,0xb29e),6:(0xaab4,0xb332),7:(0xaad9,0xb34e),8:(0xab2e,0xb39f),9:(0xab72,None),
               10:(0xabd1,None),11:(0xac19,0xb3f0),12:(0xac70,0xb41d)}
    for number,(jp_text,en_text) in addresses.items():
        for lang,ptr in (("ja",jp_text),("en",en_text)):
            if ptr is None:continue
            jp=lang=="ja";key=f"historia-{number:02d}-{lang}"
            rom.reset();vr=basefont();palette_and_map(vr,number,jp)
            lines=localized(vr,ptr)
            source=rom.ranges();src_text=msx_source(10,ptr,sum(len(x["tiles"])+3 for x in lines))
            png_src=dict(source,stage=number,text_reader_cpu=0x4a6b,image_reader_cpu=0xa67b)
            book.add("glifos",key,f"Legenda original · história {number} · {lang}",lines,src_text,role="text.native")
            if not jp:
                book.add("textos",key,f"Legenda inglesa · história {number}",ascii_text(lines),src_text,role="text.script")
            if number in (9,10,12):continue
            book.add("cenas",key,f"História {number} · {lang}",draw(vr),png_src,role="scene.story",
                     detail={"language":lang,"state":"painel de texto após a transição" if number in (6,7) else "camada de fundo e texto estáveis"})
            if number==2:
                for i,addr in enumerate((0xb0ab,0xb0b1)):
                    T.filas_a_vram(vr,v[10],addr,0x38ec,4)
                    book.add("cenas",key+f"-luz-{i}",f"História 2 · luz {i} · {lang}",draw(vr),rom.ranges(),role="scene.story.frame")
            if number==7:
                # Durante a aproximação ainda aparece a legenda da cena 6.
                vr[0x3a00:0x3b00]=bytes(256);localized(vr,addresses[6][0 if jp else 1])
                # A mesma codificação RLE, sem saltos de coluna, gera a imagem de 23 caracteres de largura.
                temp=bytearray(16384);T.filas_a_vram(temp,v[10],0xaebd,0,23)
                upper=bytes(vr[0x3800:0x3a00])
                for i in range(11):
                    y=v[10](0xa352+i)
                    vr[0x3800:0x3a00]=upper
                    for dy in range(2):
                        p=(y+dy)*32;dest=0x3805+(y+dy+2)*32
                        for j,c in enumerate(temp[p:p+23]):
                            if c:vr[dest+j]=c
                    book.add("cenas",key+f"-faixa-{i:02d}",f"História 7 · varredura {i} · {lang}",draw(vr),rom.ranges(),role="scene.story.frame")
    book.finish()


if __name__=="__main__":run()
