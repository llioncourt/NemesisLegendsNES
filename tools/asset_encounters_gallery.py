"""Pranchas e acesso direto aos objetos e às ondas de Salamander, Life Force e Gradius."""
from html import escape
from asset_enemy_gallery import board
from common import ROOT,base,corpus,read,write

def run():
    rows=corpus()
    def group(row,section):return read(base(row)/"AssetsROM"/row["id"]/("index-"+section+".json"))["assets"]
    def one(platform,game):return next(r for r in rows if r["platform"]==platform and r["game"]==game)
    sal=one("MSX","salamander");g1=one("MSX","gradius")
    ms=group(sal,"encontros");old=group(g1,"tiros-moais")
    def get(items,key):return next(a for a in items if a["id"].endswith("/"+key))
    def box(item,label):return ROOT/item["file"],label,0
    def link(item,label):return '<a href="../'+escape(item["file"],quote=True)+'">'+escape(label)+'</a>'
    def show(item):
        return '<a href="../'+escape(item["file"],quote=True)+'"><img loading="lazy" src="../'+escape(item["file"],quote=True)+'" alt="'+escape(item["name"],quote=True)+'"></a>'
    usa=next(r for r in rows if r["name"]=="Life Force (USA)");nes=group(usa,"moais-fase-final")
    def first(items,role):return next(a for a in items if a["role"]==role)
    idx={a["id"]:a for a in ms+nes}
    action=read(ROOT/first(nes,"enemy.moai.mouth-and-ring")["file"])
    case=action["scenery_and_mobile"][0]["drawings"]
    board("salamander-objetos-rom.png","Salamander e Life Force","Objetos do MSX na primeira linha e moais da sexta fase do NES na segunda.",[
        [box(get(ms,"fase-1-tipo-03-linha-02-passo-3"),"Corpo em expansão"),box(get(ms,"fase-2-tipo-16-sprite-0"),"Asteroide · três sprites"),
         box(get(ms,"fase-2-tipo-16-sprite-1"),"Três fragmentos"),box(get(ms,"fase-6-tipo-24-sprite-0"),"Objeto de duas cores")],
        [box(idx[case["fechada"]],"Moai · boca fechada"),box(idx[case["aberta"]],"Moai · boca aberta"),box(idx[action["mobile_poses"][3]],"Moai móvel"),box(idx[action["ring_poses"][0]],"Aro")]],4,(184,136))
    board("aro-moai-cartuchos.png","O aro dos moais","O disparo sai da estátua em cada cartucho. As imagens mantêm os pixels da ROM.",[
        [box(get(old,"moai-3-disparo"),"Gradius · MSX"),box(get(old,"aro-do-moai"),"Aro · MSX"),box(idx[case["aberta"]],"Life Force · NES"),box(idx[action["ring_poses"][0]],"Aro · NES")]],4,(167,145))
    doc=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Encontros de Salamander</title><style>body{max-width:960px;margin:auto;padding:1.5rem;background:#151b24;color:#eef2f6;font:16px/1.55 system-ui}a{color:#a9dafa}img.cover{max-width:100%;height:auto}div.forms{display:flex;flex-wrap:wrap;gap:.6em;align-items:center}.forms img{min-width:32px;max-width:130px;height:64px;object-fit:contain;image-rendering:pixelated}section{margin:2em 0}li{padding:.2em}</style><main><h1>Encontros de Salamander</h1><p><a href="assets-da-rom.html">Inventário</a> · <a href="formacoes-gradius-ii.html">Gradius II do Famicom</a></p><img class="cover" src="salamander-objetos-rom.png" alt="Objetos do MSX e moais do NES"><h2>Objetos nas fases do MSX</h2>']
    for stage in range(1,8):
        tables=[a for a in ms if a["role"]=="enemy.encounter.schedule" and a["details"]["stage"]==stage]
        docs=[(a,read(ROOT/a["file"])) for a in tables]
        count=sum(len(x["entries"]) for a,x in docs)
        doc.append(f'<section><h3>Fase {stage} · {count} entradas nas duas listas de encontros</h3>')
        for a,x in docs:
            doc.append('<p>'+link(a,f"Tipo {x['actor']:02X} · {len(x['entries'])} entradas")+'</p><div class="forms">')
            frames=dict.fromkeys(y for q in x["actions"] for y in [q.get("animation"),*q["poses"]] if y)
            doc.extend(show(idx[k]) for k in frames);doc.append('</div>')
        doc.append('</section>')
    doc+=['<h2>Moais da última fase do NES</h2><p>As 13 estátuas fixas de cada ROM têm a boca e a destruição escritas na nametable. Outras três entradas criam moais móveis. Nos dois casos, o objeto 5B desenha o disparo com a ficha 4F.</p><div class="forms">',
          *[show(idx[k]) for k in list(case.values())+action["mobile_poses"]+[action["ring"]]],'</div><ul>']
    for row in (r for r in rows if r["game"]=="salamander" and r["platform"]=="NES"):
        group_=group(row,"moais-fase-final");m=first(group_,"enemy.moai.mouth-and-ring")
        doc.append('<li>'+link(m,row['name']+" · posições, desenhos e endereços")+'</li>')
    rock=group(usa,"asteroides")
    rc=read(ROOT/first(rock,"enemy.asteroid.split")["file"]);ro={a["id"]:a for a in rock}
    board("asteroides-salamander-msx-nes.png","Asteroides de Salamander","Segunda fase · corpo inteiro e partes selecionadas pelas rotinas de separação.",[
        [box(get(ms,"fase-2-tipo-16-sprite-0"),"MSX · corpo"),box(get(ms,"fase-2-tipo-16-sprite-1"),"MSX · três fragmentos")],
        [box(ro[rc["parent"]],"NES · corpo"),
         box(ro[rc["children"][0]["pose"]],"NES · primeira parte"),box(ro[rc["children"][1]["pose"]],"NES · segunda parte")]],3,(190,135))
    doc.append('</ul><h2>O asteroide da segunda fase</h2><img class="cover" src="asteroides-salamander-msx-nes.png" alt="Asteroide e fragmentos nas duas plataformas"><p>O MSX remove o corpo e cria três fragmentos. No NES, dois fragmentos partem da posição do corpo, que continua em movimento.</p><p>'+link(get(ms,"fase-2-tipo-16"),"Roteiro do MSX")+' · '+link(first(rock,"enemy.asteroid.split"),"Roteiro do NES")+'</p>')
    doc+=['<h2>O disparo no MSX e no NES</h2><img class="cover" src="aro-moai-cartuchos.png" alt="Boca e aro de Gradius do MSX e de Life Force do NES"><p>O moai de Gradius do MSX cria o objeto 0E. As estátuas de Salamander e Life Force do NES criam o objeto 5B. Em Gradius II do Famicom, a quarta fase usa o objeto 37 para o aro. Os três vínculos vêm das instruções que criam o projétil e escolhem seu desenho.</p><a href="assets-em-comum.json">Evidências das correspondências</a></main></html>']
    write(ROOT/"Comparacao/encontros-salamander.html",''.join(doc))
if __name__=="__main__":run()

