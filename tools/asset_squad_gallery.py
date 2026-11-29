"""Mostra os quadros correspondentes de Gradius e permite ver as taxas nativas das duas animações."""
import html
from common import ROOT,base,corpus,read,write
from asset_enemy_gallery import board

def run():
    out=ROOT/"Comparacao";rows=corpus()
    ms=next(r for r in rows if r["platform"]=="MSX" and r["game"]=="gradius")
    nes=next(r for r in rows if r["platform"]=="NES" and r["game"]=="gradius" and r["region"]=="USA")
    def assets(r):return read(base(r)/"AssetsROM"/r["id"]/"index-esquadroes.json")["assets"]
    left=assets(ms);right=assets(nes);idx={a["id"]:a for a in left+right}
    relations=[m for m in read(out/"assets-em-comum.json") if m["msx"] in idx and m["nes"] in idx and m["detail"].get("matched_native_shapes")]
    href=lambda a:"../"+a["file"]
    def img(a):return '<a href="'+href(a)+'"><img src="'+href(a)+'" alt="'+html.escape(a["name"],quote=True)+'"></a>'
    sections=[];images=[[],[]]
    chosen=[("Andarilho no chão",5,"chao-direita",7),("Andarilho no teto",5,"teto-esquerda",19),("Saltador",6,"ciclo",6),
            ("Rocha que cresce",8,"crescimento",11),("Nave em arco",10,"ciclo",13)]
    for title,typ,action,actor in chosen:
        relation=next(m for m in relations if idx[m["msx"]]["details"]["actor"]==typ and "-"+action+"-comum" in m["msx"] and idx[m["nes"]]["details"]["actor"]==actor)
        a,z=idx[relation["msx"]],idx[relation["nes"]]
        seq=relation["detail"]["matched_native_shapes"];sample=seq[-1] if typ==8 else seq[0]
        images[0].append((ROOT/idx[sample["MSX_asset"]]["file"],title,5))
        images[1].append((ROOT/idx[sample["NES"][0]["NES_asset"]]["file"],title,5))
        sections.append("<h2>"+title+"</h2><p>"+html.escape(relation["evidence"])+"</p><div class=pair>"+
                        "<figure>"+img(a)+"<figcaption>MSX</figcaption></figure><figure>"+img(z)+"<figcaption>NES</figcaption></figure></div>")
        cells=[]
        for name,values in [("MSX",a["details"]["frames"]),("NES",z["details"]["frames"])]:
            cells.append('<div class="strip"><b>'+name+"</b>"+"".join(img(idx[key]) for key in values)+"</div>")
        sections.append("".join(cells))
    board("esquadroes-msx-nes.png","Inimigos de Gradius","Acima, o MSX. Abaixo, o NES. Cada coluna alinha um mesmo quadro, ampliado 5×.",images,5,(174,133))
    records=[]
    for plat,group in (("MSX",left),("NES",right)):
        for a in group:
            if a["category"]!="ondas":continue
            s=read(ROOT/a["file"]);st=s["stage"]
            desc=(f'{s["count_commands"]} comandos com {s["count_requested_members"]} entradas possíveis' if plat=="NES" else
                  f'{len(s["sectors_32_columns"])} setores e {len(s["context"])} tipos de inimigo nos geradores lidos')
            records.append(f'<tr><td>{plat}</td><td>{st}</td><td>{desc}</td><td><a href="{href(a)}">Abrir roteiro</a></td></tr>')
    doc="""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Esquadrões de Gradius</title>
<style>body{max-width:900px;margin:auto;padding:24px;background:#111720;color:#e5edf0;font:16px/1.5 system-ui,sans-serif}a{color:#9bd8ff}h2{margin-top:2em}.pair,.strip{display:flex;align-items:center;gap:1em;flex-wrap:wrap}.pair figure{margin:.3em;text-align:center}.pair img,.strip img{width:64px;height:64px;object-fit:contain;background:#040608;image-rendering:pixelated}.pair img{width:96px;height:96px}table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #485565;text-align:left;padding:.45em}figure a,.strip a{display:block}.strip b{min-width:45px}.strip{margin-top:.5em}</style>
<h1>Esquadrões de Gradius</h1><p><a href="inimigos-e-chefes.html">Galeria de inimigos e chefes</a> · <a href="assets-em-comum.csv">Comparações nas quatro edições do NES</a></p>
<p>Os pares animados usam o ritmo de cada cartucho. As tiras abaixo de cada par mostram os desenhos na ordem em que o jogo os seleciona. A edição de NES apresentada é a americana.</p>"""
    write(out/"esquadroes.html",doc+"".join(sections)+"<h2>Roteiros de aparecimento</h2><table><tr><th>Plataforma</th><th>Fase</th><th>Conteúdo</th><th>Dados da ROM</th></tr>"+"".join(records)+"</table></html>")

if __name__=="__main__":run()

