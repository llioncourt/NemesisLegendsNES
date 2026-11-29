"""Posturas da nave reconstruídas a partir das fichas e dos padrões do próprio cartucho."""
import sys
from asset_rom import *


def run(game):
    row = next(r for r in corpus() if r["platform"]=="MSX" and r["game"]==game)
    b = AssetBook(row,"naves")
    sys.path.insert(0,str(ROOT/"vendor"/("msx-"+game)/"tools"))
    if game=="gradius":
        import graficos as g
        w=lambda a:g.lee_palabra(b.raw,2,a)
        sb=g.banco_de(0x86bb,g.GRAFICOS)
        for version,table in enumerate((0x99e3,0x9a25,0x9a67)):
            vram=bytearray(16384)
            end=g.descomprime(b.raw,vram,sb,0x86bb,0x1800)
            src0=[msx_source(sb,0x86bb,end-0x86bb)]
            if version:
                end=g.descomprime(b.raw,vram,sb,0x9963,0x1800)
                src0.append(msx_source(sb,0x9963,end-0x9963))
            for state in (1,2,3):
                baseaddr=w(table+2*state)
                for frame in range(3 if state==1 else 6):
                    addr=baseaddr+frame*4
                    card=[g.lee(b.raw,2,addr+j) for j in range(4)]
                    parts=[(0,0,sprite16(vram,card[0]),card[1]),(0 if state==1 else 8,0,sprite16(vram,card[2]),card[3])]
                    cond=["normal","com TwinBee · jogador 1","com TwinBee · jogador 2"][version]
                    orient=["voo reto","subindo","descendo"][frame%3]
                    src=[*src0,msx_source(2,table+2*state,2),msx_source(2,addr,4)]
                    key=f"normal-{frame}" if not version and state==1 else f"modo-{version}-estado-{state}-postura-{frame}"
                    b.add("naves",key,f"Nave · {cond} · {orient} · estado {state} · quadro {frame//3+1}",
                          tms_pose(parts,g.PALETA),src,role="player.ship" if state==1 else "player.variant",group=cond,
                          detail={"sprite_parts_xy_pattern_color":[[0,0,*card[:2]],[0 if state==1 else 8,0,*card[2:]]],"state":state})
    else:
        import bloques as B, nave as n
        if bytes(B.ROM)!=b.raw:
            raise ValueError("ROM do decodificador difere da entrada")
        B.ROM=b.raw
        if game=="gradius2":
            for gi,(state,loader,tables,delta) in enumerate(n.GRUPOS):
                vr=loader()
                for k,addr in enumerate(tables):
                    a,c,d,e=n.ficha(addr)
                    img=tms_pose([(0,0,sprite16(vr,a),c),(delta,0,sprite16(vr,d),e)],n.D.PALETA)
                    b.add("naves",f"estado-{gi}-{k}",f"Nave · {state} · postura {k+1}",img,
                          msx_source(3,addr,4,loader.__name__),role="player.ship" if gi==0 else "player.variant",group="normal" if gi==0 else state)
        elif game=="salamander":
            addresses=[t+9*j for t,count in n.TABLAS for j in range(count)]
            for addr,(pose,records) in zip(addresses,n.fichas()):
                patterns=n.dibujos(pose)
                v=B.ventana_de(14)
                src=[msx_source(9,addr,9),msx_source(14,n.DIBUJOS+4*pose,4)]
                for j in range(2):
                    src.append(msx_source(14,v.w(n.DIBUJOS+4*pose+2*j),32))
                parts=[(signed(dx),signed(dy),patterns[j],c) for j,(dy,dx,t,c) in enumerate(records)]
                b.add("naves",f"postura-{pose:02d}",f"Nave · postura {pose+1}",tms_pose(parts,n.D.PALETA),
                      src,role="player.ship",group="horizontal" if pose<7 else "vertical")
        else:
            v=B.ventana_de(4)
            for label,block,tables in n.ESTADOS:
                vr=n.dibujos(block)
                for tbl in tables:
                    for k in range(3):
                        addr=tbl+8*k
                        parts=[]
                        for s in (0,1):
                            dy,dx,t,c=[v(addr+4*s+j) for j in range(4)]
                            parts.append((signed(dx),signed(dy),sprite16(vr,t),c))
                        b.add("naves",f"ficha-{addr:04x}",f"Nave · {label} · {n.POSTURAS[k]}",tms_pose(parts,n.PALETA),
                              [msx_source(4,addr,8),msx_source(14,block,None,"RLE"),msx_source(14,0x7055,None,"RLE")],
                              role="player.ship" if tbl==0x80e0 else "player.variant",group=label)
    b.finish()


if __name__=="__main__":
    run(sys.argv[1])

