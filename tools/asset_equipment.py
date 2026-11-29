"""Armas e módulos de apoio lidos das instruções de criação e das tabelas de animação."""
import sys
from asset_rom import *


def run(r):
    b=AssetBook(r,"equipamento");g=r["game"]
    sys.path.insert(0,str(ROOT/"vendor"/("msx-"+g)/"tools"))
    if g=="gradius":
        import graficos as G
        vr=G.caracteres_de_la_fase(b.raw,1);pal=G.PALETA;bank=2;option=0x9cba
    elif g=="gradius2":
        import bloques as B,vram as V,dibuja as D
        assert B.ROM==b.raw
        vr=V.sprites_de_la_fase(1);pal=D.PALETA;bank=3;option=0xaa93
    else:
        import bloques as B,sprites as S,nave as N
        assert B.ROM==b.raw
        vr=S.de_la_fase(1);pal=N.PALETA;bank=4;option=0x856c
    def at(a):
        return b.raw[8192*bank+(a&8191)]
    def part(n,c):
        return tms_pose([(0,0,sprite16(vr,n),c)],pal)
    for j in range(16 if g=="nemesis3" else 4):
        a=option+2*j;t,c=at(a),at(a+1)
        pose=part(t,c)
        b.add("satelites",f"option-{j:02d}",f"Option · variante {j//4+1} · quadro {j%4+1}",
              pose,msx_source(bank,a,2),role="player.option",group=f"option-{j//4}",
              detail={"tile":t,"colour":c,"animation_index":j%4})
    if g=="gradius":
        for phase,a in [("queda",0x9f27),("solo",0x9f4c)]:
            for j in (0,1):
                t,c=at(a),at(0x9f77)+j
                b.add("tiros",f"missil-{phase}-{j}","Míssil · "+phase,part(t,c),
                      [msx_source(bank,a,1),msx_source(bank,0x9f76,7)],role="player.missile",group="missil")
        t,c=at(0x9d86),at(0x9d89)
        b.add("tiros","double","Double · disparo diagonal",part(t,c),[msx_source(bank,0x9d85,2),msx_source(bank,0x9d88,2)],
              role="player.double",group="double")
        from asset_msx_scenes import Reads
        direct=Reads(b.raw);direct.reset()
        graphics=bytearray(0x4000)
        G.carga_fichas(direct,graphics,0x932d,G.GRAFICOS)
        stream=direct.ranges()
        for tag,operand,renderer in (("normal",0x9d66,0xa299),("laser",0x9da5,0xa2aa)):
            for phase in range(4):
                tile=at(operand)+phase
                img=Image.new("RGB",(8,8));G.dibuja_caracter(img.load(),graphics,tile,0,0,0)
                title="Tiro frontal" if tag=="normal" else "Laser"
                src={**stream,"tile_base":msx_source(bank,operand,1),"subtile_selector":msx_source(2,0x9e0a,10),
                     "tile_writer":msx_source(3,renderer,0x0f if tag=="normal" else 0x1b)}
                b.add("tiros",f"{tag}-{phase+1}",f"{title} · alinhamento {phase*2} px",img,src,role="player.shot" if tag=="normal" else "player.laser.segment",
                      detail={"tile":tile,"alignment_px":phase*2})
            if tag=="laser":
                growth=at(0x9e8b);assert growth==4
                for level in (1,2):
                    maximum=at(0x9dcd+level);assert 1<=maximum<=32
                    img=Image.new("RGB",(8,8));G.dibuja_caracter(img.load(),graphics,at(operand),0,0,0)
                    frames=[]
                    for length in [*range(growth,maximum,growth),maximum]:
                        frame=Image.new("RGB",(maximum*8,8))
                        for x in range(length):frame.paste(img,(x*8,0))
                        frames.append(frame)
                    buf=io.BytesIO();frames[0].save(buf,"PNG",save_all=True,append_images=frames[1:],duration=1000/60,loop=1)
                    origins={**src,"max_length":msx_source(2,0x9dcd+level,1),"grow_by":msx_source(2,0x9e8a,10)}
                    b.add("animacoes",f"laser-crescimento-{level}",f"Laser · expansão até {maximum*8} pixels",buf.getvalue(),origins,
                          extension="png",role="player.laser.animation",detail={"maximum_tiles":maximum,"tiles_per_tick":growth,"condition":"sem obstáculo entre a nave e a extremidade"})
    elif g=="gradius2":
        for name,a,colour in [("queda",0xb158,0xb0d4),("solo",0xb185,0xb0d4),("queda-tipo5",0xb154,0xb0df),("solo-tipo5",0xb181,0xb0df)]:
            b.add("tiros","missil-"+name,"Míssil · "+name,part(at(a),at(colour)),[msx_source(bank,a,1),msx_source(bank,colour,1)],
                  role="player.missile",group="missil")
    b.finish()

if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="MSX" and r["game"]==sys.argv[1]:run(r)

