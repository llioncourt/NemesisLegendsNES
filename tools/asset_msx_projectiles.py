"""Disparos montados dos tiles ou sprites ativos. O HUD conserva as letras desenhadas no cartucho."""
import io
import sys
from asset_rom import AssetBook, ROOT, corpus, Image, msx_source, sprite16, tms_pose
from asset_msx_scenes import Reads


def render_tile(pattern, colours, palette):
    img = Image.new("RGBA",(8,8))
    ink = img.load()
    for y, line in enumerate(pattern):
        for x in range(8):
            c = (colours[y] >> 4) if (line & (128 >> x)) else (colours[y] & 15)
            if c:
                ink[x,y] = (*palette[c],255)
    return img


def growth(book, key, label, cell, axis, maximum, increment, source):
    lengths = [*range(increment,maximum,increment),maximum]
    frames = []
    for length in lengths:
        pic = Image.new("RGBA",(maximum*cell.width,cell.height) if axis=="horizontal" else (cell.width,maximum*cell.height))
        for j in range(length):
            pic.paste(cell, (j*cell.width,0) if axis=="horizontal" else (0,(maximum-j-1)*cell.height))
        frames.append(pic)
    out = io.BytesIO()
    frames[0].save(out,"PNG",save_all=True,append_images=frames[1:],duration=1000/60,loop=1,disposal=0,blend=0)
    book.add("animacoes",key,label,out.getvalue(),source,role="player.laser.growth",extension="png",
             detail={"axis":axis,"tiles_per_update":increment,"lengths_in_tiles":lengths,"display_hz":60,
                     "condition":"fase de crescimento sem tocar em obstáculo ou borda; alinhamento de dois pixels igual a zero"})


def run(game):
    row = next(r for r in corpus() if r["platform"]=="MSX" and r["game"]==game)
    book = AssetBook(row,"disparos")
    sys.path.insert(0,str(ROOT/"vendor"/("msx-"+game)/"tools"))
    import bloques as B, vram as V
    from dibuja import PALETA
    assert bytes(B.ROM)==book.raw
    traced = Reads(book.raw)
    B.ROM=traced
    def read_byte(bank,addr):
        return book.raw[8192*bank+(addr&8191)]
    def seq(bank,addr,count):
        start=8192*bank+(addr&8191)
        return book.raw[start:start+count]
    def tiles(vr,pc,number=0):
        offset=8*pc+number*0x800
        return render_tile(vr[0x2000+offset:0x2008+offset],vr[offset:offset+8],PALETA)

    if game=="gradius2":
        bank=3
        traced.reset()
        vr=V.de_la_fase(1)
        packed=traced.ranges()
        for kind,at,writer in (("tiro",0xacc1,0xa23f),("laser",0xad5e,0xa24a)):
            start=read_byte(bank,at+1)
            assert read_byte(bank,at)==0x16
            for i in range(4):
                im=tiles(vr,start+i)
                assert len(set(im.getdata()))>1
                src={**packed,"type_operand":msx_source(bank,at,2),"align_y":msx_source(bank,0xb233,10),
                     "tile_writer":msx_source(11,writer,11),"tile":start+i}
                book.add("tiros",f"{kind}-horizontal-{2*i}",("Tiro frontal" if kind=="tiro" else "Laser")+f" · alinhamento {2*i} px",
                         im,src,role="player.shot" if kind=="tiro" else "player.laser.segment")
                if kind=="laser" and i==0:
                    for level,addr in enumerate((0xad73,0xad77),1):
                        growth(book,f"laser-nivel-{level}",f"Laser · expansão do nível {level}",im,"horizontal",
                               read_byte(bank,addr+1),read_byte(bank,0xae32),{**src,"limit":msx_source(bank,addr,2),
                               "increment":msx_source(bank,0xae31,12)})
        sprite_view=V.sprites_de_la_fase(1)
        pattern,colour=read_byte(bank,0xad0d),read_byte(bank,0xad10)
        img=tms_pose([(0,0,sprite16(sprite_view,pattern),colour)],PALETA)
        assert img.getbbox()
        book.add("tiros","double-subida","Double · disparo diagonal ascendente",img,
                 {**traced.ranges(),"pattern_colour":msx_source(bank,0xad0c,5),"motion":msx_source(bank,0xad1f,23)},
                 role="player.double",detail={"pattern":pattern,"colour":colour,"stage_graphics":1})
    elif game=="salamander":
        bank=3
        # As duas listas de p07:6C8E/6C95 escolhem o aspecto pelo eixo da fase.
        for axis,load in (("horizontal",0x6c8e),("vertical",0x6c95)):
            traced.reset()
            v=B.Ventana((7,8,9))
            vr=bytearray(16384)
            V.lista_caracteres(vr,v,0x6c63)
            V.lista_caracteres(vr,v,load)
            packed=traced.ranges()
            for kind,reader in (("tiro",0xa9c8),("laser",0xaa2b if axis=="horizontal" else 0xaa57)):
                assert read_byte(bank,reader)==0x0e
                cell_id=read_byte(bank,reader+1)
                title="Tiro frontal" if kind=="tiro" else "Laser"
                for n in range(4):
                    im=tiles(vr,cell_id+n)
                    assert im.getchannel("A").getbbox() and len(set(im.getdata()))>1
                    assert all(tiles(vr,cell_id+n,third).tobytes()==im.tobytes() for third in (1,2))
                    src={**packed,"selector":msx_source(bank,reader,2),"alignment":msx_source(bank,0xae72,0x16),
                         "graphics_list":msx_source(7,load,7),"tile":cell_id+n}
                    book.add("tiros",f"{kind}-{axis}-{2*n}",f"{title} · {axis} · alinhamento {2*n} px",im,src,
                             role="player.shot" if kind=="tiro" else "player.laser.segment",detail={"axis":axis,"alignment_px":2*n})
                    if n==0 and kind=="laser":
                        count=0xaa33 if axis=="horizontal" else 0xaa5c
                        delta=0xaaa9 if axis=="horizontal" else 0xab4c
                        assert read_byte(bank,count)==0x3e and read_byte(bank,delta)==0x06
                        growth(book,"laser-"+axis,f"Laser · crescimento {axis}",im,axis,read_byte(bank,count+1),read_byte(bank,delta+1),
                               {**src,"maximum":msx_source(bank,count,2),"increment":msx_source(bank,delta,10)})
    else:
        bank=4
        traced.reset()
        vr=bytearray(16384)
        V.lista_graficos(vr,V.R14,0x6000)
        packed=traced.ranges()
        for kind,at,writer in (("tiro",0x88a6,0x9c65),("raio",0x894c,0x9c70)):
            assert read_byte(bank,at)==0x16
            start=read_byte(bank,at+1)
            for i in range(4):
                im=tiles(vr,start+i)
                src={**packed,"type_operand":msx_source(bank,at,2),"align_y":msx_source(bank,0x8e08,11),
                     "tile_writer":msx_source(bank,writer,11),"tile":start+i}
                book.add("tiros",f"{kind}-horizontal-{2*i}",("Tiro frontal" if kind=="tiro" else "Raio · tipo 5")+f" · alinhamento {2*i} px",im,
                         src,role="player.shot" if kind=="tiro" else "player.laser.segment")
        def multi(ids):
            im=Image.new("RGBA",(8,8*len(ids)))
            for j,number in enumerate(ids):
                im.paste(tiles(vr,number),(0,8*j))
            return im
        maximum=read_byte(bank,0x89e5)
        increment=read_byte(bank,0x8a57)
        assert maximum==28 and increment==4
        for typ,ids,writes in ((5,[read_byte(bank,0x894d)],[0x894c]),(6,[read_byte(bank,0x898f)],[0x898c]),
                               (7,[read_byte(bank,0x9c93),read_byte(bank,0x9c9f)],[0x9c92,0x9c9e]),
                               (8,[read_byte(bank,0x897e)],[0x897b])):
            cell=multi(ids)
            src={**packed,"type":typ,"tile_codes":ids,"tile_operands":[msx_source(bank,x,4) for x in writes],
                 "maximum_file":msx_source(bank,{5:0x8958,6:0x89b3,7:0x89e2,8:0x89b3}[typ],4),
                 "growth":msx_source(bank,0x8a53,25)}
            growth(book,f"raio-tipo-{typ}",f"Raio tipo {typ} · expansão horizontal",cell,"horizontal",maximum,increment,src)
        import sprites as S
        traced.reset()
        sprite_vr=S.de_la_fase(1)
        sprite_origins=traced.ranges()
        for slug,reader in (("subida",0x88f9),("descida",0x88e0)):
            code=read_byte(bank,reader+3);colour=read_byte(bank,0x8900)
            assert seq(bank,reader,3)==bytes.fromhex("fd3606")
            assert seq(bank,0x88fd,3)==bytes.fromhex("fd3607")
            book.add("tiros","double-"+slug,"Double · "+slug,tms_pose([(0,0,sprite16(sprite_vr,code),colour)],PALETA),
                     {**sprite_origins,"pattern":msx_source(bank,reader,4),"colour":msx_source(bank,0x88fd,4),
                      "motion":msx_source(bank,0x891e if slug=="subida" else 0x890d,16)},
                     role="player.double",detail={"pattern":code,"colour":colour,"stage_graphics":1})
        # O nome da arma é arte bitmap; a rotina copia 72 bytes de uma das fichas.
        ptable=int.from_bytes(seq(0,0x4f6f,2),"little")
        character_count=read_byte(bank,0x954f)
        line_ink=read_byte(bank,0x9555)
        body_ink=read_byte(bank,0x955e)
        assert character_count==9 and read_byte(0,0x4f75)==character_count*8
        names=(["EMPTY"]+[f"SPEED UP #{i}" for i in range(1,8)]+["MULTIPLE #1","MULTIPLE #2",
              "SHIELD","FORCE FIELD","MISSILE","HOWK MISSILE","PHOTON MISSILE","PHOTON HOWK","NAPALM MISSILE",
              "NAPALM HOWK","2WAY MISSILE","2WAY HOWK","GUIDED MISSILE","BEAM","TAIL BEAM","UP DOUBLE",
              "DOWN DOUBLE","UP LASER","DOWN LASER","LASER","METEOR LASER","SCREW LASER","TWINKLE LASER",
              "FIRE BLASTER","EXTEND BLASTER","VECTOR LASER","RIPPLE LASER","GALACTIC LASER"])
        number=(int.from_bytes(seq(14,ptable,2),"little")-ptable)//2
        assert number==len(names)
        for i,name in enumerate(names):
            ptr=int.from_bytes(seq(14,ptable+2*i,2),"little")
            picture=Image.new("RGBA",(character_count*8,8))
            for j in range(character_count):
                tile=render_tile(seq(14,ptr+8*j,8),[line_ink]+[body_ink]*7,PALETA)
                picture.paste(tile,(j*8,0))
            src={"bitmap":msx_source(14,ptr,character_count*8),"pointer":msx_source(14,ptable+2*i,2),
                 "copy":msx_source(0,0x4f6e,14),"colour_rows":msx_source(4,0x954e,29)}
            book.add("hud",f"nome-da-arma-{i:02d}","Indicador de equipamento · "+name,picture,src,role="hud.weapon.label")
            book.add("textos",f"nome-da-arma-{i:02d}","Texto desenhado no indicador · "+name,name,src,role="text.equipment",
                     detail={"method":"transcrição do texto desenhado nos nove tiles","image":book.items[-1]["id"]})
    book.finish()


if __name__=="__main__":
    run(sys.argv[1])
