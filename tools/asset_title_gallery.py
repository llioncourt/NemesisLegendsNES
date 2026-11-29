"""Compara as telas de título de Salamander e confere a animação e os três cursores do MSX."""
from pathlib import Path
from html import escape
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,read,write,dump
from asset_enemy_gallery import board

def run():
    rows=[r for r in corpus() if r["game"]=="salamander"]
    ms=next(r for r in rows if r["platform"]=="MSX")
    jp=next(r for r in rows if r["platform"]=="NES" and r["region"]=="Japan")
    us=next(r for r in rows if r["platform"]=="NES" and r["region"]=="USA")
    root=lambda r:base(r)/"AssetsROM"/r["id"];src=root(ms);out=ROOT/"Comparacao"
    m=read(src/"sequencias/montagem-do-titulo.json");raw=(ROOT/ms["rom"]).read_bytes()
    def u8(bank,addr):return raw[8192*bank+(addr%8192)]
    def word(bank,addr):return u8(bank,addr)+256*u8(bank,addr+1)
    t=word(10,0x82c0);opened=[e for e in m["updates"] if e["event"]=="desloca-faixa"]
    for k in range(9):
        p=word(15,t+2*k);expected=list(range(0,u8(15,p+4)+1,2))
        assert expected==[s["opened"] for s in opened if s["window"]==k]
    table=word(10,0x82fb)
    for k,e in enumerate(m["placements"]):
        assert e["SAT"]==[u8(10,table+2*k),u8(10,table+2*k+1),4*k] and e["slot"]==31-k
    # Obtém a duração do APNG por fase e compara os pixels nos nove encaixes e na sombra final.
    final=src/"animacoes/montagem-do-titulo.png"
    native=m["updates"]
    with Image.open(final) as anim:
        times=[];cumulative=0
        for j in range(anim.n_frames):
            anim.seek(j);cumulative+=anim.info["duration"];times.append(cumulative)
        assert abs(cumulative-round(1000*len(native)/60))<=1
        for k in range(9):
            last=max(j for j,v in enumerate(native) if v.get("window")==k)
            tick_ms=round(1000*last/60)
            frame=next(j for j,time in enumerate(times) if time>tick_ms)
            anim.seek(frame)
            with Image.open(src/f"cenas/titulo-faixa-{k+1:02d}.png") as ref:assert ref.convert("RGB").tobytes()==anim.convert("RGB").tobytes()
        anim.seek(anim.n_frames-1)
        with Image.open(src/"cenas/titulo-sombra.png") as fig:assert anim.convert("RGB").tobytes()==fig.convert("RGB").tobytes()
        stored=anim.n_frames
    sheet=read(src/"index-titulo.json")["assets"];count=0
    for a in sheet:
        if a["role"]!="screen.title.menu":continue
        d=a["details"];cells=np.array(d["name_table_row_major"]).ravel()
        bank=word(2,0x90c9);cursor=word(2,0x90e9)
        for slot in range(3):
            p=word(2,bank+2*slot)-0x3800
            assert list(cells[p:p+2])==([u8(3,cursor),u8(3,cursor+1)] if d["mode"]==slot else [0,0]);count+=1
    dump(out/"verificacao-titulo-salamander.json",{"source_rom":ms["id"],"window_draws":len(opened),"logical_updates":len(native),
            "APNG_frames":stored,"duration_ms":cumulative,"sprite_placements_checked":len(m["placements"]),
            "screen_checkpoints":10,"cursor_positions_checked":count})
    board("titulo-salamander-msx-nes.png","Salamander e Life Force","As telas de título como são montadas pelas três ROMs. Escala de 1×.",[
        [(src/"telas/menu-1player-p0-s1.png","Salamander · MSX",1),(root(jp)/"telas/titulo.png","Salamander · Famicom",1),
         (root(us)/"telas/titulo.png","Life Force · NES americano",1)]],3,(285,284))
    def href(path):return "../"+Path(path).relative_to(ROOT).as_posix()
    def fig(p,caption):
        h=href(p);return f'<figure><a href="{h}"><img src="{h}" alt="{escape(caption,quote=True)}"></a><figcaption>{escape(caption)}</figcaption></figure>'
    menu="".join(fig(src/f"telas/menu-{slug}-p0-s1.png",label) for slug,label in (("1player","1PLAYER"),("exchange","EXCHANGE"),("dualplay","DUALPLAY")))
    panels="".join(fig(src/f"cenas/titulo-faixa-{k:02d}.png",f"Faixa {k}") for k in range(1,10))
    editions="".join(fig(root(r)/"telas/titulo.png",r["name"]) for r in rows if r["platform"]=="NES")
    html="""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Abertura de Salamander</title><style>
body{max-width:1000px;margin:auto;padding:24px;background:#111720;color:#e9eff5;font:16px/1.5 system-ui,sans-serif}a{color:#9bd9ff}section{display:flex;gap:12px;flex-wrap:wrap}figure{margin:0 0 1em}img{display:block;max-width:100%;image-rendering:pixelated}summary{cursor:pointer}figcaption{margin-top:6px}h2{margin-top:32px}</style>
<h1>Abertura de Salamander</h1><p><a href="assets-da-rom.html">Inventário de assets</a> · <a href="verificacao-titulo-salamander.json">Verificação da sequência</a></p>"""
    write(out/"abertura-salamander.html",html+"<h2>A montagem no MSX</h2>"+fig(final,"Nove faixas e 28 sprites, na ordem gravada no cartucho.")+
          '<p><a href="'+href(src/"sequencias/montagem-do-titulo.json")+'">Sequência por atualização e endereços na ROM</a></p>'+
          "<details><summary>Ver os nove encaixes das faixas</summary><section>"+panels+"</section></details><h2>Seleção de jogadores no MSX</h2><section>"+
          menu+"</section><h2>Títulos das quatro edições de NES</h2><section>"+editions+"</section></html>")
    print("Salamander MSX",len(native),"atualizações,",stored,"quadros de imagem",flush=True)

if __name__=="__main__":run()

