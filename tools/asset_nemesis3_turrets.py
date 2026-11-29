"""As aparições do banco 6 de Nemesis 3, a escolha da mira, a transformação e os projéteis."""
import sys
import numpy as np
from asset_rom import AssetBook,ROOT,corpus,msx_source,sprite16,tms_pose,signed,read
from asset_animations import animate
from asset_tile_layers import tile_image
from asset_msx_scenes import Reads


def run():
    row=next(r for r in corpus() if r["game"]=="nemesis3")
    book=AssetBook(row,"torretas")
    sys.path.insert(0,str(ROOT/"vendor/msx-nemesis3/tools"))
    import bloques as B,vram as V,dibuja as D,sprites as S
    assert B.ROM==book.raw
    rom=Reads(book.raw);rom.reset();B.ROM=rom
    code=B.Ventana((1,2,3));v6=B.Ventana((1,6,7));v8=B.Ventana((1,2,8));v19=B.Ventana((1,2,19))
    v7=B.Ventana((1,2,7))
    def data(v,a,n):return bytes(v(a+i) for i in range(n))
    assert code.w(0x7122)==0x8000 and code.w(0x7152)==0x7157
    assert code.w(0x79fb)==0xbd4c and code.w(0x90cd)==0x9185
    assert data(code,0xb35a,9)==bytes.fromhex("06 02 d6 2a d8 10 fb c9 dd")
    assert data(code,0x85b5,6)==bytes.fromhex("36 58 2c 36 09 c9")
    amount=0
    for stage in range(1,12):
        act=code(0x7157+stage);ptr=0x8000+(stage-1)*2;addr=v6.w(ptr)
        natives=[]
        while v6.w(addr)!=65535:
            flags=v6(addr+2)
            natives.append({"scroll":v6.w(addr),"row":flags&31,"flags":flags,"file_offset":msx_source(6,addr,3)["file_offset"]})
            addr+=3
        if not natives:continue
        amount+=len(natives)
        assert act in (0x0d,0x28,0x2f)
        native_source={"selector":msx_source(1,0x7157+stage,1),"appearance_table":msx_source(6,ptr,2),
                       "appearance_data":msx_source(6,v6.w(ptr),3*len(natives)+2),"spawn_reader":msx_source(1,0x711b,0x714a-0x711b),
                       "init_pointer":msx_source(1,0x775c+2*(act-1),2),"descriptor":msx_source(19,0xa489+7*act,7)}
        rom.reset();banks=V.tramos(stage);bank_reads=rom.ranges()
        rom.reset();vr=S.de_la_fase(stage);sprite_reads=rom.ranges()
        basecolour=read(book.root/"index-cenario-animado.json")["assets"]
        colour_asset=next(a for a in basecolour if a["role"]=="stage.palette.schedule" and a["group"]==str(stage))
        palette=read(ROOT/colour_asset["file"]);assert not palette["cycle_writes"]
        def to_rgb(rgb):return [(v*255+3)//7 for v in rgb]
        palettes={"msx1":D.PALETA,"msx2":list(map(to_rgb,palette["initial_rgb333"]))}
        def attributes(pat,col,instructions,*,update=None):
            bit=sprite16(vr,pat)
            if update:
                pos,buf=update;bit=bytearray(bit);bit[pos:pos+len(buf)]=buf
            assert any(bit)
            ctx={"stage":stage,"pattern":pat,"colour":col,"origin":[0,0],"bytes_written_to_sprite":list(update[1]) if update else [],
                 "offset_within_sprite":update[0] if update else None}
            out={}
            for hw,inks in palettes.items():
                key=(hw,pat,col,bytes(bit))
                if key not in patterns:
                    slug=f"torreta-{stage:02d}-sprite-{pat:02x}-cor-{col:02x}"+("-"+bytes(update[1]).hex() if update else "")+"-"+hw
                    patterns[key]=book.add("tiros" if act!=0x2f or update else "inimigos",slug,
                        ("Disparo" if act!=0x2f or update else "Objeto antes da transformação")+f" · padrão {pat:02X} · {hw.upper()}",
                        tms_pose([(0,0,bit,col)],inks),dict(native_source,selectors=instructions,graphics=sprite_reads,stage_palette=colour_asset["id"]),
                        role="enemy.turret.shot" if act!=0x2f or update else "enemy.turret.shell",detail=dict(ctx,hardware=hw))["id"]
                out[hw]=patterns[key]
            return out
        # As cores de cada fase podem divergir, mesmo quando os índices de cor são iguais.
        patterns={}
        ink1=v19(0xa489+7+5)
        firing={};shell={}
        if act==0x28:
            assert code.w(0x96a4)==0x96ef and data(code,0x96a0,3)==bytes.fromhex("01 06 03")
            for color in (ink1,code(0x774d)):
                firing[color]=[attributes(code(0x96ef+i),color,[msx_source(2,0x9665,34),msx_source(2,0x96a0,9),msx_source(2,0x96ef+i,1),msx_source(19,0xa490,7)]) for i in range(6)]
        else:
            shot=code(0x85b6);color=code(0x85b9)
            assert code.w(0x8338)==0x1ac1 and code.w(0x834d)==0xbd5b
            dest=code.w(0x8338)-0x1800-8*shot
            firing[color]=[attributes(shot,color,[msx_source(2,0x855e,93),msx_source(2,0x8331,41),msx_source(7,0xbd5b+3*i,3)],
                           update=(dest,data(v7,0xbd5b+3*i,3))) for i in range(4)]
        if act==0x2f:
            for color in (v19(0xa489+7*act+5),code(0x774d)):
                shell[color]=[attributes(code(a),color,[msx_source(3,0xb291,0xb2e1-0xb291),msx_source(19,0xa489+7*act,7)]) for a in (0xb2bc,0xb2c0)]
        objs={a["id"]:a for a in book.items}
        def cycle(seq,rate,label,slug):
            result={}
            for hw in palettes:
                fr=[objs[f[hw]] for f in seq];png,origin=animate(fr,[round((i+1)*1000*rate/60)-round(i*1000*rate/60) for i in range(len(fr))],True)
                result[hw]=book.add("animacoes",f"torreta-{stage:02d}-{slug}-{hw}",label+" · "+hw.upper(),png,
                    dict(native_source,frame_assets=[a["id"] for a in fr]),extension="png",role="enemy.turret.cycle",
                    detail={"stage":stage,"frames":len(fr),"ticks_per_frame":[rate]*len(fr),"rate_hz":60,"origin":origin,"hardware":hw})["id"]
            return result
        shot_cycles={k:cycle(seq,4 if act==0x28 else 8,"Projétil da torreta",f"disparo-{k:02x}") for k,seq in firing.items()}
        shells={k:cycle(seq,2,"Objeto que se abre e cria a torreta",f"aparece-{k:02x}") for k,seq in shell.items()}
        shapes={}
        for m in natives:
            f=m["flags"];side=(2 if f&32 else 0)+(0 if f&64 else 1)
            y=m["row"];scroll=m["scroll"];load,base=max((j,data) for j,data in banks if j<=scroll)
            def shape(num,rows,row0,extra):
                assert 0<=row0<23
                point=v8.w(0xbd4c+2*num)
                tiles=np.array(list(data(v8,point,rows*2)),dtype=np.uint8).reshape(rows,2)
                # Nenhum dos caracteres usados nestas posições recebe escritas do programa de cenário ativo.
                motion=V.animacion(stage,scroll) or []
                assert not any(int(c) in tiles and any(flag&(4>>((row0+k)//8)) and c in tiles[k] for k in range(rows))
                               for step in motion for c,flag,buf in step)
                refs=extra+[msx_source(8,0xbd4c+2*num,2),msx_source(8,point,2*rows)]
                result={}
                for hw,colors in palettes.items():
                    picture=tile_image(base,tiles,row0,colors)
                    # Um tile preto pode pertencer ao desenho. O alfa conserva exatamente a cor 0 da VRAM.
                    key=(num,rows,hw,picture.tobytes())
                    if key not in shapes:
                        ident=f"torreta-f{stage:02d}-b{load:03x}-linha{row0:02d}-forma{num:02x}-h{rows}-{hw}"
                        entry=book.add("inimigos",ident,
                            f"Torreta · fase {stage} · forma {num:02X} · linha {row0} · {hw.upper()}",picture,
                            dict(native_source,selectors=refs,stage_palette=colour_asset["id"],graphics=bank_reads,chr_change_scroll=load),
                            role="enemy.turret.placement",detail={"stage":stage,"shape":num,"rows":rows,"columns":2,
                            "screen_row":row0,"origin":[0,0],"tiles":tiles.tolist(),"hardware":hw,"contexts":[]})
                        shapes[key]=entry
                    ctx=[load,row0]
                    if ctx not in shapes[key]["details"]["contexts"]:shapes[key]["details"]["contexts"].append(ctx)
                    result[hw]=shapes[key]["id"]
                return result
            extra=[msx_source(2,0x90ab,47),msx_source(3,0xb348,26),msx_source(2,0x9185+4*stage+side,1)]
            m.update(side=side,actor=act)
            if act==0x2f:
                ink=code(0x774d) if f&64 else v19(0xa489+7*act+5)
                m["immediate_transform"]=bool(f&128)
                m["delay_before_rising_ticks"]=code(0xb313) if f&128 else code(0xb2e8)
                if not f&128:m["shell_wait_and_blink_ticks"]=[code(0xb294),code(0xb2ad)]
                if not f&128:m["shell_animation"]=shells[ink]
                initial=code(0xb30c+side)
                m["emerging"]=shape(initial,1,y,[msx_source(3,0xb2e1,0x63),msx_source(3,0xb30c+side,1)])
                start=initial if side<2 else (code(0xb33f) if initial==0x3c else code(0xb343))
                if side<2:y-=1
                m["raised"]=shape(start,2,y,[msx_source(3,0xb315,0x33)])
            base_shape=code(0x9185+4*stage+side)
            m["aim"]=[shape(base_shape+i,2,y,extra) for i in range(3)]
            if act==0x28:
                delta=code(0x9613)
                m["firing"]=[shape(base_shape+i+delta,2,y,extra+[msx_source(2,0x960f,12)]) for i in range(3)]
                # A rotina alterna o lado pelo bit 1 e lê a origem de cada tiro como [dy,dx].
                m["muzzles_xy"]=[[signed(code(0x9688+2*(2*i+int(side>=2)))),signed(code(0x9687+2*(2*i+int(side>=2))))] for i in range(3)]
                m["shot_colours_in_burst"]=[code(0x774d),code(0x774d),ink1]
            else:m["shot_relative_xy"]=[0,8]
        summary={"stage":stage,"actor":act,"entries":natives,"aim_threshold":code(0xb35d),"aim_units_in_half_turn":128,
                 "shots":shot_cycles,"shot_frames":firing,"shell_frames":shell,"shells":shells,
                 "appearance_x_pixels":code(0x7111),"pose_context":"banco no scroll da entrada, linha do objeto no mapa"}
        book.add("ondas",f"torretas-fase-{stage:02d}",f"Fase {stage} · posições, mira e disparos das torretas",
                 summary,native_source,role="enemy.turret.schedule",group=str(stage),detail={"stage":stage,"actor":act,"entries":len(natives)})
    book.finish();print(amount,"aparições do banco 6",flush=True)
if __name__=="__main__":run()

