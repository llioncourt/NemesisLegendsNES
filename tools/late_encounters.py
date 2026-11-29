"""Arena, metadados de instâncias, poses e prova por pixel dos encontros tardios do NES."""
import argparse
import io
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from functools import lru_cache
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,dump,read,rel,sha
from encounters import frames,prove,surrounding_object
from chr_screen import canonical,pixel_ids
from graphics import palette_nes,tiles_nes
from msx import write_grid

G2={1:"Ave de fogo",2:"Crânio com mandíbula alongada",3:"Núcleo de cristal com braço articulado",4:"Rosto de pedra na parede da arena",
    5:"Chefe cerebral com olho e tentáculos segmentados",6:"Máquina articulada que atravessa a passagem",7:"Rosto orgânico fixado à parede final"}
SAL={3:"Dragão de fogo",4:"Máscara dourada",5:"Cabeça com ornamento listrado e projéteis circulares",6:"Esfera orgânica com núcleo e guarda segmentada"}

@lru_cache(maxsize=1)
def cartridge_patterns():
    r=next(r for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius2")
    start=r["chr_start"];rom=(ROOT/r["rom"]).read_bytes();patterns={}
    for i,tile in enumerate(tiles_nes(rom[start:start+r["chr_size"]])):
        pattern=tile.tobytes();key=canonical(pattern)
        if key:patterns.setdefault(key,{}).setdefault(pattern,[]).append(start+i*16)
    return patterns

def chr_proof(rgb,ppu,rect,alpha):
    # O VRC4 pode paginar outros padrões antes do VBlank. Um bloco só entra quando seus 64 pixels coincidem.
    master=palette_nes();screen=pixel_ids(rgb,master);patterns=cartridge_patterns();l,top,r,b=rect
    remap={tuple(color):i for i,color in reversed(list(enumerate(master)))}
    palette=np.frombuffer(ppu[0x3f00:0x3f20],np.uint8).reshape(8,4).copy()&63;palette[:,0]=palette[0,0]
    tables=[bytes.maketrans(bytes(range(4)),bytes(remap[tuple(master[k])] for k in row)) for row in palette]
    @lru_cache(maxsize=None)
    def choices(target):
        return [(addr,ix) for pattern,addr in patterns.get(canonical(target),{}).items() for ix,p in enumerate(tables) if pattern.translate(p)==target]
    best=(0,0,0)
    for dy in range(8):
        for dx in range(8):
            value=sum(bool(choices(screen[y:y+8,x:x+8].tobytes())) for y in range(top+(dy-top)%8,b-7,16) for x in range(l+(dx-l)%8,r-7,16))
            best=max(best,(value,dx,dy))
    score,dx,dy=best;result=[]
    for y in range(top+(dy-top)%8,b-7,8):
        for x in range(l+(dx-l)%8,r-7,8):
            options=choices(screen[y:y+8,x:x+8].tobytes())
            if options:
                alpha[y:y+8,x:x+8]=255;result.append([x,y,options])
    return result

def trim(rid,stage,rgb,ram):
    if "gradius2" in rid:
        if stage==4:return (61,12,240,202)
        if stage==5:
            x,y=ram[0x4d1],ram[0x4ab]
            return max(0,x-12),max(8,y-53),min(256,x+109),min(207,y+48)
        if stage==6:return (20,18,246,194)
        if stage==7:return (112,8,249,205)
    elif stage==6:return (61,12,195,150)
    return surrounding_object(rgb)
    
def sample(r,s):
    g2=r["game"]=="gradius2";rid=r["id"];name=(G2 if g2 else SAL)[s]
    b=base(r);d=b/"Validation"/rid/f"battle-{s:02d}";capture=read(d/"battle.json");wire=d/"late.wire"
    ending=capture["first_stage_index_change"]
    times=None
    if g2 and s==5:times=list(range(6700,32000,2600))
    elif g2 and s==7:times=list(range(6700,10401,400))
    else:
        if ending is None:
            # Caso a rota de controle de 62 mil quadros não avançou, use o bloco final da própria arena.
            ending=capture["last_frame"]
        window=([6100,5800,5500,5200,4900,4600,4300,4000] if not g2 and s==6 else
                [2100,1900,1700,1500,1300,1100,900,700] if (not g2 and s==3) or (g2 and s in (1,2)) else
                [3700,3400,3100,2800,2500,2200,1900,1600,1200,800])
        times=[ending-delta for delta in window]
    sample_rows={};room_entered=None
    prog=b/"Stages/Events"/rid/f"progression-{s:02d}.json"
    last_prefetch=read(prog)["progression"]["thresholds"][-1]["page"]+1
    for row in frames(wire):
        offset,f,stage,bank,ram,ppu,oam,png=row
        if stage!=s-1 or f<1500:continue
        if g2 and s==5 and not (ram[0x695]==0x68 and ram[0x5e1] and ram[0x78]==5):continue
        if not g2 and s==4:
            if ram[0x4b if r["region"]=="Japan" else 0x4a]!=last_prefetch:continue
            if room_entered is None:room_entered=f
            if f<room_entered+256:continue
        for t in times:
            previous=sample_rows.get(t)
            if previous is None or abs(f-t)<abs(previous[1]-t):sample_rows[t]=row
    assert len(sample_rows)==len(times),(rid,s)
    prefix="gauntlet-brain" if g2 and s==5 else f"arena-{s:02d}"
    dest=b/"Entities/Bosses"/rid/prefix;dest.mkdir(parents=True,exist_ok=True)
    poses=[];proofs=[];screens=[];seen=set();dynamic=Counter()
    jp=r["region"]=="Japan" and not g2
    active,kind,xpos,ypos,slots=(0x5d0,0x684,0x4c0,0x49a,18) if g2 else ((0x42a,0x4a1,0x35e,0x339,17) if jp else (0x384,0x3fb,0x352,0x331,17))
    for t,row in sorted(sample_rows.items()):
        pos,f,_,bank,ram,ppu,oam,png=row
        if f in seen:continue
        seen.add(f);rgb=np.asarray(Image.open(io.BytesIO(png)).convert("RGB"));box=trim(rid,s,rgb,ram)
        if box is None:continue
        tiles,sprites,alpha=prove(rgb,bank,ram,ppu,oam,box)
        rom_tiles=chr_proof(rgb,ppu,box,alpha) if g2 else []
        n=int(np.count_nonzero(alpha))
        if n<96:continue
        frame=dest/f"f{f:05d}.png";Image.fromarray(rgb).crop(box).save(frame)
        mask=dest/f"f{f:05d}-prova.png";im=Image.fromarray(rgb).convert("RGBA");im.putalpha(Image.fromarray(alpha));im.crop(box).save(mask)
        actors=[[i,ram[kind+i],ram[active+i],ram[xpos+i],ram[ypos+i]] for i in range(slots) if ram[active+i]]
        for typ in set(u[1] for u in actors):dynamic[typ]+=1
        poses.append({"frame":f,"wire_offset":pos,"box":box,"crop":rel(frame),"proof_mask":rel(mask),"pixels_proven":n,"screen_sha256":sha(png),
                      "background_blocks":len(tiles),"oam_parts":len(sprites),"world_page":ram[0x78 if g2 else 0x45 if jp else 0x44],"actor_slots":actors})
        proofs.append({"frame":f,"background":tiles,"oam":sprites,"CHR_physical_offsets_and_palette":rom_tiles,"pattern_addr":bank,"palette":list(ppu[0x3f00:0x3f20])});screens.append(Image.fromarray(rgb).crop((0,8,256,206)))
    assert len(poses)>=2,(rid,s,len(poses))
    choice=max(poses,key=lambda q:q["pixels_proven"]);gif=dest/"poses.gif";screens[0].save(gif,save_all=True,append_images=screens[1:],duration=250,loop=0,optimize=False)
    data=dest/"pixel-proof.json.gz";write_grid(data,proofs)
    return {"id":f"{rid}:boss:{prefix}","rom_id":rid,"stage":s,"name":name,"image":choice["crop"],"animation":rel(gif),
            "image_scope":"recorte da arena; a máscara mostra só os pixels certificados pelos padrões da PPU ou as peças na OAM",
            "animation_scope":"poses amostradas no combate, com 250 ms por imagem para consulta","source":rel(wire),"ppu_oam_proof":rel(data),
            "observations":poses,"timing":rel(d/"progress.tsv"),"progression":read(prog)["progression"]["thresholds"][-3:],
            "type_presence_by_sample":dict(sorted(dynamic.items())),"actor_fields":["slot","type","active_state","x","y"],
            "semantic_role":"encontro intermediário da sequência de chefes" if g2 and s==5 else "entidade móvel no trecho terminal" if g2 and s==6 else "encontro da arena final da fase"}

def main():
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=3);a=p.parse_args()
    roms=[r for r in corpus() if r["platform"]=="NES" and r["game"] in ("gradius2","salamander")]
    tasks=[(r,s) for r in roms for s in (G2 if r["game"]=="gradius2" else SAL)]
    groups={r["id"]:[] for r in roms}
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for (r,s),rec in zip(tasks,pool.map(lambda v:sample(*v),tasks)):
            groups[r["id"]].append(rec);print(r["id"],s,len(rec["observations"]),flush=True)
    for rid,g in groups.items():dump(ROOT/"BaseNES/Entities/Bosses"/rid/"late-encounters.json",g)
if __name__=="__main__":main()
