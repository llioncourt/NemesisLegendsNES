"""Remonta os quatro tipos de moai e o campo de estátuas da terceira fase do primeiro Gradius."""
import sys
from collections import defaultdict
import numpy as np
from asset_rom import AssetBook, ROOT, corpus, msx_source
from asset_msx_scenes import Reads
from asset_tile_layers import assemble, tile_image


def run():
    r=next(q for q in corpus() if q["platform"]=="MSX" and q["game"]=="gradius")
    book=AssetBook(r,"moais")
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius/tools"))
    import graficos as g
    rom=Reads(book.raw);rom.reset();vr=g.caracteres_de_la_fase(rom,3);graphics=rom.ranges()
    read=lambda a:g.lee(rom,1,a)
    word=lambda a:g.lee_palabra(rom,1,a)
    def data(a,count):return bytes(read(a+i) for i in range(count))
    def operand(a,op):
        assert read(a)==op
        return word(a+1)
    script_table=operand(0x62dc,0x21);start=word(script_table+6)
    ptr=start
    events=[]
    while word(ptr)!=65535:
        trigger=word(ptr);flag=read(ptr+2);typ=3+(flag>>6);y=flag&31
        events.append({"file_offset":msx_source(1,ptr,3)["file_offset"],"distance":trigger,"row":y,"type":typ,"flag":flag})
        ptr+=3
    assert len({e["type"] for e in events})==4
    table=operand(0x61f7,0x21);size_table=operand(0x6230,0x21)
    strip_table=operand(0x625a,0x11);strips=operand(0x626a,0x11)
    destroyed=operand(0x60d6,0x21);gun=operand(0x609f,0x21)
    def pose(t,which):
        if which=="destruido":shift,sel=data(destroyed+2*t,2)
        else:sel=(t-1)*2+int(which=="aberto");shift=0
        h,w,xy=data(size_table+3*sel,3);a=word(table+2*sel);foot,kind=data(strip_table+2*sel,2)
        off_y=shift//8
        parts=[((xy&127)//8,off_y+(xy>>7),np.frombuffer(data(a,w*h),np.uint8).reshape(h,w)),
               (0,off_y+foot//8,np.frombuffer(data(strips+10*kind,10),np.uint8).reshape(1,10))]
        cells,origin=assemble(parts)
        src={"shape_pointer":msx_source(1,table+2*sel,2),"rectangle":msx_source(1,a,h*w),"rectangle_layout":msx_source(1,size_table+3*sel,3),
             "strip_selector":msx_source(1,strip_table+2*sel,2),"strip":msx_source(1,strips+10*kind,10),"graphics":graphics,
             "gun_vector":msx_source(1,gun+2*t,2),"damage_state":msx_source(1,destroyed+2*t,2)}
        return cells,origin,parts,src
    groups=defaultdict(list)
    for e in events:groups[e["type"],e["row"]].append(e)
    boundary=g.lee_palabra(rom,0,0x4499+6*3+4);last=operand(0x6e04,0x21)
    assert boundary==415 and last==431 and max(e["distance"] for e in events)<boundary
    sky=np.array([g.columna_de_estrellas(rom,d) for d in range(last+1)],np.uint8).T
    panels={}
    for (typ,y),occ in sorted(groups.items()):
        for which in ("fechado","aberto","destruido"):
            cells,(left,top),parts,src=pose(typ,which)
            img=tile_image(vr,cells,top+y,g.PALETA,True)
            dy,dx=data(gun+2*typ,2)
            key=f"moai-{typ}-linha-{y:02d}-{which}"
            e=book.add("inimigos",key,f"Moai {typ-2} · linha {y} · {which}",img,
                 {**src,"occurrences":occ,"spawn_table":msx_source(1,start,ptr-start+2),"selector_file":msx_source(1,0x6104,9)},
                 role="enemy.moai."+which,detail={"type":typ,"state":which,"tile_origin_relative":[left,top],"stage_row":y,
                 "tiles":cells.tolist(),"shot_type":14,"shot_origin_relative_xy":[(dx^128)-128,(dy^128)-128],
                 "scope":"retângulo da estátua e faixa de dez tiles copiados pelo cartucho, antes do recorte da tela"})
            if which=="fechado":
                panels[typ,y]=e["id"]
                for event in occ:
                    for xoff,yoff,chunk in parts:
                        h,w=chunk.shape;yy=y+yoff;xx=event["distance"]+xoff
                        if yy<sky.shape[0]:
                            n=min(h,sky.shape[0]-yy)
                            sky[yy:yy+n,xx:xx+w]=chunk[:n]
    for e in events:e["closed_asset"]=panels[e["type"],e["row"]]
    src={"script_table_word":msx_source(1,script_table+6,2),"script":msx_source(1,start,ptr-start+2),
         "first_scroll_limit":msx_source(0,0x4499+6*3+4,2),"second_scroll_limit":msx_source(1,0x6e04,3),"graphics":graphics,
         "entering_x_file":msx_source(1,0x62ce,5),"star_rows":msx_source(0,0x478e,32),"new_column_records":"objetos da rotina 0x62D9, H na borda direita"}
    model={"stage":3,"width_tiles":sky.shape[1],"height_tiles":sky.shape[0],"distance_of_first_column":0,
           "stop_distances":[boundary,last],"objects":events,"tiles":sky.tolist(),
           "scope":"panorama da fase com as estátuas em repouso. O céu usa uma das fases de brilho das estrelas e os chefes móveis têm fichas próprias."}
    info=book.add("mapas","fase-03-moais","Fase 3 · campo de moais em repouso",model,src,role="stage.moai.layout")
    image=tile_image(vr,sky,0,g.PALETA).convert("RGB")
    book.add("cenarios","fase-03-moais","Fase 3 · panorama do campo de moais",image,{**src,"model":info["id"]},role="stage.moai.map",
             detail={"pixels":list(image.size),"statues":len(events),"scope":model["scope"]})
    book.finish()

if __name__=="__main__":run()

