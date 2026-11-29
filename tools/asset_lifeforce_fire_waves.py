"""Todos os membros da fase de fogo. Liga cada comando a seu desenhador, aos filhos ou à ficha vazia do cartucho."""
import sys
from collections import defaultdict
from PIL import Image
from asset_rom import AssetBook,ROOT,corpus,read
from asset_nes_boss_layers import palette_and_chr
from asset_nes_classic import compose
from graphics import tiles_nes,palette_nes


def run(row):
    b=AssetBook(row,"ondas-de-fogo");rom=b.raw;jp=row["region"]=="Japan";s=row["prg_start"];end=s+row["prg_size"]
    fixed=lambda a:end-16384+(a&16383)
    bank=rom[fixed((0xe5ba if jp else 0xe6b4)+2)]&7
    off=lambda a:fixed(a) if a>=0xc000 else s+16384*bank+(a&16383)
    def byte(a):return rom[off(a)]
    def word(a):return int.from_bytes(rom[off(a):off(a)+2],"little")
    def operand(a,op):assert byte(a)==op,(hex(a),hex(byte(a)),hex(op));return word(a+1)
    def imm(a,op=0xa9):assert byte(a)==op,(hex(a),hex(byte(a)));return byte(a+1)
    def ref(a,n):return dict(cpu=a,file_offset=off(a),length=n)
    tab=0xd269 if jp else 0xd595
    def state(t,i=1):return word(word(tab+2*t)+2*i)
    def sect(name):return read(b.root/("index-"+name+".json"))["assets"]
    art={a["details"]["record"]:a for a in sect("bancos") if a["category"]=="metasprites" and a["details"]["stage"]==3}
    patterns,pal,gsrc=palette_and_chr(b,3);tiles=tiles_nes(patterns);rgb=palette_nes()
    known={};model={};obj={}
    zero=art[2]["source"]["file_offset"]-8;assert rom[zero:zero+8]==bytes(8)
    def pose(t,k,col,where):
        key=(t,k,col)
        if key not in known:
            if k in (0,1):
                parts=[];image=Image.new("RGBA",(1,1));origin=[0,0];record=dict(file_offset=zero+4*k,length=4);meta=""
            else:
                a=art[k];record=a["source"];marker=rom[record["file_offset"]]
                simple=k<128 or (marker==253 if jp else marker>=128)
                def ink(n):
                    if simple:return n|col
                    if not col:return n
                    return (n&252)|(((n&3)^1) if col&8 else col&3)
                parts=[(y,q,ink(f),x) for y,q,f,x in a["details"]["parts_y_tile_attr_x"]]
                image=compose(parts,tiles,pal[16:],rgb);origin=[min(p[3] for p in parts),min(p[0] for p in parts)];meta=a["id"]
            asset=b.add("inimigos",f"fogo-{t:02x}-f{k:02x}-a{col:02x}",f"Fase 3 · objeto {t:02X} · ficha {k:02X}"+(" · invisível" if not parts else ""),
                        image,{"states":where,"record":record,"metasprite_asset":meta,"stage_graphics":gsrc},
                        role="enemy.fire-wave.pose" if parts else "enemy.fire-wave.invisible-record",
                        detail={"stage":3,"actor":t,"record":k,"object_attribute":col,"origin":origin,"parts":parts})
            known[key]=asset["id"];obj[asset["id"]]=(image,origin)
        return known[key]
    animation_proc=operand(state(0,2)+20,0x20)
    def generic(t,col):
        group=byte(operand(animation_proc+16,0xb9)+t);n=byte(operand(animation_proc+23,0xd9)+group)
        if jp:
            pointer=operand(animation_proc+44,0xb9)+2*group;seq=word(pointer);timer=operand(animation_proc+64,0xb9)
        else:
            seq=operand(animation_proc+55,0xb9)+byte(operand(animation_proc+47,0xb9)+group);timer=operand(animation_proc+41,0xb9)
        refs=[ref(animation_proc,71 if jp else 61),ref(seq,n)]
        return {"frames":[pose(t,byte(seq+i),col,refs) for i in range(n)],"ticks_per_frame":byte(timer+group)+1,"sequence":ref(seq,n)}
    t=0;ini=state(t);cur=state(t,2);draw=imm(cur+30)
    model[t]={"name":"Cápsula com seleção por parâmetro","hidden":pose(t,draw,0,[ref(cur+20,16)]),"colours":{c:generic(t,c) for c in (imm(ini+4),imm(ini+8))},
              "invisible_when":imm(cur+26,0xc9),"flash_when":imm(cur+3,0xc9)}
    t=8;ini=state(t);dead=state(t,5);conversion=operand(dead,0x20)
    assert imm(conversion)==0
    model[t]={"name":"Portador invisível de cápsula","initial":pose(t,imm(ini+10),0,[ref(ini,18)]),"on_hit_changes_into":0,"conversion":ref(conversion,14)}
    t=0x3f;ini=state(t);cur=state(t,2);col=imm(ini);hit=state(t,3)
    hurt=[imm(cur+23),imm(hit+16,0xc9),imm(hit+35)]
    generic0=generic(t,col);extra=[pose(t,k,col,[ref(cur,44),ref(hit,50)]) for k in hurt]
    fac=state(t,4);add=imm(fac+26,0x69);wounded=[pose(t,art_id+add,col,[ref(fac,37)]) for art_id in [byte(generic0["sequence"]["cpu"]+j) for j in range(3)]]
    model[t]={"name":"Inimigo que alterna três desenhos de voo","initial":pose(t,imm(ini+73),col,[ref(ini,95)]),"flight":generic0,"ordinary_damage":extra,
              "transformed_frames":wounded,"parameter_gate":ref(ini+10,24),"damage_condition":ref(cur+6,22)}
    t=0x31;ini=state(t);cur=state(t,2);select=operand(cur,0x20);start=imm(select+31,0x69);n=imm(select+21,0xc9)
    model[t]={"name":"Disparo que muda de velocidade","loop":[pose(t,start+i,imm(ini),[ref(select,39)]) for i in range(n)],
              "ticks":imm(select+6,0xc9),"first_index":1}
    t=0x32;ini=state(t);cur=state(t,2);tab32=operand(cur+35,0xb9)
    model[t]={"name":"Inimigo que acelera para um lado","by_motion":[[pose(t,byte(tab32+i)+j,imm(ini),[ref(cur,45),ref(tab32,6)]) for j in (0,1)] for i in range(6)],
              "phase_source":"bit 2 de $1A","parameter_selects_velocity":ref(ini+15,25)}
    t=0x30;ini=state(t);cur=state(t,2);selector=operand(cur+22,0xb9);child=operand(cur+80,0xb9)
    model[t]={"name":"Emissor nas duas paredes","frames_by_side":[[pose(t,byte(selector+3*i+j),imm(ini),[ref(cur+10,32),ref(selector,6)]) for j in range(3)] for i in range(2)],
              "child_by_parameter_bits_1_2":[byte(child+j) for j in range(3)],"emitter_code":ref(cur+46,73),
              "time_before_first_emission":imm(ini+5),"interval_following":imm(cur+58),"selector_delay":imm(cur+38)}
    t=0x38;ini=state(t);cur=state(t,3);placement=operand(cur+149,0x20);sel=operand(placement,0x20)
    count=imm(state(t,2)+104,0xc9);first=imm(sel+23,0x69);phase=imm(sel+16,0x69);mask=imm(sel+18,0x29)
    xv=operand(placement+10,0xb9);yv=operand(placement+15,0xb9)
    segrec=imm(sel+27,0xa0);tailrec=imm(sel+33,0xa0);attr=imm(ini)
    def delta(addr,i):return ((byte(addr+i)+128)&255)-128
    segments=[]
    for angle in range(mask+1):
        record=first+(((angle+phase)&mask)//4);pieces=[]
        back=(angle+16)&mask;sx,sy=delta(xv,back),delta(yv,back)
        for i in range(count):
            k=record if i==0 else tailrec if i==count-1 else segrec
            key=pose(t,k,attr,[ref(sel,40),ref(placement,37)])
            pieces.append((key,i*sx,i*sy))
        imglist=[(obj[key][0],x+obj[key][1][0],y+obj[key][1][1]) for key,x,y in pieces]
        lo_x=min(x for im,x,y in imglist);lo_y=min(y for im,x,y in imglist)
        width=max(x+im.width for im,x,y in imglist)-lo_x;height=max(y+im.height for im,x,y in imglist)-lo_y
        pic=Image.new("RGBA",(width,height))
        for im,x,y in reversed(imglist):pic.alpha_composite(im,(x-lo_x,y-lo_y))
        composite=b.add("inimigos",f"fase-3-serpente-reta-{angle:02d}",f"Serpente de fogo · direção {angle} de 32",pic,
                        {"header":ref(ini,72),"segment_allocator":ref(state(t,2)+52,61),"angles":ref(sel,40),
                         "links_xy":[ref(xv,32),ref(yv,32)],"coordinate_algorithm":ref(operand(placement+23,0x20),66)},
                        role="enemy.fire-serpent.straight",detail={"origin":[lo_x,lo_y],"head_direction":angle,"child_direction":back,"body":[list(x) for x in pieces],
                        "scope":"Configuração retilínea do encadeamento nativo. Durante a curva cada elo tem seu próprio ângulo."})
        segments.append(composite["id"])
    t=0x39;ini=state(t);rot=imm(ini+108,0x69);maskshot=imm(ini+110,0x29);basebullet=imm(ini+115,0x69)
    model[t]={"name":"Projétil direcional da serpente","by_direction":[pose(t,basebullet+(((q+rot)&maskshot)//4),imm(ini),[ref(ini+104,16)]) for q in range(32)]}
    model[0x38]={"name":"Serpente de fogo articulada","straight_directions":segments,"body_count_including_head":count,"moving_directions":ref(placement,37),
                  "fires":imm(cur+54),"shot_interval":imm(cur+41),"turn_update_flag0":imm(cur+92),"turn_update_flag1":imm(cur+98)}
    t=0x36;cur=state(t,3);draw=operand(cur+49,0x20);eye=0xa77f if jp else 0xa735
    eyeid=pose(t,imm(eye),0,[ref(eye,5)]);frames=[pose(t,imm(draw+q),0,[ref(draw,35)]) for q in (25,29)]
    bossbg=[a["id"] for a in sect("chefes-de-fundo") if a["role"] in ("boss.dragon.jaw","boss.static.background") and a["id"].split("/")[-1].startswith("fase-3")]
    fire=state(0x37,2);shots=[pose(0x37,imm(fire+q),0,[ref(fire,17)]) for q in (5,9)]
    model[t]={"name":"Dragão de fogo no fim da fase","map_and_jaws":bossbg,"child_details":frames,"moving_eye":eyeid,
              "shot_actor":0x37,"shots":shots,"anchor_delta":[delta(draw+8,0),delta(draw+17,0)]}
    eruptions=sect("erupcoes");model[0x20]={"name":"Arco de fogo","by_side":[next(a["id"] for a in eruptions if a["category"]=="ondas" and a["details"]["side"]==k) for k in (0,1)]}
    stage=word((0xc065 if jp else 0xc2ad)+4);wp=lambda a:s+65536+(a&16383)
    ww=lambda a:int.from_bytes(rom[wp(a):wp(a)+2],"little")
    groups=defaultdict(list);count=(ww(stage)-stage)//2
    for page in range(count):
        record=wp(ww(stage+2*page))
        while rom[record]!=255:
            cmd=rom[record+1];t=cmd%64
            for i in range(1+cmd//64):
                dot=record+2+2*i;flag=rom[dot+1]
                event={"page":page,"trigger":rom[record],"cross":rom[dot],"parameter":flag,"member_file":dot,"command_file":record,"page_pointer_file":wp(stage+2*page)}
                m=model[t]
                if t==0:event["graphics"]=[m["hidden"]] if flag==m["invisible_when"] else None
                elif t==8:event.update(graphics=[m["initial"]],on_hit=model[0]["colours"][4 if flag&1 else 5],alternate_colour_when_hit=flag==2)
                elif t==0x20:event["graphics"]=[m["by_side"][(flag>>1)&1]]
                elif t==0x30:
                    ch=m["child_by_parameter_bits_1_2"][(flag>>1)&3]
                    event.update(graphics=m["frames_by_side"][flag&1],emitted_actor=ch,emitted_drawings=model[ch])
                elif t==0x38:event.update(graphics=segments,projectile=model[0x39]["by_direction"])
                elif t==0x36:event["graphics"]=m["map_and_jaws"]+m["child_details"]+[m["moving_eye"]]+m["shots"]
                elif t==0x3f:event["graphics"]=m["flight"]["frames"]+([] if flag&1 else m["ordinary_damage"])
                assert event["graphics"],(t,flag)
                groups[t].append(event)
            record+=4+2*(cmd>>6)
    for t,events in sorted(groups.items()):
        b.add("ondas",f"fase-3-ator-{t:02x}",model[t]["name"],{"stage":3,"actor":t,"mechanism":model[t],"placements":events},
              {"type_table":ref(tab+2*t,2),"initializer":ref(state(t),8),"stage_table":ref((0xc065 if jp else 0xc2ad)+4,2)},
              role="stage.fire-wave.placements",detail={"stage":3,"actor":t,"count":len(events)})
    b.finish()
if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="NES" and r["game"]=="salamander" and (len(sys.argv)==1 or sys.argv[1] in r["id"]):run(r)

