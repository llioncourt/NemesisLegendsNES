"""Créditos rolantes e retratos condicionais do encerramento de Salamander Famicom."""
import sys
import numpy as np
from asset_rom import *
from common import corpus as inventario_regional
from asset_nes_classic import compose
from asset_nes_banked import unpack_ppu,u16
from graphics import palette_nes,tiles_nes

def run():
    row=next(r for r in inventario_regional() if r["platform"]=="NES" and r["game"]=="salamander" and r["region"]=="Japan")
    book=AssetBook(row,"retratos");start=row["prg_start"];raw=book.raw
    code=lambda a:16384+start+(a&16383)
    word=lambda a:u16(raw,code(a))
    parent=next(x for x in read(book.root/"index-encerramento.json")["assets"] if x["role"]=="scene.ending.background")
    pools=read(book.root/"index-bancos.json")["assets"]
    stage={x["details"]["record"]:x for x in pools if x["category"]=="metasprites" and x["details"]["stage"]==1}
    tiles=bytearray(8192)
    for stream in parent["source"]["chr"]:
        at=stream["file_offset"]
        chunks,n=unpack_ppu(raw,at,at+stream["length"])
        for d,data in chunks:
            if d<8192:
                data=data[:8192-d];tiles[d:d+len(data)]=data
    patterns=tiles_nes(bytes(tiles))
    master=palette_nes()
    table=word(0xbafd);ptr=word(table);pos=code(ptr)
    lines=[];last=-1;offset_y=0
    while raw[pos]!=255:
        addr=int.from_bytes(raw[pos:pos+2],"big")
        assert 0x2000<=addr<0x23c0
        pos+=2;begin=pos
        while raw[pos]<253:pos+=1
        flags=raw[pos];codes=list(raw[begin:pos]);pos+=1
        y,x=divmod(addr-0x2000,32)
        if y<last:offset_y+=30
        last=y;assert x+len(codes)<=32
        lines.append({"PPU":addr,"row_scroll":offset_y+y,"column":x,"file_offset":begin,"codes":codes,"end":flags})
    sheet=Image.new("L",(256,8*(max(l["row_scroll"] for l in lines)+1)))
    text=[]
    for ln in lines:
        line="".join(chr(64+t) if 1<=t<=26 else {0:" ",32:"."}[t] for t in ln["codes"])
        ln["text"]=line;text.append(line)
        for i,t in enumerate(ln["codes"]):
            mask=np.where(patterns[256+t],255,0).astype(np.uint8)
            sheet.paste(Image.fromarray(mask),((i+ln["column"])*8,ln["row_scroll"]*8))
    src={"file_offset":code(ptr),"length":pos+1-code(ptr),"pointer_file":code(table),"loader_cpu":0xbb5d,"end_scene":parent["id"]}
    book.add("cenas","creditos-rolagem","Créditos · faixa completa de letras",sheet,src,role="scene.credits",
             detail={"layers":"máscaras na ordem da rolagem e nas colunas nativas","visible_lines":sum(bool(t) for t in text)})
    book.add("textos","creditos-rolagem","Créditos · transcrição do cartucho","\n".join(text),src,role="text.credits")
    book.add("quadros","creditos-rolagem","Créditos · linhas, posições e glifos",lines,src,role="text.glyphs")
    pose_table=word(0xba92);palette_table=word(0xbab4);frame_table=word(0xbda0)
    for mode in range(4):
        # BA85 subtracts one from $3C. The high OAM slot is written first and
        # has priority. Its attribute goes to 1 at BB12 for the middle two endings.
        base=raw[code(pose_table)+2*mode];initial=raw[code(pose_table)+2*mode+1]
        paladdr=word(palette_table+2*mode);stream=word(frame_table+2*mode)
        pal=np.full(16,15,np.uint8)
        pal[np.arange(16)%4!=0]=np.frombuffer(raw[code(paladdr):code(paladdr)+12],np.uint8)
        frames=[];t=stream
        while True:
            loops,delay,expr=raw[code(t):code(t)+3];t+=3
            ticks=delay+(loops-1)*256
            frames.append({"face":expr,"native_count":[loops,delay],"duration_ticks":ticks,"record_file":code(t-3)})
            if loops==delay==255:break
            assert len(frames)<32
        assert initial==frames[0]["face"]
        images=[];uses=[]
        for j,f in enumerate(frames):
            front=stage[f["face"]];back=stage[base]
            parts=[tuple(p) for p in front["details"]["parts_y_tile_attr_x"]]
            if mode in (1,2):parts=[(y,tile,(attr&0xfc)|1,x) for y,tile,attr,x in parts]
            parts+=list(map(tuple,back["details"]["parts_y_tile_attr_x"]))
            left=min(p[3] for p in parts);top=min(p[0] for p in parts)
            pose=compose(parts,patterns,pal,master)
            img=Image.new("RGBA",(256,240))
            # NES OAM stores the Y immediately preceding the first displayed row.
            img.alpha_composite(pose,(0x40+left,0xb0+top+1))
            f["sprites"]=[front["id"],back["id"]];uses.extend(f["sprites"])
            images.append(img)
            origin={"selector_file":code(pose_table)+2*mode,"palette_pointer_file":code(palette_table+2*mode),"palette_file":code(paladdr),
                    "frames_table_file":code(frame_table+2*mode),"frame_file":f["record_file"],"chr_from":parent["id"],"object_records":f["sprites"]}
            book.add("cenas",f"retrato-{mode+1}-{j+1:02d}",f"Encerramento · retrato {mode+1} · postura {j+1}",img,origin,
                     role="scene.ending.portrait",detail={"selector_3c":mode+1,"body_pose":base,"eye_pose":f["face"],"ticks":f["duration_ticks"]})
        output=io.BytesIO()
        # The last pose holds until the credits end. Make it the final (held) APNG frame.
        durations=[round(f["duration_ticks"]*1000/60) for f in frames[:-1]]+[17]
        images[0].save(output,"PNG",save_all=True,append_images=images[1:],duration=durations,loop=1)
        book.add("animacoes",f"retrato-final-{mode+1}",f"Encerramento · retrato {mode+1} animado",output.getvalue(),
                 {"frames_table_file":code(frame_table+2*mode),"frames":frames,"chr_from":parent["id"]},extension="png",role="scene.ending.animation",
                 detail={"last_frame":"permanece visível ao fim da animação","selector_3c":mode+1})
    book.finish()
if __name__=="__main__":run()

