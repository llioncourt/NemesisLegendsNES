"""Reconstrução por revisão SHA-256, com decodificadores independentes dos emuladores."""
import argparse
import gzip
import importlib
import json
import re
import shutil
import sys
from pathlib import Path
from common import *

def initialize(row):
    source=(ROOT/row["rom"]).read_bytes()
    package=ROOT/"vendor"/("msx-"+row["game"])
    make=(package/"Makefile").read_text(encoding="utf-8")
    expected=re.search(r"(?m)^SHA\s*=\s*([0-9a-f]{64})",make)[1]
    assert sha(source)==row["sha256"]==expected
    filename=re.search(r"(?m)^ROM\s*=\s*(\w+\.rom)",make)[1]
    write(package/filename,source)
    if row["game"]=="salamander":
        neighbor=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius2")
        write(ROOT/"vendor/NEMESIS2_DISAM/nemesis2.rom",(ROOT/neighbor["rom"]).read_bytes())
    sys.path.insert(0,str(package/"tools"))
    return source,package

def bank_analysis(row,rom,package):
    pages=importlib.import_module("paginas")
    code=base(row)/"ReverseEngineering"/row["id"]
    code.mkdir(parents=True,exist_ok=True)
    assembler=next((ROOT/"vendor/sjasmplus").rglob("sjasmplus.exe"))
    ranges=[];symbols=[];check=[]
    for bank in range(len(rom)//8192):
        tag=f"p{bank:02d}"; org=pages.ORG[bank]
        src=next((package/"src").glob("*_"+tag+".asm"))
        local=code/src.name
        data=rom[bank*8192:(bank+1)*8192]
        write(local,src.read_bytes())
        out=code/(tag+".rebuilt.bin")
        launch([assembler,"--nologo","--raw="+str(out),local],log=ROOT/"logs"/(row["id"]+"-"+tag+"-assemble.log"))
        rebuilt=out.read_bytes()
        if rebuilt!=data: raise ValueError(f"Banco {tag} divergiu")
        write(code/(tag+".bin"),data)
        check.append({"bank":bank,"origin":org,"size":len(data),"sha256":sha(data),"reassembled":sha(rebuilt),"listing":rel(local)})
        upstream_notes=package/"src"/(tag+".notes");notes=code/(tag+".notes")
        write(notes,upstream_notes.read_bytes())
        for line in notes.read_text(encoding="utf-8").splitlines():
            d=re.match(r"^D\s+(0x[\da-f]+)\s+(0x[\da-f]+)\s+(\S+)\s*(.*)",line,re.I)
            if d:
                a,z=int(d[1],16),int(d[2],16);o=bank*8192+a-org
                if not (org<=a<z<=org+8192):raise ValueError(line)
                ranges.append({"id":f"{row['id']}:data:{o:06x}","rom_id":row["id"],"bank":bank,"cpu":a,"offset":o,"length":z-a,"symbol":d[3],"comment_es":d[4],"sha256":sha(rom[o:o+z-a]),"source":rel(notes),"method":"annotated range in byte-reassembled bank"})
            s=re.match(r"^([LCB])\s+(0x[\da-f]+)\s+(.*)",line,re.I)
            if s:
                symbols.append({"bank":bank,"cpu":int(s[2],16),"offset":bank*8192+int(s[2],16)-org,"type":s[1],"description_es":s[3]})
    dump(code/"ranges.json",ranges);dump(code/"symbols.json",symbols)
    dump(base(row)/"Validation"/row["id"]/"reassembly.json",check)
    return ranges

def write_grid(path,grid):
    write(path,gzip.compress(json.dumps(grid,separators=(",",":"),ensure_ascii=False).encode(),mtime=0))

def extract(row,rom,package):
    b=base(row); game=row["game"]; rid=row["id"]
    paths={}
    for key,folder in {"maps":"Stages/Maps","spawn":"Stages/Spawns","tiles":"Graphics/Tiles","ui":"Graphics/UI","enemies":"Entities/Enemies","boss":"Entities/Bosses","weapons":"Entities/Weapons","player":"Entities/Player","capsule":"Entities/PowerUps","text":"Text/Original","sprites":"Graphics/Sprites"}.items():
        paths[key]=b/folder/rid;paths[key].mkdir(parents=True,exist_ok=True)
    index=[];stages=[]
    def stage(n,pixels,grid,basis,scheme="tile_rows",extra=None):
        ident=f"{rid}:stage:{n:02d}"; stem=paths["maps"]/f"stage-{n:02d}"
        if pixels is not None:pixels.save(stem.with_suffix(".png"))
        out=stem.with_suffix(".json.gz")
        write_grid(out,{"id":ident,"grid_format":scheme,"source":basis,"data":grid,**(extra or {})})
        stages.append({"id":ident,"rom_id":rid,"category":"stage","slot":n,"image":rel(stem.with_suffix(".png")),"data":rel(out),"source":basis,"method":"decode ROM tables","dimensions_px":list(__import__("PIL.Image",fromlist=["Image"]).open(stem.with_suffix(".png")).size),"revision_sha256":row["sha256"]})
    if game=="gradius":
        g=importlib.import_module("graficos")
        for n in range(1,13):
            vr=g.caracteres_de_la_fase(rom,n);grid=g.mapa_de_la_fase(rom,n)
            stage(n,g.dibuja_mapa(vr,grid),grid,"p00:$46E1; stage pattern lists p05:$92E3/$92FB/$9313")
            write(paths["tiles"]/f"stage-{n:02d}.vram",bytes(vr))
            g.dibuja_juego_de_caracteres(vr).save(paths["tiles"]/f"stage-{n:02d}.png")
        for jp in (False,True):
            vr=g.pantalla_del_titulo(rom,jp);g.dibuja_pantalla(vr).save(paths["ui"]/("title-jp.png" if jp else "title-intl.png"))
        g.dibuja_pantalla(g.pantalla_de_records(rom)[0]).save(paths["ui"]/"records.png")
        g.dibuja_hoja_de_sprites(g.caracteres_de_la_fase(rom,1)).save(paths["sprites"]/"patterns-stage01.png")
    elif game=="gradius2":
        import dibuja as d, vram as v, enemigos as e, objetos as o, nave, final, titulo
        for n in range(d.FASES):
            grid=d.filas_del_mapa(n);vr=v.de_la_fase(n)
            stage(n,d.pinta(grid,vr),grid,"bank 13:$7900; bank 0:$5557/$494A; reader p00:$4889")
            write(paths["tiles"]/f"stage-{n:02d}.vram",bytes(vr))
            e.hoja_de_la_fase(n,1).save(paths["enemies"]/f"stage-{n:02d}.png")
            spawn=o.lista_de_la_fase(n)
            dump(paths["spawn"]/f"stage-{n:02d}.json",{"rom_id":rid,"stage":n,"reader":"p02:$8879","table":"p12:$BA12","fields":["class","x","y","IX+0B","second_loop"],"objects":spawn,"enemy_types":sorted(e.tipos_de_la_fase(n))})
        o.main(["objetos",str(paths["boss"])])
        nave.hoja(1).save(paths["player"]/"ships.png");e.hoja_de_recogidas(1,1).save(paths["capsule"]/"capsules.png")
        final.main(["final","png",str(paths["ui"]),"--escala","1"])
        titulo.main(["titulo","png",str(paths["ui"]/"title.png"),"--escala","1"])
    elif game=="salamander":
        import mundo as m, enemigos as e, nave, armas, textos, dibuja as d
        for n in range(1,8):
            p=paths["maps"]/f"stage-{n:02d}.png";m.png(n,str(p),1)
            cells,view=m.simula(n)
            stage(n,None,[[x,y,*val] for (x,y),val in sorted(cells.items())],"tools/mundo.py GUION; p00 scrolling routines; per-stage map in banks 13–15","sparse_x_y_tile_scroll",{"end_camera":view,"segments":m.GUION[n],"route":d.recorrido(n)})
            seen=e.fotogramas(n)
            if seen:
                try: e.png(n,str(paths["enemies"]/f"stage-{n:02d}.png"),1)
                except ValueError as exc:
                    if "empty" not in str(exc): raise
            dump(paths["enemies"]/f"stage-{n:02d}.json",{"rom_id":rid,"stage":n,"method":"frames observed in openMSX enemy RAM","frames":seen})
        import bloques as blocks
        win=blocks.ventana_de(1)
        descriptors=[{"type":t,"cpu":0x6c5d+7*t,"raw":[win(0x6c5d+7*t+j) for j in range(7)],"init_cpu":win.w(0x66c1+2*(t-1))} for t in range(1,66)]
        dump(paths["enemies"]/"dispatch.json",{"rom_id":rid,"bank":1,"entries":descriptors,"reader":"p01:65F2, p01:66BE; enemy types 1–65"})
        nave.png(str(paths["player"]/"ships.png"),1);armas.png(str(paths["weapons"]))
        dump(paths["text"]/"scripts.json",{"rom_id":rid,"pointer_bank":15,"scripts":textos.todos(),"labels":textos.rotulos(),"origin":"leitura da ROM por tabela de fontes"})
    else:
        import dibuja as d, nave, sprites, textos
        for n in range(1,12):
            cols=d.columnas(n)
            if not cols:continue
            stage(n,d.pinta(n),cols,"p23–25:$946F, $5FFE, $6015; scroll-script","scroll_column_and_tiles")
            sprites.png(n,str(paths["sprites"]/f"stage-{n:02d}.png"),1)
        nave.png(str(paths["player"]/"ships.png"),1)
        dump(paths["text"]/"scripts.json",{"rom_id":rid,"scripts":textos.todos(),"fields":["bank","cpu","vram_address_and_text"],"origin":"leitura da ROM por tabela de fontes"})
    dump(paths["maps"]/"index.json",stages)
    return stages

def main():
    ap=argparse.ArgumentParser();ap.add_argument("game");a=ap.parse_args()
    r=next(x for x in corpus() if x["platform"]=="MSX" and x["game"]==a.game)
    rom,p=initialize(r)
    ranges=bank_analysis(r,rom,p)
    stages=extract(r,rom,p)
    print(r["id"],len(ranges),"ranges",len(stages),"maps")
if __name__=="__main__":
    main()
