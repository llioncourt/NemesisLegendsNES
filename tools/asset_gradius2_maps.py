"""Gradius II NES. Reconstroi o cenário com as trocas de CHR e cor comandadas pela posição da câmera."""
from functools import lru_cache
import re
import numpy as np
from asset_rom import *
from asset_nes_banked import u16
from graphics import tiles_nes,palette_nes

def run():
    r=next(r for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius2")
    b=AssetBook(r,"mudancas");raw=b.raw
    def off(bank,cpu):return r["prg_start"]+8192*bank+(cpu&8191)
    p=raw[off(7,0xa000):off(7,0xbfff)+1];master=palette_nes();cstart=r["chr_start"]
    catalogue=read(b.root/"index-bancos.json")["assets"]
    @lru_cache(maxsize=None)
    def bankgfx(ids):
        return tiles_nes(b''.join(raw[cstart+i*1024:cstart+(i+1)*1024] for i in ids[4:]))
    for s in range(7):
        original=next(a for a in catalogue if a["category"]=="mapas" and a["group"]==str(s+1))
        model=read(ROOT/original["file"]);assert model["axis"]=="X+"
        stage_palette=next(a for a in catalogue if a["category"]=="paletas" and a["file"].endswith(f"/fase-{s+1}.json"))
        palette=read(ROOT/stage_palette["file"]);ct=off(15,0xea1d)
        reg=tuple(raw[ct+8*s:ct+8*s+8])
        base=u16(p,0x13d9+2*s)&8191
        assert p[base:base+5]==bytes.fromhex("a5790aa8b9") and p[base+7:base+20]==bytes.fromhex("c5789009d00bb9")+p[base+14:base+16]+bytes.fromhex("c577b004")
        tab=u16(p,base+5)&8191;handler=u16(p,base+21)&8191
        assert p[handler:handler+2]==b"\xa6\x79"
        thresholds=[];q=tab
        while p[q]!=255:
            thresholds.append(p[q]*256+p[q+1]);q+=2
        assert sorted(thresholds)==thresholds
        branch=handler+2;timeline=[];states=[(0,reg,tuple(palette))]
        for index,trigger in enumerate(thresholds):
            if p[branch]==0xca:branch+=1
            if p[branch]==0xd0:lo=branch+2;end=lo+p[branch+1]
            else:
                assert index==len(thresholds)-1
                lo=branch;end=lo+next(j+1 for j in range(75) if p[lo+j] in (0x60,0x4c))
            changes=[];fragment=p[lo:end]
            for hit in re.finditer(rb"\xa0(.)\x20(?:\xd3\xe9|\xfe\xb9)",fragment,re.S):
                pos=lo+hit.start();arg=p[pos+1]
                if p[pos+3:pos+5]==b"\xd3\xe9":
                    reg=tuple(raw[ct+arg:ct+arg+8])
                    changes.append({"op":"chr","selector":arg,"banks":reg,"instruction_file":off(7,pos),"table_file":ct+arg})
                else:
                    o=off(7,0xbb36)+arg;target=raw[o]
                    assert target+3<=32 and max(raw[o+1:o+4])<64
                    palette[target:target+3]=raw[o+1:o+4]
                    changes.append({"op":"palette","index":target,"colours":list(raw[o+1:o+4]),"instruction_file":off(7,pos),"table_file":o})
            if changes:states.append((trigger+1,reg,tuple(palette)))
            timeline.append({"native_event":index,"after_scroll_pixel":trigger,"threshold_file":off(7,tab+2*index),
                             "handler_arm_file":off(7,lo),"changes":changes})
            branch=end
        w=256*len(model["order"]);parts={}
        def draw_page(page,registers,colours):
            key=(page,registers,colours)
            if key not in parts:
                tilemap=model["pages"][str(page)];t=np.asarray(tilemap["tiles"],int);attr=np.asarray(tilemap["attrs"],int)
                pix=bankgfx(registers)[t];pal=np.asarray(colours)
                idx=np.where(pix,pal[attr[:,:,None,None]*4+pix],pal[0])
                rgb=master[idx].transpose(0,2,1,3,4).reshape(t.shape[0]*8,256,3)
                mask=np.repeat(np.repeat(np.asarray(tilemap["mask"])!=0,8,0),8,1)
                parts[key]=Image.fromarray(np.dstack((rgb,mask.astype(np.uint8)*255)))
            return parts[key]
        meta={"native_table_file":off(7,tab),"native_dispatch_file":off(7,handler),"map_asset":original["id"],
              "initial_palette_asset":stage_palette["id"],"initial_chr_table":ct+s*8,
              "scope":"estado-base das trocas imediatas de banco e cor indexadas pelo scroll; efeitos periódicos de cor e animações de CHR têm fase própria",
              "events":timeline}
        key=f"fase-{s+1}"
        b.add("eventos-graficos",key,f"Fase {s+1} · trocas de banco e paleta",timeline,meta,role="stage.graphics.events")
        height=8*len(next(iter(model["pages"].values()))["tiles"]);wide=Image.new("RGBA",(w,height))
        split=[t for t,reg,col in states]
        for j,page in enumerate(model["order"]):
            x=j*256;si=max(i for i,t in enumerate(split) if t<=x)
            current=draw_page(page,states[si][1],states[si][2])
            page_src={"map_asset":original["id"],"event_asset":b.items[-1]["id"] if j==0 else r["id"]+"/eventos-graficos/"+key,
                      "native_page":page,"camera_origin_x":x,"banks":states[si][1],"base_palette":states[si][2],
                      "source_state_scroll":states[si][0],"map_source":original["source"]["page_table"]}
            b.add("paginas",f"{key}-pagina-{j:02d}",f"Fase {s+1} · página {j+1}",current,page_src,role="stage.page",
                  detail={"state":"bancos e cores base quando a margem esquerda da câmera chega ao início da página"})
            borders=[x]+[t for t in split if x<t<x+256]+[x+256]
            for a,z in zip(borders,borders[1:]):
                ss=max(i for i,t in enumerate(split) if t<=a)
                patch=draw_page(page,states[ss][1],states[ss][2]).crop((a-x,0,z-x,height))
                wide.paste(patch,(a,0))
        b.add("cenarios",key+"-por-scroll",f"Fase {s+1} · cenário com trocas por scroll",wide,meta,role="stage.map",
              detail={"width":w,"pages":len(model["order"]),"method":"cada coluna usa a posição da borda esquerda da câmera; a aparência de uma página inteira no mesmo instante está em paginas/"})
    b.finish()

if __name__=="__main__":run()
