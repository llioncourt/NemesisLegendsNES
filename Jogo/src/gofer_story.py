"""RC-764 prologue illustrations, viewport placement and frame durations."""
from functools import lru_cache

import numpy as np
from asset_msx_screen import put_rect, render_screen, rle2
from extract_nemesis3_msx import BANKS_30, PAL
from gofer_fields import source


@lru_cache(1)
def illustrations():
    src=source()
    w=src.win(BANKS_30)
    def table(pc):
        if w(pc)!=0x21:raise ValueError(('RC-764 story selector',hex(pc)))
        return w.word(pc+1)
    graphics,names,bounds,timing=(table(a) for a in (0x8435,0x844d,0x8468,0x8479))
    if w(0x80f6)!=0xfe:raise ValueError('RC-764 story count')
    vram=bytearray(16384)
    frames=[]
    for n in range(1,w(0x80f7)):
        graph=w.word(graphics+2*n)
        tail=graph
        while w(tail):tail+=6
        src.graphics_list(vram,w,graph)
        src.copies(vram,w,tail+1,'chronicle')
        geom=bounds+4*n
        loc=w.word(geom)-0xca00
        h,wi=w(geom+2),w(geom+3)
        picture=w.word(names+2*n)
        cells=rle2(w,picture)
        if len(cells)!=h*wi or loc%32+wi>32 or loc//32+h>24:
            raise ValueError(('Original prologue viewport',n))
        name=bytearray(768)
        put_rect(name,32,loc,wi,h,cells)
        image=render_screen(vram,np.frombuffer(name,np.uint8),np.asarray(PAL,np.uint8))
        frames.append(dict(id=n,image=image,ticks=w.word(timing+2*n),viewport=(loc%32,loc//32,wi,h),
                           source_graphics=w.offset(graph),source_names=w.offset(picture)))
    return frames

@lru_cache(None)
def caption_rows(number):
    from extract_nemesis3_msx import BANKS_26
    w=source().win(BANKS_26)
    table=w.word(0x62b0)
    adr=w.word(table+2*number)
    root=next(i for i in range(number+1) if w.word(table+2*i)==adr)
    out=[]
    while True:
        loc=w.word(adr)-0xca00;flag=w(adr+2);adr+=3
        n=flag&31;codes=[]
        if not n or loc//32>=24 or loc%32+n>32:raise ValueError(('Caption row',number,loc))
        while len(codes)<n:
            if root<64:
                bits=w(adr);adr+=1
                for k in range(min(8,n-len(codes))):
                    codes.append(w(adr)+256*((bits>>(7-k))&1));adr+=1
            else:
                values=w.raw(adr,min(3,n-len(codes)));adr+=len(values)
                codes.extend(v&63 for v in values)
                if len(codes)<n:codes.append(sum((v>>6)<<(2*i) for i,v in enumerate(values)))
        out.append((loc,codes))
        if flag&128:return out


def ending_sequences():
    from extract_nemesis3_msx import BANKS_26
    w=source().win(BANKS_26)
    groups=[]
    for call in (0x847a,0x84b4,0x8517,0x85ac,0x86ae,0x86f0,0x8736,0x8768,0x87cf,0x8833,0x8945,0x897c):
        if w(call)!=0x21:raise ValueError(('RC-764 ending caption instruction',hex(call)))
        p=w.word(call+1);rows=[]
        while w(p)!=255:
            rows.append((w(p),w(p+1),w.word(p+2)))
            p+=4
        groups.append((call,rows))
    return groups


def ending_tunes():
    from extract_nemesis3_msx import BANKS_26
    scene=source().win(BANKS_26);fixed=source().win((1,2,3))
    sites=(0x843a,0x873c,0x87f0,0x8972)
    tunes=[]
    for pc in sites:
        addr=scene.word(pc+1)
        if scene(pc)!=0xcd or fixed(addr)!=0x3e:raise ValueError(('RC-764 film conductor',hex(pc)))
        tunes.append(fixed(addr+1))
    return [tunes[0]]*6+[tunes[1]]*3+[tunes[2],fixed(0x57eb),tunes[3]]


def caption_cart(atlas,storage,db,additional=()):
    from extract_nemesis3_msx import BANKS_20
    import struct
    src=source();font=src.win(BANKS_20);base=src.win((1,2,3)).word(0x4f10)
    groups=ending_sequences()
    ids=sorted({c for _,entries in groups for ja,en,_ in entries for c in (ja,en)}|set(additional))
    def pattern(glyph):
        return font.raw(base+8*glyph,8)+bytes(8)
    def far(blob):return struct.pack('<BH',*storage.add(blob))
    records={}
    pool=sorted({pattern(c) for n in ids for _,g in caption_rows(n) for c in g}|{pattern(0)})
    global_font=atlas.assign(pool)
    # Start with a wide character working set so shared glyphs stay in the
    # same physical mapper windows when following short lines in either cut.
    for i in sorted(ids,key=lambda n:-len({c for _,g in caption_rows(n) for c in g})):
        rows=caption_rows(i)
        unique=sorted({0,*[c for _,g in rows for c in g]})
        native=global_font or atlas.assign([pattern(c) for c in unique])
        if native is None:raise ValueError(('RC-764 caption glyph allocation',i,len(unique),sum(map(len,atlas.free))))
        regs,lut=native
        block=bytearray(regs)+bytes([lut[pattern(0)],len(rows)])
        for loc,glyphs in rows:
            addr=0x2000+64+loc
            block.extend((addr>>8,addr&255,len(glyphs)))
            block.extend(lut[pattern(c)] for c in glyphs)
        records[i]=far(bytes(block))
    refs=far(b''.join(records[i] for i in ids))
    out=f'GOFER_CAP_BANK = {refs[0]}\nGOFER_CAP_DIR = {int.from_bytes(refs[1:],"little")}\n'
    show=[]
    for which in (0,1):
        packet=bytearray()
        for (call,entries),tune in zip(groups,ending_tunes(),strict=True):
            for ja,en,ticks in entries:
                packet.extend(struct.pack('<BBHB',ids.index((ja,en)[which]),int(call in (0x87cf,0x8833)),ticks,tune))
        show.append(far(bytes(packet)+b'\xff'))
    for i,n in enumerate(('bank','lo','hi')):out+=db('gofer_end_'+n,[r[i] for r in show])
    return out,ids,tuple(struct.unpack('<BH',refs))
