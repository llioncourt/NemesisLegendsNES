"""Mosaicos de percurso ligados aos scrolls da ROM e às nametables capturadas."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import io
import struct
import numpy as np
from PIL import Image
from common import *
from graphics import nes_nt,palette_nes
from routes import colors
from msx import write_grid

HDR=struct.Struct("<IBBBHI")
def record(r,slot,limit):
    rid=r["id"];b=base(r);d=b/"Validation"/rid/f"continuous-{slot:02d}";d.mkdir(parents=True,exist_ok=True)
    guard=0x4f8 if r["game"]=="gradius2" else (0x74 if r["region"]=="Japan" else 0x84)
    value=1 if r["game"]=="gradius2" else 90
    selectors=[0x50,0x63] if r["game"]=="gradius2" else [0x30]
    lua=ROOT/"tools/stream.lua";sig=sha(lua.read_bytes()+f"{r['sha256']} {guard} {selectors} {limit} {slot}".encode())
    marker=d/"capture.json"
    if not (marker.exists() and read(marker)["signature"]==sig):
        prep=f"local OUT=[[{d.as_posix()}]]\nlocal LIMIT={limit}\nlocal GUARD={guard}\nlocal GUARDVAL={value}\nlocal SELECTORS={{"+",".join(map(str,selectors))+f"}}\nlocal SLOT={slot}\n"
        write(d/"session.lua",prep+lua.read_text(encoding="utf8"))
        env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet"))
        launch([ROOT/"vendor/mesen/Mesen.exe","--testRunner","--enableStdout","--doNotSaveSettings","--timeout=290",d/"session.lua",ROOT/r["rom"]],env=env,timeout=315,log=ROOT/"logs"/(rid+"-"+d.name+".log"))
        assert int((d/"frames.txt").read_text())==limit
        dump(marker,{"signature":sig,"rom_id":rid,"frames":limit,"stage":slot,"selector_ram":selectors,"guard_ram":guard,"emulator":"Mesen 2.1.1","wire_format":"<IBBBHI frame scrollX scrollY slot BGpattern screenshotLength; RAM[2048] PPU[16384] OAM[256] screenshot PNG","camera_format":"<IBBBB frame scrollX scrollY slot ppu2005writesCount then write values","reference_jp":"https://wikiwiki.jp/nnnes1/%E6%B2%99%E7%BE%85%E6%9B%BC%E8%9B%87" if r["region"]=="Japan" and r["game"]=="salamander" else None})
    return d

def views(d):
    with (d/"video.wire").open("rb") as f:
        while True:
            pos=f.tell();h=f.read(HDR.size)
            if not h:return
            frm,sx,sy,slot,bank,n=HDR.unpack(h);ram=f.read(2048);ppu=f.read(16384);oam=f.read(256);png=f.read(n)
            assert len(png)==n
            if n:yield pos,frm,sx,sy,slot,bank,ram,ppu,png

def camera(d):
    raw=(d/"camera.bin").read_bytes();pos=0;wx=wy=0;last=None;out={}
    while pos<len(raw):
        f,sx,sy,slot,n=struct.unpack_from("<IBBBB",raw,pos);pos+=8
        writes=list(raw[pos:pos+n]);pos+=n
        if last and last[2]==slot:
            dx=(sx-last[0]+128)%256-128;dy=(sy-last[1]+120)%240-120
            # Um salto amplo entre quadros é reposicionamento da câmera ou menu.
            if abs(dx)<=16:wx+=dx
            if abs(dy)<=16:wy+=dy
        if f%64==0:out[f]=(wx,wy,writes)
        last=(sx,sy,slot)
    return out

def mapped(ppu,bank,sx,sy,writes,screen,master):
    # Testa pares de scroll efetivamente escritos e a cópia em RAM, as quatro
    # nametables e ambos os bancos usados por splits. Valida cores fora do fundo.
    pts=np.mgrid[40:186:8,16:242:7];ys,xs=pts[0],pts[1];target=colors(screen)[ys,xs]
    unique,counts=np.unique(target,return_counts=True);top=unique[np.argmax(counts)];fg=target!=top
    if len(unique)<3 or fg.sum()<18:return None
    local={(sx,sy)}|{(writes[i],writes[i+1]) for i in range(0,len(writes)-1,2)}
    best=None
    for pat in (bank,bank^4096):
        nts=[nes_nt(ppu,{"ppu.control.backgroundPatternAddr":pat},master,i) for i in range(4)]
        full=np.vstack((np.hstack(nts[:2]),np.hstack(nts[2:])));packed=colors(full)
        for ax,ay in sorted(local):
            for nt in range(4):
                xx=ax+256*(nt%2);yy=(ay%240)+240*(nt//2)
                eq=packed[(ys+yy)%480,(xs+xx)%512]==target;a=float(eq.mean());b=float(eq[fg].mean());score=a*.35+b*.65
                if best is None or score>best[0]:best=(score,a,b,xx,yy,pat,full)
    score,a,b,x,y,pat,full=best
    if a<.77 or b<.68:return None
    return {"agreement":round(a,4),"foreground_agreement":round(b,4),"x_mod":x,"y_mod":y,"pattern_bank":pat},full[(np.arange(240)+y)[:,None]%480,(np.arange(256)+x)[None,:]%512]

def render(r,slot,d):
    b=base(r);rid=r["id"];out=b/"Stages/Maps"/rid/f"observed-{slot:02d}";out.mkdir(parents=True,exist_ok=True)
    cam=camera(d);master=palette_nes();records=[];samples=[]
    axis="Y" if r["game"]=="salamander" and slot%2 else "X"
    # Unidades do índice referem-se ao scroll original. Colisões ou cobertura
    # fora da câmera não são inferidas deste mosaico.
    for pos,frame,sx,sy,current,bank,ram,ppu,png in views(d):
        if frame<576:continue
        if current!=slot:
            if len(records)>8:break
            continue
        wx,wy,writes=cam[frame];along=wx if axis=="X" else wy
        if not records:origin=along
        travelled=along-origin
        # Guarde cada nova faixa percorrida. Registre quadros parados no índice.
        info={"frame":frame,"wire_offset":pos,"x_world_from_camera":wx,"y_world_from_camera":wy,"along_from_first_sample":travelled,"scroll_xy":[sx,sy],"stage_in_ram":current}
        records.append(info)
        if samples and abs(travelled-samples[-1][0])<24:continue
        if abs(travelled)>20000:break
        screen=np.asarray(Image.open(io.BytesIO(png)).convert("RGB"))
        rec=mapped(ppu,bank,sx,sy,writes,screen,master)
        if rec:info["verified_background"]=rec[0]
        samples.append((travelled,screen[32:208,:,:].copy(),rec[1][32:208,:,:].copy() if rec else None))
    if not samples:raise ValueError(rid+" sem amostras")
    lo=min(v[0] for v in samples);hi=max(v[0] for v in samples);w=hi-lo+256 if axis=="X" else 256;h=176 if axis=="X" else hi-lo+176
    actual=Image.new("RGB",(w,h),(32,32,32));verified=Image.new("RGBA",(w,h));coverage=np.zeros(w if axis=="X" else h,bool)
    for pos,screen,recon in samples:
        off=pos-lo;x,y=(off,0) if axis=="X" else (0,off)
        actual.paste(Image.fromarray(screen),(x,y))
        if recon is not None:
            verified.paste(Image.fromarray(recon).convert("RGBA"),(x,y))
            coverage[off:off+(256 if axis=="X" else 176)]=True
    actual.save(out/"gameplay.png");verified.save(out/"nametables.png")
    write_grid(out/"camera.json.gz",records)
    desc={"id":rid+f":continuous:{slot}","rom_id":rid,"slot_base_zero":slot,"axis":axis,"capture":rel(d/"capture.json"),"source":rel(d/"video.wire"),"machine_data":rel(out/"camera.json.gz"),"gameplay":rel(out/"gameplay.png"),"reconstructed":rel(out/"nametables.png"),"span_pixels":hi-lo,"dimensions":[w,h],"observed_frames":len(records),"selected_frames":len(samples),"verified_frames":sum(q[2] is not None for q in samples),"longitudinal_pixels_verified":int(coverage.sum()),"longitudinal_pixels_total":len(coverage),"remaining":"Até o horizonte de execução ou a próxima mudança do índice. Áreas transparentes carecem de confirmação. Posição do scroll a partir de FD/FC. HUD recortado a y=32..207, objetos aparecem apenas na vista da partida."}
    dump(out/"index.json",desc);print(rid,slot,hi-lo,desc["verified_frames"],flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);p.add_argument("--frames",type=int,default=17600);p.add_argument("--select",default="");p.add_argument("--slot",type=int);a=p.parse_args()
    tasks=[(r,i) for r in corpus() if r["platform"]=="NES" and r["game"]!="gradius" and a.select in r["id"] for i in range(7 if r["game"]=="gradius2" else 6) if a.slot is None or a.slot==i]
    def one(x):
        r,i=x;d=record(r,i,a.frames);render(r,i,d)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(one,tasks))
if __name__=="__main__":main()
