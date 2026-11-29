"""Reabre os produtos extraídos e verifica as relações diretamente nas duas partituras."""
import csv
import json
import wave
from collections import Counter
from fractions import Fraction
from PIL import Image
from common import ROOT,base,corpus_ativo,dump,file_sha,read,rel

def check_gradius_msx_texts(rows, indices, counts, require):
    row=next(r for r in rows.values() if r["platform"]=="MSX" and r["game"]=="gradius")
    raw=(ROOT/row["rom"]).read_bytes()
    native=lambda addr:raw[addr-0x4000]
    word=lambda addr:int.from_bytes(raw[addr-0x4000:addr-0x4000+2],"little")
    own=[a for a in indices.values() if a["rom"]==row["id"]]
    for a in (a for a in own if a["role"]=="text.keyboard"):
        txt=(ROOT/a["file"]).read_text(encoding="utf8").rstrip("\n")
        start=a["source"]["string"]["file_offset"]
        require(raw[start:start+len(txt)+1]==txt.encode("ascii")+bytes([native(0x51b6)]),a["id"]+" · palavra e terminador")
        for ref in a["source"]["references"]:
            pointer=ref["cpu"]+int(ref["length"]==3)
            require(word(pointer)==start+0x4000,a["id"]+" · endereço da palavra")
        counts["palavras_de_teclado_relidas"]+=1

    # Reconstrói os bits da fonte diretamente nos endereços físicos de cada glifo.
    patterns=bytearray(2048)
    for load in (0x5851,0x585d):
        rom_src=word(load+1)-0x4000;offset=word(load+4)-0x2000;length=word(load+7)
        patterns[offset:offset+length]=raw[rom_src:rom_src+length]
    def sequence(address):
        events=[]
        while True:
            cell=word(address)-0x3800;address+=2
            while native(address)<0xfe:
                events.append((cell,native(address)));cell+=1;address+=1
            delimiter=native(address);address+=1
            if delimiter==0xff:return events
    def label(code):
        if code==0:return " "
        if 0x10<=code<=0x19:return chr(48+code-0x10)
        if code==0x1a:return "©"
        return chr(65+code-0x21)
    limit=native(0x4c38);basetable=word(0x4c51)
    ptrs=[(i+1,"japones" if i+1==limit else "comum",word(basetable+2*i)) for i in range(limit)]
    ptrs.append((limit,"internacional",word(0x4c4c)))
    step=native(0x4eb3);gap=native(0x4ea8)
    for loop,region,ptr in ptrs:
        slug=f"volta-{loop}-{region}"
        get=lambda category:indices[row["id"]+"/"+category+"/"+slug]
        first=sequence(ptr);bonus=sequence(word(0x4c71))
        require((ROOT/get("textos")["file"]).read_text(encoding="utf8").strip()=="".join(label(ch) for _,ch in first).strip(),slug+" · texto de fim de volta")
        with Image.open(ROOT/get("animacoes")["file"]) as movie, Image.open(ROOT/get("cenas")["file"]) as still:
            plane=Image.new("L",(256,192),0);pix=plane.load();frame=0;clock=0;end_ms=movie.info["duration"]
            for i,(cell,code) in enumerate(first+bonus):
                for y in range(8):
                    bits=patterns[8*code+y]
                    for x in range(8):pix[(cell%32)*8+x,(cell//32)*8+y]=255 if bits&(128>>x) else 0
                while frame+1<movie.n_frames and end_ms<=round(clock*1000/60):
                    frame+=1;movie.seek(frame);end_ms+=movie.info["duration"]
                require(movie.convert("L").tobytes()==plane.tobytes(),slug+" · escrita nativa do glifo "+str(i))
                counts["etapas_de_escrita_de_encerramento_reconferidas"]+=1
                clock+=step+(gap if i==len(first)-1 else 0)
            require(plane.tobytes()==still.convert("L").tobytes(),slug+" · tela final")
            require(abs(end_ms-round(clock*1000/60))<=1,slug+" · duração de escrita")
        counts["letreiros_de_fim_de_volta_remontados_independentemente"]+=1

def run():
    issues=[];counts=Counter();indices={};score_cache={};media=Counter();rom_sizes={}
    rows={r["id"]:r for r in corpus_ativo()};result=[]
    def require(condition,message):
        if not condition:issues.append(message)
    for r in rows.values():
        path=ROOT/r["rom"];rom_sizes[r["id"]]=path.stat().st_size
        require(file_sha(path)==r["sha256"],r["id"]+" · SHA da ROM")
        root=base(r)/"AssetsROM"/r["id"]
        headers=sorted(root.glob("index-*.json"))
        assets=read(root/"lista.json")["assets"];listed={a["file"] for a in assets}
        merged=[]
        for header in headers:
            book=read(header)
            require(book["sha256"]==r["sha256"] and book["rom"]==r["rom"],str(header))
            merged.extend(book["assets"])
        require(assets==merged,r["id"]+" · o índice consolidado diverge dos índices das categorias")
        loose={rel(p) for p in root.rglob("*") if p.is_file() and p not in headers and p!=root/"lista.json"}-listed
        for name in sorted(loose):issues.append("Arquivo fora do inventário · "+name)
        for a in assets:
            key=a["id"];path=ROOT/a["file"];kind=path.suffix.lower()
            require(a["rom"]==r["id"] and key not in indices,key+" · ID ou ROM")
            indices[key]=a
            if not path.is_file():
                issues.append(key+" · arquivo ausente");continue
            require(file_sha(path)==a["sha256"],key+" · SHA do arquivo")
            require(bool(a["source"]),key+" · proveniência vazia")
            origins=a["source"] if isinstance(a["source"],list) else [a["source"]]
            for origin in origins:
                if not isinstance(origin,dict):continue
                for start,length in origin.get("file_ranges_offset_length",[]):
                    require(0<=start and length>0 and start+length<=rom_sizes[r["id"]],key+" · faixa física fora da ROM")
                if "file_ranges_offset_length" in origin and not origin["file_ranges_offset_length"]:
                    counts["origens_com_lista_de_faixas_vazia"]+=1
                if "file_offset" in origin and "length" in origin:
                    of,n=origin["file_offset"],origin["length"]
                    if isinstance(of,int) and isinstance(n,int):
                        require(0<=of and 0<=n and of+n<=rom_sizes[r["id"]],key+" · endereço ou tamanho da origem")
            if kind==".png":
                with Image.open(path) as im:
                    require(im.format=="PNG" and min(im.size)>0,key+" · imagem")
                    im.verify()
            elif kind==".wav":
                with wave.open(str(path),"rb") as w:
                    require(w.getnframes()>0 and w.getsampwidth()>0,key+" · áudio")
            elif kind==".mid":
                d=path.read_bytes()
                require(d[:4]==b"MThd" and d[14:18]==b"MTrk",key+" · MIDI")
            elif kind==".json":
                obj=read(path)
                if a["category"]=="partituras":score_cache[key]=obj
            elif kind==".txt":path.read_text(encoding="utf8")
            media[kind]+=1
        result.append({"id":r["id"],"sha256":r["sha256"],"arquivos":len(assets),"indices":len(headers)})
    check_gradius_msx_texts(rows,indices,counts,require)
    folder=ROOT/"Comparacao";matches=read(folder/"assets-em-comum.json")
    for m in matches:
        left,right=m["msx"],m["nes"];d=m["detail"]
        require(left in indices and right in indices,"Par com referência ausente · "+m["label"])
        require(rows[indices[left]["rom"]]["platform"]=="MSX" and rows[indices[right]["rom"]]["platform"]=="NES","Plataformas do par · "+left)
        for alias in d.get("msx_aliases",[])+d.get("nes_aliases",[]):require(alias in indices,alias+" · alias")
        if "length" in d and "MSX_channel_index" in d:
            count=d["length"];nt=[]
            for k,side in (("MSX",left),("NES",right)):
                begin=d[k+"_first_note"];channel=score_cache[side]["channels"][d[k+"_channel_index"]]
                nt.append(channel["notes"][begin:begin+count])
            require(count==len(nt[0])==len(nt[1]),left+" · tamanho da frase")
            factor=Fraction(d["NES_to_MSX_duration"])
            for x,y in zip(*nt):
                ok=(y[2]-x[2]==d["shift_semitones"] and (y[1]-y[0])==factor*(x[1]-x[0]) and y[0]-nt[1][0][0]==factor*(x[0]-nt[0][0][0]))
                if not ok:
                    issues.append(left+" · notas ou pausas divergentes em "+right);break
            counts["frases_recalculadas"]+=1
        if m["classification"]=="EXACT" and "native_masks_equal" in d:
            with Image.open(ROOT/indices[left]["file"]) as x, Image.open(ROOT/indices[right]["file"]) as y:
                require(x.size==y.size and x.convert("L").tobytes()==y.convert("L").tobytes(),left+" · máscara de letra")
            counts["mascaras_identicas_recalculadas"]+=1
        if m["classification"]=="EXACT" and "line" in d:
            for key in (left,right):
                lines=(ROOT/indices[key]["file"]).read_text(encoding="utf8").splitlines()
                require(d["line"] in {" ".join(line.upper().split()) for line in lines},key+" · linha de texto")
            counts["linhas_textuais_reconferidas"]+=1
    from PIL import ImageChops
    from functools import lru_cache
    @lru_cache(maxsize=None)
    def ink(key):
        with Image.open(ROOT/indices[key]["file"]) as opened:
            im=opened.convert("RGBA")
            red,green,blue,alpha=im.split()
            m=alpha if alpha.getextrema()[0]==0 else ImageChops.lighter(ImageChops.lighter(red,green),blue)
            m=m.point(lambda x:255 if x else 0)
            return m.crop(m.getbbox())
    with (folder/"formas-em-comum.csv").open(encoding="utf-8-sig",newline="") as f:
        transforms={"espelho horizontal":Image.Transpose.FLIP_LEFT_RIGHT,"espelho vertical":Image.Transpose.FLIP_TOP_BOTTOM,"rotação 180°":Image.Transpose.ROTATE_180}
        for pair in csv.DictReader(f):
            left=ink(pair["msx"]);right=ink(pair["nes"])
            if pair["transform_on_nes"] in transforms:right=right.transpose(transforms[pair["transform_on_nes"]])
            require(left.size==right.size and left.tobytes()==right.tobytes() and left.histogram()[255]==int(pair["foreground_pixels"]),pair["msx"]+" · silhueta")
            counts["pares_de_silhuetas_reconferidos"]+=1
    for m in matches:
        if "msx_frames" in m["detail"]:
            for left,right in zip(m["detail"]["msx_frames"],m["detail"]["nes_frames"]):
                a,z=ink(left),ink(right)
                require(a.size==z.size and a.tobytes()==z.tobytes(),left+" · sequência")
                counts["quadros_de_impacto_reconferidos_por_revisao"]+=1
    for a in indices.values():
        src=a["source"]
        if not isinstance(src,dict):
            continue
        key=a["id"]
        if "stages" in src and "object_attribute" in src and "state" in a.get("details",{}):
            row=rows[a["rom"]]
            rom_path=ROOT/row["rom"]
            flag=src["object_attribute"]
            with rom_path.open("rb") as cartridge, Image.open(ROOT/a["file"]) as rendered:
                for entry in src["stages"]:
                    reference=indices[entry["record_asset"]]
                    cartridge.seek(entry["record"]["file_offset"])
                    marker=cartridge.read(1)[0]
                    ordinary_or=(row["game"]=="gradius2" or (marker==0xfd if row["region"]=="Japan" else marker>=128))
                    native=reference["details"]["parts_y_tile_attr_x"]
                    for original,piece in zip(native,entry["pieces_y_tile_attribute_x"]):
                        original_colour=original[2]&3
                        expected=(original_colour | (flag&3)) if ordinary_or else ((original_colour ^ 1) if flag&8 else (flag&3 if flag else original_colour))
                        require(expected==piece[2]&3 and (piece[0],piece[1],piece[3])==(original[0],original[1],original[3]),key+" · cor ou posição de peça")
                    require(len(native)==len(entry["pieces_y_tile_attribute_x"]),key+" · contagem de peças")
                    if not flag:
                        with Image.open(ROOT/reference["file"]) as source_image:
                            require(source_image.convert("RGBA").tobytes()==rendered.convert("RGBA").tobytes(),key+" · remontagem de ficha e paleta")
                counts["poses_de_naves_e_disparos_nes_reconferidas"]+=1
        if a["category"]=="animacoes" and "frame_assets" in src and "ticks_per_frame" in a.get("details",{}):
            ids=src["frame_assets"];ticks=a["details"]["ticks_per_frame"]
            with Image.open(ROOT/a["file"]) as anim:
                rate=a["details"]["rate_hz"];origin=a["details"]["origin"];elapsed=0;timeline=[]
                for i in range(anim.n_frames):
                    anim.seek(i)
                    elapsed+=anim.info["duration"]
                    timeline.append((elapsed,anim.convert("RGBA").copy()))
                require(abs(elapsed-1000*sum(ticks)/rate)<=len(ticks),key+" · duração da animação")
                elapsed=0
                for frame,steps in zip(ids,ticks):
                    item=indices[frame];x,y=item["details"]["origin"]
                    with Image.open(ROOT/item["file"]) as parts:
                        expected=Image.new("RGBA",anim.size)
                        expected.paste(parts.convert("RGBA"),(x-origin[0],y-origin[1]))
                    sample=(elapsed+steps/2)*1000/rate
                    actual=next((im for end,im in timeline if end>sample),None)
                    require(actual is not None and expected.tobytes()==actual.tobytes(),key+" · quadro ou âncora da animação")
                    elapsed+=steps
                    counts["quadros_de_naves_reconferidos"]+=1
        if a.get("role")=="hud.weapon.label":
            row=rows[a["rom"]]
            with (ROOT/row["rom"]).open("rb") as cartridge:
                cartridge.seek(src["bitmap"]["file_offset"])
                pattern=cartridge.read(src["bitmap"]["length"])
            with Image.open(ROOT/a["file"]) as original:
                picture=original.convert("RGBA")
                for y in range(8):
                    mask=[bool(pixel[3]) for pixel in list(picture.getdata())[y*picture.width:(y+1)*picture.width]]
                    native=[bool(pattern[8*(x//8)+y]&(128>>(x%8))) for x in range(picture.width)]
                    require(mask==native,key+" · letras do mostrador")
            counts["letreiros_de_equipamento_relidos"]+=1
    for a in indices.values():
        if a.get("role")!="audio.sample.dmc":
            continue
        import struct
        row=rows[a["rom"]];src=a["source"]
        with (ROOT/row["rom"]).open("rb") as cart:
            cart.seek(src["parameter_file"]);control,initial,offset,count=cart.read(4)
            cpu=0xc000+64*offset
            size=16*count+1
            physical=row["prg_start"]+row["prg_size"]-16384+cpu-0xc000
            cart.seek(physical);bits=cart.read(size)
        require(bits==(ROOT/indices[src["native_asset"]]["file"]).read_bytes(),a["id"]+" · amostra da PRG")
        periods={15:54,13:85,8:190,9:160,7:214}
        with wave.open(str(ROOT/a["file"]),"rb") as sound:
            frames=sound.getnframes()
            require(frames==len(bits)*8 and sound.getframerate()==round(39375000/(22*periods[control&15])),a["id"]+" · relógio e duração do DMC")
            samples=struct.unpack("<"+"h"*frames,sound.readframes(frames))
        level=initial
        for n,sample in enumerate(samples):
            step=2 if (bits[n//8]>>(n%8))&1 else -2
            if 0<=level+step<128:
                level+=step
            if sample!=(level-64)*512:
                require(False,a["id"]+" · níveis diferenciais do DMC")
                break
        counts["amostras_dmc_decodificadas_e_reconferidas"]+=1
    recording=read(folder/"salamander-200-notas.json")
    for part in recording["partes"]:
        path=ROOT/part["audio"]
        require(file_sha(path)==part["sha256"],str(path)+" · SHA da audição")
        with wave.open(str(path),"rb") as wav:
            rate=score_cache[part["id"]]["nominal_ticks_per_second"]
            require(abs(wav.getnframes()-wav.getframerate()*part["ticks"]/rate)<=1,str(path)+" · duração")
    for a in indices.values():
        if a.get("role")!="stage.page":continue
        s=a["source"];require(s["event_asset"] in indices and s["map_asset"] in indices,a["id"]+" · origem da página")
        require(s["native_page"] in read(ROOT/indices[s["map_asset"]]["file"])["order"],a["id"]+" · página nativa")
        counts["paginas_com_ordem_e_evento_verificados"]+=1
    with (folder/"assets-da-rom.csv").open(encoding="utf-8-sig",newline="") as f:
        csv_ids={a["ID"] for a in csv.DictReader(f)}
    require(set(indices)==csv_ids,"IDs do CSV")
    report={"verificacao":"ROMs, arquivos, endereços explícitos, matrizes e relações de notas, glifos e texto",
            "roms":result,"arquivos_verificados":len(indices),"formatos":dict(media),"relacoes_verificadas":len(matches),
            "conferencias":dict(counts),"problemas":issues,
            "alcance":"Integridade dos arquivos catalogados e das evidências indicadas. O total de conteúdo existente nos cartuchos continua em apuração."}
    dump(folder/"verificacao-assets.json",report)
    print(len(indices),"arquivos;",len(matches),"relações;",len(issues),"problemas",issues[:6],flush=True)
    if issues:raise SystemExit(1)

if __name__=="__main__":run()

