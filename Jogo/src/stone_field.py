"""Compile the second field of the first Nemesis from the three original cartridges."""
import json
import struct
import sys
from itertools import chain

import numpy as np

from assets import BASE, RGB, cartridge, catalogue, compose, packed_tile, tiles_nes
from asset_rom import sprite16, tms_pose
from enemy_art import actor_picture, formation_index, verified_picture
from field_effects import FIRST_PAIR


def classic_frames(records, bank):
    row, rom = cartridge("NES", "gradius")
    directory = {a["id"].split("/")[-1]: a for a in catalogue(row, "cnrom")}
    start = row["chr_start"] + bank*8192
    tiles = tiles_nes(rom[start:start+8192])
    for record in records:
        asset = next(v for v in directory.values() if v["details"].get("record")==record and bank in v["details"].get("banks",[]))
        source = asset["source"]
        pc = 16 + struct.unpack_from("<H", rom, source["table_offset"])[0] - 0x8000
        if pc != source["file_offset"]:
            raise ValueError("Gradius metasprite pointer")
        parts = list(struct.iter_unpack("bBBb", rom[pc+1:pc+1+4*rom[pc]]))
        pa = source["palette"]["file_offset"] + 2
        picture = compose(parts, tiles, np.frombuffer(rom[pa:pa+16], np.uint8), RGB)
        yield asset["id"], verified_picture(asset, picture)


def curve_frames():
    return classic_frames(range(0x4a,0x4f),1)


def tracker_frames(row, rom, patterns):
    sys.path.insert(1, str(BASE/"vendor/msx-gradius/tools"))
    import graficos as g
    vr = g.caracteres_de_la_fase(rom, 2)
    descriptor = int.from_bytes(rom[0x2af6:0x2af8], "little") - 0x4000
    colour = rom[descriptor+4*4+2]
    graphic_dir = int.from_bytes(rom[0x25a:0x25c], "little")
    for j in (0, 3):
        entry = graphic_dir - 0x4000 + 12 + j
        src, tile = struct.unpack_from("<HB", rom, entry)
        g.descomprime(rom, vr, g.banco_de(src, g.GRAFICOS), src, 0x1800+8*tile)
    assets = catalogue(row, "esquadroes")
    for pattern in patterns:
        asset = next(a for a in assets if a["category"] == "inimigos"
                     and a["details"]["actor"] == 4 and a["details"]["pattern"] == pattern
                     and any(c["stage"] == 2 for c in a["details"]["contexts"]))
        image = tms_pose([(0,0,sprite16(vr,pattern),colour)], g.PALETA)
        yield asset["id"], verified_picture(asset, image)


def stone_frames():
    directory = formation_index()
    for rec in range(0x37, 0x3b):
        key = f"onda-f5-ator-57-f{rec:02x}-a21-"
        asset = next(a for name,a in directory.items() if name.startswith(key)
                     and any(c["scroll"] == 0 for c in a["source"]["contexts"]))
        yield asset["id"], actor_picture(asset, 5, 0)


def pack_field_sprites(room, palette, images):
    colors = RGB[np.array(list(palette))&63].astype(np.int32).reshape(4,4,3)[:,1:]
    sheet = bytearray(room["chr"])
    used = set(chain.from_iterable(col[:22] for col in room["columns"]))
    slots = iter(n for n in range(FIRST_PAIR) if not {2*n,2*n+1} & used and not any(sheet[32*n:32*n+32]))
    pairs, poses = {}, []
    for image in images:
        if image.width%8 or image.height%16:
            raise ValueError(("Field sprite canvas", image.size))
        pieces = []
        for y,x in ((y,x) for y in range(0,image.height,16) for x in range(0,image.width,8)):
            pixels = np.array(image)[y:y+16,x:x+8]
            mask = pixels[:,:,3] != 0
            if not mask.any():
                continue
            error = ((pixels[:,:,:3].astype(np.int32)[:,:,None,None,:]-colors)**2*[3,5,2]).sum(axis=4)
            group = int(error.min(axis=3)[mask].sum(axis=0).argmin())
            inds = np.where(mask,error[:,:,group].argmin(axis=2)+1,0)
            key = packed_tile(inds[:8])+packed_tile(inds[8:])
            if key not in pairs:
                pair = next(slots)
                pairs[key] = pair
                sheet[32*pair:32*pair+32] = key
            pieces.append((y-image.height//2,pairs[key]*2,group,x-image.width//2))
        poses.append(pieces)
    room["chr"] = bytes(sheet)
    return poses


def compile_stones(room, palette, row, rom, db):
    schedule = json.loads((BASE/"BaseMSX/AssetsROM"/row["id"]/"ondas/esquadroes-fase-2.json").read_bytes())
    raw = lambda pc: rom[pc-0x4000]
    word = lambda pc: struct.unpack_from("<H", rom, pc-0x4000)[0]
    tracker = [raw(n) for n in (0xa877,0xa881,0xa89d)]
    art = [*curve_frames(), *tracker_frames(row,rom,tracker), *stone_frames()]
    # Player art occupies OBJ 0/1 and the ordinary field blasts occupy OBJ 2.
    # Reserve one OBJ 3 ink for the TMS green on this field alone.
    tracker_pixels = np.array(art[5][1])
    tms_inks = np.unique(tracker_pixels[tracker_pixels[:,:,3]!=0,:3],axis=0)
    if len(tms_inks)!=1:
        raise ValueError("Unexpected multicolor MSX tracker")
    ink_cost = ((RGB.astype(np.int32)-tms_inks[0])**2*[3,5,2]).sum(axis=1)
    tracker_ink = int(ink_cost.argmin())
    room_palette = bytearray(palette)
    room_palette[14] = tracker_ink
    # Gradius II redraw of the MSX trackers (P0 20/22/02); the TMS ink above
    # stays the S2_TRACKER_INK constant used by the later fields.
    from g2_sprites import restyle_art
    art = restyle_art(art,palette=room_palette,shade=False)
    poses = pack_field_sprites(room,room_palette,[im for _,im in art])
    walls = schedule["wall_groups"]["triggers"]
    rain = schedule["end_rock_shower"]
    at = rain["source"]["file_offset"]
    # DE is packed little-endian, E=Y and D=X.
    xy = [(rom[at+i+1],rom[at+i]) for i in range(0,32,2)]
    dist = [struct.unpack_from("<H",rom,w["file"])[0] for w in walls]
    rows = list(reversed(rom[0x6c7c:0x6c81]))
    if xy != list(map(tuple,rain["possible_xy"])) or any(d != w["distance"] or
        w["xy"] != [[raw(0xac41),y] for y in rows] for d,w in zip(dist,walls)):
        raise ValueError("Stage 2 MSX placement table")
    if rom[0x6caf:0x6cb3]!=bytes.fromhex('af dd 77 1b') or rom[0x6cda:0x6cde]!=bytes.fromhex('dd 36 1b 03'):
        raise ValueError('Growth collision flags in the MSX routine')
    duration, start = word(0xab8a), word(0x4499+2*6+4)
    difficulty = 5
    constants = {"S2_TRACKER_INK":tracker_ink,"S2_START":start,"S2_DURATION":duration,"S2_GROW":raw(0xacb9),
                 "S2_STONE_X":raw(0xac41),"S2_WALLS":len(walls),"S2_ROWS":len(rows),
                 "S2_SHOT_DELAY":raw(word(0x6b89)+difficulty),"S2_DIFFICULTY":difficulty,"S2_INTERVAL":raw(0xab98),"S2_SQUAD_TIME":raw(0xa4a1),
                 "S2_BURST_TIME":raw(0xa47a),"S2_BURST_SIZE":raw(0xa4aa+difficulty),
                 "S2_CURVE_HOLD":raw(0xa848)+1}
    cycle_addr = word(0xa84a)
    cycle = [(raw(cycle_addr+i)-0x8c)//4 for i in range(raw(0xa847))]
    script = "".join(f"{k} = {v}\n" for k,v in constants.items())
    tables = {"s2_wall_lo":[d&255 for d in dist],"s2_wall_hi":[d>>8 for d in dist],
              "s2_wall_y":[y+40 for y in rows],"s2_rain_x":[x for x,y in xy],"s2_rain_y":[y+40 for x,y in xy],
              "s2_curve_cycle":cycle,"s2_tracker_y":[raw(0xa4a6+i)+40 for i in range(4)],
              "s2_curve_y":[raw(0xa45f)+40,raw(0xa468)+40]}
    # p03:$AD1E selects 0x40+difficulty as the speed for mature stones;
    # p01:$6731 scales each sine component into an 8.8 velocity.
    velocity=[v*(0x40+difficulty)*8>>8 for v in rom[0x2853:0x2893]]
    tables.update(s2_speed_lo=[n&255 for n in velocity],s2_speed_hi=[n>>8 for n in velocity])
    for name, values in tables.items():
        script += db(name,values)
    for i,pose in enumerate(poses):
        script += db(f"s2_shape_{i}",[len(pose)]+[n&255 for part in pose for n in part])
    for label,op in (("lo","<"),("hi",">")):
        script += f"s2_shapes_{label}:\n db "+",".join(f"{op}s2_shape_{i}" for i in range(len(poses)))+"\n"
    meta = {"stage":2,"columns":room["width"],"sector_masks":schedule["sectors_32_columns"],
            "walls":dist,"wall_y_msx":rows,"storm_column":start,"storm_ticks":duration,
            "tracker_ink":tracker_ink,"storm_spawn_xy_msx":xy,"difficulty":difficulty,"storm_interval_ticks":constants["S2_INTERVAL"]-difficulty,
            "boss_column":word(0x6d98),"growth_ticks":constants["S2_GROW"],"ship_shot_delay_base":constants["S2_SHOT_DELAY"],
            "curve_cycle":cycle,"poses":[key for key,image in art],"tables":tables}
    return script, poses, meta
