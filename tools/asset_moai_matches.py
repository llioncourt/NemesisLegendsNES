"""Compara as estátuas de Gradius pelas duas cores que mudam quando a boca se abre."""
from functools import lru_cache
import numpy as np
from PIL import Image
from common import ROOT,read


@lru_cache(maxsize=128)
def rgb(path):
    with Image.open(ROOT/path) as im:return np.asarray(im.convert("RGB"))


def head_colours(closed,opened):
    x=rgb(closed["file"]);y=rgb(opened["file"]);diff=np.any(x!=y,axis=2)
    inks=np.unique(np.vstack((x[diff],y[diff])),axis=0)
    return [ink.tolist() for ink in inks if np.any(ink)]


def head(a,inks):
    arr=rgb(a["file"]);mask=np.zeros(arr.shape[:2],bool)
    for ink in inks:mask|=np.all(arr==ink,axis=2)
    y,x=np.where(mask)
    return mask[y.min():y.max()+1,x.min():x.max()+1]


def compare(left,right):
    h=max(left.shape[0],right.shape[0])+6;w=max(left.shape[1],right.shape[1])+6
    first=np.zeros((h,w),bool);first[3:3+left.shape[0],3:3+left.shape[1]]=left
    best=None
    for dy in range(-3,4):
        for dx in range(-3,4):
            out=np.zeros_like(first)
            out[3+dy:3+dy+right.shape[0],3+dx:3+dx+right.shape[1]]=right
            shared=int(np.sum(first&out));union=int(np.sum(first|out))
            result=(shared/union,-abs(dx)-abs(dy),dx,dy,shared,union)
            if best is None or result>best:best=result
    score,_,x,y,shared,union=best
    return {"common_pixels":shared,"union_pixels":union,"jaccard":round(score,4),"NES_offset_from_MSX_tight_bbox":[x,y]}


def build(rows,index,match):
    ms=next(r for r in rows.values() if r["platform"]=="MSX" and r["game"]=="gradius")
    pre=ms["id"]+"/"
    forms=[(3,2,0,"inclinada com a base à esquerda"),(4,2,2,"inclinada com a base à direita"),
           (5,0,1,"deitada no teto"),(6,5,3,"deitada no chão")]
    for nes in (r for r in rows.values() if r["platform"]=="NES" and r["game"]=="gradius"):
        for typ,row,v,name in forms:
            m=pre+f"inimigos/moai-{typ}-linha-{row:02d}-"
            n=nes["id"]+f"/inimigos/moai-{v}-cenario-00-"
            mi=head_colours(index[m+"fechado"],index[m+"aberto"])
            ni=head_colours(index[n+"closed"],index[n+"opened"])
            for phase,other in (("fechado","closed"),("aberto","opened"),("destruido","broken")):
                l=index[m+phase];r=index[n+other]
                stats=compare(head(l,mi),head(r,ni))
                stats.update(MSX_head_RGB=mi,NES_head_RGB=ni,MSX_type=typ,NES_variant=v,
                             scope="estátua da terceira fase na mesma orientação e estado")
                why=(f"As duas fases têm a estátua {name}, com o mesmo papel no cenário. As rotinas de cada cartucho alternam a boca "
                     f"e trocam a figura após a destruição. As cores dos pixels que a boca altera identificam o contorno da cabeça. "
                     f"Na posição de melhor alinhamento, coincidem {stats['common_pixels']} dos {stats['union_pixels']} pixels da união.")
                match(l,r,"Moai · "+name+" · "+{"fechado":"boca fechada","aberto":"boca aberta","destruido":"destruição"}[phase],
                      "ADAPTED","alta para a forma e o estado",why,stats)
        shot_ms=index[pre+"tiros/aro-do-moai"];shot_nes=index[nes["id"]+"/tiros/aro-do-moai"]
        match(shot_ms,shot_nes,"Aro disparado pelo moai","ADAPTED","alta para o projétil e sua origem",
              "A rotina de tiro do moai no MSX cria o objeto 0E. No NES, as quatro variantes entram no ramo de tiro "
              "dos atores 80–8F. A ficha escolhida nas duas ROMs desenha o projétil circular que sai da estátua.",
              {"MSX_pattern":shot_ms["details"]["pattern"],"MSX_actor":shot_ms["details"]["actor"],
               "NES_record":shot_nes["details"]["record"],"NES_actor_types":[128,129,130,131]})
        match(index[pre+"cenarios/fase-03-moais"],index[nes["id"]+"/cenarios/fase-3"],
              "Terceira fase de Gradius · campo de moais","ADAPTED","alta para o cenário e o conjunto de estátuas",
              "As duas terceiras fases contêm as mesmas quatro formas de moai, que abrem a boca e podem ser destruídas. "
              "O MSX coloca 44 estátuas por roteiro. A edição de NES usa outra disposição e outra paleta.",
              {"scope":"tema, quatro orientações e funcionamento do cenário","MSX_layout":pre+"mapas/fase-03-moais",
               "NES_placements":nes["id"]+"/entidades/moais-fase-3"})


    g2=next(r for r in rows.values() if r["platform"]=="NES" and r["game"]=="gradius2")
    attack=index[g2["id"]+"/ataques/moais-boca-e-aro"]
    places=read(ROOT/attack["file"])["instances"]
    rings=list(dict.fromkeys(a for entry in places for a in entry["shot"]))
    msring=index[pre+"tiros/aro-do-moai"]
    match(msring,index[rings[0]],"Aro do moai · Gradius MSX e Gradius II Famicom","ADAPTED","alta para o projétil",
          "O moai do MSX cria o objeto 0E, cujo descritor aponta para o padrão FC. O moai da quarta fase de Gradius II cria o filho 37, cuja rotina carrega a ficha 44 e alterna dois atributos de cor. Os dois cartuchos desenham o aro disparado pela estátua.",
          {"MSX_actor":msring["details"]["actor"],"NES_record":68,"NES_child":55,"NES_colour_forms":rings,"NES_placements":attack["id"]})
    for typ in range(3,7):
        first=index[pre+f"ataques/moai-{typ}-disparo"]
        match(first,attack,f"Moai {typ-2} do MSX · abertura da boca e disparo em Gradius II","ADAPTED","alta para a mecânica da estátua",
              "Em Gradius do MSX, a rotina abre a boca da estátua e cria o aro na posição definida pelo vetor de disparo. Em Gradius II do NES, o tipo 36 seleciona a matriz da boca e cria o aro 37. O parâmetro da estátua altera o deslocamento de lançamento. O vínculo cobre o ataque e a função dos elementos.",
              {"scope":"abertura da boca e emissão do aro","MSX_shot":msring["id"],"NES_statues":len(places),"NES_colour_forms":rings,
               "NES_muzzle_vectors":sorted({tuple(e["shot_centre_relative_xy"]) for e in places}),"NES_distinct_attack_families":1})

    for r in (r for r in rows.values() if r["platform"]=="NES" and r["game"]=="salamander"):
        nes_attack=index[r["id"]+"/ataques/moais-boca-e-aro"];model=read(ROOT/nes_attack["file"])
        ring=index[model["ring_poses"][0]]
        match(msring,ring,"Aro disparado pelo moai · Gradius MSX e "+r["name"],"ADAPTED","alta para a origem e o desenho do projétil",
              "O objeto 0E de Gradius do MSX e o objeto 5B da sexta fase de Salamander no NES formam aros lançados pelos moais. A rotina do NES seleciona a ficha 4F e muda o atributo de cor em cada atualização.",
              {"MSX_shooter":3,"NES_shooters":[0x55,0x56,0x5c],"NES_shot":model["projectile_actor"],"NES_forms":model["ring_poses"],"NES_colour_cycle":model["ring"]})
        left=index[pre+"ataques/moai-3-disparo"]
        match(left,nes_attack,"Estátua que abre a boca e lança o aro · Gradius e "+r["name"],"ADAPTED","alta para a ação identificada nas duas ROMs",
              "No MSX, a estátua abre a boca e cria um aro no ponto de disparo. Na sexta fase do NES, 13 entradas alteram a boca de estátuas montadas no mapa e três controlam cabeças móveis. As duas rotinas de ataque do NES pedem o mesmo tipo de aro.",
              {"scope":"abertura da boca e criação do aro","MSX_muzzles":[pre+f"ataques/moai-{v}-disparo" for v in range(3,7)],
               "NES_static_placements":nes_attack["details"]["scenery_count"],"NES_mobile_placements":nes_attack["details"]["mobile_count"],
               "NES_visuals":model["mobile_poses"],"NES_ring":ring["id"]})
