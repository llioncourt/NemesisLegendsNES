"""Textos do primeiro Gradius MSX, com as telas por volta e as palavras que o leitor de teclado compara."""
import io
import sys
import numpy as np
from asset_rom import AssetBook,ROOT,corpus,msx_source
from asset_msx_scenes import Reads
from asset_tile_layers import tile_image

def run():
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius")
    book=AssetBook(row,"mensagens");raw=Reads(book.raw);raw.reset()
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius/tools"));import graficos as G
    def at(a):return raw[a-0x4000]
    def word(a):return at(a)|(at(a+1)<<8)
    def arg(a,opcode):
        assert at(a)==opcode,hex(a)
        return word(a+1)
    def data(a,n):return bytes(raw[a-0x4000:a-0x4000+n])
    src=lambda a,n:msx_source(0,a,n)
    def readlabel(cpu):
        p=cpu;lines=[]
        while True:
            address=word(p);p+=2;first=p
            while at(p)<254:p+=1
            lines.append({"vram":address,"file_offset":first-0x4000,"tiles":list(data(first,p-first))})
            p+=1
            if at(p-1)==255:return lines,p
    def letters(z):
        if z==0:return " "
        if 16<=z<26:return str(z-16)
        if z==26:return "©"
        if 33<=z<59:return chr(65+z-33)
        raise ValueError(hex(z))
    def name(lines):return "\n".join("".join(letters(c) for c in l["tiles"]) for l in lines)
    def paint(vr,cells):return tile_image(vr,cells.reshape(24,32),0,G.PALETA).convert("RGB")
    def place(cells,lines):
        for line in lines:
            p=line["vram"]-0x3800;cells[p:p+len(line["tiles"])]=line["tiles"]
    def font(vr):
        for loc in (0x5851,0x585d):
            a=arg(loc,0x11);target=arg(loc+3,0x21);n=arg(loc+6,1)
            for k in (0,2048,4096):vr[k+target:k+target+n]=data(a,n)
        color=at(0x586a);n=arg(0x586e,1);target=arg(0x586b,0x21)
        for k in (0,2048,4096):vr[k+target:k+target+n]=bytes([color])*n
    vr=bytearray(16384);font(vr)
    fontsrc=[src(arg(i,0x11),arg(i+6,1)) for i in (0x5851,0x585d)]
    nt,after=readlabel(arg(0x5bca,0x11));nt2,end=readlabel(after);lines=nt+nt2
    title_ref={"text_packets":[src(arg(0x5bca,0x11),after-arg(0x5bca,0x11)),src(after,end-after)],"font":fontsrc}
    book.add("textos","menu-do-titulo","Opções e inscrição do menu inicial",name(lines),title_ref,role="text.menu",detail={"lines":lines})
    for jp,label in ((False,"nemesis"),(True,"gradius")):
        raw.reset();v=G.pantalla_del_titulo(raw,jp);font(v);proof=raw.ranges()
        cells=np.frombuffer(bytes(v[0x3800:0x3b00]),np.uint8).copy();place(cells,lines)
        for selection in range(3):
            address=(arg(0x5bdd,0x21) if selection==1 else arg(0x5be0,0x11))-0x3800
            text=cells.copy();arrow=arg(0x5bf1,0x11)
            if selection:text[address:address+2]=list(data(arrow,2))
            book.add("telas",f"menu-{label}-{selection}",label.upper()+(" · menu antes do cursor" if not selection else (" · seleção de 1 jogador" if selection==1 else " · seleção de 2 jogadores")),
                paint(v,text),{**title_ref,"pattern_sources":proof,"arrow":src(arrow,3),"selection":src(0x5bdd,26)},role="screen.title.menu",
                detail={"selected_players":selection or None,"native_region":"máquina japonesa" if jp else "outras máquinas"})
    for cpu,key in ((arg(0x54e0,0x11),"game-over"),(arg(0x5552,0x11),"jogador-2"),(arg(0x554b,0x11),"jogador-1")):
        lines,stop=readlabel(cpu);cells=np.zeros(768,np.uint8);place(cells,lines)
        source={"text":src(cpu,stop-cpu),"font":fontsrc}
        book.add("textos",key,name(lines).strip(),name(lines),source,role="text.label",detail={"lines":lines})
        book.add("legendas",key,name(lines).strip(),paint(vr,cells),source,role="text.glyphs",detail={"scope":"camada do letreiro nas coordenadas da tela"})
    table=arg(0x4c50,0x21);n=at(0x4c38);bonus=arg(0x4c70,0x21);extra,stop=readlabel(bonus);extra_src=src(bonus,stop-bonus)
    book.add("textos","bonus-final","Bônus de fim de volta",name(extra),extra_src,role="text.ending",detail={"lines":extra})
    entries=[(word(table+2*i),i+1,"japones" if i+1==n else "comum") for i in range(n)]+[(arg(0x4c4b,0x21),n,"internacional")]
    cadence=at(0x4eb3);assert at(0x4eb2)==0x36
    for cpu,loop,region in entries:
        lines,stop=readlabel(cpu);key=f"volta-{loop}-{region}";text=name(lines);cells=np.zeros(768,np.uint8)
        selector=src(0x4c4b,3) if region=="internacional" else src(table+2*(loop-1),2)
        source={"packet":src(cpu,stop-cpu),"bonus":extra_src,"selector":selector,"reader":src(0x4ead,45),"font":fontsrc}
        book.add("textos",key,text,text,source,role="text.ending",detail={"lines":lines,"loop_modulo_five":loop,"region":region})
        images=[];ticks=[]
        for j,parts in enumerate((lines,extra)):
            for line in parts:
                dest=line["vram"]-0x3800
                for i,char in enumerate(line["tiles"]):
                    cells[dest+i]=char;images.append(paint(vr,cells));ticks.append(cadence)
            if not j:ticks[-1]+=at(0x4ea8)
        desc={"loop_modulo_five":loop,"region":region,"ticks_between_glyphs":cadence,"reference_hz":60,
              "scope":"letreiro da volta seguido do bônus, nas posições gravadas no cartucho"}
        book.add("cenas",key,f"Volta {loop} · {text} e bônus",images[-1],source,role="screen.ending",detail=desc)
        out=io.BytesIO();millis=[];time=0
        for step in ticks:
            millis.append(round(1000*(time+step)/60)-round(1000*time/60));time+=step
        images[0].save(out,"PNG",save_all=True,append_images=images[1:],duration=millis,loop=1,disposal=0,blend=0)
        book.add("animacoes",key,f"Volta {loop} · escrita de {text}",out.getvalue(),source,extension="png",role="screen.ending.animation",detail=desc)
    # DE aponta para a palavra terminada em RETURN. As duas últimas entradas da tabela de nomes repetem a décima segunda.
    words={}
    for code in (0x517f,0x5184,0x5189,0x518e,0x5193,0x5198,0x519d,0x51a2,0x51ae):
        words[arg(code,0x11)]=[src(code,3)]
    table=arg(0x5157,0x21);stage={}
    for i in range((0x517f-table)//2):
        ptr=table+2*i;a=word(ptr);words.setdefault(a,[]).append(src(ptr,2));stage.setdefault(a,[]).append(i+1)
    for a,refs in words.items():
        p=a
        while at(p)!=at(0x51b6):p+=1
        txt=data(a,p-a).decode("ascii")
        book.add("textos","teclado-"+txt.lower(),txt+" · palavra reconhecida pelo cartucho",txt,
                 {"string":src(a,p-a+1),"references":refs,"compare":src(0x51b1,14)},role="text.keyboard",
                 detail={"stage_table_slots":stage.get(a,[]),"terminator":at(p),"scope":"texto comparado ao teclado durante a pausa"})
    book.finish()
if __name__=="__main__":run()

