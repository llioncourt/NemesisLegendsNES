"""Esquadrões de Gradius MSX a partir do despachador de ondas e dos seletores de desenho."""
import sys
from collections import defaultdict
from PIL import Image
import numpy as np
from asset_rom import AssetBook, ROOT, corpus, msx_source, sprite16, tms_pose
from asset_msx_scenes import Reads
from asset_tile_layers import tile_image
from asset_animations import animate

NAMES={2:"Nave que faz a volta",3:"Inimigo de trajetória curva",4:"Nave que mira pela altura",
       5:"Andarilho de teto e chão",6:"Saltador",8:"Rocha que cresce",9:"Nave da formação de oito",
       10:"Nave que retorna em arco",12:"Nave que faz um oito",13:"Atirador da sétima fase"}

def run():
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius")
    b=AssetBook(row,"esquadroes")
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius/tools"))
    import graficos as g
    rom=Reads(b.raw);rom.reset()
    byte=lambda bank,a:g.lee(rom,bank,a)
    word=lambda bank,a:g.lee_palabra(rom,bank,a)
    def data(bank,a,n):return [byte(bank,a+i) for i in range(n)]
    def operand(bank,a,op):
        assert byte(bank,a)==op,(bank,hex(a))
        return word(bank,a+1)
    def imm(a,opcode):
        assert byte(3,a)==opcode,hex(a)
        return byte(3,a+1)
    def b3(a,n):return msx_source(3,a,n)
    pair_table=operand(3,0xa531,0x21)
    sector_table=operand(3,0xa390,0x21)
    base_desc=operand(1,0x6af5,0x11)
    chars=operand(0,0x48cb,0x01)
    group_calls=[[0xa45c],[0xa48b],[0xa635],[0xa66e],[0xa5fb],[0xa6b5,0xa6a1]]
    routines=[(imm(a,0x3e),b3(a,2)) for gcall in group_calls for a in gcall]
    assert [t for t,_ in routines]==[3,4,5,6,9,5,6]
    starts={n for n in range(1,imm(0xa321,0xfe))}
    # O tipo 8 entra nas paredes das fases 2/8 e no fim da fase 2.
    walls={}
    for off,params in ((0xac13,0xac16),(0xac0a,0xac0d)):
        stage=imm(0xac02 if off==0xac13 else 0xac07,0xfe)
        table=operand(3,off,0x21);config=operand(3,params,0x01)
        wall=operand(3,0xac4a if config&255==0 else 0xac54,0x21)
        count,kind=divmod(wall,256);seeds=operand(3,0xac5b,0x21)+int(kind!=1)
        heights=[byte(3,seeds+k) for k in range(count,0,-1)]
        positions=[]
        for k in range(config>>8):
            val=word(3,table+2*k)
            x=imm(0xac45 if val&32768 else 0xac40,0x3e)
            positions.append({"distance":val&32767,"xy":[[x,y] for y in heights],"actor":imm(0xabce,0x3e),
                              "file":b3(table+2*k,2)["file_offset"]})
        walls[stage]=dict(triggers=positions,definition=b3(off,6),height_table=b3(seeds+1,count),
                          type_creation=b3(0xabcc,7),rows=heights)
    stage7=imm(0xaef6,0xfe);p7=operand(3,0xaf2c,0x21);gates=[]
    while word(3,p7)!=65535:
        code=word(3,p7);hi=code>>8
        gates.append({"distance":code&511,"variant":(hi>>1)&3,"xy":[imm(0xaefe,0x3e),hi&248],"file":b3(p7,2)["file_offset"]})
        p7+=2
    rain=operand(3,0xabc6,0x21)
    rain_points=[data(3,rain+2*k,2)[::-1] for k in range(imm(0xabc4,0xe6)+1)]
    # O byte de cada setor habilita geradores, não marca um aparecimento a cada coluna.
    contexts=defaultdict(lambda:defaultdict(list));schedules={}
    for stage in sorted(starts):
        ptr=word(3,sector_table+2*stage)
        sectors=data(3,ptr,16);packed=byte(3,pair_table+stage);alternating=[packed>>4,packed&15]
        for t in sorted(set(alternating)):
            contexts[stage][t].append({"system":"six","file":b3(pair_table+stage,1)["file_offset"],"adjustment":False})
        for bit,calls in enumerate(group_calls):
            active=[i for i,flags in enumerate(sectors) if flags&(1<<bit)]
            if active:
                for a in calls:
                    contexts[stage][imm(a,0x3e)].append({"system":"sectors","bit":bit,"sector_ids":active,
                        "spawn_file":b3(a,2)["file_offset"],"adjustment":bit in (0,2,3)})
        if stage in walls:
            contexts[stage][8].append({"system":"walls","spawn_file":b3(0xabce,2)["file_offset"],"adjustment":False})
        if stage==stage7:
            contexts[stage][13].append({"system":"script","spawn_file":b3(0xaf25,2)["file_offset"],"adjustment":any(e["variant"] for e in gates)})
        schedules[stage]={"stage":stage,"sectors_32_columns":sectors,"actors_per_bit":[[imm(a,0x3e) for a in c] for c in group_calls],
                          "six_actors_alternating":alternating,"six_actors_entry_x":imm(0xa4ee,0x16),
                          "attempt_every_columns":imm(0xa525,0xe6)+1,"first_distance_excluded":(imm(0xa520,0x1e) if stage==8 else operand(3,0xa516,0x11)),
                          "members_per_group":imm(0xa562,0x3e),"source_sector_table":b3(ptr,16),"six_actor_source":b3(pair_table+stage,1),
                          "context":contexts[stage],"wall_groups":walls.get(stage,{}),"script":gates if stage==stage7 else []}
    assert operand(1,0x6d87,0xcd)==0xab86
    schedules[2]["end_rock_shower"]={"possible_xy":rain_points,"duration_ticks":operand(3,0xab89,0x01),
          "interval_base_minus_difficulty":imm(0xab97,0xd6),"source":b3(rain,len(rain_points)*2),"selector":b3(0xabc2,16)}
    # Seletores de forma por tipo. Toda lista fixa é relida da ROM.
    def cyclic(addr):
        ticks=operand(3,addr,1);table=operand(3,addr+3,0x21)
        assert word(3,addr+7)==0x95d1
        return "ciclo",data(3,table,ticks&255),[(ticks>>8)+1],b3(table,ticks&255),b3(addr,9)
    choices={t:[cyclic(a)] for t,a in ((2,0xa92a),(3,0xa846),(6,0xa9c7),(9,0xad36),(10,0xadaa),(12,0xaed0))}
    choices[4]=[(k,[imm(pc,0x3e)],[],b3(pc,2),b3(0xa863,0x3e)) for k,pc in (("descendo",0xa876),("subindo",0xa880),("nivelado",0xa89c))]
    walks=operand(3,0xab40,0x21);timing=operand(3,0xab52,0x01)
    choices[5]=[(label,data(3,walks+off,timing&255),[(timing>>8)+1],b3(walks+off,2),b3(0xab3c,0x1c)) for off,label in
                ((0,"teto-direita"),(2,"teto-esquerda"),(4,"chao-direita"),(6,"chao-esquerda"))]
    choices[5]+=[(label,[imm(pc,6)],[],b3(pc,2),b3(0xab60,0x26)) for label,pc in (
                ("mira-chao-direita",0xab66),("mira-chao-esquerda",0xab70),("mira-teto-direita",0xab76),("mira-teto-esquerda",0xab80))]
    # IX+0A é o byte alto da velocidade horizontal.
    stone=operand(3,0xad0b,0x21);stone_count=imm(0xacd0,0xfe)
    initial_desc=data(1,base_desc+4*8,4)
    stone_ids=[initial_desc[1]]+[byte(3,stone+2*k+1) for k in range(1,stone_count+1)]
    stone_inks=[initial_desc[2]]+[byte(3,stone+2*k) for k in range(1,stone_count+1)]
    choices[8]=[("crescimento",stone_ids,[byte(3,0xacb9)],b3(stone+2,2*stone_count),b3(0xacc6,0x21))]
    flash=operand(3,0xb02f,0x21);flen=imm(0xb027,0xfe)
    choices[13]=[("pulsando",data(3,flash,flen),[imm(0xb01c,6),imm(0xb014,6)],b3(flash,flen),b3(0xb010,44)),
                 ("partida",[byte(3,0xafaf)],[],b3(0xafac,8),b3(0xafa8,21))]
    cache={};sets={};index_by_stage=defaultdict(list)
    for stage in sorted(starts):
        rom.reset();vr=g.caracteres_de_la_fase(rom,stage)
        for j in (0,3):
            entry=operand(0,0x4259,0x21)+6*stage+j
            src=word(0,entry);dst=0x1800+8*byte(0,entry+2)
            g.descomprime(rom,vr,g.banco_de(src,g.GRAFICOS),src,dst)
        if stage==byte(0,0x427e):
            src=operand(0,0x4284,0x11);dst=operand(0,0x4281,0x21)
            g.descomprime(rom,vr,g.banco_de(src,g.GRAFICOS),src,dst)
        proof=rom.ranges()
        for t,routes in sorted(contexts[stage].items()):
            mode,_,ink,_=data(1,base_desc+4*t,4)
            colours={"comum":ink}
            if any(rr["adjustment"] for rr in routes) and not mode:
                colours["marcado"]=byte(1,0x6b1a if t==13 else 0x6b11)
            for action,ids,timing,selector,routine in choices[t]:
                inks={"partida":byte(3,0xafb3)} if t==13 and action=="partida" else colours
                if mode:
                    # Os dois pontos de entrada são lidos pelo mesmo teste de altura do grupo.
                    if t==12:yy=[imm(0xa5a8,0x3e),imm(0xa5ad,0x3e)]
                    else:yy=[imm(0xa598,0x3e),imm(0xa59d,0x3e)]
                else:yy=[0]
                for y in yy:
                    for var,colour in inks.items():
                        poses=[]
                        for i,pattern in enumerate(ids):
                            colour_now=stone_inks[i] if t==8 else colour
                            where={"stage":stage,"spawn_y":y if mode else None}
                            if mode:
                                matrix=data(5,chars+4*pattern,4)
                                pic=tile_image(vr,np.array(matrix,np.uint8).reshape(2,2),y//8,g.PALETA)
                            else:
                                pic=tms_pose([(0,0,sprite16(vr,pattern),colour_now)],g.PALETA);matrix=None
                            key=(t,pattern,colour_now if not mode else -1,pic.tobytes())
                            if key not in cache:
                                slug=f"esquadrao-{t:02x}-f{pattern:02x}-"+(f"linha-{y//8:02d}" if mode else f"cor-{colour_now:02d}")+f"-fase-{stage}"
                                a=b.add("inimigos",slug,f"{NAMES[t]} · forma {pattern:02X} · {var}",pic,
                                    {"descriptor":msx_source(1,base_desc+4*t,4),"graphics":proof,"selector":selector,"routine":routine,
                                     "renderer":msx_source(0,0x48c3 if mode else 0x488d,28 if mode else 21),
                                     **({"character_record":msx_source(5,chars+4*pattern,4)} if mode else {})},
                                    role="enemy.squad.pose",detail={"actor":t,"pattern":pattern,"colour":None if mode else colour_now,
                                      "character_matrix":matrix,"origin":[0,0],"contexts":[],"actions":[]})
                                cache[key]=a
                            a=cache[key];detail=a["details"]
                            if where not in detail["contexts"]:detail["contexts"].append(where)
                            if action not in detail["actions"]:detail["actions"].append(action)
                            poses.append(a)
                        frameids=tuple(a["id"] for a in poses)
                        seq_key=(t,action,var,frameids);first=seq_key not in sets
                        if first:
                            key=f"esquadrao-{t:02x}-{action}-{var}-fase-{stage}-y{y:02x}"
                            file={"selector":selector,"routine":routine,"frames":list(frameids)}
                            if t in (2,3,5,6,9,10,12) and len(ids)>1:
                                file["cycle_writer"]=msx_source(2,0x95d1,26)
                            details={"actor":t,"pattern_cycle":ids,"ticks":timing,"frames":list(frameids),"contexts":[]}
                            sets[seq_key]=details
                            if len(poses)>1:
                                # O último estado da rocha fica em tela. O APNG só mostra a transição inicial.
                                for ticks in timing:
                                    variable=len(timing)>1
                                    label=f"{NAMES[t]} · {action} · {var}"
                                    if variable:label+=f" · intervalo de {ticks} quadros"
                                    rate=60
                                    times=[round(1000*(j+1)*ticks/rate)-round(1000*j*ticks/rate) for j in range(len(poses))]
                                    png,_=animate(poses,times,t!=8)
                                    b.add("animacoes",key+(f"-t{ticks}" if variable else ""),label,png,file,extension="png",
                                         role="enemy.squad.animation",detail=dict(details,ticks_per_frame=ticks,reference_hz=rate,
                                           scope="um dos dois intervalos previstos pela ROM" if variable else
                                           "janela de crescimento até o estado persistente" if t==8 else "ciclo nativo"))
                        where={"stage":stage,"spawn_y":y if mode else None,"contexts":routes}
                        if where not in sets[seq_key]["contexts"]:sets[seq_key]["contexts"].append(where)
                        for a in dict.fromkeys(frameids):
                            if a not in index_by_stage[stage]:index_by_stage[stage].append(a)
        model=schedules[stage];model["pose_assets"]=index_by_stage[stage]
        b.add("ondas",f"esquadroes-fase-{stage}",f"Esquadrões · fase {stage}",model,
              {"dispatcher":b3(0xa359,52),"wave_bits":model["source_sector_table"],"regular_group":model["six_actor_source"],
               **({"packed_appearances":b3(operand(3,0xaf2c,0x21),2*(len(gates)+1))} if stage==stage7 else {})},
              role="enemy.squad.schedule")
    b.finish()

if __name__=="__main__":run()

