"""Gradius II do Famicom. O ator 1 criado pela torre 09/49 e os quatro estados de orientação do tiro."""
from asset_rom import AssetBook,ROOT,corpus,read
from asset_animations import animate
from asset_nes_boss_layers import palette_and_chr
from asset_nes_classic import compose
from graphics import tiles_nes,palette_nes


def run():
    row=next(r for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius2");b=AssetBook(row,"bala-da-torreta");rom=b.raw
    pr=row["prg_start"];c3=lambda a:pr+24576+(a&8191);fixed=lambda a:pr+row["prg_size"]-16384+(a&16383)
    def w(f):return rom[f]+256*rom[f+1]
    def expects(f,h):assert rom[f:f+len(bytes.fromhex(h))]==bytes.fromhex(h)
    expects(c3(0xb2c6),"a9 00 20 52 f3");expects(fixed(0xf367),"a0 01 20 55 f6");expects(fixed(0xf36e),"a5 0a 9d 26 07")
    expects(fixed(0xf709),"98 9d 84 06")
    actor=rom[fixed(0xf368)];mode=rom[c3(0xb2c7)];state=w(fixed(0xf810+2*actor));init=w(c3(state+2));update=w(c3(state+4))
    assert (actor,mode)==(1,0);expects(c3(init+10),"bc 26 07 b9");rec=rom[c3(w(c3(init+14))+mode)];initialattr=rom[c3(w(c3(init+20))+mode)]
    expects(c3(update+5),"a5 67 4a 4a 4a 29 03 a8 b9");flipt=w(c3(update+14));cycle=list(rom[c3(flipt):c3(flipt)+4])
    actors=read(b.root/"index-formacoes.json")["assets"];meshes=read(b.root/"index-bancos.json")["assets"]
    parent=next(a for a in actors if a["id"].endswith("ataques/mira-da-torreta"))
    eligible=sorted({c["stage"] for a in actors if (a.get("details") or {}).get("actor") in (9,0x49) for c in a["source"].get("contexts",[])})
    src={"parent":parent["id"],"request_file":c3(0xb2c6),"allocator_file":fixed(0xf367),"mode_file":fixed(0xf36e),
         "state_table_entry":fixed(0xf810+2*actor),"init_file":c3(init),"display_file":c3(update),"flip_table":c3(flipt),"native_record":rec}
    shapes={};clips={};ctx=[]
    for stage in eligible:
        meshes_by_num={a["details"]["record"]:a for a in meshes if a["category"]=="metasprites" and a["details"]["stage"]==stage}
        obj=meshes_by_num[rec];tdata=obj["details"]["parts_y_tile_attr_x"]
        events=read(b.root/"eventos-graficos"/f"fase-{stage}.json")
        for scroll in [0]+[e["after_scroll_pixel"]+1 for e in events if e["changes"]]:
            patterns,pal,gr=palette_and_chr(b,stage,scroll);planes=tiles_nes(bytes(patterns));frames=[]
            for ink in cycle:
                parts=[(y,t,a|ink,x) for y,t,a,x in tdata];im=compose(parts,planes,pal[16:],palette_nes())
                token=(ink,im.size,im.tobytes())
                if token not in shapes:shapes[token]=b.add("tiros",f"canhao-fase-{stage}-s{scroll:04x}-a{ink:02x}","Canhão de cenário · bala dirigida",im,
                     {**src,"record":obj["source"],"contexts":[]},role="enemy.turret.bullet",detail={"attribute":ink,"parts_y_tile_attr_x":parts,"origin":[min(z[3] for z in parts),min(z[0] for z in parts)]})
                sh=shapes[token];sh["source"]["contexts"].append({"stage":stage,"scroll":scroll,"graphics":gr,"record_asset":obj["id"]});frames.append(sh)
            key=tuple(a["id"] for a in frames)
            if key not in clips:
                periods=[8]*4;ms=[round((i+1)*8000/60)-round(i*8000/60) for i in range(4)]
                png,origin=animate(frames,ms,True)
                clips[key]=b.add("animacoes",f"tiro-do-canhao-fase-{stage}-s{scroll:04x}","Tiro do canhão · ciclo das quatro orientações",png,
                    {**src,"frames":list(key)},extension="png",role="enemy.turret.bullet-cycle",
                    detail={"ticks_per_frame":periods,"rate_hz":60,"origin":origin,"initial_attribute":initialattr})
            ctx.append({"stage":stage,"scroll":scroll,"cycle":clips[key]["id"],"frames":list(key)})
    b.add("ataques","tiro-da-torreta","Canhão de cenário · seleção do projétil",{"actor":actor,"parameter":mode,"native_pose":rec,"native_initial_attribute":initialattr,
          "attributes_by_global_phase":cycle,"ticks_each":8,"graphics_contexts":ctx},src,role="enemy.turret.bullet-program")
    b.finish()
if __name__=="__main__":run()

