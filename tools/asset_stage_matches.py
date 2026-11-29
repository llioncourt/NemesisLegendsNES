"""Comparação dos cenários e mapas remontados dos cartuchos. As vistas usam coordenadas dos panoramas nativos."""
import io
from collections import Counter
from functools import lru_cache
from html import escape
import numpy as np
from PIL import Image,ImageDraw
from common import ROOT,write,read
from asset_enemy_gallery import font

CLASSIC=[
 (1,1,.64,.61,"Área vulcânica","O relevo rochoso forma um corredor com crateras no chão e saliências no teto. A largura das passagens e a distribuição dos cones mudam."),
 (2,2,.81,.81,"Ilhas rochosas","As ilhas isoladas dão lugar a rochas maiores com cavidades laterais. A formação, a quantidade de blocos e a distância entre os grupos mudam."),
 (3,3,.45,.45,"Campo de moais","As quatro orientações das estátuas, a abertura da boca e o aro lançado organizam o campo de obstáculos. Os cartuchos posicionam as cabeças em distâncias e alturas próprias."),
 (4,4,.66,.65,"Caverna invertida","O relevo vulcânico reaparece no teto. As saliências se projetam para a passagem central. As aberturas e o espaçamento dessas estruturas variam."),
 (6,5,.60,.60,"Campo dos tentáculos","A passagem aberta se enche de núcleos com braços direcionados à nave. O MSX monta os inimigos na grade de caracteres sobre o campo estelar. O NES coloca os elos como sprites. As tabelas de criação e a articulação das duas versões acompanham os panoramas."),
 (7,6,.69,.65,"Corredor celular","A malha celular forma barreiras diagonais entre teto e chão. O MSX usa sua fase interna 7. O NES usa a fase 6, com outro comprimento e outra distribuição de passagens."),
 (8,7,.54,.54,"Corredor da fortaleza","Torres e pilares retangulares avançam para o centro a partir das duas bordas do corredor. As plataformas conservam a sucessão de compartimentos e o mecanismo no final da passagem. O MSX usa a fase interna 8, e o NES usa a fase 7.")]
SAL=[
 (1,1,.54,.56,"Corredor orgânico","As paredes orgânicas da primeira operação levam ao cérebro com olho e tentáculo. A altura do mundo no MSX oferece espaço para movimentos de câmera que mudam a forma do percurso."),
 (2,2,.47,.57,"Campo de asteroides","As duas fases sobem entre ilhas rochosas e asteroides que se dividem. O núcleo mecânico encerra a operação. Os mapas e as regras de fragmentação diferem."),
 (6,6,.52,.68,"Fortaleza e núcleo","As duas fortalezas têm progressão vertical e um globo ramificado com abertura inferior. O NES inclui as paredes móveis da fuga e uma serpente articulada. A relação cobre o terreno e o encontro com o núcleo.")]

@lru_cache(maxsize=40)
def raster(file):
    with Image.open(ROOT/file) as im:return im.convert("RGB")

def terrain_landmark(asset,ceiling):
    art=np.asarray(raster(asset["file"]));h,w=art.shape[:2]
    occupied=(art.reshape(h//8,8,w//8,8,3).max(axis=4)>42).sum(axis=(1,3))>8
    if not ceiling:occupied=occupied[::-1]
    heights=[]
    for col in occupied.T:
        margin=col[:len(col)//2]
        open_space=np.flatnonzero(~margin)
        heights.append(int(open_space[0]) if len(open_space) else len(margin))
    # Uma saliência ocupa várias colunas consecutivas e se destaca das duas margens.
    smooth=np.convolve(heights,[.2]*5,mode="same")
    candidates=range(max(16,len(smooth)//3),len(smooth)-16)
    k=max(candidates,key=lambda i:(smooth[i]-(np.mean(smooth[i-15:i-9])+np.mean(smooth[i+10:i+16]))/2,
                                   smooth[i],-i))
    return [8*k+4,h//2]

def view(asset,fraction,axis,manual=None):
    art=raster(asset["file"]);w,h=art.size;vertical=axis=="Y-"
    cw=min(w,256);ch=min(h,192)
    if manual is None:x=round((w-cw)*(.5 if vertical else fraction));y=round((h-ch)*(1-fraction if vertical else .5))
    else:x=min(w-cw,max(0,manual[0]-cw//2));y=min(h-ch,max(0,manual[1]-ch//2))
    area=(x,y,x+cw,y+ch);crop=art.crop(area)
    pixels=np.asarray(crop);p=pixels.reshape(ch//8,8,cw//8,8,3).max(axis=4)
    mask=(p>42).sum(axis=(1,3))>8
    axis_profile=(mask.mean(axis=1)[::-1] if vertical else mask.mean(axis=0))
    return {"size_px":[w,h],"crop_xyxy":list(area),"axis":axis,"nonempty_tile_ratio_in_crop":round(float(mask.mean()),4),
            "occupied_fraction_per_axis_column":[round(float(v),4) for v in axis_profile]},crop

def build(rows,items,index,match):
    out=ROOT/"Comparacao";records=[]
    for game,specs in (("gradius",CLASSIC),("salamander",SAL)):
        ms=next(r for r in rows.values() if r["game"]==game and r["platform"]=="MSX")
        for m,n,lf,rf,title,note in specs:
            native=game=="gradius" and m==3
            mk="fase-03-moais" if native else f"fase-{m:02d}"
            uid=lambda cart,cat,key:index[cart["id"]+"/"+cat+"/"+key]
            left=uid(ms,"cenarios",mk);lm=uid(ms,"mapas",mk)
            for r in (r for r in rows.values() if r["game"]==game and r["platform"]=="NES"):
                nk=f"fase-{n}";right=uid(r,"cenarios",nk);rm=uid(r,"mapas",nk);extra={};manual1=manual2=None
                if game=="gradius" and m in (1,4):
                    manual1=terrain_landmark(left,m==4);manual2=terrain_landmark(right,m==4)
                if game=="gradius" and m==6:
                    extra.update(MSX_arm_program=uid(ms,"ondas","tentaculos-fase-6")["id"],NES_arm_program=uid(r,"ondas","tentaculos-fase-5")["id"])
                if native:
                    obstacles=read(ROOT/lm["file"])["objects"]
                    l=next(z for z in obstacles if z["type"]==3 and z["row"]>=5)
                    raw=next(a for a in items if a["rom"]==r["id"] and a["role"]=="enemy.moai.closed" and a["details"]["variant"]==0)
                    rr=raw["details"]["instances"][0];manual1=[8*l["distance"],8*l["row"]];manual2=[8*v for v in rr["world_tile"]]
                    extra={"MSX_landmark":{"pose":l["closed_asset"],"spawn_file":l["file_offset"]},
                           "NES_landmark":{"pose":raw["id"],"spawn_file":rr["wave_file"]},
                           "MSX_attack":uid(ms,"ataques","moai-3-disparo")["id"],"NES_attack":uid(r,"tiros","aro-do-moai")["id"]}
                if game=="salamander":
                    extra["original_operation_text"]=uid(ms,"textos",f"operacao-{m}")["id"]
                    if m==1:extra.update(MSX_boss=uid(ms,"chefes","fase-1-cerebro-olho-17")["id"],NES_boss=uid(r,"chefes","fase-1-cerebro")["id"])
                    if m==2:extra.update(MSX_asteroids=uid(ms,"ondas","fase-2-tipo-16")["id"],NES_asteroids=uid(r,"ondas","asteroides-fase-2")["id"])
                    if m==6:extra.update(MSX_boss=uid(ms,"chefes","fase-6-chefe-7-corpo")["id"],NES_boss=uid(r,"arenas","fase-6-nucleo-0")["id"])
                axis="Y-" if game=="salamander" and m in (2,6) else "X+"
                a,crop=view(left,lf,axis,manual1);z,crop2=view(right,rf,axis,manual2)
                label=("Gradius" if game=="gradius" else "Salamander")+" · "+title
                additional={"MSX_map":a,"NES_map":z,"msx_aliases":[lm["id"]],"nes_aliases":[rm["id"]],
                            "scope":"organização do cenário e marcos da fase","links":extra}
                match(left,right,label,"ADAPTED","alta para o cenário",note,additional)
                records.append((label,note,ms,r,left,right,lm,rm,a,z,crop,crop2))
    gallery=['''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mapas comparados diretamente das ROMs</title><style>body{max-width:960px;margin:auto;padding:1.5rem;background:#141921;color:#eff3f7;font:16px/1.55 system-ui}a{color:#aadafa}img{max-width:100%;height:auto;image-rendering:pixelated}section{margin:2.3rem 0}li{padding:.18rem}</style><main><h1>Mapas de Gradius e Salamander</h1><p><a href="assets-da-rom.html">Inventário</a> · <a href="chefe-final-salamander.html">Núcleo e serpente</a></p>''']
    for label in dict.fromkeys(row[0] for row in records):
        batch=[row for row in records if row[0]==label]
        chosen=next(row for row in batch if row[3]["region"]=="USA" and "Rev" not in row[3]["name"])
        _,note,ms,nes,a,b,lm,rm,ad,bd,x,y=chosen
        board=Image.new("RGB",(728,352),"#131923");ink=ImageDraw.Draw(board)
        ink.text((13,7),label,font=font(23),fill="#eff3f7")
        for i,(pic,asset,info,pf) in enumerate(((x,a,ad,"MSX"),(y,b,bd,"NES"))):
            left=12+360*i;top=70;ink.text((left,42),pf+" · "+str(info["size_px"][0])+" × "+str(info["size_px"][1])+" px",font=font(17),fill="#ccd8e3")
            board.paste(pic,(left+(346-pic.width)//2,top));art=raster(asset["file"])
            if info["axis"]=="Y-":art=art.transpose(Image.Transpose.ROTATE_270)
            board.paste(art.resize((346,52),Image.Resampling.BOX),(left,278))
        f="mapas-"+ms["game"]+"-"+str(ad["size_px"][0])+"-"+a["id"].split("/")[-1]+".png"
        buf=io.BytesIO();board.save(buf,"PNG");write(out/f,buf.getvalue())
        gallery+=['<section><h2>'+escape(label)+'</h2><p>'+escape(note)+'</p><img loading="lazy" src="'+f+'" alt="'+escape(label,quote=True)+'"><ul>']
        def links(a,b):return '<a href="../'+a["file"]+'">panorama</a> · <a href="../'+b["file"]+'">mapa de tiles</a>'
        gallery.append('<li>MSX · '+links(a,lm)+'</li>')
        for _,_,_,cart,_,right,_,matrix,_,_,_,_ in batch:gallery.append('<li>'+escape(cart["name"])+' · '+links(right,matrix)+'</li>')
        if label.endswith('Campo dos tentáculos'):gallery.append('<li><a href="tentaculos-gradius.html">Os inimigos articulados que ocupam a passagem em cada plataforma</a></li>')
        gallery.append('</ul></section>')
    write(out/"mapas-diretos-msx-nes.html","".join(gallery)+'</main></html>')

