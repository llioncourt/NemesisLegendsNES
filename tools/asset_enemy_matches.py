"""Correspondências de chefes sustentadas pelo desenho remontado e pela função no encontro."""
import numpy as np
from PIL import Image
from asset_rom import ROOT,read


def silhouette(asset):
    with Image.open(ROOT/asset["file"]) as im:
        rgba=np.asarray(im.convert("RGBA"))
    mask=(rgba[:,:,3]!=0)&(rgba[:,:,:3].max(axis=-1)>40)
    y,x=np.where(mask)
    return mask[y.min():y.max()+1,x.min():x.max()+1]


def geometry(a,b):
    x,y=silhouette(a),silhouette(b)
    # Keep the native resolution. The translation is bounded to the immediate neighborhood
    # of a center alignment and is used only as supporting evidence for an identified organ.
    h,w=max(x.shape[0],y.shape[0])+16,max(x.shape[1],y.shape[1])+16
    left=np.zeros((h,w),bool)
    ay,ax=(h-x.shape[0])//2,(w-x.shape[1])//2
    left[ay:ay+x.shape[0],ax:ax+x.shape[1]]=x
    records=[]
    for dy in range(-7,8):
        for dx in range(-7,8):
            by,bx=(h-y.shape[0])//2+dy,(w-y.shape[1])//2+dx
            patch=left[by:by+y.shape[0],bx:bx+y.shape[1]]
            inter=int(np.count_nonzero(patch&y));union=int(x.sum()+y.sum())-inter
            records.append((inter/union,-abs(dy)-abs(dx),dy,dx,inter,union))
    iou,_,dy,dx,both,total=max(records)
    return {"MSX_visible_size":[x.shape[1],x.shape[0]],"NES_visible_size":[y.shape[1],y.shape[0]],
            "offset_from_center":[dx,dy],"common_visible_pixels":both,"union_visible_pixels":total,
            "Jaccard":round(iou,4),"mask":"alfa não nulo e ao menos um canal RGB acima de 40 em RGB de 8 bits"}


def build(rows,items,index,match):
    def cart(platform,game):return [r for r in rows.values() if r["platform"]==platform and r["game"]==game]
    def get(row,key):return index[row["id"]+"/"+key]
    ms=cart("MSX","gradius")[0]
    sal=cart("MSX","salamander")[0]
    g2=cart("NES","gradius2")[0]
    m=get(ms,"chefes/big-core-5-1")
    n3=cart("MSX","nemesis3")[0]
    bird=get(n3,"chefes/fase-01-chefe-06-abertura-0-luz-1-msx2")
    rush_core=get(n3,"chefes/fase-04-chefe-04-barreira-0-msx2")
    brain=get(sal,"chefes/fase-1-cerebro-olho-17")
    second=get(sal,"chefes/fase-2-chefe-2-corpo")
    globe=get(sal,"chefes/fase-6-chefe-7-corpo")
    def link(a,b,name,scope,why,extra=None,cls="ADAPTED"):
        match(a,b,name,cls,"alta no escopo indicado",why,dict(scope=scope,pixel_comparison=geometry(a,b),**(extra or {})))
    for r in cart("NES","gradius"):
        n=get(r,"chefes/big-core-0-fechado")
        link(m,n,"Big Core · casco, barreira e núcleo","chefe e seus componentes","Ambos os despachantes criam um casco com uma barreira diante do núcleo. O MSX copia três retângulos de caracteres. O NES combina três objetos e alterna a cor do núcleo na abertura.",
             {"MSX_draw_cpu":m["source"]["draw_cpu"],"NES_sync_file":n["source"]["sync_file"],
              "msx_related_states":[a["id"] for a in items if a["rom"]==ms["id"] and a["role"]=="boss.bigcore"],
              "nes_related_states":[a["id"] for a in items if a["rom"]==r["id"] and a["role"]=="boss.bigcore"]})
        ar,br=get(ms,"ataques/big-core-salva"),get(r,"ataques/big-core-salva")
        link(ar,br,"Big Core · salva de quatro tiros","ataque do mesmo chefe",
             "Os criadores de projéteis leem quatro pares de coordenadas relativas ao casco. O MSX alterna dois pares de tiles de tiro. O NES cria quatro instâncias do mesmo metasprite.",
             {"MSX_shot_origins":ar["details"]["offsets_xy"],"NES_shot_origins":br["details"]["offsets_xy"]})
    link(m,get(g2,"chefes/fase-5-big-core"),"Big Core · retorno na fase 5 de Gradius II","casco do chefe",
         "O corpo mecânico tem o mesmo perfil lateral, quatro prolongamentos no sentido do tiro e o canal central de proteção. O primeiro encontro no trecho de chefes do NES preserva o desenho do casco em outra escala de detalhe.",cls="PARTIAL")
    for r in cart("NES","gradius"):
        link(rush_core,get(r,"chefes/big-core-0-fechado"),"Big Core · Nemesis 3 e Gradius","chefe mecânico e seu casco",
             "O quarto tipo do despachante de Nemesis 3 reaparece na sequência da fase 4. O desenho mostra o casco de perfil, quatro canhões frontais, barreiras no eixo horizontal e o núcleo protegido. O Gradius de NES recompõe a mesma disposição usando três objetos.")
    link(rush_core,get(g2,"chefes/fase-5-big-core"),"Big Core · sequências de chefes do MSX e do Famicom","casco remontado",
         "O desenho do casco com canal central reaparece nas sequências de chefes da fase 4 de Nemesis 3 e da fase 5 de Gradius II. A paleta e as articulações externas mudam.",cls="PARTIAL")
    link(bird,get(g2,"chefes/fase-1-ave-asa-0-cabeca-0-patas-2"),"Ave de fogo · Nemesis 3 e Gradius II","corpo, asas e papel no encontro",
         "A primeira fase de ambos termina com uma ave de rapina de fogo voltada para a esquerda. Bico, asa elevada, cauda e pés são desenhados pelos cartuchos. O MSX combina o corpo e o indicador por matrizes. O Famicom alterna nametables, atualiza o desenho da cabeça e escolhe as patas por uma segunda tabela.")
    for r in cart("NES","salamander"):
        b=get(r,"chefes/fase-1-cerebro")
        link(brain,b,"Cérebro de Salamander · primeira fase","corpo e olho",
             "Os dois cartuchos encerram a fase orgânica com um cérebro visto de lado, olho frontal e prolongamento inferior. No MSX o olho tem uma matriz própria. O NES revela o corpo pela alteração gradual de 39 padrões da CHR.",
             {"MSX_eye_shape":brain["details"]["eye_shape"],"NES_reveal":get(r,"animacoes/fase-1-nascimento-do-cerebro")["id"]})
        left_tip=get(sal,"pecas-chefes/fase-1-tentaculo-ponta-00")
        right_tip=get(r,"pecas-chefes/cerebro-braco-ficha-4d")
        link(left_tip,right_tip,"Ponta do tentáculo · cérebro de Salamander","extremidade do braço apontada para a esquerda",
             "Os leitores dos braços do chefe selecionam esta ponta quando o vetor aponta para a esquerda. No MSX, a direção 0 aponta para uma matriz de quatro caracteres. No NES, o ângulo inicial 16 seleciona a ficha 4D da OAM. As duas pontas terminam uma cadeia de elos que se estende e muda de direção.",
             {"msx_extension":get(sal,"chefes/fase-1-cerebro-braco-3")["id"],
              "nes_extension":get(r,"chefes/fase-1-cerebro-braco-6")["id"]})
        n=get(r,"chefes/fase-2-nucleo")
        link(second,n,"Chefe mecânico de Salamander · segunda fase","corpo central no plano de fundo",
             "Na segunda fase vertical dos dois jogos, o corpo central ocupa oito por oito tiles e tem um núcleo circular entre duas estruturas laterais. Cada ROM fornece a própria grade, os padrões e as cores.",cls="PARTIAL")
    link(brain,get(g2,"chefes/fase-5-cerebro"),"Cérebro de Salamander · retorno em Gradius II","desenho do corpo",
         "A silhueta, os sulcos, a base estreita e a cauda do cérebro reaparecem no segundo encontro da sequência de chefes de Gradius II. O material disponível dessa página mostra a camada de fundo.",cls="PARTIAL")
    link(globe,get(g2,"chefes/fase-5-esfera"),"Chefe esférico · Salamander e Gradius II","corpo esférico e ramificações",
         "O encontro especial da sexta fase do MSX e a quarta página de chefes da fase 5 do NES desenham uma esfera de 128 por 128 pixels com uma área luminosa, núcleo exposto e filamentos internos. O centro vulnerável muda de lugar e a paleta e o traçado foram refeitos.",cls="PARTIAL")


    left=get(sal,"ondas/fase-2-tipo-16")
    sm=read(ROOT/left["file"])
    for nr in cart("NES","salamander"):
        right=get(nr,"ondas/asteroides-fase-2");nm=read(ROOT/right["file"])
        match(left,right,"Asteroide que se divide · segunda fase de Salamander","PARTIAL","alta para o encontro e a fragmentação",
              "Nos dois cartuchos, um asteroide cinza da segunda fase vertical se divide em objetos menores. No MSX, três sprites compõem o corpo 16. A rotina de impacto remove o pai e pede três filhos 0F, com deslocamentos distintos. No NES, o ator 3A pede dois filhos 3B na sua posição e continua em movimento. As figuras e a regra de divisão diferem.",
              {"MSX_parent":sm["actions"][0]["poses"][0],"MSX_children":sm["actions"][1]["poses"][0],"MSX_placements":len(sm["entries"]),
               "NES_parent":nm["parent"],"NES_child_poses":[x["pose"] for x in nm["children"]],"NES_placements":len(nm["large"]),
               "MSX_child_offsets":sm["actions"][1]["child_offsets_xy"],"NES_child_offsets":[x["offset_xy"] for x in nm["children"]],"scope":"aparência do asteroide, contexto na fase e separação em peças"})

    nes_turret=get(g2,"ataques/mira-da-torreta")
    nes_action=read(ROOT/nes_turret["file"])
    for stage in (2,3,5,7,9,10):
        schedule=get(n3,f"ondas/torretas-fase-{stage:02d}")
        source=read(ROOT/schedule["file"]);candidate=source["entries"][0]
        standard=source["actor"]==13
        scope="torreta fixa que escolhe o ângulo pelo jogador, atualiza o cano e dispara"
        detail={"scope":scope,"MSX_actor":source["actor"],"MSX_stage":stage,"MSX_placements":len(source["entries"]),
                "MSX_aim":[q["msx1"] for q in candidate["aim"]],"NES_aim":nes_action["frame_assets"],
                "MSX_sight_reader":{"bank":3,"cpu":0xb348},"MSX_aim_threshold":source["aim_threshold"],
                "MSX_shape_reader":{"bank":2,"cpu":0x90be},"MSX_shots":source["shots"],"NES_actor_ids":nes_action["actor_ids"]}
        why="Nos dois jogos a posição da nave determina para onde o cano aponta. A montagem no cenário afeta o setor em que a torreta consegue atirar. O MSX seleciona três matrizes por lado. O NES usa cinco fichas de sprite para oito setores e aplica o espelhamento da montagem."
        if stage==2:
            why+=" O MSX acrescenta poses de disparo e uma sequência de até três projéteis com origens próprias."
            detail["MSX_firing"]=[q["msx1"] for q in candidate["firing"]]
        if stage==7:
            why+=" O objeto 2F do MSX dá lugar à torreta 2D. A correspondência começa quando a torreta ergue o cano."
            detail["MSX_child_actor"]=45
        match(schedule,nes_turret,f"Torreta que mira na nave · Nemesis 3, fase {stage}, e Gradius II","ADAPTED" if standard else "PARTIAL","alta para a função de mira e disparo",why,detail)

    for nr in cart("NES","salamander"):
        room=get(nr,"arenas/fase-6-nucleo-0")
        match(globe,room,"Globo com ramificações e núcleo inferior · Salamander","PARTIAL","alta para o componente visual",
              "Ambas as sextas fases montam um globo cercado por ramificações com uma abertura na metade inferior. No MSX, o despachante do chefe 7 seleciona uma matriz de caracteres. No NES, o objeto 66 altera doze tiles dentro do globo da página 24. O núcleo, a paleta e as ramificações têm desenhos diferentes.",
              {"scope":"corpo esférico e posição relativa do núcleo","MSX_shape_ids":globe["source"]["shape_ids"],"NES_pulse":get(nr,"animacoes/fase-6-nucleo")["id"],
               "NES_room_page":room["source"]["map_page"],"NES_writes":room["source"]["writes_xy_tile_file"],"excluded_from_match":"a serpente, os ataques e a identidade integral do encontro"})
