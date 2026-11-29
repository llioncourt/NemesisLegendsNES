"""Isola o corpo cerebral e os segmentos da segunda arena nas execuções com e sem o último registro."""
from collections import Counter,defaultdict
import io
import struct
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from common import ROOT,base,corpus,dump,read,rel,sha
from encounters import frames
from graphics import tiles_nes,palette_nes

def body(im,stage):
    rgb=np.asarray(im,dtype=int)[:205]
    red,green,blue=rgb.transpose(2,0,1)
    ink=(red>100)&(red>green+37)&(red*10>blue*7) if stage==1 else (red>100)&(green>75)&(blue>55)&(abs(red-green)<90)
    a=np.asarray(Image.fromarray(ink.astype(np.uint8)*255).filter(ImageFilter.MaxFilter(5))).copy()
    result=[]
    for sy,sx in np.argwhere(a):
        if not a[sy,sx]:continue
        stack=[(int(sy),int(sx))];a[sy,sx]=0;b=t=int(sy);l=r=int(sx);n=0
        while stack:
            y,x=stack.pop();b=max(b,y);t=min(t,y);l=min(l,x);r=max(r,x);n+=int(ink[y,x])
            for yy,xx in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)):
                if 0<=yy<205 and 0<=xx<256 and a[yy,xx]:a[yy,xx]=0;stack.append((yy,xx))
        if 36<=r-l<130 and 15<=b-t<95 and l>12 and r<255 and t>0 and b<204 and n>=120:
            result.append((n,[l,t,r+1,b+1]))
    return max(result,default=(0,None))

def matching_sprite_pieces(frame,im,templates):
    ppu,oam=frame[5],frame[6];patterns=tiles_nes(ppu[:8192]);palette=palette_nes();rgb=np.asarray(im)
    result=[]
    for k,(y,idx,f,x) in enumerate(struct.iter_unpack("BBBB",oam)):
        y+=1
        if (idx,f&3) not in templates or y+16>205 or x+8>256:continue
        for h,start in ((16,256*(idx&1)+(idx&254)),(8,idx),(8,256+idx)):
            t=np.vstack(patterns[start:start+h//8]);t=t[::-1] if f&128 else t;t=t[:,::-1] if f&64 else t
            mask=t!=0;n=int(mask.sum())
            if n<3:continue
            address=0x3f10+4*(f&3)
            colors=palette[np.frombuffer(ppu[address:address+4],np.uint8)&63]
            if np.array_equal(colors[t][mask],rgb[y:y+h,x:x+8][mask]):
                result.append(dict(slot=k,x=x,y=y,tile=idx,height=h,opaque_pixels=n,pattern_offset=start*16));break
    return result

def run(r,s,msx):
    b=base(r);d=b/"Validation"/r["id"]/f"arena-wave-{s:02}";study=read(d/"effect.json")
    shots={k:list(frames(ROOT/study[k])) for k in ("control","blocked")};begin=shots["control"][0][1]
    sheet=Image.new("RGB",(4*256,2*216),(18,25,32));draw=ImageDraw.Draw(sheet)
    seq=[]
    for track,records in shots.items():
        off=0 if track=="control" else 1
        for frm in records:
            tick=frm[1]-begin
            if tick not in (0,128,512,1024,1536,2048,2304):continue
            im=Image.open(io.BytesIO(frm[7])).convert("RGB");n,box=body(im,s)
            arms=matching_sprite_pieces(frm,im,{(0x65,2)}) if s==2 else []
            seq.append({"tick":tick,"frame":frm[1],"condition":track,"body_ink":n,"body_box":box,"verified_arm_parts":arms,"wire_offset":frm[0],"png_sha256":sha(frm[7])})
            if tick in (128,512,1024,1536):
                col=(128,512,1024,1536).index(tick);left=col*256;top=off*216;sheet.paste(im.crop((0,0,256,198)),(left,top+18))
                draw.text((left+4,top+1),("Controle" if off==0 else "Alocação suprimida")+f"  +{tick}",fill="#dcebee")
    combined=d/"comparacao.png";sheet.save(combined)
    a=[q for q in seq if q["condition"]=="control" and q["tick"]>=512];b=[q for q in seq if q["condition"]=="blocked" and q["tick"]>=512]
    if s==1:proven=sum(q["body_ink"]>=350 for q in a)>=2 and sum(q["body_ink"]>=350 for q in b)==0
    else:proven=sum(bool(q["body_box"]) for q in a)>=2 and sum(bool(q["body_box"]) for q in b)>=2 and sum(len(q["verified_arm_parts"])>=3 for q in a)>=2 and sum(len(q["verified_arm_parts"]) for q in b)==0
    source=read(base(msx)/"Validation"/msx["id"]/f"arena-entry-{s:02}"/"proof.json")
    assert source["actual_openMSX"] and source["native_gate_boss_leg"]==[[0,0,0],[1,s,1]]
    rec=dict(stage=s,rom_id=r["id"],nes=study["wave"],msx=source["id"],boss_NES=study["boss"],boss_MSX=source["boss"],qualified=proven,
             role=("entrada do chefe cerebral" if s==1 else "ativação dos segmentos articulados da arena mecânica"),classification=("ADAPTED" if s==1 else "PARTIAL") if proven else "UNCERTAIN",
             frames=seq,plate=rel(combined),differential_test=rel(d/"effect.json"),MSX_activation=rel(base(msx)/"Validation"/msx["id"]/f"arena-entry-{s:02}"/"proof.json"))
    dump(d/"role.json",rec);return rec

def main():
    roms=corpus();msx=next(r for r in roms if r["platform"]=="MSX" and r["game"]=="salamander")
    results=[run(r,s,msx) for r in roms if r["platform"]=="NES" and r["game"]=="salamander" for s in (1,2)]
    dump(ROOT/"Comparacao/ondas-das-arenas.json",results)
    print([(v["rom_id"][-4:],v["stage"],v["classification"]) for v in results],flush=True)
if __name__=="__main__":main()
