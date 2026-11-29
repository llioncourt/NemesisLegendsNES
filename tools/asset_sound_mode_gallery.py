"""Conferência de texto, cursor, paleta e seleção de áudio da tela SOUND MODE de Gradius II."""
import json
from collections import Counter
from html import escape
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,read,dump,write
from graphics import palette_nes


def run():
    row=next(r for r in corpus() if r["game"]=="gradius2" and r["platform"]=="NES");rid=row["id"]
    dr=base(row)/"AssetsROM"/rid;raw=(ROOT/row["rom"]).read_bytes();start=row["prg_start"];out=ROOT/"Comparacao"
    allassets={i["id"]:i for d in dr.glob("index-*.json") for i in read(d)["assets"]}
    model=read(dr/"menus/modo-de-som.json");p=lambda bank,a:start+8192*bank+(a&8191)
    b=lambda bank,a:raw[p(bank,a)];w=lambda bank,a:int.from_bytes(raw[p(bank,a):p(bank,a)+2],"little")
    txt=w(8,w(8,0x979e));snd=w(8,0x971e);facts=Counter();names=model["options"]
    for n,rec in enumerate(names):
        block=raw[p(8,txt+8*n):p(8,txt+8*n)+8]
        chars="".join(("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i-192] if i>=192 else " ") for i in block).rstrip()
        assert chars==rec["native_name"] and (ROOT/allassets[rec["text"]]["file"]).read_text(encoding="utf-8").strip()==chars
        if "medley" not in rec:
            assert rec["request"]==b(8,snd+n) and allassets[rec["wav"]]["file"].endswith(".wav")
            if rec["sample"]:
                assert rec["request"]>=b(12,0x8041) and allassets[rec["sample"]]["file"].endswith(".dmc")
                facts["spoken_dmc_options"]+=1
            else:
                assert rec["scores"]
                src=allassets[rec["scores"][0]]["source"]["descriptor_offset"]
                want=1+((raw[src]>>3)&3)
                assert len(rec["scores"])==want
                facts["sequenced_options"]+=1
        else:
            ptr=w(8,w(8,0x9727));clock=0
            for cmd in rec["medley"]:
                hi,lo,request=raw[p(8,ptr):p(8,ptr)+3];assert request==cmd["request"] and cmd["at_tick"]==clock
                assert cmd["wav"] in allassets;hi&=63;elapsed=0
                while hi or lo:
                    lo=(lo-1)&255
                    if lo==0:hi=(hi-1)&255
                    elapsed+=1
                assert cmd["countdown"]==elapsed;clock+=elapsed+1;ptr+=3;facts["medley_events"]+=1
            assert b(8,ptr)==255 and clock==rec["time_to_terminator_ticks"]
        facts["labels"]+=1
    base_picture=allassets[rid+"/telas/titulo"];orig=base_picture["source"]
    frame=np.zeros(1024,np.uint8)
    for pack in orig["RLE_and_labels"]:
        if "destinations" not in pack:continue
        q=pack["file_offset"];pos=int.from_bytes(raw[q:q+2],"little");q+=2
        while raw[q]!=255:
            c=raw[q];q+=1
            if c==127:pos=int.from_bytes(raw[q:q+2],"little");q+=2;continue
            n=(c&127) or 256
            val=list(raw[q:q+n]) if c&128 else [raw[q]]*n;q+=n if c&128 else 1
            frame[pos-8192:pos+n-8192]=val;pos+=n
    for entry in read(ROOT/allassets[rid+"/glifos/titulo"]["file"]):
        o=entry["address"]-8192;frame[o:o+len(entry["tiles"])]=entry["tiles"]
    adr=(b(8,0x969e)*256+b(8,0x96a2))-8192
    for k in range(b(8,0x96a6)):frame[adr-k*32:adr-k*32+32]=0
    for k in range(b(8,0x96ce)):
        packet=w(8,w(8,0x982a)+2*k)
        while b(8,packet)!=255:
            a=b(8,packet)*256+b(8,packet+1)-8192;n=b(8,packet+2)
            frame[a:a+n]=[b(8,packet+3+i) for i in range(n)];packet+=3+n
    banks=orig["chr_banks_1k"];rawtiles=b"".join(raw[row["chr_start"]+1024*n:row["chr_start"]+1024*(n+1)] for n in banks)
    pal=[15]*32;q=orig["palette_file"]
    for j in range(32):
        if j%4:pal[j]=raw[q];q+=1
    rgb=np.asarray(palette_nes(),np.uint8);pal=np.asarray(pal)
    ys,xs=np.indices((240,256));colour=frame[960+(ys//32)*8+xs//32]>>(((ys//8&2)<<1)+(xs//8&2))&3
    rawtiles=np.frombuffer(rawtiles,np.uint8);first=model["seven_row_write_start"]-8192
    sprite=w(7,w(6,0x819c)+2*b(8,0x96e6));signed=lambda v:(v^128)-128
    for panel in model["panels"]:
        top=panel["top"];grid=frame.copy()
        for j in range(7):grid[first+j*32:first+j*32+8]=list(raw[p(8,txt+8*(top+j)):p(8,txt+8*(top+j))+8])
        at=4096+16*grid[(ys//8)*32+xs//8].astype(int)+ys%8;shift=7-xs%8
        v=((rawtiles[at]>>shift)&1)+2*((rawtiles[at+8]>>shift)&1)
        pic=rgb[np.where(v,pal[4*colour+v],pal[0])]
        for j,key in enumerate(panel["screens"]):
            pixels=pic.copy()
            for i in range(1,b(7,sprite)+1,4):
                yy,t,att,xx=[b(7,sprite+i+k) for k in range(4)];xx=signed(xx)+b(8,0x96eb);yy=signed(yy)+1+b(8,0x96f8)+8*j
                att|=b(8,0x96e1)
                for dy in range(16):
                    sy=(15-dy if att&128 else dy);at=16*((t&1)*256+(t&254)+sy//8)+sy%8
                    for dx in range(8):
                        bit=dx if att&64 else 7-dx;idx=((int(rawtiles[at])>>bit)&1)+2*((int(rawtiles[at+8])>>bit)&1)
                        if idx and (not att&32 or not v[yy+dy,xx+dx]):pixels[yy+dy,xx+dx]=rgb[pal[16+4*(att&3)+idx]]
            with Image.open(ROOT/allassets[key]["file"]) as png:assert np.array_equal(np.asarray(png.convert("RGB")),pixels),key
            facts["complete_screens"]+=1
    paired=[]
    for rec in read(out/"partituras-completas.json")["voices"]:
        for opt in names:
            if rec["NES"] in opt.get("scores",[]):
                paired.append({"menu":opt["index"],"label":opt["native_name"],"comparison":rec})
    dump(out/"verificacao-modo-de-som.json",{"rom":rid,"hash":row["sha256"],"checks":dict(facts),"voices_with_MSX_counterpart":paired})
    def path(key):return "../"+allassets[key]["file"]
    options=[]
    for item in names:
        rec={"label":item["native_name"],"top":min(item["index"],len(model["panels"])-1)}
        if "request" in item:
            rec.update(command=f'${item["request"]:02X}',wav=path(item["wav"]),kind="Amostra DPCM" if item["sample"] else "Prévia tonal" if allassets[item["wav"]]["role"].startswith("audio.tonal") else "Ruído")
            rec["sources"]=[(path(z),label) for z,label in ((item["midi"],"MIDI"),(item["sample"],"Amostra da ROM"),(item["noise"],"Percussão")) if z]
            rec["sources"] += [(path(z),"Partitura "+str(j+1)) for j,z in enumerate(item["scores"])]
        else:
            rec["sequence"]=[{"time":x["at_tick"],"request":f'${x["request"]:02X}',"audio":path(x["wav"])} for x in item["medley"]]
        options.append(rec)
    panels=[[path(k) for k in p["screens"]] for p in model["panels"]]
    data=json.dumps({"options":options,"panels":panels},ensure_ascii=False).replace("</","<\\/")
    links=[]
    for a in paired:
        z=a["comparison"];left=z["MSX"];lcart=next(r for r in corpus() if r["id"]==left.split("/")[0]);lname=lcart["game"]
        links.append('<p><b>'+escape(a["label"])+'</b> compartilha uma voz inteira com '+escape("Nemesis 3" if lname=="nemesis3" else lname)+'. As '+str(z["notes"])+' notas têm os mesmos intervalos e durações proporcionais. A partitura registra o canal, a transposição e o ponto de loop. <a href="partituras-completas.html">Comparar as partituras</a>.</p>')
    g='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SOUND MODE · Gradius II</title><style>body{background:#131923;color:#e9eff4;font:17px/1.5 system-ui;max-width:900px;margin:2em auto;padding:0 15px}a{color:#a0d8ff}main{display:flex;gap:1.4em;align-items:flex-start;flex-wrap:wrap}img{width:min(100%,384px);image-rendering:pixelated}select{padding:.4em;font:inherit}audio{display:block;max-width:100%;margin:.6em 0}td{padding:.2em .7em}input{vertical-align:middle;max-width:100%}</style><a href="assets-da-rom.html">Inventário</a><h1>SOUND MODE de Gradius II</h1><p>As 48 opções mantêm a grafia do cartucho. As músicas e os efeitos sequenciados têm prévias e partituras. As seis vozes de equipamento usam as amostras DPCM do jogo. A opção MEDOLEY lista as 34 chamadas do roteiro e o instante em que o menu as envia ao driver.</p><main><img id="pic" alt="Tela reconstruída da seleção de som"><section><label>Opção <select id="choice"></select></label><p><label>Primeira linha da janela <input type="range" id="window" step="1"><output id="pos"></output></label></p><div id="play"></div></section></main><section>'''+ "".join(links)+'''</section><p><a href="verificacao-modo-de-som.json">Verificação das 294 telas e dos comandos</a> · <a href="../'''+allassets[rid+"/menus/modo-de-som"]["file"]+'''">Programa e tabelas originais</a></p><script type="application/json" id="payload">'''+data+'''</script><script>const data=JSON.parse(document.getElementById('payload').textContent),option=document.getElementById('choice'),bar=document.getElementById('window'),play=document.getElementById('play');function node(tag,text){const el=document.createElement(tag);if(text)el.textContent=text;return el}function player(src){const a=node('audio');a.controls=true;a.preload='none';a.src=src;return a}data.options.forEach((z,i)=>option.add(new Option(String(i+1).padStart(2,'0')+' · '+z.label,i)));function image(){const v=+option.value,top=+bar.value;document.getElementById('pic').src=data.panels[top][v-top];document.getElementById('pos').value=String(top+1)}function select(){const i=+option.value,z=data.options[i];bar.min=Math.max(0,i-6);bar.max=Math.min(i,data.panels.length-1);bar.value=bar.max;image();play.replaceChildren();if(z.wav){play.append(node('strong',z.kind+' · '+z.command),player(z.wav));const links=node('div');z.sources.forEach(([file,label],j)=>{if(j)links.append(' · ');const a=node('a',label);a.href=file;links.append(a)});play.append(links)}else{const table=node('table');for(const step of z.sequence){const tr=node('tr');tr.append(node('td',(step.time/60).toFixed(2)+' s'),node('td',step.request));const td=node('td');td.append(player(step.audio));tr.append(td);table.append(tr)}play.append(table)}}option.onchange=select;bar.oninput=image;select();</script></html>'''
    write(out/"modo-de-som-gradius-ii.html",g);print("SOUND MODE",dict(facts))
if __name__=="__main__":run()

