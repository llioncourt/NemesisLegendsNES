"""Releitura independente do final dos dois ramos de Salamander MSX, com as cenas de cada NES."""
from collections import Counter
from functools import lru_cache
from html import escape
from pathlib import Path
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,read,dump,write

# RGB da representação MSX1 usada no catálogo, por índice de cor do TMS9918.
def run():
    rows=corpus();row=next(r for r in rows if r["platform"]=="MSX" and r["game"]=="salamander")
    src=base(row)/"AssetsROM"/row["id"];rom=(ROOT/row["rom"]).read_bytes();items=read(src/"index-finais-narrativos.json")["assets"]
    ix={z["id"]:z for z in items};end=read(ROOT/next(a["file"] for a in items if a["category"]=="roteiros"))
    def addr(a,upper=15):
        return 8192*((0,1,10,upper)[(a-0x4000)//8192])+(a&8191)
    def byte(a,upper=15):return rom[addr(a,upper)]
    def word(a,upper=15):return int.from_bytes(rom[addr(a,upper):addr(a,upper)+2],"little")
    def chunk(a,n,upper=15):return rom[addr(a,upper):addr(a,upper)+n]
    audit=Counter()
    def compressed(at,target,mem,upper):
        while True:
            command=byte(at,upper);at+=1
            if not command:return
            if command==128:target=word(at,upper);at+=2;continue
            if command>128:
                length=command-128;new=chunk(at,length,upper);at+=length
            else:length=command;new=bytes([byte(at,upper)])*length;at+=1
            for i,v in enumerate(new):mem[(target+i)&16383]=v
            target+=length
    def menu(v,m):
        thirds=[n*2048 for n in range(3) if m&(16<<n)];n=m&15;ptr=word(0xa4bf+2*n,9)
        while byte(ptr,9):
            offset=8*byte(ptr+2,9)
            for p in thirds:
                compressed(word(ptr,9),8192+p+offset,v,9);compressed(word(ptr+3,9),p+offset,v,9)
            ptr+=5
        for transpose,table in enumerate((0xa4cb,0xa4d7)):
            ptr=word(table+2*n,9)
            while byte(ptr,9):
                source,dest,flag=chunk(ptr,3,9);quantity=flag//64
                if not quantity:quantity=byte(ptr+3,9);ptr+=1
                ptr+=3
                for plane in (0,8192):
                    start=plane+thirds[0]+8*source
                    material=bytes(v[start:start+8*quantity])
                    for destthird in thirds:
                        for i,value in enumerate(material):
                            to=plane+destthird+8*dest+(i^7 if transpose else i)
                            v[to]=sum(((value>>k)&1)<<(7-k) for k in range(8)) if plane and not transpose else value
    def font(v,m):
        page=m//16*2048;dst=8192+page
        for p in (0xb9bf,0xb9d0):
            count=word(p+12,11);index=dst+byte(p+7,11)
            v[index:index+count]=chunk(word(p+1,11),count,11)
        compressed(word(0x8068),dst+word(0x8064),v,15)
        x=word(word(0x8072)+2*(m%16));count=byte(x);x+=1
        for k in range(count):
            idx,n,index=chunk(x+3*k,3);start=dst+8*index;pt=word(word(0x807d)+2*idx)
            v[start:start+8*n]=chunk(pt,8*n)
        start=page+word(0x80a7);n=word(0x80af);v[start:start+n]=bytes([byte(0x80b2)])*n
    initial=bytearray(16384);menu(initial,0x36);font(initial,0x21)
    world=initial.copy();menu(world,0x33)
    villain=initial.copy();menu(villain,0x35);font(villain,0x21)
    allfont=initial.copy()
    for m in (1,17,33):font(allfont,m)
    face=bytearray(16384);menu(face,0x32)
    import sys
    sys.path.insert(0,str(ROOT/"vendor/msx-salamander/tools"));from dibuja import PALETA
    def compare_png(file,screen,buffer,origin=0):
        screen=np.asarray(screen,np.uint8);yy,xx=np.indices((screen.shape[0]*8,screen.shape[1]*8))
        offsets=(((yy+origin)//64)%3)*2048+8*screen[yy//8,xx//8].astype(int)+(yy&7)
        bytes_=np.frombuffer(buffer,np.uint8);bits=(bytes_[8192+offsets]>>(7-xx%8))&1
        colours=bytes_[offsets];indices=np.where(bits,colours//16,colours%16)
        rgb=np.array(PALETA,dtype=np.uint8)[indices]
        with Image.open(ROOT/file) as f:
            assert np.array_equal(rgb,np.asarray(f.convert("RGB"))),file
        audit["png_with_independently_read_pixels"]+=1
    count_names=lambda:np.zeros((24,32),np.uint8)
    def rect(dest,info,w,h,names):
        y,x=divmod(dest-0x3800,32)
        names[y:y+h,x:x+w]=np.frombuffer(chunk(info,w*h),np.uint8).reshape(h,w)
    art=count_names();rect(word(0x9023),word(0x9020),byte(0x9026),byte(0x9027),art)
    base_png=ix[end["ship"]]
    compare_png(base_png["file"],art,initial)
    assert np.array_equal(art,base_png["details"]["native_nametable"])
    base_thumb=art.copy()
    for i,frame in enumerate(ix[end["beam"]]["source"]["frames"]):
        target=word(0x9150)+word(0x9176)*i
        assert target<=word(0x9170)
        rect(target,word(0x9161),byte(0x9167),byte(0x9168),base_thumb)
        compare_png(ix[frame]["file"],base_thumb,initial)
        with Image.open(ROOT/ix[frame]["file"]) as still,Image.open(ROOT/ix[end["beam"]]["file"]) as anim:
            anim.seek(i);assert still.convert("RGB").tobytes()==anim.convert("RGB").tobytes()
        audit["beam_steps"]+=1
    rect(word(0x9191),word(0x918e),byte(0x9194),byte(0x9195),base_thumb:=art.copy())
    compare_png(ix[end["hit"]]["file"],base_thumb,initial)
    @lru_cache(maxsize=None)
    def pages(script,table,name,short):
        pc=word(table+2*script);start=(word(0x9113) if script==21 else word(0x9018)) if short else {0:word(0x9059),1:word(0x91e7),5:word(0x9244)}[script]
        origin=start-0x3800;line=origin;cursor=origin+byte(pc);pc+=1;nm=count_names();result=[];caller=None
        while True:
            op=byte(pc);pc+=1
            if op==255:
                result.append(nm);return result
            if op in (253,254):
                if op==253:result.append(nm);nm=count_names();line=origin
                else:line+=word(0x94f8 if short else 0x94fd)
                cursor=line+byte(pc);pc+=1;continue
            if op==252:
                if caller is None:caller=pc;pc=name;cursor+=byte(pc);pc+=1
                else:pc=caller;caller=None
                op=byte(pc);pc+=1
            nm.reshape(-1)[cursor]=op;cursor+=1
    refs={}
    for branch,expected in zip(end["branches"],(15,19)):
        offset=branch["cpu_table"]["file_offset"]
        assert [int.from_bytes(rom[i:i+2],"little") for i in range(offset,offset+2*expected,2)]==branch["handler_cpu_by_step"]
        assert (ROOT/(str(src.relative_to(ROOT))+"/audio/som-"+format(branch["starting_sound"],"02x")+".wav")).is_file()
        audit["native_branch_steps"]+=expected
        for s in branch["captions"]:
            language=s["language"];i=s["id"];which=s["name_branch_cpu"]
            names=pages(i,word(0x9452 if language=="ja" else 0x9457),which,True);assert len(names)==len(s["page_art"])
            for j,key in enumerate(s["page_art"]):
                if key in refs:continue
                refs[key]=1;asset=ix[key]
                assert np.array_equal(names[j][16:],asset["details"]["native_name_tiles"])
                compare_png(asset["file"],names[j][16:],initial,128);audit["dialogue_pages"]+=1
                text=Path(str(src)+"/textos/"+asset["source"]["cue"].split("/")[-1]+".txt");assert text.is_file()
                if s["composed_scene"]:
                    view=art.copy();view[16:]=names[j][16:];compare_png(ix[s["composed_scene"][j]]["file"],view,initial)
        for k in branch["long_cards"]:
            a=ix[k];i=a["details"]["index"];lang=a["details"]["language"]
            grid=pages(i,word(0x9462 if lang=="ja" else 0x9467),None,False)[0]
            assert np.array_equal(grid,a["details"]["native_nametable"])
            compare_png(a["file"],grid,{0:world,1:villain,5:allfont}[i]);audit["native_card_scripts_by_language"]+=1
    for batch in end["reveals"]:
        ani=ix[batch];which=batch.split("/")[-1];vill="retrato" in which
        original=villain if vill else face
        grid=pages(1,word(0x9462),None,False)[0] if vill else count_names()
        if not vill:rect(word(0x90f4),word(0x90f7),byte(0x90fa),byte(0x90fb),grid)
        start=word(0x91e1 if vill else 0x90ee);count=byte(0x91df if vill else 0x90ec);repeats=byte(0x91dd if vill else 0x90e9)
        for i,k in enumerate(ani["source"]["frames"]):
            v=original.copy()
            for block in range(repeats):
                for pos in range(count):
                    for line in range(8):
                        d=start+2048*block+8*pos+line
                        v[d]=original[start+8*pos+line] if line<i else 0
            compare_png(ix[k]["file"],grid,v);audit["colour_reveal_frames"]+=1
    for entry,mode in zip(end["scroll_variants"],((0,),(1,),(0,1))):
        program=ix[entry["program"]];surface=np.zeros((16,96),np.uint8)
        for table in mode:
            srcpc,destpc=((0x92d7,0x92da),(0x92bd,0x92c0))[table];p=word(srcpc);target=word(destpc)-word(0x92f9)
            w=word(0x92c6);h=byte(0x92c3)
            for k in range(h):
                row_,col=divmod(target+k*(w+byte(0x92cc)),96);surface[row_,col:col+w]=list(chunk(p+k*w,w))
        for k,s in enumerate(program["details"]["viewport_by_offset"]):
            col=byte(0x92f6)-k;assert bytes.fromhex(s)==surface[:,col:col+32].tobytes();audit["scroll_offsets"]+=1
        # As 32 entradas chegam à SAT na ordem da ROM. O TMS9918 escolhe as quatro primeiras de cada linha.
        with Image.open(ROOT/ix[entry["program"]]["file"]) as film:
            ticks=0;camera=0
            desired=ix[entry["composite"]]["details"]["offset"]
            while camera<desired:
                ticks+=program["details"]["ticks_per_offset"][camera];camera+=1
            elapsed=0
            for frame_index in range(film.n_frames):
                film.seek(frame_index);elapsed+=film.info["duration"]
                if elapsed>round(ticks*1000/60):break
            still=film.convert("RGB");pixels=still.load()
            count=byte(0x9341);data=word(0x933e);entries=chunk(data,2*count)
            ys=[(v+1)%256 for v in entries[::2]];xs=entries[1::2]
            paint=tuple(PALETA[byte(word(0x931f)+ticks%(byte(0x931d)+1))]);step=byte(0x932a)
            for line in range(still.height):
                in_range=[i for i,y in enumerate(ys) if (line-y)%256<16]
                for i in in_range[:4]:
                    if line==ys[i]:pixels[(xs[i]-ticks*step)%256,line]=paint
            with Image.open(ROOT/ix[entry["composite"]]["file"]) as screen:
                assert screen.convert("RGB").tobytes()==still.tobytes()
            audit["star_composites_with_hardware_line_limit"]+=1
    names=count_names();packet=word(0x9130);pos=word(packet)-0x3800;packet+=2
    while byte(packet)!=255:
        if byte(packet)==254:packet+=1;pos=word(packet)-0x3800;packet+=2
        else:names.reshape(-1)[pos]=byte(packet);packet+=1;pos+=1
    compare_png(ix[end["last_card"]]["file"],names,allfont)
    out=ROOT/"Comparacao";dump(out/"verificacao-finais-salamander.json",{"rom":row["id"],"sha256":row["sha256"],"verified":dict(audit)})
    def fig(a,label):
        return '<figure><a href="../'+escape(a["file"])+'"><img loading="lazy" alt="'+escape(label)+'" src="../'+escape(a["file"])+'"></a><figcaption>'+escape(label)+'</figcaption></figure>'
    parts=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Os finais de Salamander</title><style>body{background:#10151d;color:#ecf0f5;font:16px system-ui;max-width:1120px;margin:36px auto;padding:0 20px}h2{margin-top:2.3em}a{color:#9edcff}img{display:block;width:100%;image-rendering:pixelated;background:black}figure{margin:0}figcaption{padding:6px 0 16px}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}audio{max-width:100%}summary{cursor:pointer}</style><a href="assets-da-rom.html">Inventário</a><h1>Os finais de Salamander</h1><p>Os dois roteiros do MSX começam com a mesma nave e o diálogo sobre os explosivos. O bit 0 de $F0F5 e o valor de $E30A escolhem o próximo trecho. O primeiro usa 15 passos e o segundo, 19.</p>']
    parts.append('<section>'+fig(base_png,"Nave comum aos dois finais")+fig(ix[end["beam"]],"Traço • 11 posições")+fig(ix[end["hit"]],"Impacto")+'</section>')
    titles={"primeiro":"Primeiro final","segundo":"Segundo final"}
    for branch in end["branches"]:
        parts.append("<h2>"+titles[branch["id"]]+"</h2>")
        sound=str(src.relative_to(ROOT).as_posix())+"/audio/som-"+format(branch["starting_sound"],"02x")+".wav"
        parts.append('<p>Comando de música $'+format(branch["starting_sound"],"02X")+'</p><audio controls preload="none" src="../'+sound+'"></audio>')
        parts.append('<section>')
        for k in branch["long_cards"]:
            a=ix[k];order=a["details"]["index"];lang=a["details"]["language"]
            if order==5 or lang=="ja":parts.append(fig(a,{0:"Zelos Force",1:"Retrato",5:"Profecia"}[order]+ (" · "+lang.upper() if order==5 else "")))
        for k in ([end["reveals"][0]] if branch["id"]=="primeiro" else [end["reveals"][1]]):parts.append(fig(ix[k],"Retrato • revelação pelas oito linhas de cada tile"))
        if branch["id"]=="primeiro":
            for e in end["scroll_variants"]:parts.append(fig(ix[e["program"]],"Rolagem das naves • "+e["selector"]))
            parts.append(fig(ix[end["scroll_variants"][-1]["composite"]],"As duas naves e o campo de estrelas"))
        parts.append('</section><details><summary>Diálogos em japonês e inglês</summary><section>')
        for caption in branch["captions"]:
            for k in caption["page_art"]:
                a=ix[k];label=a["name"]
                if caption["name_branch_cpu"]:label+=" · nome $"+format(caption["name_branch_cpu"],"04X")
                parts.append(fig(a,label))
        parts.append("</section></details>")
    parts.append('<h2>Cartela comum</h2><section>'+fig(ix[end["last_card"]],"THE END")+'</section><h2>O planeta no encerramento do NES</h2><p>As quatro ROMs do NES desenham o planeta verde sobre estrelas. No MSX, a cartela do primeiro final mostra Zelos Force em vermelho, com um anel e duas esferas. A correspondência cobre o motivo visual e a sua posição no encerramento. A identidade do planeta do NES segue aberta.</p><section>')
    for n in rows:
        if n["game"]=="salamander" and n["platform"]=="NES":
            for a in read(base(n)/"AssetsROM"/n["id"]/"index-encerramento.json")["assets"]:
                if a["role"]=="scene.ending.background":parts.append(fig(a,n["name"]+" · "+("planeta" if a["id"].endswith("cenario") else "cartela Konami")))
    parts.append('</section><p><a href="../'+next(a["file"] for a in items if a["category"]=="roteiros")+'">Roteiros, ramificações e referências a cada imagem</a> · <a href="verificacao-finais-salamander.json">Conferência a partir da ROM</a></p></html>')
    write(out/"finais-salamander-msx.html","".join(parts));print("Finais de Salamander",dict(audit))
if __name__=="__main__":run()

