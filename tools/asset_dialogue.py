"""Roteiros, glifos e páginas tipográficas de Salamander, lidos das duas tabelas da ROM."""
from asset_rom import *
from japanese import cartridge_font,chars,KANA,KANJI,glyph_image
from asset_score import spanmap

def run():
    r=next(i for i in corpus() if i["platform"]=="MSX" and i["game"]=="salamander")
    b=AssetBook(r,"dialogos");raw=b.raw;bank=15*8192
    words={0:" ",0x32:".",0x33:",",0x34:"…",0x35:"!",0x36:"?",0x37:"「",0x38:"」",0x39:"ー",0x3a:"／"}
    for a,t in [(14,"0123456789"),(24,"ABCDEFGHIJKLMNOPQRSTUVWXYZ"),*KANA.items(),*KANJI["partilhada"].items()]:
        words.update(chars(a,t))
    fonts={}
    for profile in (1,2):
        bits,offsets=cartridge_font(raw,profile)
        table=dict(words)
        for a,t in KANJI["normal" if profile==1 else "outra"].items():table.update(chars(a,t))
        if profile==1:table.update(chars(0xd4,"世司令官今思君五目持永遠失敗必待亡日成功対抗反応"));table[0xd3]="18"
        table[0xf1]="第"
        fonts[profile]=(bits,offsets,table)
        sheet=Image.new("L",(128,128))
        for i in range(256):sheet.paste(glyph_image(bits[i*8:i*8+8]),(8*(i%16),8*(i//16)))
        b.add("fontes",f"dialogos-{profile}",f"Fonte das janelas · banco de caracteres {profile}",sheet,
              {"file_ranges_offset_length":spanmap(o for o in offsets if o is not None),"loader_cpu":0x8044},role="font")
    for pos,count,size,lang in ((0xb002,22,"curto","ja"),(0xb4b6,22,"curto","en"),(0xb725,6,"longo","ja"),(0xb90a,6,"longo","en")):
        for i in range(count):
            ptr=bank+((pos+2*i)&8191);cpu=int.from_bytes(raw[ptr:ptr+2],"little");start=bank+(cpu&8191)
            idx=start;pages=[[{"column":raw[idx],"tiles":[]}]];idx+=1
            while raw[idx]!=255:
                c=raw[idx];idx+=1
                if c in (253,254):
                    if c==253:pages.append([])
                    pages[-1].append({"column":raw[idx],"tiles":[]});idx+=1
                else:pages[-1][-1]["tiles"].append(c)
            key=f"dialogo-{size}-{i:02d}-{lang}"
            src={"pointer_file":ptr,"bank":15,"cpu":cpu,"file_offset":start,"length":idx-start+1,
                 "bytes":raw[start:idx+1].hex(),"language":lang}
            title=f"Salamander · diálogo {size} {i} · {lang}"
            b.add("glifos",key,title,pages,src,role="text.native")
            if size=="longo" and i<2:continue  # São ilustrações com tiles próprios, não letras.
            if size=="curto" and i==0:
                alphabet={0:" ",**chars(0x21,"ABCDEFGHIJKLMNOPQRSTUVWXYZ")}
                text="".join(alphabet.get(c,"⟦%02X⟧"%c) for c in pages[0][0]["tiles"])
                b.add("textos",key,title,text,src,role="text.script")
                continue
            profile=(2 if i in (10,11) else 1) if size=="curto" else (1 if i==5 else 2)
            bits,offsets,lookup=fonts[profile];text=[]
            for j,page in enumerate(pages):
                lines=[];used=set()
                w=max(1,max(ln["column"]+len(ln["tiles"]) for ln in page))
                img=Image.new("L",(w*8,len(page)*8))
                for y,ln in enumerate(page):
                    line=[]
                    for x,c in enumerate(ln["tiles"],ln["column"]):
                        if c==252:line.append("〈プレイヤー名〉" if lang=="ja" else "〈PLAYER NAME〉");continue
                        ch=lookup.get(c,"⟦%02X⟧"%c)
                        if c==0x34:ch="・" if lang=="ja" else "·"
                        if c==0x39 and lang=="en":ch="-"
                        line.append(ch)
                        img.paste(glyph_image(bits[8*c:8*c+8]),(8*x,8*y))
                        used.update(o for o in offsets[8*c:8*c+8] if o is not None)
                    lines.append("".join(line))
                text.append("\n".join(lines))
                b.add("legendas",key+f"-p{j+1}",title+f" · página {j+1}",img,
                      {**src,"font_profile":profile,"glyph_file_ranges":spanmap(used)},role="text.glyphs",group=key,
                      detail={"style":"glifos de 8×8 em monocromia, preservando as colunas da janela","player_name":"campo variável preservado na transcrição"})
            b.add("textos",key,title,"\n\n".join(text),src,role="text.script",group=key,
                  detail={"font_profile":profile,"transcription":"leitura dos glifos do texto original"})
    b.finish()

if __name__=="__main__":run()
