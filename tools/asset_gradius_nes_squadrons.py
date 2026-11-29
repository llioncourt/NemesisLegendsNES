"""Ondas do primeiro Gradius NES. Reconstrói os inimigos nos bancos e com os atributos do seu aparecimento."""
import sys
from collections import defaultdict
import numpy as np
from asset_rom import AssetBook, ROOT, corpus, read
from asset_animations import animate
from asset_nes_classic import compose
from graphics import palette_nes, tiles_nes
from nes_maps import once

def run(row):
    b=AssetBook(row,"esquadroes");start=row["prg_start"];pr=b.raw[start:start+row["prg_size"]]
    locate=lambda h:once(pr,bytes.fromhex(h))
    byte=lambda a:pr[a-32768]
    off=lambda a:start+a-32768
    word=lambda a:byte(a)+256*byte(a+1)
    def mem(a,n):return list(pr[a-32768:a-32768+n])
    wave=word(locate("a5190aa8b9")+5)
    descriptors=locate("659a859ab9")
    # A rotina soma ao endereço de um dos dois diretórios. O segundo começa dois bytes depois do primeiro.
    first=word(descriptors-3);single=word(first);formation=word(first+2)
    kinds=word(locate("a5660aaabd")+5);cadences=word(locate("a5670a0a38e567a8b9")+9)
    assert [byte(descriptors+i) for i in (-4,4,7)]==[0xb9,0xb9,0x65]
    tables=[word(wave+2*n) for n in range(7)]
    ends=tables[1:]+[min(word(v) for v in tables)]
    assert all(y>x and not (y-x)%2 for x,y in zip(tables,ends))
    charfiles=read(b.root/"index-cnrom.json")["assets"]
    mapa={int(a["group"]):a for a in charfiles if a["category"]=="mapas"}
    records={(a["details"]["record"],bank):a for a in charfiles if a["category"]=="metasprites" for bank in a["details"]["banks"]}
    palette=palette_nes();tiles={}
    cycle=locate("2903186598a8b9");cycles=word(cycle+7)
    delay=locate("9d4c01bd0c010a0a8598")-1
    assert byte(delay-1)==0xa9
    select_jump=locate("a9029d0c0120");walk=locate("a903d007a901")
    action_left=byte(walk+1);action_right=byte(walk+10)
    assert byte(walk+9)==0xa9 and byte(walk+11)==0x9d
    aimcode=locate("c8c8b9");assert byte(aimcode+5)==0x9d
    aimtable=word(aimcode+3)
    ceiling=locate("a9019dac04bd8c0109809d8c01")+5;ceilflag=byte(ceiling+4)
    rock=locate("feac04bdac044a4aa8b9");rocktab=word(rock+10);top=byte(rock+16)
    assert mem(rock+12,4)==[0x9d,0x2c,0x01,0xc0]
    grow=mem(rocktab,top+1)
    held=locate("a9679d2c01bd8c04");mature=byte(held+1)
    actorcode=cycle+0x11
    assert mem(actorcode,3)==[0xbd,0x0c,3] and byte(actorcode+5)==0x20
    branches=actorcode+8
    assert word(branches+22)==rock-10
    frame_cache={};seq_cache={}
    for stage,(table,end) in enumerate(zip(tables,ends),1):
        geometry=mapa[stage];bank=geometry["source"]["chr_bank"]
        if bank not in tiles:
            pos=row["chr_start"]+bank*8192;tiles[bank]=tiles_nes(b.raw[pos:pos+8192])
        groups=[];contexts=defaultdict(list)
        for sub in range(table,end,2):
            pc=word(sub);chunk=(sub-table)//2
            while byte(pc)!=255:
                command=byte(pc+1);trigger=byte(pc);length=5 if command>=240 else 2
                e={"chunk":chunk,"chunk_pointer_file":off(sub),"trigger":trigger,"wave_file":off(pc),
                   "bytes":mem(pc,length),"animation":None,"members":[]}
                if command<128:
                    q=single+3*command;kind,attr,y=mem(q,3);actor=(kind-160)&255
                    x=240
                    if actor>=48:actor=(actor-48)&255;x=16
                    e.update(mode="individual",descriptor_file=off(q),actor=actor,raw_attribute=attr)
                    e["members"].append({"xy":[x,y],"attribute":3*(attr&1)})
                elif command<240:
                    q=formation+4*(command&63);anim,actor,form,cad=mem(q,4)
                    layout=kinds+form*2;steps=cadences+3*cad
                    xy,y=mem(layout,2);gap,dy,flags=mem(steps,3);n=xy&15
                    e.update(mode="formacao",descriptor_file=off(q),actor=actor,animation=anim,formation_file=off(layout),
                             spacing_file=off(steps),delay_counter=gap,member_count=n)
                    for i in range(n):
                        y=(y+dy)&255
                        e["members"].append({"xy":[xy&240,y],"attribute":3*(flags&1)})
                else:
                    typ,p1,p2,p3=mem(pc+1,4)
                    native_moai=stage==3
                    e.update(mode="especial",actor=0x96 if native_moai else p2,
                             animation=(typ-0x70) if native_moai else 0x80,parameters=[p1,p2,p3])
                    e["members"].append({"xy":[240,p1 if native_moai else p3],"attribute":0})
                for flag in sorted({m["attribute"] for m in e["members"]}):
                    contexts[e["actor"],e["animation"],flag].append({"chunk":chunk,"wave_file":off(pc),"command":command})
                groups.append(e);pc+=length
        def emit(actor,action,flag,ids,ticklist,src,where,loop,unique_scope):
            frames=[]
            for rec in ids:
                template=records[rec,bank];d=template["details"];p=template["source"]["palette"]["file_offset"]
                pal=np.frombuffer(b.raw[p+2:p+18],np.uint8)
                parts=[[y,t,a|flag,x] for y,t,a,x in d["parts_y_tile_attr_x"]]
                im=compose(parts,tiles[bank],pal,palette)
                k=(actor,rec,flag,im.tobytes());origin=[min(t[3] for t in parts),min(t[0] for t in parts)]
                if k not in frame_cache:
                    key=f"esquadrao-{actor:02x}-f{rec:02x}-atr{flag:02x}-fase-{stage}"
                    a=b.add("inimigos",key,f"{unique_scope} · ficha {rec:02X}",im,
                         {"template":template["id"],"native_record":template["source"],"selector_file":src,
                          "movement_dispatch_file":off(branches+2*actor),"attribute_writer_file":off(ceiling) if flag&128 else None},
                         role="enemy.squad.pose",detail={"actor":actor,"record":rec,"attribute":flag,"origin":origin,
                           "parts_y_tile_attr_x":parts,"contexts":[],"actions":[],"scope":"paleta-base do jogo e atributo original do objeto"})
                    frame_cache[k]=a
                a=frame_cache[k];context={"stage":stage,"chr_bank":bank,"occurrences":where}
                if context not in a["details"]["contexts"]:a["details"]["contexts"].append(context)
                if action not in a["details"]["actions"]:a["details"]["actions"].append(action)
                frames.append(a)
            if len(ids)==1:return
            key=(actor,action,flag,tuple(a["id"] for a in frames))
            if key not in seq_cache:
                time=0;ms=[];hz=50 if row["region"]=="Europe" else 60
                for tick in ticklist:
                    endtime=time+tick;ms.append(round(1000*endtime/hz)-round(1000*time/hz));time=endtime
                encoded,origin=animate(frames,ms,loop)
                slug=f"esquadrao-{actor:02x}-{action}-atr{flag:02x}-fase-{stage}"
                a=b.add("animacoes",slug,unique_scope+" · "+action,encoded,
                        {"selector_file":src,"dispatcher_file":off(branches+2*actor),"frame_ids":[r["id"] for r in frames]},
                        extension="png",role="enemy.squad.animation",detail={"actor":actor,"action":action,"attribute":flag,
                             "ticks":ticklist,"reference_hz":hz,"origin":origin,"record_ids":ids,"frames":[r["id"] for r in frames],
                             "loop":loop,"contexts":[],"scope":("último estado persistente representado por um tick" if not loop else "ciclo nativo")})
                seq_cache[key]=a
            c={"stage":stage,"chr_bank":bank,"occurrences":where}
            if c not in seq_cache[key]["details"]["contexts"]:seq_cache[key]["details"]["contexts"].append(c)
        for (actor,anim,flag),occ in contexts.items():
            def loop_group(group,action,att,label):
                active=[v for v in mem(cycles+4*group,4) if v]
                emit(actor,action,att,active,[byte(delay)]*len(active),off(cycles+4*group),occ,True,label)
            if actor==6:loop_group(byte(select_jump+1),"salto",flag,"Saltador")
            elif actor in (7,19):
                ceiling_actor=actor==19;objflag=flag|(ceilflag if ceiling_actor else 0)
                face="teto" if ceiling_actor else "chao"
                for label,gid in (("esquerda",action_left),("direita",action_right)):
                    loop_group(gid,face+"-"+label,objflag,"Andarilho de teto e chão")
                for k,label in ((0,"esquerda"),(2,"direita")):
                    rec=byte(aimtable+int(ceiling_actor)+k)
                    emit(actor,"mira-"+face+"-"+label,objflag,[rec],[],off(aimtable+int(ceiling_actor)+k),occ,False,"Andarilho mirando")
            elif actor==11:
                # IX inicia em zero. A contagem avança antes das duas divisões por dois.
                stream=[grow[i>>2] for i in range(1,(top<<2)+1)]+[mature]
                ids=[];ticks=[]
                for rec in stream:
                    if ids and rec==ids[-1]:ticks[-1]+=1
                    else:ids.append(rec);ticks.append(1)
                emit(actor,"crescimento",flag,ids,ticks,off(rocktab),occ,False,"Rocha que cresce")
            elif anim is not None and 0<anim<9:
                loop_group(anim,"ciclo-"+str(anim),flag,f"Inimigo {actor:02X}")
        model={"stage":stage,"chr_bank":bank,"subsections":(end-table)//2,"waves":groups,
               "ability_to_appear":"o cartucho procura uma vaga antes de criar o objeto; as posições são as solicitadas no roteiro",
               "count_commands":len(groups),"count_requested_members":sum(len(g["members"]) for g in groups)}
        b.add("ondas",f"esquadroes-fase-{stage}",f"Esquadrões e pontos de entrada · fase {stage}",model,
              {"directory_file":off(wave+2*(stage-1)),"subsection_directory_file":off(table),"formation_descriptors_file":off(formation),
               "individual_descriptors_file":off(single),"actor_dispatch_file":off(branches),"animation_selector_file":off(cycle)},
              role="enemy.squad.schedule")
    b.finish()

if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="NES" and r["game"]=="gradius" and (len(sys.argv)==1 or sys.argv[1] in r["id"]):run(r)

