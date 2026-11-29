"""Catálogo de audição com os ataques das duas ROMs em uma mesma escala temporal."""
from collections import defaultdict
from fractions import Fraction
from html import escape
from common import ROOT, base, corpus, read, write


def render():
    out=ROOT/"Comparacao"
    x=read(out/"comparacao-percussao.json")["example"]
    def player(path):
        return '<audio controls preload="none" src="'+escape(path,quote=True)+'"></audio>'
    def row(label,url,source):
        return '<tr><td>'+escape(label)+'</td><td>'+player(url)+'</td><td><a href="'+escape(source,quote=True)+'">Dados</a></td></tr>'
    L=set(x["MSX_onsets"]);R={Fraction(v) for v in x["NES_onsets_in_MSX_units"]}
    svg=['<svg viewBox="0 0 805 85" role="img"><title>Posições dos ataques nos primeiros 192 ticks do trecho</title>']
    for name,events,alt,y in (('MSX',L,R,16),('NES',R,L,52)):
        svg.append(f'<text x="0" y="{y+12}" fill="#e6e8ed">{name}</text>')
        for t in sorted(q for q in events if 0<=q<192):
            px=55+float(t)*3.85
            svg.append(f'<rect x="{px:.1f}" y="{y}" width="4" height="17" fill="{("#8ad5f0" if t in alt else "#ffb270")}"/>')
    svg.append('</svg>')
    body=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Percussão dos cartuchos</title><style>body{max-width:920px;margin:32px auto;padding:0 20px;background:#141921;color:#e6e8ed;font:17px/1.5 system-ui}a{color:#8ad5f0}h1,h2{line-height:1.2}svg{display:block;width:100%;max-width:820px;margin:16px 0}audio{max-width:100%;height:34px;vertical-align:middle}details{margin:14px 0}summary{cursor:pointer;font-weight:600}table{width:100%;border-collapse:collapse}td{border-bottom:1px solid #384356;padding:6px}td:first-child{width:45%}label{display:inline-block;margin:0 22px 12px 0}label audio{display:block}@media(max-width:680px){td:first-child{width:auto}audio{width:180px}}</style><main><p><a href="assets-da-rom.html">Catálogo de todos os assets</a></p><h1>Percussão dos cartuchos</h1>',
          '<h2>A mesma passagem em Salamander e Gradius II</h2>',
          f'<p>As melodias coincidem por {x["aligned_melodic_notes"]} notas, com diferença de uma oitava. A bateria coincide em {x["onsets_both"]} posições. O MSX acrescenta {x["MSX_only"]} ataques e o Famicom tem {x["NES_only"]} em outros instantes. O diagrama mostra os primeiros 192 ticks. Azul indica ataques simultâneos nas duas versões e laranja indica uma diferença.</p>',
          ''.join(svg),'<label>Salamander · MSX'+player('ritmo-192-notas-msx.wav')+'</label><label>Gradius II · Famicom'+player('ritmo-192-notas-nes.wav')+'</label>',
          '<p><a href="comparacao-percussao.json">Posições de cada ataque e origem nas partituras</a></p>',
          '<h2>Ouvir por cartucho</h2><p>As audições sintetizam os dados dos golpes e das sequências em isolamento. Os arquivos de dados identificam os bytes originais.</p>']
    for r in sorted(corpus(),key=lambda z:(z["platform"],z["name"])):
        folder=base(r)/"AssetsROM"/r["id"];path=folder/"index-percussao.json"
        if not path.is_file():continue
        assets=read(path)["assets"]
        index={a["id"]:a for a in assets};groups=defaultdict(list)
        for a in assets:
            if not a["file"].endswith(".wav"):continue
            p=a["id"]
            if a["role"]=="audio.drum.preview":
                key=p.replace("/audio/","/percussao/");label="Golpes"
            elif a["role"]=="audio.drum.stem":
                key=a["source"]["rhythm_asset"];label="Sequências"
            else:
                key=a["source"]["noise_asset"];label="Ruídos"
            groups[label].append(row(a["name"],"../"+a["file"],"../"+index[key]["file"]))
        body.append('<details><summary>'+escape(r["platform"]+' · '+r["name"])+'</summary>')
        for label,cells in groups.items():
            body.append('<h3>'+label+'</h3><table>'+''.join(cells)+'</table>')
        body.append('</details>')
    write(out/"percussao.html",''.join(body)+'</main></html>')
if __name__=="__main__":render()

