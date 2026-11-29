"""Corpo e braços de Gradius MSX. Programas do encontro 2 da fase interna 6 e desenhos no banco 10."""
import sys
import numpy as np
from asset_rom import AssetBook,ROOT,corpus,msx_source,signed,sprite16,tms_pose
from asset_msx_scenes import Reads
from asset_animations import animate
from asset_tile_layers import tile_image,assemble


def run():
    r=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius");b=AssetBook(r,"bracos-fase-6")
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius/tools"))
    import graficos as g
    rom=Reads(b.raw);rom.reset();vram=g.caracteres_de_la_fase(rom,6);graphic=rom.ranges()
    def readbytes(bank,a,n):
        off=msx_source(bank,a,n)["file_offset"];return b.raw[off:off+n]
    def word(bank,a):return int.from_bytes(readbytes(bank,a,2),"little")
    def operand(bank,a,opcode):
        assert readbytes(bank,a,1)==bytes([opcode]);return word(bank,a+1)
    def assertbytes(bank,a,h):assert readbytes(bank,a,len(bytes.fromhex(h)))==bytes.fromhex(h),(bank,hex(a))
    bank=readbytes(2,0x82d6,1)[0];assert bank==10
    assertbytes(1,0x6f02,"21 01 02 22 51 e1");assert word(1,0x7c65+2*2)==0x8293
    table=[operand(2,0x82cc,0x21),operand(2,0x82d1,0x21)]
    counts=[(table[1]-table[0])//2,(word(bank,table[0])-table[1])//2];assert counts==[5,40]
    assertbytes(2,0x82e4,"eb 46 23 4e 23 23 eb");assertbytes(2,0x82eb,"dd 6e 03 dd 66 05")
    assertbytes(0,0x4917,"1a 77 23 13 10 fa")
    ramp=operand(2,0x8139,0x21);shift=operand(2,0x8365,0x21);assert shift==operand(2,0x8339,0x21)
    assertbytes(2,0x8323,"7e 87 87 87 47 23 4e");assertbytes(2,0x8358,"13 1a 87 87 87 ed 44 dd 86 03")
    vectors=list(readbytes(2,shift,counts[1]));order=list(readbytes(2,ramp,counts[1]));assert sorted(order)==list(range(40))
    layout=readbytes(1,0x7fff,1)[0]+256*readbytes(2,0x8000,1)[0];assert layout==0x8041
    templates=[operand(2,q,0x21) for q in (0x8013,0x8038,0x8033)]
    seeds=[list(readbytes(2,a,n)) for a,n in zip(templates,(10,12,12))]
    masks=list(readbytes(2,layout,16));assert set(masks)=={1,2,3}
    src={"stage_actor":msx_source(1,0x6efa,17),"drawing_dispatch":msx_source(1,0x7c69,2),
         "source_vram_ranges":graphic,"native_painter":msx_source(2,0x82c6,66),
         "arm_anchors":msx_source(2,0x8313,100),"vertical_and_horizontal_offsets":msx_source(2,shift,40),
         "body_and_arm_initialization":[msx_source(2,a,n) for a,n in zip(templates,(10,12,12))]}
    shapes={};pointers={};visual={}
    for kind,(tab,n) in enumerate(zip(table,counts)):
        for i in range(n):
            a=word(bank,tab+2*i);width,height,anchor=readbytes(bank,a,3);assert 1<=width<=8 and 1<=height<=8
            arr=np.array(list(readbytes(bank,a+3,width*height)),np.uint8).reshape(height,width);shapes[kind,i]=(arr,anchor)
            rawsrc={"pointer":msx_source(bank,tab+2*i,2),"tile_matrix":msx_source(bank,a,3+width*height)};pointers[kind,i]=rawsrc
            groups={};tag=("corpo","braco")[kind]
            for y in range(0,25-height):
                art=tile_image(vram,arr,y,g.PALETA,True);key=art.tobytes()
                if key not in groups:
                    groups[key]=b.add("inimigos",f"tentaculo-{tag}-{i:02x}-linha-{y:02d}",f"Tentáculo · {tag} {i:02X}",art,
                        {**src,**rawsrc},role="enemy.arm.character-body" if kind==0 else "enemy.arm.character-limb",
                        detail={"stage":6,"draw_index":i,"width_tiles":width,"height_tiles":height,"compatible_screen_rows":[]})
                groups[key]["details"]["compatible_screen_rows"].append(y)
            visual[kind,i]=[item["id"] for item in groups.values()]
    body_y=seeds[0][3];body_x=seeds[0][5];coreidx=seeds[0][6];low_init=seeds[2][6];up_init=seeds[1][6]
    def draw(mask,ci,up,down):
        core,cent=shapes[0,ci];parts=[(body_x//8,body_y//8,core)]
        positions=[[body_x,body_y]];used=[pointers[0,ci]]
        for side,index in enumerate((up,down)):
            if not mask&(1<<side):continue
            piece,_=shapes[1,index];y=body_y+(core.shape[0] if side else -piece.shape[0])*8
            x=body_x+cent+signed(vectors[index])
            parts.append((x//8,y//8,piece));positions.append([x,y]);used.append(pointers[1,index])
        names,origin=assemble(parts)
        return tile_image(vram,names,origin[1],g.PALETA,True),origin,positions,used
    presets=[]
    for mask in sorted(set(masks)):
        art,xy,positions,origins=draw(mask,coreidx,up_init,low_init)
        a=b.add("inimigos",f"tentaculo-configuracao-{mask}","Tentáculos · montagem inicial "+str(mask),art,
                 {**src,"active_mask_table":msx_source(2,layout,16),"parts":origins},role="enemy.arm.msx-assembly",
                 detail={"mask":mask,"stage":6,"origin_tiles":xy,"native_xy":positions,"core":coreidx,"upper":up_init if mask&1 else None,"lower":low_init if mask&2 else None,
                 "scope":"objeto inteiro nas coordenadas de criação, inclusive a parte além da borda direita"});presets.append(a["id"])
    # Recalcula a posição do apêndice a partir do tamanho da matriz daquela pose, como em 0x8308.
    # A mesma peça que escolhe o desenho do braço lê o ponto da boca do cano pelo índice desse desenho.
    mouth=operand(2,0x809d,0x21);assert operand(2,0x80ad,0xc3)==0x6613
    assertbytes(1,0x666b,"36 88 2c 36 09");assertbytes(1,0x6618,"7b c6 08 5f")
    rawpat=readbytes(1,0x666c,1)[0];rawink=readbytes(1,0x666f,1)[0]
    rom.reset();spritebank=bytearray(16384)
    address=word(0,0x424d);g.descomprime(rom,spritebank,g.banco_de(address,g.GRAFICOS),address,0x1800)
    for delta in (0,3):
        reg=0x42ad+6*6+delta;address=word(0,reg);dst=0x1800+8*readbytes(0,reg+2,1)[0]
        g.descomprime(rom,spritebank,g.banco_de(address,g.GRAFICOS),address,dst)
    shotbits=sprite16(spritebank,rawpat);art=tms_pose([(0,0,shotbits,rawink)],g.PALETA);assert art.getbbox()
    bullet=b.add("tiros","tiro-do-tentaculo","Tentáculo · projétil mirado",art,{"shoot":msx_source(2,0x808b,37),
           "sprite_assignment":msx_source(1,0x6668,8),"sprite_load_ranges":rom.ranges(),"aim":msx_source(1,0x6628,13),
           "sprite_attribute_writer":msx_source(0,0x488d,25)},role="enemy.arm.projectile",
           detail={"stage":6,"pattern":rawpat,"palette":rawink,"pattern_bytes":shotbits.hex()})
    muzzles=[{"pose":i,"x_from_arm":signed(readbytes(2,mouth+2*i+1,1)[0]),
               "sprite_y_from_arm":signed(readbytes(2,mouth+2*i,1)[0])+readbytes(1,0x661a,1)[0],
               "address":msx_source(2,mouth+2*i,2)} for i in range(40)]
    motions={}
    for side,tab,target in ((0,operand(2,0x8219,0x21),0x8226),(1,operand(2,0x81fc,0x21),0x8209)):
        mask=1<<side;initial=seeds[side+1][10];angles=list(readbytes(2,tab,32));fallback=readbytes(2,target+3,1)[0]
        records=[];pictures=[]
        for n in range(40):
            art,origin,coords,which=draw(mask,coreidx,order[n],order[n])
            detail_image=b.add("inimigos",f"tentaculo-articulado-{side}-{n:02d}",("Braço superior" if side==0 else "Braço inferior")+f" · seletor {n:02d}",art,
                         {**src,"source_parts":which,"phase_to_pose":msx_source(2,ramp+n,1)},role="enemy.arm.msx-attached",
                         detail={"stage":6,"selector":n,"drawing":order[n],"native_xy":coords,"origin_tiles":origin,"origin":[8*origin[0],8*origin[1]],
                                 "within_aim_table":n in {k+d for k in angles for d in (-1,0,1)} or n==fallback})
            pictures.append(detail_image);records.append(detail_image["id"])
        # Mantendo um alvo fixo, a rotina desloca o índice em uma unidade por vencimento do contador.
        # Esta configuração explicita as duas entradas externas: setor de mira e os dois bits de R.
        sector=max(range(len(angles)),key=lambda j:abs(initial-angles[j]));target_index=angles[sector]
        step=1 if target_index>initial else -1;path=list(range(initial,target_index+step,step))
        assertbytes(2,0x811b,"dd 35 08 c0 ed 5f e6 03 c6 05")
        periods=[seeds[side+1][8]]+[readbytes(2,0x8124,1)[0]+1]*(len(path)-1)
        total=0;ms=[]
        for dt in periods:ms.append(round((total+dt)*1000/60)-round(total*1000/60));total+=dt
        buf,origin=animate([pictures[k] for k in path],ms,False)
        clip=b.add("animacoes",f"tentaculo-mira-{side}",("Braço superior" if not side else "Braço inferior")+" · ajuste ao ângulo da nave",buf,
                   {**src,"timer":msx_source(2,0x811b,40),"target_source":msx_source(2,tab+sector,1),"frames":[records[k] for k in path]},
                   role="enemy.arm.msx-aim-motion",extension="png",detail={"origin":origin,"ticks_per_frame":periods,"rate_hz":60,
                     "target_sector":sector,"target_index":target_index,"refresh_low_bits":1,"core_position":[body_x,body_y],
                     "rate_scope":"audiovisual a 60 Hz, com um setor de mira fixo e os dois bits baixos de R iguais a 1"})
        motions[str(side)]={"initial_state":initial,"aim_by_angle":angles,"fallback":fallback,"possible_refresh_register_offsets":[-1,0,1],
             "frame_table":order,"native_poses":records,"target_table":msx_source(2,tab,32),"aim_animation":clip["id"]}
    period=readbytes(1,0x7ff3,1)[0];stop=word(1,0x7fe2);first=word(1,0x6efe)
    b.add("ondas","tentaculos-fase-6","Sexta fase · tabela de criação e composição dos braços",{"stage":6,"sequence_masks":masks,"start_distance":first,
        "spawn_interval_updates":period,"stop_distance":stop,"initial_form_by_mask":presets,"selectors":motions,"shot":bullet["id"],"projectile_origins":muzzles,
        "native_draws":[{"kind":kind,"index":i,"rows":visual[kind,i],"matrix":shapes[kind,i][0].tolist(),"header":shapes[kind,i][1],"source":pointers[kind,i]} for kind,i in sorted(shapes)]},
        {**src,"table":msx_source(2,layout,16),"timer":msx_source(1,0x7fde,33)},
        role="enemy.arm.msx-program",detail={"distinct_body_graphics":counts[0],"distinct_arm_graphics":counts[1],"sequence_length":len(masks),"configurations":len(set(masks))})
    b.finish()
if __name__=="__main__":run()

