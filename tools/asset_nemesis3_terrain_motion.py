"""Animações de caracteres do cenário. Os dois planos, os três terços e as posições vêm do cartucho."""
import io
import sys
import numpy as np
from PIL import Image
from asset_rom import AssetBook,ROOT,corpus,msx_source
from asset_msx_scenes import Reads


def programmes(v,stage):
    selector=0xb1f5+2*stage
    q=v.w(selector)
    left=0
    while True:
        program=v.w(q)
        right=v.w(q+2)
        wait=v(program)
        if wait:
            frames=[]
            for i in range(v(program+1)):
                ref=program+2+2*i
                ptr=v.w(ref);start=ptr
                ops=[]
                while v(ptr):
                    char=v(ptr);flags=v(ptr+1)
                    assert flags<16 and flags&7
                    ops.append([char,flags,[v(ptr+j) for j in range(2,10)]])
                    ptr+=10
                frames.append({"pointer":msx_source(7,ref,2),"stream":msx_source(7,start,ptr-start+1),"writes":ops})
            yield left,right,wait+1,frames,{"stage_pointer":msx_source(7,selector,2),"scroll_selector":msx_source(7,q,4),
                "program":msx_source(7,program,2+2*len(frames)),"reader":msx_source(2,0x835a,0x83ef-0x835a)}
        if right==65535:break
        assert left<right
        left=right;q+=4


def pixel_grid(vram,tiles,thirds):
    # 256 caracteres por terço. Cada linha especifica as cores do bit 0 e do bit 1.
    addr=thirds*2048+tiles[:,:,None].astype(np.int32)*8+np.arange(8)
    raw=np.frombuffer(vram,np.uint8);inks=raw[addr]
    mask=np.unpackbits(raw[8192+addr][:,:,:,None],axis=-1)
    return np.where(mask,inks[:,:,:,None]>>4,inks[:,:,:,None]&15).transpose(0,2,1,3).reshape(tiles.shape[0]*8,-1)


def animation(images,ticks):
    stream=io.BytesIO()
    images[0].save(stream,"PNG",save_all=True,append_images=images[1:],loop=0,disposal=0,blend=0,
                   duration=[round((i+1)*1000*ticks/60)-round(i*1000*ticks/60) for i in range(len(images))])
    return stream.getvalue()


def mask_image(indices,present,palette):
    data=np.asarray(palette,np.uint8)[indices]
    alpha=np.repeat(np.repeat(present,8,axis=0),8,axis=1)
    pixels=np.zeros((*indices.shape,4),np.uint8)
    pixels[:,:,:3]=np.where(alpha[:,:,None],data,0)
    pixels[:,:,3]=alpha.astype(np.uint8)*255
    return Image.fromarray(pixels)


def run():
    row=next(r for r in corpus() if r["game"]=="nemesis3")
    book=AssetBook(row,"cenario-animado")
    sys.path.insert(0,str(ROOT/"vendor/msx-nemesis3/tools"))
    import bloques as B,vram as V,dibuja as D
    assert B.ROM==book.raw
    rom=Reads(book.raw);rom.reset();B.ROM=rom
    v=B.Ventana((1,2,7));v16=B.Ventana(V.R16)
    def palette_packet(addr):
        entries=[];q=addr
        while v16(q)!=255:
            register,rb,g=[v16(q+i) for i in range(3)]
            assert register<16 and rb&0x88==0 and g<8
            entries.append((register,[(rb>>4)&7,g,rb&7]))
            q+=3
        return entries,msx_source(16,addr,q-addr+1)
    assert bytes(v(0x838f+j) for j in range(9))==bytes.fromhex("21 38 e5 34 be d9 d0 d9 36")
    assert bytes(v(0x83b0+j) for j in range(7))==bytes.fromhex("83 e1 01 0a 00 09 c3")
    assert bytes(v16(0x56d2+j) for j in range(5))==bytes.fromhex("3a 03 e3 e6 03")
    nprograms=nplaced=0
    for stage in range(1,12):
        colours=dict(palette_packet(0x67ae)[0])
        ptr=0x67dd+stage*2
        initial,init_source=palette_packet(v16.w(ptr));colours.update(initial)
        alts=[];sources=[];n=v16(0x6d5c+stage);table=v16.w(0x6cda+2*stage)
        for j in range(n):
            entries,source=palette_packet(v16.w(table+2*j));alts.append(entries);sources.append(source)
        pal=book.add("paletas",f"cenario-animado-{stage:02d}",f"Fase {stage} · paleta do cenário em MSX2",
            {"initial_rgb333":[colours[j] for j in range(16)],"cycle_writes":alts,"updates_per_palette":4 if n else None},
            {"base":palette_packet(0x67ae)[1],"stage_pointer":msx_source(16,ptr,2),"stage_data":init_source,
             "cycle_count":msx_source(16,0x6d5c+stage,1),"cycle_table_selector":msx_source(16,0x6cda+2*stage,2),
             "cycle_pointers":msx_source(16,table,2*n),"cycle_packets":sources,"cycle_reader":msx_source(0,0x56bc,0x5701-0x56bc)},
            role="stage.palette.schedule",group=str(stage))
        rom.reset();columns=D.columnas(stage);map_source=rom.ranges()
        rom.reset();graphics=V.tramos(stage);graphics_source=rom.ranges()
        for left,right,ticks,frames,source in programmes(v,stage):
            nprograms+=1
            targets=sorted({(third,c) for frame in frames for c,flags,values in frame["writes"] for third in range(3) if flags&(4>>third)})
            target=set(targets);variants=[];total=0
            for index,(loadpos,base) in enumerate(graphics):
                start=max(left,loadpos);end=min(right,graphics[index+1][0] if index+1<len(graphics) else right)
                if start>=end:continue
                portion=[c for s,c in columns if start<=s<end]
                if not portion:continue
                first=max(columns[0][0],start);last=first+len(portion)
                tiles=np.array(portion,dtype=np.uint8).T
                locations=np.array([[(y//8,int(c)) in target for c in line] for y,line in enumerate(tiles)],dtype=bool)
                native=[(first+int(x),int(y),int(tiles[y,x])) for y,x in zip(*np.where(locations))]
                total+=len(native)
                def emit(mode,cells,thirds,mask,where,sites):
                    key=f"fase-{stage:02d}-scroll-{left:04x}-banco-{loadpos:04x}-{mode}"
                    src=dict(source,graphics=graphics_source,map=map_source,palette_msx2=pal["id"],
                             stage_map=row["id"]+f"/mapas/fase-{stage:02d}",chr_change_scroll=loadpos)
                    raster=[];colourlut=D.PALETA
                    for step in range(len(frames)):
                        data=V.con_paso(base,stage,left,step)
                        raster.append(mask_image(pixel_grid(data,cells,thirds),mask,colourlut))
                    details={"stage":stage,"scroll_start":first,"scroll_end_exclusive":last,"origin_tiles":where,"ticks_per_frame":ticks,
                             "frames":len(frames),"hardware":"MSX1","placement_count":len(sites),"scope":mode}
                    img=book.add("animacoes-cenario",key,f"Fase {stage} · "+("camada animada do mapa" if mode=="mapa" else "caracteres selecionados pelo programa"),
                                 animation(raster,ticks),src,extension="png",role="stage.motion.map" if mode=="mapa" else "stage.motion.characters",group=str(stage),detail=details)
                    variants.append({"scroll_range":[first,last],"graphics_from_scroll":loadpos,"mode":mode,"asset":img["id"],"origin_tiles":where,"map_cells":sites})
                if native:
                    ys,xs=np.where(locations)
                    x0,x1=int(xs.min()),int(xs.max()+1);y0,y1=int(ys.min()),int(ys.max()+1)
                    thirds=(np.arange(y0,y1)//8).reshape(-1,1,1)
                    emit("mapa",tiles[y0:y1,x0:x1],thirds,locations[y0:y1,x0:x1],[first+x0,y0],native)
                else:
                    # A lista ainda é selecionada e escreve na VRAM aqui. Conserva a animação com os três terços identificados.
                    chars=sorted({c for third,c in target})
                    cells=np.array([chars]*3,dtype=np.uint8)
                    has=np.array([[(y,int(c)) in target for c in chars] for y in range(3)])
                    emit("caracteres",cells,np.arange(3).reshape(-1,1,1),has,None,[])
            nplaced+=total
            book.add("eventos-graficos",f"fase-{stage:02d}-ciclo-{left:04x}",f"Fase {stage} · ciclo a partir do scroll {left:04X}",
                {"stage":stage,"native_scroll_range":[left,right],"ticks_per_step":ticks,"targets_third_character":targets,
                 "frames":frames,"variants":variants,"tile_occurrences":total},source,role="stage.motion.program",group=str(stage))
    book.finish();print("Nemesis 3",nprograms,"programas de cenário,",nplaced,"posições",flush=True)

if __name__=="__main__":run()

