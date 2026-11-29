"""Asas, cabeça e patas da ave de fogo na primeira fase do Gradius II Famicom."""
import numpy as np
from asset_rom import AssetBook, corpus
from asset_nes_banked import u16
from asset_nes_boss_layers import palette_and_chr, tile_picture, crop_grid
from cartridge_terrain import Layout


def run():
    row=next(r for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius2")
    book=AssetBook(row,"ave-de-fogo")
    raw=book.raw
    layout=Layout(row,0)
    def fixed(addr):return row["prg_start"]+row["prg_size"]-16384+(addr-0xc000)
    bank=raw[fixed(0xfd5a)]&15
    def off(addr):return row["prg_start"]+bank*8192+(addr&8191)
    def word(addr):return u16(raw,off(addr))
    def arg(pc,op):
        assert raw[off(pc)]==op
        return word(pc+1)
    phase_tables=[arg(pc,0xb9) for pc in (0x8c33,0x8c05,0x8c21)]
    init_table=arg(0x8ac2,0xb9)
    native_page=13
    origin=layout.render_page(native_page)
    assert layout.two_planes and layout.seq[20:22]==[native_page]*2
    cols=[palette_and_chr(book,1,21*256+x) for x in (0x11,0xf0)]
    patterns,pal,meta=cols[0];assert patterns==cols[1][0] and np.array_equal(pal,cols[1][1])
    # Plane 0 lies at $2000, plane 1 at $2800, as independently shown by the
    # close correspondences of the default head patches to both underlying maps.
    base_tiles=origin[0].reshape(2,30,32)
    base_attrs=origin[1].reshape(2,30,32)
    blank=origin[2].reshape(2,30,32).astype(bool)
    def patch(addr,tiles,attrs):
        start=off(addr);n=raw[start]
        if n==255:return {"file_offset":start,"length":1,"writes":0}
        pos=start+1;end=pos+n;writes=0
        while pos<end:
            dest=256*raw[pos]+raw[pos+1];cnt=raw[pos+2];pos+=3
            assert 0x2000<=dest<0x2c00 and dest&0x400==0 and cnt>0
            for j in range(cnt):
                a=dest+j;t=raw[pos+j];plane=(a>>11)&1;within=a&1023
                if within<960:
                    y,x=divmod(within,32)
                    tiles[plane,y,x]=t
                else:
                    y,x=divmod(within-960,8)
                    for part in range(4):
                        yy=y*4+(part//2)*2;xx=x*4+(part%2)*2
                        attrs[plane,yy:yy+2,xx:xx+2]=(t>>(part*2))&3
                writes+=1
            pos+=cnt
        assert pos==end
        return {"file_offset":start,"length":n+1,"writes":writes}
    ref_table=u16(raw,fixed(0xf810+2*0x3b))
    assert word(ref_table+2)==0x87f0
    phases=raw[off(0x8bd3)];flip=arg(0x8b6e,0x59);control=raw[off(0x8810)]
    assert [((control^raw[off(flip+i)])&2)//2 for i in range(phases)]==[1,0,1]
    actor_eye=raw[off(0x8843)]
    assert actor_eye==2 and phases==3
    feet_table=arg(0x896b,0xb9)
    head_table=arg(0x89e7,0xb9)
    feet_choices=list(raw[off(feet_table):off(feet_table)+4]);head_choices=list(raw[off(head_table):off(head_table)+2])
    assert feet_choices[-1]==0
    poses=sorted({(0,t) for t in feet_choices+[actor_eye]}|{(t,feet_choices[-1]) for t in head_choices})
    assert len(poses)==5
    for phase in range(phases):
        for head,feet in poses:
            tiles=base_tiles.copy();attrs=base_attrs.copy()
            refs=[patch(word(init_table),tiles,attrs)]
            refs.append(patch(word(phase_tables[0]+2*phase),tiles,attrs))
            ref1=patch(word(phase_tables[1]+8*phase+2*head),tiles,attrs)
            ref2=patch(word(phase_tables[2]+8*phase+2*feet),tiles,attrs)
            plane=((control^raw[off(flip+phase)])&2)//2
            t=tiles[plane];valid=(t!=0)&blank[plane]
            piece,box=crop_grid((t,attrs[plane],blank[plane]),valid)
            img=tile_picture(*piece,patterns,pal,True)
            sample=img.convert("RGBA")
            assert sum(n for n,c in sample.getcolors(32768) if c[3] and max(c[:3])>40)>550
            source=dict(meta,actor_dispatch_file=fixed(0xf810+2*0x3b),state_table_file=off(ref_table),
                        graphics_reader_file=off(0x8c3d),plane_selection_file=off(0x8b69),
                        page_order_file=layout.offset(layout.order)+21,native_page=native_page,
                        static_patches=refs,head_patch=ref1,feet_patch=ref2,head_selectors_file=off(head_table),feet_selectors_file=off(feet_table),
                        grid_file=layout.page_meta[native_page]["rom_offset"])
            book.add("chefes",f"fase-1-ave-asa-{phase}-cabeca-{head}-patas-{feet}",
                f"Ave de fogo · asa {phase+1} · cabeça {head+1} · patas {feet+1}",img,source,role="boss.bird.background",
                detail={"stage":1,"wing":phase,"head":head,"feet":feet,"nt_plane":plane,"box_tiles":box,
                        "scope":"poses dos três seletores de desenho. A combinação durante o combate segue os contadores de ataque."})
    book.finish()

if __name__=="__main__":run()

