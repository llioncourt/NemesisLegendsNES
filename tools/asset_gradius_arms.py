"""Gradius CNROM. Núcleo, elos, cabeça dirigida, tiro e montagem dos braços da quinta fase."""
import sys
import io
from PIL import Image
from asset_rom import AssetBook,ROOT,corpus,read,signed
from asset_nes_classic import compose
from graphics import tiles_nes,palette_nes
from nes_maps import once
import numpy as np


def articulate(params,state,base_xy,player_xy,clock,slot,arm,small):
    """Um passo de articulação de CC33. A rotina de jogo o chama em atualizações alternadas."""
    xbase,ybase=base_xy;px,py=player_xy
    oldx,oldy,angles=state;xx=list(oldx);yy=list(oldy);aa=list(angles)
    side=arm&1;low=params["minimum"][arm];high=params["maximum"][arm]
    i=arm+(0 if small else 4)
    xx[0]=(xbase+signed(params["anchor_dx"][i]))&255
    yy[0]=(ybase+signed(params["anchor_dy"][i]))&255
    # ASL conserva o carry do índice da área de trabalho até ADC. AND não altera o carry.
    total=(2*slot&255)+clock+int(bool(slot&128))
    tx=(((total&127)+px+int(total>=256))&255)&240
    for j in range(1,6):
        previous=xx[j]&240
        change=(1 if previous>tx else -1) if side else ((1 if previous<tx else -1) if previous!=tx else 0)
        a=(aa[j]+change)&255
        if a<low:a=low
        if a>=high:a=high
        if side and a>=132 and yy[j]>=py:a=124
        if not side and a<60 and yy[j]<py:a=68
        aa[j]=a;high=(a+6)&255;low=(a-6)&255
        direction=a&31;sign=-1 if a&32 else 1
        x=(xx[j-1]+sign*signed(params["segment_dx"][direction]))&255
        if (x<16 and xbase>=160) or (x>=240 and xbase<48):x=0
        xx[j]=x;yy[j]=(yy[j-1]+sign*signed(params["segment_dy"][direction]))&255
    return xx,yy,aa


def run(cart):
    b=AssetBook(cart,"bracos-fase-5");start=cart["prg_start"];pr=b.raw[start:start+cart["prg_size"]]
    def off(a):return start+a-32768
    def u(a):return pr[a-32768]
    def word(a):return u(a)+256*u(a+1)
    def loc(h):return once(pr,bytes.fromhex(h))
    def seq(a,n):return list(pr[a-32768:a-32768+n])
    def ref(a,n):return {"cpu":a,"file_offset":off(a),"length":n}
    def operand(a,op):assert u(a)==op;return word(a+1)
    def value(a,op=0xa9):assert u(a)==op;return u(a+1)
    draw=loc("a90585aaa4a884a9b91506");headtiles=operand(draw+19,0xbd);headcols=operand(draw+24,0xb9)
    drawseg=loc("a9f7a4aad0");attrbody=value(drawseg+33);attrweak=value(drawseg+39);indexweak=value(drawseg+35,0xc0)
    root=loc("bd0306de0306bd03062901")-5
    assert seq(root,4)==[0xb9,0x0c,3,0xf0]
    adjust=loc("bd1106c59bb0");table_x=loc("bd1106293fa8c020")
    param={"minimum":seq(operand(root+48,0xb9),2),"maximum":seq(operand(root+53,0xb9),2),
           "anchor_dx":seq(operand(root+73,0xb9),8),"anchor_dy":seq(operand(root+82,0xb9),8),
           "segment_dx":seq(operand(table_x+22,0xb9),32),"segment_dy":seq(operand(loc("bd200638f9")+4,0xf9),32)}
    # O ramo de soma e o de subtração usam a mesma tabela de deslocamentos.
    assert operand(loc("bd1806f9")+3,0xf9)==operand(table_x+22,0xb9)
    assert operand(loc("bd20061879")+4,0x79)==operand(loc("bd200638f9")+4,0xf9)
    source={"arm_solver":ref(root,0x132),"angular_clamps":ref(adjust,62),"head_selector":ref(draw,114),"head_tiles":ref(headtiles,16),
            "head_attributes":ref(headcols,4),"delta_x":ref(operand(table_x+22,0xb9),32),"delta_y":ref(operand(loc("bd200638f9")+4,0xf9),32)}
    baseindex=read(b.root/"index-cnrom.json")["assets"];schedule=next(a for a in read(b.root/"index-esquadroes.json")["assets"] if a["id"].endswith("/ondas/esquadroes-fase-5"))
    stage=read(ROOT/schedule["file"]);bank=stage["chr_bank"];patterns=tiles_nes(b.raw[cart["chr_start"]+bank*8192:cart["chr_start"]+(bank+1)*8192])
    defs={a["details"]["record"]:a for a in baseindex if a["category"]=="metasprites" and bank in a["details"]["banks"]}
    colour=defs[0x81]["source"]["palette"];p=colour["file_offset"];pal=np.array(list(b.raw[p+2:p+18]),np.uint8);master=palette_nes()
    source.update({"chr_file":cart["chr_start"]+bank*8192,"chr_bank":bank,"palette":colour})
    def pieces(slug,title,body,origin_sources,role):
        im=compose(body,patterns,pal,master)
        return b.add("inimigos" if role!="enemy.arm.projectile" else "tiros",slug,title,im,{**source,**origin_sources},
                     role=role,detail={"stage":5,"parts_y_tile_attr_x":body,"origin":[min(z[3] for z in body),min(z[0] for z in body)]})
    heads=[];segs=[];emitted={}
    for i in range(16):
        attr=u(headcols+i//4);heads.append([[(-8 if attr&128 else 0),u(headtiles+i),attr,0]])
        pieces(f"braco-cabeca-{i:02x}",f"Tentáculo · direção {i+1} de 16",heads[-1],{"selector_index":i},"enemy.arm.head")
    for i,attr in enumerate((attrbody,attrweak)):
        el=[[0,value(drawseg),attr,0]];segs.append(el)
        pieces(f"braco-elo-{i}","Elo vulnerável do tentáculo" if i else "Elo do tentáculo",el,{"countdown_index":indexweak if i else None},"enemy.arm.segment")
    bodycode=loc("a0812908");assert value(bodycode,0xa0)==0x81
    for rec in range(value(bodycode,0xa0),value(bodycode,0xa0)+4):
        a=defs[rec]
        emitted[rec]=pieces(f"braco-nucleo-{rec:02x}",f"Núcleo do tentáculo · ficha {rec:02X}",a["details"]["parts_y_tile_attr_x"],
                            {"body_state_selector":ref(bodycode,48),"record":a["id"]},"enemy.arm.core")["id"]
    fire=loc("a9869d3601");shot=value(fire)
    parent=loc("a9899d2c01");initial=value(parent)
    flick=pieces("braco-nucleo-ao-criar","Núcleo do tentáculo · criação",defs[initial]["details"]["parts_y_tile_attr_x"],
                 {"initializer":ref(parent,15),"record":defs[initial]["id"]},"enemy.arm.initial")["id"]
    pellet=pieces("tiro-do-tentaculo","Tiro da extremidade do tentáculo",defs[shot]["details"]["parts_y_tile_attr_x"],
                  {"shoot":ref(fire,37),"record":defs[shot]["id"]},"enemy.arm.projectile")["id"]
    calls=[]
    for e in stage["waves"]:
        pos=e["wave_file"];trigger,cmd,arm_types,t,cy=b.raw[pos:pos+5]
        if e["mode"]!="especial" or t!=20:continue
        assert e["bytes"]==list(b.raw[pos:pos+5]) and cmd==240
        types=[v-1 for v in (arm_types&15,arm_types>>4) if v]
        assert all(v in (0,1) for v in types)
        calls.append({"page":e["chunk"],"trigger":trigger,"file_offset":pos,"arm_order":types,"spawn_xy":[240,cy],"core":emitted,"initial_pose":flick,"projectile":pellet})
    for kinds in sorted({tuple(e["arm_order"]) for e in calls}):
        corepos=(128,112);target=(64,96);arm_data=[];hz=50 if cart["region"]=="Europe" else 60
        for j,arm in enumerate(kinds):
            st=([0]*6,[0]*6,[0]*6);track=[];slot=144-48*j
            for frame in range(96):
                st=articulate(param,st,corepos,target,frame*2,slot,arm,False)
                track.append([list(st[0]),list(st[1]),list(st[2])])
            arm_data.append({"type":arm,"pool_slot":slot,"geometry_by_update":track})
        tag="-".join(map(str,kinds));frames=[];parts_per_frame=[]
        for frame in range(96):
            all_parts=[]
            for arm_state in arm_data:
                xx,yy,angles=arm_state["geometry_by_update"][frame];head=(angles[-1]>>2)&15
                for k,(x,y) in enumerate(zip(xx,yy)):
                    model=heads[head] if k==5 else segs[int(5-k==indexweak)]
                    all_parts.extend([[y+dy,tile,attr,x+dx] for dy,tile,attr,dx in model])
            core_rec=value(bodycode,0xa0)+int(bool((frame*2+1)&value(bodycode+2,0x29)))
            all_parts.extend([[corepos[1]+dy,t,attr,corepos[0]+dx] for dy,t,attr,dx in defs[core_rec]["details"]["parts_y_tile_attr_x"]])
            parts_per_frame.append(all_parts)
        left=min(x for parts in parts_per_frame for y,t,c,x in parts);top=min(y for parts in parts_per_frame for y,t,c,x in parts)
        right=max(x+8 for parts in parts_per_frame for y,t,c,x in parts);bottom=max(y+16 for parts in parts_per_frame for y,t,c,x in parts)
        for parts in parts_per_frame:
            pic=compose(parts,patterns,pal,master);canvas=Image.new("RGBA",(right-left,bottom-top))
            canvas.paste(pic,(min(p[3] for p in parts)-left,min(p[0] for p in parts)-top));frames.append(canvas)
        basis={**source,"core_cycle":ref(bodycode,48),"head_selector":ref(draw,114)}
        board=pieces("tentaculo-montagem-"+tag,"Núcleo e tentáculos · configuração "+tag,parts_per_frame[-1],basis,"enemy.arm.assembly")
        ticks=[round((i+1)*2000/hz)-round(i*2000/hz) for i in range(96)]
        encoded=io.BytesIO();frames[0].save(encoded,"PNG",save_all=True,append_images=frames[1:],duration=ticks,loop=1,disposal=0,blend=0)
        trial={"core_xy":corepos,"ship_xy":target,"initial_arrays":"zero","clock_values":"0,2,…,190","body":"íntegro, centro mantido fixo","updates":96}
        anim=b.add("animacoes","bracos-dirigidos-"+tag,"Tentáculos articulados · configuração "+tag,encoded.getvalue(),basis,extension="png",
                   role="enemy.arm.aim-motion",detail={"ticks_per_frame":[2]*96,"rate_hz":hz,"origin":[left,top],"conditional_geometry":trial})
        spec={"conditional_example":trial,"arms":arm_data,"picture":board["id"],"animation":anim["id"]}
        b.add("entidades","tentaculo-geometria-"+tag,"Articulação e geometria · configuração "+tag,spec,source,role="enemy.arm.geometry")
    b.add("ondas","tentaculos-fase-5","Quinta fase · todas as entradas do núcleo com tentáculos",
          {"placements":calls,"solver_tables":param,"head_record_by_sector":[[u(headtiles+j),u(headcols+j//4)] for j in range(16)],
           "segment_count":value(draw)+1,"vulnerable_segment_index":5-indexweak,"native_core_poses":emitted,"shot":pellet},
          {**source,"original_schedule":schedule["id"],"initializer":ref(parent,15)},role="enemy.arm.schedule",
          detail={"placements":len(calls),"arms_requested":sum(len(e["arm_order"]) for e in calls),"configurations":len({tuple(e["arm_order"]) for e in calls})})
    b.finish()
if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="NES" and r["game"]=="gradius" and (len(sys.argv)==1 or sys.argv[1] in r["id"]):run(r)

