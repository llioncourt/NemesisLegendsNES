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


@lru_cache(None)
def caption_pattern(glyph):
    from extract_nemesis3_msx import BANKS_20
    src=source();base=src.win((1,2,3)).word(0x4f10)
    return src.win(BANKS_20).raw(base+8*glyph,8)+bytes(8)


def allocate_captions(atlas, ids):
    decks={}
    pool=sorted({caption_pattern(c) for n in ids for _,g in caption_rows(n) for c in g}|{caption_pattern(0)})
    global_font=atlas.assign(pool) if len(pool)<=256 else None
    for i in sorted(sorted(ids),key=lambda n:-len({c for _,g in caption_rows(n) for c in g})):
        unique=sorted({0,*[c for _,g in caption_rows(i) for c in g]})
        native=global_font or atlas.assign([caption_pattern(c) for c in unique])
        if native is None:raise ValueError(('RC-764 caption glyph allocation',i,len(unique),sum(map(len,atlas.free))))
        decks[i]=native
    return decks


def main_caption_decks(atlas):
    opening,computer=cut_sequences()
    ids={c for _,entries in ending_sequences() for ja,en,_ in entries for c in (ja,en)}
    ids.update(c for rows in opening+computer[:4] for ja,en,_ in rows for c in (ja,en))
    return allocate_captions(atlas,ids)


def caption_cart(atlas,storage,db,additional,placement):
    import struct
    groups=ending_sequences()
    ids=sorted(set(placement)|set(additional))
    placement.update(allocate_captions(atlas,set(ids)-set(placement)))
    def far(blob):return struct.pack('<BH',*storage.intern(blob))
    records={}
    for i in ids:
        rows=caption_rows(i)
        regs,lut=placement[i]
        block=bytearray(regs)+bytes([lut[caption_pattern(0)],len(rows)])
        for loc,glyphs in rows:
            addr=0x2000+64+loc
            block.extend((addr>>8,addr&255,len(glyphs)))
            block.extend(lut[caption_pattern(c)] for c in glyphs)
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

@lru_cache(None)
def cut_sequences():
    from extract_nemesis3_msx import BANKS_26
    src=source();w=src.win(BANKS_26)
    def list_at(p):
        entries=[]
        while w(p)!=255:
            entries.append((w(p),w(p+1),w.word(p+2)));p+=4
        return entries
    def branch(pc):
        if w(pc)!=0x21 or w.raw(pc+3,3)!=bytes.fromhex('cd2a61'):
            raise ValueError(('RC-764 narrative dispatch',hex(pc)))
        return list_at(w.word(pc+1))
    if w(0x6114)!=0x21:raise ValueError('RC-764 introduction')
    table=w.word(0x6115)
    opening=[list_at(w.word(table+2*n)) for n in range(7)]
    computer=[branch(0x819f),branch(0x83a9),branch(0x7f2f)+branch(0x7f43),branch(0x7f28)+branch(0x7fae)]
    if w.raw(0x7da2,3)!=bytes.fromhex('d60821') or w.raw(0x7da7,6)!=bytes.fromhex('cd5a4acd2a61'):
        raise ValueError('RC-764 map-room message selection')
    table=w.word(0x7da5)
    marks=[list_at(w.word(table+2*i)) for i in range(3)]
    # The board explains the three-map mission only on finding the first
    # fragment. The next two rooms identify the specific fragment alone.
    computer+=marks+[m+branch(0x7dce) for m in marks]
    computer.extend((branch(0x80e8),branch(0x8098)))
    return opening,computer


def extra_captions():
    opening,computer=cut_sequences()
    return {n for cut in opening+computer for ja,en,_ in cut for n in (ja,en)}


def narrative_cues(storage,db,ids,picture_start):
    import struct
    opening,computer=cut_sequences()
    programs=[]
    for chapter in range(1+len(computer)):
        for language in range(2):
            cues=bytearray()
            def group(rows,tune):
                for ja,en,ticks in rows:
                    cues.extend(struct.pack('<BBHB',ids.index((ja,en)[language]),0,ticks,tune))
            if chapter==0:
                group(opening[0],0x4a)
                for i,fr in enumerate(illustrations()):
                    cues.extend(struct.pack('<BBHB',picture_start+i,128,fr['ticks'],0x3e))
                for rows in opening[1:]:group(rows,0x3e)
            else:group(computer[chapter-1],0x3f)
            p,a=storage.intern(bytes(cues)+b'\xff');programs.append((p,a&255,a>>8))
    out=''
    for j,n in enumerate(('bank','lo','hi')):out+=db('gofer_cut_'+n,[r[j] for r in programs])
    return out


def opening_pictures(atlas,storage):
    from flight_briefing import pack_panel
    from gofer_tiles import NativePictures
    from assets import encode_background
    import struct
    ink=NativePictures(atlas);cache={};entries=[];proof=[]
    def far(s):
        if s not in cache:cache[s]=struct.pack('<BH',*storage.intern(s))
        return cache[s]
    frames=illustrations()
    reserve=sum(map(len,atlas.free))//(len(frames)+7)
    for frame in frames:
        im=frame['image'];grid,attrs,sheet,pal=encode_background(im,max_tiles=None)
        decks=[];dest=np.zeros((30,32),np.uint8);touch=0
        occupied=[i for i in range(8) if np.any(grid[3*i:3*i+3])]
        for band in range(8):
            sl=slice(3*band,3*band+3);rows=grid[sl]
            alloc=0
            if band in occupied:
                index=occupied.index(band)
                alloc=reserve//len(occupied)+(index<reserve%len(occupied))
            mapped,regs,delta=ink.band(rows,sheet,alloc)
            dest[2+3*band:5+3*band]=mapped;decks.extend(regs);touch+=delta
            if band in (0,7):
                black=next((i*64+j for i,p in enumerate(regs) for j,t in enumerate(atlas.pages[p])
                            if not any(t) and j not in atlas.free[p]),None)
                if black is None:raise ValueError(('RC-764 cinema backdrop',frame['id']))
                if band==0:dest[:2]=black
                else:dest[26:]=black
        flags=np.zeros((16,16),np.uint8);flags[1:13]=attrs
        attributes=(flags[::2,::2]+4*flags[::2,1::2]+16*flags[1::2,::2]+64*flags[1::2,1::2]).tobytes()
        screen=dest.tobytes()+attributes+pal
        entries.append(far(pack_panel(screen))+far(bytes(decks)))
        proof.append(dict(id=frame['id'],source_names=frame['source_names'],source_graphics=frame['source_graphics'],
                          ticks=frame['ticks'],viewport=frame['viewport'],changed_palette_indices=touch))
    return b''.join(entries),proof
