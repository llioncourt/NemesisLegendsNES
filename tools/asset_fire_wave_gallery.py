"""Valida as 94 entradas de cada revisão na fase 3, fichas e junções da serpente, e monta a galeria."""
from collections import Counter
from html import escape
from PIL import Image
from common import ROOT,corpus,base,read,dump,write
from graphics import palette_nes
from asset_nes_banked import unpack_ppu


def verify(r):
    dr=base(r)/"AssetsROM"/r["id"];raw=(ROOT/r["rom"]).read_bytes();prg=r["prg_start"];end=prg+r["prg_size"];jp=r["region"]=="Japan"
    load=lambda name:read(dr/("index-"+name+".json"))["assets"]
    generated=load("ondas-de-fogo");index={a["id"]:a for a in generated+load("erupcoes")+load("chefes-de-fundo")}
    actors=[(a,read(ROOT/a["file"])) for a in generated if a["category"]=="ondas"]
    word=lambda pos:int.from_bytes(raw[pos:pos+2],"little")
    table=word(end-16384+((0xc069 if jp else 0xc2b1)&16383));phys=lambda a:prg+65536+(a&16383)
    expected=set();n=(word(phys(table))-table)//2
    for page in range(n):
        p=phys(word(phys(table+2*page)))
        while raw[p]!=255:
            trig,cmd=raw[p:p+2];qty=1+cmd//64
            for j in range(qty):
                pos=p+2+2*j
                expected.add((page,pos,p,trig,cmd%64,raw[pos],raw[pos+1]))
            p+=2+2*qty
    got=set();stats=Counter()
    for a,model in actors:
        for e in model["placements"]:
            got.add((e["page"],e["member_file"],e["command_file"],e["trigger"],model["actor"],e["cross"],e["parameter"]))
            assert e["graphics"] and all(i in index for i in e["graphics"])
    assert got==expected;stats["native_placements"]=len(got);stats["native_actor_types"]=len(actors)
    gr=next(a for a in load("bancos") if a["category"]=="mapas" and a["group"]=="3")["source"]
    gfx=bytearray(8192)
    for block in gr["chr"]["streams"]:
        pos=block["file_offset"];n=block["length"];packets,used=unpack_ppu(raw,pos,pos+n);assert n==used
        for dest,data in packets:
            for j,value in enumerate(data):
                if dest+j<len(gfx):gfx[dest+j]=value
    pal=[15]*32;seek=gr["palette_file"]
    for i in range(32):
        if i%4:pal[i]=raw[seek];seek+=1
    RGB=palette_nes().tolist();signed=lambda v:(v^128)-128
    for a in (x for x in generated if x["role"].startswith("enemy.fire-wave.")):
        d=a["details"];rec=d["record"];p=a["source"]["record"]["file_offset"];attr=d["object_attribute"]
        if rec<2:
            assert raw[p:p+4]==bytes(4)
            im=Image.new("RGBA",(1,1));parts=[]
        else:
            flag=raw[p]
            one=(flag==253 if jp else flag>=128);simple=rec<128 or one
            if rec<128:
                parts=[(-8,raw[p],raw[p+1],-8)]
                if raw[p+2] or jp:parts.append((-8,raw[p+2],raw[p+3],0))
            elif one:parts=[(-8,raw[p+1],raw[p+2],-4)]
            else:
                rev=jp and flag>253;n=raw[p+1] if rev else flag;q=p+1+int(rev)
                parts=[]
                for j in range(n):
                    y,t,f,x=raw[q+4*j:q+4*j+4]
                    parts.append((-16-signed(y) if rev else signed(y),t,f^128 if rev else f,signed(x)))
            ox,oy=min(x for y,t,f,x in parts),min(y for y,t,f,x in parts)
            im=Image.new("RGBA",(max(x+8 for y,t,f,x in parts)-ox,max(y+16 for y,t,f,x in parts)-oy))
            px=im.load()
            for y,t,f,x in parts[::-1]:
                if simple:f|=attr
                elif attr:f=(f&252)|(((f&3)^1) if attr&8 else attr&3)
                for yy in range(16):
                    sy=15-yy if f&128 else yy;tile=(t&1)*256+(t&254)+sy//8
                    lo=gfx[16*tile+sy%8];hi=gfx[16*tile+sy%8+8]
                    for xx in range(8):
                        bit=xx if f&64 else 7-xx;colour=((lo>>bit)&1)+2*((hi>>bit)&1)
                        if colour:px[x-ox+xx,y-oy+yy]=(*RGB[pal[16+4*(f&3)+colour]&63],255)
        with Image.open(ROOT/a["file"]) as file:
            assert file.size==im.size and file.convert("RGBA").tobytes()==im.tobytes(),a["id"]
        stats["native_sprite_or_empty_record"]=stats.get("native_sprite_or_empty_record",0)+1
    for a in (x for x in generated if x["role"]=="enemy.fire-serpent.straight"):
        d=a["details"];parts=d["body"];angle=d["child_direction"]
        dx,dy=[signed(raw[q["file_offset"]+angle]) for q in a["source"]["links_xy"]]
        assert len(parts)==8;assert all((x,y)==(i*dx,i*dy) for i,(_,x,y) in enumerate(parts))
        head=parts[0][0];tail=parts[-1][0]
        assert index[head]["details"]["record"]==178+((d["head_direction"]+10)%32)//4
        assert all(index[k]["details"]["record"]==89 for k,x,y in parts[1:-1]);assert index[tail]["details"]["record"]==90
        with Image.open(ROOT/a["file"]) as full:
            result=Image.new("RGBA",full.size)
            for k,x,y in reversed(parts):
                z=index[k];ox,oy=z["details"]["origin"];origin=d["origin"]
                with Image.open(ROOT/z["file"]) as sprite:result.alpha_composite(sprite.convert("RGBA"),(x+ox-origin[0],y+oy-origin[1]))
            assert result.tobytes()==full.convert("RGBA").tobytes()
        stats["serpent_pictures"]+=1;stats["segment_positions"]+=len(parts)
    return actors,index,stats


def run():
    out=ROOT/"Comparacao";counts={};rows=corpus();total=Counter()
    html=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Fase de fogo de Salamander</title><style>body{max-width:1000px;margin:34px auto;padding:0 16px;background:#11171f;color:#ecf1f6;font:16px system-ui}a{color:#a4dfff}img{image-rendering:pixelated;max-width:100%;background:#080b10}section{display:flex;gap:2em;flex-wrap:wrap}figure{margin:8px 0}figcaption{margin:6px 0}table{width:100%;border-collapse:collapse}td,th{padding:.5em;text-align:left;border-bottom:1px solid #44505c}summary{cursor:pointer}</style><a href="assets-da-rom.html">Inventário</a><h1>A fase de fogo de Salamander e Life Force</h1><p>Os sete códigos da tabela da fase 3 levam a 94 entradas em cada cartucho. A serpente móvel usa uma cabeça, seis elos centrais e uma cauda. O dragão da sala final desenha a cabeça no cenário e sobrepõe sprites móveis. <a href="erupcoes-salamander.html">Ver os arcos de fogo animados</a>.</p>']
    for r in rows:
        if r["platform"]!="NES" or r["game"]!="salamander":continue
        actors,index,stat=verify(r);counts[r["id"]]=dict(stat);total.update(stat)
        a,m=next(x for x in actors if x[1]["actor"]==56)
        html.append('<h2>'+escape(r["name"])+'</h2><section>')
        def figure(k,caption):
            z=index[k];f=escape(z["file"])
            with Image.open(ROOT/z["file"]) as im:width=min(3*im.width,290)
            return '<figure><a href="../'+f+'"><img width="'+str(width)+'" loading="lazy" src="../'+f+'" alt="'+escape(caption)+'"></a><figcaption>'+escape(caption)+'</figcaption></figure>'
        for i in (16,21,24):html.append(figure(m["mechanism"]["straight_directions"][i],"Serpente · direção "+str(i)))
        a,m=next(x for x in actors if x[1]["actor"]==54)
        html.append(figure(m["mechanism"]["map_and_jaws"][-1],"Dragão final · boca aberta"))
        html.append('</section><p>As 32 imagens da serpente mostram configurações em linha reta. A matriz conserva a distância e o desenho de cada elo para também remontar as curvas.</p><table><tr><th>Código</th><th>O que o cartucho cria</th><th>Entradas</th></tr>')
        for a,m in actors:
            html.append('<tr><td>$%02X</td><td><a href="../%s">%s</a></td><td>%d</td></tr>'%(m["actor"],escape(a["file"]),escape(a["name"]),len(m["placements"])))
        html.append('</table>')
    dump(out/"verificacao-fase-de-fogo.json",{"roms":counts,"total":dict(total)})
    html.append('<p><a href="verificacao-fase-de-fogo.json">Conferência de cada edição</a></p></html>');write(out/"fase-de-fogo-salamander.html","".join(html));print("Fase de fogo",dict(total))
if __name__=="__main__":run()

