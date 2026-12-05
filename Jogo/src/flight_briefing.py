"""Native PPU panels for the English Nemesis 2 story and the shared NES pilots."""
from hashlib import sha256
import json
import struct

import numpy as np
from PIL import Image
from assets import BASE, RGB, cartridge, catalogue, encode_background, packed_tile, sequel_readers


def zoom_pilots(source, palette):
    tiles={bytes(32):0};shapes=[];origins=[]
    for pilot in (1,2):
        row=next(e for e in source if e[:3]==("horizontal",pilot,"reto-a"))
        filepath=BASE/row[3]
        if sha256(filepath.read_bytes()).hexdigest()!=row[4]:raise ValueError(filepath)
        im=Image.open(filepath).convert("RGBA")
        im=im.resize((im.width*2,im.height*2),Image.Resampling.NEAREST)
        canvas=Image.new("RGBA",((im.width+7)//8*8,(im.height+15)//16*16))
        canvas.paste(im)
        if canvas.width>64:raise ValueError("Pilot close-up exceeds eight hardware sprites per scanline")
        pixels=np.asarray(canvas);parts=[]
        for y in range(0,im.height,16):
            for x in range(0,im.width,8):
                part=pixels[y:y+16,x:x+8];opaque=part[:,:,3]!=0
                if not opaque.any():continue
                for pal in range(4):
                    colors=RGB[np.frombuffer(palette[4*pal:4*pal+4],np.uint8)]
                    match=(part[:,:,:3,None]==colors[1:].T).all(axis=2)
                    if match.any(axis=2)[opaque].all():break
                else:raise ValueError("Close-up lost a Life Force pixel")
                pix=np.where(opaque,1+match.argmax(axis=2),0)
                pattern=packed_tile(pix[:8])+packed_tile(pix[8:])
                n=tiles.setdefault(pattern,len(tiles))
                parts.append((y-im.height//2,2*n+1,pal,x-im.width//2))
        shapes.append(parts);origins.append(filepath.stem)
    small=[]
    for pilot in (1,2):
        row=next(e for e in source if e[:3]==("horizontal",pilot,"reto-a"))
        source_image=Image.open(BASE/row[3]).convert("RGBA")
        original=np.array(source_image)
        parts=[]
        for y in range(0,source_image.height,16):
            for x in range(0,source_image.width,8):
                part=np.zeros((16,8,4),np.uint8)
                cut=original[y:y+16,x:x+8]
                part[:cut.shape[0],:cut.shape[1]]=cut
                visible=part[:,:,3]>0
                if not visible.any():continue
                for pal in range(4):
                    cols=RGB[np.array(list(palette[4*pal+1:4*pal+4]))]
                    hit=(part[:,:,:3,None]==cols.T).all(2)
                    if hit.any(2)[visible].all():break
                else:raise ValueError("Life Force launch colours")
                pixel=np.where(visible,1+hit.argmax(2),0)
                pat=packed_tile(pixel[:8])+packed_tile(pixel[8:])
                pair=tiles.setdefault(pat,len(tiles))
                parts.append((y-source_image.height//2,2*pair+1,pal,x-source_image.width//2))
        small.append(parts)
    if len(tiles)>120:raise ValueError("Chapter ship/star collision")
    sheet=bytearray(b"".join(tiles).ljust(4096,b"\0"))
    for i,width in enumerate((1,2,4,7)):
        dot=np.zeros((16,8),np.uint8)
        dot[6,8-width:]=1
        dot[6,7]=3
        sheet[32*(120+i):32*(121+i)]=packed_tile(dot[:8])+packed_tile(dot[8:])
    return bytes(sheet),shapes,origins,small


def pack_panel(screen):
    if len(screen)!=1040:raise ValueError("Native story screen size")
    out=bytearray();pos=0
    while pos<1024:
        stop=pos+1
        while stop<min(1024,pos+127) and screen[stop]==screen[pos]:stop+=1
        if stop-pos>=3:
            out.extend((stop-pos,screen[pos]))
        else:
            stop=pos+1
            while stop<min(1024,pos+128):
                if stop+2<1024 and screen[stop]==screen[stop+1]==screen[stop+2]:break
                stop+=1
            out.append(127+stop-pos);out.extend(screen[pos:stop])
        pos=stop
    return bytes(out)+bytes([0])+screen[1024:]


def read_panel(read,bank,addr):
    buf=bytearray()
    while True:
        n=read(bank,addr,1)[0];addr+=1
        if not n:break
        if n&128:
            size=n-127
            buf.extend(read(bank,addr,size));addr+=size
        else:
            buf.extend(read(bank,addr,1)*n);addr+=1
        if len(buf)>1024:raise ValueError("Overlong native story screen")
    if len(buf)!=1024:raise ValueError('Story nametable length')
    return bytes(buf)+read(bank,addr,16)


def read_pose(read,base,patch):
    screen=bytearray(read_panel(read,*base))
    bank,addr=patch
    if bank:
        count=read(bank,addr,1)[0]
        screen[1024:]=read(bank,addr+1,16)
        for hi,lo,v in struct.iter_unpack('BBB',read(bank,addr+17,count*3)):
            j=(hi-32)*256+lo
            if not 0<=j<1024:raise ValueError("Native story patch bounds")
            screen[j]=v
    return bytes(screen)


def briefing(chrrom,storage,db):
    row,rom=cartridge("MSX","gradius2")
    assets=catalogue(row,"historia")
    index={(a["category"],a["id"].split("/")[-1]):a for a in assets}
    def blob(kind,tag):
        a=index[kind,tag]
        data=(BASE/a["file"]).read_bytes()
        if sha256(data).hexdigest()!=a["sha256"]:raise ValueError(a["file"])
        return data,a
    def glyphs(stage):
        tag=f"historia-{stage:02d}-en"
        data,a=blob("glifos",tag)
        parts=json.loads(data)
        pos=a["source"]["file_offset"]
        for i,line in enumerate(parts):
            tiles=bytes(line["tiles"])
            command=struct.pack("<H",line["nametable"])+tiles+bytes([255 if i==len(parts)-1 else 254])
            if rom[pos:pos+len(command)]!=command:raise ValueError((tag,pos))
            pos+=len(command)
        return parts
    def native_img(tag):
        from io import BytesIO
        data,_=blob("cenas",tag)
        return Image.open(BytesIO(data)).convert("RGB")
    # Every original caption keeps its own pen positions.
    stages=(1,2,3,4,5,6,7,8,11,12)
    font={}
    scenes={}
    for stage in stages[:-1]:
        tag=f"historia-{stage:02d}-en"
        im=native_img(tag)
        for line in glyphs(stage):
            for j,c in enumerate(line["tiles"]):
                y,x=divmod(line["nametable"]-0x3800+j,32)
                font.setdefault(c,im.crop((8*x,8*y,8*x+8,8*y+8)))
        scenes[stage]=im
    # p10:$A5AE clears the hangar. Two 16-character strips from either end
    # reveal the pilot's face. Preserve his portrait and its original location.
    B,D,T,V=sequel_readers()
    if bytes(B.ROM)!=rom:raise ValueError("Nemesis 2 story cart")
    vr=bytearray(16384)
    V.lista_caracteres(vr,B.ventana_de(9),0xa143)
    V.copias(vr,B.ventana_de(9),0xa15c,False)
    T.filas_a_vram(vr,B.ventana_de(10),0xb06f,0x38e8,16)
    last=D.pinta([vr[i:i+32] for i in range(0x3800,0x3b00,32)],vr)
    # The narrative font copies its Latin letters from p11:$B81C into the
    # English alphabet at index seven. Some letters only occur on the last page.
    for line in glyphs(12):
        for j,c in enumerate(line["tiles"]):
            y,x=divmod(line["nametable"]-0x3800+j,32)
            if c not in font:
                if 7<=c<=32:
                    addr=11*8192+(0xb81c&8191)+8*(1+c-7)
                elif 33<=c<=37:
                    addr=12*8192+(0xbef1&8191)+8*(c-33)
                else:raise ValueError(("No original glyph",c))
                bits=np.unpackbits(np.frombuffer(rom[addr:addr+8],np.uint8)).reshape(8,8)
                font[c]=Image.fromarray((bits*255).astype(np.uint8)).convert("RGB")
            last.paste(font[c],(8*x,8*y))
    scenes[12]=last
    # Remove the MSX protagonist only. The labels, landing pad, original
    # narrative name METALION, and all other ships stay in their story context.
    im=np.array(scenes[4]);area=im[4:51,42:194]
    mask=(area.max(axis=2)==area.min(axis=2))&(area.max(axis=2)>80)
    area[mask]=0;scenes[4]=Image.fromarray(im)
    scenes[11].paste((0,0,0),(44,55,212,112))
    # The international logo is assembled by the original title program at p10:B7A1.
    source,logo_vram=T.pantalla(False,True)
    emblem=D.pinta(source,logo_vram).crop((0,16,256,96))
    title=Image.new("RGB",(256,192))
    title.paste(emblem,(0,40))
    scenes[13]=title
    stages=stages+(13,)
    chart={}
    sheets=[]
    spares=[]
    states=[]
    patches=[]
    pose_hashes=[]
    for stage in stages:
        tag=f"historia-{stage:02d}-en"
        if stage==2:
            panel=[scenes[stage],native_img(tag+"-luz-0"),native_img(tag+"-luz-1")]
        elif stage==7:
            panel=[native_img(tag+f"-faixa-{i:02d}") for i in range(11)]+[scenes[stage]]
        elif stage==12:
            panel=[]
            for opened in range(5):
                im=scenes[12].copy()
                # The pilot is revealed by two advancing 16-character strips.
                for band in range(4):
                    # p10:B692/B6BC select the two inner rows first, then the outer pair.
                    edge=8 if band in (1,2) else 0
                    shade=min(4,max(0,opened-(0 if edge else 2))*2)
                    if shade<4:
                        region=(64,56+8*band,192,64+8*band)
                        data=np.asarray(im.crop(region)).astype(np.uint16)
                        im.paste(Image.fromarray((data*shade//4).astype(np.uint8)),region)
                panel.append(im)
        elif stage==13:
            # Centre-out reveal of the original logo, then an empty starfield for launch.
            panel=[]
            for half in (2,4,7,10,13,16):
                im=Image.new("RGB",(256,192))
                left,right=128-half*8,128+half*8
                im.paste(scenes[13].crop((left,40,right,120)),(left,40))
                panel.append(im)
            panel.append(Image.new("RGB",(256,192)))
        else:panel=[scenes[stage]]
        shared={bytes(16):0}
        screens=[]
        for picture in panel:
            # A 192-line MSX image is centered within the NES's 240 lines.
            screen=Image.new("RGB",(256,240));screen.paste(picture,(0,24))
            grid,attr,patterns,palette=encode_background(screen)
            mapper=np.array([shared.setdefault(patterns[16*t:16*t+16],len(shared)) for t in range(int(grid.max())+1)],dtype=np.uint16)
            if len(shared)>256:raise ValueError(("Briefing PPU pattern budget",stage,len(shared)))
            nt=mapper[grid].astype(np.uint8).tobytes()
            attrs=np.zeros((16,16),np.uint8);attrs[:15]=attr
            attr_bytes=(attrs[::2,::2]+4*attrs[::2,1::2]+16*attrs[1::2,::2]+64*attrs[1::2,1::2]).tobytes()
            screens.append(nt+attr_bytes+palette)
            if len(screens)==1:bank,addr=storage.intern(pack_panel(screens[0]))
            pose_hashes.append(sha256(screens[-1]).hexdigest())
            states.append((stage,len(sheets),bank,addr))
        # A patch describes all variable cells, so either hidden nametable can
        # be its starting point. Publish the new palette only after all writes.
        variable=[i for i in range(1024) if len({s[i] for s in screens})>1]
        if len(variable)>224:raise ValueError("Story animation exceeds seven VBlanks")
        for screen in screens:
            pack=bytearray([len(variable)])+screen[1024:]
            for i in variable:pack.extend((0x20+i//256,i&255,screen[i]))
            patches.append(storage.intern(pack) if variable else (0,0))
        if stage==8:
            # Decode the three labels and thirty route markers drawn by p10:A474..A501.
            nav=bytearray(16384)
            V.lista_caracteres(nav,B.ventana_de(9),0xa214)
            V.copias(nav,B.ventana_de(9),0xa228,False)
            V.copias(nav,B.ventana_de(9),0xa22f,True)
            V.lista_caracteres(nav,B.ventana_de(9),0xa221)
            for band in (0,0x800):nav[band+0x170:band+0x178]=bytes(8)
            pal=RGB[np.array(list(palette))].astype(np.int32).reshape(4,4,3)
            tms=np.asarray(D.PALETA,np.int32)
            def stamp(code,x,y):
                addr=(y//8)*2048+8*code
                ink=np.array(nav[V.COLORES+addr:V.COLORES+addr+8])[:,None]
                bits=np.unpackbits(np.array(nav[V.DIBUJOS+addr:V.DIBUJOS+addr+8],np.uint8)).reshape(8,8)
                pix=tms[np.where(bits,ink>>4,ink&15)]
                err=((pix[:,:,None,:]-pal[attr[(y+3)//2,x//2]])**2*[3,5,2]).sum(3)
                pat=packed_tile(err.argmin(2))
                return shared.setdefault(pat,len(shared))
            route=np.frombuffer(rom,offset=10*8192+(0xb0e1&8191),count=90,dtype=np.uint8).reshape(30,3).astype(int)
            points=[(0x2000+(y+3)*32+x,stamp(c,x,y)) for c,x,y in route]
            chart['brief_nav_lo']=[a&255 for a,i in points];chart['brief_nav_hi']=[a>>8 for a,i in points]
            chart['brief_nav_tile']=[i for a,i in points]
            for n,(src,pos) in enumerate(((0xb13b,0x3925),(0xb142,0x398a),(0xb148,0x38d8))):
                y,x=divmod(pos-0x3800,32)
                out=[]
                for packet in (0xb14e,src):
                    strip=bytearray(16384)
                    T.filas_a_vram(strip,B.ventana_de(10),packet,0x3800,5)
                    out.extend(stamp(c or 0x2e,x+dx,y) for dx,c in enumerate(strip[0x3800:0x3805]))
                chart[f'brief_light_{n}']=out
            if len(shared)>256:raise ValueError("Planet chart CHR budget")
        # Only referenced tiles need physical CHR storage. The next scene may
        # share the unused tail of the four mapped pages.
        pattern=b"".join(shared)
        pattern=pattern.ljust(max(1,(len(pattern)+1023)//1024)*1024,b"\0")
        sheets.append(len(chrrom)//1024)
        if len(shared)%64:
            spares.append((sheets[-1]+len(shared)//64,len(shared)%64,64))
        chrrom.extend(pattern)
    groups=[next(i for i,s in enumerate(states) if s[0]==stage) for stage in stages]
    tables={"brief_first":groups+[len(states)-1],"brief_chr":[sheets[s[1]] for s in states],
            "brief_bank":[s[2] for s in states],"brief_lo":[s[3]&255 for s in states],
            "brief_hi":[s[3]>>8 for s in states],
            "brief_ship_y":[(54 if n==4 else 119 if n==11 else 0) for n in stages]+[120]}
    tables.update(chart)
    tables.update(brief_patch_bank=[p[0] for p in patches],brief_patch_lo=[p[1]&255 for p in patches],
                  brief_patch_hi=[p[1]>>8 for p in patches])
    # Absolute storytelling deadlines from the original Z80 ld de,nn operands.
    deadlines=[]
    for address in (0xa045,0xa0b9,0xa0fa,0xa16b,0xa1a8,0xa1e8,0xa2cd,0xa3ff,0xa54c,0xa598,0xa627):
        offset=10*8192+(address&8191)
        if rom[offset]!=0x11:raise ValueError(("Story clock",address))
        deadlines.append(struct.unpack_from("<H",rom,offset+1)[0])
    deadlines[0]=0  # English jumps directly to A090 with the original clock at zero.
    durations=[b-a for a,b in zip(deadlines,deadlines[1:])]+[168,100]
    tables.update(brief_dur_lo=[t&255 for t in durations],brief_dur_hi=[t>>8 for t in durations])
    return f"BRIEF_STATES = {len(states)}\n"+"".join(db(k,v) for k,v in tables.items()),{"spare_cells":spares,"pose_sha256":pose_hashes,"locale":"en","msx_story_panels":list(stages[:-1]),
        "ppu_states":len(states),"panel_durations_ticks":durations,"replaced_player_art_in_panels":[4,11],"portrait_msx_read":"p10:B06F, p09:A143/A15C","msx_rom":row["sha256"]}
