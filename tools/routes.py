"""Vistas reais de cada cenário e confronto independente de terreno estático com a PPU."""
import gzip
from collections import Counter
import numpy as np
from PIL import Image,ImageDraw
from common import *
from graphics import nes_nt,palette_nes,read_state
from concurrent.futures import ThreadPoolExecutor
import argparse

def colors(a):
    a=a.astype(np.uint32)
    return (a[:,:,0]<<16)|(a[:,:,1]<<8)|a[:,:,2]

def find_view(ring,screen):
    # As mesmas cores podem ocorrer em vários índices. Compare a saída RGB do emulador.
    bg=colors(ring)
    sg=colors(screen)
    h,w=bg.shape
    region=sg[32:197:2,12:246:2]
    counts=Counter(region.ravel().tolist())
    if len(counts)<3:return None
    common=counts.most_common(1)[0][0]
    trials=Counter()
    for y in (47,75,107,139,163,189):
        xs=np.where((sg[y,16:226]!=common)&(sg[y,16:226]!=sg[y,17:227]))[0]+16
        if len(xs)<2:continue
        x=int(xs[len(xs)//2])
        yy,xx=np.where(bg==sg[y,x])
        for dx,dy in ((1,0),(2,0),(4,0),(8,0),(0,1),(0,3),(7,3),(17,6),(-13,6),(15,-8)):
            ok=bg[(yy+dy)%h,(xx+dx)%w]==sg[y+dy,x+dx];yy=yy[ok];xx=xx[ok]
            if not len(yy):break
        if 0<len(yy)<=32:
            for a,b in zip(yy,xx):trials[(int(a-y)%h,int(b-x)%w)]+=1
    if not trials:return None
    ys,xs=np.mgrid[36:196:3,12:246:3]
    target=sg[ys,xs];fg=target!=common
    if fg.sum()<36:return None
    best=None
    for (dy,dx),votes in trials.most_common(45):
        match=bg[(ys+dy)%h,(xs+dx)%w]==target
        a=float(match.mean());b=float(match[fg].mean());score=.45*a+.55*b
        key=(score,votes,-dy,-dx)
        if best is None or key>best[0]:best=(key,dx,dy,a,b)
    _,x,y,a,b=best
    return {"x_mod_512":x,"y_mod_480":y,"sample_rgb_agreement":round(a,5),"non_dominant_agreement":round(b,5),"foreground_samples":int(fg.sum()),"accepted":a>=.78 and b>=.66}

def geometry_check(matrix,raw):
    # Alinhe sequências longas e variadas de índices. Zero/um único tile não constituem prova.
    voted=Counter()
    for nt in range(2):
        p=0x2000+nt*1024
        grid=np.frombuffer(raw[p:p+960],np.uint8).reshape(30,32)
        for y,line in enumerate(grid):
            for x in (0,8,16):
                key=line[x:x+16].tobytes()
                if len(set(key))<5:continue
                for wy,world in enumerate(matrix):
                    ix=world.find(key)
                    if ix<0 or world.find(key,ix+1)>=0:continue
                    voted[(nt,ix-x,wy-y)]+=1
    if not voted:return None
    (nt,ox,oy),n=voted.most_common(1)[0]
    if n<2:return None
    hits,seen=0,0
    for y in range(30):
        if not 0<=y+oy<len(matrix):continue
        start=max(0,-ox);end=min(32,len(matrix[y+oy])-ox)
        if end<=start:continue
        a=raw[0x2000+1024*nt+32*y+start:0x2000+1024*nt+32*y+end]
        b=matrix[y+oy][ox+start:ox+end]
        seen+=len(a);hits+=sum(i==j for i,j in zip(a,b))
    return {"nametable":nt,"world_tile_x":ox,"world_tile_y":oy,"unique_varied_16tile_anchors":n,"agreeing_cells":hits,"tested_cells":seen}

def observe(job):
    r,run=job;b=base(r);rid=r["id"];slot=int(run.name.split("-")[1])
    out=b/"Stages/Events"/rid/run.name
    out.mkdir(parents=True,exist_ok=True)
    master=palette_nes();matrix=None
    path=b/"Stages/Maps"/rid/f"stage-{slot+1:02d}.json.gz"
    if r["game"]=="gradius" and path.exists():
        matrix=[bytes(x) for x in json.loads(gzip.decompress(path.read_bytes()))["tiles"]]
    rows=[];thumbs=[]
    for p in sorted(run.glob("*.ppu")):
        frame=int(p.stem[1:])
        if frame<600 or frame%360:continue
        raw=p.read_bytes();st=read_state(p.with_suffix(".state"))
        bg=[nes_nt(raw,st,master,i) for i in range(4)]
        ring=np.vstack([np.hstack(bg[:2]),np.hstack(bg[2:])])
        screen=np.asarray(Image.open(p.with_suffix(".png")).convert("RGB"))
        view=find_view(ring,screen)
        ram=p.with_suffix(".ram").read_bytes()
        entry={"frame":frame,"ppu":rel(p),"screen":rel(p.with_suffix(".png")),"view":view}
        if matrix is not None:entry["ROM_grid_alignment"]=geometry_check(matrix,raw)
        if r["game"]=="gradius":entry["stage_runtime_byte"]=ram[0x19]
        if r["game"]=="gradius2":entry["stage_runtime_bytes"]=[ram[0x50],ram[0x63]]
        if r["game"]=="salamander":entry["sample_RAM_30_40_70"]=list(ram[i] for i in (0x30,0x40,0x70))
        if view and view["accepted"]:
            x,y=view["x_mod_512"],view["y_mod_480"]
            image=Image.fromarray(ring[(np.arange(240)+y)[:,None]%480,(np.arange(256)+x)[None,:]%512])
            q=out/(p.stem+"-background.png");image.save(q);entry["background"]=rel(q)
        else:image=Image.fromarray(screen)
        if len(rows)%3==0:
            im=image.resize((128,120),Image.Resampling.NEAREST);thumbs.append((frame,im))
        rows.append(entry)
    sheet=Image.new("RGB",(128*len(thumbs),140),(23,27,35));draw=ImageDraw.Draw(sheet)
    for i,(frame,im) in enumerate(thumbs):
        sheet.paste(im,(i*128,0));draw.text((4+i*128,123),"f "+str(frame),fill="white")
    sheet.save(out/"sequence.png")
    proven=[x["ROM_grid_alignment"] for x in rows if x.get("ROM_grid_alignment")]
    limited=r["game"]=="salamander" and r["region"]=="Japan"
    dump(out/"route.json",{"id":rid+":scenario:"+run.name,"rom_id":rid,"requested_index":slot,"stage_identity":"controle de RAM sem validação regional" if limited else "índice de cenário, consultar a RAM amostrada","scope":"amostras temporais, sem interpolação. Coordenadas da PPU são modulares e não são coordenadas de mundo.","sequence":rel(out/"sequence.png"),"observations":rows,"aligned_static_observations":len(proven),"aligned_video_observations":sum(1 for q in rows if q["view"] and q["view"]["accepted"])})
    return rid,slot,len(proven)
def main():
    pa=argparse.ArgumentParser();pa.add_argument("--jobs",type=int,default=4);n=pa.parse_args().jobs
    tasks=[(r,p) for r in corpus() if r["platform"]=="NES" for p in sorted((base(r)/"Validation"/r["id"]).glob("stage-*")) if (p/"complete.json").exists()]
    with ThreadPoolExecutor(max_workers=n) as pool:
        for result in pool.map(observe,tasks):print(*result,flush=True)
if __name__=="__main__":main()
