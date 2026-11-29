"""Releitura das doze tabelas, das matrizes 2×2, das duas tabelas de cor/padrão e dos sprites de tiro."""
from collections import Counter
from functools import lru_cache
import sys
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,dump,read


def run():
    r=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius2");root=base(r)/"AssetsROM"/r["id"];raw=(ROOT/r["rom"]).read_bytes()
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius2/tools"))
    import bloques as B,vram as V,dibuja as D
    assert B.ROM==raw
    imgs={i["id"]:i for nm in ("torretas-e-disparos","inimigos-de-cenario") for i in read(root/("index-"+nm+".json"))["assets"]}
    pos=lambda bank,a:8192*bank+(a&8191);word=lambda p:raw[p]+256*raw[p+1];counts=Counter()
    for stage in range(12):
        a=imgs[r["id"]+f"/ondas/montagens-torretas-fase-{stage:02d}"];model=read(ROOT/a["file"]);pp=pos(14,0x9554)+2*stage;q=pos(14,word(pp))
        v=V.de_la_fase(stage);v=V.sprites_de_la_fase(stage,v)
        @lru_cache(None)
        def shape(ptr,y):
            pixels=np.zeros((16,16,4),np.uint8)
            for j in range(16):
                screen_row=y+j//8
                for k in range(16):
                    code=raw[ptr+2*(j//8)+k//8];address=(screen_row//8%3)*2048+8*code+j%8
                    pn=v[V.DIBUJOS+address];pair=v[V.COLORES+address];c=pair>>4 if pn&(128>>(k%8)) else pair&15
                    pixels[j,k]=[*D.PALETA[c],255 if c else 0]
            return pixels
        for e in model["placements"]:
            distance=word(q);flag=raw[q+2];row=flag&31;mount=2*bool(flag&32)+int(flag&64==0)
            assert (distance,flag,row,mount,q)==(e["trigger_scroll_column"],e["flag"],e["tile_row"],e["mounting"],e["source"]["file_offset"])
            ptr=pos(1,0x676c+mount) if stage==6 else pos(1,0x66d0+12*mount+stage)
            for j,key in enumerate(e["graphic_by_selector"]):
                n=raw[ptr]+j;p=pos(8,word(pos(8,0x9da5)+2*n))
                with Image.open(ROOT/imgs[key]["file"]) as art:assert np.array_equal(shape(p,row),np.asarray(art.convert("RGBA")))
                counts["placement_pose_checks"]+=1
            q+=3;counts["placements"]+=1
        assert word(q)==65535;counts["native_lists"]+=1
        if stage!=6:
            for heading,draw in enumerate(model["selector"]["by_angle_byte"]):
                magnitude=min(heading,256-heading);expected=sum(magnitude<21*k for k in range(1,6))
                assert draw==expected;counts["angle_checks"]+=1
        if model["bullet"]:
            key=imgs[model["bullet"]];t=raw[pos(2,0x93e4)];ink=raw[pos(2,0x93e7)];pat=6144+8*(t&252)
            expected=np.zeros((16,16,4),np.uint8)
            for y in range(16):
                for x in range(16):
                    if v[pat+16*(x//8)+y]&(128>>(x%8)):expected[y,x]=[*D.PALETA[ink],255]
            with Image.open(ROOT/key["file"]) as art:assert np.array_equal(expected,np.asarray(art.convert("RGBA")))
            counts["projectile_images"]+=1
    from asset_rom import AssetBook
    from asset_nes_boss_layers import palette_and_chr
    from graphics import palette_nes
    nes=next(c for c in corpus() if c["platform"]=="NES" and c["game"]=="gradius2")
    b=AssetBook(nes,"bala-da-torreta");t={a["id"]:a for a in read(b.root/"index-bala-da-torreta.json")["assets"]}
    f=read(ROOT/(next(a for a in t.values() if a["category"]=="ataques"))["file"])
    rawnes=b.raw
    assert rawnes[nes["prg_start"]+3*8192+(0xb2c7&8191)]==f["parameter"]==0
    for context in f["graphics_contexts"]:
        data,pal,g=palette_and_chr(b,context["stage"],context["scroll"])
        for mask,k in zip(f["attributes_by_global_phase"],context["frames"],strict=True):
            a=t[k];record=a["source"]["record"];p=record["file_offset"]
            # O registro 8F é compacto: o primeiro byte codifica a contagem; as peças do jogo conservam o índice nativo.
            assert a["details"]["attribute"]==mask and len(a["details"]["parts_y_tile_attr_x"])==1
            dy,tile,ink,dx=a["details"]["parts_y_tile_attr_x"][0]
            assert tile in rawnes[p:p+record["length"]]
            expected=np.zeros((16,8,4),np.uint8);master=palette_nes()
            for yy in range(16):
                native_y=15-yy if ink&128 else yy
                n=(tile&1)*256+(tile&254)+native_y//8;src=n*16+native_y%8
                for xx in range(8):
                    bit=xx if ink&64 else 7-xx
                    val=((data[src]>>bit)&1)+2*((data[src+8]>>bit)&1)
                    if val:expected[yy,xx]=[*master[pal[16+4*(ink&3)+val]&63],255]
            with Image.open(ROOT/a["file"]) as art:assert np.array_equal(expected,np.asarray(art.convert("RGBA")))
            counts["NES_projectile_context_poses"]+=1
    dump(ROOT/"Comparacao/verificacao-torretas-gradius2-msx.json",{"rom":r["sha256"],"results":dict(counts)})
    print("Torretas de Gradius 2 MSX",dict(counts),flush=True)
if __name__=="__main__":run()

