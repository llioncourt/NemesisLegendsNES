"""Braço do cérebro da primeira fase. Usa o ator pai 25, o encadeamento de atores 1F e suas fichas OAM."""
import sys
from asset_rom import AssetBook, corpus, read, signed
from asset_nes_banked import u16
from asset_nes_boss_layers import palette_and_chr
from asset_nes_classic import compose
from graphics import tiles_nes, palette_nes


def run(row):
    b=AssetBook(row,"tentaculo");raw=b.raw;j=row["region"]=="Japan"
    fixed=lambda pc:row["prg_start"]+row["prg_size"]-16384+pc-0xc000
    tab=0xd269 if j else 0xd595
    mapper=0xe5ba if j else 0xe6b4
    bank=raw[fixed(mapper)]&7
    of=lambda cpu:row["prg_start"]+bank*16384+cpu-0x8000
    def imm(pc,op):
        assert raw[of(pc)]==op
        return raw[of(pc)+1]
    def addr(pc,op):
        assert raw[of(pc)]==op
        return u16(raw,of(pc)+1)
    parent=u16(raw,fixed(tab+2*0x25));child=u16(raw,fixed(tab+2*0x1f))
    create=0x8c2f if j else 0x8bd8
    assert create in [u16(raw,of(parent+2*k)) for k in range(1,14)]
    variants=[imm(create,0xa9),imm(create+4,0xa9)]
    attach=0x8c6d if j else 0x8c16
    assert addr(create+11,0x20)==attach and imm(create+42,0xa9)==0x1f
    dy_even=imm(attach+3,0xa9);dy_odd=signed(imm(attach+7,0xa9));dx=imm(attach+19,0x69)
    init=0x8595 if j else 0x851b
    assert u16(raw,of(child+2))==init
    count=imm(init+49,0xa0)
    delays_pc=0x86a5 if j else 0x862b
    delays_at=addr(delays_pc,0xb9);delays=list(raw[of(delays_at):of(delays_at)+count+1])
    vec_pc=0x86ea if j else 0x8670
    vec_y=addr(vec_pc,0xb9);vec_x=addr(vec_pc+10,0xb9)
    art=0x88c8 if j else 0x885c
    body=imm(art,0xa0);angle_add=imm(art+11,0x69);mask=imm(art+13,0x29)
    assert raw[of(art+15):of(art+18)]==bytes((0x4a,0x4a,0x18))
    tip_start=imm(art+18,0x69)
    angle_tab=addr(0x8738 if j else 0x86be,0xb9)
    variants_info={}
    for v in variants:
        variants_info[str(v)]={"anchor_xy":[dx,dy_odd if v&1 else dy_even],
                               "extension_step_xy":[signed(raw[of(vec_x+2*v)]),signed(raw[of(vec_y+2*v)])],
                               "angle":raw[of(angle_tab+v)],"behind_background":bool(v&1)}
    assert all(v["extension_step_xy"]==[-1,0] for v in variants_info.values())
    assert variants==[3,2] and len(delays)==7 and delays==list(range(0,97,16))
    data=read(b.root/"index-bancos.json")["assets"]
    templates={a["details"]["record"]:a for a in data if a["category"]=="metasprites" and a["details"]["stage"]==1}
    patterns,pal,gfx=palette_and_chr(b,1);tiles=tiles_nes(patterns);master=palette_nes()
    get=lambda ident:templates[ident]["details"]["parts_y_tile_attr_x"]
    def picture(parts):return compose(parts,tiles,pal[16:],master)
    angles=[tip_start+(((an+angle_add)&mask)>>2) for an in range(mask+1)]
    selectors=fixed(tab+2*0x25),fixed(tab+2*0x1f)
    source={"parent_and_arm_dispatch_files":selectors,"stage_mapper_file":fixed(mapper),"child_creation_file":of(create),
            "attachment_xy_file":of(attach),"count_instruction_file":of(init+49),"startup_waits_file":of(delays_at),
            "art_selector_file":of(art),"default_angles_file":of(angle_tab),"extension_xy_table_file":of(vec_y),
            "graphics":gfx}
    for rec in sorted({body,*angles}):
        dirs=[i for i,n in enumerate(angles) if n==rec]
        b.add("pecas-chefes",f"cerebro-braco-ficha-{rec:02x}","Cérebro · "+("elo do braço" if rec==body else f"ponta · ficha {rec:02X}"),
              picture(get(rec)),{**source,"record":templates[rec]["source"]},role="boss.arm.link" if rec==body else "boss.arm.tip",
              detail={"record":rec,"angle_bins":dirs,"parts":get(rec)})
    v=2;state=variants_info[str(v)];tip=angles[state["angle"]]
    scope=("Extensão reta do braço dianteiro até a primeira mira. As posições são relativas ao ponto de fixação. "
           "Cada quadro usa o marco local de 16 passos dos elos. O braço traseiro tem prioridade e oclusão próprias.")
    for k in range(1,count+1):
        reach=delays[k]
        centers=[(max(0,reach-delay)*state["extension_step_xy"][0],0) for delay in delays[:k]]+[(0,0)]
        records=[tip]+[body]*(len(centers)-1)
        parts=[(yy+y,t,c,xx+x) for (xx,yy),rec in zip(centers,records) for y,t,c,x in get(rec)]
        b.add("chefes",f"fase-1-cerebro-braco-{k}",f"Cérebro · braço estendido {reach} pixels",picture(parts),
              {**source,"records":[templates[r]["source"] for r in (body,tip)]},role="boss.arm.extension",
              detail={"reach_px":reach,"attaches_to_parent_xy":state["anchor_xy"],"centers_xy":centers,"records":records,
                      "stage":1,"scope":scope})
    b.add("sequencias-chefes","fase-1-tentaculos","Braços do cérebro · montagem e seletores",
          {"stage":1,"child_object":31,"boss_object":37,"variants":variants_info,"waits":delays,"angles_to_record":angles,
           "link_record":body,"scope":scope},source,role="boss.arm.selectors")
    b.finish()


if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="NES" and r["game"]=="salamander" and (len(sys.argv)==1 or sys.argv[1] in r["id"]):run(r)

