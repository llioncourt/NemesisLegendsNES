"""Gradius 2 MSX. Aparições, mira e projétil das peças de cenário do tipo 1 em todas as doze tabelas."""
import sys
from asset_rom import AssetBook,ROOT,corpus,read,msx_source,sprite16,tms_pose
from asset_msx_scenes import Reads


def run():
    row=next(r for r in corpus() if r["game"]=="gradius2" and r["platform"]=="MSX");b=AssetBook(row,"torretas-e-disparos")
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius2/tools"))
    import bloques as B,vram as V,dibuja as D
    assert B.ROM==b.raw
    raw=Reads(b.raw);raw.reset();B.ROM=raw
    v1=B.Ventana((1,2,3));v14=B.Ventana((13,14,15));v8=B.Ventana((7,8,9))
    def verify(v,a,h):assert bytes(v(a+i) for i in range(len(bytes.fromhex(h))))==bytes.fromhex(h),(hex(a),h)
    verify(v1,0x6571,"3e f8");verify(v1,0x6582,"21 54 95");verify(v1,0x65fa,"fe 80 38 02 ed 44")
    verify(v1,0x6600,"01 05 05 d6 15");verify(v1,0x6612,"21 d0 66");verify(v1,0x673d,"21 6c 67")
    verify(v1,0x6664,"cd 8f 93");verify(v1,0x672f,"c3 8f 93");verify(v1,0x93e3,"36 54 2c 36 09")
    verify(v1,0x9390,"c6 08");assert v1(0x6608)==0x10
    table=v1.w(0x6583);shape_directory=v1.w(0x6613);special=v1.w(0x673e);complete={}
    existing=read(b.root/"index-inimigos-de-cenario.json")["assets"]
    for a in existing:
        if a["role"]!="enemy.turret.aim":continue
        d=a["details"]
        for e in d["instances"]:
            k=(d["stage"],e["file"],d["aim"]);assert k not in complete;complete[k]=a
    div=v1(0x6604);limit=v1(0x6601);half=v1(0x65fb)
    by_angle=[max(0,limit-((v if v<half else (-v)&255)//div)) for v in range(256)]
    special_states={"closed_target_left":0,"open_target_left":1,"closed_target_right":2,"open_target_right":3}
    for stage in range(12):
        source=msx_source(14,table+2*stage,2);pc=v14.w(table+2*stage);begin=pc;group=[]
        while v14.w(pc)!=65535:
            distance=v14.w(pc);bits=v14(pc+2);side=(2 if bits&32 else 0)+int(not bool(bits&64))
            entry=msx_source(14,pc,3);rect=[complete[stage,entry["file_offset"],i] for i in range(4 if stage==6 else 6)]
            basevalue=v1(special+side if stage==6 else shape_directory+side*12+stage)
            for i,a in enumerate(rect):
                idx=basevalue+i;assert a["details"]["side"]==side and a["details"]["native_shape"]==idx
                ptr=v8.w(0x9da5+idx*2);assert sum(a["details"]["tiles"],[])==[v8(ptr+j) for j in range(4)]
            group.append({"source":entry,"trigger_scroll_column":distance,"tile_row":bits&31,"flag":bits,"mounting":side,
                          "initial_screen_x_when_scrolling":v1(0x6572),"graphic_by_selector":[a["id"] for a in rect]})
            pc+=3
        raw.reset()
        if group:
            vr=V.sprites_de_la_fase(stage);graphics=raw.ranges();pattern=v1(0x93e4);ink=v1(0x93e7)
            bits=sprite16(vr,pattern);sprite=tms_pose([(0,0,bits,ink)],D.PALETA);assert sprite.getbbox()
            shot=b.add("tiros",f"torreta-fase-{stage:02d}",f"Torreta · bala apontada à nave · fase interna {stage}",sprite,
                 {"stage_sprite_loads":graphics,"create":msx_source(2,0x938f,90),"pattern_and_colour":msx_source(2,0x93e3,5),
                  "request":msx_source(1,0x6729 if stage==6 else 0x665e,9)},role="enemy.turret.bullet",
                 detail={"stage":stage,"pattern":pattern,"colour":ink,"pattern_bytes":bits.hex()})
        else:shot=None
        data={"internal_stage":stage,"placements":group,"colors_and_chr_by_stage":True,
              "selector":{"by_angle_byte":by_angle,"initial_index":0,"native_threshold":div} if stage!=6 else
                         {"by_door_and_horizontal_target":special_states,"ticks_open":v1(0x6715),"fire_at_remaining":v1(0x6723)},
              "bullet":shot["id"] if shot else None,"bullet_position_from_actor_SAT":[0,v1(0x9391)]}
        if stage==6:
            verify(v1,0x6712,"dd 36 15 08");verify(v1,0x6722,"fe 04")
        b.add("ondas",f"montagens-torretas-fase-{stage:02d}",f"Tabela das torretas · fase interna {stage}",data,
              {"directory":source,"native_table":msx_source(14,begin,pc-begin+2),"reader":msx_source(1,0x657c,53),
               "selector":msx_source(1,0x673a if stage==6 else 0x65ee,32 if stage==6 else 54)},
              role="enemy.turret.stage-program",detail={"stage":stage,"placements":len(group),"selector_type":"abertura" if stage==6 else "azimute"})
    b.finish()
if __name__=="__main__":run()

