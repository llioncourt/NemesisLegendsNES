"""Mapas, inimigos, equipamento e cenas a partir das estruturas de cada cartucho MSX."""
import io
import itertools
import sys
from asset_rom import *


class Reads(bytes):
    """Offsets físicos efetivamente acessados pelo decodificador de dados."""
    def reset(self):
        self.mark=bytearray(len(self))

    def __getitem__(self,key):
        if isinstance(key,int): self.mark[key]=1
        else:
            a,z,step=key.indices(len(self))
            self.mark[key]=b"\1"*len(range(a,z,step))
        return super().__getitem__(key)

    def ranges(self):
        result=[]
        for value,offsets in itertools.groupby(range(len(self)),self.mark.__getitem__):
            if value:
                it=iter(offsets)
                first=last=next(it)
                for last in it: pass
                result.append([first,last-first+1])
        return {"file_ranges_offset_length":result}


def run(game):
    row=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]==game)
    b=AssetBook(row,"cenas")
    sys.path.insert(0,str(ROOT/"vendor"/("msx-"+game)/"tools"))
    rom=Reads(b.raw)
    rom.reset()
    if game!="gradius":
        import bloques
        if bytes(bloques.ROM)!=b.raw: raise ValueError(row["id"])
        bloques.ROM=rom

    def record(cat,slug,label,fn,**meta):
        rom.reset()
        output=fn()
        return b.add(cat,slug,label,output,rom.ranges(),**meta)

    def stage(index,loader):
        rom.reset()
        result=loader()
        if result is None:return
        picture,grid=result
        src=rom.ranges()
        if game=="salamander" and index==7:
            import vram
            from pathlib import Path
            neighbor=next(r for r in corpus() if r["game"]=="gradius2" and r["platform"]=="MSX")
            assert sha(Path(vram.VECINO).read_bytes())==neighbor["sha256"]
            v0=bloques.ventana_de(0)
            copied=[]
            for j in range(20):
                a=0x5bfe+3*j
                copied.append([7*8192+v0.w(a+1)-0x6000,v0(a)])
            src["secondary_rom"]={"id":neighbor["id"],"sha256":neighbor["sha256"],"ranges_offset_length":copied}
        slug=f"fase-{index:02d}"
        if game=="gradius" and index==3:
            detail={"extent_columns":len(grid[0]),"complete_stage_asset":row["id"]+"/cenarios/fase-03-moais",
                    "scope":"camada de estrelas em uma janela de 256 colunas antes do desenho das estátuas"}
            b.add("cenarios",slug,"Céu da terceira fase · camada de estrelas",picture,src,role="stage.background.sky",group=str(index),detail=detail)
            b.add("mapas",slug,"Tiles do céu da terceira fase",grid,src,group=str(index),detail=detail)
            return
        b.add("cenarios",slug,f"Cenário · fase interna {index}",picture,src,role="stage.map",group=str(index))
        b.add("mapas",slug,f"Mapa de tiles · fase interna {index}",grid,src,group=str(index))

    if game=="gradius":
        import graficos as g
        for i in range(1,13):
            def map1():
                vr=g.caracteres_de_la_fase(rom,i)
                grid=g.mapa_de_la_fase(rom,i)
                return g.dibuja_mapa(vr,grid),grid
            stage(i,map1)
            record("tiles",f"fase-{i:02d}",f"Caracteres · fase {i}",lambda:g.dibuja_juego_de_caracteres(g.caracteres_de_la_fase(rom,i),1))
        for jp,label in [(False,"Nemesis"),(True,"Gradius")]:
            record("telas","titulo-"+label,label+" · título",lambda:g.dibuja_pantalla(g.pantalla_del_titulo(rom,jp)),role="screen.title")
        record("telas","recordes","Tabela de recordes",lambda:g.dibuja_pantalla(g.pantalla_de_records(rom)[0]),role="screen.records")
        record("telas","placar","Painel de pontuação",lambda:g.dibuja_pantalla(g.pantalla_del_marcador(rom)),role="screen.hud")
    elif game=="gradius2":
        import dibuja as d,vram as v,enemigos as e,objetos as o,final,titulo
        for i in range(d.FASES):
            def map2():
                grid=d.filas_del_mapa(i)
                return d.pinta(grid,v.de_la_fase(i)),grid
            stage(i,map2)
            for t in sorted(e.tipos_de_la_fase(i)):
                if not e.se_dibuja(t):continue
                def enemy():
                    vr=v.sprites_de_la_fase(i)
                    f=e.ficha(t)
                    if t==1 or t==11 or 0x29<=t<=0x2d:
                        if t in (1,11):
                            obj=bloques.Ventana((1,2,3))(0x66d0+i) if t==1 else f[6]
                            cells=e.ficha_de_caracteres(obj,2,2)
                        else:
                            c=bloques.ventana_de(0)(0x5265+t-0x29)
                            cells=list(range(c,c+4))
                        img=Image.new("RGB",(16,16))
                        e.bloque(img.load(),vr,cells,2,2,0,0)
                        return img
                    if t==0x38:v.rachas(vr,bloques.Ventana((7,8,9)),0xbf6d,0x1e80)
                    number,c=e.dibujo_de_salida(t,i)
                    return tms_pose([(0,0,sprite16(vr,number),c)],d.PALETA)
                record("powerups" if 0x29<=t<=0x2d else "inimigos",f"tipo-{t:02x}-fase-{i:02d}",
                       f"Tipo 0x{t:02X} · fase {i} · aparência inicial",enemy,group=f"tipo-{t:02x}")
        for t in o.JEFES:
            for i in t[2]:
                def boss():
                    img=o.jefe(t[0],i,1)
                    return img.crop((4,4,img.width-4,img.height-4))
                record("chefes",f"tipo-{t[0]}-fase-{i}",f"Chefe {t[0]} · fase {i}",boss,group=str(t[0]))
        for jp in (False,True):
            for intro in (False,True):
                record("cenas" if intro else "telas",f"titulo-{int(jp)}-{int(intro)}",
                       ("Apresentação" if intro else "Título")+(" japonesa" if jp else " internacional"),
                       lambda:d.pinta(*titulo.pantalla(jp,intro)),role="screen.intro" if intro else "screen.title")
        for reward in range(3):
            record("cenas",f"final-{reward}",f"Tela de recompensa · {reward}",
                   lambda:d.pinta(*final.pantalla(reward)),role="screen.reward")
    elif game=="salamander":
        import armas as a,mundo,dibuja as d,textos as tx
        for k in range(a.N_PIEZAS):
            def equip():
                bits,c=a.pieza(k)
                image=Image.new("RGB",(40,8))
                for j in range(5):a.pinta_caracteres(image,8*j,0,bits[8*j:8*j+8],[c]*8)
                return image
            record("hud",f"arma-{k:02d}",f"Indicador de arma {k}",equip)
        for t in a.TIPOS:
            def capsule():
                vr=a.objeto(t)
                img=Image.new("RGB",(16,16))
                for j in range(4):
                    i=(0x24+j)*8
                    a.pinta_caracteres(img,(j%2)*8,(j//2)*8,vr[0x2000+i:0x2008+i],vr[i:i+8])
                return img
            name=["S.STOP","O.HOLD","SPARK","tipo 4","transferência de jogador","O.CHAIN"][t-1]
            record("powerups",f"objeto-{t}",name,capsule)
        for n in range(1,8):
            def smap():
                class Png(io.BytesIO): name="world.png"
                buf=Png()
                mundo.png(n,buf,1)
                img=Image.open(io.BytesIO(buf.getvalue())).copy()
                cells,_=mundo.simula(n)
                return img,[[x,y,*v] for (x,y),v in sorted(cells.items())]
            stage(n,smap)
        for tag,k,addr,lines in tx.todos():
            b.add("textos",f"roteiro-{tag}-{k}",f"Roteiro {tag} {k}","\n".join(lines),
                  msx_source(15,addr,None),role="text.script",group=str(tag))
        for n,operation,sub,planet in tx.rotulos():
            b.add("textos",f"operacao-{n}",operation,"\n".join([operation,sub,planet]),
                  [msx_source(10,0x8a6a+2*n,2),msx_source(15,0xbf0b+2*n,2)],role="text.stage")
    else:
        import dibuja as d,textos as tx
        for i in range(1,12):
            def n3map():
                columns=d.columnas(i)
                if columns:return d.pinta(i),columns
            stage(i,n3map)
        ranges=read(base(row)/"ReverseEngineering"/row["id"]/"ranges.json")
        for f in ranges:
            name=f["symbol"]
            if not name.startswith(("texto","letras")):continue
            bank,addr=f["bank"],f["cpu"]
            lines,_=tx.lee(bloques.ventana_de(bank),addr,not name.startswith("letras"))
            b.add("textos",f"p{bank:02d}-{addr:04x}",f"Texto 0x{addr:04X}","\n".join(t for dest,t in lines),
                  msx_source(bank,addr,f["length"]),role="text.script",detail={"lines":lines})
    b.finish()

if __name__=="__main__":run(sys.argv[1])

