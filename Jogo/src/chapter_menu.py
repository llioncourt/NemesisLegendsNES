"""Compile the native background type and the Silicon Forge menu screens."""
from functools import lru_cache
import numpy as np
from PIL import Image
from assets import GAME, RGB, cartridge, catalogue, packed_tile, tiles_nes
from hud import field_hud, meter_tiles

SCREENS = (
    ("CHAPTERS", ("NEMESIS", "NEMESIS 2", "SALAMANDER", "NEMESIS 3", "BACK")),
    ("COMMAND MENU", ("RESUME", "THEATER MODE", "INVINCIBLE", "HAVE UPGRADE", "STAGE SELECT",
                      "SOUND MODE", "SETTINGS", "RETRY", "CHAPTERS", "TITLE")),
    ("HAVE UPGRADE", ("SPEED", "MISSILE", "DOUBLE", "LASER", "OPTION", "SHIELD", "BACK")),
    ("STAGE SELECT", ("CHAPTER", "STAGE", "LAUNCH", "THEATER MODE", "BACK")),
    ("SOUND MODE", ("BANK", "TRACK", "PLAY", "STOP", "BACK")),
    ("SETTINGS", ("PACE", "BGM", "AUTO FIRE", "BACK")),
    ("THEATER MODE", ("PLAY ALL", "LANGUAGE", "NEMESIS FINALE", "CHAPTER CREST", "PROLOGUE", "PILOT", "LAUNCH", "CAPTURE", "DISTRESS", "ENDING", "CRYSTAL COLLAPSE")),
)
VALUES = ("OFF","ON","LOCKED","STAGE 1","STAGE 2","STAGE 3","STAGE 4","STAGE 5","STAGE 6","STAGE 7","STAGE 8",
          "BONUS 1","BONUS 2","BONUS 3","BONUS 4","INTERIOR","BGM 1","BGM 2","EFFECTS","PLAYING","30","45","60","GAME SND","ENGLISH","JAPANESE","NONE","ARM","ARMS","STAGE 0","STAGE 9","STAGE 10","STAGE 11")
FIELD_SFX=("SHOT","LASER","WALL","CORE HIT","RICOCHET","FIGHTER","MOAI","BARRIER","LAVA HIT","TENTACLE","BLUE ORB","BIG FOE","CAPSULE","UPGRADE","ERUPTION","BOSS","SHIP","PAUSE")
ARROWS = dict(zip("↑↓←→",(26,27,28,29)))
INK = bytes((0x0f,0x07,0x37,0x27, 0x0f,0x06,0x27,0x16,
             0x0f,0x0c,0x30,0x10, 0x0f,0x07,0x30,0x16))
LOGO = GAME / "referencia" / "silicon_forge_logo.png"
LOGO_BOX = (2,8,12,12)
# For each adjustable row: column and number of tiles. Widths include the
# longest value, so switching to a shorter one clears its trailing letters.
FIELDS = ({1:(21,8),2:(21,8),3:(21,8)}, {2:(27,3)}, {i:(21,8) for i in range(6)},
          {0:(21,8),1:(21,8)}, {0:(21,8),1:(21,8),2:(21,8)},
          {0:(21,8),1:(21,8),2:(21,8)}, {1:(21,8),7:(21,8)})

def encode(word):
    return bytes(ARROWS.get(c,ord(c)-32) for c in word)

@lru_cache(maxsize=1)
def menu_font():
    nes, raw = cartridge("NES","gradius")
    msx, reference = cartridge("MSX","gradius")
    patterns, sources = {}, {}
    for glyph in catalogue(nes,"fontes"):
        if glyph["category"] == "caracteres":
            ch, off = glyph["group"], glyph["source"]["file_offset"]
            patterns[ch] = tiles_nes(raw[off:off+16])[0] != 0
            sources[ch] = f"{nes['id']}/CHR/{off:05X}"
    hud = tiles_nes(meter_tiles())
    for ch, index in [("P",60)] + [(str(i),49+i) for i in range(10)]:
        patterns[ch] = hud[index] != 0
        sources[ch] = f"{nes['id']}/CHR/HUD/{index}"
    # The MSX cartridge has the matching 7-pixel font with a leading side bearing.
    # Keep narrow letters centred and align full-width glyphs to the NES left edge.
    alphabet = np.unpackbits(np.frombuffer(reference[0x1976:0x1976+26*8],np.uint8)).reshape(26,8,8)
    for i, glyph in enumerate(alphabet):
        ch = chr(65+i)
        if ch not in patterns:
            if glyph[:,7].any() and not glyph[:,0].any():
                glyph = np.roll(glyph,-1,axis=1)
            patterns[ch] = glyph != 0
            sources[ch] = f"{msx['id']}/font/{0x5976+8*i:04X}"
    return patterns,sources


def pause_art(chrrom, db):
    glyphs,_ = menu_font()
    hud,ids = field_hud()
    # Five 8x16 sprite pairs occupy highlights of unselected HUD slots.
    # Every tile used by the frozen scenery, sprites and visible meter stays intact.
    layouts = ((224,226,228,230,232),(216,218,220,222,232),(216,218,220,222,224))
    first = len(chrrom)//1024
    for pairs in layouts:
        page = bytearray(hud)
        for ch,tile in zip("PAUSE",pairs):
            start=(tile-192)*16
            page[start:start+32]=packed_tile(glyphs[ch].astype(np.uint8))+bytes(16)
        chrrom.extend(page)
    choices=[]
    for selection in range(7):
        live=set(ids[:25]+ids[49:])
        if selection:
            live.update(ids[25+4*(selection-1):25+4*selection])
        choices.append(next(i for i,pairs in enumerate(layouts)
                            if all(t not in live and t+1 not in live for t in pairs)))
    return (db("pause_layout",choices)+db("pause_pages",range(first,first+len(layouts)))+
            db("pause_tiles",[t for pairs in layouts for t in pairs]))


def menu_type(chrrom):
    glyphs,sources=menu_font()
    patterns={ch:packed_tile(2*pixels.astype(np.uint8)) for ch,pixels in glyphs.items()}
    page=len(chrrom)//1024
    font=bytearray(1024)
    for c,glyph in patterns.items():
        offset=encode(c)[0]*16
        font[offset:offset+16]=glyph
    # Direction cursor and a thin rule use the accent ink of BG palette zero.
    cursor=np.zeros((8,8),np.uint8)
    for y,n in enumerate((0,1,2,3,4,3,2,1)):cursor[y,1:1+n]=2
    font[30*16:31*16]=packed_tile(cursor)
    arrow=np.zeros((8,8),np.uint8)
    arrow[1:7,3]=2
    for i in range(3):arrow[1+i,3-i]=arrow[1+i,3+i]=2
    for c,k in zip("↑↓←→",(0,2,1,3)):
        n=ARROWS[c];font[16*n:16*(n+1)]=packed_tile(np.rot90(arrow,k))
    rule=np.zeros((8,8),np.uint8);rule[3,:]=3
    font[13*16:14*16]=packed_tile(rule)
    # Corners, fine copper rules, and the forged slash are native 8x8 tiles.
    marks = np.zeros((8,8,8),np.uint8)
    marks[0,3,:]=1; marks[0,4,:]=1
    marks[1,3,:]=3; marks[1,4,:]=1
    for y in range(1,7):marks[2,y,6-y:8-y]=3
    marks[3,2,3:]=3;marks[3,2:7,3]=1
    marks[4]=np.fliplr(marks[3]);marks[5]=np.flipud(marks[3]);marks[6]=np.flip(marks[3])
    for i,tile in enumerate(marks[:7],1):font[16*i:16*(i+1)]=packed_tile(tile)
    chrrom.extend(font)
    return f"MENU_CHR = {page}\n",sources


@lru_cache(maxsize=1)
def logo_art():
    x,y,w,h=LOGO_BOX
    with Image.open(LOGO) as original:
        rgba=original.convert('RGBA')
        bg=Image.new('RGBA',rgba.size,(0,0,0,255))
        bg.alpha_composite(rgba)
        image=bg.convert('RGB').resize((w*8,h*8),Image.Resampling.LANCZOS)
    source=np.asarray(image,dtype=np.int32)
    palette=RGB[np.frombuffer(INK,np.uint8)].astype(np.int32).reshape(4,4,3)
    tiles={}; attrs={}
    for j in range(0,h,2):
        for i in range(0,w,2):
            cell=source[j*8:(j+2)*8,i*8:(i+2)*8]
            err=((cell[None,:,:,None,:]-palette[:,None,None,:,:])**2*[3,4,2]).sum(axis=-1)
            group=int(err.min(axis=-1).sum(axis=(1,2)).argmin())
            attrs[i//2,j//2]=group
            indexed=err[group].argmin(axis=-1)
            for dy in range(2):
                for dx in range(2):tiles[i+dx,j+dy]=packed_tile(indexed[8*dy:8*dy+8,8*dx:8*dx+8])
    return tiles,attrs


def menu_screens(db,layout):
    regs,lookup=layout
    inc=db('forge_logo_chr',regs)+db('forge_colors',INK)+db('menu_count',[len(rows) for _,rows in SCREENS])
    labels=[]; fields=[]; starts=[]
    stripes=[]; stripe_rows=[]; stripe_starts=[]
    for i,(title,rows) in enumerate(SCREENS):
        root=i==1
        y0=6 if len(rows)>=10 else 7
        text_x=16 if root else 5
        grid=np.zeros((30,32),np.uint8);attr=np.zeros((16,16),np.uint8)
        def put(x,y,tiles):grid[y,x:x+len(tiles)]=list(tiles)
        put(3,3,encode(title))
        put(26,3,[3,3,3])
        for y in (5,27 if len(rows)==11 else 26):
            put(2,y,[2]*3+[1]*22+[2]*3)
        for j,name in enumerate(rows):put(text_x,y0+2*j,encode(name))
        if root:
            x,y,w,h=LOGO_BOX
            tiles,groups=logo_art()
            for (dx,dy),pat in tiles.items():grid[y+dy,x+dx]=64+lookup[pat]
            for (dx,dy),g in groups.items():attr[y//2+dy,x//2+dx]=g
            for dx,dy,n in ((-1,-1,4),(w-1,-1,5),(-1,h,6),(w-1,h,7)):grid[y+dy,x+dx]=n
        # Full-width selected-page navigation, inside the 8px TV safe area.
        hint="A PLAY   ←→ SET   B BACK" if i==6 else "↑↓ MOVE   A OK   B BACK" if root or i==0 else "←→ SET    A OK   B BACK"
        put((32-len(hint))//2,28,encode(hint))
        attrs=(attr[::2,::2]+4*attr[::2,1::2]+16*attr[1::2,::2]+64*attr[1::2,1::2]).tobytes()
        # A row owns a 16px attribute band. Prepare both versions of the
        # eight hardware attribute bytes so the logo's neighboring quadrants
        # survive even when two successive selections share an attribute byte.
        stripe_starts.append(len(stripe_rows))
        for row in range(len(rows)):
            yy=y0+row*2
            first=(yy//4)*8
            base=attrs[first:first+8]
            lit=bytearray(base)
            for quadrant in range(7 if root else 1,15):
                shift=2*(quadrant&1)+4*((yy//2)&1)
                index=quadrant//2
                lit[index]=(lit[index]&~(3<<shift))|(1<<shift)
            pair=[]
            for raw_stripe in (base,bytes(lit)):
                if raw_stripe not in stripes:stripes.append(raw_stripe)
                pair.append(stripes.index(raw_stripe)*8)
            stripe_rows.extend((0xc0+first,*pair))
        raw=grid.tobytes()+attrs
        # Sparse literals; the loader clears the whole nametable first and
        # advances a 16-bit pointer between packets, including across pages.
        buf=bytearray();k=0
        while k<len(raw):
            if not raw[k]:k+=1;continue
            end=k+1
            while end<len(raw) and end-k<252 and raw[end]:end+=1
            at=0x2000+k
            buf.extend((at>>8,at&255,end-k));buf.extend(raw[k:end]);k=end
        key=f'forge_screen_{i+1}';labels.append(key);inc+=db(key,buf+b"\0")
        starts.append(len(fields))
        for row,(x,width) in FIELDS[i].items():
            addr=0x2000+32*(y0+row*2)+x
            fields.extend([addr>>8,addr&255,width,row*8])
        fields.append(0)
    for part,op in (('lo','<'),('hi','>')):
        inc+='forge_pages_'+part+':\n db '+','.join(op+k for k in labels)+'\n'
    if len(stripes)*8>256 or len(stripe_rows)>256:raise ValueError("Forge attribute directory")
    inc+=db('forge_stripe_starts',stripe_starts)+db('forge_stripe_rows',stripe_rows)+db('forge_stripes',b''.join(stripes))
    inc+=db('forge_field_starts',starts)+db('forge_fields',fields)
    inc+=db('forge_cursor_origin',[32*(6 if len(rows)>=10 else 7)+(14 if i==1 else 3) for i,(_,rows) in enumerate(SCREENS)])
    inc+=db("forge_value_text",b"".join(encode(s.ljust(8)) for s in VALUES))
    inc+=db("forge_sfx_names",b"".join(encode(s.ljust(8)) for s in FIELD_SFX))
    return inc

def escape_picture(db,room,stop):
    from flight_briefing import pack_panel
    left=stop-31
    grid=np.zeros((30,32),np.uint8)
    attrs=np.zeros((16,16),np.uint8)
    for x in range(32):
        world=left+x
        col=room["columns"][world]
        grid[4:26,x]=list(col[:22])
        for y in range(0,22,2):
            shift=2*((world//2)&1)+4*((y//2)&1)
            attrs[2+y//2,x//2]=(col[25+y//4]>>shift)&3
    assert left%2==0
    attr=attrs[::2,::2]+4*attrs[::2,1::2]+16*attrs[1::2,::2]+64*attrs[1::2,1::2]
    return db("theater_fortress",pack_panel(grid.tobytes()+attr.tobytes()+bytes(room["palette"])))
