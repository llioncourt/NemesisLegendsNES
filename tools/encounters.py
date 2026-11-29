"""Composição das duas primeiras arenas de Salamander no NES com testemunhos de PPU e OAM."""
import io
import struct
from collections import defaultdict
from PIL import Image,ImageFilter
import numpy as np
from common import ROOT,base,corpus,dump,read,rel,sha,write
from graphics import tiles_nes,palette_nes
from stream import HDR
from msx import write_grid

def frames(path):
    with path.open("rb") as stream:
        while True:
            ptr=stream.tell();h=stream.read(HDR.size)
            if not h:return
            f,sx,sy,stage,bank,n=HDR.unpack(h);ram=stream.read(2048);ppu=stream.read(16384);oam=stream.read(256);png=stream.read(n)
            assert len(png)==n
            yield ptr,f,stage,bank,ram,ppu,oam,png

def surrounding_object(rgb):
    bg=rgb[12:205,57:252]
    # Expande quatro pixels em volta da tinta para incluir os segmentos dos tentáculos.
    nonblack=np.max(bg,axis=2)>55
    binary=np.asarray(Image.fromarray(nonblack.astype(np.uint8)*255).filter(ImageFilter.MaxFilter(9))).copy()
    best=None
    for y,x in np.argwhere(binary):
        if not binary[y,x]:continue
        work=[(int(y),int(x))];binary[y,x]=0;n=0;sx=mx=int(x);sy=my=int(y)
        while work:
            yy,xx=work.pop();n+=1;sx=min(sx,xx);mx=max(mx,xx);sy=min(sy,yy);my=max(my,yy)
            for v,u in ((yy-1,xx),(yy+1,xx),(yy,xx-1),(yy,xx+1)):
                if 0<=v<len(binary) and 0<=u<binary.shape[1] and binary[v,u]:
                    binary[v,u]=0;work.append((v,u))
        b=(n,sx+57,sy+12,mx+58,my+13)
        if best is None or b[0]>best[0]:best=b
    return best[1:] if best and best[0]>300 else None

def prove(rgb,bank,ram,ppu,oam,rect):
    master=palette_nes();pattern=tiles_nes(ppu[:8192])
    palettes=np.frombuffer(ppu[0x3f00:0x3f20],np.uint8).reshape(8,4).copy()&63;palettes[:,0]=palettes[0,0]
    # Cada cor RGB nominal é atribuída ao primeiro índice equivalente da paleta do emulador.
    recode={tuple(v):i for i,v in reversed(list(enumerate(master)))}
    pp=np.array([[recode[tuple(master[k])] for k in row] for row in palettes],np.uint8)
    colors,inverse=np.unique(rgb.reshape(-1,3),axis=0,return_inverse=True)
    screen=np.array([recode.get(tuple(k),255) for k in colors],np.uint8)[inverse].reshape(240,256)
    bg=defaultdict(list)
    for t in range(bank//16,bank//16+256):
        for p in range(4):
            tiles=pp[p][pattern[t]];key=tiles.tobytes()
            if len(set(key))>=2:bg[key].append((t,p))
    l,top,r,bottom=rect;alpha=np.zeros((240,256),np.uint8);proven=[];sprites=[];phase=None
    for dy in range(8):
        for dx in range(8):
            n=0
            for y in range(top+(dy-top)%8,bottom-7,16):
                for x in range(l+(dx-l)%8,r-7,16):
                    if screen[y:y+8,x:x+8].tobytes() in bg:n+=1
            if phase is None or n>phase[0]:phase=(n,dx,dy)
    n,dx,dy=phase
    if n:
        for y in range(top+(dy-top)%8,bottom-7,8):
            for x in range(l+(dx-l)%8,r-7,8):
                k=screen[y:y+8,x:x+8].tobytes()
                if k in bg:
                    alpha[y:y+8,x:x+8]=255;proven.append([x,y,bg[k]])
    tall=bool(ram[255]&32);height=16 if tall else 8
    for i in range(64):
        y,t,attr,x=oam[i*4:i*4+4];y=(y+1)&255
        if x<l or y<top or x+8>r or y+height>bottom:continue
        idx=(t&1)*256+(t&254) if tall else ((ram[255]>>3)&1)*256+t
        tile=np.vstack((pattern[idx],pattern[idx+1])) if tall else pattern[idx]
        if attr&64:tile=tile[:,::-1]
        if attr&128:tile=tile[::-1,:]
        mask=tile!=0
        if mask.sum()<3:continue
        img=pp[4+(attr&3)][tile];actual=screen[y:y+height,x:x+8]
        if np.array_equal(img[mask],actual[mask]):
            alpha[y:y+height,x:x+8][mask]=255;sprites.append([i,x,y,idx,attr,height,int(mask.sum())])
    return proven,sprites,alpha

def extract(r,slot):
    rid=r["id"];b=base(r);p=read(b/"Stages/Events"/rid/f"progression-{slot+1:02d}.json")
    stop=p["progression"]["thresholds"][-1]["page"]+1;reg=0x4b if r["region"]=="Japan" else 0x4a
    wire=b/"Validation"/rid/f"continuous-{slot:02d}"/"video.wire";chosen=[]
    for row in frames(wire):
        if row[2]==slot and row[4][reg]==stop and row[1]>8000:chosen.append(row)
    if len(chosen)<2:
        area=b/"Validation"/rid/f"battle-{slot+1:02d}"
        assert (area/"battle.json").is_file()
        wire=area/"late.wire"
        chosen=[row for row in frames(wire) if row[2]==slot and row[4][reg]==stop and row[1]>8000]
    assert len(chosen)>=2,(r["id"],slot,stop)
    target=b/"Entities/Bosses"/rid/f"arena-{slot+1:02d}";target.mkdir(parents=True,exist_ok=True)
    values=[];masks=[];clips=[];unresolved=[]
    for i in np.unique(np.linspace(1,len(chosen)-1,min(10,len(chosen)-1)).astype(int)):
        pos,f,_,bank,ram,ppu,oam,png=chosen[i]
        rgb=np.asarray(Image.open(io.BytesIO(png)).convert("RGB"));box=surrounding_object(rgb)
        if box is None:
            unresolved.append(f);continue
        tiles,sprites,alpha=prove(rgb,bank,ram,ppu,oam,box)
        frame=target/f"f{f:05d}.png";Image.fromarray(rgb).crop(box).save(frame)
        mf=target/f"f{f:05d}-prova.png";im=Image.fromarray(rgb).convert("RGBA");im.putalpha(Image.fromarray(alpha));im.crop(box).save(mf)
        clips.append(Image.fromarray(rgb).crop((0,12,256,205)))
        values.append({"frame":f,"wire_offset":pos,"box":list(map(int,box)),"crop":rel(frame),"proof_mask":rel(mf),"background_blocks":len(tiles),"oam_parts":len(sprites),
                       "pixels_proven":int(np.count_nonzero(alpha)),"screen_sha256":sha(png)})
        masks.append({"frame":f,"background":[[a,b,k] for a,b,k in tiles],"fully_visible_oam_parts":sprites,"palette":list(ppu[0x3f00:0x3f20]),"pattern_addr":bank})
    assert len(values)>=2,(rid,slot,unresolved)
    best=max(values,key=lambda x:(x["pixels_proven"],x["frame"]));assert best["pixels_proven"]>150
    gif=target/"poses.gif";clips[0].save(gif,save_all=True,append_images=clips[1:],duration=250,loop=0,disposal=2,optimize=False)
    image_data=target/"pixel-proof.json.gz";write_grid(image_data,masks)
    groups=[{"id":e["id"],"page":e["page"],"subpixel":e["pixel"]} for e in p["progression"]["thresholds"][-2:]]
    return {"id":f"{rid}:boss:arena-{slot+1:02d}","rom_id":rid,"stage":slot+1,"name":("Chefe cerebral com tentáculos segmentados" if slot==0 else "Núcleo mecânico com braços articulados"),
            "image":best["crop"],"image_scope":"recorte do encontro no cartucho, por componente de pixels; efeitos sobrepostos podem permanecer",
            "animation":rel(gif),"animation_scope":"poses amostradas, duração de apresentação de 250 ms","source":rel(wire),"progression":groups,
            "ppu_oam_proof":rel(image_data),"observations":values,"sampled_frames_without_visual_component":unresolved,"room_page":stop}

def main():
    for r in corpus():
        if r["platform"]=="NES" and r["game"]=="salamander":
            records=[extract(r,i) for i in (0,1)];dump(base(r)/"Entities/Bosses"/r["id"]/"bosses.json",records)
            print(r["id"],[max(q["pixels_proven"] for q in record["observations"]) for record in records],flush=True)
if __name__=="__main__":main()
