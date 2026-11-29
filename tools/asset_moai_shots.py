"""O projétil que sai das estátuas. A escolha da ficha é lida no código que realmente cria o tiro."""
import sys
import numpy as np
from PIL import Image
from asset_rom import AssetBook, ROOT, corpus, read, msx_source, sprite16, tms_pose
from asset_msx_scenes import Reads
from asset_nes_classic import compose
from graphics import palette_nes, tiles_nes
from nes_maps import once


def msx(row):
    b=AssetBook(row,"tiros-moais")
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius/tools"))
    import graficos as g
    rom=Reads(b.raw);rom.reset();vr=bytearray(16384);stage=3
    by=lambda cpu:8192+(cpu&8191)
    actor=g.lee(rom,1,0x60b3)
    assert b.raw[by(0x60b2):by(0x60b2)+2]==bytes((0x3e,14)) and actor==14
    tbl=g.lee_palabra(rom,1,0x6af6)+4*actor
    raw=b.raw[by(tbl):by(tbl)+4];assert raw[0]==0
    assert g.lee(rom,0,0x424c)==0x11
    initial=g.lee_palabra(rom,0,0x424d)
    g.descomprime(rom,vr,g.banco_de(initial,g.GRAFICOS),initial,0x1800)
    for i in (0,3):
        ent=0x42ad+6*stage+i;address=g.lee_palabra(rom,0,ent);dst=0x1800+8*g.lee(rom,0,ent+2)
        g.descomprime(rom,vr,g.banco_de(address,g.GRAFICOS),address,dst)
    art=tms_pose([(0,0,sprite16(vr,raw[1]),raw[2])],g.PALETA);assert art.getbbox()
    emit=msx_source(1,0x60b2,5)
    src={"create":emit,"descriptor":msx_source(1,tbl,4),"sprite_loads":rom.ranges(),"aim_routine":msx_source(1,0x6c57,32),
         "oam_writer":msx_source(0,0x488d,21)}
    item=b.add("tiros","aro-do-moai","Moai · aro disparado contra a nave",art,src,role="enemy.moai.shot",
               detail={"actor":actor,"pattern":raw[1],"colour":raw[2],"stage":3,"pattern_bytes":bytes(sprite16(vr,raw[1])).hex()})
    poses=read(b.root/"index-moais.json")["assets"]
    for typ in range(3,7):
        a=next(a for a in poses if a.get("details",{}).get("type")==typ and a["details"]["state"]=="aberto")
        with Image.open(ROOT/a["file"]) as f:face=f.convert("RGBA")
        sx,sy=a["details"]["shot_origin_relative_xy"];sy+=1
        ox,oy=[8*n for n in a["details"]["tile_origin_relative"]]
        x0=min(ox,sx);y0=min(oy,sy);x1=max(ox+face.width,sx+16);y1=max(oy+face.height,sy+16)
        out=Image.new("RGBA",(x1-x0,y1-y0));out.alpha_composite(face,(ox-x0,oy-y0));out.alpha_composite(art,(sx-x0,sy-y0))
        b.add("ataques",f"moai-{typ}-disparo",f"Moai {typ-2} · origem do aro",out,
              {**src,"body_asset":a["id"],"shot_asset":item["id"],"muzzle":a["source"]["gun_vector"]},role="enemy.moai.muzzle",
              detail={"origin":[x0,y0],"sprite_origin":[sx,sy],"SAT_xy":[sx,sy-1],"type":typ,
                      "scope":"posição de criação do projétil e boca aberta, antes do primeiro deslocamento"})
    b.finish()


def nes(row):
    b=AssetBook(row,"tiros-moais");start=row["prg_start"];d=b.raw[start:start+row["prg_size"]]
    find=lambda h:once(d,bytes.fromhex(h))
    word=lambda pc:int.from_bytes(d[pc-0x8000:pc-0x8000+2],"little")
    at=lambda pc:d[pc-0x8000]
    phys=lambda pc:start+pc-0x8000
    choose=find("a000bd0c011005c990b001c8")
    shots=word(choose+15);flags=word(choose+21)
    assert [at(choose+i) for i in (14,20)]==[0xb9,0xb9] and at(flags+1)==1
    ring=at(shots+1);small=at(shots)
    align=find("a56438e9708564");moais=read(b.root/"index-moais.json")["assets"]
    proof=next(a for a in moais if a["category"]=="inimigos")["source"]
    values={e["wave_bytes"][1] for a in moais if a["category"]=="inimigos" for e in a["details"]["instances"]}
    assert sorted(v-at(align+4) for v in values)==[128,129,130,131]
    entries=read(b.root/"index-cnrom.json")["assets"]
    cells=[a for a in entries if a["category"]=="metasprites"]
    for s in range(1,8):
        stage=next(a for a in entries if a["category"]=="mapas" and a["id"].endswith(f"/fase-{s}"))
        bank=stage["source"]["chr_bank"];chrfile=row["chr_start"]+bank*8192
        tiles=tiles_nes(b.raw[chrfile:chrfile+8192])
        for rec in (small,ring):
            if rec==ring and s!=3:continue
            template=next(a for a in cells if a["details"]["record"]==rec and bank in a["details"]["banks"])
            src=template["source"];palfile=src["palette"]["file_offset"]
            assert b.raw[palfile:palfile+2]==bytes((63,16))
            pal=np.frombuffer(b.raw[palfile+2:palfile+18],np.uint8)
            parts=template["details"]["parts_y_tile_attr_x"];im=compose(parts,tiles,pal,palette_nes())
            if not im.getbbox():continue
            ring_case=rec==ring
            proofsrc={"shot_table_entry_file":phys(shots+int(ring_case)),"selector_code_file":phys(choose),
                      "stage_chr_file":chrfile,"palette_file":palfile,"record":src,"metasprite_asset":template["id"]}
            if ring_case:proofsrc.update(wave_decode_file=phys(align),stage3_actor_file=proof["spawn_file"],firing_states=proof["mouth_writer_file"])
            key="aro-do-moai" if ring_case else f"tiro-inimigo-fase-{s}"
            b.add("tiros",key,"Moai · aro disparado contra a nave" if ring_case else f"Projétil inimigo comum · gráficos da fase {s}",
                  im,proofsrc,role="enemy.moai.shot" if ring_case else "enemy.projectile",
                  detail={"stage":s,"record":rec,"parts_y_tile_attr_x":parts,"object_attribute_or":0,
                          "scope":"ficha e paleta-base de jogo no banco gráfico da fase"})
    b.finish()


if __name__=="__main__":
    for r in corpus():
        if r["game"]=="gradius" and (len(sys.argv)==1 or sys.argv[1] in r["id"]):
            (msx if r["platform"]=="MSX" else nes)(r)

