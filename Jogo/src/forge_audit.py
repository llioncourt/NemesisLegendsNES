"""Read the actual nametable packets, native font and action tables in the final cartridge."""
from pathlib import Path
import json
from hashlib import sha256
import numpy as np
from PIL import Image
from assets import BASE, RGB, tiles_nes, cartridge, catalogue

def verify_screens(rom,read,labels,chr_start,bank,output):
    def data(name,n):return read(bank,labels[name],n)
    def decoded(seq):return "".join(chr(32+v) for v in seq)
    expected_rows=(
        ("CHAPTERS",("NEMESIS","NEMESIS 2","SALAMANDER","NEMESIS 3","BACK")),
        ("COMMAND MENU",("RESUME","THEATER MODE","INVINCIBLE","HAVE UPGRADE","STAGE SELECT","SOUND MODE","SETTINGS","RETRY","CHAPTERS","TITLE")),
        ("HAVE UPGRADE",("SPEED","MISSILE","DOUBLE","LASER","OPTION","SHIELD","BACK")),
        ("STAGE SELECT",("CHAPTER","STAGE","LAUNCH","THEATER MODE","BACK")),
        ("SOUND MODE",("BANK","TRACK","PLAY","STOP","BACK")),
        ("SETTINGS",("PACE","BGM","AUTO FIRE","BACK")),
        ("THEATER MODE",("PLAY ALL","LANGUAGE","NEMESIS FINALE","CHAPTER CREST","PROLOGUE","PILOT","LAUNCH","CAPTURE","DISTRESS","ENDING","CRYSTAL COLLAPSE")))
    counts=list(data("menu_count",7))
    if counts!=[len(rows) for _,rows in expected_rows]:raise ValueError(("Menu choices",counts))
    if data("forge_code",10)!=bytes((8,8,4,4,2,1,2,1,64,128)):raise ValueError("Konami code")
    if data("forge_upgrade_max",6)!=bytes((7,2,1,2,2,10)):raise ValueError("Upgrade bounds")
    if data("forge_upgrade_zp",6)!=bytes.fromhex("4c6f50907054"):raise ValueError("Live pilot variables")
    code=data("forge_new_page",labels["forge_refresh"]-labels["forge_new_page"])
    at=code.index(bytes.fromhex("8d00a0"))
    if code[at-2]!=0xa9:raise ValueError("Menu font CHR selector")
    regs=[code[at-1]]+list(data("forge_logo_chr",3))
    for i,register in enumerate((0xa010,0xb000,0xb010)):
        load=bytes([0xad])+(labels['forge_logo_chr']+i).to_bytes(2,'little')+bytes([0x8d])+register.to_bytes(2,'little')
        if load not in code:raise ValueError("Logo CHR selector")
    glyphs=tiles_nes(b''.join(rom[chr_start+1024*r:chr_start+1024*(r+1)] for r in regs))
    palette=RGB[np.frombuffer(data("forge_colors",16),np.uint8)].reshape(4,4,3)
    lo=data("forge_pages_lo",7);hi=data("forge_pages_hi",7)
    stage_text=data("forge_stage_text",46);values=data("forge_value_text",33*8)
    def value(i):return decoded(values[8*i:8*i+8]).strip()
    expected=[f"STAGE {i}" for i in range(1,9)]+[f"BONUS {i}" for i in range(1,5)]+["STAGE 1","INTERIOR","STAGE 2","INTERIOR","STAGE 3","INTERIOR","BONUS 1","STAGE 4","INTERIOR","STAGE 5","INTERIOR","STAGE 6","BONUS 2","BONUS 3","STAGE 7","STAGE 0"]+[f"STAGE {i}" for i in range(1,8)]+[f"STAGE {i}" for i in range(1,12)]
    if [value(i) for i in stage_text]!=expected:raise ValueError("Stage select aliases")
    screens={};max_queue=0
    origin=data('forge_cursor_origin',7);starts=data('forge_field_starts',7)
    source=BASE/'Jogo/referencia/silicon_forge_logo.png'
    logo_hash=sha256(source.read_bytes()).hexdigest()
    if logo_hash!='14bd2d2c0caf161b0991127ce3b8fceda9c1ccc6f5ce7ff13c70578f91198fe9':raise ValueError('Logo source changed')
    for mode,(title,rows) in enumerate(expected_rows):
        addr=lo[mode]+256*hi[mode];name=bytearray(1024);written=set()
        while True:
            head=read(bank,addr,3)
            if not head[0]:break
            pos=256*head[0]+head[1]-0x2000
            size=head[2]
            if not (0<=pos and 0<size<=252 and pos+size<=1024):raise ValueError("Nametable address")
            span=set(range(pos,pos+size))
            if written & span:raise ValueError("Overlapping Forge art")
            written|=span
            name[pos:pos+size]=read(bank,addr+3,size);addr+=3+size
        if decoded(name[99:99+len(title)])!=title:raise ValueError(("Screen title",title))
        nt=np.frombuffer(name,np.uint8)[:960].reshape(30,32)
        attributes=np.frombuffer(name,np.uint8)[960:].reshape(8,8)
        y0,cursor=divmod(origin[mode],32);column=cursor+2
        for i,label in enumerate(rows):
            pos=(y0+2*i)*32+column
            if decoded(name[pos:pos+len(label)])!=label or not all(glyphs[v].any() for v in name[pos:pos+len(label)] if v):raise ValueError((title,label))
            if name[pos-2]!=0:raise ValueError(("Cursor overlaps art",title,i,pos-2))
        q=starts[mode];qbytes=31;fields=[]
        while True:
            h,l,w,src=read(bank,labels['forge_fields']+q,4)
            if not h:break
            pos=256*h+l-0x2000
            y,x=divmod(pos,32)
            row=src//8
            if src%8 or not 0<=row<len(rows) or y!=y0+2*row or x<column+len(rows[row]) or x+w>31 or not 1<=w<=8 or any(name[pos:pos+w]):
                raise ValueError(("Value collides with static text",title,row,x))
            fields.append((row,pos,w));q+=4;qbytes+=3+w
        max_queue=max(max_queue,qbytes)
        # Both selected and unselected cursor packets plus the six longest value rows
        # must fit in the dedicated queue, below $6D00. Each tile costs <=17 cycles.
        if qbytes>256 or sum(50+17*w for _,_,w in fields)+2*(67+50+17*8)+280>2273:raise ValueError("Forge VBlank budget")
        stripe_start=data('forge_stripe_starts',7)[mode]
        for row in range(len(rows)):
            ppu,normal,lit=read(bank,labels['forge_stripe_rows']+stripe_start+3*row,3)
            yy=y0+2*row
            tile_at=yy//4*8
            before=bytes(name[960+tile_at:968+tile_at])
            after=read(bank,labels['forge_stripes']+lit,8)
            if ppu!=0xc0+tile_at or read(bank,labels['forge_stripes']+normal,8)!=before:raise ValueError(('Old focus cannot be erased',title,row))
            for offset in range(32):
                dy,dx=divmod(offset,16)
                bit=4*dy+2*(dx%2)
                expected_ink=1 if dy==(yy//2)%2 and cursor//2<=dx<15 else (before[dx//2]>>bit)&3
                if (after[dx//2]>>bit)&3!=expected_ink:raise ValueError(('Focus overwrote neighboring art',title,row))
            if row==0:selected=(960+tile_at,after)
        screens[title]=list(rows)
        if mode not in (1,6):continue
        name[selected[0]:selected[0]+8]=selected[1]
        nt[y0,cursor]=30
        for row,pos,width in fields:
            word="OFF" if mode==1 else "ENGLISH" if row==1 else "ARMS 1 2"
            name[pos:pos+width]=bytes(ord(ch)-32 for ch in word.ljust(width))
        y,x=np.indices((30,32))
        quadrant=(attributes[y//4,x//4]>>(2*((x//2)%2)+4*((y//2)%2)))&3
        indexed=glyphs[nt]
        pix=palette[quadrant[:,:,None,None],indexed].transpose(0,2,1,3,4).reshape(240,256,3)
        if mode==1:
            # Re-quantize each quadrant of the actual supplied 800px RGBA image
            # independently. Every logo pixel in the released CHR must match.
            with Image.open(source) as img:
                black=Image.new("RGBA",img.size,(0,0,0,255))
                black.alpha_composite(img.convert("RGBA"))
                reference=np.array(black.convert("RGB").resize((96,96),Image.Resampling.LANCZOS),int)
            target=np.zeros_like(reference)
            for j in range(0,96,16):
                for i in range(0,96,16):
                    sub=reference[j:j+16,i:i+16]
                    choices=[]
                    for pal in palette.astype(int):
                        costs=(((sub[:,:,None,:]-pal)**2)*[3,4,2]).sum(axis=-1)
                        choices.append((costs.min(axis=2).sum(),pal[costs.argmin(axis=2)]))
                    target[j:j+16,i:i+16]=min(choices,key=lambda pair:pair[0])[1]
            if not np.array_equal(pix[64:160,16:112],target):raise ValueError("Forge cartridge pixels differ from the supplied seal")
        dest="silicon-forge.png" if mode==1 else "theater-mode.png"
        Image.fromarray(pix).resize((512,480),Image.Resampling.NEAREST).save(Path(output)/dest)
    tracks=[n+1 for n in data("forge_track_last",3)]
    if min(tracks)<1 or tracks[2]!=21:raise ValueError("Sound libraries")
    # Follow every audition ID into its actual APU streams. For the effect bank,
    # also compare every sounding tick with that effect's original score.
    sound_ids=read(3,labels["preview_apu_id"],tracks[0]+tracks[2])
    msx,_=cartridge("MSX","gradius")
    effects={int(e["id"].split("-")[-1],16):e for e in catalogue(msx,"audio") if e["category"]=="partituras"}
    for index,track in enumerate(sound_ids):
        pg=read(3,labels["track_bank"]+track,1)[0]
        addr=read(3,labels["track_lo"]+track,1)[0]+256*read(3,labels["track_hi"]+track,1)[0]
        header=read(pg,addr,6)
        material=[]
        for lane in range(3):
            pc=int.from_bytes(header[2*lane:2*lane+2],"little");seen=set();steps=[]
            while pc and pc not in seen:
                if not 0xc000<=pc<0xe000:raise ValueError(("Preview score address",index,pc))
                seen.add(pc);chunk=read(pg,pc,3)
                if chunk[0]:
                    steps.extend([chunk[1]]*chunk[0]);pc+=2
                else:pc=int.from_bytes(chunk[1:3],"little")
            material.append(steps)
        if not any(p!=255 for lane in material for p in lane):raise ValueError(("Silent audition",index))
        if index>=tracks[0]:
            fx=index-tracks[0]+1
            channels=json.loads((BASE/effects[fx]["file"]).read_bytes())["channels"]
            for lane,ch in enumerate(channels):
                expected=[255]*ch["ticks"]
                for x,y,pitch in ch["notes"]:expected[x:y]=[pitch]*(y-x)
                if material[lane]!=expected:raise ValueError(("Effect notes",fx,lane))
    return {"logo_sha256":logo_hash,"logo_pixels_verified":96*96,"maximum_vblank_queue_bytes":max_queue,"screens":screens,"stage_slots":len(stage_text),"sound_bank_counts":tracks,
            "apu_auditions_verified":len(sound_ids),"original_effect_timelines_verified":tracks[2],"menu_hardware_sprites":0}
