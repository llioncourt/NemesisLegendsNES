"""Compara sequências da mesma ação no MSX e no NES sem interpolar ou redimensionar os pixels."""
from functools import lru_cache
import numpy as np
from PIL import Image
from common import ROOT

@lru_cache(maxsize=512)
def pixels(filename):
    with Image.open(ROOT/filename) as im:
        rgba=np.array(im.convert("RGBA"))
    mask=rgba[:,:,3]>0
    if mask.all():mask=np.any(rgba[:,:,:3]!=0,axis=2)
    y,x=np.where(mask)
    if not len(y):raise ValueError(filename)
    crop=np.s_[y.min():y.max()+1,x.min():x.max()+1]
    return mask[crop],rgba[crop][:,:,:3]

def outline_match(a,b):
    left,lp=pixels(a["file"]);right,rp=pixels(b["file"])
    if left.shape!=right.shape or not np.array_equal(left,right):return None
    return {"ink_pixels":int(left.sum()),"native_wh":[left.shape[1],left.shape[0]],
            "same_visible_rgb":bool(np.array_equal(lp[left],rp[right]))}

def build(rows,items,index,match):
    ms=next(r for r in rows.values() if r["platform"]=="MSX" and r["game"]=="gradius")
    def squad(r,cat):return [a for a in items if a["rom"]==r["id"] and a["category"]==cat and a["role"].startswith("enemy.squad.")]
    poses=squad(ms,"inimigos")
    for nes in (r for r in rows.values() if r["platform"]=="NES" and r["game"]=="gradius"):
        targets=squad(nes,"animacoes")
        for left in squad(ms,"animacoes"):
            d=left["details"];actor=d["actor"];key=left["id"].rsplit("/",1)[1]
            mark="marcado" in key;marked=3 if mark else 0
            if actor==5:
                action=key.split("-",2)[2].split("-marcado" if mark else "-comum")[0]
                actor_ids={19 if "teto" in action else 7};flag=marked|(128 if "teto" in action else 0)
                label="Andarilho · "+action.replace("chao","chão").replace("-"," para a ")
                basis="O movimento no teto e no chão usa dois quadros por sentido. O MSX possui quatro pares de fichas. O NES seleciona o sentido e aplica o bit vertical ao andarilho do teto."
            elif actor==6:
                actor_ids={6};flag=marked;action="salto";label="Saltador · ciclo de quatro desenhos"
                basis="As rotinas de salto dos dois jogos selecionam os mesmos quatro contornos. No NES os desenhos passam em outra ordem."
            elif actor==8:
                actor_ids={11};flag=0;action="crescimento";label="Rocha · crescimento"
                basis="Os programas de crescimento escolhem quatro tamanhos na mesma ordem. No MSX as primeiras três formas duram dez atualizações cada. No NES duram onze, doze e nove."
            elif actor==10:
                actor_ids={13,14};flag=0;action="ciclo-8";label="Nave em arco · animação"
                basis="O MSX alterna a curvatura da nave entre as entradas. As duas variantes de movimento do NES usam a mesma tabela de quatro fichas. Três dos quatro contornos distintos coincidem. O MSX percorre a tabela de ida e volta."
            else:continue
            for right in targets:
                n=right["details"]
                if n["actor"] not in actor_ids or n["action"]!=action or n["attribute"]!=flag:continue
                L=d["frames"];R=n["frames"]
                pairs=[]
                for i,lid in enumerate(L):
                    group=[]
                    for k,rid in enumerate(R):
                        test=outline_match(index[lid],index[rid])
                        if test:group.append(dict(NES_index=k,NES_asset=rid,**test))
                    if group:pairs.append({"MSX_index":i,"MSX_asset":lid,"NES":group})
                unique_left=set(L);seen={v["MSX_asset"] for v in pairs};seen_n={e["NES_asset"] for v in pairs for e in v["NES"]}
                if actor==10:assert len(seen)==len(seen_n)==3 and len(unique_left)==len(set(R))==4
                else:assert seen==unique_left and seen_n==set(R),(key,right["id"])
                match(left,right,label+(" · variante marcada" if mark else ""),"PARTIAL" if actor==10 else "ADAPTED",
                    "alta para os desenhos e as fases de animação comparadas",basis+
                    f" Conferência no tamanho original, sem espelhamento posterior, com {len(seen)} de {len(unique_left)} formas do MSX alinhadas.",
                    {"scope":"ação gráfica nas fases indicadas","MSX_frame_ids":L,"NES_frame_ids":R,"matched_native_shapes":pairs,
                     "MSX_ticks_per_frame":d["ticks_per_frame"],"NES_ticks":n["ticks"],"last_state_persists":actor==8,
                     "MSX_stages":sorted({x["stage"] for x in d["contexts"]}),"NES_stages":sorted({x["stage"] for x in n["contexts"]})})
        for left in poses:
            aims=[a for a in left["details"]["actions"] if a.startswith("mira-")]
            if not aims:continue
            for action in aims:
                marked=left["details"]["colour"]==8;ceil="teto" in action
                flag=(128 if ceil else 0)|(3 if marked else 0)
                for right in squad(nes,"inimigos"):
                    n=right["details"]
                    if n["actor"]!=(19 if ceil else 7) or n["attribute"]!=flag or action not in n["actions"]:continue
                    attest=outline_match(left,right);assert attest,(left["id"],right["id"])
                    match(left,right,"Andarilho mirando · "+action[5:].replace("chao","chão").replace("-"," para a "),"ADAPTED",
                          "alta para o estado de mira","Os dois jogos comparam a posição horizontal da nave para escolher o desenho. "
                          f"Os {attest['ink_pixels']} pixels de primeiro plano coincidem sem transformação.",
                          dict(attest,MSX_pattern=left["details"]["pattern"],NES_record=n["record"],action=action))

