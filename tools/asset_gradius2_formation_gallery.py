"""Galeria das formações e dos seletores de mira, com fichas e ocorrências clicáveis."""
from html import escape
from common import ROOT,corpus,base,read,write
from asset_enemy_gallery import board

def run():
    nes=next(r for r in corpus() if r["game"]=="gradius2" and r["platform"]=="NES")
    msx=next(r for r in corpus() if r["game"]=="gradius2" and r["platform"]=="MSX")
    root=base(nes)/"AssetsROM"/nes["id"];mr=base(msx)/"AssetsROM"/msx["id"]
    out=ROOT/"Comparacao";assets=read(root/"index-formacoes.json")["assets"];ms=read(mr/"index-inimigos-de-cenario.json")["assets"]
    idx={a["id"]:a for a in assets+[obj for section in ("ave-de-fogo","chefes-de-fundo") for obj in read(root/("index-"+section+".json"))["assets"]]};modes={"roteiro":"Desenhos do roteiro","ciclo":"Animação","direcao":"Direção de voo","mira":"Posições de mira","abertura":"Abertura da arma","sorteio":"Formas de entrada"}
    def href(a):return "../"+a["file"]
    def pic(a,alt=None):
        return '<a href="'+escape(href(a),quote=True)+'"><img loading="lazy" alt="'+escape(alt or a["name"],quote=True)+'" src="'+escape(href(a),quote=True)+'"></a>'
    def get(ca,actor,rec=None):
        return next(a for a in assets if a["category"]==ca and a["details"]["actor"]==actor and (rec is None or a["details"]["record"]==rec))
    row=[]
    for typ,k,name in [(3,8,"Formação 03"),(4,12,"Formação 04"),(6,23,"Nave direcional"),(9,32,"Canhão de mira"),(11,0xaf,"Arma se abrindo"),(52,0xc1,"Cristal da fase 3")]:
        row.append((ROOT/get("inimigos",typ,k)["file"],name,4))
    aims=[a for a in ms if a["role"]=="enemy.turret.aim" and a["details"]["stage"]==0 and a["details"]["side"]==1]
    aims=sorted(aims,key=lambda a:a["details"]["aim"])
    nes_aims=[get("inimigos",9,code) for code in range(0x1e,0x23)]
    board("formacoes-gradius-ii.png","Gradius II · Famicom","Seis desenhos remontados a partir das peças, da paleta e dos bancos da fase.",[row],6,(147,138))
    def strip(group):return '<div class="strip">'+''.join(pic(a) for a in group)+'</div>'
    chunks=['<h1>Gradius II · formações do Famicom</h1><p><a href="inimigos-e-chefes.html">Inimigos e chefes</a> · <a href="assets-da-rom.html">Inventário dos cartuchos</a></p>',
            '<img class="board" src="formacoes-gradius-ii.png" alt="Seis formas remontadas do Famicom">',
            '<h2>O canhão que mira na nave</h2><p>As duas rotinas calculam a direção até a nave, escolhem o desenho do cano e verificam o lado de montagem antes de disparar. No MSX, esta montagem usa seis posições. No Famicom, a tabela de oito direções reutiliza cinco desenhos.</p>',
            '<h3>Gradius 2 · MSX</h3>'+strip(aims),'<h3>Gradius II · Famicom</h3>'+strip(nes_aims)]
    for group in (ms,assets):
        evidence=next(a for a in group if a["role"]=="enemy.turret.aim-and-fire");chunks.append('<a class="ref" href="'+href(evidence)+'">Rotina e poses · '+('MSX' if group is ms else 'Famicom')+'</a>')
    def wave(actor,name,stage=None):
        return next(a for a in assets if a.get("details",{}).get("actor")==actor and a["details"].get("state")==name and (stage is None or a["details"]["stage"]==stage))
    line=lambda a,label:(ROOT/a["file"],label,0)
    statues=next(a for a in assets if a["role"]=="enemy.moai.mouth-and-ring")
    closed,opened=None,None
    for e in read(ROOT/statues["file"])["instances"]:
        if e["mouth_closed"]!=e["mouth_open"]:
            closed,opened=idx[e["mouth_closed"]],idx[e["mouth_open"]];break
    evidence=[[line(wave(0x1c,"Erupção · passo 12"),"Erupção solar"),line(wave(0x35,"Cristal inteiro"),"Cristal inteiro"),line(wave(0x35,"Seis estilhaços solicitados"),"Um dos seis estilhaços"),line(wave(0x5e,"Desprendimento"),"Inimigo da fortaleza")],
              [line(closed,"Moai · boca fechada"),line(opened,"Moai · boca aberta"),line(wave(0x38,"Cabeça do chefe · direita"),"Chefe dos moais"),line(wave(0x70,"Construção · atualização 9"),"Passagem em construção")]]
    board("gradius-ii-ondas-remontadas.png","Gradius II · desenhos das ondas","Cartucho do Famicom · cenários, projéteis, inimigos e chefe.",evidence,4,(192,138))
    chunks.insert(2,'<img class="board" src="gradius-ii-ondas-remontadas.png" alt="Erupção, cristal, moai, chefe e fortaleza reconstruídos">')
    root_g1=next(r for r in corpus() if r["game"]=="gradius" and r["platform"]=="MSX")
    other=read(base(root_g1)/"AssetsROM"/root_g1["id"]/"index-tiros-moais.json")["assets"]
    msring=next(a for a in other if a["role"]=="enemy.moai.shot");attack=next(a for a in other if a["role"]=="enemy.moai.muzzle")
    chunks+=['<h2>O que os moais têm em comum</h2><p>A estátua abre a boca e lança um aro nos dois jogos. No Gradius do MSX, o tiro é o objeto 0E. No Gradius II do Famicom, a estátua é o objeto 36, o tiro é o filho 37 e a ficha do aro é 44.</p>',
             '<h3>Gradius · MSX</h3>'+strip([attack,msring]),'<h3>Gradius II · Famicom</h3>'+strip([closed,opened,idx[e["shot"][0]],idx[e["shot"][1]]]),'<a href="'+href(statues)+'">Ver os endereços, as bocas e as origens de disparo das 65 estátuas</a>']
    sections=[]
    for item in (a for a in assets if a["category"]=="ondas"):
        stage=int(item["id"].split("-")[-1]);sheet=read(ROOT/item["file"]);models=list(sheet["groups"].values());sections.append(stage)
        members={(o["page"],o["member_file"]) for m in models for o in m["occurrences"]}
        chunks.append(f'<section id="fase-{stage}"><h2>Fase {stage}</h2><p>{len(members)} de {len(sheet["entries"])} entradas de formação ligadas a estes desenhos. <a href="{href(item)}">Ver posições, parâmetros e endereços na ROM</a></p>')
        if not models:
            chunks.append('<p>A tabela desta fase contém os pedidos do trecho de chefes. <a href="inimigos-e-chefes.html">Ver os chefes remontados</a></p>')
        by_type=sorted({m["actor"] for m in models})
        for actor in by_type:
            mspec=[m for m in models if m["actor"]==actor]
            chunks.append(f'<h3>Tipo {actor:02X} · {modes[mspec[0]["mode"]]}</h3>')
            if mspec[0]["mode"]=="roteiro":
                count=sum(len(m["occurrences"]) for m in mspec)
                chunks.append('<p>'+escape(mspec[0]["name"])+f' · {count} entrada(s).</p>')
                drawings={};movies={}
                for m in mspec:
                    for action in m["actions"]:
                        if action.get("animation_asset"):movies.setdefault(action["name"],action["animation_asset"])
                        for k in action["pose_assets"]:
                            drawings.setdefault(k,action["name"])
                chunks.append('<div class="strip">'+''.join(pic(idx[k],label) for k,label in list(drawings.items())[:12])+'</div>')
                if movies:chunks.append('<p>'+ ' · '.join('<a href="'+href(idx[k])+'">'+escape(label)+'</a>' for label,k in movies.items())+'</p>')
                chunks.append('<details><summary>Todos os desenhos deste tipo ('+str(len(drawings))+')</summary><div class="strip">'+''.join(pic(idx[k],label) for k,label in drawings.items())+'</div></details>')
                continue
            seen=set()
            for m in mspec:
                key=tuple(m["pose_assets"])
                if key in seen:continue
                seen.add(key)
                chunks.append('<div class="line">')
                if m["animation_asset"]:
                    chunks.append('<figure>'+pic(idx[m["animation_asset"]])+'<figcaption>'+str(m["ticks_per_frame"])+' atualizações por quadro</figcaption></figure>')
                chunks.append(strip([idx[a] for a in key])+'</div>')
        chunks.append('</section>')
    nav='<nav>'+' · '.join(f'<a href="#fase-{n}">Fase {n}</a>' for n in sections)+'</nav>'
    head='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Formações de Gradius II</title>
<style>body{max-width:960px;margin:auto;padding:24px;background:#141921;color:#eef1f6;font:16px/1.5 system-ui,sans-serif}a{color:#a9dafa}h2{margin-top:2em}.board{width:min(100%,920px);height:auto}.strip,.line{display:flex;align-items:center;gap:5px;flex-wrap:wrap}.strip img,figure img{width:56px;height:56px;object-fit:contain;background:#070b11;image-rendering:pixelated}figure{margin:2px 14px 2px 0;text-align:center}figure img{width:76px;height:76px}figcaption{font-size:.8em}.line{padding:.3em 0}.ref{display:inline-block;margin-right:20px}nav{margin:1.7em 0}</style>'''
    chunks.insert(2,nav);write(out/"formacoes-gradius-ii.html",head+''.join(chunks)+'</html>')

if __name__=="__main__":run()

