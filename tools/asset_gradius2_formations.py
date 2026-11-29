"""Poses e ciclos ligados aos leitores de ator, de formação e de metasprite de Gradius II."""
from collections import defaultdict
from functools import lru_cache
from asset_rom import AssetBook, corpus, read
from asset_animations import animate
from asset_nes_banked import u16
from asset_nes_boss_layers import palette_and_chr
from asset_nes_classic import compose
from graphics import tiles_nes, palette_nes

def run():
    row=next(r for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius2")
    b=AssetBook(row,"formacoes");rom=b.raw;start=row["prg_start"]
    def fixed(a):return start+row["prg_size"]-16384+a-0xc000
    def bank(n,a):return start+8192*n+(a&8191)
    gfx=read(b.root/"index-bancos.json")["assets"]
    pictures={(a["details"]["stage"],a["details"]["record"]):a for a in gfx if a["category"]=="metasprites"}
    master=palette_nes()
    @lru_cache(maxsize=None)
    def scene(stage,scroll):
        native,pal,origin=palette_and_chr(b,stage,scroll)
        return tiles_nes(bytes(native)),pal[16:],origin
    def require(at,encoded):
        pat=bytes.fromhex(encoded)
        assert rom[at:at+len(pat)]==pat,(hex(at),encoded)
    def c3(a):return bank(3,a)
    def signature(a,s):require(c3(a),s)
    def op(a,code):
        assert rom[c3(a)]==code,hex(a)
        return u16(rom,c3(a)+1)
    def imm(a,code=0xa9):
        assert rom[c3(a)]==code,hex(a)
        return rom[c3(a)+1]
    # ACD9 subtrai o índice, volta ao último a partir de zero e soma base + índice + carry.
    signature(0xacd9,"de ba 06 10 1f")
    duration=op(0xacde,0xb9);last=op(0xaced,0xb9);offset=op(0xacf3,0x79);records=op(0xacf7,0xb9)
    signature(0xace7,"38 e9 01 b0 04 38")
    def cycle(i):
        length=rom[c3(last+i)]+1
        indexes=[(rom[c3(offset+i)]+1+j)&255 for j in range(length-1,-1,-1)]
        return [rom[c3(records+j)] for j in indexes],rom[c3(duration+i)]+1,{"cycle":i,
                "duration_file":c3(duration+i),"last_file":c3(last+i),"offset_file":c3(offset+i),
                "record_files":[c3(records+j) for j in indexes],"reader_file":c3(0xacd9)}
    def palette046(f):return imm(0xb06a,0xa0) if f&8 else imm(0xb065,0xa0) if f&4 else imm(0xb05b,0xa0)
    def flip(f,base):return base|(0 if f&1 else imm(0xb23c,0x09))
    # O objeto 02 lê o tipo pedido em 064E,X e cria filhos. O segundo nascimento opcional ajusta o bit zero.
    require(fixed(0xf985),"a5 0c 9d de 06 0a a4 08 90 05 20 be f9 a0 02")
    signature(0xae9b,"bc 4e 06 20 55 f6 d0 38 a4 10 b9 de 06 05 08 9d de 06")
    require(fixed(0xf9be),"98 9d 4e 06")
    signature(0xb29a,"b9 da b2 9d 74 04");signature(0xb173,"69 13 9d 74 04")
    signature(0xb443,"bd de 06 4a a9 ae 90 02 a9 b1 18 7d cc 06 9d 74 04")
    def track(f,actor,stage,phys):
        kind=actor%64
        if kind==3:
            signature(0xaf10,"20 81 af");signature(0xaf81,"a0 01 20 d9 ac")
            return "ciclo",0,cycle(imm(0xaf81,0xa0)),[0xaf00,0xaf10,0xaf81]
        if kind==4:
            signature(0xafe3,"20 56 b0");signature(0xb056,"a0 02 4c d9 ac")
            return "ciclo",palette046(f),cycle(imm(0xb056,0xa0)),[0xafc6,0xafe3,0xb056,0xb05b]
        if kind==7:
            signature(0xb1f2,"a0 0f 20 d9 ac")
            return "ciclo",imm(0xb1b6),cycle(imm(0xb1f2,0xa0)),[0xb1b6,0xb1e4,0xb1f2]
        if kind==16:
            signature(0xb48e,"a0 10 20 d9 ac")
            return "ciclo",flip(f,imm(0xb471,0xa0) if f&8 else imm(0xb468,0xa0)),cycle(imm(0xb48e,0xa0)),[0xb463,0xb48e]
        if kind==12:
            signature(0xb5f3,"a0 11 bd 4a 07 29 02 f0 01 c8 20 d9 ac")
            return "ciclo",flip(f,imm(0xb5dd,0xa0) if f&8 else imm(0xb5d4,0xa0)),cycle(imm(0xb5f3,0xa0)+bool(f&2)),[0xb5ac,0xb5f3]
        if kind==6:
            first=imm(0xb173,0x69);mask=imm(0xb170,0x29)
            return "direcao",palette046(f),(list(range(first,first+mask+1)),None,{"direction_file":c3(0xb168),"heading_mask":mask}),[0xb156,0xb168,0xb05b]
        if kind==9:
            table=op(0xb29a,0xb9);n=imm(0xb297,0x29)+1
            colour=imm(0xb233,0xa0) if f&8 else imm(0xb22e,0xa0) if f&4 else imm(0xb224,0xa0)
            return "mira",flip(f,colour),(list(rom[c3(table):c3(table)+n]),None,{"angle_file":c3(table),"aiming_file":c3(0xb26c)}),[0xb21f,0xb246,0xb29a]
        if kind==11:
            first=imm(0xb44b) if f&1 else imm(0xb447);count=imm(0xb3e8,0xc9)+1
            return "abertura",imm(0xb3a9),(list(range(first,first+count)),None,{"increment_file":c3(0xb3e2),"decrement_file":c3(0xb42d)}),[0xb39f,0xb3b3,0xb443]
        if (stage,actor)==(1,0x18):
            require(phys(0x8244),"a0 06 a9 21 9d e6 04 4c d9 ac")
            return "ciclo",rom[phys(0x8247)],cycle(rom[phys(0x8245)]),[0x822d,0x8239,0x8244]
        if (stage,actor)==(2,0x21):
            require(phys(0x836e),"a0 0a 20 d9 ac")
            require(phys(0x834d),"bd de 06 6a 6a 6a 29 80 9d 26 07 a9 02 90 02 a9 22 9d e6 04")
            return "ciclo",rom[phys(0x835d if f&4 else 0x8359)],cycle(rom[phys(0x836f)]),[0x8348,0x836e]
        if (stage,actor)==(3,0x34):
            require(phys(0x93ad),"29 07 a8 b9 0e 97 9d 74 04")
            table=u16(rom,phys(0x93b1));n=rom[phys(0x93ae)]+1
            return "sorteio",rom[phys(0x93e7)],(list(rom[phys(table):phys(table)+n]),None,{"draw_file":phys(0x93a6),"table_file":phys(table)}),[0x93a6,0x93ad,0x93e6]
        if (stage,actor)==(7,0x6d):
            require(phys(0x8102),"a0 18 20 d9 ac");require(phys(0x811d),"a0 18 20 d9 ac")
            return "ciclo",rom[phys(0x80e9 if f&8 else 0x80e0)],cycle(rom[phys(0x8103)]),[0x80df,0x8102,0x811d]
    first_addr={3:0xaf00,4:0xafc6,6:0xb156,7:0xb1b6,9:0xb21f,11:0xb39f,12:0xb5ac,16:0xb463}
    special={(1,0x18):0x822d,(2,0x21):0x8348,(3,0x34):0x93a6,(7,0x6d):0x80df}
    poses={};animations={};summary=defaultdict(dict)
    for stage in range(1,8):
        stage_id=stage-1;sw_file=fixed(0xfd5a+stage_id);sw=rom[sw_file]&15
        def phys(pc):return fixed(pc) if pc>=0xc000 else bank(sw if pc<0xa000 else 3,pc)
        def word(a):return u16(rom,phys(a))
        wavebank=rom[fixed(0xfd62)]&15;wave=lambda a:start+8192*wavebank+(a-0x8000)
        e=read(b.root/"eventos-graficos"/f"fase-{stage}.json")
        bounds=[0]+[event["after_scroll_pixel"]+1 for event in e if event["changes"]]
        group=defaultdict(list);native_entries=[];root=word(0xf338+2*stage_id);pages=(u16(rom,wave(root+2))-root)//2
        for pg in range(1,pages):
            page_ptr=wave(root+2*pg);pos=wave(u16(rom,page_ptr))
            while rom[pos]!=255:
                x,cmd=rom[pos:pos+2];members=1+(cmd>>6);actor=(cmd&63)+(64 if stage>=5 else 0)
                entry=special.get((stage,actor),first_addr.get(actor%64))
                spawn_tick=pg*256+x+1
                bound=max(n for n in bounds if n<=spawn_tick)
                for k in range(members):
                    part=pos+2+2*k
                    links=[]
                    if entry:
                        f0=rom[part+1]
                        variants={f0,f0|1} if f0&192==192 else {f0}
                        links=[f"{actor:02x}-{arg:02x}-{bound:04x}" for arg in sorted(variants)]
                    native_entries.append({"page":pg,"command_file":pos,"member_file":part,"page_pointer_file":page_ptr,"trigger":x,"first_scroll":spawn_tick,
                                           "actor":actor,"parameter":rom[part+1],"cross":rom[part],"groups":links})
                if entry:
                    table=word(0xf810+2*actor)
                    assert word(table+2)==entry,(stage,actor,hex(entry))
                    for k in range(members):
                        p=pos+2+2*k;cross,flag=rom[p:p+2];wrapper=bool(flag&128)
                        for arg in sorted({flag,flag|1} if wrapper and flag&64 else {flag}):
                            group[actor,arg,bound].append(
                                {"page":pg,"trigger":x,"page_pointer_file":page_ptr,"command_file":pos,"member_file":p,
                                 "cross":cross,"script_parameter":flag,"actor_parameter":arg,"via_actor_02":wrapper})
                pos+=2+2*members
        for (actor,f,ctx),occ in sorted(group.items()):
            mode,ink,(ids,ticks,select),sites=track(f,actor,stage,phys)
            tiles,pal,source=scene(stage,ctx);links=[]
            for rec in ids:
                template=pictures[stage,rec];pieces=[(y,t,a|ink,x) for y,t,a,x in template["details"]["parts_y_tile_attr_x"]]
                pic=compose(pieces,tiles,pal,master);origin=(min(x for _,_,_,x in pieces),min(y for y,_,_,_ in pieces))
                key=actor,rec,ink,origin,pic.size,pic.tobytes()
                context={"stage":stage,"after_scroll":ctx,"record_asset":template["id"],"graphics":source}
                if key not in poses:
                    label={"mira":"Canhão · posição de mira","direcao":"Nave · orientação","abertura":"Arma · estado de abertura","sorteio":"Obstáculo · forma de entrada","ciclo":"Inimigo em voo ou movimento"}[mode]
                    slug=f"ator-{actor:02x}-ficha-{rec:02x}-cor-{ink:02x}-fase-{stage}-scroll-{ctx:04x}"
                    poses[key]=b.add("inimigos",slug,f"{label} · tipo {actor:02X} · ficha {rec:02X}",pic,
                        {"state_table_file":fixed(0xf810+2*actor),"actor_init_pointer_file":phys(word(0xf810+2*actor)+2),
                         "graphics_register_files":[phys(a) for a in sites],"record":template["source"],"selector":select,"contexts":[context]},
                        role="enemy.formation.pose",detail={"actor":actor,"record":rec,"attribute":ink,"selection":mode,"origin":list(origin),"parts_y_tile_attr_x":pieces})
                else:
                    contexts=poses[key]["source"]["contexts"]
                    if context not in contexts:contexts.append(context)
                links.append(poses[key])
            seq=[a["id"] for a in links]
            if mode=="ciclo":
                seqkey=actor,ink,ticks,tuple(seq)
                if seqkey not in animations:
                    delay=[round(1000*(j+1)*ticks/60)-round(1000*j*ticks/60) for j in range(len(links))]
                    movie,origin=animate(links,delay,True)
                    animations[seqkey]=b.add("animacoes",f"ator-{actor:02x}-ciclo-{select['cycle']:02x}-cor-{ink:02x}-fase-{stage}-scroll-{ctx:04x}",
                        f"Tipo {actor:02X} · ciclo {select['cycle']:02X} · {len(seq)} quadros a {ticks} atualizações",movie,
                        {"frame_assets":seq,"selector":select,"reader_calls":[phys(a) for a in sites]},extension="png",role="enemy.formation.animation",
                        detail={"actor":actor,"record_cycle":ids,"origin":origin,"ticks_per_frame":[ticks]*len(seq),"rate_hz":60})
                motion=animations[seqkey]["id"]
            else:motion=None
            summary[stage][f"{actor:02x}-{f:02x}-{ctx:04x}"]={"actor":actor,"parameter":f,"scroll_context":ctx,"mode":mode,"attribute":ink,
                "native_record_order":ids,"ticks_per_frame":ticks,"pose_assets":seq,"animation_asset":motion,"selector":select,"occurrences":occ}
        from asset_gradius2_events import extend
        extend(b,stage,native_entries,summary[stage],bounds,phys,scene,cycle,pictures)
        b.add("ondas",f"formacoes-fase-{stage}",f"Fase {stage} · formações e seus desenhos",
                  {"stage":stage,"entries":native_entries,"groups":summary[stage]},
                  {"stage_table_file":fixed(0xf338+2*stage_id),"wave_bank_file":fixed(0xfd62),"body_bank_file":sw_file,
                   "direct_spawn_file":fixed(0xf985),"formation_helper_file":c3(0xae9b)},
                  role="enemy.formation.schedule",detail={"scope":"posições pedidas e formas possíveis no contexto gráfico do trecho de aparição"})
    aimed=[a for a in b.items if a["role"]=="enemy.formation.pose" and a["details"]["actor"] in (9,0x49)]
    frame_table=op(0xb29a,0xb9);wait_table=op(0xb2cd,0xb9)
    assert u16(rom,c3(0xb277))==0xaa2d and u16(rom,c3(0xb2c9))==0xf352
    model={"actor_ids":sorted({a["details"]["actor"] for a in aimed}),"headings":[rom[c3(frame_table+i)] for i in range(8)],
           "fire_delays_by_difficulty":list(rom[c3(wait_table):c3(wait_table)+4]),"frame_assets":[a["id"] for a in aimed],
           "condition":"A rotina compara a altura da nave com a do inimigo e testa o lado de montagem antes de pedir um projétil."}
    b.add("ataques","mira-da-torreta","Canhão de cenário · mira na nave e disparo",model,
          {"select_file":c3(0xb26c),"heading_file":c3(frame_table),"aim_calculation_file":c3(0xaa2d),
           "shot_request_file":c3(0xb2c8),"bullet_creation_file":fixed(0xf352),"delays_file":c3(wait_table)},role="enemy.turret.aim-and-fire")
    b.finish()

if __name__=="__main__":run()

