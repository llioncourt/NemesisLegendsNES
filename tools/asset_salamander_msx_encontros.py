"""Atores das duas listas de encontros de Salamander MSX. Leitura do Z80 e das matrizes do cartucho."""
import sys
from collections import defaultdict
import numpy as np
from asset_rom import AssetBook,ROOT,corpus,msx_source,read,signed,tms_pose,sprite16
from asset_tile_layers import tile_image
from asset_animations import animate
from asset_msx_scenes import Reads


def run():
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="salamander")
    compan=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius2")
    b=AssetBook(row,"encontros");raw=b.raw
    sys.path.insert(0,str(ROOT/"vendor/msx-salamander/tools"))
    import bloques as B,vram as V,dibuja as D
    assert B.ROM==raw
    recorded=Reads(raw);recorded.reset();B.ROM=recorded
    neighbour=V.ram_del_vecino;V.ram_del_vecino=lambda:neighbour(str(ROOT/compan["rom"]))
    off=lambda k,a:8192*k+(a&8191)
    by=lambda k,a:raw[off(k,a)]
    wd=lambda k,a:int.from_bytes(raw[off(k,a):off(k,a)+2],"little")
    def check(k,a,code):
        z=bytes.fromhex(code);assert raw[off(k,a):off(k,a)+len(z)]==z,(k,hex(a))
    def movie(slug,name,items,wait,source):
        periods=[round((i+1)*wait*1000/60)-round(i*wait*1000/60) for i in range(len(items))]
        art,origin=animate(items,periods,True)
        return b.add("animacoes",slug,name,art,{"frame_assets":[i["id"] for i in items],"native":source},extension="png",
              role="enemy.encounter.animation",detail={"origin":origin,"rate_hz":60,"ticks_per_frame":[wait]*len(items),"loop":True})
    check(1,0x61bd,"11 a1 90 dd 7e 32 cd 21 4e");check(1,0x6591,"3a 03 e2 a0 c0 dd 7e 26 3c b9")
    check(1,0x66a6,"ed a0 7e e6 0f 12");table=wd(1,0x61be)
    for stage in range(1,8):
        entries=defaultdict(list)
        for tab in (0x85d1,0x85df):
            ptr=wd(14,tab+2*stage)
            while wd(14,ptr)!=65535:
                v=by(14,ptr+2);t=v&63
                entries[t].append({"pointer_file":off(14,tab+2*stage),"entry_file":off(14,ptr),"scroll":wd(14,ptr)&1023,"native_flags":v>>6,
                                   "position_flags":by(14,ptr+1)>>2,"cross":by(14,ptr+3)})
                ptr+=4
        if not entries:continue
        recorded.reset();sprites=V.sprites_de_la_fase(stage);sg=recorded.ranges()
        if stage==7:
            sg["companion_rom"]={"id":compan["id"],"sha256":compan["sha256"],"copy_list":msx_source(0,0x5bfe,60),
                "ranges":[msx_source(7+(wd(0,0x5bff+3*i)-0x6000)//8192,wd(0,0x5bff+3*i),by(0,0x5bfe+3*i)) for i in range(20)]}
        if any(t in entries for t in (3,0xc,0x1b,0x20)):
            recorded.reset();terrain=V.de_la_fase(stage);tg=recorded.ranges()
        for t,places in entries.items():
            desc=0x6c5d+7*t;pat=by(1,desc+4);ink=by(1,desc+5)&15;init=wd(1,0x66c1+2*(t-1));upd=wd(1,0x68f1+2*(t-1))
            slug=f"fase-{stage}-tipo-{t:02x}";src={"descriptor":msx_source(1,desc,7),"init_pointer":msx_source(1,0x66c1+2*(t-1),2),
                    "frame_pointer":msx_source(1,0x68f1+2*(t-1),2),"init_cpu":init,"frame_cpu":upd}
            actions=[];counter=0
            def spr(name,planes,proof):
                nonlocal counter
                image=tms_pose([(x,y,sprite16(sprites,pattern),col) for x,y,pattern,col in planes],D.PALETA)
                a=b.add("inimigos",slug+f"-sprite-{counter}",name,image,{**src,"graphics":sg,"selector":proof},role="enemy.encounter.sprite",
                        detail={"stage":stage,"actor":t,"planes_xy_pattern_colour":planes,"origin":[min(x[0] for x in planes),min(x[1] for x in planes)]})
                counter+=1
                return a
            def cycle(label,planes,delay,refs):
                pictures=[spr(label+f" · quadro {j+1}",p,refs) for j,p in enumerate(planes)]
                actions.append({"name":label,"poses":[v["id"] for v in pictures],"animation":movie(slug+f"-ciclo-{len(actions)}",label,pictures,delay,refs)["id"]})
            def shape(code,w,h,y,step,origin,proof):
                ptr=wd(14,table+2*code)
                mat=np.array([by(14,ptr+i) for i in range(w*h)],np.uint8).reshape(h,w)
                image=tile_image(terrain,mat,y,D.PALETA)
                return image,{"shape_pointer":msx_source(14,table+2*code,2),"matrix":msx_source(14,ptr,w*h),"graphics":tg,"selector":proof,
                         "screen_row":y,"shape":code,"tiles":mat.tolist(),"origin":origin,"step":step}
            if t in (3,0xc,0x1b,0x20):
                steps=[];proof=[]
                if t==3:
                    assert (init,upd)==(0xa103,0xa121);check(3,0xa163,"01 06 03 21");check(3,0xa12c,"21 54 a1")
                    shape_table=wd(3,0xa167);movement=wd(3,0xa12d);num=by(3,0xa164);wait=by(3,0xa165)+1
                    position=0
                    for k in range(num):
                        if k:position+=signed(by(3,movement+2*k))
                        size=by(3,movement+2*k+1);steps.append((by(3,shape_table+k),size,size,position))
                    check(1,0x61b6,"dd 7e 04 fe b8")
                    for obj in places:obj["visible_at_initial_y"]=obj["cross"]<by(1,0x61ba)
                    screenrows=sorted({obj["cross"]//8 for obj in places if obj["visible_at_initial_y"]})
                    proof=[msx_source(3,0xa121,51),msx_source(3,movement,2*num),msx_source(3,shape_table,num),msx_source(1,0x6591,26)]
                else:
                    if t==0xc:
                        assert wd(1,init+4)==0xa715;bank,a=12,0xa72a
                    elif t==0x1b:bank,a=3,0xa299
                    else:bank,a=3,0xa3ff
                    check(bank,a,"dd 36");check(bank,a+4,"dd 36")
                    hw={by(bank,a+2):by(bank,a+3),by(bank,a+6):by(bank,a+7)}
                    steps=[(by(1,desc+6),hw[0x14],hw[0x13],0)];proof=[msx_source(bank,a,8)]
                    screenrows=list(range(22-hw[0x13]))
                groups={}
                for row0 in screenrows:
                    frames=[shape(code,w,h,row0+dy//8,i,[dy,dy],proof) for i,(code,w,h,dy) in enumerate(steps)]
                    key=tuple((im.size,im.tobytes()) for im,spec in frames)
                    if key in groups:
                        for item in groups[key]:item["details"]["initial_screen_rows"].append(row0)
                        continue
                    pics=[]
                    for im,spec in frames:
                        j=spec["step"];a=b.add("inimigos",slug+f"-linha-{row0:02d}-passo-{j}",f"Inimigo {t:02X} · desenho {spec['shape']:02X}",
                          im,{**src,**spec},role="enemy.encounter.tile",detail={"stage":stage,"actor":t,"origin":spec["origin"],"initial_screen_rows":[row0]})
                        pics.append(a)
                    groups[key]=pics
                    action={"name":"Ciclo de expansão" if t==3 else "Corpo no cenário","poses":[a["id"] for a in pics],"first_tile_row":row0}
                    if t==3:action["animation"]=movie(slug+f"-linha-{row0:02d}","Ciclo de expansão e contração",pics,wait,proof)["id"]
                    actions.append(action)
            elif t==0x16:
                assert wd(1,init+4)==0xa804 and wd(1,upd+4)==0xa832
                check(12,0xa807,"dd 36 36 d0 dd 36 3a cc");check(1,0x6c42,"c6 10");check(1,0x6c4d,"c6 08")
                dy=by(1,0x6c43);dx=by(1,0x6c4e)
                planes=[(0,0,pat,ink),(dx,dy,by(12,0xa80a),by(12,0xa810)),(dx-by(1,0x6c59),dy,by(12,0xa80e),by(12,0xa810))]
                main=spr("Objeto que se parte · três sprites",planes,[msx_source(12,0xa804,22),msx_source(1,0x6c3f,36)])
                check(12,0xa85f,"3e 0f 0e 00 cd b5 65");child=by(12,0xa860);num=by(12,0xa84d);ofs=wd(12,0xa852);chdesc=0x6c5d+7*child
                points=[(signed(by(12,ofs+2*i+1)),signed(by(12,ofs+2*i))) for i in range(num,0,-1)]
                check(0,0x4f8e,"e6 03");base=wd(3,0xa2dd)
                actions.append({"name":"Antes de se partir","poses":[main["id"]]})
                birth=spr("Três fragmentos · posições de criação",[(x,y,by(1,chdesc+4),by(1,chdesc+5)&15) for x,y in points],
                          [msx_source(12,0xa84c,31),msx_source(12,ofs+2,2*num),msx_source(1,chdesc,7)])
                actions.append({"name":"Separação no impacto","poses":[birth["id"]],"child_offsets_xy":points,"child_actor":child})
                cycle("Rotação de um fragmento",[[(0,0,by(3,base+j),by(1,chdesc+5)&15)] for j in (3,2,1,0)],4,
                      [msx_source(12,0xa84c,31),msx_source(12,ofs+2,2*num),msx_source(3,base,4),msx_source(0,0x4f80,23)])
                actions[-1]["scope"]="Ciclo de quatro desenhos de cada projétil-filho."
                actions[-1]["child_actor"]=child;actions[-1]["child_offsets_xy"]=points
            elif t in (6,0xe,0x23):
                if t==6:
                    check(12,0xae05,"3a 03 e2 e6 0c c6 e0");first,mask=by(12,0xae0b),by(12,0xae09)
                    shapes=[(first+(k&mask),ink) for k in range(0,mask+1,4)];wait=4;proof=msx_source(12,0xae05,11)
                elif t==0xe:
                    assert upd==0x9387;check(2,upd,"3a 03 e2 e6 04 c6 50")
                    wait=by(2,0x938b);shapes=[(by(2,0x938d)+k,ink) for k in (0,wait)];proof=msx_source(2,upd,10)
                else:
                    assert upd==0x937d;check(2,upd,"dd 7e 31 ee 07");wait=1;shapes=[(pat,ink),(pat,ink^by(2,upd+4))];proof=msx_source(2,upd,10)
                cycle("Ciclo de movimento" if t!=0x23 else "Alternância de cor",[[(0,0,pattern,col)] for pattern,col in shapes],wait,[proof])
            elif t==0x1c:
                assert wd(1,init+4)==0xaaed;check(12,0xabf6,"3a 03 e2 e6 07 c0 dd 7e 30 ee 04")
                variants=defaultdict(list)
                for z in places:
                    side=bool(z["position_flags"]&1)
                    other=side if V.verticales(stage) else not side
                    initial=by(12,0xac0e if V.verticales(stage) else 0xab13) if other else pat
                    col=by(12,0xab02) if z["native_flags"] else ink
                    variants[initial,col].append(z["entry_file"])
                for (initial,col),members in variants.items():
                    cycle(f"Canhão · base {initial:02X} · cor {col}",[[(0,0,initial,col)],[(0,0,initial^by(12,0xac00),col)]],by(12,0xabfa)+1,
                          [msx_source(12,0xaaf9,34),msx_source(12,0xac05,10),msx_source(12,0xabf6,15)])
                    actions[-1]["member_files"]=members
            elif t==0x24:
                assert init==0x9e3c;check(2,0x9e49,"dd 36 30 58 3e 5c");check(2,0x9e58,"dd 7e 04 dd 77 34 dd 7e 06 dd 77 35")
                pieces=[(0,0,by(2,0x9e4c) if stage==by(2,0x9e44) else pat,ink),
                        (0,0,by(2,0x9e4e) if stage==by(2,0x9e44) else by(2,0x9e46),by(2,0x9e3f))]
                obj=spr("Objeto de duas cores · sprites sobrepostos",pieces,[msx_source(2,init,25),msx_source(2,0x9e58,13)])
                actions.append({"name":"Duas camadas","poses":[obj["id"]]})
            elif t==0x1f:
                assert upd==0xa3a3 and init==0xa385
                obj=spr("Emissor antes de soltar o objeto 31",[(0,0,pat,by(1,0x66b9))],[msx_source(1,0x66b0,10),msx_source(3,0xa3bb,42)])
                actions.append({"name":"Corpo do emissor","poses":[obj["id"]],"emitted_actor":by(3,0xa3dc)})
            assert actions,(stage,t)
            b.add("ondas",slug,f"Fase {stage} · ocorrências do objeto {t:02X}",{"stage":stage,"actor":t,"entries":places,"actions":actions},src,
                  role="enemy.encounter.schedule",detail={"stage":stage,"actor":t,"count":len(places)})
    b.finish()


if __name__=="__main__":run()

