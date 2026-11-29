"""Título e abertura de Salamander MSX a partir das cópias de tiles, janelas e atributos de sprite."""
import io
import sys
from functools import lru_cache
import numpy as np
from PIL import Image
from asset_rom import AssetBook,ROOT,corpus,msx_source,sprite16
from asset_msx_scenes import Reads
from asset_tile_layers import tile_image

def run():
    r=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="salamander")
    b=AssetBook(r,"titulo")
    sys.path.insert(0,str(ROOT/"vendor/msx-salamander/tools"))
    import bloques as B,vram as V,dibuja as D
    rom=Reads(b.raw);rom.reset();assert bytes(B.ROM)==b.raw;B.ROM=rom
    v=B.Ventana((1,10,15));eleven=B.ventana_de(11);two=B.ventana_de(2);three=B.ventana_de(3)
    def op(view,pc,opcode):
        assert view(pc)==opcode,hex(pc)
        return view.w(pc+1)
    def block(view,pc,n):return bytes(view(pc+i) for i in range(n))
    vr=bytearray(16384)
    for pc in (0xb8d7,0xb8e3):
        a=op(eleven,pc,0x11);dst=op(eleven,pc+3,0x21);n=op(eleven,pc+6,1)
        for t in (0,2048,4096):vr[t+dst:t+dst+n]=block(eleven,a,n)
    dst=op(eleven,0xb8f1,0x21);n=op(eleven,0xb8f4,1)
    for t in (0,2048,4096):vr[t+dst:t+dst+n]=bytes([eleven(0xb8f0)])*n
    for pc in (0x80c1,0x80ca,0x80d3):
        dst=op(v,pc,0x21);a=op(v,pc+3,0x11)
        for t in ((0,2048,4096) if pc!=0x80d3 else (0,)):V.rachas(vr,v,a,dst+t)
    gsrc=rom.ranges()
    src_colour=op(v,0x8771,0x21);span=op(v,0x876b,1)
    original=vr[src_colour:src_colour+span]
    alt_inks={v(0x87b2):v(0x87b0),v(0x87b7):v(0x87b5),v(0x87bb):v(0x87b5)-1,
              v(0x87bf):v(0x87b5)-2,v(0x87c4):v(0x87c2)}
    alternate=bytes((alt_inks.get(x>>4,0)<<4)|alt_inks.get(x&15,0) for x in original)
    memory=[vr,vr.copy()]
    for dest in (op(v,0x87d9,0x21),op(v,0x87e3,0x21)):
        memory[1][dest:dest+span]=alternate
    satbase=op(v,0x8175,0x11);count=v(0x8179);ink_table=op(v,0x831e,0x21)
    colours=list(block(v,ink_table,v(0x8319)));assert len(colours)==5
    patternbits={}
    for n in range(count):
        raw=sprite16(vr,n*4)
        bits=np.unpackbits(np.frombuffer(raw,np.uint8)[:,None],axis=1).reshape(2,16,8).transpose(1,0,2).reshape(16,16)
        patternbits[n*4]=bits.astype(bool)
    @lru_cache(maxsize=256)
    def background(cells,pal):
        return tile_image(memory[pal],np.frombuffer(cells,np.uint8).reshape(24,32),0,D.PALETA).convert("RGB")
    def render(names,sprites=(),ink=0,pal=0):
        back=background(names.tobytes(),pal)
        if not ink or not sprites:return back.copy()
        pixels=np.asarray(back).copy();used=np.zeros(192,int)
        for spr in sprites:
            if not spr:continue
            y,x,pat=spr;y=(y+1)&255
            if y>208:y-=256
            for yy in range(max(0,y),min(192,y+16)):
                used[yy]+=1
                if used[yy]>4:continue
                right=min(256,x+16)
                if x<right:pixels[yy,x:right][patternbits[pat][yy-y,:right-x]]=D.PALETA[ink]
        return Image.fromarray(pixels)
    def chunks(view,pc):
        last=pc;lines=[]
        while True:
            dest=view.w(last);last+=2;i=last
            while view(last) not in (254,255):last+=1
            lines.append({"address":dest,"rom_cpu":i,"tiles":list(block(view,i,last-i))})
            last+=1
            if view(last-1)==255:return lines,last-pc
    def letters(k):
        if k==0:return " "
        if k==26:return "©"
        if 16<=k<=25:return str(k-16)
        if 33<=k<=58:return chr(65+k-33)
        if k==32:return "-"
        return "⟦%02X⟧"%k
    def lay(flat,records):
        for line in records:
            p=line["address"]-0x3800
            flat[p:p+len(line["tiles"])]=line["tiles"]
    menu_cpu=op(v,0x52d8,0x11);menu,menu_size=chunks(v,menu_cpu)
    tagline_cpu=op(v,0x833a,0x11);tagline,n_tag=chunks(v,tagline_cpu)
    for slug,records,cpu,length in (("menu-jogadores",menu,menu_cpu,n),("subtitulo-abertura",tagline,tagline_cpu,n_tag)):
        b.add("textos",slug,"Seleção de jogadores" if slug=="menu-jogadores" else "Subtítulo da apresentação",
              "\n".join("".join(map(letters,q["tiles"])) for q in records),msx_source(10,cpu,length),role="text.title",detail={"lines":records})
    coords=op(v,0x8172,0x21);order=[]
    for i in range(count):order.append([(v(coords-2*i)-v(0x817d))&255,v(coords-2*i+1),(count-1-i)*4])
    target=(op(v,0x8194,0x11)-satbase)//4;source=(op(v,0x8191,0x21)-satbase)//4
    order[target]=order[source].copy()
    names=np.zeros(768,np.uint8);pos=op(v,0x8147,0x21)-0x3800;pc=op(v,0x814a,0x11);rows,cols=divmod(op(v,0x814d,1),256)
    strips=[]
    for k in range(rows,0,-1):
        names[pos:pos+cols]=list(block(v,pc,cols));strips.append([pc,pos,cols])
        pc+=cols+(v(0x8169) if k&1 else 0);pos+=op(v,0x8156,1)+(v(0x815f) if k==v(0x815d) else 0)
    lay(names,menu)
    source_menu={"graphics":gsrc,"draw_rows":msx_source(10,0x8147,43),"tile_rows":[msx_source(15,pc,n) for pc,_,n in strips],
                 "positions":msx_source(10,coords-2*(count-1),2*count),"order_correction":msx_source(10,0x8191,11),
                 "menu_stream":msx_source(10,menu_cpu,menu_size),
                 "palette_selection":msx_source(10,0x87af,58),"shadow_colours":msx_source(10,ink_table,len(colours))}
    pointer=op(two,0x90c8,0x21);arrow_src=op(two,0x90e8,0x11);arrow=[];q=arrow_src
    while three(q)!=255:arrow.append(three(q));q+=1
    inputsrc={"cursor_positions":msx_source(2,pointer,10),"cursor_tiles":msx_source(3,arrow_src,len(arrow)+1)}
    states=["1player","exchange","dualplay"]
    for mode,name in enumerate(states):
        pos=two.w(pointer+2*mode)-0x3800;sheet=names.copy();sheet[pos:pos+len(arrow)]=arrow
        for pal in range(2):
            # Cinco estados de cor circulam enquanto o contador global alterna a paleta de oito em oito quadros.
            for i,ink in enumerate(colours):
                b.add("telas",f"menu-{name}-p{pal}-s{i}",f"Salamander · {name.upper()} · paleta {pal+1}, sombra {i+1}",
                      render(sheet,order,ink,pal),{**source_menu,**inputsrc},role="screen.title.menu",
                      detail={"mode":mode,"name_table_row_major":sheet.reshape(24,32).tolist(),"colour_phase":pal,"shadow_colour":ink,"sprite_attributes_y_x_pattern":order,
                              "scope":"cursor visível no modo selecionado; paleta MSX1"})
    b.add("telas","titulo-menu","Salamander · título e menu antes do cursor",render(names,order,colours[1]),source_menu,
          role="screen.title",detail={"native_palette":"primeira","mode":"antes da primeira atualização do cursor"})
    # A abertura monta outra tabela de nomes, com nove faixas que deslizam de lados alternados.
    table=op(v,0x82bf,0x21);howmany=v(0x82bb)-1
    names=np.zeros(768,np.uint8);work=np.zeros(0x900,np.uint8)
    frames=[];events=[];placements=[];pieces=[]
    def snap(event,sprites=(),ink=0):
        frames.append(render(names,sprites,ink));events.append(event)
    for k in range(howmany):
        hptr=v.w(table+2*k);direction,y,h,w,extent,lo,hi=block(v,hptr,7);source_addr=lo+256*hi
        sourcepiece=block(v,source_addr,h*w);scope={"window":msx_source(15,hptr,7),"tile_rows":msx_source(15,source_addr,h*w),"graphics":gsrc}
        pieces.append(scope);snap({"event":"abre-faixa","window":k})
        for opened in range(0,extent+1,2):
            dst=y*96+(64-opened if direction else 32+opened-w)
            for j in range(h):work[dst+96*j:dst+96*j+w]=list(sourcepiece[j*w:(j+1)*w])
            third=y//8
            for j in range(8):names[(8*third+j)*32:(8*third+j+1)*32]=work[(8*third+j)*96+32:(8*third+j)*96+64]
            snap({"event":"desloca-faixa","window":k,"opened":opened})
        b.add("cenas",f"titulo-faixa-{k+1:02d}",f"Título · faixa {k+1} encaixada",frames[-1],scope,role="screen.intro.window",
              detail={"window":k,"screen_row":y,"direction":direction,"last_opened":extent})
    snap({"event":"prepara-sombra"})
    sat=[None]*32;start=op(v,0x82fa,0x21);last=v(0x8301)
    for i in range(count):
        if i==v(0x82f5):
            s=(op(v,0x8344,0x21)-satbase)//4;d=(op(v,0x8347,0x11)-satbase)//4;sat[d]=sat[s]
        slot=last-i;sat[slot]=[v(start+2*i),v(start+2*i+1),i*4];colour=colours[(i+1)%len(colours)]
        placements.append({"slot":slot,"source":msx_source(10,start+2*i,2),"SAT":sat[slot].copy(),"colour":colour})
        snap({"event":"coloca-sprite","slot":slot,"shadow_colour":colour},sat,colour)
    intro_src={"graphics":gsrc,"window_directory":msx_source(15,table,2*howmany),"window_inputs":pieces,"shadow_positions":msx_source(10,start,count*2),
               "shadow_placement":msx_source(10,0x82e9,0x2a),"window_writer":msx_source(10,0x95ce,0xa2)}
    logical=len(frames);times=[round(1000*(k+1)/60)-round(1000*k/60) for k in range(logical)]
    encoded=io.BytesIO();frames[0].save(encoded,"PNG",save_all=True,append_images=frames[1:],duration=times,loop=1,blend=0,disposal=0)
    b.add("animacoes","montagem-do-titulo","Salamander · montagem do título e entrada dos 28 sprites",encoded.getvalue(),intro_src,role="screen.intro.animation",
          detail={"logical_updates":logical,"reference_hz":60,"scope":"da abertura da primeira faixa até a colocação da última peça da sombra"},extension="png")
    b.add("sequencias","montagem-do-titulo","Abertura do título · roteiro e peças",{"updates":events,"placements":placements,"strips":strips,"menu_shadow":order},
          {**source_menu,**intro_src},role="screen.intro.script")
    b.add("cenas","titulo-sombra","Salamander · logotipo montado na apresentação",frames[-1],intro_src,role="screen.intro")
    lay(names,tagline)
    b.add("cenas","titulo-subtitulo","Salamander · letreiro da reapresentação",render(names,sat,colour),
          {**intro_src,"tagline":msx_source(10,tagline_cpu,n_tag)},role="screen.intro",
          detail={"scope":"ramo de reapresentação que escreve o subtítulo após a entrada das 28 peças"})
    b.finish()
if __name__=="__main__":run()

