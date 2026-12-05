"""Ciclos de inimigos, cápsulas e explosões. Os quadros conservam a âncora do objeto."""
import io
from asset_rom import *

def animate(frames,milliseconds,loop):
    def anchor(frame):
        detail = frame["details"]
        if "origin" in detail:
            return detail["origin"]
        parts = detail["parts_y_tile_attr_x"]
        return min(p[3] for p in parts), min(p[0] for p in parts)
    anchors = [anchor(f) for f in frames]
    imgs=[(f["picture"] if "picture" in f else Image.open(ROOT/f["file"])).convert("RGBA") for f in frames]
    x=min(v[0] for v in anchors);y=min(v[1] for v in anchors)
    w=max(a+im.width for (a,_),im in zip(anchors,imgs))-x;h=max(b+im.height for (_,b),im in zip(anchors,imgs))-y
    sequence=[]
    for im,(a,b) in zip(imgs,anchors):
        f=Image.new("RGBA",(w,h));f.paste(im,(a-x,b-y));sequence.append(f)
    out=io.BytesIO()
    sequence[0].save(out,"PNG",save_all=True,append_images=sequence[1:],duration=milliseconds,loop=0 if loop else 1,disposal=0,blend=0)
    return out.getvalue(),[x,y]

def run(r):
    b=AssetBook(r,"animacoes");p=b.raw[r["prg_start"]:r["prg_start"]+r["prg_size"]]
    def word(o):return int.from_bytes(p[o:o+2],"little")
    def unique(h):
        v=bytes.fromhex(h);a=p.index(v);assert p.find(v,a+1)<0
        return a
    # O temporizador é carregado só depois do fim da contagem na instrução anterior.
    scan=unique("2903186598a8b9");addr=word(scan+7)-0x8000
    anim_tick=unique("9d4c01bd0c010a0a8598")-1;ticks=p[anim_tick]
    assert ticks==6
    source=read(b.root/"index-cnrom.json")["assets"]
    lookup={(f["details"]["record"],bank):f for f in source if "record" in f.get("details",{}) for bank in f["details"]["banks"]}
    timing=50 if r["region"]=="Europe" else 60
    def save(key,label,ids,location,n,t,loop,role):
        by={}
        for bank in range(r["chr_size"]//8192):
            frames=[lookup[(v,bank)] for v in ids]
            by.setdefault(tuple(f["id"] for f in frames),([],frames))[0].append(bank)
        for banks,frames in by.values():
            png,origin=animate(frames,round(1000*t/timing),loop)
            src={"selector_file":r["prg_start"]+location,"length":n,"frame_sources":[f["id"] for f in frames],"chr_banks":banks}
            sequence={"record_ids":ids,"frame_ids":[f["id"] for f in frames],"origin":origin,
                      "ticks_per_frame":t,"ticks_per_second":timing,"loop":loop}
            b.add("animacoes",key+f"-chr-{banks[0]}",label,png,src,extension="png",role=role,detail=sequence)
    for g in range(1,9):
        values=list(p[addr+4*g:addr+4*g+4]);ids=[x for x in values if x]
        label={6:"Cápsula de equipamento",7:"Cápsula especial"}.get(g,f"Inimigo · ciclo {g}")
        save(f"estado-{g}",label,ids,addr+4*g,4,ticks,True,"pickup.cycle" if g in (6,7) else "enemy.cycle")
    pos=unique("bd6c010aa8b9")
    table=word(pos+6)-32768
    op=unique("a9059d4c01bd6c010aa8")
    pools=[word(table+2*k)-32768 for k in range(4)]
    for idx,at in enumerate(pools):
        end=p.index(0,at);ids=list(p[at:end])
        assert len(ids)<=24 and ids
        save(f"explosao-{idx}",f"Explosão · sequência {idx}",ids,at,end-at+1,p[op+1],False,"effect.explosion")
    b.finish()

if __name__=="__main__":
    import sys
    for r in corpus():
        if len(sys.argv)>1 and sys.argv[1] not in r["id"]:continue
        if r["platform"]=="NES" and r["game"]=="gradius":run(r)
