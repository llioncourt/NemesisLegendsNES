"""Reconstrói as fontes e as mensagens japonesas de Salamander a partir das entradas da ROM."""
from concurrent.futures import ThreadPoolExecutor
import os
import numpy as np
from PIL import Image, ImageDraw
from common import ROOT, PY, base, corpus, dump, file_sha, launch, read, rel, sha

# Leituras editoriais das matrizes de 8 x 8. O JSON conserva o glifo para conferência.
KANA = {
    0x3b:"あいうえおかきくけこさしすせそたちつてとなにねのはほまみめもやゆよらりるれろわをんっがじずぞだでどばべぼ",
    0x6f:"アイウオカキクケコサシスセタチテトナニネノハフマムメモラルレロワヲンィェォッャュョヴガヘペズゼゾダデドバプ",
}
KANJI = {
    "normal": {0xac:"緊急信号受在状況表示域活宇宙空配惑星和作戦救動行軍平見情置分析自％的発進異変者"},
    "outra": {0xac:"巨大球命壁守赤青白黄金核倒迫来地我鉄操秘封宿古代文明納遺跡崩始収脱光"},
    "partilhada": {0xec:"何現炎予言第章悪魔生出緑下"},
}
PT_CURTAS = (
    "Emergência.",
    "É um sinal de emergência. Recebemos um pedido de socorro do planeta Latis.",
    "Um pedido de socorro de Latis? Qual é a situação atual de Latis?",
    "Exibindo os dados.",
    "A Zelos Force está na região de ozônio de Latis. Malditos bactérians!",
    "Vamos resgatar o planeta Latis com a operação Seed Leek. Força Aérea Espacial, a postos imediatamente!",
    "Caça hiperespacial.",
    "Sabel Tiger. Piloto — Iggy Rock.",
    "Thrasher. Piloto — Zowie Scott.",
    "Será que Sabel Tiger e Thrasher conseguirão salvar Latis? O que é o exército Salamander, o comando especial dos bactérians? E que mistério esconde a Profecia do Fogo?",
    "Alex, onde estamos? Nas ruínas subterrâneas da antiga civilização de Latis. Há uma placa! Vamos ampliar a imagem para examiná-la. Ampliando.",
    "As ruínas começaram a desabar! Vamos sair daqui! O que é aquela luz? Poderia ser o cristal? Conseguimos! É mesmo a Crystal Breeze. Recolhendo a Crystal Breeze.",
    "Analise os dados e selecione o próximo planeta-alvo. Quando o tempo chegar a zero, a decolagem será automática.",
    "Todos os sistemas Leek estão instalados. Certo. Vamos ativá-los. Ligar!",
    "O que aconteceu!? É grave! O sistema Leek foi destruído!",
    "Algo inesperado aconteceu. Alguém destruiu o sistema Leek.",
    "Ha, ha, ha! É Venom! Venom, que deveria ter sido derrotado por Lars XVIII, estava vivo. E agora comanda o exército Salamander. Que inimigo temível!",
    "Lembre-se mais uma vez da Profecia do Fogo que você viu no planeta Odysseus.",
    "O demônio verde é Venom. Mas a que, exatamente, se refere o cristal?",
    "A Zelos Force está desaparecendo! Conseguimos! Você conseguiu!",
    "Assim, graças a 〈nome do jogador〉, a operação Seed Leek teve êxito. A paz retorna ao planeta Latis.",
    "Parabéns! Você é um grande piloto estelar.",
)
PT_LONGAS = {
    2:"Profecia do Fogo, capítulo 4. O grande demônio que emerge da terra aprisiona todo poder com sua força maligna. Essa força habita um núcleo reluzente.",
    3:"Profecia do Fogo, capítulo 3. Uma muralha gigantesca emerge da terra e avança contra nós. Uma esfera reluzente guarda o poder de controlar a armadura de ferro.",
    4:"Profecia do Fogo, capítulo 2. Uma muralha de aço protege a vida do demônio que saiu da esfera gigantesca. Um núcleo reluzente cria a muralha. Se o núcleo for derrotado, a muralha de aço desaparecerá.",
    5:"Profecia do Fogo, capítulo 5. O demônio verde de cinco olhos só pode ser aniquilado pelo cristal eterno.",
}
def chars(start, text):
    return {start+i:(char if char!="?" else None) for i,char in enumerate(text)}
def glyph_image(bits):
    return Image.fromarray(255*np.unpackbits(np.frombuffer(bits,dtype=np.uint8)).reshape(8,8))
def trace_fonts(r, profile, folder):
    directory=base(r)/"Validation"/r["id"]/f"jp-font-{profile}"
    directory.mkdir(parents=True,exist_ok=True)
    script=ROOT/"tools/font_jp.tcl"
    signature=sha((file_sha(script)+r["sha256"]+str(profile)).encode())
    checkpoint=directory/"capture.json"
    if not checkpoint.exists() or read(checkpoint)["signature"]!=signature or not (directory/"vram.bin").exists():
        env=dict(os.environ,GLYPH_OUTPUT=str(directory),GLYPH_PROFILE=str(profile),OPENMSX_USER_DATA=str(directory/"userdata"),OPENMSX_SYSTEM_DATA=str(ROOT/"vendor/openmsx/share"),SDL_AUDIODRIVER="dummy")
        launch([ROOT/"vendor/openmsx/openmsx.exe","-machine","C-BIOS_MSX1_JP","-carta",ROOT/r["rom"],"-romtype",r["mapper"],"-script",script],env=env,timeout=140,log=ROOT/"logs"/f"jp-font-{profile}.log")
        vram=(directory/"vram.bin").read_bytes()
        assert len(vram)==16384 and "pattern_base=3000" in (directory/"selection.txt").read_text()
        dump(checkpoint,{"signature":signature,"rom_id":r["id"],"profile":profile,"source_script":rel(script),"method":"Execução do carregador no banco 10. Perfil 1 preserva B original. Perfil 2 seleciona a outra lista através do registrador B no início da rotina. Captura depois da última transferência ao VDP.","vram":rel(directory/"vram.bin"),"register_log":rel(directory/"selection.txt")})
    return read(checkpoint)

def cartridge_font(raw, profile):
    patterns=bytearray(2048);origin=[None]*2048
    def off(bank,cpu):return bank*8192+(cpu-0xa000)
    def block(bank,source,dest,size):
        pos=off(bank,source)
        for j in range(size):
            patterns[dest+j]=raw[pos+j];origin[dest+j]=pos+j
    block(11,0xb9f9,0x70,0x50);block(11,0xba69,0xc0,0xd8)
    src=off(15,0xa912);dest=0x190
    while True:
        op=raw[src];src+=1
        if not op:break
        if op==0x80:
            dest=int.from_bytes(raw[src:src+2],"little")&0x7ff;src+=2;continue
        size=op&127
        for j in range(size):
            a=src+(j if op>=128 else 0)
            patterns[dest]=raw[a];origin[dest]=a;dest+=1
        src+=size if op>=128 else 1
    assert src==off(15,0xac8a)
    tbl=off(15,0xa8f8)+2*profile
    lst=off(15,int.from_bytes(raw[tbl:tbl+2],"little"))
    for i in range(raw[lst]):
        code,n,dest=raw[lst+1+3*i:lst+4+3*i]
        p=off(15,0xa90a)+2*code
        addr=int.from_bytes(raw[p:p+2],"little");block(15,addr,dest*8,n*8)
    return patterns,origin

def picture(r, record, out, language, n):
    data=iter(bytes.fromhex(record["source"]["bytes_hex"]));column=next(data);row=0
    start=0x388c if n==0 else 0x38cc
    layout=[]
    for value in data:
        if value==255:break
        if value==254:row+=1;column=next(data);continue
        layout.append((start+32*row+column,value))
        column+=1
    order=("intro-jp","intro-en","ending-good") if language=="ja" else ("intro-en","intro-jp","ending-good")
    if n:order=("ending-other",)
    points=[((a-0x3800)%32*8,(a-0x3800)//32*8) for a,c in layout]
    left=min(x for x,y in points);top=min(y for x,y in points)
    width=max(x for x,y in points)-left+8;height=max(y for x,y in points)-top+8
    samples=[];image=None
    for scene in order:
        idx=base(r)/"Graphics/Animations"/r["id"]/scene/"index.json"
        for key in read(idx)["keyframes"]:
            v=(ROOT/key["vram_source"]).read_bytes()
            if any(v[a]!=c for a,c in layout):continue
            actual=Image.open(ROOT/key["actual"]).convert("RGB")
            replay=Image.open(ROOT/key["replayed"]).convert("RGB")
            panel=Image.new("RGBA",(width,height));exact=0
            for x,y in points:
                box=(x,y,x+8,y+8);tile=actual.crop(box);exact+=sum(a==b for a,b in zip(tile.getdata(),replay.crop(box).getdata()))
                panel.paste(tile,(x-left,y-top))
            samples.append({"scene":scene,"frame_seconds":key["t"],"VDP":key["vram_source"],"actual":key["actual"],"replay":key["replayed"],"tile_indices_equal":len(layout),"confirmed_pixels":exact,"sampled_pixels":64*len(layout)})
            if image is None and exact==64*len(layout):image=panel
    assert image is not None,(language,n)
    path=out/f"{language}-ilustracao-{n}.png";image.save(path)
    return {"images":[rel(path)],"proofs":samples,"tile_positions":layout,"origin_pixels":[left,top],"status":"ilustração inserida pelo leitor de texto; posições conferidas na VRAM e pixels no replay","transcription":None}

def run():
    r=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="salamander")
    raw=(ROOT/r["rom"]).read_bytes();folder=base(r)/"Text/Original"/r["id"]
    out=folder/"japones";out.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:captures=list(pool.map(lambda n:trace_fonts(r,n,folder),(1,2)))
    shared={0:" ",0x32:".",0x33:",",0x34:"…",0x35:"!",0x36:"?",0x37:"「",0x38:"」",0x39:"ー",0x3a:"／"}
    for start,s in [(0x0e,"0123456789"),(0x18,"ABCDEFGHIJKLMNOPQRSTUVWXYZ"),*KANA.items(),*KANJI["partilhada"].items()]:shared.update(chars(start,s))
    profiles={}
    readings={0xb0:("壁","Parte inferior 土 e parte superior 辟"),
              0xb3:("青","Traços de 青 e base 月 na série de cores"),
              0xb8:("倒","亻 à esquerda, 至 no centro e 刂 à direita. A palavra 倒せば expressa a condição de derrota do núcleo"),
              0xbd:("鉄","金 comprimido à esquerda e 失 à direita. 鉄のよろい identifica a armadura de ferro"),
              0xbe:("操","扌 à esquerda e três bocas sobre 木 à direita. A versão inglesa usa CONTROL")}
    for i,cap in enumerate(captures,1):
        patterns,origin=cartridge_font(raw,i);vram=(ROOT/cap["vram"]).read_bytes()[0x3000:0x3800]
        letter=dict(shared)
        for st,s in KANJI["normal" if i==1 else "outra"].items():letter.update(chars(st,s))
        # O desenho de 0xDC é uma grafia compacta de 目. O código 0xD3 é um único tile composto.
        if i==1:
            letter.update({0xd3:"18",0xd4:"世",0xd5:"司",0xd6:"令",0xd7:"官",0xd8:"今",0xd9:"思",0xda:"君",0xdb:"五",0xdc:"目",0xdd:"持",0xde:"永",0xdf:"遠",0xe0:"失",0xe1:"敗",0xe2:"必",0xe3:"待",0xe4:"亡",0xe5:"日",0xe6:"成",0xe7:"功",0xe8:"対",0xe9:"抗",0xea:"反",0xeb:"応"})
        letter[0xf1]="第"
        # Os dois glifos reconhecíveis em 0x0E/0x0F corrigem o deslocamento da tabela numérica.
        rows={};board=Image.new("RGB",(16*34,16*41),"#1d2329");draw=ImageDraw.Draw(board)
        for k in range(256):
            start=k*8;resources=origin[start:start+8]
            if None in resources and k!=0:continue
            bits=bytes(patterns[start:start+8])
            if k:assert bits==vram[start:start+8],(i,k,bits.hex(),vram[start:start+8].hex())
            x=(k%16)*34;y=(k//16)*41
            tile=glyph_image(bits).resize((24,24),Image.Resampling.NEAREST);board.paste(tile,(x,y));draw.text((x,y+25),f"{k:02X}",fill="white")
            rows[k]={"code":k,"utf8":letter.get(k),"bits_hex":bits.hex(),"source_offsets":resources,"VDP_byte_match":bool(k)}
        if i==2:
            for code,(glyph,basis) in readings.items():
                assert rows[code]["utf8"]==glyph
                rows[code]["reading_evidence"]=basis
        path=out/f"fonte-{i}.png";board.save(path)
        meta=out/f"fonte-{i}.json";dump(meta,{"rom_id":r["id"],"profile":i,"loader":"p10:8044..80A6; p11:B9BF; p00:4D16","source_table":"p15:A8F8 e p15:A90A","glyphs":list(rows.values()),"trace":cap,"sheet":rel(path)})
        profiles[i]=rows
    result=[]
    for t in read(folder/"dialogue.json"):
        short=t["table"].startswith("cortos")
        language=t["language"]
        n=t["ordinal"];q=dict(id=t["id"],ordinal=n,table=t["table"],language=language,rom_id=r["id"],source=t["source"],rom_sha256=r["sha256"])
        if not short and n<2:
            q.update(picture(r,t,out,language,n));result.append(q);continue
        if short and n==0:
            q.update(status="alfabeto latino da abertura",transcription="EMERGENCY");result.append(q);continue
        # A escrita longa usa E6D1 como seletor em p01:7B06/7BC8. A entrada 5 usa a primeira tabela.
        profile=(2 if n in (10,11) else 1) if short else (1 if n==5 else 2);table=profiles[profile]
        data=bytes.fromhex(t["source"]["bytes_hex"]);k=1;pages=[[]];page=pages[0];page.append([data[0],[]])
        unresolved=[]
        while k<len(data):
            c=data[k];k+=1
            if c==255:break
            if c in (253,254):
                if c==253:page=[];pages.append(page)
                page.append([data[k],[]]);k+=1
            else:page[-1][1].append(c)
        assert k==len(data)
        def symbol(c):
            if c==252:return "〈プレイヤー名〉" if language=="ja" else "〈PLAYER NAME〉"
            if c==0x34:return "・" if language=="ja" else "·"
            if c==0x39 and language=="en":return "-"
            value=table.get(c,{}).get("utf8")
            if value is None:unresolved.append(c);return "{%02X}"%c
            return value
        lines=[["".join(map(symbol,line)) for col,line in p] for p in pages];images=[]
        for j,p in enumerate(pages):
            width=max(1,max(column+len(codes) for column,codes in p))
            image=Image.new("L",(8*width,8*len(p)),0)
            for y,(column,codes) in enumerate(p):
                for x,c in enumerate(codes):
                    if c in table:image.paste(glyph_image(bytes.fromhex(table[c]["bits_hex"])),((column+x)*8,8*y))
            pth=out/f"{'' if language=='ja' else 'en-'}{'curta' if short else 'longa'}-{n:02d}-p{j+1}.png";image.save(pth);images.append(rel(pth))
        q.update(profile=profile,transcription="\n\n".join("\n".join(p) for p in lines),lines=lines,pages=pages,images=images,unknown_codes=sorted(set(unresolved)),unresolved_occurrences=len(unresolved),font=rel(out/f"fonte-{profile}.json"),status="leitura visual dos glifos do cartucho; códigos sem atribuição conservados",method="Transcrição editorial de glifos 8×8 oriundos da ROM e verificados na VRAM. A composição usa os deslocamentos e quebras de linha/página do script. O nome variável permanece como campo.")
        result.append(q)
    dump(out/"mensagens.json",result)
    translations=[]
    for item in result:
        if item["language"]!="ja" or item["transcription"] is None:continue
        n=item["ordinal"];value=PT_CURTAS[n] if item["table"].startswith("cortos") else PT_LONGAS[n]
        translations.append({"id":item["id"]+":traducao:pt-BR","source_id":item["id"],"rom_id":r["id"],"language":"pt-BR","source_language":"ja","origin":"tradução editorial produzida nesta análise","source":rel(out/"mensagens.json"),"text":value,"unresolved_source_codes":item.get("unknown_codes",[])})
    dump(base(r)/"Text/Translations"/r["id"]/"editorial-pt-BR.json",translations)
    print(len(result),"entradas nas tabelas JP e EN;",sum(len(x.get("images",[])) for x in result),"páginas com fonte da ROM",flush=True)
if __name__=="__main__":run()
