"""Camadas de cenário dos chefes. Leitura dos bancos 7 e 11 do cartucho MSX."""
import sys
import numpy as np
from asset_rom import *
from asset_msx_scenes import Reads


def run():
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="salamander")
    book=AssetBook(row,"camadas-chefes")
    sys.path.insert(0,str(ROOT/"vendor/msx-salamander/tools"))
    import bloques as B,vram as V,dibuja as D
    assert B.ROM==book.raw
    rom=Reads(book.raw);rom.reset();B.ROM=rom
    v7=B.ventana_de(7);v11=B.ventana_de(11)
    colour=np.asarray([tuple(rgb)+(255 if i else 0,) for i,rgb in enumerate(D.PALETA)],np.uint8)

    def shape(sh):
        addr=v7.w(0x6079+sh*2)
        # B71E puts the first byte in C (rows), the second in B (columns).
        # B76C clips C against the lower screen edge, 5047 copies B bytes for each row.
        if sh<4:h=w=2;data=addr
        else:h=v7(addr);w=v7(addr+1);data=addr+2
        seq=[v7(data+j) for j in range(w*h)]
        return addr,np.asarray(seq,np.uint8).reshape(h,w)
    def paint(vram,grid):
        v=np.frombuffer(vram,dtype=np.uint8)
        # Boss graphics are loaded in native screen thirds. Normalize the top of this
        # standalone layer to row zero. Preserve each distinct bank in the manifest.
        y=np.arange(grid.shape[0])[:,None,None]
        offsets=(np.minimum(y//8,2)*0x800+8*grid.astype(int)[:,:,None]+np.arange(8))
        ink=np.unpackbits(v[0x2000+offsets][:,:,:,None],axis=-1)
        pair=v[offsets][:,:,:,None]
        index=np.where(ink,pair>>4,pair&15)
        index=np.where(grid[:,:,None,None]!=0,index,0)
        rgba=colour[index].transpose(0,2,1,3,4).reshape(grid.shape[0]*8,grid.shape[1]*8,4)
        return Image.fromarray(rgba)
    geometry={}
    for sh in range(38):
        rom.reset();addr,grid=shape(sh)
        result=book.add("formas-chefes",f"forma-{sh:02x}",f"Peça 0x{sh:02X} · matriz de caracteres",
                        {"width":grid.shape[1],"height":grid.shape[0],"tiles":grid.tolist()},rom.ranges(),role="boss.tilemap")
        geometry[sh]=result["id"]

    v1=B.ventana_de(1);v2=B.ventana_de(2)
    # These instructions choose the encounter in each stage. The descriptor has a
    # separate drawing mode at EC80. Graphics loading indexes E640, not EC80.
    records=((1,0x8591),(2,0x85b1),(3,0x85c5),(3,0x85ce),(4,0x8622),(5,0x8632),(6,0x86a5),(6,0x86af))
    for stage,selector in records:
        rom.reset()
        assert v2(selector)==0x2e,(stage,hex(selector),v2(selector))
        boss=v2(selector+1)
        program=v1.w(0x6e89+2*(boss-1))
        entry=v11.w(program+10+(4 if boss in (4,7) else 0))
        for ins in range(entry,entry+28):
            if v11(ins)==0x21 and bytes(v11(ins+3+j) for j in range(3))==bytes([0xcd,0xc6,0xa7]):break
        else:raise ValueError((boss,hex(program),hex(entry)))
        descriptor=v11.w(ins+1);mode=v11(descriptor)
        vr=bytearray(V.tramos(stage)[-1][1]);V.del_jefe(stage,boss,vr)
        primary=v11(descriptor+7);addr,grid=shape(primary)
        native=[primary];pieces=[(0,0,grid)]
        if mode in (4,7,8):
            # 4FEA copies the left half directly, then draws its reflected partner
            # with the second bank of tiles. The center column is shared for 4 and 7.
            lookup,start={4:(0xad00,0xad05),7:(0xaf69,0xaf6e),8:(0xaeed,0xaef2)}[mode]
            colour_bank=v11(lookup);last=v11(start)
            n=last+1-grid.shape[1]
            assert n==grid.shape[1]-(mode!=8)
            mirror=(((grid[:,:n][:,::-1].astype(int)+colour_bank)&255))
            mirror[mirror<0x31]=0
            pieces.append((grid.shape[1],0,mirror))
        if mode==3:
            # B419, B4FC. Three structures have the same Y. Each is anchored
            # to the X fetched from the initial record or the two word operands.
            x0=v11.w(descriptor+5);anchors=[x0,v11.w(0xb424),v11.w(0xb42a)]
            for i in range(1,3):
                sh=v11(0xb461+i);native.append(sh)
                pieces.append(((anchors[i]-x0)//8,0,shape(sh)[1]))
        if mode==6:
            # B6D0 selects five structures in the entry state, B27D spaces them
            # 0x40 pixels apart. A sixth piece is activated later.
            for i in range(1,5):
                sh=v11(0xb1bb+i);native.append(sh)
                pieces.append((0,i*v11.w(0xb288)//8,shape(sh)[1]))
        height=max(y+m.shape[0] for x,y,m in pieces);width=max(x+m.shape[1] for x,y,m in pieces)
        layout=np.zeros((height,width),np.uint8)
        for x,y,m in pieces:layout[y:y+m.shape[0],x:x+m.shape[1]]=m
        used=np.unique(layout[layout!=0])
        differing=[]
        for tile in used:
            a=8*int(tile)
            if any(vr[t+a:t+a+8]!=vr[a:a+8] or vr[0x2000+t+a:0x2008+t+a]!=vr[0x2000+a:0x2008+a] for t in (0x800,0x1000)):
                differing.append(int(tile))
        src={**rom.ranges(),"encounter_selector_cpu":selector,"dispatch_cpu":program,"drawing_mode":mode,"descriptor_cpu":descriptor,"descriptor_file":11*8192+(descriptor&8191),
             "shape_ids":[geometry[i] for i in native],"first_shape_cpu":addr}
        key=f"fase-{stage}-chefe-{boss}-corpo"
        detail={"stage":stage,"boss":boss,"pieces_xy_tiles":[[x,y] for x,y,_ in pieces],
                "different_by_screen_third":differing,"scope":"camada de cenário; componentes móveis de sprite separados"}
        book.add("chefes",key,f"Fase {stage} · chefe {boss} · corpo de cenário",paint(vr,layout),src,role="boss.background",detail=detail)
        book.add("mapas-chefes",key,f"Fase {stage} · chefe {boss} · grade montada",layout.tolist(),src,role="boss.layout",detail=detail)
        if boss==1:
            frames=[]
            for j in range(4):
                idx=v11(0xb564+j);_,g=shape(idx);frames.append(paint(vr,g))
            stream=io.BytesIO();frames[0].save(stream,"PNG",save_all=True,append_images=frames[1:],duration=4*1000/60,loop=0)
            book.add("animacoes","chefe-1-peca-final", "Fase 1 · peça animada do chefe",stream.getvalue(),
                     {**rom.ranges(),"sequence_cpu":0xb564},extension="png",role="boss.animation",
                     detail={"piece_ids":[v11(0xb564+j) for j in range(4)],"frames_game_ticks":4})
    rom.reset();v12=B.ventana_de(12);v0=B.ventana_de(0)
    # Salamander calls the other cartridge for the seventh stage. Record both ROMs.
    donor=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius2")
    from pathlib import Path
    assert sha(Path(V.VECINO).read_bytes())==donor["sha256"]
    borrowed=[]
    for i in range(20):
        slot=0x5bfe+3*i
        borrowed.append([7*8192+v0.w(slot+1)-0x6000,v0(slot)])
    vr=bytearray(V.tramos(7)[-1][1]);core=[]
    for name,label,operand in (("integro","íntegro",0xa02e),("quebrado","quebrado",0xa040)):
        addr=v12.w(operand)
        grid=np.array([v12(addr+i) for i in range(4)],np.uint8).reshape(2,2)
        animation_frame=paint(vr,grid);core.append(animation_frame)
        src={**rom.ranges(),"shape_file":12*8192+(addr&8191),"layout_destinations":[v12.w(0xa031),v12.w(0xa038)],
             "secondary_rom":{"id":donor["id"],"sha256":donor["sha256"],"ranges_offset_length":borrowed}}
        book.add("chefes","fase-7-nucleo-"+name,"Fase 7 · núcleo "+label,animation_frame,src,
                 role="boss.core",detail={"tiles":grid.tolist(),"condition":"parte fixa da arena secreta"})
    blink=io.BytesIO();core[0].save(blink,"PNG",save_all=True,append_images=[core[1]],duration=4*1000/60,loop=0)
    book.add("animacoes","fase-7-nucleo-piscando","Fase 7 · núcleo com pouca energia",blink.getvalue(),
             {**src,"health_test_file":12*8192+(0xa055&8191),"blink_bit_test_file":12*8192+(0xa05f&8191)},extension="png",
             role="boss.animation",detail={"condition":"energia abaixo de 0x20; alterna no bit 2 do contador"})
    book.finish()

if __name__=="__main__":run()

