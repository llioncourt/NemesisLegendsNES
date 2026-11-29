"""Cenário com a camada animada na posição nativa e catálogo de torretas de Nemesis 3."""
from html import escape
from PIL import Image
from asset_enemy_gallery import board
from common import ROOT,base,corpus,read,write


def run():
    ms=next(r for r in corpus() if r["game"]=="nemesis3");nes=next(r for r in corpus() if r["game"]=="gradius2" and r["platform"]=="NES")
    def items(r,idx):return read(base(r)/"AssetsROM"/r["id"]/("index-"+idx+".json"))["assets"]
    library={a["id"]:a for a in items(ms,"torretas")+items(ms,"cenario-animado")+items(ms,"cenas")+items(nes,"formacoes")}
    def href(key):return "../"+library[key]["file"]
    def load(key):return read(ROOT/library[key]["file"])
    def thumb(key):
        return '<a href="'+escape(href(key),quote=True)+'"><img class="pose" src="'+escape(href(key),quote=True)+'" loading="lazy" alt="'+escape(library[key]["name"],quote=True)+'"></a>'
    def ref(id_,label):return '<a href="'+escape(href(id_),quote=True)+'">'+escape(label)+'</a>'
    def box(id_,label):return ROOT/library[id_]["file"],label,0
    def os(stage):return load(ms["id"]+f"/ondas/torretas-fase-{stage:02d}")
    fc=load(nes["id"]+"/ataques/mira-da-torreta")
    m=os(5)["entries"][0];g=list(dict.fromkeys(fc["frame_assets"]))[:5]
    board("torretas-nemesis3-gradius2.png","Torretas que miram na nave","As três miras de uma montagem no MSX e as cinco formas do canhão no Famicom.",[
        [box(a["msx2"],f"Nemesis 3 · mira {i+1}") for i,a in enumerate(m["aim"])],
        [box(k,f"Gradius II · mira {i+1}") for i,k in enumerate(g)]],5,(174,125))
    head='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Cenários e torretas de Nemesis 3</title><style>
body{max-width:1020px;margin:auto;padding:1.4rem;font:16px/1.5 system-ui;background:#141921;color:#eef1f6}a{color:#addafa}.cover{max-width:100%;height:auto}section{margin:2rem 0}.strip{max-width:100%;overflow-x:auto;background:#080b11}.pan{position:relative;background-repeat:no-repeat;image-rendering:pixelated}.pan img{position:absolute;image-rendering:pixelated}.pose{width:64px;height:64px;object-fit:contain;image-rendering:pixelated;background:#080a0e;margin:2px}summary{cursor:pointer}h3{margin-top:1.6rem}</style><main><h1>Cenários e torretas de Nemesis 3</h1><a href="assets-da-rom.html">Inventário dos cartuchos</a> · <a href="formacoes-gradius-ii.html">Gradius II no Famicom</a><h2>Os cenários em movimento</h2><p>As faixas mostram a camada animada sobre o mapa de caracteres, em MSX1. Role na horizontal para ver todas as colunas. Cada programa abre sua lista de endereços, quadros e coordenadas.</p>'''
    doc=[head]
    for a in (a for a in library.values() if a["role"]=="stage.motion.program"):
        prog=load(a["id"]);st=prog["stage"];left,right=prog["native_scroll_range"];grid=ms["id"]+f"/mapas/fase-{st:02d}";background=ms["id"]+f"/cenarios/fase-{st:02d}"
        first=load(grid)[0][0];doc.append(f'<section><h3>Fase {st} · scroll {left:04X}–{right-1:04X}</h3><p>'+ref(a["id"],"Programa da ROM")+f' · {len(prog["frames"])} passos · {prog["ticks_per_step"]} atualizações por passo · {prog["tile_occurrences"]} posições</p>')
        for part in prog["variants"]:
            k=part["asset"];source=href(k)
            if not part["map_cells"]:
                doc.append('<p>O programa escreve os caracteres abaixo. As colunas de mapa deste trecho usam outros tiles. A prancha mostra os bancos superior, central e inferior.</p>'+thumb(k));continue
            x,y=part["origin_tiles"];w,h=Image.open(ROOT/library[k]["file"]).size
            doc.append(f'<div class="strip"><div class="pan" style="width:{w}px;height:176px;background-image:url(\'{href(background)}\');background-position:{(first-x)*8}px 0"><img src="{source}" loading="lazy" width="{w}" height="{h}" style="left:0;top:{y*8}px" alt="Camada animada da fase {st}"></div></div>')
            doc.append('<small>'+ref(k,"Camada animada com transparência")+' · '+ref(background,"Mapa completo")+'</small>')
        doc.append("</section>")
    doc+=['<h2>Torretas e projéteis</h2><img class="cover" src="torretas-nemesis3-gradius2.png" alt="Torretas do MSX e do Famicom"><p>Nemesis 3 lê o ângulo da nave para selecionar três formas de cano em cada lado. Gradius II do Famicom lê oito setores que selecionam cinco desenhos, com espelhamento. A posição do jogador e o lado da montagem condicionam o disparo nos dois cartuchos.</p>']
    for stage in (2,3,5,7,9,10):
        schedule=os(stage);key=ms["id"]+f"/ondas/torretas-fase-{stage:02d}"
        doc.append(f'<section><h3>Fase {stage} · {len(schedule["entries"])} posições</h3><p>'+ref(key,"Posições, formas e ângulos no cartucho")+'</p>')
        for hw,title in (("msx2","MSX2"),("msx1","MSX1")):
            doc.append(f'<details{" open" if hw=="msx2" else ""}><summary>{title}</summary>')
            collected={}
            for ent in schedule["entries"]:
                for label,keys in (("Mira",ent["aim"]),("Salva",ent.get("firing",[])),
                                   ("Saída da torreta",[ent[k] for k in ("emerging","raised") if k in ent])):
                    if keys:
                        for pose in keys:collected.setdefault(label,{})[pose[hw]]=True
            for label,keys in collected.items():doc.append('<p>'+label+'</p>'+''.join(thumb(k) for k in keys))
            for label,group in (("Projétil",schedule["shots"]),("Objeto antes da transformação",schedule["shells"])):
                if group:doc.append('<p>'+label+'</p>'+''.join(thumb(seq[hw]) for seq in group.values()))
            doc.append('</details>')
        doc.append('</section>')
    doc.append('<a href="verificacao-nemesis3-cenarios-torretas.json">Verificação dos pixels, dos quadros e das entradas</a></main></html>')
    write(ROOT/"Comparacao/nemesis3-cenarios-torretas.html","".join(doc))
if __name__=="__main__":run()

