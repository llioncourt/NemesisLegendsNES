"""Gera candidatos gráficos por máscara normalizada e perfis longitudinais de cenário."""
from PIL import Image,ImageFilter
import numpy as np
import os
from common import *

def mask(path):
    im=Image.open(path).convert("RGBA")
    rect=im.getchannel("A").getbbox()
    if rect is None:return np.zeros(256,bool)
    bit=im.getchannel("A").crop(rect).resize((16,16),Image.Resampling.NEAREST)
    return np.asarray(bit).reshape(-1)>0

def profile(path):
    im=Image.open(path).convert("RGB")
    width,height=im.size
    if height>2*width:im=im.transpose(Image.Transpose.ROTATE_90)
    small=im.resize((96,24),Image.Resampling.BOX);a=np.asarray(small).astype(float)
    diff=np.sqrt(((a-np.median(a,axis=(0,1)))**2).sum(axis=2))
    return (diff>max(10,np.quantile(diff,.45))).reshape(4,6,96).mean(axis=1).T

def object_mask(path):
    with Image.open(ROOT/path) as original:
        if "A" in original.getbands():return mask(ROOT/path)
        ink=np.any(np.asarray(original.convert("RGB"))!=0,axis=2)
    channels=Image.fromarray(ink.astype("uint8")*255);box=channels.getbbox()
    if not box:return np.zeros(256,bool)
    return np.asarray(channels.crop(box).resize((16,16),Image.Resampling.NEAREST)).reshape(256)>0

def composed_shapes():
    forms={"MSX":[],"NES":[]}
    for r in corpus():
        rid=r["id"];b=base(r);items=[]
        if r["platform"]=="MSX":
            for f in (b/"Entities/Enemies"/rid/"actor-types.json",b/"Entities/Bosses"/rid/"bosses.json"):
                if f.is_file():items.extend(read(f))
            if r["game"]=="gradius":items.extend(read(b/"Entities/Player"/rid/"ships.json"))
        else:
            for f in (b/"Graphics/Sprites"/rid/"composed/index.json",b/"Entities/Bosses"/rid/"bosses.json",b/"Entities/Bosses"/rid/"late-encounters.json"):
                if f.is_file():items.extend(read(f))
        for item in items:
            img=item.get("image")
            if img:
                bitmap=object_mask(img)
                if bitmap.any():forms[r["platform"]].append((item["id"],img,bitmap))
    rows=[]
    for src,dst in (("MSX","NES"),("NES","MSX")):
        opposite=forms[dst];bits=np.stack([m for _,_,m in opposite])
        flip=bits.reshape(-1,16,16)[:,:,::-1].reshape(-1,256)
        for ident,img,bitmap in forms[src]:
            s1=(bits&bitmap).sum(axis=1)/(bits|bitmap).sum(axis=1)
            s2=(flip&bitmap).sum(axis=1)/(flip|bitmap).sum(axis=1)
            metric=np.maximum(s1,s2)
            best=np.argsort(-metric,kind="stable")[:4]
            rows.append({"source":ident,"source_image":img,"eligible_opposite_shapes":len(opposite),"candidates":[{"target":opposite[i][0],"target_image":opposite[i][1],"silhouette_iou":round(float(metric[i]),4),"mirror":bool(s2[i]>s1[i])} for i in best],"status":"UNCERTAIN","method":"Silhueta de composição. Alfa quando presente, pixels diferentes do preto nas fichas de fundo preto. A comparação usa o primeiro desenho atribuído à entidade."})
    dump(ROOT/"Comparacao/silhuetas-de-entidades.json",rows)

def align(left,right):
    # Cada faixa tem seis células. Na escala inteira de 600 os bônus e custos são exatos.
    a=np.rint(left*6).astype(np.int16);b=np.rint(right*6).astype(np.int16)
    gain=204-25*np.abs(a[:,None,:]-b[None,:,:]).sum(axis=2,dtype=np.int32)
    table=np.zeros((97,97),np.int32)
    for diagonal in range(2,193):
        i=np.arange(max(1,diagonal-96),min(96,diagonal-1)+1);j=diagonal-i
        match=table[i-1,j-1]+gain[i-1,j-1]
        gap=np.maximum(table[i-1,j],table[i,j-1])-102
        table[i,j]=np.maximum(np.maximum(match,gap),0)
    return round(int(table.max())/(204*96),4)
def main():
    s={"MSX":[],"NES":[]};maps={"MSX":[],"NES":[]}
    for r in corpus():
        b=base(r);rid=r["id"];pl=r["platform"]
        for v in read(b/"Graphics/Sprites"/rid/"index.json"):
            s[pl].append((v["id"],mask(ROOT/v["image"])))
        p=b/"Stages/Maps"/rid/("route-index.json" if pl=="MSX" and r["game"]=="gradius" else "index.json")
        if p.exists():
            for v in read(p):maps[pl].append((v["id"],v["image"],profile(ROOT/v["image"])))
        for p in sorted((b/"Stages/Maps"/rid).glob("observed-*/index.json")):
            v=read(p);maps[pl].append((v["id"],v["gameplay"],profile(ROOT/v["gameplay"])))
    results=[]
    for left,right in (("MSX","NES"),("NES","MSX")):
        ids=[a for a,m in s[right]]
        bits=np.asarray([m for a,m in s[right]])
        flipped=bits.reshape(-1,16,16)[:,:,::-1].reshape(-1,256)
        for a,m in s[left]:
            def iou(b):return (b&m).sum(axis=1)/np.maximum(1,(b|m).sum(axis=1))
            direct=iou(bits);mirrored=iou(flipped);score=np.maximum(direct,mirrored)
            best=np.argsort(-score,kind="stable")[:3]
            results.append({"source":a,"eligible_opposite_sprites":len(ids),"candidates":[{"target":ids[i],"silhouette_iou":round(float(score[i]),4),"mirror":bool(mirrored[i]>direct[i])} for i in best],"status":"UNCERTAIN","method":"silhueta com transparência, escala 16×16 e espelhamento. Índice de busca, identidade da entidade exige evidência funcional."})
    dump(ROOT/"Comparacao/silhuetas.json",results)
    composed_shapes()
    # Reutiliza o cálculo quando duas revisões geram o mesmo perfil.
    unique={(m.tobytes(),n.tobytes()):(m,n) for _,_,m in maps["MSX"] for _,_,n in maps["NES"]}
    mode=os.environ.get("NEMESIS_COMPUTE","auto").lower()
    if mode not in ("cpu","cuda","auto"):raise ValueError("NEMESIS_COMPUTE aceita cpu, cuda ou auto")
    scores={};stage=[];device={"requested":mode,"mode":"CPU","unique_pairs":len(unique)}
    if mode!="cpu":
        try:
            from gpu_terrain import evaluate
            pairs=list(unique.values());values,model=evaluate(pairs)
            checks=sorted(set(np.linspace(0,len(pairs)-1,min(16,len(pairs)),dtype=int)))
            if any(values[i]!=align(*pairs[i]) for i in checks):raise ValueError("Alinhamentos CUDA/CPU distintos")
            scores.update(zip(unique,values));device.update(mode="CUDA",model=model,cpu_reference_pairs=len(checks))
        except (OSError,RuntimeError,AttributeError,ValueError) as error:
            if mode=="cuda":raise
            device["available_cpu_fallback"]=str(error)
    dump(ROOT/"logs/comparacao-gpu.json",device)
    for a,_,m in maps["MSX"]:
        for b,_,n in maps["NES"]:
            key=(m.tobytes(),n.tobytes())
            if key not in scores:scores[key]=align(m,n)
            stage.append({"msx":a,"nes":b,"local_profile_alignment":scores[key],"classification":"UNCERTAIN","measure":"ocupação em quatro faixas ao longo do scroll, alinhamento local com lacunas"})
    dump(ROOT/"Comparacao/estrutura-das-fases.json",stage)
    print("silhuetas",len(results),"pares de terreno",len(stage))
if __name__=="__main__":main()
