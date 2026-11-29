"""Trinta ilustrações da abertura. O cartucho lê quatro tabelas em p30:8432–8482."""
import sys
import numpy as np
from asset_rom import *
from asset_msx_scenes import Reads
from asset_msx_screen import put_rect,render_screen,rle2

def run():
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="nemesis3")
    b=AssetBook(row,"historia")
    sys.path.insert(0,str(ROOT/"vendor/msx-nemesis3/tools"))
    import bloques as B,vram as V,nave as N
    assert B.ROM==b.raw
    raw=Reads(b.raw);raw.reset();B.ROM=raw
    banks=(1,30,31);v=B.Ventana(banks);pal=np.asarray(N.PALETA,np.uint8)
    def addr(n):return v.w(n)
    maximum=v(0x80f7)
    dimensions=addr(0x8469);names=addr(0x844e);patterns=addr(0x8436);times=addr(0x847a)
    assert maximum==31 and v(0x80f6)==0xfe
    images=[];duration=[];frames=[]
    vram=bytearray(16384)
    for i in range(1,maximum):
        raw.reset()
        geom=dimensions+4*i;dest=addr(geom)-0xca00;h=v(geom+2);w=v(geom+3)
        assert (0<=dest<768 and w and h and dest%32+w<=32 and dest//32+h<=24)
        graph=addr(patterns+2*i);src=addr(names+2*i)
        t=graph
        while v(t):t+=6
        V.lista_graficos(vram,banks,graph);V.copias(vram,v,t+1)
        cells=rle2(v,src);assert len(cells)==w*h,(i,w,h,len(cells))
        ticks=addr(times+2*i);duration.append(ticks)
        nt=bytearray(768);put_rect(nt,32,dest,w,h,cells)
        pic=render_screen(vram,np.frombuffer(nt,np.uint8),pal)
        images.append(pic)
        evidence={**raw.ranges(),"scene_dispatch_cpu":0x8432,"graphics_pointer_cpu":patterns+2*i,
                  "mapping_pointer_cpu":names+2*i,"viewport_record_cpu":geom,"duration_table_cpu":times+2*i,
                  "graphics_cpu":graph,"copy_list_cpu":t+1,"rle2_tiles_cpu":src}
        data={"x_tile":dest%32,"y_tile":dest//32,"width_tiles":w,"height_tiles":h,"ticks_until_next":ticks,
              "tile_rows":[list(cells[y*w:y*w+w]) for y in range(h)]}
        slug=f"introducao-{i:02d}";art=b.add("cenas",slug,f"Introdução · ilustração {i:02d}",pic,evidence,
              role="scene.intro.frame",detail={"composition":"ilustração na posição nativa; as estrelas são sprites independentes"})
        frames.append(art["id"])
        b.add("quadros",slug,f"Introdução · mapa de caracteres {i:02d}",data,evidence,role="scene.intro.tiles")
    path=io.BytesIO()
    images[0].save(path,"PNG",save_all=True,append_images=images[1:],duration=[round(n*1000/60) for n in duration],loop=1)
    b.add("animacoes","introducao-ilustracoes","Introdução · sequência das 30 ilustrações",path.getvalue(),
          {"frames":frames,"durations_in_game_ticks":duration,"table_file":30*8192+(times&8191)},
          extension="png",role="scene.intro.animation",detail={"timing_hz":60,"layer":"ilustrações sobre fundo vazio; estrelas independentes"})
    b.finish()

if __name__=="__main__":run()

