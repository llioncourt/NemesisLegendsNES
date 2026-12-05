"""Independent cartridge readback of the second chapter's flight and OPLL score."""
import json
import numpy as np
from PIL import Image
from assets import BASE, RGB, SHIP_STATES
from asset_nes_classic import compose
from graphics import tiles_nes


def verify(rom,prg,table,labels,chr_start,rooms,poses,evidence,report,end_bank,temp):
    def data(name,n):return prg(end_bank+(21 if name.startswith("mount_") else 0),labels[name],n)
    page=table("sequel_sprite_page",1)[0]
    start=chr_start+1024*page
    sprites=tiles_nes(bytes(4096)+rom[start:start+4096])
    palms=np.frombuffer(table("sequel_palette",16),np.uint8)
    def restore(i):
        pointer=table("shape_lo",len(poses))[i]+256*table("shape_hi",len(poses))[i]
        count=prg(3,pointer,1)[0]
        parts=np.frombuffer(prg(3,pointer+1,4*count),np.uint8).astype(int).reshape(-1,4)
        parts[:,[0,3]]=(parts[:,[0,3]]+128)%256-128
        return compose(parts.tolist(),sprites,palms,RGB)
    ships=[]
    for i,item in enumerate(evidence[:2*len(SHIP_STATES)]):
        im=restore(i)
        ref=Image.open(BASE/item[3]).convert("RGBA")
        if ref.size!=im.size or ref.tobytes()!=im.tobytes():raise ValueError(("Sequel player OAM",item[3]))
        if i%len(SHIP_STATES)==0:ships.append(im)
    start_pose=len(poses)-2-len(report["turret_ids"])
    for j,name in enumerate(report["turret_ids"]):
        im=restore(start_pose+j)
        src=Image.open(BASE/"BaseNES/AssetsROM"/(name+".png")).convert("RGBA")
        # Original Famicom projectile records may use an 8x8 visible footprint
        # inside an 8x16 hardware sprite record. Compare the visible envelope.
        im=im.crop(im.getbbox());src=src.crop(src.getbbox())
        if src.size!=im.size or src.tobytes()!=im.tobytes():raise ValueError(("Sequel enemy OAM",name))
    # Decode every voice stream and independent loop directly from the final PRG.
    from chapter_music import score_directory
    refs=[entry for song in range(len(report["tracks"])) for entry in score_directory(prg,labels,end_bank,song)]
    banks=[b for b,a in refs];los=[a&255 for b,a in refs];his=[a>>8 for b,a in refs]
    verified=[]
    for song,reference in enumerate(report["tracks"]):
        original=json.loads((BASE/"BaseMSX/AssetsROM"/(reference["msx_score"]+".json")).read_bytes())
        for voice in original["channels"]:
            i=song*8+voice["channel"];addr=los[i]+256*his[i];origin=addr
            values=[];offsets={};ticks=0
            limit=voice["ticks"]
            while ticks<=limit:
                event=prg(banks[i],addr,3)
                if len(event)!=3:raise ValueError("Truncated sequence")
                if event[0]==0:
                    loop_ptr=event[1]+256*event[2];break
                offsets[addr]=ticks
                values.extend([event[1]]*event[0]);ticks+=event[0];addr+=2
            else:raise ValueError(("Runaway music",reference["request"]))
            expected=bytearray([255])*limit
            for at,end,pitch in voice["notes"]:expected[at:end]=bytes([pitch])*(end-at)
            if bytes(values)!=expected:raise ValueError(("Note or rest",song,voice["channel"]))
            loop=voice.get("loop_ticks")
            if (offsets.get(loop_ptr) if loop_ptr else None)!=(loop[0] if loop and loop[0]<loop[1] else None):
                raise ValueError(("Loop",song,voice["channel"],origin))
            verified.append({"request":reference["request"],"lane":voice["channel"],"ticks":ticks})
    from forge_audit import verify_screens
    menu = verify_screens(rom, prg, labels, chr_start, end_bank+2, temp)
    # Extract one screen of the actual opening planet from the two-level column
    # directory and its hardware attributes. Reconstruct the mothership from the
    # independent 1 KiB CHR selectors at the intact seventeen-hit state.
    index=12;room=rooms[index];left=180
    bank=table("room_sequence_bank",len(rooms))[index]
    addr=table("room_sequence_lo",len(rooms))[index]+256*table("room_sequence_hi",len(rooms))[index]
    p=table("room_chr",len(rooms))[index];bg=tiles_nes(b''.join(rom[chr_start+1024*q:chr_start+1024*(q+1)] for q in (p,room['chr_tail'],room['chr_tail']+1,room['hud_page'])))
    pal=np.frombuffer(table("room_palettes",16*len(rooms))[16*index:16*(index+1)],np.uint8)
    field=np.zeros((240,256,3),np.uint8)
    for x in range(32):
        from packed_fields import cartridge_column
        col=cartridge_column(prg,bank,addr,x+left)
        for y in range(22):
            group=col[25+y//4]>>(2*(((left+x)//2)%2)+4*((y//2)%2))&3
            field[32+8*y:40+8*y,8*x:8*x+8]=RGB[pal[4*group+bg[col[y]]]]
    selectors=table("core_chr_pages",40);nm=data("core_nametable",120)
    attr=data("core_attributes",64);pal=np.frombuffer(data("core_colors",16),np.uint8)
    boss_images=[]
    for state in range(10):
        selector=selectors[state*4:state*4+4]
        patterns=tiles_nes(b"".join(rom[chr_start+p*1024:chr_start+(p+1)*1024] for p in selector))
        scene=np.zeros((240,256,3),np.uint8)
        for y,x in np.ndindex(10,12):
            ny,nx=y+12,x+18
            group=attr[(ny//4)*8+nx//4]>>(2*((nx//2)%2)+4*((ny//2)%2))&3
            scene[ny*8:ny*8+8,nx*8:nx*8+8]=RGB[pal[4*group+patterns[nm[y*12+x]]]]
        boss_images.append(Image.fromarray(scene))
    if len({im.tobytes() for im in boss_images})!=10:raise ValueError("Boss damage drawings collapsed")
    pair=Image.new("RGB",(512,480))
    for pilot,ship in enumerate(ships):
        for row,background in enumerate((Image.fromarray(field),boss_images[8])):
            frame=background.copy();frame.paste(ship,(65,108),ship)
            if row==0:
                count=data("mount_end",1)[0]
                los=data("mount_col_lo",count);his=data("mount_col_hi",count)
                ys=data("mount_y",count);sides=data("mount_side",count)
                for n in range(count):
                    x=248-8*(left+31-(los[n]+256*his[n]))
                    if not 0<=x<=248:continue
                    dx,dy=77-x,124-ys[n]
                    if (abs(dy)//2)>=abs(dx):heading=2
                    else:
                        heading=0 if abs(dx)//2>=abs(dy) else 1
                        if dx<0:heading=4-heading
                    gun=restore(start_pose+sides[n]+heading)
                    frame.paste(gun,(x-8,ys[n]-8),gun)
            pair.paste(frame,(pilot*256,240*row))
    pair.resize((1024,960),Image.Resampling.NEAREST).save(temp/"nemesis2-voo.png")
    return {"ship_states_pixel_matches":2*len(SHIP_STATES),"turret_and_bullet_pixel_matches":len(report["turret_ids"]),
            "boss_damage_states_reconstructed":len(boss_images),"silicon_forge":menu,"audio_lanes_verified":verified,"horizontal_chr_page":page}
