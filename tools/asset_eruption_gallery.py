"""Releitura dos pacotes de lava, comparação pixel a pixel e acesso aos quadros originais por revisão."""
from collections import Counter
from html import escape
from io import BytesIO
from PIL import Image,ImageDraw
import numpy as np
from common import ROOT,base,corpus,read,dump,write
from asset_nes_banked import unpack_ppu
from asset_enemy_gallery import font


def verify(row):
    root=base(row)/"AssetsROM"/row["id"];raw=(ROOT/row["rom"]).read_bytes()
    items=read(root/"index-erupcoes.json")["assets"];lookup={a["id"]:a for a in items}
    bg=next(a for a in read(root/"index-bancos.json")["assets"] if a["category"]=="mapas" and a["group"]=="3")
    mapdata=read(ROOT/bg["file"]);patterns=bytearray(8192);gr=bg["source"]
    for stream in gr["chr"]["streams"]:
        addr=stream["file_offset"];n=stream["length"];chunks,used=unpack_ppu(raw,addr,addr+n);assert used==n
        for dest,bits in chunks:
            for j,v in enumerate(bits[:max(0,8192-dest)]):patterns[dest+j]=v
    q=gr["palette_file"];palette=[15]+list(raw[q:q+3])+[15]+list(raw[q+3:q+6])+[15]+list(raw[q+6:q+9])+[15]+list(raw[q+9:q+12])
    jp=row["region"]=="Japan";end=row["prg_start"]+row["prg_size"]
    def fixed(a):return end-16384+(a&16383)
    bank=raw[fixed((0xe5ba if jp else 0xe6b4)+2)]&7
    def bankfile(a):return row["prg_start"]+16384*bank+(a&16383)
    def word(i):return raw[i]+256*raw[i+1]
    table=bankfile(0x92f7 if jp else 0x92ab);records=[];counts=Counter()
    wavebank=row["prg_start"]+65536;wtab=wavebank+(word(fixed((0xc065 if jp else 0xc2ad)+4))&16383)
    wn=((word(wtab)&16383)-(wtab-wavebank))//2;entries=[]
    for pg in range(wn):
        at=wavebank+(word(wtab+2*pg)&16383)
        while raw[at]!=255:
            cmd=raw[at+1];n=1+cmd//64
            if cmd%64==32:entries.extend((pg,raw[at],raw[key],raw[key+1],key) for key in range(at+2,at+2+2*n,2))
            at+=2+2*n
    def signed(x):return (x+128)%256-128
    for a in [z for z in items if z["category"]=="ondas"]:
        model=read(ROOT/a["file"]);side=a["details"]["side"];x0,y0,x1,y1=model["tile_box_relative"]
        anchors={(r[2]+(4 if side else -4))//8 for r in entries if (r[3]>>1)&1==side};ay,=anchors
        assert model["ppu_alignment_mod4"]==[2,ay%4]
        inp=sorted((z["order_index_at_trigger"],z["trigger"],z["cross"],z["flag"],z["member_file"]) for z in model["placements"])
        assert inp==sorted(e for e in entries if (e[3]>>1)&1==side)
        counts["placements"]+=len(inp)
        colours={};tiles={};inkmaps=[mapdata["pages"][str(p)]["attrs"] for p in set(mapdata["order"][z[0]+1] for z in inp)]
        for y in range(y0,y1):
            for x in range(x0,x1):
                vals={v for k in inkmaps for v in k[model["map_row_anchor"]+y]}
                if len(vals)==1:colours[x,y]=vals.pop()
        pc=bankfile(word(table+2*side))
        with Image.open(ROOT/lookup[model["animation"]]["file"]) as anim:
            assert anim.n_frames==len(model["frames"])
            for i,key in enumerate(model["frames"]):
                begin=bankfile(word(pc+2*i));ptr=begin
                while raw[ptr] not in (254,255):
                    size,dy,dx=raw[ptr:ptr+3];ptr+=3
                    for j in range(size):tiles[signed(dx),signed(dy)+j]=raw[ptr+j]
                    counts["native_tile_writes"]+=size;ptr+=size
                if raw[ptr]==254:
                    ptr+=1
                    while raw[ptr]!=255:
                        dy,dx,v=raw[ptr:ptr+3];ptr+=3
                        bx,by=(2+signed(dx))//4,(ay+signed(dy))//4
                        for yy in range(y0,y1):
                            for xx in range(x0,x1):
                                sx,sy=xx+2,yy+ay
                                if sx//4==bx and sy//4==by:colours[xx,yy]=(v>>((sy&2)*2+(sx&2)))&3
                        counts["native_attribute_writes"]+=1
                assert model["program"][i]["packet"]["file_offset"]==begin and model["program"][i]["packet"]["length"]==ptr-begin+1
                original=np.full(((y1-y0)*8,(x1-x0)*8),64,np.uint8)
                for (x,y),t in tiles.items():
                    char=4096+16*t
                    for dy in range(8):
                        low,high=patterns[char+dy],patterns[char+8+dy]
                        for dx in range(8):
                            bit=7-dx;pixel=((low>>bit)&1)+2*((high>>bit)&1)
                            if pixel:original[(y-y0)*8+dy,(x-x0)*8+dx]=palette[4*colours[x,y]+pixel]
                with Image.open(ROOT/lookup[key]["file"]) as png:
                    assert png.info.get("transparency")==64 and np.array_equal(np.asarray(png),original)
                    anim.seek(i);assert anim.convert("RGBA").tobytes()==png.convert("RGBA").tobytes()
                counts["png_and_animation_frames"]+=1
            counts["programs"]+=1
        records.append((a,model,lookup))
    return records,counts


def run():
    out=ROOT/"Comparacao";revs=[];summary={};tot=Counter()
    for cart in corpus():
        if cart["platform"]!="NES" or cart["game"]!="salamander":continue
        models,checked=verify(cart);revs.append((cart,models));summary[cart["id"]]=dict(checked);tot.update(checked)
    dump(out/"verificacao-erupcoes.json",{"roms":summary,"total":dict(tot)})
    _,example=next((r,m) for r,m in revs if r["name"]=="Life Force (USA)")
    board=Image.new("RGB",(664,215),"#151b24");ink=ImageDraw.Draw(board);ink.text((12,6),"Salamander / Life Force · arcos de fogo",font=font(22),fill="#f0f3f7")
    for j,(a,model,index) in enumerate(example):
        x=10+326*j;ink.text((x,41),("Chão","Teto")[j]+" · quadro 9 de 23",font=font(15),fill="#cad7e3")
        with Image.open(ROOT/index[model["frames"][8]]["file"]) as im:
            piece=im.convert("RGBA");board.paste(piece,(x+38,68),piece)
    buf=BytesIO();board.save(buf,"PNG");write(out/"salamander-arcos-de-fogo.png",buf.getvalue())
    h=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Arcos de fogo de Salamander</title><style>body{font:17px/1.5 system-ui;background:#151b24;color:#eff3f7;max-width:980px;margin:auto;padding:2rem}a{color:#a2ddff}img{max-width:100%;height:auto;image-rendering:pixelated}.frames img{width:125px}figure{display:inline-block;margin:1rem 1rem 1rem 0}small{color:#ccd6df}</style><main><p><a href="assets-da-rom.html">Inventário</a></p><h1>Os arcos de fogo da terceira fase</h1><p>Seis emissores no chão e seis no teto usam duas sequências de 23 escritas em cada cartucho. O fogo atravessa a passagem e a última escrita repõe tiles da borda. Cada animação mostra as células que o efeito altera. A ROM pode adiar uma escrita enquanto a fila do PPU está ocupada.</p>']
    for cart,models in revs:
        h.append('<section><h2>'+escape(cart["name"])+'</h2>')
        for a,model,index in models:
            display=("Chão","Teto")[a["details"]["side"]];path=index[model["animation"]]["file"]
            h.append('<figure><a href="../'+path+'"><img src="../'+path+'" alt="Arco de fogo do '+display.lower()+'"></a><figcaption>'+display+' · <a href="../'+path+'">animação</a> · <a href="../'+a["file"]+'">pacotes e posições</a></figcaption></figure>')
        h.append('<details class="frames"><summary>Quadros individuais e gatilhos</summary>')
        for a,model,index in models:
            h.append('<h3>'+("Chão","Teto")[a["details"]["side"]]+'</h3><p>Página e gatilho em hexadecimal · '+', '.join(f'{x["order_index_at_trigger"]:02X}/{x["trigger"]:02X}' for x in model["placements"])+'</p>')
            for j,k in enumerate(model["frames"]):
                art=index[k];h.append('<a href="../'+art["file"]+'"><img loading="lazy" alt="Quadro '+str(j+1)+'" src="../'+art["file"]+'"></a>')
        h.append('</details></section>')
    write(out/"erupcoes-salamander.html","".join(h)+'<p><a href="verificacao-erupcoes.json">Verificação dos quadros contra os bytes da ROM</a></p></main></html>')
    print("Erupções de Salamander",dict(tot),flush=True)
if __name__=="__main__":run()

