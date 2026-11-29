"""Letreiros por volta e animação da entidade final de Gradius, incluindo ArchiMENdes Hen."""
import io
import re
import numpy as np
from asset_rom import *
from classic_screens import ALPHA
from graphics import tiles_nes

def run(r):
    b=AssetBook(r,"final");start=r["prg_start"];p=b.raw[start:start+r["prg_size"]]
    word=lambda i:int.from_bytes(p[i:i+2],"little")-0x8000
    idx=read(b.root/"index-cnrom.json")["assets"]
    stage=next(a for a in idx if a["category"]=="cenarios" and a["group"]=="7")["source"]
    bank=stage["chr_bank"];basechr=stage["chr_file"];tiles=tiles_nes(b.raw[basechr:basechr+8192])
    bran="ArchiMENdes" in r["name"]
    m=re.search(rb"\xaa\xbd(..)\x85\x98\xbd..\x85\x99\xa0\x00\xa5\x4f",p,re.S);assert m
    tab=int.from_bytes(m[1],"little")-32768
    n=4 if bran else p[m.start()-2]+1
    assert n in (4,7)
    by={}
    for j in range(n):by.setdefault(word(tab+2*j),[]).append(j)
    pieces=[]
    letters=dict(ALPHA);letters.update({0x1d:"W",0x1e:"'",0x1f:"X",0xbe:"Z",0xbf:"!",0x39:"!"})
    for pos,nums in by.items():
        dst=int.from_bytes(p[pos:pos+2],"big");i=pos+2;ids=[]
        while p[i] not in (254,255):ids.append(p[i]);i+=1
        text="".join(letters.get(c,"⟦%02X⟧"%c) for c in ids)
        src={"pointers_file":[start+tab+2*j for j in nums],"file_offset":start+pos,"length":i-pos+1,"CHR_tiles":[basechr+16*c for c in ids],
             "PPU_address":dst,"indices":ids,"terminator":p[i],"selector":"passo dentro da mensagem" if bran else "volta"}
        key=f"final-{nums[0]:02d}";line=Image.fromarray((tiles[np.array(ids)].transpose(1,0,2).reshape(8,-1)*85).astype(np.uint8))
        b.add("textos",key,text,text,src,role="text.ending",group=key)
        b.add("legendas",key,"Encerramento · "+text,line,src,role="text.glyphs",group=key,
              detail={"style":"intensidades dos dois planos de cada glifo","position":[(dst%32)*8,((dst&1023)//32)*8]})
        pieces.append((key,line,dst,src))
    # Uma frase de cada vez no Japão; na edição promocional o contador percorre quatro linhas sucessivas.
    for group in ([pieces] if bran else [[piece] for piece in pieces]):
        dests=[p0[2] for p0 in group]
        x=min(dst%32 for dst in dests);y=min((dst&1023)//32 for dst in dests)
        width=max((dst%32-x)*8+im.width for _,im,dst,src in group);height=max(((dst&1023)//32-y)*8+8 for dst in dests)
        canvas=Image.new("L",(width,height));seq=[]
        for key,im,dst,src in group:
            for j in range(im.width//8):
                canvas.paste(im.crop((j*8,0,(j+1)*8,8)),((dst%32-x+j)*8,(((dst&1023)//32)-y)*8))
                seq.append(canvas.copy())
        buff=io.BytesIO()
        freq=50 if r["region"]=="Europe" else 60
        seq[0].save(buff,"PNG",save_all=True,append_images=seq[1:],duration=round(9*1000/freq),loop=1)
        b.add("animacoes",group[0][0]+"-letreiro","Encerramento · escrita progressiva",buff.getvalue(),
              {"text_records":[t[3] for t in group],"origin_pixels":[x*8,y*8]},extension="png",role="scene.ending.text",
              detail={"timing":"intervalo entre letras; cada linha é preservada no seu endereço","mask":"dois planos CHR em monocromia"})
    poses={a["details"]["record"]:a for a in idx if "record" in a.get("details",{}) and bank in a["details"]["banks"]}
    route=p.index(bytes.fromhex("ad75040aa8b9"));offset=word(route+6);q=offset
    base_pose=p[p.index(bytes.fromhex("290f1869"),route)+4]
    coords=[];x=y=0;images=[]
    while p[q]!=255:
        dx,v=p[q:q+2];q+=2
        x+=signed(dx);y-=v>>4;number=base_pose+(v&15);record=poses[number]
        parts=record["details"]["parts_y_tile_attr_x"]
        l=x+min(s[3] for s in parts);t=y+min(s[0] for s in parts)
        im=Image.open(ROOT/record["file"]).convert("RGBA");images.append((l,t,im))
        coords.append({"delta":[signed(dx),-(v>>4)],"position":[x,y],"pose_id":record["id"]})
    x0=min(l for l,t,im in images);y0=min(t for l,t,im in images)
    w=max(l+im.width for l,t,im in images)-x0;h=max(t+im.height for l,t,im in images)-y0
    frames=[]
    for l,t,im in images:
        frame=Image.new("RGBA",(w,h));frame.paste(im,(l-x0,t-y0));frames.append(frame)
    buff=io.BytesIO();frames[0].save(buff,"PNG",save_all=True,append_images=frames[1:],duration=round(6000/freq),loop=1,disposal=0,blend=0)
    src={"file_offset":start+offset,"length":q-offset+1,"pointer_operand":start+route+6,"chr_bank":bank,"frames":coords}
    b.add("chefes","cerebro-final","Cérebro final · movimento e troca de postura",buff.getvalue(),src,extension="png",role="boss.animation",
          detail={"frame_ticks":6,"relative_origin":[x0,y0],"frames":len(coords)})
    b.finish()

if __name__=="__main__":
    import sys
    for r in corpus():
        if len(sys.argv)>1 and sys.argv[1] not in r["id"]:continue
        if r["platform"]=="NES" and r["game"]=="gradius":run(r)
