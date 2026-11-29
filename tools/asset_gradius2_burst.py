"""Efeito 0x33 do cartucho MSX, da seleção por dano à sequência TMS9918."""
import sys
from asset_rom import *
from asset_msx_scenes import Reads

def run():
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius2")
    b=AssetBook(row,"impacto")
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius2/tools"))
    import bloques as B,vram as V,dibuja as D
    assert B.ROM==b.raw;rom=Reads(b.raw);rom.reset();B.ROM=rom
    v=B.ventana_de(2);vr=V.sprites_de_la_fase(6);table=v.w(0x9652)
    assert [v(a) for a in (0x913b,0x913c,0x9647,0x964e,0x964f,0x9650)]==[0x3e,0x33,0xfe,0x1f,0xe6,6]
    slots=[((t>>1)&v(0x9650)) for t in range(v(0x9648))]
    order=list(dict.fromkeys(slots));ids=[];images=[]
    for i,k in enumerate(order):
        pat=v(table+k);colour=v(table+k+1)
        pic=tms_pose([(0,0,sprite16(vr,pat),colour)],D.PALETA);images.append(pic)
        a=b.add("efeitos",f"impacto-33-{i+1}",f"Impacto 0x33 · quadro {i+1}",pic,
                {**rom.ranges(),"sprite_colour_pair":msx_source(2,table+k,2),"damage_spawn":msx_source(2,0x9121,33)},
                role="effect.impact.frame",detail={"native_ticks":slots.count(k),"pattern":pat,"colour":colour})
        ids.append(a["id"])
    file=io.BytesIO();images[0].save(file,"PNG",save_all=True,append_images=images[1:],duration=[round(slots.count(k)*1000/60) for k in order],loop=1)
    b.add("animacoes","impacto-33","Faísca de impacto 0x33 · quatro quadros",file.getvalue(),
          {"frames":ids,"runtime_record":row["id"]+"/entidades/tipo-33","selector":msx_source(2,0x9644,28),"damage_spawn":msx_source(2,0x9121,33)},
          role="effect.impact.animation",extension="png",detail={"frame_ids":ids,"native_ticks":[slots.count(k) for k in order]})
    b.finish()
if __name__=="__main__":run()

