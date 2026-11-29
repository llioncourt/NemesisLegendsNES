"""Confrontos de terreno por marcos identificáveis, contexto de progressão e música por fase."""
import csv
from html import escape
from PIL import Image,ImageDraw
from common import ROOT,base,corpus,dump,read,rel,write
from visual_compare import align,profile

# Posições na matriz estática de cada cartucho. Um valor vertical mede a distância a partir da base.
CLASSIC=[
    (1,1,.64,.61,"Área vulcânica","Faixas de rocha no teto e no chão, relevo vulcânico com vegetação e cones salientes no setor inferior.","Quantidade e posição dos cones, altura do corredor, desenho do solo e do teto.",.96),
    (2,2,.81,.81,"Formações rochosas suspensas","Colunas flutuantes isoladas no espaço dão lugar a uma formação grande escavada lateralmente. O contorno da cavidade e a sucessão de ilhas coincidem.","Textura, cor, altura das colunas e distância entre os obstáculos.",.97),
    (4,4,.66,.65,"Caverna de terreno invertido","Após o espaço aberto, um teto contínuo concentra saliências e obstáculos suspensos. O segmento retoma invertido o motivo vulcânico do primeiro mapa.","Perfil e distribuição das saliências, desenho do piso e posição dos obstáculos independentes.",.90),
    (7,6,.69,.65,"Corredor celular","Teto e base de tecido irregular delimitam um corredor com grandes obstruções reticuladas e passagens diagonais. As janelas de relevo mostram a repetição da alternância entre os dois lados.","A geometria da malha, aberturas, espessura e extensão do cenário. A operação passa do índice 7 para o 6.",.94)]
SAL=[
    (1,1,.54,.56,"Tecido orgânico","Corredor orgânico, tema da operação e encontro com o chefe cerebral segmentado.","Geometria, extensão, cor do tecido, posição da arena e trajetória da câmera.",.97),
    (2,2,.47,.57,"Campo rochoso vertical","Avanço vertical entre blocos azulados e alaranjados de contorno losangular. O núcleo mecânico com braços giratórios encerra a operação nas duas versões.","Densidade, distribuição das ilhas, segmentos construídos e música. O tema ouvido na operação 2 do NES também aparece na operação 3 do MSX.",.96),
    (6,6,.52,.68,"Fortaleza e núcleo","Progressão vertical em fortaleza, tema musical da operação e confronto tardio com a esfera vascularizada e seu olho inferior.","Extensão, largura do terreno e posição das passagens. O NES usa um corredor contínuo com outra disposição das barreiras e da fuga.",.97)]

def maprow(r,s):
    p=base(r)/"Stages/Maps"/r["id"]
    index=p/("route-index.json" if r["platform"]=="MSX" and r["game"]=="gradius" else "index.json")
    row=next(d for d in read(index) if d["slot"]==s)
    if r["platform"]=="NES" and r["game"]=="gradius":
        validated=read(p/"camera"/f"fase-{s:02d}.json");row.update(image=validated["image"],data=validated["data"])
    return row

def music(r,s):
    msx=r["platform"]=="MSX"
    if msx:p=base(r)/"Validation"/r["id"]/f"world-{s:02d}/sound.tsv"
    else:p=base(r)/"Validation"/r["id"]/f"raster-{s:02d}/audio.tsv"
    with p.open() as f:rows=list(csv.DictReader(f,delimiter="\t"))
    take={0x1b,0x1c,0x1d,0x1e,0x1f,0x20,0x21} if msx else {0x22,0x25,0x28,0x2b,0x2e,0x31,0x34,0x37,0x3a}
    return {"source":rel(p),"calls":[q for q in rows if int(q["stage"])==s-int(not msx) and int(q["command"]) in take]}

def pictures(rows,fractions):
    out=Image.new("RGB",(768,282),"#15191E");draw=ImageDraw.Draw(out);boxes=[]
    for i,(r,ratio) in enumerate(zip(rows,fractions)):
        with Image.open(ROOT/r["image"]) as raw:
            im=raw.convert("RGB");w,h=im.size;vertical=h>2*w
            cw=min(w,440 if not vertical else 256);ch=min(h,220)
            left=round((w-cw)*(ratio if not vertical else .5));top=round((h-ch)*(1-ratio if vertical else .5))
            rect=(left,top,left+cw,top+ch);shot=im.crop(rect);shot.thumbnail((365,192),Image.Resampling.NEAREST)
            x=10+i*384;draw.text((x,8),("MSX" if i==0 else "NES")+f"   Fase {r['slot']}   {w} x {h} px",fill="white")
            out.paste(shot,(x,31));rolled=im.transpose(Image.Transpose.ROTATE_270) if vertical else im
            out.paste(rolled.resize((365,44),Image.Resampling.BOX),(x,225))
            boxes.append({"image":r["image"],"pixel_box":rect,"overview_rotated_clockwise":vertical})
    return out,boxes

def main():
    out=ROOT/"Comparacao/recortes-de-fases";out.mkdir(exist_ok=True)
    records=[];entries=corpus()
    for game,selection in [("gradius",CLASSIC),("salamander",SAL)]:
        msx=next(r for r in entries if r["platform"]=="MSX" and r["game"]==game)
        for st,other,fx,fy,title,kept,changed,confidence in selection:
            src=maprow(msx,st);ev=[]
            for nes in (r for r in entries if r["platform"]=="NES" and r["game"]==game):
                dst=maprow(nes,other);img,boxes=pictures((src,dst),(fx,fy));path=out/f"{game}-{st:02d}-{nes['id']}.png";img.save(path)
                row=dict(msx=src["id"],nes=dst["id"],source_map=src["data"],target_map=dst["data"],plate=rel(path),samples=boxes,
                         profile_alignment=round(float(align(profile(ROOT/src["image"]),profile(ROOT/dst["image"]))),4))
                if game=="gradius":
                    row.update(msx_event=src["comparison"],msx_finish_frame=src["end_frame"],NES_verification=rel(base(nes)/"Validation"/nes["id"]/"terrain-anchors.json"))
                else:
                    row.update(msx_route=rel(base(msx)/"Validation"/msx["id"]/f"world-{st:02d}"/"route.json"),nes_route=rel(base(nes)/"Validation"/nes["id"]/f"raster-{other:02d}"/"capture.json"),
                               msx_boss=msx["id"]+f":boss:{(7 if st==6 else st):02x}",nes_boss=nes["id"]+f":boss:arena-{other:02d}",msx_audio=music(msx,st),nes_audio=music(nes,other))
                    if st==2:row["other_MSX_music_context"]=music(msx,3)
                ev.append(row)
            records.append(dict(msx=src["id"],nes=[v["nes"] for v in ev],name=title,classification="ADAPTED",preserved=kept,modified=changed,confidence=confidence,evidence=ev))
    msx=next(z for z in entries if z["game"]=="nemesis3");nes=next(z for z in entries if z["platform"]=="NES" and z["game"]=="gradius2")
    source=base(msx)/"Stages/Maps"/msx["id"]/"cena-01/cena.json";zone=read(source)
    engine=base(nes)/"Validation"/nes["id"]/"stage-00/f003240.png"
    target=maprow(nes,1);adversary=next(v for v in read(base(nes)/"Entities/Bosses"/nes["id"]/"late-encounters.json") if v["stage"]==1)
    def red_area(f):
        with Image.open(ROOT/f["image"]) as im:
            import numpy as np
            a=np.asarray(im.convert("RGB"))[:175].astype(int)
            return int(((a[:,:,0]>140)&(a[:,:,0]-a[:,:,1]>60)).sum())
    solar=max((k for k in zone["proofs"] if not k["boss_type"]),key=red_area)
    both=Image.new("RGB",(768,443),"#20262b");draw=ImageDraw.Draw(both)
    for k,(label,scene,portrait) in enumerate((("Nemesis 3 | MSX",ROOT/solar["image"],ROOT/zone["boss"]["image"]),("Gradius II | Famicom",engine,ROOT/adversary["image"]))):
        x=k*382+10;draw.text((x,8),label,fill="white")
        with Image.open(scene) as im:
            shot=im.convert("RGB");shot.thumbnail((355,213),Image.Resampling.NEAREST);both.paste(shot,(x,34))
        with Image.open(portrait) as im:
            shot=im.convert("RGBA");shot.thumbnail((355,168),Image.Resampling.NEAREST);both.paste(shot,(x,264),shot)
    img=out/"nemesis3-gradius2-ave-de-fogo.png";both.save(img)
    ev={"msx":zone["id"],"nes":target["id"],"source_map":rel(source),"target_map":target["data"],"plate":rel(img),
        "samples":[{"image":zone["panels"],"sample":solar},{"image":target["image"],"scene":rel(engine),"name_table":rel(engine.with_suffix(".ppu"))}],
        "MSX_boss":zone["boss"],"NES_boss":{"id":adversary["id"],"image":adversary["image"],"hardware":adversary["source"],"validation":adversary["ppu_oam_proof"],"animation":adversary["animation"]}}
    records.append(dict(msx=zone["id"],nes=[target["id"]],name="Sóis e ave de fogo",classification="ADAPTED",confidence=.98,
                        preserved="O campo solar de Nemesis 3 abre com discos em chamas acima e abaixo da nave e culmina numa ave de fogo alada. O mesmo conjunto de ambiente e chefe aparece em Gradius II de Famicom.",
                        modified="A forma e o deslocamento das protuberâncias solares, a disposição dos discos, o desenho da ave e seus movimentos.",evidence=[ev]))
    original=next(r for r in entries if r["game"]=="gradius" and r["platform"]=="MSX")
    armfile=base(original)/"Entities/Enemies"/original["id"]/"tentaculos/entidade.json";arm=read(armfile)[0];src=maprow(original,6);ev=[]
    for target_rom in (r for r in entries if r["game"]=="gradius" and r["platform"]=="NES"):
        dst=maprow(target_rom,5);armn=base(target_rom)/"Entities/Enemies"/target_rom["id"]/"tentaculos/entidade.json";other=read(armn)[0]
        ms=next(z for z in arm["poses"] if z["frame"]==4736);ns=max(other["poses"],key=lambda z:z["oam_matching_segments"])
        plate=Image.new("RGB",(768,282),"#171c25");pen=ImageDraw.Draw(plate)
        for side,(spec,label) in enumerate(((ms,"Gradius | MSX | Fase 6"),(ns,"Gradius | NES | Fase 5"))):
            x=side*384+10;pen.text((x,10),label,fill="white")
            with Image.open(ROOT/spec["image"]) as im:
                im=im.convert("RGBA");im.thumbnail((356,229),Image.Resampling.NEAREST);plate.paste(im,(x,31),im)
            pen.text((x,259),f"Quadro {spec['frame']}",fill="white")
        path=out/("tentaculos-"+target_rom["id"]+".png");plate.save(path)
        ev.append(dict(msx=src["id"],nes=dst["id"],source_map=src["data"],target_map=dst["data"],plate=rel(path),samples=[ms,ns],
                       MSX_entity=arm["id"],NES_entity=other["id"],MSX_record=rel(armfile),NES_record=rel(armn),MSX_trajectory=arm["data"],NES_trajectory=other["data"],
                       NES_route=rel(base(target_rom)/"Validation"/target_rom["id"]/"cnrom-05/percurso.json"),MSX_route=src["comparison"]))
    records.append(dict(msx=src["id"],nes=[p["nes"] for p in ev],name="Campo estelar dos tentáculos",classification="ADAPTED",confidence=.97,
                        preserved="Depois das ondas iniciais, cadeias curvas de segmentos articulados ocupam o campo estelar. Nas duas versões, obstáculos em movimento atravessam o espaço de navegação.",
                        modified="A fase 6 de MSX passa a ser a fase 5 de NES. O MSX desenha os elos no plano de caracteres. O NES usa sprites e separa a colisão dos seis segmentos da grade estática.",evidence=ev))
    from classic_landmarks import groups
    records.extend(groups(entries,out))
    dump(ROOT/"Comparacao/fases-identificadas.json",records)
    cards=[]
    for i,record in enumerate(records):
        items=[]
        for j,ev in enumerate(record["evidence"]):
            cart=next(q for q in entries if ev["nes"].startswith(q["id"]))
            links=[("Mapa de MSX","../"+ev["source_map"]),("Mapa de NES","../"+ev["target_map"]),("Imagem de MSX","../"+ev["samples"][0]["image"]),("Imagem de NES","../"+ev["samples"][1]["image"])]
            details='<details'+(' open' if not j else '')+'><summary>'+escape(cart["name"])+'</summary><img loading="lazy" width="768" height="282" alt="'+escape(record["name"])+'" src="../'+ev["plate"]+'"><p>'+' · '.join('<a href="'+url+'">'+label+'</a>' for label,url in links)+'</p></details>'
            items.append(details)
        ms=record["msx"].rsplit(":",1)[1];ns=record["nes"][0].rsplit(":",1)[1]
        cards.append('<article id="r'+str(i+1)+'"><h2>'+escape(record["name"])+'</h2><p>MSX '+ms+' → NES '+ns+' · ADAPTED</p><p>'+escape(record["preserved"])+'</p><p>'+escape(record["modified"])+'</p>'+''.join(items)+'</article>')
    page='<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Fases identificadas nas duas plataformas</title><style>body{margin:auto;max-width:56rem;background:#11171b;color:#e9efee;font:17px/1.6 system-ui;padding:1.4rem}a{color:#9bdecc}article{border-top:1px solid #42504e;margin-top:2rem}details{padding:.6rem;border:1px solid #42504e}summary{cursor:pointer}img{margin-top:1rem;max-width:100%;height:auto;image-rendering:pixelated}</style><nav><a href="relatorio.html">Relatório</a> · <a href="atlas-fases.html">Atlas de NES</a> · <a href="fases-identificadas.json">Evidências e coordenadas</a></nav><main><h1>Fases identificadas nas duas plataformas</h1><p>Cada edição tem um recorte em orientação original e uma vista ao longo da rolagem.</p>'+''.join(cards)+'</main></html>'
    write(ROOT/"Comparacao/fases-identificadas.html",page)
    print(len(records),sum(len(v["nes"]) for v in records),"confrontos por edição",flush=True)
if __name__=="__main__":main()
