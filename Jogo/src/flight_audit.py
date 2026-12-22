"""Read back cartridge data just as the PPU and mapper will address it."""
from hashlib import sha256
import re
import struct

import numpy as np
from PIL import Image, ImageDraw
from assets import BASE, GAME, RGB, SHIP_STATES
from graphics import tiles_nes
from asset_nes_classic import compose


def labels_from_listing(path):
    return {name:int(address,16) for address,name in
            re.findall(r"^([0-9A-Fa-f]{5})\s+([a-zA-Z_][a-zA-Z_0-9]*):\s*$",path.read_text(),re.M)}


def audit_briefing(rom, labels, table, prg, chr_start, palette, evidence, temp, end_bank, pose_count):
    def story(name,n):
        return prg(end_bank,labels[name],n)
    def shapes(index):
        loc=table("shape_lo",pose_count)[index]+256*table("shape_hi",pose_count)[index]
        size=prg(3,loc,1)[0]
        values=np.frombuffer(prg(3,loc+1,size*4),np.uint8).astype(int).reshape(-1,4)
        values[:,[0,3]]=(values[:,[0,3]]+128)%256-128
        return values.tolist()
    # The 6502 sets these four consecutive sprite pages in the resident loader.
    loader=prg(3,labels["brief_load"],180)
    match=re.search(rb"\xa9(.)\x8d\x00\xc0\xa9(.)\x8d\x10\xc0\xa9(.)\x8d\x00\xd0\xa9(.)\x8d\x10\xd0",loader,re.S)
    if not match:raise ValueError("Briefing sprite banks")
    pages=[v[0] for v in match.groups()]
    if pages!=list(range(pages[0],pages[0]+4)):raise ValueError(pages)
    pc=chr_start+1024*pages[0]
    tiles=tiles_nes(bytes(4096)+rom[pc:pc+4096])
    ships=[]
    for i in range(2):
        parts=shapes(pose_count-2+i)
        imprint=compose(parts,tiles,np.frombuffer(palette[:16],np.uint8),RGB)
        source=Image.open(BASE/evidence[i*len(SHIP_STATES)][3]).convert("RGBA")
        want=source.resize((2*source.width,2*source.height),Image.Resampling.NEAREST)
        actual=Image.new("RGBA",want.size)
        actual.paste(imprint,(want.width//2+min(v[3] for v in parts),want.height//2+min(v[0] for v in parts)))
        if actual.tobytes()!=want.tobytes():raise ValueError(("Story pilot pixel comparison",i))
        ships.append(actual)
    size=story("brief_first",12)[11]+1
    def records(prefix):
        banks=story(prefix+"bank",size);lo=story(prefix+"lo",size);hi=story(prefix+"hi",size)
        return [(b,l+h*256) for b,l,h in zip(banks,lo,hi)]
    from flight_briefing import read_pose
    states=[read_pose(prg,base,patch) for base,patch in zip(records('brief_'),records('brief_patch_'))]
    patches=records("brief_patch_")
    starts=list(story("brief_first",11))+[size]
    for a,b in zip(starts,starts[1:]):
        if b-a<2:continue
        for i in range(a,b):
            page,addr=patches[i]
            n=prg(page,addr,1)[0]
            entries=prg(page,addr+17,3*n)
            if n>224 or prg(page,addr+1,16)!=states[i][1024:]:raise ValueError(("Story palette",i))
            for j in range(a,b):
                nt=bytearray(states[j][:1024])
                for k in range(0,len(entries),3):
                    h,l,v=entries[k:k+3];nt[(h-32)*256+l]=v
                if nt!=states[i][:1024]:raise ValueError(("Story nametable",j,i))
    # Recreate the two shots with the player ship from their final nametables,
    # palette, background patterns and the OAM pattern window used in the ROM.
    sheet=Image.new("RGB",(512,480))
    for row,logical in enumerate((3,8)):
        i=starts[logical];nt=states[i];base=chr_start+1024*story("brief_chr",size)[i]
        bg=tiles_nes(rom[base:base+4096]);pal=np.frombuffer(nt[1024:],np.uint8)
        image=np.zeros((240,256,3),np.uint8)
        for y in range(30):
            for x in range(32):
                quadrant=nt[960+(y//4)*8+x//4]>>(2*((x//2)%2)+4*((y//2)%2))&3
                cells=bg[nt[y*32+x]]
                image[8*y:8*y+8,8*x:8*x+8]=RGB[pal[4*quadrant+cells]&63]
        for player,ship in enumerate(ships):
            picture=Image.fromarray(image)
            x=132 if logical==3 else 128
            y=story("brief_ship_y",10)[logical]
            picture.paste(ship,(x-ship.width//2,y-ship.height//2),ship)
            sheet.paste(picture,(256*player,240*row))
    sheet.resize((1024,960),Image.Resampling.NEAREST).save(temp/"nemesis2-naves.png")
    return {"pose_sha256":[sha256(frame).hexdigest() for frame in states],"international_panels":10,"ppu_states":size,"player_closeup_pixel_matches":2,
            "source_pose":"horizontal/reto-a","sprite_chr_pages":pages,
            "max_animation_cells_per_vblank":32}


def audit_cart(rom, ref, labels, rooms, poses, evidence, temp, end_bank, sequel_report):
    prg_size=rom[4]*16384
    chr_start=16+prg_size
    def prg(bank,cpu,n):
        off=16+8192*bank+(cpu&8191)
        return rom[off:off+n]
    def table(name,n):
        return prg(end_bank+6 if name=='room_palettes' else 3,labels[name],n)
    fixed=prg(prg_size//8192-1,0xe000,8192)
    want=ref[16+8192*3:16+8192*4]
    allowed=set(range(0x104,0x107))|set(range(0x16a,0x170))|set(range(0x196,0x199))|set(range(0x1b00,0x1b00+len((temp/"start.bin").read_bytes())))|{0x1ffa,0x1ffb,0x1ffe,0x1fff}
    modules=(temp/"flight.bin").read_bytes()
    # LATIS_ARMS_BANK is assembled last and build.py moves it to bank 33.
    arms=labels["latis_arms_end"]-labels["latis_arms"]
    modules=modules[:len(modules)-arms]
    fixed_module=25*8192
    factory_end=fixed_module+1000+0x3500+92+28
    extensions=modules[fixed_module+1000:factory_end]
    a,z=labels['gofer_aux_dispatch'],labels['gofer_aux_end']
    ext_start=factory_end+5*8192
    auxiliary=modules[ext_start:ext_start+z-a]
    movie=modules[ext_start+z-a:]
    if not movie or len(movie)!=labels['late_movie_end']-0x8000 or prg(2,0x8000,len(movie))!=movie:
        raise ValueError('Epilogue decoder differs from linked PRG')
    if len(movie)>0x340 or any(b!=255 for b in ref[16+2*8192:16+2*8192+len(movie)]):
        raise ValueError('Epilogue overlaps the original DPCM range')
    if not auxiliary or len(auxiliary)!=z-a or prg(34,a,len(auxiliary))!=auxiliary:
        raise ValueError('Fourth chapter auxiliary code differs from linked PRG')
    gate=bytes.fromhex('a2228e009020')+struct.pack('<H',a)+bytes.fromhex('0848a9238d0090682860')
    if prg(36,labels['gofer_auxiliary'],len(gate))!=gate:
        raise ValueError('Fourth chapter return bank')
    for bank,address,part in [(1,0xc100,extensions[:0x1d00]),(2,0xc800,extensions[0x1d00:0x3500])]:
        original=ref[16+8192*bank+(address&8191):16+8192*bank+(address&8191)+len(part)]
        used=labels['story_free_'+str(bank)]-address
        if (any(b!=255 for b in original) or not 0<used<=len(part) or any(b!=255 for b in part[used:])
                or prg(bank,address,used)!=part[:used]):raise ValueError('Banked factory code differs from assembly')
    for start,chunk in ((0x1b82,modules[fixed_module:fixed_module+332]),(0x1d46,modules[fixed_module+332:fixed_module+685]),(0x1ebf,modules[fixed_module+685:fixed_module+1000]),(0x428,extensions[0x3500:0x355c]),(0x4a4,extensions[0x355c:])):
        if want[start:start+len(chunk)]!=b"\xff"*len(chunk) or fixed[start:start+len(chunk)]!=chunk:
            raise ValueError("Field effects must occupy unused V5 fixed PRG")
        allowed.update(range(start,start+len(chunk)))
    selector=(temp/"obj_registers.bin").read_bytes()
    if len(selector)>0x2a9-0x247 or fixed[0x247:0x247+len(selector)]!=selector:
        raise ValueError("Fixed OBJ bank selection")
    for register in (0xc000,0xc010,0xd000,0xd010):
        if selector.count(bytes((0x8d,register&255,register>>8)))!=1:raise ValueError("OBJ mapper register")
    allowed.update(range(0x247,0x247+len(selector)))
    if any(fixed[i]!=want[i] for i in range(8192) if i not in allowed):
        raise ValueError("V5 fixed code changed outside the entry and NMI vector")
    if fixed[0x104:0x107]!=bytes.fromhex('2070fb') or fixed[0x16a:0x170]!=bytes.fromhex('2040fb4c90e1'):
        raise ValueError('Title cursor dispatch')
    if fixed[0x1b70:0x1b82]!=bytes.fromhex('adfd02c901d008a2008efd02203d804cf881'):
        raise ValueError('V5 title click, SFX 01 and resident music update')
    nmi,reset,irq=struct.unpack_from("<3H",fixed,8192-6)
    if (nmi,reset,irq)!=(0xa047,0xe000,0xa0ca) or prg(1,nmi,131)!=want[0x247:0x2ca]:
        raise ValueError("V5 entry vectors")
    if prg(1,irq,46)!=want[0x2ca:0x2f8] or prg(4,irq,3)!=b"\x4c"+struct.pack("<H",labels["hud_irq"]):raise ValueError("Raster IRQ vectors")
    if prg(4,nmi,3)!=b"\x4c"+struct.pack("<H",labels["game_nmi"]):
        raise ValueError("Game NMI vector")
    if fixed[0x196:0x199]!=bytes.fromhex("4c00fb") or prg(4,0xa000,3)!=b"\x4c"+struct.pack("<H",labels["game_boot"]):
        raise ValueError("V5 menu / gameplay handoff")
    used_v5_chr=24576
    import json
    meta=json.loads((GAME/'referencia/V5/source/assets/metadata.json').read_bytes())
    original=ref[16+32768:16+32768+used_v5_chr]
    final=rom[chr_start:chr_start+used_v5_chr]
    # Compare every displayed cell at every split, including both neighbors
    # during an IRQ transition, and the complete dedicated sprite window.
    for band in meta['bands']:
        for state in meta['states']:
            lo=32*max(0,band['start']//8-1)
            hi=32*min(30,band['end']//8+1)
            for v in set(state['nt'][lo:hi]):
                pos=1024*band['banks'][v//64]+16*(v%64)
                if original[pos:pos+16]!=final[pos:pos+16]:
                    raise ValueError(('V5 title pattern',state['label'],band['start'],v))
    sprites=meta['sprite_page']*1024
    if final[sprites:]!=original[sprites:] or any(ref[16+32768+used_v5_chr:]):
        raise ValueError("V5 title sprites")
    if prg(0,0x8000,8192)!=ref[16:16+8192] or prg(2,0xc000+len(movie),0x800-len(movie))!=ref[16+2*8192+len(movie):16+2*8192+0x800]:
        raise ValueError("V5 audio / DPCM bank changed")
    second=bytearray(prg(1,0xa000,8192));second[0x47:0xf8]=b"\xff"*177
    second[0x100:0x1e00]=bytes([255])*0x1d00
    if second!=ref[16+8192:16+2*8192]:raise ValueError("V5 audio at $A000")
    palette=table("sprite_palettes",32)
    sprites=[]
    los=table("shape_lo",len(poses));his=table("shape_hi",len(poses))
    for i,want_parts in enumerate(poses):
        pointer=los[i]+256*his[i]
        count=prg(3,pointer,1)[0]
        parts=np.frombuffer(prg(3,pointer+1,4*count),dtype=np.uint8).reshape(count,4).astype(int)
        parts[:,[0,3]]=(parts[:,[0,3]]+128)%256-128
        if parts.tolist()!=[list(v) for v in want_parts]: raise ValueError(("OAM",i))
        if i<len(evidence):
            axis,player,state,file,digest,_=evidence[i]
            offset=int(axis=="vertical")
            page=32+4*offset
            start=chr_start+1024*page
            patterns=tiles_nes(bytes(4096)+rom[start:start+4096])
            im=compose(parts.tolist(),patterns,np.frombuffer(palette[16*offset:16*offset+16],np.uint8),RGB)
            original=Image.open(BASE/file).convert("RGBA")
            if im.size!=original.size or im.tobytes()!=original.tobytes():raise ValueError(("ROM pixel",file))
            sprites.append(im)
    # Check both alternatives in every fork and all four explicit MSX interlude returns.
    from flight_routes import route_tables
    from assets import cartridge
    routes=route_tables(cartridge('MSX','gradius')[1])
    for field,data in routes.items():
        if table(field,len(data))!=bytes(data):raise ValueError(field)
    choices=[(i+1,x+1,routes['exit_normal'][x]+1) for i,x in enumerate(routes['exit_bonus']) if x!=255]
    if choices!=[(2,9,3),(3,10,4),(4,11,5),(7,12,8)]:raise ValueError(choices)
    if list(table('ship_axis_page',2))!=[32,36]:raise ValueError('Common pilot graphics bank')
    room=rooms[0]
    # One moment of terrain, read independently from PRG sequences and CHR. This
    # is a static illustration of the new cartridge's pixels, not a game capture.
    idx=0
    seq_bank=table("room_sequence_bank",len(rooms))[idx]
    seq=table("room_sequence_lo",len(rooms))[idx]+256*table("room_sequence_hi",len(rooms))[idx]
    page=table("room_chr",len(rooms))[idx]
    pal=np.frombuffer(table("room_palettes",16),np.uint8)
    tiles=tiles_nes(rom[chr_start+page*1024:chr_start+page*1024+4096])
    left=210
    field=np.zeros((176,256,3),dtype=np.uint8)
    for x in range(32):
        col,bank=prg(seq_bank,seq+2*(left+x),2)
        c=prg(bank,0xc000+32*col,32)
        for y in range(22):
            attr=c[25+y//4]
            group=(attr >> (2*(((left+x)//2)%2)+4*((y//2)%2)))&3
            field[8*y:8*y+8,8*x:8*x+8]=RGB[pal[4*group+tiles[c[y]]]&63]
    frame=Image.new("RGB",(256,240))
    frame.paste(Image.fromarray(field),(0,32))
    # Preserve each player's native palette and the normal animation's anchor.
    strip=Image.new("RGB",(512,240))
    for player in (0,1):
        screen=frame.copy()
        im=sprites[player*len(SHIP_STATES)]
        parts=poses[player*len(SHIP_STATES)]
        screen.paste(im,(72+min(p[3] for p in parts),120+min(p[0] for p in parts)),im)
        strip.paste(screen,(256*player,0))
    strip.resize((1024,480), Image.Resampling.NEAREST).save(temp/"nemesis-voo.png")
    # Separate close-ups make the P1/P2 palette distinction visible at a glance.
    sheet=Image.new("RGB",(640,224),(12,17,27))
    draw=ImageDraw.Draw(sheet)
    for axis_id,axis in enumerate(("HORIZONTAL","VERTICAL")):
        for pl in range(2):
            x0=pl*320;y0=axis_id*112
            draw.text((x0+12,y0+7),f"J{pl+1}  {axis}",fill=(218,228,244))
            for f in range(4):
                im=sprites[(axis_id*2+pl)*len(SHIP_STATES)+f]
                scale=2; enlarged=im.resize((im.width*scale,im.height*scale),Image.Resampling.NEAREST)
                x=x0+8+f*77+(70-enlarged.width)//2;y=y0+29+(74-enlarged.height)//2
                sheet.paste(enlarged,(x,y),enlarged)
    sheet.save(temp/"naves-life-force.png")
    cinema=audit_briefing(rom,labels,table,prg,chr_start,palette,evidence,temp,end_bank,len(poses))
    from sequel_audit import verify
    sequel=verify(rom,prg,table,labels,chr_start,rooms,poses,evidence,sequel_report,end_bank,temp)
    return {"nemesis2_flight":sequel,"nemesis2_panels":cinema,"menu_new_game_cpu":"$E196 → $FB00 → $A000","v5_nmi_same_bytes":131,
            "final_rom_pixel_matches":len(evidence),"final_rom_oam_shapes":len(poses),
            "bonus_routes_from_cartridge":choices,"common_sprite_banks_1k":[32,36],
            "reference_chr_bytes_checked":used_v5_chr,"horizontal_preview_left_column":left}
