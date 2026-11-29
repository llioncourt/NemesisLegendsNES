"""Índice local dos 28 mapas e das capturas de câmera de Gradius de NES."""
from html import escape
from common import ROOT,base,corpus,read,write

def link(file,title):
    return '<a href="../'+escape(file,quote=True)+'">'+escape(title)+'</a>'

def main():
    groups=[];navigation=[]
    for r in (r for r in corpus() if r['platform']=='NES' and r['game']=='gradius'):
        d=base(r)/"Stages/Maps"/r["id"]/"camera";short=r['id'][-8:]
        navigation.append('<a href="#r'+short+'">'+escape(r['name'])+'</a>')
        sections=[]
        for info in read(d/"index.json"):
            s=read(ROOT/info["data"]);rows=[]
            for page in s["pages"]:
                links=[link(page[k],title) for k,title in (("screenshot","Quadro de jogo"),("PPU","PPU"),("RAM","RAM"),("OAM","OAM"))]
                rows.append("<tr><th>"+str(page["page"])+"</th><td>"+str(page["frame"])+"</td><td>"+str(page["camera_pixels"])+"</td><td>"+str(page["sample_page"])+"</td><td>"+str(len(page["native_4x4_blocks_at_same_PPU_position"]))+"</td><td>"+" · ".join(links)+"</td></tr>")
            label='Fase '+str(s["stage"]);heading=label+' · '+str(len(rows))+' páginas'
            maps=link(s["image"],"Abrir mapa integral")+' · '+link(s["source_map"],"Grade da ROM")+' · '+link(s["data"],"Evidências por página")+' · '+link(s["route"],"Registro da transição")
            sections.append('<details id="'+short+'-'+str(s["stage"])+'"><summary>'+heading+'</summary><p>'+maps+'</p><a href="../'+s["image"]+'"><img loading="lazy" alt="Mapa integral da '+label.lower()+'" src="../'+s["image"]+'"></a><div><table><thead><tr><th>Página</th><th>Quadro</th><th>Câmera em pixels</th><th>Página da paleta</th><th>Blocos confirmados</th><th>Evidências</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div></details>')
        groups.append('<section id="r'+short+'"><h2>'+escape(r["name"])+'</h2>'+''.join(sections)+'</section>')
    page='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gradius de NES — mapas e câmera</title><style>body{max-width:69rem;margin:2rem auto;padding:0 1rem;font:16px/1.5 system-ui;color:#19303b;background:#fafbf8}a{color:#005b86}nav{display:flex;flex-wrap:wrap;gap:1em}h2{margin-top:2.1rem}details{border-top:1px solid #afc0c5;padding:.55em 0}summary{font-weight:650;cursor:pointer}img{width:100%;background:#141c23;image-rendering:pixelated}table{border-collapse:collapse}th,td{padding:.36em .65em;border-bottom:1px solid #cdd8d9;text-align:left}details div{overflow:auto}</style>
<main><p><a href="relatorio.html">Relatório</a> · <a href="atlas-fases.html">Gradius II, Salamander e Life Force</a></p><h1>Gradius de NES</h1><p>Em cada página, o mapa combina o terreno da ROM com os padrões CHR e a paleta da captura indicada. A coluna da paleta identifica onde a câmera estava quando os registradores foram lidos. Cada bloco confirmado reúne 16 tiles e seus atributos na mesma posição da PPU.</p><nav>'''+''.join(navigation)+'</nav>'+''.join(groups)+'</main></html>'
    write(ROOT/'Comparacao/gradius-nes.html',page)
if __name__=="__main__":main()
