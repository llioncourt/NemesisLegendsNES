"""Comparação sistemática da tinta visível de figuras já compostas, em pixels nativos."""
from collections import Counter,defaultdict
import csv,io
import numpy as np
from asset_rom import *

CATEGORIES={"naves","satelites","tiros","metasprites","inimigos","chefes","powerups","efeitos","pecas-chefes","objetos-de-cenario","formacoes-chefes","ataques"}
TRANSFORMS=("original","espelho horizontal","espelho vertical","rotação 180°")
def variant(grid,i):
    return grid[::(-1 if i&2 else 1),::(-1 if i&1 else 1)]

def indexed(colours,mask):
    # Relabel each RGB in order of first appearance; zero is the transparent outline.
    rgb=colours.astype(np.uint32)
    values=(rgb[:,:,0]<<16)|(rgb[:,:,1]<<8)|rgb[:,:,2]
    packed=np.zeros(mask.shape,dtype=np.uint16)
    _,pos,labels=np.unique(values[mask],return_index=True,return_inverse=True)
    rank=np.empty(len(pos),np.uint16);rank[np.argsort(pos)]=np.arange(1,len(pos)+1)
    packed[mask]=rank[labels]
    return packed.tobytes()

def build():
    by=defaultdict(lambda:{"MSX":[],"NES":[]})
    counted=Counter();blank=Counter()
    for row in corpus():
        plat=row["platform"]
        for a in read(base(row)/"AssetsROM"/row["id"]/"lista.json")["assets"]:
            if a["category"] not in CATEGORIES or not a["file"].endswith(".png"):continue
            counted[plat]+=1
            with Image.open(ROOT/a["file"]) as fig:rgba=np.array(fig.convert("RGBA"))
            alpha=rgba[:,:,3]
            mask=alpha!=0 if np.any(alpha==0) else np.any(rgba[:,:,:3]!=0,axis=2)
            yy,xx=np.nonzero(mask)
            if not len(xx):blank[plat]+=1;continue
            win=np.s_[yy.min():yy.max()+1,xx.min():xx.max()+1]
            m=mask[win];rgb=rgba[win][:,:,:3]
            options=[variant(m,i).tobytes() for i in range(4)]
            # Shape and crop dimensions remain in native pixels for every comparison.
            key=m.shape,min(options)
            by[key][plat].append((a,m,rgb))
    groups=[];native={};pairs=[];directory=ROOT/"Comparacao"
    for (shape,key),sides in sorted(by.items()):
        if not sides["MSX"] or not sides["NES"]:continue
        h,w=shape
        group="forma-"+sha(bytes(str(shape),"ascii")+key)[:20];hits=0
        for left,m,colour in sides["MSX"]:
            for right,n,rgb in sides["NES"]:
                states=[i for i in range(4) if np.array_equal(m,variant(n,i))]
                chosen=min(states,key=lambda i:(indexed(colour,m)!=indexed(variant(rgb,i),m),i))
                target=variant(rgb,chosen)
                partition=indexed(colour,m)==indexed(target,m)
                same_rgb=bool(np.array_equal(colour[m],target[m]))
                native_count=int(m.sum());hits+=1
                prs={"shape_id":group,"msx":left["id"],"nes":right["id"],"transform_on_nes":TRANSFORMS[chosen],
                     "native_position_mask_equal":0 in states,"aligned_colour_regions_equal":partition,
                     "aligned_rgb_equal":same_rgb,"width":w,"height":h,"foreground_pixels":native_count}
                pairs.append(prs)
                if 0 in states and right["category"]=="satelites" and left["category"]=="satelites":
                    native[(left["id"],right["id"])]=dict(width=w,height=h,foreground_pixels=native_count)
        groups.append({"id":group,"width":w,"height":h,"foreground_pixels":int(sum(key)),
                       "files_by_platform":{plat:[a["id"] for a,_,_ in group_] for plat,group_ in sides.items()},"pair_count":hits})
    pairs.sort(key=lambda p:(-p["foreground_pixels"],p["msx"],p["nes"]))
    report={"categories":sorted(CATEGORIES),"input_files":dict(counted),"empty":dict(blank),
        "all_nonempty_cross_pairs_tested":(counted["MSX"]-blank["MSX"])*(counted["NES"]-blank["NES"]),
        "classes_with_a_counterpart":len(groups),"pairs_with_a_counterpart":len(pairs),
        "pairs_equal_at_native_orientation":sum(p["native_position_mask_equal"] for p in pairs),
        "method":"Contorno no tamanho nativo, recortado apenas pelas margens vazias. Compara os quatro espelhamentos e testa a distribuição das cores. As imagens opacas usam o fundo preto. Figuras com mesma geometria podem exercer funções diferentes.",
        "groups":groups}
    dump(directory/"formas-em-comum.json",report)
    out=io.StringIO(newline="");writer=csv.DictWriter(out,fieldnames=list(pairs[0]))
    writer.writeheader();writer.writerows(pairs);write(directory/"formas-em-comum.csv",b"\xef\xbb\xbf"+out.getvalue().encode("utf8"))
    return native,report

if __name__=="__main__":
    _,result=build()
    print(result["input_files"],result["classes_with_a_counterpart"],result["pairs_with_a_counterpart"])

