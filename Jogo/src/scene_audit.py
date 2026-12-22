"""Read the released iNES cartridge back through its VRC7 PRG and CHR windows."""
import struct

import numpy as np
from PIL import Image

from assets import BASE, RGB, cartridge, tiles_nes
from flight_combat import opaque
from hud import field_hud


def verify_scenes(rom, labels, end_bank, report, output):
    fixed = rom[4]*2-1
    actors, forge, combat = end_bank+1, end_bank+2, end_bank+3
    chr_start = 16+rom[4]*16384

    def read(bank, ptr, count):
        if isinstance(ptr,str):
            ptr = labels[ptr]
        at = 16 + bank*8192 + (ptr&8191)
        return rom[at:at+count]

    def ref(op, label):
        address = labels[label] if isinstance(label,str) else label
        return bytes([op]) + struct.pack("<H",address)

    def table_ptr(bank, prefix, i):
        return read(bank,labels[prefix+"_lo"]+i,1)[0] + 256*read(bank,labels[prefix+"_hi"]+i,1)[0]

    def page(number):
        p = chr_start+number*1024
        return rom[p:p+1024]

    def required(block, pattern):
        if pattern not in block:
            raise ValueError(("Missing cartridge instruction sequence",pattern.hex()))

    def ordered(block, patterns):
        at = 0
        for pattern in patterns:
            try:
                at = block.index(pattern,at)+len(pattern)
            except ValueError as exc:
                raise ValueError(("Scene upload order",pattern.hex())) from exc

    for start,stop,bank,target in (("big_start","big_camera",actors,"live_enter"),
                                   ("core_start","core_camera",end_bank,"live_enter"),
                                   ("transition","draw_all",4,"flow_begin")):
        data=read(bank,start,labels[stop]-labels[start])
        if not data.endswith(ref(0x4c,target)) or ref(0x20,"blank_field") in data:
            raise ValueError(("Encounter must retain the field",start))
    entry=read(fixed,"live_enter",labels["live_music"]-labels["live_enter"])
    ordered(entry,[ref(0x20,"arena_memory"),ref(0x20,"arena_still"),ref(0x20,"draw_all"),ref(0x4c,"live_show")])
    mount=read(3,"flow_mount",labels["flow_erase_vblank"]-labels["flow_mount"])
    ordered(mount,[ref(0x20,"save_progress"),ref(0x20,"warm_room"),ref(0x4c,"flow_approach")])
    if ref(0x20,"blank_field") in mount: raise ValueError("Room handoff must keep rendering")
    nmi = read(4,"game_nmi",labels["game_rti"]-labels["game_nmi"])
    ordered(nmi,[bytes.fromhex("a5e4"),ref(0x20,"write_scene_palette"),bytes.fromhex("a5e58d1440")])
    writer = read(fixed,"write_scene_palette",labels["pause_bg_page"]-labels["write_scene_palette"])
    ordered(writer,[bytes.fromhex("a93f8d0620a2008e0620"),bytes.fromhex("bd207d8d0720e8e020"),
                    bytes.fromhex("a9208d0620a9008d062085e460")])
    pause = read(fixed,"pause_switch",labels["pause_rebuild"]-labels["pause_switch"])
    required(pause,ref(0xee,0x7000+17)+ref(0x4c,"make_pause_oam"))
    required(pause,bytes.fromhex("e5e72920"))      # clock minus epoch, mask 32
    required(pause,ref(0x20,"fx_preview"))
    loop = read(4,"frame_loop",labels["pace_quarters"]-labels["frame_loop"])
    ordered(loop,[bytes.fromhex("2910"),ref(0x20,"pause_switch"),ref(0x20,"pause_refresh"),b"\x4c",
                  ref(0x20,"music_step"),ref(0x20,"step_world")])
    paused_path = loop.index(ref(0x20,"pause_refresh"))+3
    target = int.from_bytes(loop[paused_path+1:paused_path+3],"little")
    if loop[paused_path]!=0x4c or read(4,target,2)!=bytes.fromhex("a901"):
        raise ValueError("Pause path must publish the frame without stepping the world")
    if report["field_effects_audit"]["apu_writes_by_command"]["3B"] != 27:
        raise ValueError("Original Konami pause envelope")

    menu = read(forge,"forge_new_page",110)
    marker = menu.index(bytes.fromhex("8d00a0"))
    if menu[marker-2]!=0xa9:
        raise ValueError("Menu pattern bank")
    menu_tiles = tiles_nes(page(menu[marker-1]))
    us, source = cartridge("NES","gradius")
    p = us["chr_start"] + 8192 + 0x66*16
    if not np.array_equal(menu_tiles[ord("P")-32]!=0,tiles_nes(source[p:p+16])[0]!=0):
        raise ValueError("Menu P differs from the original HUD")
    variants = read(forge,"pause_layout",7)
    pages = read(forge,"pause_pages",3)
    routes = read(forge,"pause_tiles",15)
    hud, ids = field_hud()
    background = np.array(Image.open(output/"inicio-nemesis.png").convert("RGB")
                          .resize((256,240),Image.Resampling.NEAREST))
    pen = read(3,"sprite_palettes",16)[1]
    if np.array_equal(RGB[pen],RGB[15]):
        raise ValueError("Pause text invisible in the player palette")
    composite = read(forge,"make_pause_oam",150)
    ordered(composite,[bytes.fromhex("a97399007c"),bytes.fromhex("0a18696c99037c"),
                       bytes.fromhex("c014"),bytes.fromhex("bd00029d147c"),bytes.fromhex("e0ec")])
    for selection, index in enumerate(variants):
        font = tiles_nes(page(pages[index]))
        active = set(ids[:25]+ids[49:])
        if selection:
            active.update(ids[25+4*(selection-1):25+4*selection])
        for tile in active-{0}:
            if page(pages[index])[(tile-192)*16:(tile-191)*16] != hud[(tile-192)*16:(tile-191)*16]:
                raise ValueError(("Pause changes an active HUD tile",selection,tile))
        for j,glyph in enumerate("PAUSE"):
            tile = routes[5*index+j]
            if tile in active or tile+1 in active or tile&1:
                raise ValueError("8x16 pause allocation")
            mask = font[tile-192]!=0
            if not np.array_equal(mask,menu_tiles[ord(glyph)-32]!=0) or font[tile-191].any():
                raise ValueError(("Pause and menu font mismatch",glyph))
            if selection==0:
                x = 108+8*j
                background[116:124,x:x+8][mask] = RGB[pen]
    Image.fromarray(background).resize((512,480),Image.Resampling.NEAREST).save(output/"pausa.png")

    field = report["first_nemesis_stage_2"]
    for name, values in field["tables"].items():
        if read(actors,name,len(values)) != bytes(values):
            raise ValueError(("MSX stage 2 script in PRG",name))
    a = read(actors,"s2_tick",labels["s2_curves"]-labels["s2_tick"])
    ordered(a,[bytes([0xc9,field["storm_column"]>>8]),bytes([0xc9,field["storm_column"]&255]),
               bytes([0xa9,field["storm_ticks"]&255])+ref(0x8d,0x7d42),
               bytes([0xa9,field["storm_ticks"]>>8])+ref(0x8d,0x7d43),
               bytes([0xa9,field["storm_interval_ticks"]])+ref(0x8d,0x7d44),
               ref(0xd9,"s2_wall_hi"),ref(0xd9,"s2_wall_lo"),ref(0xb9,"s2_wall_y")])
    world = read(4,"step_world",labels["move_ship"]-labels["step_world"])
    ordered(world,[ref(0x20,"s2_tick"),ref(0x20,"update_enemies"),ref(0xad,0x7d40)])
    required(read(actors,"s2_rain",labels["s2_or_ground"]-labels["s2_rain"]),
             bytes.fromhex("290fa8")+ref(0xb9,"s2_rain_x"))
    reload_code = read(actors,"s2_shot_delay",labels["s2_rain"]-labels["s2_shot_delay"])
    required(reload_code,bytes.fromhex("29071869")+bytes([field["ship_shot_delay_base"]]))
    required(read(actors,"s2_shoot",labels["s2_aim"]-labels["s2_shoot"]),ref(0x20,"fire_typed"))
    growth_gate = ref(0xbd,0x7d70)+bytes.fromhex("c90bb0021860")
    required(read(combat,"actor_test",125),bytes.fromhex("c908d0")+bytes([len(growth_gate)])+growth_gate)
    if field["boss_column"] != (read(3,"end_lo",2)[1]+256*read(3,"end_hi",2)[1]):
        raise ValueError("Stage 2 Big Core trigger")
    cp = read(3,"room_chr",2)[1]
    patterns = b"".join(page(cp+i) for i in range(4))
    tile_bank = tiles_nes(patterns)
    colors = np.frombuffer(read(3,"sprite_palettes",16),np.uint8).copy()
    ink = field["tracker_ink"]
    required(read(4,"enter_room",labels["read_column"]-labels["enter_room"]),bytes([0xa9,ink])+ref(0x8d,0x7d1e))
    colors[14] = ink
    sheet = Image.new("RGB",(5*24,3*24),tuple(RGB[15]))
    for i, artist in enumerate(field["poses"]):
        address = table_ptr(actors,"s2_shapes",i)
        count = read(actors,address,1)[0]
        layout = list(struct.iter_unpack("bBBb",read(actors,address+1,count*4)))
        ink = opaque(layout,patterns)
        image = Image.open(BASE/("BaseMSX" if artist.startswith("msx-") else "BaseNES")/"AssetsROM"/(artist+".png")).convert("RGBA")
        # Gradius II art rule (22/12/2026): the MSX tracker is redrawn in the
        # P0 ramp 20/22/02 (light, mid, dark rim) instead of the TMS green.
        if 5<=i<8 and (any((a&3)!=0 for _,_,a,_ in layout) or list(colors[1:4])!=[0x20,0x22,0x02]):
            raise ValueError("Stage 2 tracker is not drawn in the Gradius II P0 ramp")
        pixels = {(x-8,y-8) for y,x in zip(*np.nonzero(np.array(image)[:,:,3]))}
        if pixels != ink:
            raise ValueError(("Stage 2 silhouette differs from its cartridge",artist))
        hx = table_ptr(combat,"ink",24+i)
        impact = read(combat,hx,32)
        decoded = {(x-8,y-8) for x in range(16) for y in range(16) if impact[(x//8)*16+y]&(1<<(x&7))}
        if decoded!=ink:
            raise ValueError(("Stage 2 OAM/hitbox mismatch",artist))
        thumb = np.zeros((16,16,3),np.uint8)
        for dy,t,attr,dx in reversed(layout):
            xy = tile_bank[t:t+2].reshape(16,8)
            dest = thumb[8+dy:24+dy,8+dx:16+dx]
            dest[xy!=0] = RGB[colors[(attr&3)*4+xy[xy!=0]]]
        line, col = (0,i) if i<5 else (1,i-5) if i<8 else (2,i-8)
        sheet.paste(Image.fromarray(thumb),(4+col*24,4+line*24))
    sheet.resize((480,288),Image.Resampling.NEAREST).save(output/"fase-2-inimigos.png")
    return {"source":"final iNES PRG and CHR", "pause_bbox_xywh":[108,116,40,8],"blink_half_period_vblanks":32,
            "pause_sfx":"Gradius USA $3B","apu_writes":27,"hud_selections_checked":7,
            "stage_fade_vblanks_each_way":0,"first_boss_entry_fade_vblanks":0,"other_arena_fade_vblanks_each_way":0,
            "stage2_silhouettes_and_collision_masks_checked":len(field["poses"]),
            "rock_collision_starts_at_pose":4, "wall_spawn_positions":len(field["walls"])*len(field["wall_y_msx"]),
            "storm_candidate_positions":len(field["storm_spawn_xy_msx"])}
