"""Primeiras poses cujo estado visual é constante em todos os caminhos do inicializador nativo."""
import sys
from collections import defaultdict
from functools import lru_cache
from asset_rom import AssetBook, corpus, read
from asset_nes_banked import u16
from asset_nes_boss_layers import palette_and_chr
from asset_nes_classic import compose
from graphics import tiles_nes, palette_nes

from asset_pose_constants import paths


def run(row):
    book=AssetBook(row,"inimigos-por-onda");raw=book.raw;start=row["prg_start"]
    g2=row["game"]=="gradius2";jp=not g2 and row["region"]=="Japan"
    fixed=lambda pc:start+row["prg_size"]-16384+(pc-0xc000)
    high=0xfd5a if g2 else 0xe5ba if jp else 0xe6b4
    dispatcher=0xf810 if g2 else 0xd269 if jp else 0xd595
    visuals,attrs,parameter=(0x474,0x4e6,0x6de) if g2 else (0x314,0x383,0x529) if jp else (0x310,0x373,0x483)
    reset=fixed(0xf6b4 if g2 else 0xdc74 if jp else 0xdf44)
    assert raw[reset:reset+6]==bytes((0x9d,parameter&255,parameter>>8,0x9d,visuals&255,visuals>>8))
    assert raw[reset+12:reset+15]==bytes((0x9d,attrs&255,attrs>>8))
    protected=(0x5d0,0x684) if g2 else (0x42a,0x4a1) if jp else (0x384,0x3fb)
    advance={0xa728,0xa731} if g2 else {0xd469} if jp else {0xd795}
    base_index=read(book.root/"index-bancos.json")["assets"];master=palette_nes()
    for s in range(7 if g2 else 6):
        switch=raw[fixed(high+s)]&(15 if g2 else 7)
        def phys(pc):
            if pc>=0xc000:return fixed(pc)
            if g2:
                return start+8192*(switch if pc<0xa000 else 3)+(pc&8191)
            return start+16384*switch+(pc&16383)
        word=lambda a:u16(raw,phys(a))
        selector=(0xf338 if g2 else 0xc065 if jp else 0xc2ad)+2*s
        wave_cpu=word(selector);wave_bank=(raw[fixed(0xfd62)]&15 if g2 else 8 if jp or s else 10)
        wave=lambda pc:start+8192*wave_bank+(pc-0x8000)
        first=int(g2);count=(u16(raw,wave(wave_cpu+2*first))-wave_cpu)//2
        assert 1<=count<=96
        pictures={a["details"]["record"]:a for a in base_index if a["category"]=="metasprites" and a["details"]["stage"]==s+1}
        @lru_cache(maxsize=None)
        def proof(typ,flag):
            address=word(dispatcher+2*typ)
            entry=word(address+2)
            if not 0x8000<=entry<0xffff:return
            hit=paths(raw,phys,entry,advance,visuals,attrs,flag,parameter,protected)
            if not hit:return
            rec,ink,stores,advanced=hit
            selector_state=1
            if rec<2 and advanced:
                next_entry=word(address+4)
                if not 0x8000<=next_entry<0xffff:return
                hit=paths(raw,phys,next_entry,advance,visuals,attrs,flag,parameter,protected,(rec,ink))
                if not hit:return
                rec,ink,more,_=hit;stores=sorted(set(stores+more));selector_state=2
            if rec>=2 and ink&~0x23==0:
                return (rec,ink,stores),entry,phys(address+2),selector_state
        @lru_cache(maxsize=96)
        def context(scroll):
            buf,pal,graphics=palette_and_chr(book,s+1,scroll if g2 else None)
            return tiles_nes(bytes(buf)),pal,graphics
        @lru_cache(maxsize=None)
        def thresholds():
            if not g2:return []
            return [e["after_scroll_pixel"]+1 for e in read(book.root/"eventos-graficos"/f"fase-{s+1}.json") if e["changes"]]
        groups=defaultdict(list)
        for page in range(first,count):
            pp=wave(wave_cpu+2*page);pos=wave(u16(raw,pp))
            while raw[pos]!=255:
                trigger,cmd=raw[pos:pos+2];typ=cmd&63
                if (g2 and s>=4) or (not g2 and s>=3 and typ):typ+=64
                members=1+(cmd>>6)
                for k in range(members):
                    cross,flag=raw[pos+2+2*k:pos+4+2*k]
                    if flag&128:continue
                    result=proof(typ,flag)
                    if not result:continue
                    (rec,ink,stores),entry,state_ptr,state=result
                    if rec not in pictures or rec<2:continue
                    scroll=page*(240 if not g2 and s%2 else 256)+trigger+int(g2)
                    ctx=max([0]+[c for c in thresholds() if c<=scroll])
                    key=typ,rec,ink,entry,state_ptr,state,ctx
                    groups[key].append({"wave_file":pos,"member_file":pos+2+2*k,"page_pointer_file":pp,
                                        "page":page,"trigger":trigger,"parameter":flag,"cross":cross,"selector_stores":stores})
                pos+=2+2*members
        for (typ,rec,ink,entry,pointer,state,ctx),occ in groups.items():
            a=pictures[rec];native=a["details"]["parts_y_tile_attr_x"]
            marker=raw[a["source"]["file_offset"]]
            ordinary=g2 or rec<128 or (marker==0xfd if jp else marker>=128)
            parts=[(y,t,(attr|ink) if ordinary or not ink else ((attr&252)|ink),x) for y,t,attr,x in native]
            tiles,pal,gsrc=context(ctx)
            img=compose(parts,tiles,pal[16:],master)
            if not img.getbbox():continue
            key=f"fase-{s+1}-tipo-{typ:02x}-ficha-{rec:02x}-cor-{ink}-scroll-{ctx:04x}"
            src={"type_table_entry":fixed(dispatcher+2*typ),"stage_mapper_file":fixed(high+s),"state_pointer_file":pointer,"actor_state_file":phys(entry),"visible_state_pointer_file":pointer+2*(state-1),
                 "reset_visual_and_attribute_file":reset,"metasprite_asset":a["id"],"record":a["source"],
                 "stage_spawn_table_file":fixed(selector),"graphics":gsrc,"occurrences":occ}
            book.add("inimigos",key,f"Fase {s+1} · ator {typ:02X} · pose de entrada {rec:02X}",img,src,role="enemy.spawn.pose",
                     detail={"stage":s+1,"actor":typ,"record":rec,"attribute":ink,"actor_state":state,"pieces":parts,"graphics_scroll":ctx,
                             "scope":"pose definida pelo inicializador e paleta-base do trecho de aparição"})
    book.finish()

if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="NES" and r["game"]!="gradius" and (len(sys.argv)==1 or sys.argv[1] in r["id"]):
            run(r)

