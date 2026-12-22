"""RC-764 equipment meter, purchase limits, and the nine-tile weapon nameplates."""
from functools import lru_cache
from itertools import groupby

from extract_nemesis3_msx import BANKS_14
from gofer_fields import source


# p14:646C, the 36 nameplates of the bar in table order (named in the
# vendor disassembly, nemesis3_p14.asm, DATA_nombre_00 to DATA_nombre_23).
N3_NAMES=("EMPTY","SPEED UP #1","SPEED UP #2","SPEED UP #3","SPEED UP #4","SPEED UP #5",
          "SPEED UP #6","SPEED UP #7","MULTIPLE #1","MULTIPLE #2","SHIELD","FORCE FIELD",
          "MISSILE","HOWK MISSILE","PHOTON MISSILE","PHOTON HOWK","NAPALM MISSILE","NAPALM HOWK",
          "2WAY MISSILE","2WAY HOWK","GUIDED MISSILE","BEAM","TAIL BEAM","UP DOUBLE",
          "DOWN DOUBLE","UP LASER","DOWN LASER","LASER","METEOR LASER","SCREW LASER",
          "TWINKLE LASER","FIRE BLASTER","EXTEND BLASTER","VECTOR LASER","RIPPLE LASER","GALACTIC LASER")
N3_HASH=0xd3            # the Gradius II J, which no name uses, becomes '#'
N3_FULL=0xe5            # the SPEED label cell, unused here, becomes the full slot
# The MSX bar marks a slot that cannot be bought with a bowtie: drawn here in
# dark ink on the Gradius II box, rows 2-6 like the label lettering.
BOWTIE_5X5=("10001","11011","11111","11011","10001")
HASH_GLYPH=("01101100","01101100","11111110","01101100","11111110","01101100","01101100","00000000")


def tile_from(rows):
    """rows: eight strings of NES colour digits 0-3."""
    lo=bytes(sum((int(c)&1)<<(7-x) for x,c in enumerate(r)) for r in rows)
    hi=bytes(sum((int(c)>>1)<<(7-x) for x,c in enumerate(r)) for r in rows)
    return lo+hi


def n3_panel_page():
    """Gradius II panel bank for the fourth chapter: the framed cell with the
    bowtie of a full slot, drawn like the Gradius II labels (dark ink on the
    light box, rows 2-6), and a '#' in the white Gradius II letter style."""
    from hud import g2_panel
    page=bytearray(g2_panel())
    frame=page[(0xfc-0xc0)*16:(0xfd-0xc0)*16]
    cell=[[str(((frame[y]>>(7-x))&1)|(((frame[8+y]>>(7-x))&1)<<1)) for x in range(8)] for y in range(8)]
    for y,bits in enumerate(BOWTIE_5X5):
        for x,b in enumerate(bits):
            if b=='1':cell[2+y][2+x]='0'
    page[(N3_FULL-0xc0)*16:(N3_FULL-0xbf)*16]=tile_from([''.join(r) for r in cell])
    page[(N3_HASH-0xc0)*16:(N3_HASH-0xbf)*16]=tile_from(HASH_GLYPH)
    return bytes(page)


def name_tiles(k):
    from hud import letter
    text=N3_NAMES[k]
    tiles=[N3_HASH if c=='#' else letter(c) for c in text]
    if len(tiles)>18:raise ValueError('Weapon label exceeds the HUD')
    left=(18-len(tiles))//2
    return bytes(left)+bytes(tiles)+bytes(18-left-len(tiles))


@lru_cache(1)
def art():
    src=source();w=src.win((1,4,5));graphics=src.win(BANKS_14)
    v=bytearray(16384)
    if w.raw(0x4fb9,5)!=bytes.fromhex('cd9141dd21'):
        raise ValueError('RC-764 HUD graphic loader')
    src.graphics_list(v,graphics,w.word(0x4fbe))
    # Preserve the role of both source inks on each scanline. The footer
    # shares the live NES field palette, so its four ranks are fixed.
    role=(0,0,1,1,1,1,1,2,2,2,3,3,1,2,3,3)
    def ppu(pixels):
        return bytes(sum((color>>plane&1)<<(7-x) for x,color in enumerate(row))
                     for plane in (0,1) for row in pixels)
    forms=[]
    for tile in range(0x38,0x40):
        rows=[]
        for y in range(8):
            p=v[0x3000+8*tile+y];c=v[0x1000+8*tile+y]
            rows.append([role[c>>4 if p&(128>>x) else c&15] for x in range(8)])
        forms.append(ppu(rows))
    table=w.word(0x4f6f);size=w(0x4f75)
    if size!=72 or table!=0x646c:raise ValueError('RC-764 weapon label table')
    labels=[]
    for k in range(36):
        raw=graphics.raw(graphics.word(table+2*k),size)
        label=[]
        for off in range(0,size,8):
            label.append(ppu([[(3 if y==0 else 2) if raw[off+y]&(128>>x) else 0
                               for x in range(8)] for y in range(8)]))
        labels.append(label)
    return forms,labels


def lettering(label):
    # The source packs letters at variable x positions. Isolate their
    # painted columns so all 36 names can share the original letter shapes.
    def lit(x,y):
        tile=label[x//8]
        return (tile[8+y]>>(7-x%8))&1
    strokes=[]
    for occupied,group in groupby(range(72),key=lambda x:any(lit(x,y) for y in range(1,8))):
        xs=list(group)
        if not occupied:continue
        # The L and T in MULTIPLE touch across two different scanlines.
        # Find the vertical edge with no horizontal ink crossing it.
        if len(xs)>8:
            edges=[v for v in range(1,len(xs)) if v<=8 and len(xs)-v<=8]
            cut=min(edges,key=lambda i:(sum(lit(xs[i-1],y)*lit(xs[i],y) for y in range(1,8)),abs(len(xs)-2*i)))
            runs=(xs[:cut],xs[cut:])
        else:runs=(xs,)
        for run in runs:
            inset=(8-len(run))//2
            bits=bytes([0]+[sum(lit(x,y)<<(7-inset-j) for j,x in enumerate(run)) for y in range(1,8)])
            strokes.append((run[0],len(run),bytes(8)+bits))
    return strokes


def pack(atlas,storage,db,font_page):
    forms,labels=art()
    # A single fixed $0000 window contains every gauge and blank name 0.
    # The other three registers change together with the weapon label.
    from gofer_workshop import components, workshop
    part_tiles={t for _,_,grid,_,_ in components().values() for row in grid for t in row if any(t)}
    need=set(forms)|part_tiles
    options=[]
    for p,row in enumerate(atlas.pages):
        if any(row[0]) or 0 in atlas.free[p]:continue
        fixed={pattern for k,pattern in enumerate(row) if k not in atlas.free[p]}
        missing=len(need-fixed)
        if missing<=len(atlas.free[p]):options.append((missing,len(atlas.free[p])-missing,p))
    if not options:raise ValueError('RC-764 footer CHR')
    _,_,page=min(options)
    mapping={pattern:i for i,pattern in enumerate(atlas.pages[page]) if i not in atlas.free[page]}
    for pattern in [*forms,*sorted(part_tiles)]:
        if pattern in mapping:continue
        k=min(atlas.free[page]);atlas.free[page].remove(k)
        atlas.pages[page][k]=pattern;mapping[pattern]=k
        ptr=page*1024+16*k;atlas.cart[ptr:ptr+16]=pattern
    # The panel spells the 36 names in the Gradius II letters of its own page,
    # with the stroke count of each original nameplate as the check.
    descriptors=[name_tiles(k) for k in range(len(labels))]
    for k,label in enumerate(labels):
        if len(lettering(label))!=len(N3_NAMES[k].replace(' ','')):
            raise ValueError(('RC-764 nameplate text',k,N3_NAMES[k]))
    panel=len(atlas.cart)//1024
    atlas.cart.extend(n3_panel_page())
    atlas.pages.append([bytes(atlas.cart[1024*panel+16*t:1024*panel+16*t+16]) for t in range(64)])
    atlas.free.append(set())
    regs=[page,page,panel]
    # An all-blank page: the rows below a boss room use it (lat_irq).
    blank=len(atlas.cart)//1024
    atlas.cart.extend(bytes(1024))
    atlas.pages.append([bytes(16)]*64)
    atlas.free.append(set())
    bank,base=storage.intern(b''.join(descriptors))
    w=source().win((1,4,5))
    out=f'GOFER_HUD_PAGE = {page}\nGOFER_LABEL_BANK = {bank}\nGOFER_LABEL_PTR = {base}\n'
    out+=db('gofer_hud_deck',[blank,blank,blank,panel])
    out+=f'BLANK_PAGE = {blank}\n'
    out+=db('gofer_button_names',[mapping[t] for t in forms])
    caps=w.raw(w.word(0x94cc)+1,64)
    names=bytearray()
    for hull in range(4):
        menu=w.word(w.word(0x95d0)+2*hull)
        for slot in range(8):
            if slot==7:names.extend((w(0x95f2),w(0x95f6),0,0));continue
            limit=max(caps[slot::8])
            p=w.word(menu+2*(slot+1));n=min(4,limit)
            # SPEED UP has seven levels and uses all seven name IDs.
            if slot==0:names.extend(w.raw(p,4));continue
            names.extend(w.raw(p,n)+bytes(4-n))
    bank2,p2=storage.intern(names)
    out+=f'GOFER_NAME_BANK = {bank2}\nGOFER_NAME_PTR = {p2}\n'
    from chapter_menu import encode
    screens=(('SELECT EQUIPMENT',('MISSILE       LASER', 'PHOTON        LASER',
                                    'NAPALM       RIPPLE','2WAY         RIPPLE')),
             ('SELECT SHIELD',('SHIELD','FORCE FIELD')),
             ('SELECT MULTIPLE',('SHADOW','FIXED','ROLLING')))
    records=[]
    for title,items in screens:
        rows=[(4,(32-len(title))//2,title)]
        rows.extend((11+2*i,7,text) for i,text in enumerate(items))
        rows.append((24,4,'A OR START OK    B BACK'))
        data=bytearray([0]*4+[0,len(rows)])
        for row,col,line in rows:
            addr=0x2000+32*row+col
            data.extend((addr>>8,addr&255,len(line)));data.extend(encode(line))
        data[:4]=bytes([font_page])*4
        records.append(storage.intern(bytes(data)))
    for i,tag in enumerate(('bank','lo','hi')):
        out+=db('gofer_choose_'+tag,[(p[0],p[1]&255,p[1]>>8)[i] for p in records])
    out+=db('gofer_gear_caps',caps)
    out+=db('gofer_missile_ids',w.raw(w.word(0x9383)+1,12))
    out+=db('gofer_laser_ids',w.raw(w.word(0x9444)+1,12))
    out+=db('gofer_extra_ids',w.raw(w.word(0x9412)+1,2))
    out+=db('gofer_shield_hp',(w(0x949d),w(0x94a1)))
    out+=db('gofer_orbit',w.raw(w.word(0x861d),32))
    out+=db('gofer_fixed_offsets',w.raw(w.word(0x867c)+2,4))
    out+=f'GOFER_SHOT_SPEED = {w(0x88bb)}\nGOFER_DOUBLE_SPEED = {w(0x892d)}\n'
    out+=f'GOFER_LASER_GROW = {w(0x8a57)}\nGOFER_LASER_LIFE = {w(0x89b6)}\n'
    service=workshop(storage,[page,*regs],[mapping[t] for t in forms],descriptors,mapping,font_page)
    out+=f'GOFER_SERVICE_BANK = {service[0]}\nGOFER_SERVICE_DIR = {service[1]}\n'
    return out,(bank,base),(bank2,p2),service
