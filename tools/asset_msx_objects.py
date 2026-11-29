"""Descritores nativos, figuras iniciais de inimigos e componentes de chefe dos cartuchos MSX."""
import sys
from asset_rom import *
from asset_msx_scenes import Reads

def run(game):
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]==game)
    b=AssetBook(row,"objetos")
    sys.path.insert(0,str(ROOT/"vendor"/("msx-"+game)/"tools"))
    rom=Reads(b.raw);rom.reset()
    if game=="gradius":
        import graficos as G
        color=G.PALETA;stage_ids=range(1,13)
        def sprites(stage):
            vr=bytearray(16384);bank=G.banco_de(0x86bb,G.GRAFICOS)
            G.descomprime(rom,vr,bank,0x86bb,0x1800)
            for j in (0,3):
                entry=0x42ad+6*stage+j
                src=G.lee_palabra(rom,0,entry);dest=0x1800+8*G.lee(rom,0,entry+2)
                G.descomprime(rom,vr,G.banco_de(src,G.GRAFICOS),src,dest)
            if stage==5:G.descomprime(rom,vr,bank,0x8fcb,0x1d00)
            return vr
        tb,n,bank,size=0x6ba3,31,1,4;pt=None
    else:
        import bloques as B
        assert B.ROM==b.raw;B.ROM=rom
        if game=="salamander":
            import vram as V,dibuja as D
            color=D.PALETA;stage_ids=range(1,8);sprites=V.sprites_de_la_fase
            tb,n,bank,size=0x6c5d,65,1,7;pt=(1,0x66c1)
        elif game=="gradius2":
            import vram as V,dibuja as D
            color=D.PALETA;stage_ids=range(12);sprites=V.sprites_de_la_fase
            tb,n,bank,size=0x4f45,65,0,7;pt=(0,0x4df3)
        else:
            import sprites as S,nave as N
            color=N.PALETA;stage_ids=range(1,12);sprites=S.de_la_fase
            tb,n,bank,size=0xa489,74,19,7;pt=(1,0x775c)
    contexts={}
    if game=="salamander":
        v14=B.Ventana((1,14,15))
        for stage in stage_ids:
            for table in (0x85d1,0x85df):
                ptr=table+2*stage;addr=v14.w(ptr)
                while v14.w(addr)!=65535:
                    typ=v14(addr+2)&63
                    contexts.setdefault((typ,stage),[]).append(14*8192+(addr&8191))
                    addr+=4
    layouts={}
    for stage in stage_ids:
        rom.reset();vr=sprites(stage);layouts[stage]=(vr,rom.ranges())
    for typ in range(1,n+1):
        addr=tb+size*typ;pos=bank*8192+(addr&8191);d=list(rom[pos:pos+size])
        source=msx_source(bank,addr,size)
        if pt:
            # Despachadores originais indexados por tipo menos um.
            ptr=pt[1]+2*(typ-1)
            off=pt[0]*8192+(ptr&8191);source["init_pointer"]={"file_offset":off,"value":int.from_bytes(rom[off:off+2],"little")}
        if size==7:
            character=bool(d[0]&64);pattern,ink=d[4:6]
            model={"raw":d,"type":typ,"mode":"tiles de fundo" if character else "sprites","sprite_count_field":d[0]&63,
                   "hp_counter":d[1],"collision_extent_y":d[2],"collision_extent_x":d[3],"pattern":pattern,"colour":ink,"character_shape":d[6]}
        else:
            character=bool(d[0]);pattern,ink=d[1:3]
            model={"raw":d,"type":typ,"mode":"tiles de fundo" if character else "sprites","pattern_or_character":pattern,"colour":ink,"counter":d[3]}
        views=[]
        if not character and ink&15:
            by={}
            for stage,(vr,proof) in layouts.items():
                bits=bytes(sprite16(vr,pattern))
                by.setdefault(bits,[]).append(stage)
            for bits,stages in by.items():
                linked=[s for s in stages if (typ,s) in contexts]
                if not any(bits) or not linked and len(stages)!=len(stage_ids):continue
                # O padrão de um tipo sem fase conhecida só é desenhado quando é idêntico em todos os conjuntos.
                s=(linked or stages)[0]
                initial=dict(source,graphics=layouts[s][1],same_pattern_in_stages=stages)
                if linked:initial["spawn_record_offsets"]=[v for sid in linked for v in contexts[(typ,sid)]]
                key=f"tipo-{typ:02x}-padrao-{s:02d}"
                f=b.add("inimigos",key,f"Objeto 0x{typ:02X} · padrão inicial",tms_pose([(0,0,bits,ink)],color),
                        initial,role="entity.initial.pattern",group=f"tipo-{typ:02x}",
                        detail={"scope":"primeiro plano do descritor, antes da inicialização específica","colour":ink&15,"pattern":pattern})
                views.append(f["id"])
        model["initial_pattern_assets"]=views
        b.add("entidades",f"tipo-{typ:02x}",f"Objeto 0x{typ:02X} · ficha do cartucho",model,source,role="entity.descriptor")
    if game=="gradius2":
        import enemigos as E
        for typ,label in [(3,"D.VARRIOR"),(4,"R.DRILL"),(5,"E.SLOW"),(7,"VECTOR")]:
            rom.reset();vr=E.vram_con_capsula(1,typ);img=Image.new("RGB",(16,16))
            E.bloque(img.load(),vr,[0xe9,0xea,0xeb,0xec],2,2,0,0)
            b.add("powerups",f"especial-{typ}",label,img,rom.ranges(),role="pickup.special")
    b.finish()

if __name__=="__main__":run(sys.argv[1])
