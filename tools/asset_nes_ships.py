"""Naves do NES nos cartuchos com bancos de Gradius II, Salamander e Life Force."""
import sys
import numpy as np
from asset_animations import animate
from asset_nes_banked import u16, unpack_ppu
from asset_nes_classic import compose
from asset_rom import AssetBook, ROOT, corpus, read
from graphics import palette_nes, tiles_nes


def run(row):
    book = AssetBook(row, "naves-jogaveis")
    raw = book.raw
    start = row["prg_start"]
    g2 = row["game"] == "gradius2"
    jp = row["region"] == "Japan" and not g2
    hz = 50 if row["region"] == "Europe" else 60
    master = palette_nes()
    index = read(book.root / "index-bancos.json")["assets"]
    layouts = {a["details"]["stage"]: {} for a in index if a["category"] == "metasprites"}
    for a in index:
        if a["category"] == "metasprites":
            layouts[a["details"]["stage"]][a["details"]["record"]] = a
    stages = {}
    for stage in layouts:
        stage_map = next(a for a in index if a["category"] == "mapas" and a["group"] == str(stage))
        src = stage_map["source"]
        gfx = src["chr"]
        patterns = bytearray(8192)
        if g2:
            for i, bank in enumerate(gfx["physical_banks_1k"]):
                address = gfx["chr_start"] + 1024*bank
                patterns[1024*i:1024*i+1024] = raw[address:address+1024]
        else:
            for load in gfx["streams"]:
                begin = load["file_offset"]
                chunks, size = unpack_ppu(raw, begin, begin+load["length"])
                assert size == load["length"]
                for dest, data in chunks:
                    if dest < 8192:
                        data = data[:8192-dest]
                        patterns[dest:dest+len(data)] = data
        palette = np.full(32, 15, dtype=np.uint8)
        pos = src["palette_file"]
        palette[np.arange(32)%4 != 0] = np.frombuffer(raw[pos:pos+24], np.uint8)
        stages[stage] = (tiles_nes(bytes(patterns)), palette[16:], gfx)
    if g2:
        first = start+0x1f57
        assert raw[first:first+4] == bytes.fromhex("ac0105f0")
        table = start + (u16(raw, first+0x1e) & 8191)
        player_ids = list(raw[table:table+2])
        assert player_ids == [0x80,0xb8]
        tilt = start+0x1ed3
        colour_pc = start+0xc11b
        assert raw[colour_pc:colour_pc+7] == bytes.fromhex("b10805009d0202")
        death_pc = start+0x1dda
        sequence = start + (u16(raw, death_pc+0x19) & 8191)
        death_ids = list(reversed(raw[sequence:sequence+4]))
        death_ticks = [raw[death_pc+12]]*4
        assert death_ids == [0x86,0x87,0x86,0x88] and death_ticks == [9]*4
        timing_source = {"selector_file":death_pc,"start_state_file":start+0x1f51a,
                         "sequence_file":sequence,"traversal":"índices 3, 2, 1, 0"}
        axes = {"horizontal":list(stages)}
    else:
        first = start+(0x1c37e if jp else 0x1c5c8)
        tilt = start+(0x1c2f6 if jp else 0x1c540)
        assert raw[first] == 0xa0 and raw[first+11] == 0xa0
        fixed = start+row["prg_size"]-65536
        if jp:
            table = fixed+u16(raw, first+19)
            main_ids = list(raw[table:table+8])
        else:
            table = first+1
            main_ids = [raw[table]+i for i in range(4)]+[raw[first+12]+i for i in range(4)]
        assert main_ids == list(range(0x80,0x88))
        player_ids = [main_ids[0]]*2
        colour_logic = bytes.fromhex("a500f010e82908d005caa9fcd008a50029")
        assert raw.count(colour_logic) == 1
        colour_pc = raw.index(colour_logic)
        player_colours = fixed+u16(raw, first+(25 if jp else 21))
        assert list(raw[player_colours:player_colours+2]) == [0,9]
        death_pc = start+(0x1c1b6 if jp else 0x1c400)
        assert raw[death_pc] == 0xa9 and raw[death_pc+4] == 0xa9 and raw[death_pc+21] == 0xa9
        death_first = raw[death_pc+5]
        death_last = raw[death_pc+29]
        death_ids = list(range(death_first, death_last+1))
        death_ticks = [raw[death_pc+1]] + [raw[death_pc+22]]*(len(death_ids)-1)
        assert death_ids == [0x88,0x89,0x8a] and death_ticks == [8,11,11]
        timing_source = {"selector_file":death_pc,"initial_ticks_file":death_pc+1,
                         "next_ticks_file":death_pc+22,"last_pose_file":death_pc+29}
        axes = {"horizontal":[1,3,5],"vertical":[2,4,6]}

    def pose(axis, player, key, label, record, flag, category, role, extra_source=None):
        rows = []
        for stage in axes[axis]:
            a = layouts[stage][record]
            parts = a["details"]["parts_y_tile_attr_x"]
            # O montador complexo troca 0 e 1 com EOR quando o bit 3 do atributo está ativo.
            marker = raw[a["source"]["file_offset"]]
            short_form = marker == 0xfd if jp else marker >= 128
            def attribute(part):
                if g2 or record < 128 or short_form:
                    return part | flag
                if flag & 8:
                    return (part ^ 1) | (flag & 0xfc)
                return (part & 0xfc) | flag if flag else part
            pieces = [(dy,t,attribute(f),dx) for dy,t,f,dx in parts]
            tiles, palette, gfx = stages[stage]
            im = compose(pieces, tiles, palette, master)
            origin = [min(p[3] for p in pieces),min(p[0] for p in pieces)]
            rows.append((im,origin,{"stage":stage,"record_asset":a["id"],"record":a["source"],
                                     "graphics":gfx,"pieces_y_tile_attribute_x":pieces}))
        img,origin = rows[0][:2]
        assert all(other.size == img.size and other.tobytes() == img.tobytes() and xy == origin for other,xy,_ in rows)
        src = {"flight_selector_file":first,"player_table_file":table,"inclination_file":tilt,
               "palette_logic_file":colour_pc,"object_attribute":flag,"stages":[v[2] for v in rows]}
        if extra_source:
            src.update(extra_source)
        if not g2:
            src["player_attribute_table_file"] = player_colours
        if role == "player.death.frame":
            src["death"] = timing_source
        return book.add(category,f"j{player}-{axis}-{key}",f"J{player} · {axis} · {label}",img,src,role=role,
                        detail={"origin":origin,"player":player,"axis":axis,"record":record,"state":key})

    for axis in axes:
        directions = ["reto-a","reto-b","subida","descida"] if axis == "horizontal" else ["reto-a","reto-b","esquerda","direita"]
        for player, first_id in enumerate(player_ids,1):
            flag = 0 if g2 else raw[player_colours+player-1]
            firing = start+(0x2254 if g2 else (0x1c7be if jp else 0x1c9ec))
            shot_attribute = start+(0x2361 if g2 else (0x1c73d if jp else 0x1c967))
            if g2:
                shot_flag = raw[shot_attribute+7] if player==2 else 0
                shot_read = start+0x2394
                shot_table = start+8192+(u16(raw,shot_read+1)&8191)
                straight = raw[shot_table]
                ripple_table = start+8192+(u16(raw,start+0x2410)&8191)
                ripple = list(raw[ripple_table:ripple_table+3])
                laser_reader = start+0x24ea
                laser_table = start+8192+(u16(raw,laser_reader+1)&8191)
                laser_end = start+8192+(u16(raw,laser_reader+9)&8191)
                shot_origins={"creation_file":firing,"pose_selector_file":shot_read,"initial_table_file":shot_table}
            else:
                shot_flag = raw[shot_attribute+7] if player==2 else 0
                straight = raw[firing+1]
                ripple_table=start+(0x1c7a5 if jp else 0x1c9d3)
                ripple = [raw[ripple_table+1]+i for i in range(3)]
                laser_reader=start+(0x1c8b4 if jp else 0x1ca94)
                laser_table=fixed+u16(raw,laser_reader+1)
                laser_end=fixed+u16(raw,laser_reader+9)
                shot_origins={"pose_selector_file":firing,"creation_file":start+(0x1c5e6 if jp else 0x1c81c)}
            assert shot_flag == (9 if player==2 else 0)
            assert straight == (0x8b if g2 else 0x8e)
            shot_origins["shot_attribute_file"]=shot_attribute
            pose(axis,player,"tiro-frontal","tiro frontal",straight,shot_flag,"tiros","player.shot",shot_origins)
            for k,rec in enumerate(ripple):
                pose(axis,player,f"onda-{k+1}",f"disparo em onda · tamanho {k+1}",rec,shot_flag,"tiros","player.ripple",
                     {**shot_origins,"ripple_table_or_immediate_file":ripple_table})
            assert laser_end-laser_table in (10,12)
            for k,rec in enumerate(raw[laser_table:laser_end]):
                pose(axis,player,f"laser-{k//2+1}-{k%2}",f"laser · extensão {k//2+1} · quadro {k%2+1}",rec,shot_flag,"tiros","player.laser.frame",
                     {**shot_origins,"laser_selector_file":laser_reader,"laser_table_file":laser_table+k})
            if g2:
                pose(axis,player,"double","Double · disparo diagonal",raw[shot_table+3],shot_flag,"tiros","player.double",
                     {**shot_origins,"initial_table_file":shot_table+3})
            flying = []
            for i, direction in enumerate(directions):
                flying.append(pose(axis,player,direction,direction,first_id+i,flag,"naves","player.ship"))
            # Com o direcional solto, o bit 1 do contador escolhe 1, 1, 0, 0.
            def animation(key,name,frames,ticks,loop,role,native):
                waits = [round(1000*sum(ticks[:i+1])/hz)-round(1000*sum(ticks[:i])/hz) for i in range(len(ticks))]
                data, origin = animate(frames, waits, loop)
                return book.add("animacoes",f"j{player}-{axis}-{key}",f"J{player} · {axis} · {name}",data,
                                {"frame_assets":[f["id"] for f in frames], **native}, role=role,extension="png",
                                detail={"origin":origin,"ticks_per_frame":ticks,"rate_hz":hz,"loop":loop})
            animation("voo","voo reto", [flying[1],flying[0]], [2,2],True,"player.flight",{"selector_file":tilt})
            if g2:
                # O ADC #$83 recebe carry = 1 do LSR. Os dois registros são 84 e 85.
                for remaining in ("normal","ultimo"):
                    mask = 1 if remaining == "ultimo" else 0
                    a = [pose(axis,player,f"campo-{remaining}-{k}",f"campo de força · {remaining} · {k+1}",
                              0x84+k,mask,"efeitos","player.shield.frame") for k in range(2)]
                    animation("campo-"+remaining,"voo reto com campo de força · "+remaining,
                              [flying[1],a[0],flying[0],a[1]],[1,1,1,1],True,"player.shield",{"selector_file":first})
            else:
                flash = 4+(2-player)
                flashing = [pose(axis,player,"retorno-"+direction,"piscar após retorno · "+direction,first_id+i,flash,
                                 "naves","player.return.frame",{"return_colour_selector_file":first+(24 if jp else 20)})
                            for i,direction in enumerate(directions)]
                animation("retorno","piscar após retorno · voo reto",[flying[1],flashing[0]],[2,2],True,
                          "player.return",{"selector_file":first})
                protected = [pose(axis,player,"campo-"+direction,"campo de força · "+direction,main_ids[i+4],
                                  flag,"efeitos","player.shield.frame") for i,direction in enumerate(directions)]
                animation("campo","voo reto com campo de força",[flying[1],protected[1],flying[0],protected[0]],
                          [1,1,1,1],True,"player.shield",{"selector_file":first})
            death_frames = {}
            for rec in dict.fromkeys(death_ids):
                death_frames[rec] = pose(axis,player,f"explosao-{rec:02x}",f"explosão · ficha {rec:02X}",rec,flag,
                                         "efeitos","player.death.frame")
            animation("explosao","explosão da nave",[death_frames[i] for i in death_ids],death_ticks,False,
                      "player.death",timing_source)
    book.finish()


if __name__ == "__main__":
    for r in corpus():
        if r["platform"] == "NES" and r["game"] != "gradius" and (len(sys.argv) == 1 or sys.argv[1] in r["id"]):
            run(r)
