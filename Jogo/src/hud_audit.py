"""Read the opening field, ship and both HUD rows directly from the assembled cartridge."""
import re
import struct
from pathlib import Path

import numpy as np
from PIL import Image
from assets import RGB, cartridge, tiles_nes
from hud import field_hud, g2_panel, score_line, SLOT_TILES, ICON, DIGIT0


def verify_opening(rom, labels, end_bank, out):
    chr_start=16+rom[4]*16384
    def data(bank,address,count):
        offset=16+bank*8192+(address&8191)
        return rom[offset:offset+count]
    def read(bank,name,count):
        return data(bank,labels[name],count)
    def directory(name,count=1):
        return read(3,name,count)
    def patterns(pages):
        return b"".join(rom[chr_start+p*1024:chr_start+(p+1)*1024] for p in pages)
    def jsr(name):
        return b"\x20"+struct.pack("<H",labels[name])

    nmi_vector, _, irq_vector = struct.unpack_from("<3H",rom,chr_start-6)
    for vector, handler in ((nmi_vector,"game_nmi"), (irq_vector,"hud_irq")):
        jump = b"\x4c" + struct.pack("<H",labels[handler])
        if data(4,vector,3) != jump:
            raise ValueError(("Field interrupt vector",handler))
    # The upload must not race a pending IRQ that writes PPUCTRL or an NMI
    # that arms the timer. PLP restores the caller's interrupt mask.
    blank = bytes.fromhex("0878 a900 8d0020 8d0120 8d00f0 8df507 8510 2c0220 2860")
    if read(3,"blank_field",len(blank)) != blank:
        raise ValueError("Field split is not disarmed before loading graphics")
    irq=read(4,"hud_irq",labels["arm_hud"]-labels["hud_irq"])
    # Decode instruction boundaries, so an operand cannot pass a write check.
    # Disallow indirect stores or calls out of the raster handler.
    lengths={0x48:1,0x8a:1,0xba:1,0xbd:3,0x29:2,0xd0:2,0x30:2,0xad:3,
             0xa9:2,0x8d:3,0xf0:2,0x4c:3,0x68:1,0xaa:1,0x40:1}
    lengths.update({0xc9:2,0x18:1,0x69:2})
    writes=[];pc=0
    while pc<len(irq):
        op=irq[pc]
        if op not in lengths:raise ValueError(("Unaccounted flight IRQ instruction",hex(op)))
        if op==0x8d:writes.append(int.from_bytes(irq[pc+1:pc+3],"little"))
        pc+=lengths[op]
    if writes!=[0xf000,0x7f5,0x2000,0x2005,0x2005,0xb010,0x4010] or irq[-1]!=0x40:
        raise ValueError("Flight IRQ can change field graphics, vertical address or sprite visibility")
    split=irq.index(bytes.fromhex("ade907c9"))
    fifth_page=irq[split+4]
    common=read(3,"room_chr",1)[0]+3
    tail=bytes((0xa9,common,0x8d,0x10,0xb0))
    if irq[split+5:split+8]!=bytes((0xf0,4,0xc9)) or irq[split+9]!=0xd0 or irq[split+11:split+11+len(tail)]!=tail or irq[split+11+irq[split+10]:][:4]!=bytes.fromhex("68aa6840"):
        raise ValueError("A field CHR restore may run only at the planet-five HUD split")
    if bytes.fromhex("a9a08d0020a9008d05208d0520") not in irq:
        raise ValueError("The HUD split must only reset horizontal scroll on the current raster line")
    arm=read(4,"arm_hud",labels["prepare_meter"]-labels["arm_hud"])
    if bytes.fromhex("ade3070de507d0") not in arm or not arm.endswith(bytes.fromhex("a9008d00f08df50760")):
        raise ValueError("The origin of a stationary field must not arm the raster IRQ")
    if bytes.fromhex("aee907e0")+bytes([fifth_page,0xf0]) not in arm:
        raise ValueError("The fifth planet needs its graphics split even with a stationary camera")
    enter=read(4,"enter_room",labels["read_column"]-labels["enter_room"])
    preload=read(4,"preload_meter",labels["paint_meter"]-labels["preload_meter"])
    enable = bytes.fromhex("a52909a08d00205860")
    capture = jsr("draw_all") + jsr("preload_meter")
    guard=read(3,"campaign_blank",labels["latis_switch"]-labels["campaign_blank"])
    blank=jsr("blank_field")
    if guard!=bytes.fromhex("a511c91cb0034c")+blank[1:]+blank+bytes.fromhex("a9248d10804c00a0"):
        raise ValueError("Ordinary and RC-758 entries must both force blank before changing kernels")
    if not enter.startswith(jsr("campaign_blank")) or not enter.endswith(enable) or capture not in enter:
        raise ValueError("Room must upload both rows under forced blank before enabling NMI")
    nmi=read(4,"game_nmi",labels["game_rti"]-labels["game_nmi"])
    if jsr("arm_hud") not in nmi or bytes.fromhex("8d0320a5e58d1440") not in nmi or bytes.fromhex("a91e8d0120") not in nmi:
        raise ValueError("The first field must publish OAM with background and sprites enabled")
    if not preload.startswith(bytes.fromhex("2c0220a9208d0020")+jsr("meter_strip")+jsr("meter_digits")):
        raise ValueError("Both HUD rows must be ready before rendering starts")
    fixed_bank=rom[4]*2-1
    entry=read(fixed_bank,'live_enter',labels['live_music']-labels['live_enter'])
    if jsr('draw_all') not in entry or jsr('blank_field') in entry:
        raise ValueError('The arena must preserve the live HUD and prepare the pilot OAM')

    # The fourth background page of every gameplay CHR set is the Gradius II
    # panel bank itself, so the panel tiles are those of the original game.
    reference=g2_panel()
    live=sorted((set(field_hud()[1][1:])|set(score_line(1))|set(score_line(2)))-{0})
    room_pages=directory("room_chr",labels["room_sequence_lo"]-labels["room_sequence_bank"])
    big_pages=read(end_bank+1,"big_pages",4)
    core_pages=directory("core_chr_pages",40)
    tails=directory("room_tail",len(room_pages))
    maps=[[p,tails[i]+1,tails[i]+2,common] for i,p in enumerate(room_pages)]+[[p,big_pages[0]+1,big_pages[0]+2,common] for p in big_pages]
    maps.extend([p,p+1,p+2,directory("dissolve_hud",1)[0]] for p in directory("dissolve_chr",16))
    maps.extend(core_pages[i:i+4] for i in range(0,len(core_pages),4))
    for pages in maps:
        table=patterns(pages)
        for physical in live:
            if table[physical*16:physical*16+16]!=reference[(physical-192)*16:(physical-191)*16]:
                raise ValueError(("Changed panel glyph in a gameplay CHR set",hex(physical),pages))
    if min(live)<192:
        raise ValueError("Panel tile IDs overlap the field")
    if read(end_bank+1,"hud_slot_tiles",32)!=bytes(t for cell in SLOT_TILES for t in cell) or read(end_bank+1,"hud_line",28)!=score_line(1):
        raise ValueError("Gradius II meter cells or score line in PRG")
    if read(end_bank+3,"lat_panel_line",28)!=score_line(1) or read(36,"lat_meter_row",24)!=bytes(t for cell in SLOT_TILES[:6] for t in cell):
        raise ValueError("Salamander panel rows differ from the Gradius II panel")
    # The late panel split writes the address high byte as 0: with $20,
    # address bit 13 is fine Y bit 1 and the panel came out 2 lines high.
    late=rom[16+36*8192:16+37*8192]
    equate=re.search(r"^lat_panel_lo=\$([0-9a-fA-F]{4})",(Path(__file__).parent/"latis.asm").read_text(),re.M)
    lo=struct.pack("<H",int(equate.group(1),16))
    if late.count(bytes.fromhex("a9002c02208d0620ad")+lo)!=1 or bytes.fromhex("a9202c02208d0620ad")+lo in late:
        raise ValueError("The late panel split must start the panel at fine Y 0")
    # Salamander points, units of 100 points (the MSX shows two more zeros),
    # read back from bank 36 against the MSX cartridge: the ld de,nnnn
    # (BCD) of each scoring site of the disassembly. Enemy shot down
    # p02:8C8D, capsule p02:97F8, boss p02:9C22, stage 7 core p12:A065.
    _,msx=cartridge("MSX","salamander")
    def msx_points(page,address):
        at=page*8192+(address&8191)
        if msx[at]!=0x11:raise ValueError(("Not ld de,nnnn in the MSX",page,hex(address)))
        return int(f"{msx[at+1]|msx[at+2]<<8:x}")
    expected=[msx_points(2,0x8c8d),msx_points(2,0x97f8),msx_points(2,0x9c22),msx_points(12,0xa065)]
    points=list(struct.unpack("<4H",read(36,"lat_points",8)))
    if points!=expected or expected!=[1,5,100,500]:
        raise ValueError(("Salamander points differ from the MSX",points,expected))
    # Nemesis 3 points, same units and table, against its disassembly (one
    # pilot, late_score.asm): enemy p01:6533, red capsule p01:6A0D, blue
    # capsule p01:6A22, boss p01:6BCD, each part of boss 0x0E p05:BC40; boss
    # 0x0E itself none (p01:6BC5 sub 0Eh). Extra life every 100 000 points,
    # as lat_extend_check: the first at $10 in the 10 000 byte (p00:48B1 ld
    # hl,0010h), $10 more each time (p00:4944 add a,10h).
    _,n3=cartridge("MSX","nemesis3")
    def n3_bytes(page,address,size):
        at=page*8192+(address&8191)
        return n3[at:at+size]
    def n3_points(page,address):
        b=n3_bytes(page,address,3)
        if b[0]!=0x11:raise ValueError(("Not ld de,nnnn in the Nemesis 3",page,hex(address)))
        return int(f"{b[1]|b[2]<<8:x}")
    n3_points_msx=[n3_points(1,0x6533),n3_points(1,0x6a0d),n3_points(1,0x6a22),n3_points(1,0x6bcd),n3_points(5,0xbc40)]
    if n3_points_msx!=[points[0],points[1],points[1],points[2],points[2]]:
        raise ValueError(("Nemesis 3 points differ from the MSX",n3_points_msx,points))
    if n3_bytes(1,0x6bc5,2)!=bytes([0xd6,0x0e]) or n3_bytes(0,0x48b1,3)!=bytes([0x21,0x10,0]) or n3_bytes(0,0x4944,2)!=bytes([0xc6,0x10]):
        raise ValueError("Nemesis 3 boss or extra life bytes moved")
    capsule=read(35,"gofer_capsule_tick",labels["gofer_capsule_draw"]-labels["gofer_capsule_tick"])
    if read(3,"lat_part_score",5)[3:]!=bytes([0xc9,0x0e]) or read(35,"gofer_defeat",3)!=jsr("gofer_kill_score") or capsule.count(jsr("gofer_capsule_score"))!=2:
        raise ValueError("Nemesis 3 scoring calls")
    # Salamander gauge rules (LATIS_ARMS_BANK), read back against the MSX: the
    # speed box full at 7 (p02:897D cp 7), F.FIELD 10 hits (p02:8A9B ld
    # (iy+22h),10), options 4 with one pilot and 3 with two (p02:8A57 ld c,3;
    # 8A60 inc c), NORMAL 1, RIPPLE 2 (p02:89B3, 8A06 ld (iy+40h),n), LASER 3
    # (table p02:8A4A + level 1), and one level for boxes 2-5 with IY+10 at 0
    # (table p02:8AF6 + box).
    def msx2(address,size=1):
        return msx[2*8192+(address&8191):2*8192+(address&8191)+size]
    if msx2(0x897d,2)!=bytes([0xfe,7]) or msx2(0x8a9b,4)!=bytes([0xfd,0x36,0x22,10]) or msx2(0x8a57,2)!=bytes([0x0e,3]) or msx2(0x8a60)!=bytes([0x0c]):
        raise ValueError("MSX gauge rule bytes moved")
    if msx2(0x89b3,4)!=bytes([0xfd,0x36,0x40,1]) or msx2(0x8a06,4)!=bytes([0xfd,0x36,0x40,2]) or msx2(0x8af8,4)!=bytes([1,1,1,1]):
        raise ValueError("MSX main weapon or level table bytes moved")
    rules=list(read(33,"lat_arms_rules",7))
    if rules!=[7,10,3+1,3,1,2,msx2(0x8a4b)[0]]:
        raise ValueError(("Salamander gauge rules differ from the MSX",rules))
    builder=read(end_bank+1,"build_meter",labels["hud_bcd"]-labels["build_meter"])
    blink=bytes.fromhex("a555f005ad84072908")
    if not builder.startswith(blink) or bytes.fromhex("bd")+struct.pack("<H",labels["hud_slot_tiles"]) not in builder:
        raise ValueError("The selected slot must blink with the video frame, as in Gradius II")

    # Decode the first 32 columns by the two banked lookups used at live entry.
    nt=np.zeros((30,32),np.uint8)
    attr=np.zeros(64,np.uint8)
    seq=directory("room_sequence_lo")[0]+256*directory("room_sequence_hi")[0]
    seqbank=directory("room_sequence_bank")[0]
    for x in range(32):
        record,bank=data(seqbank,seq+2*x,2)
        column=data(bank,0xc000+record*32,32)
        nt[4:26,x]=np.frombuffer(column[:22],np.uint8)
        if x%4==0:attr[8+x//4:56:8]=np.frombuffer(column[25:31],np.uint8)
    attr[56:]=255
    colors=np.frombuffer(read(end_bank+6,"room_palettes",16),np.uint8)
    tiles=tiles_nes(patterns(maps[0]))
    stars={}
    for y,x in zip(*np.nonzero(nt)):
        mask=colors[4*((int(attr[(y//4)*8+x//4])>>((y&2)*2+(x&2)))&3)+tiles[nt[y,x]]]!=15
        if int(mask.sum())!=1 or int(x) in stars:raise ValueError(("Opening star became a HUD tile",x,y))
        sy,sx=map(int,np.argwhere(mask)[0])
        stars[int(x)]=(8*int(x)+sx,8*int(y)+sy)
    if len(stars)!=32:raise ValueError("Opening star field")

    # Read the actual upload addresses and lengths from the two NES routines.
    # Row 28: lives icon, two digits (three ships at the start) and the meter.
    meter=bytes([ICON,DIGIT0,DIGIT0+3,0])+bytes(t for cell in SLOT_TILES[:6] for t in cell)
    for name,logical,expected in (("meter_strip",meter,0x2382),("meter_digits",score_line(1),0x23a2)):
        fn=read(4,name,25)
        if fn[0]!=0xa9 or fn[2:6]!=bytes.fromhex("8d0620a9") or fn[7:12]!=bytes.fromhex("8d0620a200") or fn[19:21]!=bytes([0xe0,len(logical)]):
            raise ValueError(("Native PPU packet shape",name,fn.hex()))
        addr=fn[1]*256+fn[6]
        if addr!=expected:raise ValueError(("HUD row",name,hex(addr)))
        nt.ravel()[addr-0x2000:addr-0x2000+len(logical)]=list(logical)
    frame=np.empty((240,256,3),np.uint8)
    for y,x in np.ndindex(nt.shape):
        group=int(attr[(y//4)*8+x//4])>>((y&2)*2+(x&2))&3
        frame[8*y:8*y+8,8*x:8*x+8]=RGB[colors[group*4+tiles[nt[y,x]]]]
    if np.any(frame[:32]!=RGB[15]):raise ValueError("Status text leaked to the top of the field")

    # First neutral P1 pose, with the hardware's 8x16 table bit and flip flags.
    pos=(directory("entry_x")[0],directory("entry_y")[0])
    ptr=directory("shape_lo")[0]+256*directory("shape_hi")[0]
    count=data(3,ptr,1)[0]
    parts=np.frombuffer(data(3,ptr+1,4*count),np.uint8).reshape(-1,4)
    ship_page=directory("ship_axis_page")[0]
    art=tiles_nes(patterns(maps[0])+patterns(range(ship_page,ship_page+4)))
    sp=np.frombuffer(directory("sprite_palettes",16),np.uint8)
    visible=np.zeros(frame.shape[:2],dtype=bool)
    for dy,t,flags,dx in reversed(parts.tolist()):
        y=pos[1]+((dy+128)%256-128)
        x=pos[0]+((dx+128)%256-128)
        tile=(t&254)+256*(t&1)
        image=art[tile:tile+2].reshape(16,8)
        if flags&64:image=image[:,::-1]
        if flags&128:image=image[::-1]
        mask=image!=0
        frame[y:y+16,x:x+8][mask]=RGB[sp[(flags&3)*4+image[mask]]]
        visible[y:y+16,x:x+8]|=mask
    if not visible.any() or np.any(visible[224:]):raise ValueError("Opening pilot")
    visible_stars=sum(not visible[y,x] for x,y in stars.values())
    Image.fromarray(frame).resize((512,480),Image.Resampling.NEAREST).save(out/"inicio-nemesis.png")
    return {"level":"Nemesis 1","stars":len(stars),"visible_stars":int(visible_stars),"ship_anchor":list(pos),"ship_pixels":int(visible.sum()),
            "meter_rows":[28,29],"resident_hud_glyphs":64,"checked_chr_configurations":len(maps),
            "horizontal_irq_only":True,"validation":"compiled PRG/CHR readback",
            "salamander_points_units_of_100":dict(kill=points[0],capsule=points[1],boss=points[2],core=points[3]),
            "nemesis3_points_units_of_100":dict(kill=n3_points_msx[0],red_capsule=n3_points_msx[1],blue_capsule=n3_points_msx[2],boss=n3_points_msx[3],boss_0e_part=n3_points_msx[4])}
