"""Big Core de Gradius. As três camadas e suas variações vêm dos leitores do próprio cartucho."""
import sys
import numpy as np
from asset_rom import AssetBook, ROOT, corpus, read, signed
from asset_msx_scenes import Reads
from PIL import Image


def msx(row):
    book = AssetBook(row, "big-core")
    sys.path.insert(0, str(ROOT / "vendor/msx-gradius/tools"))
    import graficos as g
    rom = Reads(book.raw)
    rom.reset()
    byte = lambda bank, address: g.lee(rom, bank, address)
    word = lambda bank, address: g.lee_palabra(rom, bank, address)
    vr = g.caracteres_de_la_fase(rom, 1)
    assert byte(1, 0x7cbd) == 0xcd and word(1, 0x7cbe) == 0x4a6d
    g.carga_fichas(rom, vr, word(0, 0x4a88), g.GRAFICOS)
    ptr = word(0, 0x4a94)
    while byte(5, ptr):
        start, dest, flags, count = [byte(5, ptr+j) for j in range(4)]
        src_third = 0 if flags & 4 else 1 if flags & 2 else 2
        for layer in (g.PATRONES, g.COLORES):
            i = layer + 0x800*src_third + start*8
            pieces = bytes(vr[i:i+8*count])
            flipped = b"".join(pieces[j:j+8][::-1] for j in range(0,len(pieces),8))
            for bit, t in ((5,0),(4,1),(3,2)):
                if flags & (1 << bit):
                    j = layer + 0x800*t + dest*8
                    vr[j:j+len(flipped)] = flipped
        ptr += 4
    graphics = rom.ranges()
    def pair(ins, opcode):
        assert byte(1, ins) == opcode
        return word(1, ins+1)
    layers = []
    for pointer, size, origin in ((0x7e80,0x7e7d,0x7e75),(0x7e8e,0x7e9d,0x7e86),(0x7eaa,0x7eb7,0x7ea3)):
        adr = pair(pointer,0x11)
        dims = pair(size,0x01)
        xy = pair(origin,0x11)
        layers.append((adr, dims>>8, dims&255, (xy>>8)//8, (xy&255)//8))
    hull,eye,mouth=layers
    assert (mouth[0]-eye[0]) // (eye[1]*eye[2]) == 6
    assert (0x7f74-mouth[0]) // (mouth[1]*mouth[2]) == 3
    descriptor=pair(0x7cc7,0x21)
    start_row=byte(1,descriptor+3)//8
    entry_shield=byte(1,descriptor+9)//4
    entry_mouth=byte(1,descriptor+6)
    assert entry_shield==5 and entry_mouth==1
    def grid(layer,index):
        addr,w,h,_,_=layer
        return np.asarray([byte(1,addr+w*h*index+i) for i in range(w*h)],dtype=np.uint8).reshape(h,w)
    def picture(cells):
        im=Image.new("RGBA",(cells.shape[1]*8,cells.shape[0]*8))
        px=im.load()
        for r,tiles in enumerate(cells):
            for c,tile in enumerate(tiles):
                if not tile:continue
                base=0x800*((start_row+r)//8)+8*int(tile)
                for j in range(8):
                    ink=vr[base+j];bits=vr[0x2000+base+j]
                    for i in range(8):
                        col=(ink>>4) if bits & (128>>i) else (ink&15)
                        px[c*8+i,r*8+j]=(*g.PALETA[col],255 if col else 0)
        return im
    for remaining in range(6):
        for face in range(3):
            rom.reset()
            cells=grid(hull,0)
            for layer,frame in ((eye,remaining),(mouth,face)):
                _,w,h,x,y=layer
                cells[y:y+h,x:x+w]=grid(layer,frame)
            source={**rom.ranges(),"graphics":graphics,"draw_cpu":0x7e70,"init_descriptor":descriptor,
                    "shield_selector":0x7e91,"core_selector":0x7ead}
            detail={"shield_graphic":remaining,"core_graphic":face,"top_row":start_row,
                    "tilemap":cells.tolist(),"positions_xy_tiles":[list(layer[3:]) for layer in layers],
                    "initial":(remaining,face)==(entry_shield,entry_mouth)}
            book.add("chefes",f"big-core-{remaining}-{face}",f"Big Core · barreira {remaining} · núcleo {face}",
                     picture(cells),source,role="boss.bigcore",detail=detail)
            if detail["initial"]:
                assert byte(1,0x7db8)==6 and byte(1,0x7db9)==4
                vector_base=pair(0x7db1,0x21)
                assert byte(0,0x48e0)==byte(0,0x48e5)==0x0e
                xy=[(signed(byte(1,vector_base+2*k+1)),signed(byte(1,vector_base+2*k))) for k in range(4)]
                left=min(0,min(x//8 for x,y in xy))
                field=np.zeros((cells.shape[0],cells.shape[1]-left),np.uint8)
                field[:,-left:]=cells
                tile_pairs=[]
                for i,(x,y) in enumerate(xy):
                    first=byte(0,0x48e1 if (4-i)%2==0 else 0x48e6)
                    tile_pairs.append([first,first+1])
                    field[y//8,x//8-left:x//8-left+2]=[first,first+1]
                book.add("ataques","big-core-salva","Big Core · posição de saída dos quatro tiros",picture(field),
                    dict(source,offsets_file=8192+(vector_base&8191),generator_cpu=0x7da8,beam_selector_cpu=0x7df0,
                         beam_tiles_file=[0x48e1&8191,0x48e6&8191]),role="boss.volley.formation",
                    detail={"offsets_xy":xy,"tile_pairs":tile_pairs,"origin":[left*8,0],"scope":"posições relativas no instante de criação"})
    book.finish()


def nes(row):
    from asset_nes_classic import compose
    from classic_screens import word, packet_bytes
    from graphics import palette_nes,tiles_nes
    from nes_maps import once
    book=AssetBook(row,"big-core")
    start=row["prg_start"]
    prg=book.raw[start:start+row["prg_size"]]
    search=lambda h:once(prg,bytes.fromhex(h))
    at=lambda a:prg[a-0x8000]
    off=lambda a:start+a-0x8000
    w=lambda a:word(prg,a)
    spawn=search("a91e20")
    assert at(spawn+10)==0xa9 and at(spawn+12)==0x85 and at(spawn+13)==0x2d
    bank_lut=w(search("a42db9")+3)
    bank=at(bank_lut+at(spawn+11))&3
    section=read(book.root/"index-cnrom.json")["assets"]
    metas={a["details"]["record"]:a for a in section if bank in a.get("details",{}).get("banks",[])}
    packet_table=w(search("859a0aaabd")+5)
    paladdr=w(packet_table+2*at(spawn+1))
    ps=packet_bytes(prg,paladdr)
    assert ps[:2]==bytes.fromhex("3f00") and len(ps)>=35
    chrstart=row["chr_start"]+bank*8192
    tiles=tiles_nes(book.raw[chrstart:chrstart+8192]);pal=np.array(list(ps[18:34]));master=palette_nes()
    morph=search("bc6c04c007");assert at(morph+7)==0xb9
    phase_table=w(morph+8)
    count=next(i for i in range(at(morph+4)) if at(phase_table+i)==0)
    sync=search("9d2b01a903bc8c04")
    body=at(sync-1);core=at(sync+16)
    assert prg[off(sync+15)-start:off(sync+20)-start]==bytes((0xa9,core,0x9d,0x2a,1))
    ceiling=search("9d2a0338e9")
    dy=at(ceiling+5)
    fire=search("b96c03187d")
    xpos=w(fire+5);ypos=w(fire+15)
    shot=at(search("9d3601a9009df603")-1)
    salvo=[(signed(at(xpos+i)),signed(at(ypos+i))) for i in range(4)]
    def build(slots):
        parts=[]
        for num,dx,dy,attr in slots:
            parts.extend((y+dy,t,f|attr,x+dx) for y,t,f,x in metas[num]["details"]["parts_y_tile_attr_x"])
        return compose(parts,tiles,pal,master)
    src={"morph_reader_file":off(morph),"morph_table_file":off(phase_table),"sync_file":off(sync-2),
         "boss_chr_selector_file":off(spawn+10),"chr_table_entry":off(bank_lut+at(spawn+11)),
         "chr_bank":bank,"chr_offset":chrstart,"palette_file":off(paladdr),"palette_length":len(ps)}
    for phase in range(count):
        wall=at(phase_table+phase)
        for vulnerable in (False,True):
            mask=at(sync+11) if vulnerable else at(sync+4)
            assert mask==(0 if vulnerable else 3)
            slots=[(core,0,0,mask),(body,0,-dy,0),(wall,0,0,0)]
            name="aberto" if vulnerable else "fechado"
            detail={"damage_index":phase,"core_vulnerable":vulnerable,"oam_slots":[19,20,21],
                    "components":[{"id":metas[k]["id"],"dx":x,"dy":y,"attr_or":a} for k,x,y,a in slots]}
            src1=dict(src,component_records=[metas[k]["source"]["file_offset"] for k,x,y,a in slots])
            book.add("chefes",f"big-core-{phase}-{name}",f"Big Core · dano {phase} · núcleo {name}",
                     build(slots),src1,role="boss.bigcore",detail=detail)
            if phase==0 and vulnerable:
                s=slots+[(shot,x,y,0) for x,y in salvo]
                book.add("ataques","big-core-salva","Big Core · posição de saída dos quatro tiros",build(s),
                    dict(src1,x_offsets_file=off(xpos),y_offsets_file=off(ypos),shot_record=metas[shot]["source"]["file_offset"]),
                    role="boss.volley.formation",detail={"offsets_xy":salvo,"record":shot,"scope":"posição no instante de criação"})
    book.finish()


if __name__=="__main__":
    for rom in corpus():
        if rom["game"]=="gradius" and (len(sys.argv)==1 or sys.argv[1] in rom["id"]):
            (msx if rom["platform"]=="MSX" else nes)(rom)

