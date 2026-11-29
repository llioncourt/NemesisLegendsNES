"""Olho e primeiro tentáculo do chefe de Salamander MSX, pelos leitores dos bancos 7 e 11."""
import sys
import numpy as np
from asset_rom import AssetBook, ROOT, corpus, msx_source, signed
from asset_msx_scenes import Reads
from asset_tile_layers import assemble, tile_image
from asset_animations import animate


def run():
    row=next(r for r in corpus() if r["game"]=="salamander" and r["platform"]=="MSX")
    book=AssetBook(row,"cerebro")
    sys.path.insert(0,str(ROOT/"vendor/msx-salamander/tools"))
    import bloques as B, vram as V, dibuja as D
    assert book.raw==B.ROM
    access=Reads(book.raw);access.reset();B.ROM=access
    a,b=B.ventana_de(7),B.ventana_de(11)
    vr=bytearray(V.tramos(1)[-1][1])
    V.del_jefe(1,1,vr)
    gfx=access.ranges()
    native=lambda addr,n:msx_source(11,addr,n)
    def matrix(addr,w,h):
        return np.array([a(addr+i) for i in range(w*h)],np.uint8).reshape(h,w)
    def shape(i):
        address=a.w(0x6079+2*i)
        return matrix(address+2,a(address+1),a(address))
    def imm(pc,op):
        assert b(pc)==op
        return b(pc+1)
    desc=b.w(0xa88b); eye_source=b.w(0xa8af)
    assert desc==0xa8bf and eye_source==0xa8be
    hull=shape(b(desc+7));first_eye=b(eye_source);last_eye=imm(0xa950,0xfe)
    anchors=b.w(0xa93c)
    assert [b(anchors+i) for i in (0,1)]==[0,1]
    # B65E holds the first byte in B for the addition to X, and C for Y.
    eyex,eyey=b(anchors+2),b(anchors+3)
    assert eyex%8==eyey%8==0
    row0=b(desc+3)//8
    source={"graphics":gfx,"descriptor":native(desc,12),"body_selector":native(0xa88a,6),
            "eye_range":[native(eye_source,1),native(0xa945,16)],"eye_anchor":native(anchors,4),
            "position_reader":native(0xb65e,38),"shape_table":msx_source(7,0x6079,76)}
    def publish(key,name,layers,info,additional=None,role="boss.brain.assembly",category="chefes"):
        pixels,origin=assemble(layers)
        return book.add(category,key,name,tile_image(vr,pixels,row0+origin[1],D.PALETA,True),
                        dict(source,**(additional or {})),role=role,
                        detail=dict(info,origin=[8*origin[0],8*origin[1]],tiles=pixels.tolist(),stage=1))
    def main(eye):return [(0,0,hull),(eyex//8,eyey//8,shape(eye))]
    for eye in range(first_eye,last_eye+1):
        publish(f"fase-1-cerebro-olho-{eye:02x}",f"Cérebro · olho {eye:02X}",main(eye),
                {"eye_shape":eye,"eye_origin":[eyex,eyey],"scope":"corpo e olho sem os membros articulados"})
    # AA2E sets the starting offset of the chain. AA55 walks the angle bytes backwards.
    center=b.w(0xaa2f)
    cx,cy=center>>8,center&255
    count=imm(0xaa53,0x06);grow_count=imm(0xa985,0xfe)
    assert (count,grow_count)==(5,4)
    member=b.w(0xaab4);tip_table=b.w(0xaabb);directions=b.w(0xaa8a)
    arm_source={"initialization":native(0xa890,28),"extension":native(0xa971,38),"angles":native(0xaa53,53),
                "displacements":msx_source(7,directions-1,40),"ends":msx_source(7,tip_table,40),
                "segment":msx_source(7,member,4),"graphic_reader":native(0xaa88,61)}
    # The first four bytes receive SET 3 one at a time, on each eighth update. When
    # the fourth is set the game immediately changes mode and starts tracking the player.
    start_angles=[imm(0xa890,0x26)]*(count-1)+[imm(0xa899,0x3e)]
    frames=[]
    for progress in range(grow_count):
        angles=[v|8 if i<progress else v for i,v in enumerate(start_angles)]
        dx,dy=cx,cy
        parts=main(first_eye)
        placed=[]
        for j,ang in enumerate(reversed(angles)):
            offset=(ang>>2)&0x3e
            dx+=signed(a(directions+offset))
            dy+=signed(a(directions-1+offset))
            pointer=a.w(tip_table+offset) if j==count-1 else member
            parts.append((dx//8,dy//8,matrix(pointer,2,2)))
            placed.append([dx,dy,pointer])
        frames.append(publish(f"fase-1-cerebro-braco-{progress}",f"Cérebro · primeira extensão do tentáculo · passo {progress+1}",
                      parts,{"angles":angles,"pieces_x_y_cpu":placed,"eye_shape":first_eye,
                             "scope":"estado inicial e três extensões antes da mira no jogador"},arm_source))
    ticks=b(0xa978)
    assert ticks==8
    png,origin=animate(frames,round(ticks*1000/60),False)
    book.add("animacoes","fase-1-extensao-inicial","Cérebro · início da extensão do tentáculo",png,
             dict(source,**arm_source,frame_assets=[f["id"] for f in frames]),extension="png",role="boss.arm.extension",
             detail={"origin":origin,"ticks_per_pose":ticks,"reference_hz":60,"scope":"quatro posições anteriores à mira variável"})
    # The moving tip uses eight-bit angles, sixteen direction bins and the same 2×2
    # link. Keep all sixteen orientations, including aliases that have distinct vectors.
    for angle in range(16):
        offset=2*angle;ptr=a.w(tip_table+offset)
        dx,dy=signed(a(directions+offset)),signed(a(directions-1+offset))
        publish(f"fase-1-tentaculo-ponta-{angle:02d}",f"Tentáculo do cérebro · ponta na direção {angle}",
                [(0,0,matrix(ptr,2,2))],{"bin":angle,"relative_vector":[dx,dy],"scope":"ponta articulada isolada"},
                dict(arm_source,tip=msx_source(7,ptr,4)),role="boss.arm.tip",category="pecas-chefes")
    book.finish()

if __name__=="__main__":run()

