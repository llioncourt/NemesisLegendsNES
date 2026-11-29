"""Os dois jatos da zona de fogo. Decodifica colunas verticais e escritas de atributos dos pacotes da fase 3."""
import sys
from collections import Counter
import numpy as np
from asset_rom import AssetBook,ROOT,corpus,read,signed
from asset_animations import animate
from asset_nes_boss_layers import palette_and_chr,tile_picture
from cartridge_terrain import Layout


def run(cart):
    b=AssetBook(cart,"erupcoes");raw=b.raw;start=cart["prg_start"];jp=cart["region"]=="Japan";hz=50 if cart["region"]=="Europe" else 60
    def fixed(a):return start+cart["prg_size"]-16384+(a&16383)
    mapper=(0xe5ba if jp else 0xe6b4)+2;bank=raw[fixed(mapper)]&7
    def off(a):return fixed(a) if a>=0xc000 else start+bank*16384+(a&16383)
    def w(a):return int.from_bytes(raw[off(a):off(a)+2],"little")
    def ins(a,opc):
        assert raw[off(a)]==opc,(hex(a),hex(opc));return w(a+1)
    def imm(a,opc):
        assert raw[off(a)]==opc,(hex(a),hex(opc));return raw[off(a+1)]
    def ref(a,n):return {"cpu":a,"file_offset":off(a),"length":n}
    dispatcher=0xd269 if jp else 0xd595;states=w(dispatcher+2*0x20);init=w(states+2);update=w(states+6)
    reader=ins(update+40,0x20);count=imm(update+57,0xc0);dur=ins(update+61,0xb9);tables=ins(reader+12,0xb9)
    assert count==23 and raw[off(update)+10:off(update)+14]==bytes.fromhex("a5 1a 4a 90")
    assert ins(reader+17,0xb9)==tables+1 and imm(reader+9,0x29)==2
    delay=list(raw[off(dur):off(dur)+count]);spawn_selector=(0xc065 if jp else 0xc2ad)+4;listptr=w(spawn_selector)
    wf=lambda a:start+65536+(a&16383)
    ww=lambda a:int.from_bytes(raw[wf(a):wf(a)+2],"little")
    place=[];layouts=Layout(cart,2);plane=layouts.render_page;forms=[[],[]]
    for page in range((ww(listptr)-listptr)//2):
        p=wf(ww(listptr+2*page))
        while raw[p]!=255:
            n=1+(raw[p+1]>>6)
            if raw[p+1]&63==0x20:
                for j in range(n):
                    q=p+2+2*j;y,flag=raw[q:q+2];side=(flag&2)//2
                    delta=imm(init+(9 if jp else 14) if side else init+(5 if jp else 10),0xa9)
                    source={"order_index_at_trigger":page,"trigger":raw[p],"cross":y,"flag":flag,"side":side,
                            "repeat_when_x_at_least":imm(update+71,0xc9) if flag&1 else None,
                            "page_pointer_file":wf(listptr+2*page),"command_file":p,"member_file":q}
                    source["anchor_tile_y_ppu"]=((y+signed(delta))&255)//8
                    forms[side].append(source);place.append(source)
            p+=2+2*n
    # O ponto de entrada da rotina de aparição fornece a coluna inicial. Todos os gatilhos estão alinhados a quatro tiles.
    spawn=0xdc33 if jp else 0xdf03;screen_x=imm(spawn+8,0xa9)
    assert all(e["trigger"]%32==0 for e in place) and screen_x==240
    patterns,palette,gfx=palette_and_chr(b,3)
    layouts_used=sorted({int(layouts.seq[e["order_index_at_trigger"]+1]) for e in place})
    native_maps=[plane(i) for i in layouts_used]
    for side in range(2):
        ptr=w(tables+side*2);commands=[];pool=set()
        for i in range(count):
            a=w(ptr+2*i);q=off(a);beg=q;cells=[];attrs=[]
            while raw[q]<254:
                n=raw[q];dy=signed(raw[q+1]);dx=signed(raw[q+2]);assert n
                cells.extend((dx,dy+j,raw[q+3+j],q+3+j) for j in range(n));q+=3+n
            if raw[q]==254:
                q+=1
                while raw[q]!=255:
                    dy,dx,v=raw[q:q+3];attrs.append((signed(dx),signed(dy),v,q+2));q+=3
            assert raw[q]==255
            pool.update((x,y) for x,y,_,_ in cells)
            commands.append({"native_index":i,"packet":ref(a,q-beg+1),"pointer_file":off(ptr+2*i),"tiles":cells,"attributes":attrs})
        xs,ys=zip(*pool);x0,x1=min(xs),max(xs)+1;y0,y1=min(ys),max(ys)+1
        # A escrita de restauração conserva a textura da borda. As duas páginas da zona revelam a mesma linha de apoio.
        final={(x,y):v for cmd in commands for x,y,v,file in cmd["tiles"]};occupied=[(x,y,t) for (x,y),t in final.items() if t]
        scores=Counter()
        for shift in range(native_maps[0][0].shape[0]):
            for tiles,_,_ in native_maps:
                for base_x in range(tiles.shape[1]):
                    n=sum(0<=shift+y<tiles.shape[0] and tiles[shift+y,(base_x+x)%32]==v for x,y,v in occupied)
                    scores[shift]=max(scores[shift],n)
        (row,agree),(_,runner)=scores.most_common(2);assert agree>runner and agree>=len(occupied)//2
        ay,={e["anchor_tile_y_ppu"] for e in forms[side]};ax=screen_x//8%4
        shape=(y1-y0,x1-x0);grid=np.zeros(shape,np.uint8);mask=np.zeros(shape,bool);attr=np.full(shape,255,np.uint8)
        # Somente células já escritas pelo efeito ficam opacas. As demais pertencem ao panorama original.
        for y in range(y0,y1):
            yy=row+y
            if 0<=yy<native_maps[0][0].shape[0]:
                options={int(n) for _,inks,_ in native_maps for n in inks[yy,:]}
                if len(options)==1:attr[y-y0,:]=options.pop()
        frames=[];label=("chão","teto")[side];slug=("chao","teto")[side]
        source={"stage_actor":ref(dispatcher+64,2),"entry_state":ref(init,26 if not jp else 21),"frame_selector":ref(update,94),
                "packet_writer":ref(reader,(0x92e0 if jp else 0x9294)-reader),"direction_table":ref(tables,4),"packet_table":ref(ptr,2*count),
                "stage_graphics":gfx,"base_page_provenance":[layouts.page_meta[i] for i in layouts_used],
                "map_background_row":row,"agreement_native_nonzero_tiles":int(agree),"next_best_row":int(runner)}
        for cmd in commands:
            for x,y,v,addr in cmd["tiles"]:
                grid[y-y0,x-x0]=v;mask[y-y0,x-x0]=True
            for x,y,v,addr in cmd["attributes"]:
                xx=(ax+x)//4*4-ax;yy=(ay+y)//4*4-ay
                for j in range(4):
                    for k in range(4):
                        if x0<=xx+k<x1 and y0<=yy+j<y1:attr[yy+j-y0,xx+k-x0]=(v>>(2*(k//2+2*(j//2))))&3
            assert np.all(attr[(grid!=0)&mask]<4)
            visible=np.where(attr<4,attr,0).astype(np.uint8);i=cmd["native_index"]
            art=tile_picture(grid,visible,mask,patterns,palette,True)
            frames.append(b.add("objetos-de-cenario",f"fase-3-erupcao-{slug}-{i:02d}",f"Erupção do {label} · escrita {i+1}",art,
                {"current_packet":cmd["packet"],"pointer_file":cmd["pointer_file"],"program_table":ref(ptr,2*count),"graphics":gfx},
                role="stage.fire-eruption.frame",detail={"origin":[8*x0,8*y0],"stage":3,"side":side,"index":i,
                "scope":"camada de tiles acumulada até a escrita indicada"}))
        # O último quadro pode terminar a erupção ou iniciar nova contagem. O APNG guarda uma reprodução da sequência.
        ticks=[2*t for t in delay[1:]]+[2];acc=0;ms=[]
        for tick in ticks:ms.append(round((acc+tick)*1000/hz)-round(acc*1000/hz));acc+=tick
        clip,origin=animate(frames,ms,False)
        animation=b.add("animacoes",f"fase-3-erupcao-{slug}",f"Fase 3 · erupção do {label}",clip,
              {**source,"frame_assets":[a["id"] for a in frames],"duration_table":ref(dur,count)},role="stage.fire-eruption.animation",extension="png",
              detail={"ticks_per_frame":ticks,"rate_hz":hz,"origin":origin,"stage":3,
                      "timing":"Com a fila da PPU disponível. A espera do último quadro é de exposição na exportação. O jogo também permite repetir conforme a posição e o parâmetro."})
        for e in forms[side]:e["animation"]=animation["id"]
        b.add("ondas",f"fase-3-programa-erupcao-{slug}",f"Programa de erupção do {label}",{"program":commands,"placements":forms[side],
              "tile_box_relative":[x0,y0,x1,y1],"ppu_alignment_mod4":[ax,ay%4],"map_row_anchor":row,"frames":[a["id"] for a in frames],"animation":animation["id"]},
              {**source,"spawn_horizontal":ref(spawn,13),"stage_list_selector":ref(spawn_selector,2),"waits":ref(dur,count)},
              role="stage.fire-eruption.program",detail={"stage":3,"side":side,"native_frames":count,"placements":len(forms[side])})
    b.finish()

if __name__=="__main__":
    for r in corpus():
        if r["game"]=="salamander" and r["platform"]=="NES" and (len(sys.argv)==1 or sys.argv[1] in r["id"]):run(r)

