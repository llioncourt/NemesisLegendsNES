"""Ligações das listas da última fase de Salamander. Formações, alterações de terreno, emissores e filhos."""
import sys
import numpy as np
from asset_rom import AssetBook,ROOT,corpus,read
from asset_nes_classic import compose
from asset_nes_boss_layers import palette_and_chr,tile_picture
from asset_animations import animate
from graphics import tiles_nes,palette_nes

def run(row):
    b=AssetBook(row,"ondas-finais");raw=b.raw;jp=row["region"]=="Japan";hz=50 if row["region"]=="Europe" else 60
    start=row["prg_start"];end=start+row["prg_size"]
    fixed=lambda a:end-16384+(a&16383)
    reg=(0xe5ba if jp else 0xe6b4)+5;bank=raw[fixed(reg)]&7
    off=lambda a:fixed(a) if a>=0xc000 else start+bank*16384+(a&16383)
    def by(a):return raw[off(a)]
    def w(a):return int.from_bytes(raw[off(a):off(a)+2],"little")
    def arg(a,op=0xb9):assert by(a)==op,(hex(a),hex(by(a)),op);return w(a+1)
    def imm(a,op=0xa9):assert by(a)==op,(hex(a),hex(by(a)),op);return by(a+1)
    def ref(a,n):return {"cpu":a,"file_offset":off(a),"length":n}
    def at(a,n):return raw[off(a):off(a)+n]
    dispatch=0xd269 if jp else 0xd595
    def st(t,i=1):return w(w(dispatch+t*2)+2*i)
    word=lambda p:int.from_bytes(raw[p:p+2],"little")
    wp=lambda a:start+65536+(a&16383)
    selector=(0xc065 if jp else 0xc2ad)+10;table=w(selector)
    stage_count=(word(wp(table))-table)//2;all_entries=[]
    for page in range(stage_count):
        p=wp(word(wp(table+2*page)))
        while raw[p]!=255:
            cmd=raw[p+1];tid=cmd&63;tid+=64 if tid else 0
            for i in range(1+(cmd>>6)):
                q=p+2+2*i;all_entries.append({"page":page,"page_pointer_file":wp(table+2*page),"command_file":p,"member_file":q,
                    "trigger":raw[p],"cross":raw[q],"flag":raw[q+1],"actor":tid})
            p+=4+2*(cmd>>6)
    patterns,pal,gfx=palette_and_chr(b,6);tiles=tiles_nes(patterns);rgb=palette_nes()
    refs={a["details"]["record"]:a for a in read(b.root/"index-bancos.json")["assets"] if a["category"]=="metasprites" and a["details"]["stage"]==6}
    getsect=lambda section:read(b.root/("index-"+section+".json"))["assets"]
    mouth=next(a for a in getsect("moais-fase-final") if a["role"]=="enemy.moai.mouth-and-ring")
    mo=read(ROOT/mouth["file"]);mx={(z["page"],z["member_file"]):z for z in mo["scenery_and_mobile"]};lastboss=getsect("chefe-final")
    cache={};animations={};manifest={}
    def pose(t,rec,flag,refs_):
        obj=refs[rec];q=obj["source"]["file_offset"];simple=rec<128 or (raw[q]==253 if jp else raw[q]>=128)
        def attr(f):
            if simple:return f|flag
            if not flag:return f
            return (f&252)|(((f&3)^1) if flag&8 else flag&3)
        body=[(y,tile,attr(fl),x) for y,tile,fl,x in obj["details"]["parts_y_tile_attr_x"]]
        image=compose(body,tiles,pal[16:],rgb);token=(t,rec,image.tobytes())
        if token not in cache:
            cache[token]=b.add("inimigos",f"ondas-finais-{t:02x}-f{rec:02x}-a{flag:02x}",f"Fase 6 · objeto {t:02X} · desenho {rec:02X}",image,
                {"selector":refs_,"record_asset":obj["id"],"graphics":gfx,"state_pointer":ref(w(dispatch+t*2)+2,2)},
                role="enemy.final-wave.pose",detail={"record":rec,"actor":t,"attribute":flag,"attributes_equivalent":[],"origin":[min(p[3] for p in body),min(p[0] for p in body)]})
        stored=cache[token]
        if flag not in stored["details"]["attributes_equivalent"]:stored["details"]["attributes_equivalent"].append(flag)
        return stored
    def cycle(t,slug,name,arr,nticks,src):
        ids=tuple(a["id"] for a in arr)
        if (slug,ids) not in animations:
            increments=[nticks]*len(arr);times=[round((j+1)*nticks*1000/hz)-round(j*nticks*1000/hz) for j in range(len(arr))]
            clip,anchor=animate(arr,times,True)
            animations[slug,ids]=b.add("animacoes",f"ondas-finais-{t:02x}-{slug}",name,clip,dict(selector=src,frame_assets=list(ids)),extension="png",
                            role="enemy.final-wave.animation",detail={"ticks_per_frame":increments,"rate_hz":hz,"origin":anchor,"stage":6})["id"]
        return animations[slug,ids]
    def ids(seq):return [a["id"] for a in seq]
    # Os dois voos usam o mesmo temporizador negativo e a mesma tabela de sete fichas.
    wing=arg(st(0x47,3),0x20);wing_table=arg(wing+26)
    assert imm(wing+16,0xc9)==7
    delay=imm(wing+5)+1
    for typ in (0x46,0x47):
        color_reader=arg(st(typ)+(20 if typ==0x46 else 0),0x20)
        increment=imm(color_reader+7)
        groups={}
        for col in (0,increment):
            frames=[pose(typ,q,col,[ref(wing,33),ref(wing_table,7),ref(color_reader,13)]) for q in at(wing_table,7)]
            groups[col]={"poses":ids(frames),"animation":cycle(typ,f"asas-cor-{col}",f"Voo do objeto {typ:02X}",frames,delay,ref(wing,33))}
        manifest[typ]={"by_attribute":groups,"attribute_flag":imm(color_reader+3,0x29),"name":"Voo de sete formas"}
    typ=0x68;init=st(typ);turn=arg(init+10,0x20);ink=imm(init+20);inks={}
    for col in (0,ink):
        rays=[]
        for angle in range(32):
            n=angle&imm(turn+20,0x29);base=imm(turn+12) if angle&imm(turn+8,0x29) else imm(turn)
            rec=base+(1+n//imm(turn+28,0xe9) if n else 0)
            rays.append(pose(typ,rec,col,[ref(turn,35),ref(init+10,15)])["id"])
        inks[col]=rays
    manifest[typ]={"name":"Inimigo que muda de rumo","by_angle_0_to_31":inks,"attribute_flag":imm(init+16,0x29)}
    typ=0x6c;init=st(typ);phase=st(typ,2);later=st(typ,4);rec=imm(init+5);ink=imm(init+10)
    assert by(phase+25)==0xfe and by(later+8)==0xfe and by(later+11)==0xfe
    phases=[pose(typ,k,col,[ref(init,19),ref(phase+11,19),ref(st(typ,3)+8,11),ref(later,18)]) for k,col in ((rec,ink),(rec+1,0),(rec,ink),(rec+2,ink))]
    manifest[typ]={"name":"Inimigo de quatro estados","state_order":ids(phases),"state_wait_base":imm(0xa572 if jp else 0xa3ac)}
    typ=0x71;em=st(typ,3);child=imm(em+28);assert child==0x72
    fire=st(child);current=st(child,2);refs_=ref(current,94);pt=arg(0xa6cb if jp else current+69)
    flick=[pose(child,rec,imm(fire),[ref(em,40),refs_,ref(pt,6)]) for rec in at(pt,6)]
    manifest[typ]={"name":"Emissor de uma série de objetos","child":child,"spawn_interval":imm(em+8),"stop_count":imm(em+19,0xc9),"child_forms":ids(flick),
        "state_indices":"0,1,2,3,4,5. O contador volta de 6 para 4 até concluir as reversões","ticks_per_selector":imm(fire+10)}
    typ=0x73;init=st(typ);q=0xa74f if jp else 0xa579
    assert at(q+11,6)==bytes.fromhex("29 03 c9 02 d0 03")
    # As duas comparações desconsideram a paleta 2. Os bits de flip continuam a avançar com o byte completo.
    vars_={}
    for attr in range(256):
        if attr&3==2:continue
        rawattr=attr&0xe3
        if rawattr not in vars_:vars_[rawattr]=pose(typ,imm(init+5),rawattr,[ref(init+5,43),ref(q,26)])["id"]
    manifest[typ]={"name":"Inimigo com alternância de cor","record":imm(init+5),"visible_attribute_mask":227,
        "drawable_by_attribute":vars_,"initial_attribute_by_slot_mod4":[0,1,0,3],"ticks_before_increment":imm(init+29),
        "selection":"Incrementa o atributo e pula o valor com os bits 0–1 iguais a 2. As inversões dependem da duração da vida do objeto."}
    typ=0x7a;init=st(typ);shid=0x7b
    child=st(shid);straight=imm(init+5);col=imm(init+20)
    launcher=[pose(typ,straight+i,col,[ref(init+5,25)]) for i in range(2)]
    firepc=0xa7de if jp else 0xa5ed
    assert imm(firepc)==shid
    bullet=pose(shid,imm(child),0,[ref(firepc,23),ref(child,17)])
    manifest[typ]={"name":"Lançador que dispara em leque","by_left_right":ids(launcher),"child":shid,"projectile":bullet["id"]}
    typ=0x7f;init=st(typ);sel=arg(init+5,0x20);other=0xa92b if jp else 0xa72f;startrec=imm(sel);col=imm(init+8)
    frames=[pose(typ,startrec+i,col,[ref(sel,22),ref(other,44)]) for i in range(6)]
    manifest[typ]={"name":"Objeto que quica nas paredes","poses_by_index":ids(frames),"rest_left_right":[0,5],"moving_left_right":[[1,2],[4,3]]}
    typ=0x54;ini=st(typ);update=st(typ,2);patchpc=0xe22c if jp else 0xe458
    colour=imm(update+49);tab=arg(0xe254 if jp else 0xe470);pattern=w(tab+10)
    assert colour==2
    src={"stage_selector":ref(tab+10,2),"tile_values":ref(pattern,8),"writer":ref(patchpc,162),"request":ref(update+38,27),"graphics":gfx}
    sides=[]
    for side in range(2):
        grid=np.array(list(at(pattern+4*side,4)),np.uint8).reshape(2,2)
        dark={}
        for attr in range(4):
            im=tile_picture(grid,np.full((2,2),attr,np.uint8),np.ones((2,2),bool),patterns,pal,False)
            dark[attr]=b.add("objetos-de-cenario",f"parede-final-lado-{side}-paleta-{attr}",f"Trecho da parede · lado {side+1} · paleta {attr}",im,src,
                role="stage.final-wall.patch",detail={"side":side,"attribute":attr,"tiles":grid.tolist(),"hardware_attribute_when_aligned":colour})["id"]
        sides.append(dark)
    manifest[typ]={"name":"Paredes que avançam na fuga","by_side_palette":sides,"palette_written_when_aligned":colour,"mirrored_child_flag_mask":16,
            "unaligned":"O PPU mantém os atributos do quadrante do mapa. Cada variante de cor especifica o índice da paleta."}
    for typ in (0x55,0x56,0x5c):manifest[typ]={"name":"Moai de cenário" if typ==0x56 else "Moai móvel","attack":mouth["id"]}
    manifest[0x66]={"name":"Núcleo e serpente","assets":[a["id"] for a in lastboss if a["role"] in ("boss.final.core-cycle","boss.final.serpent-orbit","boss.final.shot-cycle")]}
    for e in all_entries:
        t=e["actor"];flag=e["flag"];m=manifest[t]
        if t in (0x55,0x56,0x5c):e["drawings"]=mx[e["page"],e["member_file"]]["drawings"]
        elif t in (0x46,0x47):e["drawings"]=m["by_attribute"][int(bool(flag&m["attribute_flag"]))]
        elif t==0x68:e["drawings"]={"angle_selector":int(bool(flag&m["attribute_flag"])),"entry":m["by_angle_0_to_31"][int(bool(flag&m["attribute_flag"]))][8]}
        elif t==0x54:e["drawings"]={"branch":"lado pela velocidade horizontal","when_aligned":[sides[j][colour] for j in range(2)],"also_creates_opposite_wall":bool(flag&16)}
        else:e["drawing_model"]=f"{t:02x}"
    assert set(e["actor"] for e in all_entries)==set(manifest)
    b.add("ondas","fase-6-formacoes","Todas as entradas da sexta fase · desenhos e mecanismos",
        {"entries":all_entries,"actors":{f"{t:02x}":v for t,v in sorted(manifest.items())}},
        {"stage_pointer":ref(selector,2),"native_actor_table":ref(dispatch,256),"stage_mapper":ref(reg,1)},
        role="enemy.final-wave.schedule",group="6",detail={"stage":6,"placements":len(all_entries),"actor_types":len(manifest)})
    b.finish()
if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="NES" and r["game"]=="salamander" and (len(sys.argv)<2 or sys.argv[1] in r["id"]):run(r)

