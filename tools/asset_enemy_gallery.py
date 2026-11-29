"""Galeria das montagens reais de inimigos e pranchas em escalas inteiras."""
import html
import io
import json
from collections import defaultdict
from PIL import Image,ImageDraw,ImageFont
from common import ROOT,base,corpus,read,write

out=ROOT/"Comparacao"
def font(size):
    try:return ImageFont.truetype("segoeui.ttf",size)
    except OSError:return ImageFont.load_default(size=size)

def board(name,heading,sub,rows,cols,sizes):
    cw,ch=sizes
    canvas=Image.new("RGB",(24+cols*cw,88+len(rows)*ch+12),"#141921")
    d=ImageDraw.Draw(canvas)
    d.text((18,8),heading,font=font(28),fill="#f2f4f5")
    d.text((19,51),sub,font=font(16),fill="#b2bdc9")
    for y,row in enumerate(rows):
        for x,(file,label,zoom) in enumerate(row):
            left,top=12+cw*x,85+ch*y
            d.rectangle((left+1,top,left+cw-4,top+ch-5),fill="#080a0e")
            with Image.open(file) as f:img=f.convert("RGBA")
            area=img.getbbox()
            if area:img=img.crop(area)
            if zoom==0:zoom=min(4,max(1,min((cw-16)//img.width,(ch-42)//img.height)))
            if img.width*zoom>cw-12 or img.height*zoom>ch-40:zoom=min((cw-12)/img.width,(ch-40)/img.height)
            size=(max(1,round(img.width*zoom)),max(1,round(img.height*zoom)))
            im=img.resize(size,Image.Resampling.NEAREST)
            canvas.paste(im,(left+(cw-im.width)//2,top+(ch-36-im.height)//2),im)
            d.text((left+10,top+ch-34),label,font=font(15),fill="#e0e7f1")
    data=io.BytesIO();canvas.save(data,"PNG");write(out/name,data.getvalue())

def run():
    rows=corpus()
    def game(platform,game,region=None):
        r=next(r for r in rows if r["platform"]==platform and r["game"]==game and (region is None or r["region"]==region))
        return base(r)/"AssetsROM"/r["id"]
    g=game("MSX","gradius");g2=game("NES","gradius2");nes=game("NES","gradius","USA")
    sal=game("MSX","salamander");lf=game("NES","salamander","USA");n3=game("MSX","nemesis3")
    board("chefes-msx-nes.png","Big Core e o cérebro de Salamander","Cada coluna mostra uma reconstrução na escala de 2×.",[
        [(g/"chefes/big-core-5-1.png","Gradius · MSX",2),(nes/"chefes/big-core-0-fechado.png","Gradius · NES",2),
         (g2/"chefes/fase-5-big-core.png","Gradius II · Famicom, fase 5",2)],
        [(sal/"chefes/fase-1-cerebro-olho-17.png","Salamander · MSX",2),(lf/"chefes/fase-1-cerebro.png","Life Force · NES",2),
         (g2/"chefes/fase-5-cerebro.png","Gradius II · Famicom, fase 5",2)]],3,(286,219))
    board("ave-de-fogo-msx-nes.png","A ave de fogo","Primeira fase de Nemesis 3 e de Gradius II. A mesma escala é usada nas quatro montagens.",[
        [(n3/"chefes/fase-01-chefe-06-abertura-0-luz-1-msx2.png","Nemesis 3 · MSX2",1),
         *[(g2/f"chefes/fase-1-ave-asa-{i}-cabeca-0-patas-2.png",f"Gradius II · asa {i+1}",1) for i in range(3)]]],4,(210,208))
    pictures=[(lf/"arenas/fase-1-cerebro-inicio.png","Antes da revelação",1)]
    for k in (16,32,48,64):pictures.append((lf/f"arenas/fase-1-cerebro-passo-{k:02d}.png",f"{k} de 64 passagens",1))
    board("salamander-nascimento.png","Life Force · primeira fase","A parede desaparece e o cérebro surge na mesma região da nametable.",[pictures[:3],pictures[3:]],3,(279,237))
    board("tentaculo-salamander-msx-nes.png","O tentáculo do cérebro","Ponta na direção esquerda e montagem do braço. Os pixels têm a mesma escala dentro de cada linha.",[
         [(sal/"pecas-chefes/fase-1-tentaculo-ponta-00.png","Ponta · Salamander MSX",5),(lf/"pecas-chefes/cerebro-braco-ficha-4d.png","Ponta · Life Force NES",5)],
         [(sal/"chefes/fase-1-cerebro-braco-3.png","MSX · início da extensão no corpo",1),(lf/"chefes/fase-1-cerebro-braco-6.png","NES · braço estendido 96 pixels",1)]],2,(330,142))
    msrows=read(g/"index-moais.json")["assets"]
    types=[3,4,5,6];nids=[0,2,1,3]
    top=[(ROOT/next(a["file"] for a in msrows if a["category"]=="inimigos" and a["details"]["state"]=="fechado" and a["details"]["type"]==t),f"MSX · tipo {t:02X}",2) for t in types]
    bottom=[(nes/f"inimigos/moai-{i}-cenario-00-closed.png",f"NES · tipo {i:02X}",2) for i in nids]
    board("moais-msx-nes.png","Os moais de Gradius","Cada coluna reúne a mesma forma da estátua nos dois cartuchos. Escala de 2×.",[top,bottom],4,(200,150))
    board("moais-disparos.png","O disparo dos moais de Gradius","À esquerda, a origem do tiro no MSX. À direita, os projéteis isolados na mesma escala.",[
        [(g/"ataques/moai-3-disparo.png","Origem · estátua inclinada",2),(g/"tiros/aro-do-moai.png","Aro · MSX",6)],
        [(g/"ataques/moai-5-disparo.png","Origem · estátua deitada",2),(nes/"tiros/aro-do-moai.png","Aro · NES",6)]],2,(330,150))
    moais=[]
    for v in range(4):
        moais.append([(nes/f"inimigos/moai-{v}-cenario-00-{k}.png",f"Forma {v+1} · {name}",2)
                      for k,name in (("closed","boca fechada"),("opened","boca aberta"),("broken","destruído"))])
    board("gradius-moais.png","Moais de Gradius","Terceira fase do NES. As três colunas preservam a mesma posição do cenário.",moais,3,(244,168))
    items=[a for a in read(n3/"index-chefes-do-cartucho.json")["assets"] if a["category"] in ("chefes","formacoes-chefes") and a["details"]["hardware"]=="msx2"]
    encounters=defaultdict(list)
    for a in items:encounters[(a["details"]["stage"],a["details"]["boss"])].append(a)
    portraits=[]
    for (stage,boss),arr in sorted(encounters.items()):
        chosen=next((a for a in arr if (boss==11 and "braco-0-passo-5-" in a["id"]) or (boss==9 and "abertura-7-" in a["id"])),arr[0])
        portraits.append((ROOT/chosen["file"],f"Fase {stage} · chefe {boss:02X}",0))
    board("nemesis3-chefes.png","Os chefes de Nemesis 3","14 encontros selecionados pelo cartucho. Cores do modo MSX2.",[portraits[j:j+4] for j in range(0,len(portraits),4)],4,(254,240))
    exhibit=[]
    for r in rows:
        b=base(r)/"AssetsROM"/r["id"]
        for a in read(b/"lista.json")["assets"]:
            if not a["file"].endswith(".png"):continue
            if not (a["category"] in ("inimigos","chefes","formacoes-chefes","objetos-de-cenario","pecas-chefes","ataques","arenas")
                    or a["category"]=="animacoes" and a["role"].startswith(("boss.","enemy."))):continue
            exhibit.append([r["platform"],r["name"],a["category"],a["name"],"../"+a["file"],a["id"],"../"+b.relative_to(ROOT).as_posix()+"/lista.json"])
    anchor=lambda root,suffix:"../"+(root/suffix).relative_to(ROOT).as_posix()
    links=[(anchor(lf,"animacoes/fase-1-nascimento-do-cerebro.png"),"Aparição do cérebro · Life Force"),
           (anchor(sal,"animacoes/fase-1-extensao-inicial.png"),"Extensão do tentáculo · Salamander MSX"),
           (anchor(n3,"animacoes/fase-02-chefe-07-marcha-msx2.png"),"Marcha do chefe · Nemesis 3"),
           (anchor(n3,"animacoes/fase-04-chefe-0b-bracos-msx2.png"),"Braços articulados · Nemesis 3")]
    for href,label in links:assert (out/href).is_file()
    data=json.dumps(exhibit,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    doc="""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chefes e inimigos · Gradius e Salamander</title>
<style>*{box-sizing:border-box}body{margin:0 auto;max-width:1200px;background:#11151b;color:#f2f5f7;font:16px/1.5 system-ui,sans-serif;padding:24px}a{color:#9ad9ff}h1{margin:.25em 0}h2{margin-top:1.4em}nav,.filters{display:flex;align-items:end;flex-wrap:wrap;gap:12px}nav a{padding:4px 0}.cover{width:min(100%,860px);display:block;margin:16px 0}.filters label{display:grid;gap:4px;min-width:128px}input,select,button{background:#202a36;color:#eef2f5;border:1px solid #677789;padding:8px;border-radius:4px;max-width:100%}#hits{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}.card{display:grid;align-content:start;padding:12px;gap:6px;border:1px solid #38444f}.card .pic{display:grid;place-items:center;background:#050709;height:147px}.pic img{max-width:100%;max-height:144px;image-rendering:pixelated}.card small{color:#b5becb}.card b{font-size:15px}.more{margin:16px 0}details summary{cursor:pointer}.panel{max-width:100%;height:auto}</style>
<h1>Chefes e inimigos</h1><nav><a href="assets-da-rom.html">Todos os assets</a><a href="assets-em-comum.csv">Comparação MSX × NES</a><a href="verificacao-chefes.json">Verificação dos chefes</a></nav>
<a href="chefes-msx-nes.png"><img class="cover" src="chefes-msx-nes.png" alt="O Big Core e o cérebro nas versões de MSX e NES"></a>
<h2>Animações</h2><nav>LINKS</nav><p><a href="ave-de-fogo-msx-nes.png">Ave de fogo nas duas plataformas</a> · <a href="nemesis3-chefes.png">14 encontros de Nemesis 3</a> · <a href="tentaculo-salamander-msx-nes.png">Tentáculo de Salamander nas duas plataformas</a> · <a href="moais-msx-nes.png">Moais do MSX e do NES</a> · <a href="moais-disparos.png">O projétil dos moais</a> · <a href="esquadroes.html">Comparar as animações dos esquadrões de Gradius</a> · <a href="formacoes-gradius-ii.html">Formações de Gradius II e mira das torretas</a> · <a href="gradius-moais.png">Moais abertos, fechados e destruídos</a> · <a href="salamander-nascimento.png">Etapas da revelação do cérebro</a></p>
<h2>Desenhos por cartucho</h2><section class="filters"><label>Plataforma<select id="platform"><option value="">Todas</option></select></label><label>Jogo e edição<select id="game"><option value="">Todos</option></select></label><label>Desenho ou estado<input id="search" type="search"></label></section><p id="status" aria-live="polite"></p><div id="hits"></div><button class="more" id="more">Mostrar mais</button>
<script>const data=DATA; const el=id=>document.getElementById(id);let limit=48;function fill(id,values,label){el(id).replaceChildren(new Option(label,''));for(const v of [...new Set(values)].sort())el(id).add(new Option(v,v))}fill('platform',data.map(a=>a[0]),'Todas');function games(){fill('game',data.filter(a=>!el('platform').value||a[0]===el('platform').value).map(a=>a[1]),'Todos')}games();
function render(){const q=el('search').value.toLocaleLowerCase(),recs=data.filter(a=>(!el('platform').value||a[0]===el('platform').value)&&(!el('game').value||a[1]===el('game').value)&&(!q||[a[2],a[3],a[5]].join(' ').toLocaleLowerCase().includes(q)));el('hits').replaceChildren();el('status').textContent=recs.length+' desenhos e animações';for(const a of recs.slice(0,limit)){const c=document.createElement('article');c.className='card';const p=document.createElement('a');p.className='pic';p.href=a[4];const im=document.createElement('img');im.src=a[4];im.alt=a[3];im.loading='lazy';p.append(im);const b=document.createElement('b');b.textContent=a[3];const s=document.createElement('small');s.textContent=a[0]+' · '+a[1].split(' - Konami')[0];const ref=document.createElement('a');ref.href=a[6];ref.textContent='Origem na ROM';c.append(p,b,s,ref);el('hits').append(c)}el('more').hidden=limit>=recs.length}el('platform').onchange=()=>{games();limit=48;render()};el('game').onchange=el('search').oninput=()=>{limit=48;render()};el('more').onclick=()=>{limit+=48;render()};render()</script></html>"""
    anchors=" ".join('<a href="'+html.escape(url)+'">'+html.escape(label)+'</a>' for url,label in links)
    write(out/"inimigos-e-chefes.html",doc.replace("LINKS",anchors).replace("const data=DATA","const data="+data))
    print("Galeria de inimigos e chefes",len(exhibit),flush=True)

if __name__=="__main__":run()

