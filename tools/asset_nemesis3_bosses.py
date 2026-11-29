"""Formas, posições, paletas e montagens dos chefes de Nemesis 3 lidas do cartucho."""
import sys
import numpy as np
from asset_rom import AssetBook, ROOT, corpus, msx_source, signed
from asset_msx_scenes import Reads
from asset_tile_layers import assemble, tile_image
from asset_animations import animate


def shapes(v, table, flags):
    count=(flags-table)//2
    addresses=[v.w(table+2*i) for i in range(count)]
    for i,addr in enumerate(addresses):
        packed=bool(v(flags+i//8)&(128>>(i%8)))
        if packed:
            out=bytearray(1024);written=bytearray(1024);cursor=0
            ptr=addr
            while v(ptr):
                n=v(ptr);ptr+=1
                if n==128:
                    cursor=v.w(ptr)-0xca00;ptr+=2
                    assert 0<=cursor<len(out)
                    continue
                if n<128:
                    block=bytes([v(ptr)])*n;ptr+=1
                else:
                    block=bytes(v(ptr+j) for j in range(n-128));ptr+=n-128
                assert cursor+len(block)<=1024
                out[cursor:cursor+len(block)]=block
                written[cursor:cursor+len(block)]=b"\1"*len(block)
                cursor+=len(block)
            required=2+out[0]*out[1]
            assert required<=1024 and all(written[:required]),(i,required,cursor)
            end=ptr+1
        else:
            required=2+v(addr)*v(addr+1)
            out=bytes(v(addr+k) for k in range(required));end=addr+required
        assert out[0] and out[1] and end<=0xc000,(i,addr,end)
        yield i,addr,end,packed,(list(out[required:cursor]) if packed else []),np.array(list(out[2:required]),np.uint8).reshape(out[0],out[1])


def run():
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="nemesis3")
    book=AssetBook(row,"chefes-do-cartucho")
    sys.path.insert(0,str(ROOT/"vendor/msx-nemesis3/tools"))
    import bloques as B,vram as V,dibuja as D
    assert B.ROM==book.raw
    rom=Reads(book.raw);rom.reset();B.ROM=rom
    v=B.Ventana((1,4,5));v6=B.Ventana((1,6,7));v20=B.Ventana((20,21,22));v16=B.Ventana(V.R16)
    table=v.w(0x7e20);flags=v.w(0x7de2)
    geometries={};models={}
    for i,adr,end,packed,tail,grid in shapes(v6,table,flags):
        shape_source={"pointer":msx_source(6,table+2*i,2),"flag_byte":msx_source(6,flags+i//8,1),
                      "data":msx_source(v6.banco(adr),adr,end-adr),"decoder_cpu":0x55ad if packed else 0x7df9}
        item=book.add("formas-chefes",f"matriz-{i:02x}",f"Forma de chefe {i:02X} · matriz de tiles",
                      {"rows":grid.shape[0],"columns":grid.shape[1],"tiles":grid.tolist(),"packed":packed,"decoded_tail":tail},shape_source,role="boss.tilemap")
        geometries[i]=grid;models[i]=item["id"]
    assert len(models)==214

    encounters=[(stage,0x6111+stage) for stage in (1,2,5,6,7,8)]
    encounters += [(4,0x6243+j) for j in range(4)]+[(9,0x6192),(10,0x61b2),(10,0x61be),(11,0x61d4)]
    init_pointers={1:0xa10c,3:0xa2fa,4:0xa40a,6:0xa527,7:0xa737,8:0xb293,9:0xb01c,11:0xaa46,12:0xac8d,
                   13:0xaf22,15:0xb58d,16:0xbd9f,17:0xb767}
    def xy_table(table,idx):
        return signed(v(table+2*idx+1)),signed(v(table+2*idx))
    for stage,selector in encounters:
        rom.reset()
        boss=v(selector)
        dispatch=v.w(0x9d9e+2*(boss-1))
        if boss==14:descriptor=v.w(v.w(0xbb22))
        else:
            ins=init_pointers[boss]
            assert v(ins)==0x21 and 0<=ins-dispatch<0x40
            descriptor=v.w(ins+1)
        ids=[v(descriptor+j) for j in (7,8,9)]
        base_y=v(descriptor+3)
        _,stage_vram=V.tramos(stage)[-1]
        vr=bytearray(stage_vram)
        def load_graphics(addr):
            V.lista_graficos(vr,(20,21,22),v20.w(addr))
            V.copias(vr,v20,v20.w(addr+2))
        if boss!=13:load_graphics(v20.w(0x6b1f+2*boss))
        colours=[(0,0,0)]*16
        def pal_at(addr):
            while v16(addr)!=255:
                index,rb,g=(v16(addr+j) for j in range(3))
                scale=lambda value:(value*255+3)//7
                colours[index]=tuple(scale(n) for n in ((rb>>4)&7,g&7,rb&7))
                addr+=3
        pal_at(v.w(0x571c))
        if boss!=13:pal_at(v16.w(0x69cc+2*boss))
        gsrc=rom.ranges()
        origin_y=base_y//8
        src={"encounter":msx_source(1,selector,1),"boss_dispatch":msx_source(4,0x9d9e+2*(boss-1),2),
             "initial_descriptor":msx_source(5,descriptor,10),"graphics":gsrc,"draw_cpu":0x7d6f}
        palette_id=book.add("paletas",f"chefe-{boss:02x}-msx2",f"Chefe {boss:02X} · paleta de MSX2",
                            colours,src,role="boss.palette")["id"]
        prefix=f"fase-{stage:02d}-chefe-{boss:02x}"
        def pose(key,label,layers,code=(),category="chefes",scope="camadas de caracteres do chefe, isoladas do fundo"):
            live=[(k,x,y) for k,x,y in layers if k!=255]
            assert live
            cells,anchor=assemble([(x//8,y//8,geometries[k]) for k,x,y in live],0 if boss==7 else None)
            detail={"stage":stage,"boss":boss,"origin":[anchor[0]*8,anchor[1]*8],"row_in_screen":origin_y+anchor[1],
                    "layers_shape_x_y":live,"scope":scope}
            source=dict(src,shape_ids=[models[k] for k,x,y in live],
                        selectors=[msx_source(5,a,n) for a,n in code],palette_msx2=palette_id)
            pictures={}
            for hw,palette in (("msx1",D.PALETA),("msx2",colours)):
                pictures[hw]=book.add(category,prefix+"-"+key+"-"+hw,f"Fase {stage} · chefe {boss:02X} · {label} · {hw.upper()}",
                     tile_image(vr,cells,origin_y+anchor[1],palette,True),source,role="boss.assembly",detail=dict(detail,hardware=hw))
            return pictures
        def cycle(key,label,frames,ticks,reader):
            for hw in ("msx1","msx2"):
                seq=[f[hw] for f in frames]
                png,origin=animate(seq,round(1000*ticks/60),True)
                book.add("animacoes",prefix+"-"+key+"-"+hw,label+" · "+hw.upper(),png,
                    dict(src,selector=msx_source(5,reader,4),frame_assets=[s["id"] for s in seq]),
                    extension="png",role="boss.cycle",detail={"origin":origin,"ticks_per_pose":ticks,"reference_hz":60,"frames":len(seq)})
        def primary(shape):return [(shape,0,0)]
        if boss in (1,3,4,15,17):
            site={1:0xa158,3:0xa34a,4:0xa46b,15:0xb5d4,17:0xb7fb}[boss]
            assert v(site)==0x3e and v(site+2)==1
            dy,dx,cx=v(site+1),v(site+4),v(site+3)
            scale=0xb815 if boss==17 else site+8
            assert v(scale)==1
            hp_ins={1:0xa10f,3:0xa2f8,4:0xa40d,15:0xb590,17:0xb76a}[boss]
            assert v(hp_ins)==0x3e
            max_hp=v(hp_ins+1);f0,step=v(scale+1),v(scale+2)
            for n in range(max_hp//step+1):
                layers=primary(ids[0])+[(f0+n,dx,dy),(ids[2],cx,dy-(v.w(0xb80a) if boss==17 else 0))]
                if boss==17:
                    # Cada tupla é (instrução de forma, origem X, origem Y).
                    xx=v(0xb87d);xx2=v(0xb889);yy=v.w(0xb828)
                    positions=[(xx,yy),(xx2,yy+v(0xb832)),(256,v(0xb83e)),(256,v(0xb84a)),(256,v(0xb856)),
                               (256,v(0xb862)),(256,v(0xb862)+v(0xb86b))]
                    for ins,(x,y) in zip((0xb78a,0xb78e,0xb792,0xb79a,0xb79e,0xb7a2,0xb7aa),positions):
                        assert v(ins)==0xdd and v(ins+1)==0x36
                        layers.append((v(ins+3),x,y))
                pose("barreira-"+str(n),"barreira "+str(n),layers,[(site,8),(scale,3),(hp_ins,2)]+([(0xb77e,56),(0xb81e,152)] if boss==17 else []))
        elif boss==6:
            for ix,site in enumerate((0xa617,0xa61c)):
                front,back=v(site+2),v(site+1)
                weak=v(0xa633)
                for light in (False,True):
                    state=primary(front)+[(weak if light else 255,0,0),(back,v.w(0xa651),signed(v(0xa644)))]
                    pose(f"abertura-{ix}-luz-{int(light)}",f"abertura {ix} · indicador {int(light)}",state,[(0xa615,17),(0xa629,20),(0xa63d,27)])
        elif boss==7:
            # Os dois contadores começam juntos e recebem o mesmo número de atualizações.
            count=v(0xa8b4);tick=v(0xa8ae);head=ids[0]
            frames=[]
            for j in range(count):
                legs=[v(0xa891)+j,v(0xa899)+j]
                layers=primary(head)+[(k,*xy_table(v.w(0xa863),k)) for k in legs]
                frames.append(pose(f"passo-{j:02d}",f"passada {j+1}",layers,[(0xa84a,46),(0xa890,46)]))
            cycle("marcha","Chefe da fase 2 · ciclo das duas pernas",frames,tick,0xa8a7)
            for j in sorted({v(0xa902+k) for k in range(13)}-{head}):
                pose(f"cabeca-{j:02x}",f"direção da cabeça {j:02X}",primary(j)+[(k,*xy_table(0xa967,k)) for k in ids[1:]],
                    [(0xa8be,17),(0xa902,13)])
        elif boss==8:
            first=ids[0];damaged=v(0xb2ec)
            for k in (first,first+1,damaged,damaged+1):
                pose(f"corpo-{k:02x}",f"casco {k:02X}",primary(k),[(0xb2db,22),(0xb35f,3),(0xb374,3)])
        elif boss==9:
            count=v(0xb08c);first=ids[0]
            for j in range(count+1):
                pose(f"abertura-{j}","abertura "+str(j),primary(first+j),[(0xb089,8),(0xb0ad,14)])
        elif boss==11:
            y2=v(0xab06)
            sequence=[];i=0
            while v(0xabee+i)!=255:
                sequence.append(v(0xabee+i));i+=1
            for hand in range(2):
                load_graphics(v.w(0x517a if hand==0 else 0x517f))
                local=rom.ranges()
                src["hand_graphics"]=local
                frames={}
                for step in sorted(set(sequence)):
                    parts=primary(ids[0])+[(v(0xabe9),0,y2)]
                    if step:
                        shape=v(0xab82+step-1)+hand*v(0xab63)
                        positions=v.w(0xabc3 if not hand else 0xabc8)
                        stride=v(0xab9a)
                        for block in range(4):
                            parts.append((shape+v(0xab6e)*block,*xy_table(positions,step-1+block*stride)))
                    frames[step]=pose(f"braco-{hand}-passo-{step}",f"braço {hand+1} · extensão {step}",parts,[(0xab4c,60),(0xab88,74),(0xabe9,5)])
                # As duas mãos são alternadas ao atingir o terminador, em um ciclo único.
                if hand==0:full=[frames[j] for j in sequence]
                else:full.extend(frames[j] for j in sequence)
            cycle("bracos","Chefe da fase 4 · extensão e recolhimento alternados dos braços",full,v(0xab29),0xab22)
        elif boss==12:
            for shape in range(v(0xacdd),v(0xad4e)+1):
                for hurt in (False,True):
                    extra=v(v.w(0xacdf)+shape-v(0xacdd)) if hurt else 255
                    pose(f"mira-{shape:02x}-dano-{int(hurt)}",f"mira {shape:02X} · dano {int(hurt)}",primary(shape)+[(extra,v(0xacff),v.w(0xacef))],
                         [(0xacd3,53),(0xad2e,33)])
        elif boss==13:
            for k in range(v(0xaff4),v(0xaff2)):
                pose(f"rotacao-{k:02x}",f"rotação {k:02X}",primary(k),[(0xafe4,27)])
        elif boss==14:
            for j in range(8):
                layers=[]
                for slot in range(3):
                    desc=v.w(v.w(0xbb22)+2*slot)
                    x=v.w(desc+5)-v.w(descriptor+5)
                    y=v.w(desc+3)-v.w(descriptor+3)
                    body=v(desc+7);hand=v(0xbd61+j)
                    layers.extend([(body,x,y),(hand,x+v.w(0xbcff),y),(hand+1,x+v.w(0xbcff)+v.w(0xbd09),y)])
                label="formação inicial" if j==0 else f"três unidades · detalhe da pose {j}"
                scope=("três unidades em suas posições iniciais" if j==0 else
                       "prancha das três unidades na mesma pose para inspeção. Cada unidade tem seu próprio contador de movimento")
                pose(f"formacao-{j}",label,layers,[(0xbb1e,15),(0xbd32,55),(0xbcf1,32)],
                     category="formacoes-chefes",scope=scope)
        elif boss==16:
            for top in (ids[0],v(0xbdf7),v(0xbe0a)):
                for bottom in (ids[1],v(0xbe2d)):
                    pose(f"dupla-{top:02x}-{bottom:02x}",f"peça superior {top:02X} · inferior {bottom:02X}",
                         primary(top)+[(bottom,v.w(0xbdbc)-v.w(descriptor+5),v.w(0xbdb6)-v.w(descriptor+3))],
                         [(0xbdb5,12),(0xbdec,52),(0xbe20,46)])
    book.finish()

if __name__=="__main__":run()

