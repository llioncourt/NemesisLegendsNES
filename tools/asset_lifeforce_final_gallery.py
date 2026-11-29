"""Galeria do núcleo e da serpente da última fase nas quatro edições de Famicom e NES."""
from html import escape
import io
from PIL import Image,ImageDraw
from asset_enemy_gallery import font
from common import ROOT,base,corpus,read,write

def run():
    carts=corpus()
    def idx(r,section):return read(base(r)/"AssetsROM"/r["id"]/("index-"+section+".json"))["assets"]
    def get(assets,role):return next(a for a in assets if a["role"]==role)
    def link(a,label):return '<a href="../'+escape(a["file"],quote=True)+'">'+escape(label)+'</a>'
    nes=[(r,idx(r,"chefe-final")) for r in carts if r["game"]=="salamander" and r["platform"]=="NES"]
    ms=next(r for r in carts if r["game"]=="salamander" and r["platform"]=="MSX")
    msx=next(a for a in idx(ms,"camadas-chefes") if a["id"].endswith("fase-6-chefe-7-corpo"))
    jp=next(a for r,a in nes if r["region"]=="Japan");us=next(a for r,a in nes if r["name"]=="Life Force (USA)")
    canvas=Image.new("RGB",(826,365),"#141921");draw=ImageDraw.Draw(canvas)
    draw.text((16,9),"O núcleo e a serpente de Salamander",font=font(26),fill="#f2f4f7")
    draw.text((17,55),"A sala e os segmentos saem de tabelas diferentes do cartucho.",font=font(16),fill="#b7c6d6")
    for x,arr,title,kind in ((12,us,"Life Force · sala do núcleo","room"),(284,jp,"Famicom · oito segmentos","orbit"),(556,us,"NES · sete segmentos","orbit")):
        draw.rectangle((x,93,x+256,328),fill="#080a0e")
        with Image.open(ROOT/get(arr,"boss.final.arena" if kind=="room" else "boss.final.serpent-orbit")["file"]) as im:
            frame=im.convert("RGBA")
        if kind=="orbit":
            # Origem idêntica para as duas edições, para preservar a diferença real no comprimento.
            frame=frame.crop((130,8,239,158)).resize((153,210),Image.Resampling.NEAREST)
        else:frame=frame.crop((8,4,248,228))
        canvas.paste(frame,(x+(256-frame.width)//2,98+(224-frame.height)//2),frame)
        draw.text((x+4,332),title,font=font(16),fill="#e5eaf0")
    buf=io.BytesIO();canvas.save(buf,"PNG");write(ROOT/"Comparacao/salamander-chefe-final.png",buf.getvalue())
    doc=['''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>O núcleo e a serpente de Salamander</title><style>body{max-width:980px;margin:auto;padding:1.5rem;background:#141921;color:#eff3f7;font:16px/1.52 system-ui}a{color:#a9dafa}.board{max-width:100%;height:auto}section{margin:2em 0}.shot img{width:64px;height:64px;object-fit:contain;image-rendering:pixelated}.stage{width:256px;height:240px;image-rendering:pixelated;background:#080b10}.figs{display:flex;gap:1em;flex-wrap:wrap}figure{margin:0}</style><main><h1>O núcleo e a serpente de Salamander</h1><p><a href="assets-da-rom.html">Inventário</a> · <a href="encontros-salamander.html">Moais e asteroides</a></p><img class="board" src="salamander-chefe-final.png" alt="Sala e serpentes montadas a partir dos cartuchos"><p>O objeto 66 controla a sala. Os seus três pacotes trocam 12 células na página 24. A ROM cria a serpente com o objeto 65 e recupera posições anteriores da cabeça para desenhar cada parte do corpo e a cauda. A animação mostra a composição da serpente em uma camada transparente, com a cabeça à frente nos cruzamentos entre peças. O JSON preserva também as prioridades de cada segmento.</p>''']
    for r,arr in nes:
        orbit=get(arr,"boss.final.serpent-orbit");path=get(arr,"boss.final.serpent-path");core=get(arr,"boss.final.core-cycle");d=orbit["details"]
        doc.append('<section><h2>'+escape(r["name"])+'</h2><p>'+str(d["segment_count"])+' segmentos · '+str(d["native_ticks"])+' atualizações por órbita · '+str(d["rate_hz"])+' Hz</p><div class="figs">')
        for figure,label in ((core,"Pulsação da sala"),(orbit,"Órbita da serpente")):
            doc.append('<figure><a href="../'+figure["file"]+'"><img class="stage" loading="lazy" src="../'+figure["file"]+'" alt="'+label+'"></a><figcaption>'+label+'</figcaption></figure>')
        doc.append('</div><p>'+link(path,"Coordenadas, fichas e atributos de cada atualização")+'</p><details><summary>Cabeças, corpo, cauda e disparo</summary><p class="shot">')
        for a in arr:
            if a["role"] in ("boss.final.serpent-part","boss.final.serpent-shot","boss.final.shot-cycle"):
                doc.append('<a href="../'+a["file"]+'"><img loading="lazy" src="../'+a["file"]+'" alt="'+escape(a["name"],quote=True)+'"></a>')
        doc.append('</p></details></section>')
    doc.append('<section><h2>As formações e as paredes da fuga</h2><p>As entradas conservam página, posição, parâmetro e endereço. Cada tipo aponta para suas peças, para o objeto que ele cria ou para a alteração que faz no cenário.</p><ul>')
    for r,arr in nes:
        extra=idx(r,"ondas-finais");table=get(extra,"enemy.final-wave.schedule")
        doc.append('<li>'+link(table,r["name"]+" · "+str(table["details"]["placements"])+" entradas")+'</li>')
        if r["name"]=="Life Force (USA)":usa_extra=extra;usa_table=table
    doc.append('</ul>')
    data=read(ROOT/usa_table["file"]);seen={a["id"]:a for a in usa_extra+us}
    def picture(a):
        return '<a href="../'+a["file"]+'"><img loading="lazy" src="../'+a["file"]+'" alt="'+escape(a["name"],quote=True)+'"></a>'
    def keys(value):
        if isinstance(value,str):
            if value in seen:yield value
        if isinstance(value,dict):
            for item in value.values():yield from keys(item)
        if isinstance(value,list):
            for item in value:yield from keys(item)
    for t,g in data["actors"].items():
        images=[seen[key] for key in dict.fromkeys(keys(g)) if seen[key]["file"].endswith(".png")]
        if not images:continue
        doc.append('<details><summary>'+escape(t.upper()+" · "+g["name"])+'</summary><p class="shot">'+''.join(picture(a) for a in images)+'</p></details>')
    doc.append('</section>')
    doc.append('<section><h2>O globo da sexta fase no MSX</h2><div class="figs"><figure><img width="200" style="image-rendering:pixelated" src="../'+msx["file"]+'" alt="Globo ramificado com o núcleo inferior no MSX"><figcaption>'+link(msx,"Corpo do chefe 7 · MSX")+'</figcaption></figure><figure><img class="stage" src="../'+get(us,"boss.final.arena")["file"]+'" alt="Sala de Life Force"><figcaption>Núcleo de Life Force · NES</figcaption></figure></div><p>Os dois encontros desenham um globo ramificado com uma abertura na parte inferior. A correspondência documentada cobre esse componente visual. O comportamento da serpente exige evidência própria no MSX.</p></section><a href="verificacao-chefe-final-salamander.json">Auditoria das quatro ROMs</a></main></html>')
    write(ROOT/"Comparacao/chefe-final-salamander.html","".join(doc))
if __name__=="__main__":run()

