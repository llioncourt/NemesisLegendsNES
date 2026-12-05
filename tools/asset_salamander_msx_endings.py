"""As duas ramificações do final de Salamander MSX. Nave, feixe, impacto e janelas de diálogo na fonte ROM."""
import sys
import numpy as np
from asset_rom import AssetBook,ROOT,corpus,msx_source
from asset_msx_scenes import Reads
from asset_tile_layers import tile_image
from asset_animations import animate
from asset_salamander_ending_layers import layers


def run(book=None):
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="salamander")
    b=book if book is not None else AssetBook(row,"finais-narrativos")
    sys.path.insert(0,str(ROOT/"vendor/msx-salamander/tools"))
    import bloques as B,vram as V,dibuja as D
    raw=Reads(b.raw);raw.reset();assert bytes(B.ROM)==b.raw;B.ROM=raw
    code=B.Ventana((1,10,15));bank9=B.Ventana((1,10,9));bank11=B.ventana_de(11)
    def blob(v,a,n):return bytes(v(a+i) for i in range(n))
    def op(v,a,c):
        assert v(a)==c,(hex(a),hex(c));return v.w(a+1)
    def imm(v,a,c):
        assert v(a)==c;return v(a+1)
    def tilegfx(mem,mode):
        number=mode&15;table=op(code,0x8109,0x21);ptr=bank9.w(table+2*number)
        while bank9(ptr):
            patt=bank9.w(ptr);index=bank9(ptr+2);col=bank9.w(ptr+3)
            for bit in range(3):
                if mode&(16<<bit):
                    offset=2048*bit+8*index;V.rachas(mem,bank9,patt,0x2000+offset);V.rachas(mem,bank9,col,offset)
            ptr+=5
        for pc,invert in ((0x80ea,False),(0x80f9,True)):
            tbl=op(code,pc,0x21);record=bank9.w(tbl+2*number)
            active=[i*2048 for i in range(3) if mode&(16<<i)]
            while bank9(record):
                source_char,target,flags=blob(bank9,record,3)
                count=flags>>6
                if not count:count=bank9(record+3);record+=1
                record+=3
                # E63A guarda o modo. 46C2 lê do primeiro terço ativo e 4623 copia para todos os terços ativos.
                for plane in (0,8192):
                    incoming=active[0]+8*source_char+plane
                    bits=bytes(mem[incoming:incoming+count*8])
                    if invert:bits=b"".join(bits[i:i+8][::-1] for i in range(0,len(bits),8))
                    elif plane:bits=bytes(int(f"{v:08b}"[::-1],2) for v in bits)
                    for third in active:
                        output=third+plane+8*target
                        mem[output:output+len(bits)]=bits
    def window(mem,mode):
        page=(mode&240)<<7;base=8192+page
        for a,increment,length in ((0xb9bf,0xb9c5,0xb9ca),(0xb9d0,0xb9d6,0xb9db)):
            src=op(bank11,a,0x11);dest=base+imm(bank11,increment,0x3e);n=op(bank11,length,0x01);mem[dest:dest+n]=blob(bank11,src,n)
        V.rachas(mem,code,op(code,0x8067,0x11),base+op(code,0x8063,0x11))
        ptr=code.w(op(code,0x8071,0x21)+2*(mode&15));count=code(ptr);ptr+=1
        for _ in range(count):
            idx,n,dst=blob(code,ptr,3);ptr+=3
            p=code.w(op(code,0x807c,0x21)+2*idx)
            mem[base+8*dst:base+8*(dst+n)]=blob(code,p,8*n)
        off=op(code,0x80a6,0x21);n=op(code,0x80ae,0x01);mem[page+off:page+off+n]=bytes([imm(code,0x80b1,0x3e)])*n
    raw.reset();mem=bytearray(16384);mode=imm(code,0x8ff2,0x06);font=imm(code,0x8ff7,0x06)
    tilegfx(mem,mode);window(mem,font);load_src=raw.ranges()
    source={"graphics_mode":msx_source(10,0x8ff2,10),"loaders":load_src,
            "rectangle_writer":msx_source(10,0x9028,14),"font_loader":msx_source(10,0x8044,117)}
    def rectangle(sheet,src,dest,width,height):
        index=dest-0x3800;assert index>=0 and index//32+height<=24 and index%32+width<=32
        for k in range(height):sheet.reshape(-1)[index+k*32:index+k*32+width]=list(blob(code,src+width*k,width))
    def screen(names):return tile_image(mem,names,0,D.PALETA).convert("RGB")
    def publish(slug,title,names,src):
        return b.add("cenas",slug,title,screen(names),{**source,**src},role="scene.salamander.ending-art",
                     detail={"origin":[0,0],"native_nametable":names.tolist()})
    base=np.zeros((24,32),np.uint8);art=op(code,0x901f,0x11);where=op(code,0x9022,0x21);dims=op(code,0x9025,1);rows=dims>>8;columns=dims&255
    rectangle(base,art,where,columns,rows);ship_src={"native_address":where,"tile_matrix":msx_source(10,art,rows*columns)}
    ship=publish("finais-nave","Nave no início dos dois finais",base,ship_src)
    shot=base.copy();frames=[];beam=op(code,0x9160,0x11);xy=op(code,0x914f,0x21);last=op(code,0x916f,0x11);add=op(code,0x9175,0x11);h,w=divmod(op(code,0x9166,1),256)
    for loc in range(xy,last+1,add):
        rectangle(shot,beam,loc,w,h)
        frames.append(publish(f"final-traco-{len(frames):02d}","Traço sobre a nave · passo "+str(len(frames)+1),shot,
                              {**ship_src,"patch_matrix":msx_source(10,beam,h*w),"ppu_target":loc,"native_move":msx_source(10,0x915a,39)}))
    step=imm(code,0x915d,0xe6)+1
    encoded,origin=animate(frames,[round(1000*(j+1)*step/60)-round(1000*j*step/60) for j in range(len(frames))],False)
    track=b.add("animacoes","final-traco-sobre-nave","Traço que alcança a nave",encoded,{"branch_entry":msx_source(10,0x915a,39),"frames":[a["id"] for a in frames]},
                extension="png",role="scene.salamander.ending-motion",detail={"ticks_per_frame":[step]*len(frames),"rate_hz":60,"origin":origin})
    effect=base.copy();flash=op(code,0x918d,0x11);dst=op(code,0x9190,0x21);h,w=divmod(op(code,0x9193,1),256);rectangle(effect,flash,dst,w,h)
    strike=publish("final-impacto-na-nave","Impacto sobre a nave",effect,{**ship_src,"patch":msx_source(10,flash,w*h),"ppu_target":dst})
    ids={"comum":[(0x900c,13)],"primeiro":[(0x907d,19),(0x9097,20),(0x9110,21)],"segundo":[(0x91a8,14),(0x91bc,15),(0x91ee,16),(0x9220,17),(0x9264,18)]}
    lookup={};name_pointers=[op(code,x,0x21) for x in (0x955f,0x9565,0x9575)]
    for branch,refs in ids.items():
        for pc,index in refs:
            assert imm(code,pc,0x0e)==index
            caption_base=op(code,0x9112 if index==21 else 0x9017,0x11)
            for lang,tablecode,tag in (("ja",0x9451,"japones"),("en",0x9456,"ingles")):
                table=op(code,tablecode,0x21);addr=code.w(table+2*index);p=addr
                while code(p)!=255:p+=1
                stream=blob(code,addr,p-addr+1)
                for nameptr in (name_pointers if 252 in stream else [None]):
                    xptr=nameptr;name_add=[];name_displacement=0
                    if xptr is not None:
                        name_displacement=code(xptr);xptr+=1
                        while code(xptr)!=252:
                            name_add.append(code(xptr));xptr+=1
                        assert len(name_add)<40
                    basepos=caption_base-0x3800;line=basepos;cursor=line+stream[0];p=1;pages=[];events=[];written=[]
                    names=np.zeros((24,32),np.uint8)
                    def take(col,at):
                        nonlocal cursor
                        assert 0<=cursor<768;names.reshape(-1)[cursor]=col;events.append([at,cursor,col]);cursor+=1
                    def finish():
                        pn=len(pages);label=f"Final de Salamander · texto {index:02X} · {lang.upper()} · página {pn+1}"
                        key=f"final-{index:02x}-{lang}"+(f"-nome-{nameptr:04x}" if nameptr is not None else "")+f"-p{pn+1}"
                        src={**source,"native_script":msx_source(15,addr,len(stream)),"pointer":msx_source(15,table+index*2,2),"call_site":msx_source(10,pc,5),
                             "writes":events.copy(),"cue":row["id"]+f"/textos/dialogo-curto-{index}-{lang}"}
                        if nameptr is not None:src["embedded_name"]=msx_source(10,nameptr,len(name_add)+2)
                        img=screen(names).crop((0,128,256,192))
                        caption=b.add("legendas",key,label,img,src,role="text.salamander.ending-caption",
                                      detail={"script":index,"language":lang,"page":pn,"origin":[0,128],"native_name_tiles":names[16:].tolist()})
                        pages.append(caption["id"])
                        if index==13:
                            full=base.copy();full[16:]=names[16:]
                            result=publish("finais-nave-"+key,label+" · nave e legenda",full,{**ship_src,"caption":caption["id"]});written.append(result["id"])
                    while p<len(stream):
                        c=stream[p];native=msx_source(15,addr+p,1)["file_offset"];p+=1
                        if c==255:finish();break
                        if c in (254,253):
                            if c==253:
                                finish();names[:]=0;events=[];line=basepos
                            else:line+=op(code,0x94f7,0x11)
                            cursor=line+stream[p];p+=1;continue
                        if c==252:
                            cursor+=name_displacement
                            for j,character in enumerate(name_add):take(character,msx_source(10,nameptr+1+j,1)["file_offset"])
                            # O retorno de 958D escreve o byte seguinte literalmente antes de voltar ao leitor dos controles.
                            take(stream[p],msx_source(15,addr+p,1)["file_offset"]);p+=1
                        else:take(c,native)
                    lookup.setdefault(branch,[]).append({"id":index,"language":lang,"page_art":pages,"composed_scene":written,"name_branch_cpu":nameptr})
    long_art={};card_one=None
    for part,index,pc,coord,graphics_pc,font_pcs in (
        ("primeiro",0,0x9056,0x9058,0x9051,()),("segundo",1,0x91e9,0x91e6,0x91d0,(0x91d5,)),
        ("segundo",5,0x9246,0x9243,None,(0x9251,0x9256,0x925b))):
        assert imm(code,pc,0x0e)==index
        screen_pos=op(code,coord,0x11)-0x3800
        for lang,tablepc in (("ja",0x9461),("en",0x9466)):
            raw.reset();memory=mem.copy()
            if graphics_pc:tilegfx(memory,imm(code,graphics_pc,0x06))
            for fontpc in font_pcs:window(memory,imm(code,fontpc,0x06))
            graphics_sources=raw.ranges()
            table=op(code,tablepc,0x21);addr=code.w(table+2*index)
            line=screen_pos;cursor=line+code(addr);i=addr+1;grid=np.zeros((24,32),np.uint8);marks=[]
            while code(i)!=255:
                value=code(i);i+=1
                if value==254:
                    line+=op(code,0x94fc,0x11);cursor=line+code(i);i+=1
                else:
                    assert value not in (252,253) and 0<=cursor<768
                    grid.reshape(-1)[cursor]=value;marks.append([cursor,value]);cursor+=1
            img=tile_image(memory,grid,0,D.PALETA).convert("RGB")
            card=b.add("cenas",f"final-cartela-{index:02x}-{lang}",f"Cartela {index:02X} do final · {lang.upper()}",img,
                       {"selection":msx_source(10,pc,2),"pointer":msx_source(15,table+2*index,2),"script":msx_source(15,addr,i-addr+1),
                        "destination":msx_source(10,coord,3),"font_and_pattern_sources":graphics_sources,"name_writes":marks},
                       role="scene.salamander.ending-card",detail={"language":lang,"index":index,"native_nametable":grid.tolist(),"origin":[0,0]})
            long_art.setdefault(part,[]).append(card["id"])
            if index==1 and lang=="ja":card_one=(memory,grid,card["source"])
    extra=layers(b,raw,code,bank11,mem,D.PALETA,tilegfx,window,op,imm,V,card_one)
    branches=[]
    for tag,ptr,n,music in (("primeiro",0x8f94,15,0x31),("segundo",0x8fbb,19,0x30)):
        route=[code.w(ptr+2*i) for i in range(n)]
        branches.append({"id":tag,"handler_cpu_by_step":route,"cpu_table":msx_source(10,ptr,2*n),"starting_sound":music,
                         "audio":row["id"]+f"/audio/som-{music:02x}","captions":lookup["comum"]+lookup[tag],"long_cards":long_art[tag]})
    b.add("roteiros","finais-salamander","Salamander · seleção e passos dos dois finais",
          {"branches":branches,**extra,"condition":{"primeiro":"(F0F5 & 1) e E30A diferente de zero","segundo":"demais valores"},
           "ship":ship["id"],"beam":track["id"],"hit":strike["id"],"scope":"Duas rotas, a nave comum, a sequência do traço até o impacto e as caixas de diálogo e os três programas de cartela usados nos finais, nos dois idiomas."},
          {"selection":msx_source(10,0x8f7f,21),"renderer":msx_source(10,0x9497,256),"initial_music":msx_source(10,0x8fe5,10)},
          role="scene.salamander.ending-program")
    b.finish()
if __name__=="__main__":run()

