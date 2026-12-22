"""Stage three of the first MSX cartridge: formations and the encounter before Big Core."""
from functools import lru_cache
import struct
import sys

import numpy as np
from PIL import Image

from assets import BASE, cartridge
from asset_rom import sprite16, tms_pose
from flight_combat import opaque
from stone_field import classic_frames, pack_field_sprites


@lru_cache(maxsize=1)
def source_art():
    row, raw = cartridge("MSX","gradius")
    sys.path.insert(1,str(BASE/"vendor/msx-gradius/tools"))
    import graficos as g
    vr = g.caracteres_de_la_fase(raw,3)
    word = lambda p: struct.unpack_from("<H",raw,p-0x4000)[0]
    for part in (0,3):
        p = word(0x425a)-0x4000+18+part
        src, tile = struct.unpack_from("<HB",raw,p)
        g.descomprime(raw,vr,g.banco_de(src,g.GRAFICOS),src,0x1800+8*tile)
    desc = word(0x6af6)-0x4000
    def msx_sprite(kind):
        mode,pattern,ink,_ = raw[desc+4*kind:desc+4*kind+4]
        if mode:
            raise ValueError("Stage three TMS sprite descriptor")
        return f"{row['id']}/SPR/{pattern:02X}/{ink}",tms_pose([(0,0,sprite16(vr,pattern),ink)],g.PALETA)
    art = [*classic_frames(range(0x4b,0x4f),1),*classic_frames(range(0x7d,0x81),0),
           msx_sprite(9),msx_sprite(11)]
    for operand in (0x86e3,0x86e8):
        addr = word(operand)
        cells = raw[addr-0x4000:addr-0x4000+16]
        frames = []
        for y in raw[0x4458:0x445c]:
            pic = Image.new("RGB",(32,32))
            for j,cell in enumerate(cells):
                g.dibuja_caracter(pic.load(),vr,cell,(j%4)*8,(j//4)*8,(y//8+j//4)//8)
            frames.append(np.array(pic))
        if any(not np.array_equal(frames[0],f) for f in frames[1:]):
            raise ValueError("Different mobile ship CHR in a height band")
        data = frames[0]
        art.append((f"{row['id']}/p02/{addr:04X}",Image.fromarray(np.dstack((data,255*np.any(data!=0,axis=2).astype(np.uint8))))))
    return art


def script_data(raw):
    def byte(addr):
        return raw[addr-0x4000]
    def word(addr):
        return struct.unpack_from("<H",raw,addr-0x4000)[0]
    def imm(addr, op):
        if byte(addr)!=op:
            raise ValueError(("MSX stage three immediate",hex(addr),hex(op)))
        return byte(addr+1)
    def addr(addr, op):
        imm(addr,op)
        return word(addr+1)
    def section(pc, n):
        return list(raw[pc-0x4000:pc-0x4000+n])
    kinds = byte(addr(0xa531,0x21)+3)
    d = 5   # Same first-campaign difficulty as ordnance and the second field.
    ship_init = section(addr(0x8426,0x11),11)
    heights = section(addr(0x8435,0x21),4)
    end = addr(0x6e04,0x21)
    start = word(0x4499+18+4)
    schedule = {"S3_LIMIT":addr(0xa516,0x11),"S3_GRID_MASK":imm(0xa525,0xe6),
                "S3_MEMBERS":imm(0xa562,0x3e),"S3_SPACE":imm(0xa509,0xfe),
                "S3_MAX_GROUP":imm(0xa351,0x3e),"S3_ENTRY_X":imm(0xa4ee,0x16),
                "S3_MEMBER_GAP":imm(0xa4ca,0x06),"S3_PAIR_GAP":imm(0xa4df,0x06),
                "S3_FLOCK_COUNT":imm(0xa60a,0x36),"S3_FLOCK_GAP":imm(0xa5e2,0x36),
                "S3_FLOCK_REST":imm(0xa5ea,0x36),"S3_FLOCK_HALF":imm(0xa5ee,0xfe),
                "S3_FLOCK_X":imm(0xa5f7,0x16),"S3_TRACK_X":imm(0xad42,0xfe),
                "S3_TRACK_RANGE":imm(0xad4c,0xc6),"S3_TURN_X":imm(0xada4,0xfe),
                "S3_RUSH_START":start,"S3_BOSS_COLUMN":end,
                "S3_RUSH_TIME":(d+imm(0x83dd,0xc6))*imm(0x83e0,0x1e),
                "S3_RUSH_GAP":imm(0x83ec,0xd6)-2*d,"S3_RUSH_SLOTS":imm(0x841a,0x06),
                "S3_RUSH_X":ship_init[4],"S3_RUSH_HP":ship_init[8],"S3_RUSH_ACTIVE":ship_init[9],
                "S3_RUSH_FIRST_SHOT":ship_init[7],"S3_RUSH_APPROACH":imm(0x84eb,0xfe),
                "S3_RUSH_SHOT_GAP":imm(0x8690,0xd6)-2*d,"S3_RUSH_WARN":byte(0x866b),
                "S3_RUSH_RANGE":0x60-4*d,"S3_RUSH_CAP":imm(0x847d,0xfe),
                "S3_BULLETS":imm(0x8698,0x3e),"S3_FLOCK_VX":byte(0xad2f),"S3_ARC_VX":byte(0xad8e),
                "S3_SHOT_VX":byte(0xadbf)}
    # One cycle for each small actor. The eight shapes precede the entry and shot shapes.
    cycles = []
    for pc,first,base in ((0xad36,0xec,0),(0xadaa,0xbc,4)):
        conf = addr(pc,1)
        seq = section(addr(pc+3,0x21),conf&255)
        if conf>>8!=3 or len(seq)!=6:
            raise ValueError("MSX four-tick animation")
        cycles.extend(base+(v-first)//4 for v in seq)
    gun = addr(0xadc0,0x21)
    drift = [word(gun+i*2)>>8 for i in range(1,4)]
    sector = word(addr(0xa390,0x21)+6)
    tables = {"s3_group_types":[kinds>>4,kinds&15],"s3_sector_mask":section(sector,16),
              "s3_basic_y":[imm(0xa598,0x3e)+40,imm(0xa59d,0x3e)+40],
              "s3_arc_y":[imm(0xa5a0,0x3e)+40,imm(0xa5a5,0x3e)+40],
              "s3_flock_y":[imm(0xa5f5,0x1e)+40,imm(0xa5f0,0x1e)+40],
              "s3_cycles":cycles,"s3_volley_vy":drift,"s3_rush_y":[32+y for y in heights],
              "s3_rush_floor":[32+y for y in section(0x857b,4)],
              "s3_rush_ceiling":[32+y for y in section(0x857f,4)]}
    if tables["s3_group_types"]!=[2,10] or tables["s3_sector_mask"]!=[0,16,16,16]+[0]*12:
        raise ValueError("Different MSX stage three producer")
    return schedule,tables


def compile_moai_waves(room,palette,raw,db):
    script,tables = script_data(raw)
    from g2_sprites import restyle_art
    art = restyle_art(source_art(),palette=palette)
    poses = pack_field_sprites(room,palette,[im for _,im in art])
    # The common flight banks hold the pilot, bullets and 44 statue installations.
    # Stage-specific OAM points into the otherwise free portion of the field CHR.
    text = "".join(f"{k} = {n}\n" for k,n in script.items())
    text += "".join(db(k,v) for k,v in tables.items())
    for i,pose in enumerate(poses):
        origin = 16 if i>=10 else 0
        data = [(y+origin,t,a,x+origin) for y,t,a,x in pose]
        text += db(f"s3_shape_{i}",[len(pose),*(v&255 for part in data for v in part)])
    for label,op in (("lo","<"),("hi",">")):
        text += f"s3_shapes_{label}:\n db "+",".join(f"{op}s3_shape_{i}" for i in range(len(poses)))+"\n"
    for i in (10,11):
        pix = opaque(poses[i],room["chr"])
        text += db(f"s3_fleet_mask_{i-10}",[sum(1<<k for k in range(8) if (x+k-16,y-16) in pix)
                                                   for y in range(32) for x in range(0,32,8)])
    meta = {"map_columns":len(room["columns"]),"statues":len(room["moais"]),"sources":[key for key,_ in art],
            "constants":script,"tables":tables}
    return text,poses[:10],meta
