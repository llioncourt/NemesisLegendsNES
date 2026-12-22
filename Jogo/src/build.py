"""Build and statically verify the VRC7 campaign against the project's ROM corpus."""
from pathlib import Path
import contextlib
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))

from assets import GAME, BASE, SHIP_STATES, cartridge, first_nemesis, player_art, prove_players, fleet_sources, catalogue
from flight_encounters import encounters
from stone_field import compile_stones
from moai_waves import compile_moai_waves
from stage4 import compile_stage4, descriptors
from planet_one import compile_planet
from packed_fields import packed_room, encode as pack_field, cartridge_column
from planet_six import compile_crystals, verify_crystals
from homebound_audit import verify_homebound, verify_return_five
from planet_seven import compile_seven, verify_seven
from homeworld import compile_homeworld, verify_homeworld
from planet_five import compile_fifth_planet, verify_fifth_planet
from planet_four import compile_factory, factory_boss_art, verify_factory
from planet_three import compile_ruins
from ruin_audit import verify_ruins
from planet_two import terrain as second_terrain, wave_art as second_waves, verify_second
from planet_two_boss import mothership
from planet_audit import verify_planet
from stage8 import compile_eighth
from stage8_audit import verify_eighth
from stage7 import compile_seventh
from stage7_audit import verify_seventh
from stage6 import compile_sixth, SKY_TILE
from stage6_audit import verify_sixth
from stage5 import compile_fifth
from stage5_audit import verify_fifth
from stage4_audit import verify_fourth
from flight_seam_audit import verify_handoffs
from flight_seams import breakable_stones, flight_stars, physical_bias
from scene_audit import verify_scenes
from stage3_audit import verify_encounters
from flight_combat import laser_art, combat_tables, arm_collision_table
from score import assemble_score
from flight_routes import route_tables
from flight_arms import arms
from flight_fortress import fortress_gun, dissolve_pages
from flight_finale import compile_fortress
from flight_ending import ending_art
from flight_briefing import briefing, zoom_pilots
from cinema import compile_cinema, title_spares
from cinema_audit import verify_cinema
from latis_fields import field_spares, fields as latis_fields, native_tables as latis_native_tables
from chapter_music import chapter_music
from sequel import sequel_world, gun_art
from sequel_core import core_graphics
from chapter_menu import menu_type, pause_art, logo_art, menu_screens, escape_picture
from big_core import big_core
from arena import compile_arena, arena_patterns
from field_audit import verify_field
from field_effects import graphics as field_graphics, install_ink, sounds as field_sounds
from moai_art import moai_tables
from revision_audit import verify_revision
from combat_audit import verify_combat
from hud import field_hud, panel_tables
from flight_audit import audit_cart, labels_from_listing
from n1_formations import formations as n1_formations, N1_WITHHELD, rank_rules as n1_rank_rules
from n1_formations_audit import verify as verify_n1_formations
from n1_rank_audit import verify as verify_n1_rank
from n1_collision_audit import verify as verify_n1_collision

BANK = 8192
MODULE_BANKS = 25
V5_HASH = "15280285f741dedadd52dd7878bcb3061cdac543e9f6846ba3b6bafeabf01dee"


def db(name, values):
    data = bytes(values)
    return name + ":\n" + "".join(" db "+",".join(f"${b:02x}" for b in data[i:i+24])+"\n"
                                   for i in range(0,len(data),24))


GOFER_AUX_START = 0xd680
# Data slot 28 (bank 33) is LATIS_ARMS_BANK: a whole code window that the late
# kernel maps at $C000 (latis_arms.asm, from latis_arms to latis_arms_end). It
# is not data storage: BankData skips it, so the data has 29 windows.
ARMS_PAGE = 28
LATIS_ARMS_BANK = 5+ARMS_PAGE


def data_capacity(index):
    return 0 if index==ARMS_PAGE else GOFER_AUX_START-0xc000 if index==29 else BANK


class BankData:
    def __init__(self):
        self.pages = []
        self.shared = {}
        # Once the 35 data windows are occupied, use the explicitly reserved
        # tails of switchable modules. The assembler checks each boundary.
        self.tails = {bank:(start,bytearray()) for bank,start in
                      ((35,0xdfe0),(37,0xc930),(38,0xdd30),(40,0xdf00),(41,0xdf40),
                       (42,0xdaa0),(44,0xddd0),(45,0xd410),(46,0xdbd0),
                       (47,0xd610),(48,0xcb10),(49,0xcb10),(50,0xcb10),
                       (51,0xcb10),(52,0xd610),(53,0xd790),(54,0xd5d0),
                       (55,0xdb20),(56,0xdea0),(57,0xd620),(58,0xdec0),
                       (59,0xd9f0),(60,0xd5a0),(61,0xdd00),(62,0xdf40),(1,0xda80),(2,0xdf40))}
    def add(self, data):
        if len(data)>BANK:
            raise ValueError("Object crosses an 8 KiB PRG window")
        bank=next((i for i,page in enumerate(self.pages) if i!=ARMS_PAGE and len(page)+len(data)<=data_capacity(i)),len(self.pages))
        if len(self.pages)>=27:
            spans=[(data_capacity(i)-len(page),5+i,0xc000,page) for i,page in enumerate(self.pages) if i!=ARMS_PAGE]
            spans.extend(((0xde00 if number==1 else 0xe000)-start-len(tail),number,start,tail) for number,(start,tail) in self.tails.items())
            fits=[span for span in spans if span[0]>=len(data)]
            if fits:
                _,number,start,page=min(fits,key=lambda s:(s[0],s[1]))
                addr=start+len(page);page.extend(data)
                return number,addr
        if bank==ARMS_PAGE:
            self.pages.append(bytearray());bank+=1
        if bank>=30 or len(data)>data_capacity(bank):
            raise ValueError(("VRC7 PRG storage exhausted",len(data),[BANK-len(q) for q in self.pages],{b:0xe000-s-len(t) for b,(s,t) in self.tails.items()}))
        if bank==len(self.pages):self.pages.append(bytearray())
        pos=len(self.pages[bank])
        self.pages[bank].extend(data)
        return 5+bank,0xc000+pos

    def fresh(self, material):
        """Open a new window with material at $C000 (score banks keep their token tables there)."""
        index=len(self.pages)
        if index==ARMS_PAGE:
            self.pages.append(bytearray());index+=1
        if index>=30 or len(material)>data_capacity(index):
            raise ValueError(("VRC7 PRG storage exhausted",len(material),index))
        self.pages.append(bytearray(material))
        return 5+index,0xc000

    def intern(self, material):
        """Share an immutable record or a substring of an earlier immutable record."""
        blob=bytes(material)
        if blob not in self.shared:
            for previous,(bank,addr) in self.shared.items():
                if len(previous)>=len(blob):
                    at=previous.find(blob)
                    if at>=0:
                        location=(bank,addr+at)
                        break
            else:
                location=self.add(blob)
            self.shared[blob]=location
        return self.shared[blob]

    def write(self,bank,address,material):
        if bank in self.tails:
            start,dest=self.tails[bank]
        else:
            dest=self.pages[bank-5]
            start=0xc000
        pos=address-start
        if pos<0 or pos+len(material)>len(dest):raise ValueError("PRG patch bounds")
        dest[pos:pos+len(material)]=material

    def install_tails(self,prg,labels):
        result=bytearray(prg)
        for bank,(address,material) in self.tails.items():
            if not material:continue
            if labels[f"story_free_{bank}"]>address:
                raise ValueError(("PRG code overlaps story data",bank,hex(address),"code ends at",hex(labels[f"story_free_{bank}"])))
            pos=bank*BANK+(address&8191)
            if result[pos:pos+len(material)]!=bytes([255])*len(material):
                raise ValueError(("PRG padding",bank))
            result[pos:pos+len(material)]=material
        return bytes(result)


def prg_space(data, aux_data, labels, prg):
    """Free PRG per window: data windows, reserved tails of code banks, LATIS_ARMS_BANK and $FF at each bank's end."""
    windows=[]
    for i,page in enumerate(data.pages[:30]):
        if i==ARMS_PAGE:continue
        used=aux_data if i==29 else len(page)
        windows.append({"bank":5+i,"used":used,"free":data_capacity(i)-used})
    arms=labels["latis_arms_end"]-labels["latis_arms"]
    tails={}
    for bank,(start,material) in sorted(data.tails.items()):
        end=0xde00 if bank==1 else 0xe000
        code=labels.get(f"story_free_{bank}")
        tails[str(bank)]={"start":hex(start),"used":len(material),"free":end-start-len(material),
                          "code_end":hex(code) if code else None,"code_gap":start-code if code else None}
    trailing={str(b):BANK-len(prg[b*BANK:(b+1)*BANK].rstrip(b"\xff")) for b in range(len(prg)//BANK)}
    return {"data_free":sum(w["free"] for w in windows)+sum(t["free"] for t in tails.values()),
            "data_windows":windows,"tails":tails,
            "latis_arms":{"bank":LATIS_ARMS_BANK,"window":"0xc000-0xdfff","used":arms,"free":BANK-arms},
            "bank_trailing_ff":trailing}


def compile_rooms(rooms, chrrom, data):
    columns = {bytes(32):0}
    for i,room in enumerate(rooms):
        if packed_room(i):continue
        for c in room["columns"]:
            if len(c)!=32:raise ValueError(("Column record size",room["slot"],len(c)))
            columns.setdefault(c,len(columns))
    records = b"".join(columns)
    for pos in range(0,len(records),BANK):
        data.add(records[pos:pos+BANK])
    tile_sets = {}
    sequences = {}
    bonus=None;packed_dirs={};tails={}
    for i,room in enumerate(rooms):
        if packed_room(i):
            key=tuple(room["columns"])
            if key not in packed_dirs:packed_dirs[key]=pack_field(key,data)
            bank,address=packed_dirs[key];bank|=128
        else:
            indices=[columns[c] for c in room["columns"]]
            seq=b"".join(struct.pack("<BB",j&255,5+(j>>8)) for j in indices)
            if seq not in sequences:sequences[seq]=data.intern(seq)
            bank,address=sequences[seq]
        pattern = room["chr"]
        if pattern not in tile_sets:
            tile_sets[pattern] = len(chrrom)//1024
            if 8<i<12:
                assert pattern[1024:]==rooms[8]["chr"][1024:]
                chrrom.extend(pattern[:1024])
            elif 1<=i<8:
                if pattern[3072:]!=rooms[0]['chr'][3072:]:raise ValueError("Shared field HUD")
                chrrom.extend(pattern[:3072])
            elif i>=12:
                if pattern[3072:]!=rooms[0]['chr'][3072:]:raise ValueError("Common flight HUD")
                # Each field has independent CHR registers for its head and its
                # two-page tail. Reuse an identical resident window when possible.
                head=pattern[:1024]
                existing=next((j for j in range(len(chrrom)//1024) if chrrom[1024*j:1024*(j+1)]==head),None)
                if existing is None:chrrom.extend(head)
                else:tile_sets[pattern]=existing
                pair=pattern[1024:3072]
                if pair not in tails:
                    existing=next((j for j in range(len(chrrom)//1024-1) if chrrom[1024*j:1024*(j+2)]==pair),None)
                    if existing is None:
                        existing=len(chrrom)//1024
                        chrrom.extend(pair)
                    tails[pair]=existing
            else:chrrom.extend(pattern)
        if i==8:bonus=tile_sets[pattern]
        start=tile_sets[pattern]
        tail=tails[pattern[1024:3072]] if i>=12 else (bonus+1 if 8<=i<12 else start+1)
        room.update(bank=bank,address=address,chr_page=start,chr_tail=tail,hud_page=rooms[0]['chr_page']+3 if i else tail+2)
    return len({c for r in rooms for c in r["columns"]})


def verify_columns(rom, rooms, chr_start, lent):
    # Interpret the two PRG lookups used by the 6502 for EVERY world column.
    def prg(bank, addr, n):
        p=16+bank*BANK+(addr-0xc000)
        return rom[p:p+n]
    for room in rooms:
        cp=chr_start+1024*room["chr_page"]
        tail=chr_start+1024*room["chr_tail"]
        hud=chr_start+1024*room['hud_page']
        actual=rom[cp:cp+1024]+rom[tail:tail+2048]+rom[hud:hud+1024]
        pages=(room['chr_page'],room['chr_tail'],room['chr_tail']+1,room['hud_page'])
        for tile in range(256):
            if (pages[tile//64],tile%64) not in lent and actual[16*tile:16*(tile+1)]!=room['chr'][16*tile:16*(tile+1)]:
                raise ValueError(("Field CHR",room["slot"],tile))
        for x,want in enumerate(room["columns"]):
            if cartridge_column(prg,room["bank"],room["address"],x)!=want:
                raise ValueError((room["slot"],x))


def flight_data(poses, sprite_palettes, rooms, ship_page, flight_page):
    s = "\n".join(f"{k} = {v}" for k,v in {
        "ROOM_COUNT":len(rooms),"POSES_PER_PLAYER":len(SHIP_STATES),
        "SPRITE_H":ship_page[0],"SPRITE_V":ship_page[1],"FLIGHT_ENEMY":flight_page}.items())+"\n"
    unique = {}
    labels = []
    for pose in poses:
        packed = bytes([len(pose)]+[v&255 for piece in pose for v in piece])
        if packed not in unique:
            unique[packed] = f"shape_{len(unique)}"
        labels.append(unique[packed])
    s+="shape_lo:\n db "+",".join("<"+k for k in labels)+"\n"
    s+="shape_hi:\n db "+",".join(">"+k for k in labels)+"\n"
    for packed,name in unique.items():
        s+=db(name,packed)
    s+=db("sprite_palettes",b"".join(sprite_palettes))
    for name, values in {
        "room_sequence_bank":[r["bank"] for r in rooms],
        "room_sequence_lo":[r["address"]&255 for r in rooms],
        "room_sequence_hi":[r["address"]>>8 for r in rooms],
        "room_width_lo":[r["width"]&255 for r in rooms],
        "room_width_hi":[r["width"]>>8 for r in rooms],
        "room_chr":[r["chr_page"] for r in rooms],
        "room_tail":[r["chr_tail"]-1 for r in rooms],
    }.items():s+=db(name,values)
    return s


def motion_tables():
    s=""
    # Map serial NES R,L,D,U bits into MSX U,D,L,R order. p02:$9B0D.
    _, raw = cartridge("MSX","gradius")
    motion = [struct.unpack_from("<hh",raw,2*BANK+0x1b0d+4*i) for i in range(16)]
    if raw[2*BANK+0x1b57:2*BANK+0x1b59]!=bytes.fromhex("c603"):
        raise ValueError("Nemesis speed multiplier")
    components=[[],[],[],[]]
    for level in range(8):
        for pad in range(16):
            native = ((pad&1)<<3)|((pad&2)<<1)|((pad&4)>>1)|((pad&8)>>3)
            vy,vx=motion[native]
            for k,v in enumerate((vx,vy)):
                fixed=v*(4+level)
                components[2*k].append(fixed&255)
                components[2*k+1].append((fixed>>8)&255)
    for name,values in zip(("dx_fraction","dx_integer","dy_fraction","dy_integer"),components):
        s+=db(name,values)
    return s


def room_checkpoints(rooms):
    """Checkpoint distances (resident, bank 3) and the ship's top limit (flow bank only)."""
    _,raw=cartridge("MSX","gradius")
    s=""
    checkpoints=[]
    for room in rooms:
        if room["slot"]>12:
            checkpoints.append(room.get("checkpoint",0))
            continue
        distance=struct.unpack_from("<H",raw,0x212+2*room["slot"])[0]
        # The cart stores the distance of the incoming (rightmost) column.
        checkpoints.append(max(0,distance-31))
    for name,values in (("checkpoint_lo",[n&255 for n in checkpoints]),
                        ("checkpoint_hi",[n>>8 for n in checkpoints])):
        s+=db(name,values)
    return s,db("min_ship_y",[40+(0 if r["slot"] in (2,6,9,10,11,12) else 3) for r in rooms])


def assemble(source, out, temp):
    target=temp/source
    shutil.copyfile(GAME/"src"/source,target)
    binary=GAME/"ferramentas/asm6f/asm6f_64.exe"
    if os.name!="nt":
        binary=os.environ.get("ASM6F","asm6f")
    subprocess.run([str(binary),"-q","-l",source,out,source+".lst"],cwd=temp,check=True)
    return (temp/out).read_bytes()


def main():
    ref=GAME/"referencia/V5/Nemesis_Legends_VRC7_Demo_V5.nes"
    old=ref.read_bytes()
    if hashlib.sha256(old).hexdigest()!=V5_HASH:
        raise ValueError("V5 reference hash")
    title=bytearray(old[16:16+3*BANK])
    fixed=bytearray(old[16+3*BANK:16+4*BANK])
    chrrom=bytearray(old[16+4*BANK:])
    art,poses,palettes,evidence=player_art()
    proof=prove_players(art,poses,palettes,evidence)
    art[0],beam_tables=laser_art(art[0],poses,db)
    art[0],enemy_poses,palettes[0],enemy_ids=encounters(art[0],palettes[0])
    # The sequel needs its own gun/shot palettes. It shares the pilot inks.
    gradius, usa = cartridge("NES","gradius")
    offsets=next(a["source"]["palette_file"] for a in catalogue(gradius,"big-core") if a["category"]=="chefes")
    turret_colors=palettes[0][:8]+usa[offsets+26:offsets+34]
    turret_table,turret_palette,turret_poses,turret_ids=gun_art(art[0],turret_colors)
    arm_start=len(poses)+len(enemy_poses)
    art[0],limb_poses,arm_ids,arm_params=arms(art[0],palettes[0])
    enemy_poses.extend(limb_poses)
    enemy_ids.extend(arm_ids)
    # Player renders are unchanged when additional patterns and palettes 2/3 are installed.
    prove_players(art,poses,palettes,evidence)
    inks,fx_tables,blast_report=field_graphics(palettes[0],turret_palette,db)
    # The fourth OBJ page is free after the ship, weapon and actor patterns.
    # Keep the first burst pair at BG $0BE0 and move the other 32 to OBJ $1C00.
    if any(t[3072:].strip(b"\0") for t in [*art,turret_table]) or any(len(i)!=1056 for i in inks):
        raise ValueError("Sprite pattern allocation for the resident HUD")
    rooms=list(first_nemesis())
    art,turret_table,star_tile,star_y=flight_stars(rooms[0],art,turret_table,poses+enemy_poses+turret_poses+limb_poses)
    ship_page=[]
    for table in art:
        ship_page.append(len(chrrom)//1024)
        chrrom.extend(table[:3072].ljust(3072,b"\0")+inks[0][32:])
    boss_fx_page=len(chrrom)//1024
    chrrom.extend(inks[2][32:])
    zoom_page=len(chrrom)//1024
    zoom_bytes,zoom_poses,zoom_ids,launch_poses=zoom_pilots(evidence,palettes[0])
    chrrom.extend(zoom_bytes)
    turret_pose=len(poses)+len(enemy_poses)
    assembled_poses=poses+enemy_poses+turret_poses+zoom_poses
    sequel_page=len(chrrom)//1024
    chrrom.extend(turret_table[:3072]+inks[1][32:])
    second=sequel_world()
    next_worlds=[second,sequel_world(8,14),sequel_world(2,15),sequel_world(8,16),sequel_world(3,17),
                 sequel_world(8,18),sequel_world(9,19),sequel_world(4,20,last_incoming=544),
                 sequel_world(8,21),sequel_world(5,22,last_incoming=447),sequel_world(8,23),sequel_world(6,24,last_incoming=479),
                 sequel_world(10,25,last_incoming=383),sequel_world(11,26),sequel_world(7,27,last_incoming=767),sequel_world(0,28)]
    planet2=next_worlds[2]
    p2_scene,p2_animation,p2_report=second_terrain(planet2,db)
    rooms.extend(next_worlds)
    msx,raw=cartridge("MSX","gradius")
    stone_tables,stone_poses,stone_report=compile_stones(rooms[1],palettes[0],msx,raw,db)
    third_tables,third_poses,third_report=compile_moai_waves(rooms[2],palettes[0],raw,db)
    fourth_tables,fourth_report=compile_stage4(rooms[3],palettes[0],raw,msx,stone_report['tracker_ink'],db)
    v5_graphics=json.loads((GAME/'referencia/V5/source/assets/metadata.json').read_bytes())
    fifth_page=v5_graphics['chr_pages_used']
    last_v5=max([v5_graphics['sprite_page'],*(bank for band in v5_graphics['bands'] for bank in band['banks'])])
    if fifth_page!=last_v5+1 or (fifth_page+8)*1024!=len(old)-16-4*BANK or any(chrrom[fifth_page*1024:(fifth_page+8)*1024]):
        raise ValueError('V5 title CHR padding')
    common_actors=enemy_poses[:3]+enemy_poses[13:25]+enemy_poses[25:29]+[limb_poses[22]]
    protected={v[1]//2 for pose in poses[:2*len(SHIP_STATES)]+common_actors for v in pose}
    protected.update(int(k[1:],16)//2 for k in beam_tables.splitlines()[1].strip()[3:].split(','))
    protected.add(star_tile//2)
    planet_protected=protected | {t//2 for pose in turret_poses for _,t,_,_ in pose}
    planet_objects,planet_tables,planet_scene,planet_report=compile_planet(
        second,turret_palette,bytes(chrrom[sequel_page*1024:(sequel_page+4)*1024]),planet_protected,db)
    p3_const,p3_scene,p3_wave,p3_report=compile_ruins(rooms[16],rooms[18],planet_objects,turret_palette,db)
    p4_const,p4_data,p4_report,p4_obj=compile_factory(rooms[19],planet_objects,planet_protected,turret_palette,db)
    p5_const,p5_data,p5_shapes,p5_report,p5_obj=compile_fifth_planet(rooms[21],p4_obj[0],planet_protected|set(p4_report["opening_pairs"]),turret_palette,db)
    # Keep the three opening poses and the seeker on their original OBJ pairs.
    from planet_one import drawings,Planet
    from stage5 import pack_actors
    _,native_poses=pack_actors(second,turret_palette,planet_objects,set(range(96)),
                              [im for _,im in drawings(Planet(),turret_palette)],allow_background=False)
    keep={t//2 for j,pose in enumerate(native_poses) if j<3 or 20<=j<24 for _,t,_,_ in pose}
    cr_data,cr_proof,cr_obj=compile_crystals(rooms[23:27],planet_objects,planet_protected|keep,turret_palette,db)
    guards={t//2 for pose in native_poses[:18] for _,t,_,_ in pose}
    p7_data,p7_obj,p7_boss,p7_proof=compile_seven(rooms[26],planet_objects,planet_protected|guards,turret_palette,db)
    vn_data,vn_obj,vn_proof=compile_homeworld(rooms[27],planet_objects,planet_protected|guards,turret_palette,db)
    second_page=len(chrrom)//1024
    p2_obj,p2_wave,p2_art=second_waves(planet2,turret_palette,bytes(chrrom[sequel_page*1024:(sequel_page+4)*1024]),planet_protected,db)
    chrrom.extend(p2_obj)
    p4_obj_regs=[]
    for sheet in (*p4_obj,p5_obj,cr_obj,p7_obj,vn_obj):
        for pos in range(0,4096,1024):
            page=sheet[pos:pos+1024]
            existing=next((i for i in range(len(chrrom)//1024) if chrrom[1024*i:1024*i+1024]==page),None)
            if existing is None:existing=len(chrrom)//1024;chrrom.extend(page)
            p4_obj_regs.append(existing)
    # Filled once the legacy OBJ windows have been assigned physical pages.
    boss_pages=[];private_boss_pages=set()
    assert not any(p7_boss[2048:])
    for off in range(0,2048,1024):
        bits=p7_boss[off:off+1024]
        j=next((i for i in range(len(chrrom)//1024) if chrrom[i*1024:(i+1)*1024]==bits),None)
        if j is None:
            j=len(chrrom)//1024;chrrom.extend(bits);private_boss_pages.add(j)
        boss_pages.append(j)
    planet_tables+=p2_wave
    planet_scene+=p2_scene
    planet_tables+=descriptors("n2_launch_ship",launch_poses,db)
    chrrom[sequel_page*1024:(sequel_page+4)*1024]=planet_objects
    fifth_palette=bytearray(palettes[0]);fifth_palette[14]=stone_report['tracker_ink']
    fifth_objects,fifth_tables,fifth_cells,fifth_masks,fifth_report=compile_fifth(
        rooms[4],fifth_palette,art[0][:3072].ljust(3072,b'\0')+inks[0][32:],protected,db)
    chrrom[fifth_page*1024:(fifth_page+8)*1024]=b''.join(fifth_objects)
    sixth_tables,sixth_masks,sixth_report=compile_sixth(rooms[5],palettes[0],db)
    ceiling_poses=[ [(-y-16,t,a^128,x) for y,t,a,x in pose] for pose in enemy_poses[3:9] ]
    rock_tables,stone_report['breakable_map_cells']=breakable_stones(rooms[1],raw,db)
    gun=fortress_gun(raw,rooms[6])
    seventh_page=len(chrrom)//1024
    seventh_obj,seventh_tables,seventh_masks,seventh_report=compile_seventh(
        rooms[6],palettes[0],art[0][:3072].ljust(3072,b'\0')+inks[0][32:],protected,db)
    chrrom.extend(seventh_obj)
    fortress,fortress_meta=compile_fortress(raw,rooms[7],db)
    eighth_page=len(chrrom)//1024
    eighth_protected=protected | {t//2 for pose in enemy_poses[3:9] for _,t,_,_ in pose}
    eighth_obj,eighth_tables,eighth_masks,eighth_report=compile_eighth(
        rooms[7],palettes[0],art[0][:3072].ljust(3072,b"\0")+inks[0][32:],eighth_protected,db)
    chrrom.extend(eighth_obj)
    combat=combat_tables(db,art[0],art[0],enemy_poses,turret_table,turret_poses,poses,stone_poses,rooms[1]["chr"],third_poses,rooms[2]["chr"],ceiling_poses,fifth_masks+sixth_masks+seventh_masks+eighth_masks)
    combat+=arm_collision_table(db,limb_poses,art[0])
    sound_tables,sound_report=field_sounds(db)
    fx_tables+=sound_tables
    for part,op in (('lo','<'),('hi','>')):
        fx_tables+=f'p2_attr_{part}:\n db '+','.join(f'{op}(arena_flower_attrs+{20*i})' for i in range(16))+'\n'
    routes=route_tables(raw)
    arena_lists={}
    def arena_page(tiles,attrs,palette,ox,oy,style,frames):
        nonlocal fx_tables
        scenery,table,handoff=compile_arena(rooms,routes,tiles,attrs,palette,ox,oy,style,frames,db)
        fx_tables+=table
        arena_lists.update(handoff)
        def decorate(page):
            if style==0:
                pos=SKY_TILE*16;stars=rooms[5]['boss_sky_chr']
                if any(page[pos:pos+len(stars)]):raise ValueError("Big Core and fine-scroll stars overlap")
                page=page[:pos]+stars+page[pos+len(stars):]
            return install_ink(arena_patterns(page,scenery),inks[2])
        return decorate
    for index,room in enumerate(rooms):
        room["chr"]=install_ink(room["chr"],inks[int(index>=12)])
    from latis_fields import shared_sprite_pages
    shared=shared_sprite_pages(ship_page[0],fifth_page,seventh_page,eighth_page)
    shared.update({ship_page[1]+3:ship_page[0]+3,59:47,60:46,
                   sequel_page:ship_page[0],second_page:ship_page[0],second_page+3:sequel_page+3})
    # A stage set whose own sprites all went to its third page keeps the second
    # page equal to the ship sheet's: the OBJ register maps it there, and the
    # physical page stays empty and out of the story atlas, free for new art.
    reserved_chr=[]
    for base in (fifth_page,fifth_page+4,seventh_page,seventh_page+4,eighth_page):
        for k in (1,2):
            p,canonical=base+k,ship_page[0]+k
            if p not in shared and chrrom[p*1024:(p+1)*1024]==chrrom[canonical*1024:(canonical+1)*1024]:
                shared[p]=canonical;reserved_chr.append(p)
    import latis_fields as latis_module
    latis_module.OBJ_ALIAS=dict(shared)
    p4_const+=db('p4_obj_pages',[shared.get(p,p) for p in p4_obj_regs])
    data=BankData()
    unique=compile_rooms(rooms,chrrom,data)
    # The third field window carries Gradius' common explosion pair. The
    # stronghold hull uses only the first two windows throughout the battle.
    boss_pages.append(rooms[26]['chr_tail']+1)
    p7_data+=db('p7_boss_pages',boss_pages)
    p7_proof['boss_pages']=boss_pages
    planet_upper=len(chrrom)//1024
    chrrom.extend(second['planet_upper'][:992]+second['chr'][190*16:192*16])
    second_upper=len(chrrom)//1024
    chrrom.extend(planet2['planet_upper'][:992]+planet2['chr'][190*16:192*16])
    checkpoints,ship_limits=room_checkpoints(rooms)
    inc=flight_data(assembled_poses,palettes,rooms,ship_page,len(poses))+checkpoints
    inc+=f"PLANET_UPPER = {planet_upper}\nPLANET_SWITCH = {second['planet_split']}\n"
    inc+=f"P2_UPPER = {second_upper}\nP2_SWITCH = {planet2['planet_split']}\nP2_OBJ = {second_page}\nP2_ROOM = 14\n"
    inc+=f"BONUS_TAIL_BASE = {rooms[8]['chr_page']}\n"
    cr_upper=len(chrrom)//1024
    cr_proof['upper']=cr_upper
    chrrom.extend(rooms[23]['planet_upper'][:992]+rooms[23]['chr'][190*16:192*16])
    inc+=f"CR_UPPER = {cr_upper}\nCR_SWITCH = {rooms[23]['planet_split']}\n"
    inc+=p3_const+p4_const+p5_const+rock_tables+f"COMMON_HUD = {rooms[0]['hud_page']}\nP6_ROOM = 23\nP6_BANK = 39\n"
    biases=[physical_bias(routes['end_lo'][i]+256*routes['end_hi'][i] if i<12 else rooms[i]['end']) if i in (0,1,2,3,4,12,14,16) else 0 for i in range(len(rooms))]
    inc+=db('field_biases',biases)
    flow_tables=motion_tables()+db('room_palettes',b''.join(r['palette'] for r in rooms))+db('flow_star_y',star_y)+f'FLOW_STAR_TILE = {star_tile}\n'
    flow_tables+=ship_limits  # read only by ship_motion.asm in the flow bank
    inc+=f"BRIEF_OBJ = {zoom_page}\nBRIEFING_SHIP_POSE = {len(assembled_poses)-2}\n"
    inc+=f"SECOND_ROOM = 12\nSECOND_TURRET = {turret_pose}\n"
    inc+=db("sequel_palette",turret_palette)+db("sequel_sprite_page",[sequel_page])
    inc+=db("sequel_obj_registers",[shared.get(p,p) for base in (sequel_page,second_page) for p in range(base,base+4)])
    core_pages,core_tables,core_meta=core_graphics(chrrom,db,arena_page,rooms[0]['hud_page'])
    p2_pages,p2_boss,boss2_evidence=mothership(chrrom,db,arena_page,rooms[0]['hud_page'])
    p2_boss+=p2_animation
    return_cart=Planet()
    burst=[return_cart.word(11,a) for a in (0xadbe,0xadc7)]
    p2_boss+=db('home_salvo_count',[w>>8 for w in burst])+db('home_salvo_wait',[w&255 for w in burst])
    p2_boss+=db('home_ray_wait',[return_cart.block(11,a,1)[0] for a in (0xadd7,0xaddb)])
    planet_tables+=db('home_open_delay',return_cart.block(0,0x4ea4,16))+db('n2_home_walk_y',return_cart.block(1,0x705d,8))
    core_tables+=f"CORE_RETURN_DELAY = {return_cart.block(11,0xaa63,1)[0]}\n"
    p2_boss+=db('home_ray_length',[return_cart.block(11,a,1)[0] for a in (0xae03,0xae0c)])
    inc+=core_pages+p2_pages
    eighth_tables+=fortress
    inc+=db('return_exit',[27,27,12,12,14,14,14,16,16,19,19,21,21,21,23,255])
    last_distances=[routes['end_lo'][6]+256*routes['end_hi'][6],256+fortress_meta['fort_stop'][0]]
    dissolve,dissolve_spares=dissolve_pages(raw,chrrom,rooms[6:8],last_distances)
    inc+=db("dissolve_chr",dissolve)
    inc+=db("dissolve_hud",[rooms[6]["hud_page"]])
    ending,ending_flight,ending_meta=ending_art(chrrom,db)
    inc+=ending
    core_tables+=ending_flight
    inc+=f"BOSS_FX_PAGE = {boss_fx_page}\n"
    inc+="CAPSULE_POSE = "+str(len(poses)+13)+"\n"
    for name,values in gun.items():
        # The gun's velocity steps are read only by stage7.asm in its own bank.
        if name.startswith("gun_vel_"):seventh_tables+=db(name,values)
        else:inc+=db(name,values)
    inc+=f"ARM_HEAD = {arm_start}\n"
    for name,values in arm_params.items():
        # stage6.asm alone reads the limb masks, from the sixth stage's bank.
        if name=="arm_masks":sixth_tables+=db(name,values)
        else:inc+=db(name,values)
    inc+=db("aim_angle",raw[0x2753:0x2853])
    velocity=[(v*(0x50+2*5)*8)>>8 for v in raw[0x2853:0x2893]]
    inc+=db("aim_lo",[v&255 for v in velocity])+db("aim_hi",[v>>8 for v in velocity])
    inc+=db("ship_axis_page",ship_page)
    for name,values in routes.items():
        if name=="exit_normal":values=[*values,14,14,16,16,19,19,19,21,21,23,23,26,26,26,23,255]
        if name=="exit_bonus":values=[*values,255,255,255,255,18,255,255,255,255,255,255,24,25,255,255,255]
        if name in ("bonus_end_lo","bonus_end_hi"):
            values=[*values,*([0]*(16-len(values))),rooms[16]["end"]>>(8 if name.endswith("hi") else 0)&255,*([0]*6),*(x>>(8 if name.endswith("hi") else 0)&255 for x in (479,383))]
        if name=="end_lo":values=[*values,*(r["end"]&255 for r in next_worlds)]
        if name=="end_hi":values=[*values,*(r["end"]>>8 for r in next_worlds)]
        inc+=db(name,values)
    lava_speeds=[struct.unpack_from("<hh",raw,0x318d+4*i) for i in range(8)]
    velocities=[((y if ceiling else -y)>>slow,x>>slow) for ceiling in range(2) for slow in range(2) for y,x in lava_speeds]
    initial=raw[0x499+10:0x499+12]
    for name,values in {
        "lava_stage1_lo":initial[:1],"lava_stage1_hi":initial[1:],
        "lava_duration":raw[0x2d16:0x2d18]+raw[0x2e49:0x2e4b],
        "lava_stage4_col":raw[0x2e3f:0x2e40],"lava_stage4_x":raw[0x2e4f:0x2e50],
        "lava_source_x":raw[0x318a:0x318d:2],"lava_source_y":[32+v for v in raw[0x3189:0x318d:2]],
        "lava_fast":raw[0x3157:0x3159]+raw[0x3160:0x3162],
        "lava_gravity":raw[0x2c8f:0x2c91]+raw[0x2c94:0x2c96],
        "lava_vy_lo":[v[0]&255 for v in velocities],"lava_vy_hi":[v[0]>>8&255 for v in velocities],
        "lava_vx_lo":[v[1]&255 for v in velocities],"lava_vx_hi":[v[1]>>8&255 for v in velocities],
    }.items():inc+=db(name,values)
    masks=[]
    for s in range(1,9):
        item=json.loads((BASE/"BaseMSX/AssetsROM"/msx["id"]/f"ondas/esquadroes-fase-{s}.json").read_bytes())
        start=item["source_sector_table"]["file_offset"]
        block=raw[start:start+16]
        if list(block)!=item["sectors_32_columns"]:raise ValueError(s)
        masks.extend(block)
    score,nes_voices_used,track_ids,kgc_ids=assemble_score(rooms[:12],data,db)
    inc+=score
    # Every first-cartridge field runs the shared sector producers (s4_sector_tick),
    # indexed by room. Room 0 has no art yet for the type 3 pair and the type 4
    # row (no free tile pair in its pattern windows), so their bits stay off.
    n1=n1_formations()
    if [m for st in range(1,9) for m in n1["stages"][st]["sectors"]]!=list(masks):
        raise ValueError("Sector masks differ between the catalogue and the disassembly")
    masks=bytes(m&~N1_WITHHELD if i<16 else m for i,m in enumerate(masks))
    third_tables+=db("sectors",masks)
    inc+=f"N1_STARTUP = {n1['startup_frames']}\n"
    # Fields 1-4 follow the MSX difficulty E111 (n1_rank.asm, n1_speed.asm).
    rules=n1_rank_rules()
    if rules["core_speed"]&255 or rules["rain"]!=raw[0xab98-0x4000]:
        raise ValueError("MSX difficulty operands")
    inc+=f"N1_RANK_CAP = {rules['cap']}\n"+"".join(f"N1_{k.upper()} = {rules[k]}\n" for k in
         ("curve","moai","rush_gap","rush_shot","s4_gap","walk","jump","mix","range","node","walker_fire",
          "bolt_base","bolt_cap","ring_base","stone_base","core_slow","core_fast","core_speed"))
    n1_rank_tables=db("n1_shoot",rules["shoot"])+db("n1_bursts",rules["bursts"])
    n1_rank_tables+=db("n1_time_lo",[t&255 for t in rules["rush_time"]])+db("n1_time_hi",[t>>8 for t in rules["rush_time"]])
    n1_rank_tables+=db("n1_vsine",rules["sine"])
    if raw[0x303f:0x3045]!=bytes.fromhex("2101602244e0") or raw[7*8192+0x145:7*8192+0x14b]!=bytes.fromhex("366023343e06"):
        raise ValueError("Original transition timer")
    inc+=f"FADE_PERIOD = {raw[0x3041]}\nFADE_STEPS = {raw[7*8192+0x14a]}\n"
    brief_tables,brief_meta=briefing(chrrom,data,db)
    sequel_sound=cartridge("MSX","gradius2")[1]
    fade=4*BANK+(0x6b24&8191)
    if sequel_sound[fade:fade+11]!=bytes.fromhex("fe60c0360023347efe02c0"):
        raise ValueError("Nemesis 2 music fade clock")
    inc+=f"SECOND_FADE_PERIOD = {sequel_sound[fade+1]}\nSECOND_FADE_STEPS = {sequel_sound[fade+9]}\n"
    cue_lists={};cues=[];cue_starts=[]
    for r in next_worlds:
        seq=tuple(r["cues"])
        if seq not in cue_lists:cue_lists[seq]=len(cues);cues.extend(seq)
        cue_starts.append(cue_lists[seq])
    requests=list(dict.fromkeys([0x3f]+[v for c,v in cues]+[0x3e,0x37,0x40,0x41,0x22,0x3c,0x38]))
    fm_tables,fm_report,kgc_report,late_scores=chapter_music(data,db,requests,kgc_ids)
    brief_tables+=db('campaign_fm',[len(requests)+kgc_ids.index(i) if i in kgc_ids else 255 for i in track_ids])
    inc+=f'KGC_FIRST = {len(requests)}\nLAT_MUSIC_FIRST = {len(requests)+len(kgc_ids)}\n'
    brief_tables+=core_tables
    brief_tables+=db("sequel_cue_start",cue_starts)
    brief_tables+=db("sequel_cue_lo",[c&255 for c,v in cues])+db("sequel_cue_hi",[c>>8 for c,v in cues])
    brief_tables+=db("sequel_cue_track",[requests.index(v) for c,v in cues])
    mounts=[];mount_lists={};mount_starts=[];mount_ends=[];mount_phases=[];original_start=0
    for r in next_worlds:
        if r['slot']>=24:
            mount_starts.append(0);mount_ends.append(0);mount_phases.append(0);continue
        key=tuple((a['trigger_scroll_column'],a['flag']) for a in r['mounts'])
        if key not in mount_lists:
            mount_lists[key]=len(mounts);mounts.extend(r['mounts'])
        mount_starts.append(mount_lists[key]);mount_ends.append(mount_lists[key]+len(key))
        mount_phases.append(1+(original_start-mount_lists[key])%4);original_start+=len(key)
    inc+=db("mount_start",mount_starts)
    gate_rom=Planet()
    gates=[(gate_rom.word(3,a),40+gate_rom.block(3,a+5,1)[0]) for a in (0xbf84,0xbf8d)]
    assert gates==[(356,176),(223,88)],gates
    p3_wave+=db('cr_gate_lo',[c&255 for c,y in gates])+db('cr_gate_hi',[c>>8 for c,y in gates])+db('cr_gate_y',[y for c,y in gates])
    p3_wave+=db("mount_end",mount_ends)+db("mount_phase_offsets",mount_phases)
    p3_wave+=db("mount_col_lo",[m["trigger_scroll_column"]&255 for m in mounts])+db("mount_col_hi",[m["trigger_scroll_column"]>>8 for m in mounts])
    p3_wave+=db('mount_drop',[1+(a['flag']>>7) if a['flag']&64 else 0 for a in mounts])
    p3_wave+=db("mount_y",[32+8*m["tile_row"]+8 for m in mounts])+db("mount_side",[5 if m["flag"]&32 else 0 for m in mounts])
    p3_wave+=f"MOUNT_COUNT = {len(mounts)}\nMOUNT_DELAY = {second['mount_delay']}\n"
    menu_table,menu_letters=menu_type(chrrom)
    brief_tables+=fm_tables
    menu_table+=f"FORGE_FM_COUNT = {len(requests)+len(kgc_ids)}\n"
    actor_tables,big_report=big_core(chrrom,db,arena_page)
    inc+=f"BIG_BASE = {big_report['chr_pages'][0]}\n"
    pause_start=len(chrrom)//1024
    menu_table+=pause_art(chrrom,db)
    field_fourth=bytearray(chrrom[1024*pause_start:1024*(pause_start+1)])
    overflow=rooms[21]['field_fourth']
    assert not any(overflow[32*16:42*16]) and any(overflow)
    field_fourth[:32*16]=overflow[:32*16]
    field_fourth[42*16:]=overflow[42*16:]
    p5_fourth=len(chrrom)//1024
    chrrom.extend(field_fourth)
    inc+=f'P5_FIELD_PAGE = {p5_fourth}\n'
    p5_report['field_page']=p5_fourth
    cr_fourth=bytearray(rooms[23]['cr_fourth'])
    cr_fourth[512:672]=field_fourth[512:672]
    inc+=f'CR_FIELD_PAGE = {len(chrrom)//1024}\n'
    inc+=db('room_field_last',[p5_fourth if i==21 else len(chrrom)//1024 if i==23 else r['hud_page'] for i,r in enumerate(rooms)])
    chrrom.extend(cr_fourth)
    spares=brief_meta.pop('spare_cells')+core_meta.pop('spare_cells')+boss2_evidence.pop('spare_cells')
    spares+=big_report.pop('spare_cells')
    for page in [*core_meta.pop('unused_huds'),big_report['chr_pages'][0]+3]:
        hud=rooms[0]['hud_page']
        if chrrom[page*1024:(page+1)*1024]!=chrrom[hud*1024:(hud+1)*1024]:raise ValueError(('HUD alias',page,hud))
        chrrom[page*1024:(page+1)*1024]=bytes(1024)
        spares.append((page,1,64))
    extras=[]
    field_pages={p for room0 in rooms for p in (room0['chr_page'],room0['chr_tail'],room0['chr_tail']+1,room0['hud_page'])}
    for page,slot,end in title_spares(v5_graphics,old[16+4*BANK:]):
        if page in field_pages:continue
        pos=1024*page+16*slot
        chrrom[pos:pos+16]=bytes(16)
        if any(old[16+4*BANK+1024*page+16*slot:16+4*BANK+1024*page+16*slot+16]):extras.append((page,slot,end))
        else:spares.append((page,slot,end))
    # The vertical Life Force sheet ends after the pilot, weapons and star.
    # The remaining transparent cells never appear in an OBJ descriptor.
    last_pair=(len(art[1])+31)//32
    for tile in range(2*last_pair,192):
        page=ship_page[1]+tile//64;slot=tile%64
        if not slot or page in field_pages:continue
        if any(chrrom[1024*page+16*slot:1024*page+16*slot+16]):raise ValueError(('Vertical OBJ guard',tile))
        extras.append((page,slot,slot+1))
    # Boss-only pages can share the space after their final referenced tile
    # with cinematics. Skip a pre-existing page mapped by other consumers.
    used_boss=set(p7_proof['tables']['p7_hull'])|set(p7_proof['tables']['p7_barriers'])|set(p7_proof['tables']['p7_beam_tiles'])|set(p7_proof['tables']['p7_broken_core'])|set(p7_proof['tables']['p7_star_tile'])
    for reg,page in enumerate(boss_pages):
        if page in private_boss_pages:
            spares.extend((page,i,i+1) for i in range(64) if 64*reg+i not in used_boss)
    # The close-up OBJ sheets use the opening pairs and pairs 120..123 for stars.
    # Ending backgrounds occupy only the referenced planet, text and meter tiles.
    zoom_used=max(t//2 for pose in zoom_poses+launch_poses for _,t,_,_ in pose)+1
    for n in range(zoom_used*2,240):
        spares.append((zoom_page+n//64,n%64,n%64+1))
    import re
    end_bg=int(re.search(r"END_BG = (\d+)",ending).group(1))
    debris_chr=int(re.search(r"END_SPRITES = (\d+)",ending).group(1))
    spares.append((debris_chr,16,64))
    # Only the first three pages of the first bonus tileset are mapped.
    # Its fourth page is the same HUD already selected through COMMON_HUD.
    bonus_hud=rooms[8]['chr_page']+3
    if bonus_hud in field_pages or chrrom[1024*bonus_hud:1024*(bonus_hud+1)]!=rooms[0]['chr'][3072:]:
        raise ValueError("Unused bonus HUD page")
    chrrom[1024*bonus_hud:1024*(bonus_hud+1)]=bytes(1024)
    spares.append((bonus_hud,1,64))
    for n in range(256):
        if n*16>=len(bytes(chrrom[1024*end_bg:1024*(end_bg+4)]).rstrip(b"\0")):
            spares.append((end_bg+n//64,n%64,n%64+1))
    p4_boss_data,p4_boss_report=factory_boss_art(chrrom,spares,rooms[19],db,rooms[21])
    spares.extend(extras)
    spares.extend(dissolve_spares)
    for p,canonical in shared.items():
        if chrrom[p*1024:(p+1)*1024]!=chrrom[canonical*1024:(canonical+1)*1024]:
            raise ValueError(("Different hardware sprite windows",p,canonical))
        if any(p in (r['chr_page'],r['chr_tail'],r['chr_tail']+1) for r in rooms):
            raise ValueError(("Sprite page is also a terrain register",p))
        chrrom[p*1024:(p+1)*1024]=bytes(1024)
        if p not in reserved_chr:spares.append((p,1,64))
    cinema_tables,cinema_proof,logo,atlas=compile_cinema(chrrom,data,db,spares,requests,list(dict.fromkeys(logo_art()[0].values())))
    # A story shot may already point at a transparent cell in an older field.
    scenic={(pages[t//64],t%64) for screen,pages in cinema_proof["expected"] for t in set(screen[:960])}
    lent=field_spares(rooms)-scenic
    for page,n in lent:
        if any(atlas.pages[page][n]):raise ValueError(("Field CHR allocation",page,n))
        atlas.free[page].add(n)
    from latis_art import actor_tables as latis_actor_tables
    latis_objects, latis_object_report=latis_actor_tables(atlas,data,db,palettes)
    latis=latis_fields(atlas,data)
    latis_tables=latis_native_tables(latis,late_scores,len(requests)+len(kgc_ids),db)+latis_objects
    from latis_art import arenas as latis_arenas
    latis_arena_tables, latis_bosses=latis_arenas(atlas,data,db)
    from latis_story import film_cart, story_screens, film_cues
    film_directory,film_names,film_proof,latis_pictures=film_cart(atlas,data,db,story_screens())
    latis_tables+=latis_arena_tables+film_directory+film_cues(film_names,data,db)
    from gofer_story import caption_cart,extra_captions,narrative_cues,opening_pictures,main_caption_decks
    gofer_fonts=main_caption_decks(atlas)
    from gofer_actors import install_actors
    gofer_enemies=install_actors(atlas,data,db,palettes[0],[shared.get(p,p) for p in range(sequel_page,sequel_page+4)])
    from gofer_gear import pack as pack_gofer_gear
    gofer_gear,gofer_labels,gofer_names,gofer_service_dir=pack_gofer_gear(atlas,data,db,int(re.search(r'MENU_CHR = (\d+)',menu_table)[1]))
    from gofer_fields import compile_courses
    gofer=compile_courses(atlas,data)
    from gofer_final import bind_final_art
    bind_final_art(gofer[10],atlas)
    gofer_captions,gofer_caption_ids,gofer_caption_dir=caption_cart(atlas,data,db,extra_captions(),gofer_fonts)
    gofer_directory=data.add(b''.join(f['address'] for f in gofer))
    gofer_tables=f"GOFER_BANK = 35\nGOFER_AUX_BANK = 34\nGOFER_AUX_START = {GOFER_AUX_START}\nGOFER_DIR_BANK = {gofer_directory[0]}\nGOFER_DIR = {gofer_directory[1]}\n"
    from gofer_stars import star_tables
    gofer_star_code=star_tables(atlas,palettes[0],db)
    from gofer_art import battle_program,native_actor_tables
    gofer_guards,gofer_guard_proof,gofer_final_tables=battle_program(atlas,data,db,gofer[10])
    from gofer_score import compile_score,compile_epilogue_sound
    gofer_score,gofer_song_material=compile_score(data,db)
    gofer_final_tables+=compile_epilogue_sound(data,db)
    gofer_pictures,gofer_opening_proof=opening_pictures(atlas,data)
    from gofer_epilogue import epilogue_cart,flyby_tables
    from gofer_art import shot_contacts
    gofer_final_tables+=flyby_tables(db)+shot_contacts(db)+gofer_star_code
    ending_first=len(film_names)+len(gofer_opening_proof)
    closing,ending_cues,ending_artwork,ending_order=epilogue_cart(atlas,data,db,gofer_caption_ids,ending_first)
    gofer_tables+=ending_cues
    films=data.add(latis_pictures+gofer_pictures+closing)
    latis_tables+=f'LAT_PICTURE_BANK = {films[0]}\nLAT_PICTURE_DIRECTORY = {films[1]}\n'
    gofer_tables+=gofer_guards+gofer_enemies+gofer_gear+native_actor_tables(db)+gofer_captions+gofer_score
    gofer_tables+=narrative_cues(data,db,gofer_caption_ids,len(film_names))
    menu_table+=menu_screens(db,logo)+escape_picture(db,rooms[7],256+fortress_meta["fort_stop"][0])
    cinema_tables+=db('cin_msx_stage',[r['native_stage'] for r in next_worlds])
    p5_data+=db('home_world',[r['native_stage'] for r in next_worlds])
    cr_data+=db('home_continue_rank',[(14-r['native_stage'])//2 if r['native_stage']<=6 else 255 for r in next_worlds])
    arena_slots=sorted(arena_lists)
    assert arena_slots==[0,1,2,3,4,12,14,16]
    live_groups=((0,16),(1,),(2,),(3,),(4,),(12,14))
    live_binary=''.join(' base $c000\n'+''.join(arena_lists[i][0] for i in group)+f'story_free_{47+k}:\n pad $e000,$ff\n'
                        for k,group in enumerate(live_groups))
    third_tables+='LIVE_BATCHES = 5\n' + ''.join(arena_lists[i][1] for i in arena_slots)
    for part,op in (('lo','<'),('hi','>')):
        third_tables+=f'live_dir_ptr_lo_{part}:\n db '+','.join(f'{op}live_{i}_ptr_lo' for i in arena_slots)+'\n'
    third_tables+=db('s7_open_y',[raw[a-0x4000]+40 for a in (0xa599,0xa59e)])
    third_tables+=db('live_stage_slot',[arena_slots.index(i) if i in arena_slots else 255 for i in range(len(rooms))])
    third_tables+=db('live_bank_slot',[next(n for n,g in enumerate(live_groups) if i in g) for i in arena_slots])
    triggers=[(routes['end_lo'][i]+256*routes['end_hi'][i] if i<12 else rooms[i]['end'])-1 for i in arena_slots]
    third_tables+=db('live_prep_lo',[d&255 for d in triggers])+db('live_prep_hi',[d>>8 for d in triggers])
    actor_tables+=descriptors("s4_ceiling",ceiling_poses,db)
    actor_tables+=stone_tables
    actor_tables+=panel_tables(db)
    actor_tables+=db("n1_sine",rules["sine"])
    actor_tables+=db("carrier_schedule",raw[3*BANK+0x5c7:3*BANK+0x5d7])
    actor_tables+=moai_tables(rooms[2]['moais'],rooms[2]['moai_forms'],rooms[2]['width'],db)
    offsets=[int((delta-12)*phase/4)&255 for phase in range(4) for delta in range(32)]
    actor_tables+=db('motion_offset',offsets)
    # The 35 data slots precede fixed-numbered native program windows, even if compression leaves slots vacant.
    data.pages.extend(bytearray() for _ in range(35-len(data.pages)))
    if data.pages[ARMS_PAGE]:raise ValueError(("Data in LATIS_ARMS_BANK",len(data.pages[ARMS_PAGE])))
    inc+=f"LATIS_ARMS_BANK = {LATIS_ARMS_BANK}\n"
    inc+=f"END_CODE_BANK = {5+len(data.pages)}\nACTOR_BANK = {6+len(data.pages)}\nFORGE_BANK = {7+len(data.pages)}\nCOMBAT_BANK = {8+len(data.pages)}\n"
    inc+=f"FX_BANK = {9+len(data.pages)}\nTHIRD_BANK = {10+len(data.pages)}\nFLOW_BANK = {11+len(data.pages)}\nFIRST_LIVE_BANK = {12+len(data.pages)}\n"
    inc+=f"FIFTH_BANK = {18+len(data.pages)}\nFIFTH_SCENE = {19+len(data.pages)}\nS5_OBJECTS = {fifth_page}\n"
    inc+=f"SIXTH_BANK = {20+len(data.pages)}\nS6_MASK_BASE = {52+len(fifth_masks)}\n"
    inc+=f"SEVENTH_BANK = {21+len(data.pages)}\nS7_MASK_BASE = {52+len(fifth_masks)+len(sixth_masks)}\nS7_OBJECTS = {seventh_page}\n"
    inc+=f"EIGHTH_BANK = {22+len(data.pages)}\nS8_MASK_BASE = {52+len(fifth_masks)+len(sixth_masks)+len(seventh_masks)}\nS8_OBJECTS = {eighth_page}\n"
    inc+=f"PLANET_BANK = {23+len(data.pages)}\nPLANET_SCENE = {24+len(data.pages)}\n"
    inc+=f"P2_BOSS_BANK = {25+len(data.pages)}\n"
    inc+=f"P3_BANK = {26+len(data.pages)}\nP3_SCENE = {27+len(data.pages)}\n"
    output=GAME/"build";output.mkdir(exist_ok=True)
    # NL_KEEP_TEMP=<folder> keeps the generated .inc files and the asm6f listing for debugging.
    keep=os.environ.get("NL_KEEP_TEMP")
    if keep:
        shutil.rmtree(keep,ignore_errors=True);Path(keep).mkdir(parents=True)
    with (contextlib.nullcontext(keep) if keep else tempfile.TemporaryDirectory(dir=output)) as tmp:
        temp=Path(tmp)
        (temp/'cinema_tables.inc').write_text(cinema_tables,encoding='ascii')
        shutil.copyfile(GAME/'src/cinema.asm',temp/'cinema.asm')
        shutil.copyfile(GAME/'src/cinema_bridge.asm',temp/'cinema_bridge.asm')
        (temp/"live_blocks.inc").write_text(live_binary,encoding='ascii')
        (temp/"flow_tables.inc").write_text(flow_tables,encoding="ascii")
        (temp/"assets.inc").write_text(inc,encoding="ascii")
        (temp/"p2_boss.inc").write_text(p2_boss,encoding="ascii")
        (temp/"p5_actors.inc").write_text(p5_data,encoding="ascii")
        (temp/"cr_tables.inc").write_text(cr_data,encoding="ascii")
        (temp/"latis_tables.inc").write_text(latis_tables,encoding="ascii")
        (temp/"gofer_tables.inc").write_text(gofer_tables,encoding="ascii")
        (temp/"gofer_final.inc").write_text(gofer_final_tables,encoding="ascii")
        (temp/"vn_tables.inc").write_text(vn_data,encoding="ascii")
        (temp/"p7_tables.inc").write_text(p7_data,encoding="ascii")
        (temp/"p5_cells.inc").write_text(p5_shapes,encoding="ascii")
        (temp/"p4_data.inc").write_text(p4_data,encoding="ascii")
        (temp/"p4_boss.inc").write_text(p4_boss_data,encoding="ascii")
        (temp/"p3_scene.inc").write_text(p3_scene,encoding="ascii")
        (temp/"p3_wave.inc").write_text(p3_wave,encoding="ascii")
        (temp/"planet.inc").write_text(planet_tables,encoding="ascii")
        (temp/"planet_scene.inc").write_text(planet_scene,encoding="ascii")
        (temp/"stage8.inc").write_text(eighth_tables,encoding="ascii")
        (temp/"stage7.inc").write_text(seventh_tables,encoding="ascii")
        (temp/"stage6.inc").write_text(sixth_tables+n1_rank_tables,encoding='ascii')
        (temp/"stage5.inc").write_text(fifth_tables,encoding="ascii")
        (temp/"stage5_scene.inc").write_text(fifth_cells,encoding="ascii")
        (temp/"stage4.inc").write_text(fourth_tables,encoding="ascii")
        (temp/"moai_waves.inc").write_text(third_tables,encoding="ascii")
        (temp/"field_tables.inc").write_text(fx_tables,encoding="ascii")
        (temp/"beam_art.inc").write_text(beam_tables,encoding="ascii")
        (temp/"combat_tables.inc").write_text(combat,encoding="ascii")
        (temp/"forge_tables.inc").write_text(menu_table,encoding="ascii")
        (temp/"actor_tables.inc").write_text(actor_tables,encoding="ascii")
        (temp/"briefing_tables.inc").write_text(brief_tables,encoding="ascii")
        for name in ("gofer_movie.asm","gofer_aux.asm","gofer_music.asm","gofer_arms.asm","gofer_equipment.asm","gofer_prizes.asm","gofer.asm","latis.asm","latis_film.asm","latis_relic.asm","latis_objects.asm","latis_encounters.asm","latis_boss.asm","oam_parts.asm","apu_note.asm","homeworld.asm","stronghold.asm","crystal.asm","packed_fields.asm","planet_five.asm","organic_field.asm","planet_four.asm","factory_boss.asm","factory_bridge.asm","factory_video.asm","factory_lights.asm","factory_beam.asm","factory_fixed.asm","theater.asm","planet_three.asm","ruins.asm","ruins_bridge.asm","ruin_secrets.asm","planet_two_animation.asm","planet_two.asm","planet_two_scene.asm","planet_two_boss.asm","planet.asm","planet_objects.asm","planet_scene.asm","planet_bridges.asm","stage8.asm","stage8_bridges.asm","stage8_scene.asm","stage7.asm","stage7_bridges.asm","stage6.asm","stage6_sky.asm","stage6_bridges.asm","stage6_hits.asm","stage5.asm","stage5_scene.asm","stage5_bridges.asm","first_wave.asm","stage4.asm","stage4_actors.asm","stage4_bridges.asm","rocks.asm","flow.asm","flow_resident.asm","ship_motion.asm","moai_waves.asm","n1_rank.asm","n1_speed.asm","n1_stone.asm","stage_bridges.asm","live_arena.asm","stone_field.asm","scene.asm","scene_bridge.asm","scene_video.asm","arena.asm","field_fx.asm","effect_hooks.asm","music_writes.asm","combat.asm","late_panel.asm","late_window.asm","latis_arms.asm","capsules.asm","draw_drops.asm","forge.asm","forge_video.asm","flight_actors.asm","moai_logic.asm","motion.asm","campaign_audio.asm","briefing.asm","briefing_load.asm","chapter_music.asm","sequel.asm","sequel_core.asm","chapter_menu.asm","music.asm","hud.asm","hud_layout.asm","secrets.asm","arms.asm","ordnance.asm","fortress.asm","finale.asm","ending.asm","ending_nmi.asm","volcano.asm"):
            shutil.copyfile(GAME/"src"/name,temp/name)
        modules=assemble("flight.asm","flight.bin",temp)
        labels=labels_from_listing(temp/"flight.asm.lst")
        # LATIS_ARMS_BANK: the code assembled last, at $C000, must stay in its 8 KiB window.
        arms_size=labels['latis_arms_end']-labels['latis_arms']
        if labels['latis_arms']!=0xc000 or not 0<=arms_size<=BANK:
            raise ValueError(('LATIS_ARMS_BANK code outgrew its window',hex(labels['latis_arms']),hex(labels['latis_arms_end'])))
        data.pages[ARMS_PAGE]=bytearray(modules[len(modules)-arms_size:])
        modules=modules[:len(modules)-arms_size]
        movie_size=labels['late_movie_end']-labels['late_movie']
        sample_info=json.loads((GAME/'referencia/V5/source/music_audit.json').read_text())['samples']
        if labels['late_movie']!=0x8000 or not 0<movie_size<=min(s[0] for s in sample_info)-0xc000:
            raise ValueError('Epilogue code overlaps a V5 DPCM sample')
        if title[2*BANK:2*BANK+movie_size]!=b'\xff'*movie_size:raise ValueError('V5 DPCM prefix occupied')
        title[2*BANK:2*BANK+movie_size]=modules[-movie_size:]
        modules=modules[:-movie_size]
        first_aux=labels['gofer_aux_dispatch'];last_aux=labels['gofer_aux_end']
        if not (first_aux==GOFER_AUX_START<last_aux<=0xe000 and len(data.pages[29])<=first_aux-0xc000):
            raise ValueError(('RC-764 auxiliary PRG window',first_aux,last_aux,len(data.pages[29])))
        size_aux=last_aux-first_aux
        aux_data=len(data.pages[29])
        data.pages[29].extend(bytes([255])*(first_aux-0xc000-len(data.pages[29]))+modules[-size_aux:])
        modules=modules[:-size_aux]
        bridge=assemble("start.asm","start.bin",temp)
        first,end_obj=min(shared),max(shared)+1
        (temp/'obj_registers.inc').write_text(f'OBJ_FIRST = {first}\nOBJ_END = {end_obj}\n'+
              db('obj_page_map',[shared.get(i,i) for i in range(first,end_obj)]),encoding='ascii')
        obj_decoder=assemble('obj_registers.asm','obj_registers.bin',temp)
        for slot,part in ((34,-5),(33,-4),(32,-3),(31,-2),(30,-1)):
            end=(part+1)*BANK or None
            data.pages[slot]=bytearray(modules[part*BANK:end])
        extra=modules[BANK*MODULE_BANKS+1000:-5*BANK]
        if len(extra)!=0x1d00+0x1800+92+28:raise ValueError(("Factory PRG layout",len(extra)))
        for dest,start,blob in ((title,BANK+0x100,extra[:0x1d00]),(title,2*BANK+0x800,extra[0x1d00:0x3500]),(fixed,0x428,extra[0x3500:0x355c]),(fixed,0x4a4,extra[0x355c:])):
            if any(x!=255 for x in dest[start:start+len(blob)]):raise ValueError("Occupied V5 PRG window")
            dest[start:start+len(blob)]=blob
        modules=modules[:BANK*MODULE_BANKS+1000]
        if not BANK*MODULE_BANKS+685 < len(modules) <= BANK*MODULE_BANKS+685+315 or len(bridge)>130:
            raise ValueError("Code outgrew its bank")
        # Both NMI entries have low byte $47, maintaining identical page-cross timing.
        # All absolute calls in V5 NMI still target fixed PRG. Relative targets stay inside.
        title_nmi=fixed[0x247:0x2ca]
        if title[BANK+0x47:BANK+0x47+len(title_nmi)]!=b"\xff"*len(title_nmi):
            raise ValueError("Title audio bank is occupied")
        title[BANK+0x47:BANK+0x47+len(title_nmi)]=title_nmi
        title_irq=fixed[0x2ca:0x2f8]
        if title[BANK+0xca:BANK+0xf8]!=b"\xff"*len(title_irq):raise ValueError("Title IRQ bank")
        title[BANK+0xca:BANK+0xf8]=title_irq
        if len(obj_decoder)>0xe2a9-0xe247 or title_nmi[-1]!=0x40 or title_irq[-1]!=0x40:
            raise ValueError('Fixed OBJ selector overlaps a V5 interrupt target')
        fixed[0x247:0x247+len(obj_decoder)]=obj_decoder
        fixed[-2:]=bytes.fromhex("caa0")
        if fixed[0x196:0x19d]!=bytes.fromhex("a90085074ca5e1") or fixed[0x1b00:0x1b00+len(bridge)]!=b"\xff"*len(bridge):
            raise ValueError("Title entry changed")
        if fixed[0x16a:0x174]!=bytes.fromhex("a5052908f007a9008506") or fixed[0x104:0x107]!=bytes.fromhex("20f881"):
            raise ValueError("V5 cursor and foreground music entry")
        fixed[0x16a:0x170]=bytes.fromhex("2040fb4c90e1")
        fixed[0x104:0x107]=bytes.fromhex("2070fb")
        fixed[0x196:0x199]=bytes.fromhex("4c00fb")
        fixed[0x1b00:0x1b00+len(bridge)]=bridge
        for address,chunk in ((0xfb82,modules[MODULE_BANKS*BANK:MODULE_BANKS*BANK+332]),(0xfd46,modules[MODULE_BANKS*BANK+332:MODULE_BANKS*BANK+685]),(0xfebf,modules[MODULE_BANKS*BANK+685:])):
            offset=address-0xe000
            if any(b!=255 for b in fixed[offset:offset+len(chunk)]):
                raise ValueError(("V5 fixed window already used",hex(address)))
            fixed[offset:offset+len(chunk)]=chunk
        fixed[-6:-4]=bytes.fromhex("47a0")
        prg=bytes(title)+modules[:2*BANK]+b"".join(bytes(b).ljust(BANK,b"\xff") for b in data.pages)
        prg+=modules[2*BANK:MODULE_BANKS*BANK]
        prg=data.install_tails(prg,labels)
        size=1<<(len(prg)+BANK-1).bit_length()
        prg=prg.ljust(size-BANK,b"\xff")+fixed
        chrrom.extend(bytes((1<<(len(chrrom)-1).bit_length())-len(chrrom)))
        if len(prg)>512*1024 or len(chrrom)>256*1024:
            raise ValueError(("VRC7 address range exceeded",len(prg),len(chrrom),len(data.pages)))
        legacy_ref=(GAME/"referencia/V5/source/Nemesis_Legends_VRC7_Demo_V5_Legacy.nes").read_bytes()
        if legacy_ref[16:]!=old[16:] or legacy_ref[7]!=0x50:
            raise ValueError("V5 legacy cartridge")
        head=bytearray(legacy_ref[:16])
        head[4]=len(prg)//16384
        head[5]=len(chrrom)//8192
        head[6]|=2
        rom=bytes(head)+prg+bytes(chrrom)
        if (head[6]>>4 | head[7]&0xf0)!=85 or head[7]&12 or not head[6]&2:
            raise ValueError("Original N8 iNES header")
        verify_columns(rom,rooms,16+len(prg),lent)
        for axis,page in enumerate(ship_page):
            off=16+len(prg)+page*1024
            if rom[off:off+len(art[axis])]!=art[axis]:
                raise ValueError("Player CHR in final cartridge")
        audio_tables={name: {"bank":bank, "address":labels[name], "count":count}
                      for name,bank,count in (("pulse_lo",3,128),("pulse_hi",3,128),
                                              ("fm_low",5+len(data.pages),128),("fm_high",5+len(data.pages),128),
                                              ("fm_presets",5+len(data.pages),5))}
        audit=audit_cart(rom,old,labels,rooms,assembled_poses,evidence,temp,5+len(data.pages),{"turret_ids":turret_ids,"tracks":fm_report})
        if audit['nemesis2_panels']['pose_sha256'] != brief_meta['pose_sha256']:
            raise ValueError('Briefing reconstruction differs from the original panel sequence')
        report={"first_nemesis_stage_8":eighth_report,"first_nemesis_stage_7":seventh_report,"first_nemesis_stage_6":sixth_report,"first_nemesis_stage_5":fifth_report,"first_nemesis_stage_4":fourth_report,"first_nemesis_stage_3":third_report,"first_nemesis_stage_2":stone_report,"field_explosions":blast_report,"field_sounds":sound_report,"native_audio_tables":audio_tables,"audit":audit,"first_big_core":big_report,"moais":rooms[2]['moai_sources'],"fleet":fleet_sources(),"mapper":85,"header":"iNES 1.0","sha256":hashlib.sha256(rom).hexdigest(),
                "n8_ines1_sha256":hashlib.sha256(rom).hexdigest(),"reference_v5_sha256":V5_HASH,"prg_bytes":len(prg),"chr_bytes":len(chrrom),
                "ppu_columns_verified":sum(r["width"] for r in rooms),"distinct_column_records":unique,
                "stage_slots":[{"slot":r["slot"],"columns":r["width"],"chr_page":r["chr_page"]} for r in rooms],
                "player_rom":cartridge("NES","salamander")[0]["sha256"],
                "nes_score_voices":nes_voices_used,"first_ending":ending_meta,"second_core":core_meta,"sequel_maps":[{"msx_internal_stage":r["native_stage"],"columns":r["width"],"mounts":len(r["mounts"])} for r in next_worlds],"second_stage":{"msx_internal_stage":1,"world_columns":second["width"],"terrain_start":second["tile_start"],"terrain_stop_exclusive":second["tile_stop"],"solid_tile_limit":second["collision_limit"],"turret_spawns":len(second["mounts"]),"nes_turret_and_projectile_poses":turret_ids},"nemesis2_briefing":brief_meta,"nemesis2_music":fm_report,"nemesis_sccplus":kgc_report,"chapter_menu_type":menu_letters,"briefing_player_sources":zoom_ids,"fortress":fortress_meta,"first_nemesis_routes":routes,"ship_pose_count":len(proof),"player_poses":proof,"encounter_poses":enemy_ids}
        report["prg_space"]=prg_space(data,aux_data,labels,prg)
        report["chr_free_pages"]=[p for p in reserved_chr if not any(chrrom[p*1024:(p+1)*1024])]
        report["field_effects_audit"]=verify_field(rom,labels,5+len(data.pages),rooms,routes,temp)
        report["revision_audit"]=verify_revision(rom,labels,5+len(data.pages),report,temp)
        report["combat_audit"]=verify_combat(rom,labels,5+len(data.pages),report,temp)
        report["scene_audit"]=verify_scenes(rom,labels,5+len(data.pages),report,temp)
        report["flight_handoffs"]=verify_handoffs(rom,labels,5+len(data.pages),rooms)
        report["encounters_audit"]=verify_encounters(rom,labels,5+len(data.pages),report,temp)
        report["stage4_audit"]=verify_fourth(rom,labels,5+len(data.pages),report,temp)
        report["stage5_audit"]=verify_fifth(rom,labels,5+len(data.pages),report)
        report["stage6_audit"]=verify_sixth(rom,labels,5+len(data.pages))
        report["stage7_audit"]=verify_seventh(rom,labels,5+len(data.pages))
        report["n1_formations_audit"]=verify_n1_formations(rom,labels,5+len(data.pages))
        report["n1_rank_audit"]=verify_n1_rank(rom,labels,5+len(data.pages))
        report["n1_collision_audit"]=verify_n1_collision(rom,labels,5+len(data.pages))
        planet_report["readback"]=verify_planet(rom,labels,5+len(data.pages),planet_upper,second["planet_split"])
        report["nemesis2_first_planet"]=planet_report
        report["nemesis2_second_planet"]=dict(**p2_report,poses=p2_art,boss=boss2_evidence,readback=verify_second(rom,labels,5+len(data.pages),planet2,second_page,second_upper))
        report["nemesis2_third_planet"]=verify_ruins(rom,labels,5+len(data.pages),rooms,p3_report)
        report["nemesis2_fourth_planet"]=verify_factory(rom,labels,rooms,p4_report,p4_boss_report)
        report["nemesis2_sixth_planet"]=verify_crystals(rom,labels,rooms[23:26],cr_proof)
        report["nemesis2_seventh_planet"]=verify_seven(rom,labels,rooms[26],p7_proof)
        report["nemesis2_fifth_planet"]=verify_fifth_planet(rom,labels,rooms,p5_report)
        report["nemesis2_cutscenes"]=verify_cinema(rom,labels,5+len(data.pages),cinema_proof,next_worlds,requests)
        report["nemesis2_return_six"]=verify_homebound(rom,labels,rooms[23],turret_pose,turret_ids,
            report["nemesis2_cutscenes"],5+len(data.pages))
        report["nemesis2_return_five"]=verify_return_five(rom,labels,rooms[21],report["nemesis2_cutscenes"],11+len(data.pages))
        from latis_audit import verify as verify_latis
        report["salamander"]=verify_latis(rom,labels,latis,latis_bosses,film_names,film_proof)
        from gofer_audit import verify as verify_gofer
        report["nemesis3_fields"]=verify_gofer(rom,gofer_directory,gofer)
        from gofer_audit import verify_battles
        report["nemesis3_bosses"]=verify_battles(rom,labels,gofer_guard_proof,gofer[10],gofer_directory)
        from gofer_audit import verify_ending,verify_score,verify_narrative,verify_actors
        report["nemesis3_enemies"]=verify_actors(rom,labels)
        from gofer_audit import verify_gear
        report["nemesis3_equipment"]=verify_gear(rom,labels,gofer_labels,gofer_names)
        from gofer_workshop import verify_workshop
        report["nemesis3_equipment"]["workshop"]=verify_workshop(rom,gofer_service_dir,gofer_labels)
        report["nemesis3_ending"]=verify_ending(rom,labels,gofer_caption_ids,gofer_caption_dir,films,ending_first,ending_artwork,ending_order)
        report["nemesis3_score"]=verify_score(rom,labels)
        from gofer_audit import verify_epilogue_motion
        report["nemesis3_ending"]["hardware"]=verify_epilogue_motion(rom,labels)
        report["nemesis3_cinema"]=verify_narrative(rom,labels,gofer_caption_ids,films,len(film_names),gofer_opening_proof)
        report["nemesis2_homeworld"]=verify_homeworld(rom,labels,rooms[27],report["nemesis2_cutscenes"])
        report["stage8_audit"]=verify_eighth(rom,labels,5+len(data.pages))
        from campaign_route import verify as verify_campaign_route
        report["campaign_route"]=verify_campaign_route(rom,labels,gofer_directory,gofer,report)
        for name,content in [("Nemesis_Legends_VRC7_N8.nes",rom),("verificacao.json",json.dumps(report,ensure_ascii=False,indent=2).encode("utf-8"))]:
            tmpfile=temp/name; tmpfile.write_bytes(content);os.replace(tmpfile,output/name)
        for name in ("nemesis-fase-4.png","nemesis-fase-3.png","pausa.png","fase-2-inimigos.png","inicio-nemesis.png","explosoes-gradius.png","nemesis-voo.png","naves-life-force.png","nemesis2-naves.png","nemesis2-voo.png","inimigos-gradius-ii.png","silicon-forge.png","theater-mode.png","option-gradius-ii-j1.png","option-gradius-ii-j2.png"):
            os.replace(temp/name,output/name)
    print(f"{output} | {len(rom)} bytes | {len(proof)} poses | {report['ppu_columns_verified']} colunas")

if __name__=="__main__":
    main()
