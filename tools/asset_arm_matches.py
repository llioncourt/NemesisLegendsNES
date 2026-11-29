"""Correspondência dos núcleos com braços de Gradius, das configurações de criação e das fases."""
from html import escape
from io import BytesIO
from PIL import Image,ImageDraw
from common import ROOT,read,write
from asset_enemy_gallery import font


def build(rows,items,index,match):
    ms=next(r for r in rows.values() if r["platform"]=="MSX" and r["game"]=="gradius")
    carts=[r for r in rows.values() if r["platform"]=="NES" and r["game"]=="gradius"]
    def obj(r,cat,key):return index[r["id"]+"/"+cat+"/"+key]
    m=obj(ms,"ondas","tentaculos-fase-6");native=read(ROOT/m["file"])
    variants=((1,"0","superior"),(2,"1","inferior"),(3,"1-0","superior e inferior"),(3,"0-1","superior e inferior"))
    for cart in carts:
        n=obj(cart,"ondas","tentaculos-fase-5");program=read(ROOT/n["file"]);occ=program["placements"]
        match(m,n,"Gradius · encontro dos núcleos com tentáculos","ADAPTED","alta",
            "Os dois programas criam um núcleo com um ou dois braços que se orientam pela nave. No MSX são matrizes de caracteres presas ao corpo. No NES a rotina move seis segmentos por braço e distingue o elo que recebe dano.",
            {"scope":"programa de criação e articulação do inimigo","MSX_stage":6,"NES_stage":5,"MSX_table":native["sequence_masks"],
             "NES_placement_count":len(occ),"NES_arms_requested":sum(len(e["arm_order"]) for e in occ),
             "MSX_graphics":[m["source"]["table"],m["source"]["native_painter"]],"NES_graphics":[n["source"]["arm_solver"],n["source"]["head_selector"]]})
        left=obj(ms,"tiros","tiro-do-tentaculo");right=obj(cart,"tiros","tiro-do-tentaculo")
        match(left,right,"Gradius · projétil disparado pelo tentáculo","ADAPTED","alta",
              "O braço do MSX tem quarenta posições de saída para a bala, uma por desenho. O NES lê as coordenadas do último elo e coloca o tiro oito pixels antes em cada eixo. A criação ocorre no braço do mesmo inimigo.",
              {"scope":"projétil do apêndice articulado","MSX_shot_routine":left["source"]["shoot"],"MSX_muzzles":native["projectile_origins"],
               "NES_shot_routine":right["source"]["shoot"],"NES_parent_segment":5,"NES_offset":[-8,-8]})
        for mask,ns,title in variants:
            a=obj(ms,"inimigos","tentaculo-configuracao-"+str(mask));b=obj(cart,"inimigos","tentaculo-montagem-"+ns)
            match(a,b,"Gradius · núcleo com braço "+title,"ADAPTED","alta para a configuração",
                "Os parâmetros nativos ativam os braços nas mesmas posições em relação ao núcleo. O MSX escolhe o desenho inteiro de cada braço pela mira. O NES soma o deslocamento de cada segmento ao anterior.",
                {"scope":"montagem e quantidade dos braços","MSX_mask":mask,"MSX_table_indices":[j for j,value in enumerate(native["sequence_masks"]) if value==mask],
                 "NES_native_arm_order":ns,"NES_wave_member_files":[z["file_offset"] for z in occ if "-".join(map(str,z["arm_order"]))==ns],
                 "MSX_axes":"x e y em tiles de 8 pixels após a leitura do deslocamento","NES_axes":"posição própria em pixels para cada segmento"})
    us=next(r for r in carts if r["name"]=="Gradius (USA)");out=ROOT/"Comparacao"
    board=Image.new("RGB",(780,407),"#141a23");ink=ImageDraw.Draw(board)
    ink.text((15,8),"Gradius · núcleos com tentáculos",font=font(25),fill="#eff3f7")
    for j,(r,images) in enumerate(((ms,[obj(ms,"inimigos","tentaculo-configuracao-"+str(k)) for k in (1,2,3)]),
                                    (us,[obj(us,"inimigos","tentaculo-montagem-"+k) for k in ("0","1","1-0")]))):
        l=14+j*392;ink.text((l,46),("MSX · fase 6" if j==0 else "NES · fase 5"),font=font(19),fill="#b6daec")
        for i,a in enumerate(images):
            with Image.open(ROOT/a["file"]) as fp:pic=fp.convert("RGBA")
            scale=2;pic=pic.resize((pic.width*scale,pic.height*scale),Image.Resampling.NEAREST)
            cx=l+121*i+57;board.paste(pic,(cx-pic.width//2,221-pic.height//2),pic)
            label=("Superior","Inferior","Os dois")[i];box=ink.textbbox((0,0),label,font=font(15))
            ink.text((cx-(box[2]-box[0])//2,379),label,font=font(15),fill="#d8dfe8")
    buf=BytesIO();board.save(buf,"PNG");write(out/"gradius-tentaculos-msx-nes.png",buf.getvalue())
    def link(a,name):return '<a href="../'+escape(a["file"],quote=True)+'">'+escape(name)+'</a>'
    def thumb(a,label):return '<figure><a href="../'+a["file"]+'"><img loading="lazy" src="../'+a["file"]+'" alt="'+escape(label)+'"></a><figcaption>'+escape(label)+'</figcaption></figure>'
    doc=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Tentáculos de Gradius no MSX e no NES</title><style>body{max-width:960px;margin:auto;padding:2rem;background:#141a23;color:#eff3f7;font:17px/1.55 system-ui}a{color:#9fdafb}img{max-width:100%;height:auto;image-rendering:pixelated}figure{display:inline-block;margin:1rem 1rem 1rem 0}figure img{min-height:64px}summary{cursor:pointer}small{color:#c4d2df}</style><main><p><a href="assets-da-rom.html">Inventário</a> · <a href="mapas-diretos-msx-nes.html">Mapas</a></p><h1>Os tentáculos de Gradius</h1><img src="gradius-tentaculos-msx-nes.png" alt="Núcleo com braço superior, inferior e ambos em cada plataforma"><h2>MSX · sexta fase</h2><p>O banco 10 guarda cinco matrizes de núcleo e quarenta de braço. A largura, a altura e o deslocamento da matriz situam cada braço no corpo. As dezesseis posições da tabela de criação selecionam o braço superior, o inferior ou ambos. '+link(m,"Tabela de criação, mira e matrizes")+'.</p>']
    for side in (0,1):doc.append(thumb(obj(ms,"animacoes","tentaculo-mira-"+str(side)),("Superior","Inferior")[side]+" · ajuste a um setor de mira fixo"))
    doc.append('<p>Nas duas animações do MSX, os dois bits baixos de R valem 1 e a apresentação usa 60 Hz. O programa registra os demais valores de mira e duração.</p><details><summary>Quarenta seletores de cada braço, montados com o núcleo</summary>')
    for side in (0,1):
        for n in range(40):doc.append(thumb(obj(ms,"inimigos",f"tentaculo-articulado-{side}-{n:02d}"),("Superior","Inferior")[side]+" · "+str(n)))
    doc.append('</details><h2>NES · quinta fase</h2><p>Em cada edição, vinte comandos pedem trinta braços. Cada braço tem seis segmentos. O terceiro é vulnerável e o sexto escolhe o desenho da cabeça pela direção. A animação abaixo fixa a posição do núcleo e da nave para mostrar como as peças se articulam nas mesmas condições em cada cartucho.</p>')
    for r in carts:
        doc.append('<details'+(' open' if r==us else '')+'><summary>'+escape(r["name"])+'</summary><p>'+link(obj(r,"ondas","tentaculos-fase-5"),"Vinte criações, projétil e limites de movimento")+'</p>')
        for _,k,label in variants:
            doc.append(thumb(obj(r,"animacoes","bracos-dirigidos-"+k),"Braço "+label)+" "+link(obj(r,"entidades","tentaculo-geometria-"+k),"Coordenadas e condições"))
        doc.append('</details>')
    write(out/"tentaculos-gradius.html","".join(doc)+'<p><a href="verificacao-tentaculos-diretos.json">Verificação da composição a partir das duas arquiteturas</a></p></main></html>')

