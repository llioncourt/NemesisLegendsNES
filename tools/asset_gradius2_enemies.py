"""Inimigos fixos, objetos articulados e dano dos chefes do Gradius 2 de MSX."""
import sys
from collections import defaultdict
import numpy as np
from asset_rom import AssetBook, ROOT, corpus, msx_source
from asset_msx_scenes import Reads
from asset_tile_layers import assemble, tile_image


def run():
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius2")
    book=AssetBook(row,"inimigos-de-cenario")
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius2/tools"))
    import bloques as B, objetos as O, vram as V, dibuja as D
    assert B.ROM==book.raw
    raw=Reads(book.raw)
    raw.reset()
    B.ROM=raw
    v1=B.ventana_de(1)
    v14=B.Ventana((1,14,15))
    v12=B.Ventana((1,2,12))
    v8=B.Ventana((7,8,9))
    v11=B.Ventana((1,2,11))
    family={f[0]:f for f in O.FAMILIAS}
    def emit_variants(category,prefix,label,cells,occurrences,source,role,model):
        by_pixels={}
        for tile_y,instances in sorted(occurrences.items()):
            picture=tile_image(vr,cells,tile_y,D.PALETA)
            key=picture.tobytes()
            if key not in by_pixels:by_pixels[key]=(picture,[],[])
            by_pixels[key][1].append(tile_y)
            by_pixels[key][2].extend(instances)
        for picture,rows,instances in by_pixels.values():
            book.add(category,prefix+f"-r{rows[0]:02d}",label,picture,dict(source,graphics=gsrc),
                     role=role,detail=dict(model,screen_rows=rows,instances=instances,tiles=cells.tolist()))

    for stage in range(D.FASES):
        raw.reset()
        vr=V.de_la_fase(stage)
        gsrc=raw.ranges()
        spawns=defaultdict(lambda:defaultdict(list))
        ptr=v12.w(0xba12+2*stage)
        for i,(typ,x,y,flags,second) in enumerate(O.lista_de_la_fase(stage)):
            addr=ptr+3*i
            assert v12(addr+2)&31==typ
            spawns[typ][y//8].append({"file":msx_source(12,addr,3)["file_offset"],"x":x,"y":y,"parameter":flags,"second_loop":second})
        for typ,occ in spawns.items():
            if typ not in family:continue
            _,w,h,forms,reader=family[typ]
            if isinstance(forms,dict):forms=forms.get(stage,forms["*"])
            for shape in forms:
                raw.reset()
                cells=np.asarray(O.forma(shape,w,h),np.uint8)
                assert cells.shape==(h,w)
                source=dict(raw.ranges(),phase_pointer=msx_source(12,0xba12+2*stage,2),
                            shape_pointer=msx_source(15,0xb661+2*shape,2),selector=reader)
                emit_variants("objetos-de-cenario",f"fase-{stage}-classe-{typ:02x}-forma-{shape:02x}",
                    f"Fase {stage} · objeto {typ:02X} · forma {shape:02X}",cells,occ,source,"enemy.scenery.shape",
                    {"stage":stage,"class":typ,"shape":shape,"scope":"forma da classe com a paleta da fase e os terços de tela das instâncias"})
        mounts=defaultdict(lambda:defaultdict(list))
        ptr=v14.w(0x9554+2*stage)
        while v14.w(ptr)!=0xffff:
            d=v14(ptr+2)
            side=(2 if d&32 else 0)+(0 if d&64 else 1)
            y=d&31
            mounts[side][y].append({"file":msx_source(14,ptr,3)["file_offset"],"scroll_column":v14.w(ptr),"flags":d,"tile_row":y})
            ptr+=3
        for side,occ in mounts.items():
            slot=0x676c+side if stage==6 else 0x66d0+side*12+stage
            for aim in range(4 if stage==6 else 6):
                raw.reset()
                shape=v1(slot)+aim
                addr=v8.w(0x9da5+2*shape)
                cells=np.array([v8(addr+k) for k in range(4)],np.uint8).reshape(2,2)
                state=(("aberta" if aim&1 else "fechada")+(" · nave à direita" if aim&2 else " · nave à esquerda")
                       if stage==6 else "mira "+str(aim))
                emit_variants("inimigos",f"torreta-f{stage}-lado-{side}-mira-{aim}",
                    f"Torreta · fase {stage} · montagem {side} · {state}",cells,occ,
                    dict(raw.ranges(),orientation_reader_cpu=0x65cc,shape_reader_cpu=0x673a if stage==6 else 0x65ee,
                         spawn_lut=msx_source(14,0x9554+2*stage,2)),"enemy.turret.aim",
                    {"stage":stage,"side":side,"aim":aim,"native_shape":shape})

    for record,selector,hp_code in zip(O.JEFES,(0xaa20,0xac88,0xae88,0xad88,0xb0e3),(0xa8d1,0xac3c,0xae4b,0xad45,0xafee)):
        typ,desc,stages=record[:3]
        assert v11(hp_code)==0x3e and v11(selector)==0x3e and v11(selector+2)==1
        hp=v11(hp_code+1)
        assert hp==record[9] and v11(selector+8)==1
        step=v11(selector+10);start=v11(selector+9)
        dy=v11(selector+1)//8;dx=v11(selector+4)//8;corex=dx+v11(selector+3)//8
        for stage in stages:
            raw.reset()
            vr=O.vram_de_jefe(stage,typ)
            gsrc=raw.ranges()
            for broken,shield in [(False,start+i) for i in range(1+hp//step)]+([(True,start)] if typ!=5 else []):
                raw.reset()
                shell=v11(desc+7);core=v11(0xa945) if broken else v11(desc+9)
                selected=[shell,shield,core]
                locations=[(0,0),(dx,dy),(corex,dy)]
                pieces=[(x,y,np.array(O.ficha_de_jefe(k),np.uint8)) for (x,y),k in zip(locations,selected)]
                tiles,origin=assemble(pieces)
                health=list(range((shield-start)*step,min(hp+1,(shield-start+1)*step)))
                key=f"fase-{stage}-chefe-{typ}-"+("nucleo-rompido" if broken else f"barreira-{shield:02x}")
                label=f"Fase {stage} · chefe {typ} · "+("núcleo rompido" if broken else f"barreira {shield:02X}")
                source=dict(raw.ranges(),graphics=gsrc,shape_reader_cpu=0x6816,layer_painter_cpu=0x67ce,
                            health_selector=msx_source(11,selector,11),hp_instruction=msx_source(11,hp_code,2),
                            descriptor=msx_source(11,desc,10))
                book.add("chefes",key,label,tile_image(vr,tiles,8,D.PALETA,True),source,role="boss.damage",
                    detail={"stage":stage,"boss":typ,"shapes":selected,"positions_xy_tiles":locations,
                            "health_counter":health if not broken else [],"broken":broken,
                            "screen_row":8,"scope":"composição de um corpo; o tipo 5 pode ocupar dois slots em alturas independentes"})
    mounts=[a for a in book.items if a["role"]=="enemy.turret.aim" and a["details"]["stage"]!=6]
    assert v1(0x65f4)==0xcd and v1.w(0x65f5)==0x945b and v1(0x6664)==0xcd and v1.w(0x6665)==0x938f
    model={"actor_type":1,"heading_step":v1(0x6604),"maximum_reductions":v1(0x6602),"update_mask":v1(0x6633),
           "stages":sorted({a["details"]["stage"] for a in mounts}),"frame_assets":[a["id"] for a in mounts],
           "condition":"A torreta testa o setor angular da nave, o contador de espera e se outro inimigo já disparou nesta atualização."}
    book.add("ataques","mira-da-torreta","Torreta de cenário · mira na nave e disparo",model,
             {"heading":msx_source(1,0x65ee,54),"update":msx_source(1,0x6624,67),"orientation":msx_source(1,0x65cc,18),
              "calculate_angle":msx_source(2,0x945b,12),"bullet_request":msx_source(1,0x6664,3)},role="enemy.turret.aim-and-fire")
    book.finish()

if __name__=="__main__":run()

