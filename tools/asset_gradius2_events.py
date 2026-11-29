"""Associa os membros da lista de ondas a rotinas de desenho de objetos, filhos e fundos."""
from asset_gradius2_event_graphics import Drawings
from asset_gradius2_event_sprites import add as sprite_actions,LABELS
from asset_gradius2_event_tiles import add as tile_actions

def extend(book,stage,entries,models,limits,phys,scene,cycle,pictures):
    view=Drawings(book,stage,phys,scene,cycle,pictures)
    view.limits=limits
    for e in entries:
        if e["groups"]:continue
        t=e["actor"];arg=e["parameter"];ctx=max(v for v in limits if v<=e["first_scroll"])
        key=f"{t:02x}-{arg:02x}-p{e['page']:02x}-m{e['member_file']:06x}"
        view.start(t,e,ctx,LABELS[t])
        if t in (0x38,0x78):
            # O chefe já existe enquanto a câmera ainda traz o banco que contém suas peças.
            from common import read
            changes=read(book.root/"eventos-graficos"/f"fase-{stage}.json")
            late=next(event for event in changes if event["changes"] and event["after_scroll_pixel"]>=e["first_scroll"])
            if t==0x38:
                view.expect(0x8919,"a5 75 f0");view.expect(0x8911,"a9 20")
                view.expect(0x893c,"a9 10");view.expect(0x8955,"20 10 8b")
            if t==0x78:
                view.expect(0x941f,"bd c0 04 c9 b0 b0 03")
                view.expect(0x942d,"20 59 95");view.expect(0x951e,"a0 40 bd c0 04 38 e5 6f")
            view.ctx=late["after_scroll_pixel"]+1
            view.state["graphics_transition"]={"threshold_file":late["threshold_file"],"scroll":view.ctx,
                    "changes":[c["table_file"] for c in late["changes"]]}
        sprite_actions(view);tile_actions(view)
        if not view.actions:continue
        m=view.finish();pos=e["member_file"]
        m["occurrences"].append({"page":e["page"],"trigger":e["trigger"],"command_file":e["command_file"],"member_file":pos,"cross":e["cross"],
            "script_parameter":arg,"actor_parameter":arg,"via_actor_02":False,"page_pointer_file":e["page_pointer_file"]})
        assert not (arg&128)
        models[key]=m;e["groups"].append(key)


    if stage==4:
        statues=[(k,m) for k,m in models.items() if m["actor"]==0x36]
        if statues:
            view.expect(0x8163,"a0 37 20 8f ac")
            view.expect(0x8178,"a9 fc 90 02 a9 03 7d 06 06")
            view.expect(0x8184,"68 4a a9 f0 90 02 a9 0f 7d c0 04")
            view.expect(0x88db,"fe a8 06 bd a8 06 4a 4a a9 20 90 02 a9 21")
            instances=[]
            for key,m in statues:
                flag=m["parameter"];dx=0 if flag&16 else 16 if flag&2 else -16
                dy=0 if flag&16 else 4 if flag&1 else -4
                refs=lambda name:[v for a in m["actions"] if a["name"]==name for v in a["pose_assets"]]
                instances.append({"formation_group":key,"page":m["occurrences"][0]["page"],"entry_file":m["occurrences"][0]["member_file"],
                                  "flag":flag,"shot_centre_relative_xy":[dx,dy],"body":refs("Corpo no mapa")[0],"mouth_closed":refs("Boca fechada")[0],
                                  "mouth_open":refs("Boca aberta")[0],"shot":refs("Aro lançado pelo moai"),"destroyed":refs("Estátua destruída")[0]})
            book.add("ataques","moais-boca-e-aro","Moais · boca, lançamento do aro e destruição",{"stage":stage,"instances":instances},
                     {"shooter_dispatch":view.off(0xf810+2*0x36),"child_dispatch":view.off(0xf810+2*0x37),"creation":view.span(0x8163,5),
                      "muzzle":view.span(0x816c,38),"mouth_table":view.span(view.arg(0x826e),32),"shot_record_load":view.span(0x887b,7),
                      "shot_colour_update":view.span(0x88db,18)},role="enemy.moai.mouth-and-ring",
                     detail={"n_statues":len(instances),"scope":"Abertura, origem do tiro e troca de desenho na destruição."})
