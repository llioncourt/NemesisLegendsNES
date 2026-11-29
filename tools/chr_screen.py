"""Gradius II VRC4. Recupera tiles do CHR físico com paletas da PPU em janelas de rolagem."""
from collections import defaultdict,Counter
from functools import lru_cache
from PIL import Image
import numpy as np
import io
from concurrent.futures import ThreadPoolExecutor
from common import *
from stream import views,camera,HDR
from graphics import tiles_nes,palette_nes
from msx import write_grid

@lru_cache(maxsize=180000)
def canonical(tile):
    t=list(dict.fromkeys(tile))
    if len(t)<2 or len(t)>4:return b""
    return tile.translate(bytes.maketrans(bytes(t),bytes(range(len(t)))))
def pixel_ids(image,palette):
    colors,index=np.unique(image.reshape(-1,3),axis=0,return_inverse=True)
    indices={tuple(rgb):i for i,rgb in reversed(list(enumerate(palette)))}
    ids=np.array([indices.get(tuple(c),255) for c in colors],np.uint8)
    return ids[index].reshape(240,256)
def run(r,slot,patterns,initial,master):
    rid=r["id"];b=base(r);d=b/"Validation"/rid/f"continuous-{slot:02d}";out=b/"Stages/Maps"/rid/f"observed-{slot:02d}"
    ca=camera(d);metadata=read(out/"index.json");stops=json.loads(__import__("gzip").decompress((ROOT/metadata["machine_data"]).read_bytes()));stamp={x["frame"]:x for x in stops}
    off_min=min(x["along_from_first_sample"] for x in stops);w,h=metadata["dimensions"]
    image=Image.new("RGBA",(w,h));records=[];used=Counter()
    # Reduz as cores nominalmente idênticas ao mesmo índice, inclusive os vários pretos.
    rgb2id={tuple(rgb):i for i,rgb in reversed(list(enumerate(master)))};palette_recode=np.array([rgb2id[tuple(rgb)] for rgb in master],np.uint8)
    hist=set();fwire=(d/"video.wire").open("rb")
    for pos,f,sx,sy,current,bank,ram,ppu,png in views(d):
        if f not in stamp or f%192:continue
        screen=np.asarray(Image.open(io.BytesIO(png)).convert("RGB"));ids=pixel_ids(screen,master)
        fwire.seek(pos+HDR.size+2048+16384);oam=fwire.read(256);occluded=np.zeros((240,256),np.uint8)
        for j in range(0,256,4):
            y,t,a,x=oam[j:j+4];y+=1
            if y<240:occluded[y:min(240,y+16),x:min(256,x+8)]=1
        palettes=[tuple(int(i) for i in palette_recode[np.array([ppu[0x3f00],*ppu[0x3f01+4*q:0x3f04+4*q]],dtype=int)&63]) for q in range(4)]
        best=None
        for py in range(8):
            for px in range(8):
                score=0
                for y in range(40+py,176,24):
                    for x in range(16+px,235,32):
                        code=canonical(ids[y:y+8,x:x+8].tobytes())
                        if code and code in patterns and len(set(code))>=3:score+=1
                candidate=(score,-px,-py)
                if best is None or candidate>best:best=candidate
        score,px,py=best;px=-px;py=-py
        if score<2:continue
        canvas=np.zeros((176,256,4),np.uint8);tiles=[];local={}
        for y in range(32+py,201,8):
            for x in range(px,249,8):
                if occluded[y:y+8,x:x+8].any():continue
                goal=ids[y:y+8,x:x+8].tobytes()
                if goal not in local:
                    code=canonical(goal);choices=[]
                    for tileid in patterns.get(code,()):
                        pat,phys=initial[tileid]
                        for j,pal in enumerate(palettes):
                            converted=pat.translate(bytes.maketrans(bytes(range(4)),bytes(pal)))
                            if converted==goal:
                                choices.append((tileid,j));break
                    local[goal]=choices
                choices=local[goal]
                if not choices:continue
                tid,pal=choices[0];pats,positions=initial[tid]
                verified=np.frombuffer(pats,np.uint8).reshape(8,8);color=master[np.array(palettes[pal])[verified]]
                if not np.array_equal(color,screen[y:y+8,x:x+8]):raise ValueError("Reconstrução CHR divergente")
                canvas[y-32:y-24,x:x+8,:3]=color;canvas[y-32:y-24,x:x+8,3]=255
                tiles.append([x,y,[[initial[k][1][0],len(initial[k][1]),q] for k,q in choices]]);used.update([tid]);hist.update([f])
        along=stamp[f]["along_from_first_sample"]-off_min
        image.alpha_composite(Image.fromarray(canvas),(along,0));records.append({"frame":f,"wire_offset":pos,"scroll_from_origin":along,"screen_tile_phase":[px,py],"palettes":palettes,"verified_tiles":tiles})
    fwire.close()
    path=out/"chr-reconstructed.png";image.save(path);grid=out/"chr-matches.json.gz";write_grid(grid,records)
    summary={"rom_id":rid,"stage":slot+1,"image":rel(path),"records":rel(grid),"physical_offsets_table":rel(b/"Graphics/Tiles"/rid/"index.json"),"validated_frames":len(hist),"matched_placements":sum(len(z["verified_tiles"]) for z in records),"distinct_raw_patterns":len(used),"method":"Comparação exata dos 64 pixels sob uma das quatro paletas reais da PPU. OAM excluída por caixa de 8×16. Tiles planos foram omitidos. Em duplicatas a posição física permanece ambígua."}
    dump(out/"chr-proof.json",summary);print(slot,summary["validated_frames"],summary["matched_placements"],flush=True)
def main():
    r=next(r for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius2");raw=(ROOT/r["rom"]).read_bytes();tiles=tiles_nes(raw[r["chr_start"]:]);uniq=defaultdict(list)
    for i,p in enumerate(tiles):uniq[p.tobytes()].append(r["chr_start"]+16*i)
    initial=list(uniq.items());patterns=defaultdict(list)
    for i,(p,offsets) in enumerate(initial):
        v=canonical(p)
        if v:patterns[v].append(i)
    master=palette_nes()
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(lambda s:run(r,s,patterns,initial,master),range(7)))
if __name__=="__main__":main()
