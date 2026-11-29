"""Reconstrução dos tentáculos no plano de caracteres da sexta fase do primeiro Gradius."""
import struct
from collections import Counter
import numpy as np
from PIL import Image,ImageDraw
from common import ROOT,base,dump,rel
from classic_world import cartridge,blocks
from graphics import msx_nt
from msx import write_grid

def main():
    r=cartridge();rid=r["id"];folder=base(r)/"Entities/Enemies"/rid/"tentaculos";folder.mkdir(exist_ok=True,parents=True)
    d=base(r)/"Validation"/rid/"classic-06-guard";timeline=[];poses=[]
    for i,row in enumerate(blocks(d/"windows.bin",776)):
        f,scroll,nt=struct.unpack_from("<IHH",row)
        if not 3680<=f<=7008:continue
        names=np.frombuffer(row[8:],dtype=np.uint8).reshape(24,32)
        y,x=np.where((names[:20]>=0x43)&(names[:20]<=0xb2))
        if len(x)<4:continue
        timeline.append([f,scroll,nt,i*776,[[int(a),int(b),int(names[b,a])] for a,b in zip(x,y)]])
    board=Image.new("RGB",(768,434),(13,19,29));draw=ImageDraw.Draw(board);cursor=0
    for f in (3680,4208,4736,5280,5808,7008):
        row=next(s for s in timeline if s[0]==f);tag=f"{f:05d}";p=d/(tag+".vram");v=p.read_bytes()
        g=p.with_suffix(".vdp");regs=g.read_bytes();nt=(regs[2]&15)*1024;assert nt==row[2]
        back=msx_nt(v,regs);mask=np.zeros((192,256),bool)
        for x,y,t in row[4]:
            assert v[nt+32*y+x]==t
            mask[8*y:8*y+8,8*x:8*x+8]=True
        mask&=(back!=0).any(axis=2);out=np.dstack((back,mask.astype(np.uint8)*255));out[~mask]=0
        pic=Image.fromarray(out);image=folder/f"quadro-{tag}.png";pic.save(image)
        x=(cursor%3)*256;y=(cursor//3)*217;board.paste(pic,(x,y),pic);draw.text((x+5,y+194),f"Quadro {f}",fill=(222,228,236));cursor+=1
        poses.append({"frame":f,"VRAM":rel(p),"regs":rel(g),"name_table":nt,"screen_cells":len(row[4]),"colored_pixels":int(mask.sum()),"image":rel(image)})
    overview=folder/'movimento.png';board.save(overview);data=folder/'caracteres.json.gz'
    write_grid(data,{"fields":["frame","scroll","name_table","windows_bin_offset","cells_x_y_tile"],"source":rel(d/"windows.bin"),"timeline":timeline})
    record={"id":rid+":entity:tentaculos","rom_id":rid,"name":"Tentáculos articulados da fase 6","source":rel(d/"windows.bin"),"image":rel(overview),"data":rel(data),"poses":poses,
            "stage":6,"color_data":"VDP SCREEN 2. Cada pose conserva os glifos na tabela de nomes e lê linhas e cores no banco do terço vertical correspondente.",
            "interval":[3680,7008],"scope":"Apêndices de segmentos azulados, segmentos avermelhados e núcleos contíguos em campo estelar. O recorte usa os caracteres 43–B2 no campo de jogo e exclui HUD e sprites da nave."}
    dump(folder/'entidade.json',[record])
    print(len(timeline),len(poses),sum(q["colored_pixels"] for q in poses))
if __name__=="__main__":main()
