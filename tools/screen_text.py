"""Busca alfabetos consecutivos em tabelas de nomes, sob restrição de linha e contexto."""
import re
from collections import defaultdict
import numpy as np
from PIL import Image
from common import *
WORDS="KONAMI GRADIUS NEMESIS SALAMANDER PLAYER PLAYERS START SCORE CONTINUE OVER SELECT OPTION MULTIPLE DOUBLE MISSILE LASER SPEED SHIELD POWER RIPPLE FORCE RECORD RANKING PAUSE WEAPON ENEMY FIGHTER PLANET EQUIP VICTORY BONUS GAME HIGH STAGE STAFF ENDING CREDIT PASSWORD PILOT METALION CRYSTAL OPERATION".split()
# Impede que PLAYER e PLAYERS sejam as duas evidências para o mesmo alfabeto.
def independent(words):return len({x.rstrip("S") for x in words})
def run(r):
    rid=r["id"];b=base(r);msx=r["platform"]=="MSX";raw=(ROOT/r["rom"]).read_bytes()
    obs=defaultdict(list)
    pattern={}
    for w in WORDS:
        if len(w)>=4:
            for delta in range(256):pattern[bytes((ord(c)+delta)&255 for c in w)]=(w,delta)
    anchor=defaultdict(list)
    for buffer,(w,d) in pattern.items():anchor[buffer[:3]].append((buffer,w,d))
    results=defaultdict(lambda:defaultdict(list))
    for p in sorted((b/"Validation"/rid).glob("*/*.vram" if msx else "*/*.ppu")):
        if p.parent.name!="partida" and not p.parent.name.startswith("stage-"):continue
        v=p.read_bytes()
        if msx:
            regs=p.with_suffix(".vdp").read_bytes()
            if not regs[1]&64 or not regs[0]&2:continue
            origin=1024*(regs[2]&15);tabs=[(origin,24)]
        else:tabs=[(0x2000,30),(0x2400,30)]
        for start,h in tabs:
            for y in range(h):
                row=v[start+32*y:start+32*y+32]
                for x in range(29):
                    for k,w,d in anchor.get(row[x:x+3],()):
                        if row[x:x+len(k)]==k:
                            arr=results[d][w]
                            if len(arr)<6 and (not arr or (arr[-1][1],arr[-1][2],arr[-1][3])!=(x,y,start) or arr[-1][0].parent!=p.parent):
                                arr.append((p,x,y,start))
    texts=[]
    for d,group in sorted(results.items()):
        if independent(group)<2:continue
        for word,places in sorted(group.items()):
            pattern=bytes((ord(c)+d)&255 for c in word)
            offsets=[a.start() for a in re.finditer(re.escape(pattern),raw)]
            row={"id":f"{rid}:ui-word:{d:02x}:{word.lower()}","rom_id":rid,"category":"ui-word","name":word,"alphabet_delta":d,"supporting_vocabulary":sorted(group),"rom_offsets_same_bytes":offsets,"method":"alfabeto consecutivo inferido na memória de vídeo por palavras distintas. Coordenadas pertencem à tabela de nomes.","glyph_bytes":pattern.hex(),"image":rel(places[0][0].with_suffix(".png")),"observations":[{"vram":rel(p),"x":x,"y":y,"vram_address":start+32*y+x} for p,x,y,start in places]}
            texts.append(row)
    dump(b/"Text/Original"/rid/"screen-words.json",texts)
    out=b/"Graphics/UI"/rid;out.mkdir(parents=True,exist_ok=True)
    screens=[];seen=set()
    for p in sorted((b/"Validation"/rid/"partida").glob("*.png")):
        if not p.stat().st_size:continue
        rebuilt=b/"Graphics/Backgrounds"/rid/p.name if msx else p
        if not rebuilt.is_file():continue
        im=Image.open(rebuilt).convert("RGB")
        if len(im.getcolors(256) or [0]*257)<3:continue
        colors=im.convert("L").resize((8,8));key=sum(1<<i for i,z in enumerate(colors.getdata()) if z>int(np.mean(colors)))
        if any((key^x).bit_count()<7 for x in seen):continue
        seen.add(key)
        screens.append({"frame":int(p.stem[1:]),"image":rel(rebuilt),"capture":rel(p),"state":rel(p.with_suffix(".ram"))})
    dump(out/"observed-scenes.json",screens);print(r["id"],len(texts),len(screens),flush=True)
if __name__=="__main__":
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(run,corpus()))
