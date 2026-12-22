"""Reconstruct the planet selector and both Salamander endings from the selected ROM."""
from contextlib import contextmanager
from functools import lru_cache
import io
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from assets import BASE, cartridge, encode_background
from flight_briefing import pack_panel
from latis_cards import Orders


@contextmanager
def cartridge_tools(directory):
    path=BASE/'vendor'/directory/'tools'
    names={p.stem for p in path.glob('*.py')}
    old=sys.path[:]
    saved={k:sys.modules.pop(k) for k in names if k in sys.modules}
    try:
        sys.path.insert(0,str(path))
        yield
    finally:
        for k in names:sys.modules.pop(k,None)
        sys.modules.update(saved)
        sys.path[:]=old


class StoryArt:
    def __init__(self,row,raw):
        self.row=row
        self.raw=raw
        self.records={}

    def add(self,category,slug,title,material,source,*,role='',detail=None,**kwargs):
        result={'id':self.row['id']+'/'+category+'/'+slug,
                'details':detail or {},'source':source,'role':role}
        if isinstance(material,Image.Image):
            result['picture']=material.copy()
        else:result['data']=material
        self.records[category+'/'+slug]=result
        return result

    def finish(self):
        return self.records


@lru_cache(1)
def ending_art():
    from asset_salamander_msx_endings import run
    sink=StoryArt(*cartridge('MSX','salamander'))
    with cartridge_tools('msx-salamander'):
        run(sink)
    return sink.records


def radar(mask,selected,jp=False):
    src=Orders()
    v=bytearray(768)
    src.lines(v,10,src.operand(10,0x98a2,0x11))
    src.lines(v,10,src.operand(10,0x98d8 if jp else 0x98dd,0x11))
    src.lines(v,10,src.operand(10,0x990a if jp else 0x990f,0x11))
    src.lines(v,10,src.operand(10,0x9920,0x11))
    address=src.operand(10,0x9a6d if jp else 0x9a72,0x21)
    table=src.operand(10,0x9a8b if jp else 0x9a90,0x11)
    for stage in range(3,6):
        if not mask&(1<<(stage-3)):continue
        src.lines(v,10,src.word(10,table+2*(stage-3)),address)
        address+=64
    options=[i for i in range(3) if mask&(1<<i)]
    choice=options[selected]
    def rect(base,w,h,source):
        for j in range(h):
            i=base-0x3800+32*j
            v[i:i+w]=src.read(10,source+w*j,w)
    table=src.operand(10,0x9be5,0x11)
    rect(src.operand(10,0x9bee,0x21),3,3,src.word(10,table+2*choice))
    arrows=src.operand(10,0x9b20,0x11)
    v[src.word(10,arrows+2*selected)-0x3800]=src.read(10,0x9b28,1)[0]
    return src.picture(v)


def story_screens():
    book=ending_art()
    def img(slug):
        item=book['cenas/'+slug];pic=item['picture'].convert('RGB')
        if pic.size==(256,192):return pic
        frame=Image.new('RGB',(256,192));frame.paste(pic,tuple(item['details']['origin']))
        return frame
    scenes={}
    for jp in (False,True):
        for mask in (3,5,6,7):
            for index in range(mask.bit_count()):
                scenes[f'radar{int(jp)}_{mask}_{index}']=radar(mask,index,jp)
    scenes['s_ship']=img('finais-nave')
    for suffix in ('en','ja'):
        for n in (0,1,5):scenes[f's_card{n}_{suffix}']=img(f'final-cartela-{n:02x}-{suffix}')
        for n in range(13,22):
            for key,entry in book.items():
                if not key.startswith(f'legendas/final-{n:02x}-{suffix}'):continue
                if n==13:base=img('finais-nave')
                elif n in (14,15):base=img('final-impacto-na-nave')
                elif n==16:base=img('final-retrato-revelacao-0')
                elif n in (18,19):base=img(f'final-cartela-{5 if n==18 else 0:02x}-{suffix}')
                elif n==20:base=img('final-janelas-duas' if '95b5' in key else 'final-janelas-segunda' if '959a' in key else 'final-janelas-primeira')
                elif n==21:base=img('final-painel-revelacao-8')
                else:base=Image.new('RGB',(256,192))
                base.paste(entry['picture'],(0,128))
                scenes['s_'+key.split('/')[-1].replace('-','_')]=base
    for label in ('primeira','segunda','duas'):
        scenes['s_pilots_'+label]=img('final-janelas-'+label)
    # The source restores the same scanline of every tile in each step.
    # Store the endpoints once and validate all 18 poses against the native
    # raster shutter driven by the NES scanline IRQ.
    for key,label in (('panel','painel'),('portrait','retrato')):
        final=img(f'final-{label}-revelacao-8')
        pixels=np.asarray(final)
        for lines in range(9):
            visible=(np.arange(192)%8<lines)[:,None,None]
            if not np.array_equal(np.where(visible,pixels,0),img(f'final-{label}-revelacao-{lines}')):
                raise ValueError(('Mixed or displaced source reveal',label,lines))
        scenes['s_'+key]=final
    for key in book:
        if key.startswith('cenas/final-traco-'):
            scenes['s_beam'+key.rsplit('-',1)[-1]]=book[key]['picture']
    scenes['s_hit']=img('final-impacto-na-nave')
    scenes['s_end']=img('final-the-end')
    return scenes


def film_cart(atlas,storage,db,scenes):
    # A separate set of four physical pages per 24-line band. Small art can
    # borrow fragmented CHR space without changing any tiles in a live window.
    pages=[];clips=[];material={};tables={};proof=[];placement_for={}
    for name,picture in scenes.items():
        im=picture.convert('RGB')
        if im.size!=(256,192):raise ValueError((name,im.size))
        grid,attributes,sheet,pal=encode_background(im)
        mapped=np.zeros((30,32),np.uint8)
        banks=[]
        for band in range(8):
            sl=grid[3*band:3*band+3];ids=sorted(set(map(int,sl.flat))|{0})
            tile=[sheet[16*i:16*(i+1)] for i in ids]
            key=tuple(tile)
            if key not in placement_for:placement_for[key]=atlas.assign(tile)
            placement=placement_for[key]
            if placement is None:raise ValueError(('Narrative CHR band',name,band,len(ids)))
            regs,lut=placement
            banks.extend(regs)
            names=np.zeros(256,np.uint8)
            for i,t in zip(ids,tile):names[i]=lut[t]
            mapped[band*3+3:band*3+6]=names[sl]
            if band==0:mapped[:3]=names[0]
            if band==7:mapped[27:]=names[0]
        # Position native Y=0 on an even attribute quadrant. The first two
        # margins are black; keep this convention in the raster sequencer.
        dest=np.zeros((30,32),np.uint8)
        dest[:2]=mapped[0];dest[2:26]=mapped[3:27];dest[26:]=mapped[29]
        attrs=np.zeros((16,16),np.uint8);attrs[1:13]=attributes
        packed=(attrs[::2,::2]+4*attrs[::2,1::2]+16*attrs[1::2,::2]+64*attrs[1::2,1::2]).tobytes()
        screen=dest.tobytes()+packed+pal
        blob=pack_panel(screen)
        if blob not in material:material[blob]=storage.intern(blob)
        page_key=bytes(banks)
        if page_key not in tables:tables[page_key]=storage.intern(page_key)
        bank,ptr=material[blob];pb,pp=tables[page_key]
        pages.append((bank,ptr&255,ptr>>8,pb,pp&255,pp>>8))
        clips.append(name)
        proof.append((screen,[banks[i:i+4] for i in range(0,32,4)],im))
    binary=bytearray(v for row in pages for v in row)
    text=''.join(f'LAT_PIC_{key.upper()} = {i}\n' for i,key in enumerate(clips))
    return text,clips,proof,bytes(binary)


def film_cues(names,storage,db):
    import struct
    src=Orders()
    def ticks(pc):return src.operand(10,pc,0x21)
    def triple(key,values):
        return ''.join(db(key+'_'+tag,[v[j] for v in values]) for j,tag in enumerate(('bank','lo','hi')))
    def save(b):
        bank,ptr=storage.intern(bytes(b));return bank,ptr&255,ptr>>8
    programs=[]
    for good in (False,True):
        for jp in (False,True):
            lang='ja' if jp else 'en'
            program=bytearray()
            def cue(name,duration,lines=8):
                if duration<1:raise ValueError((name,duration))
                program.extend(struct.pack('<BBH',names.index(name),lines,duration))
            def caption(n,duration):
                prefix=f's_final_{n:02x}_{lang}_'
                variants=[q for q in names if q.startswith(prefix)]
                # Three source inserts are selected by pilot 1, pilot 2, or both.
                # Encode the alternatives as cues with a runtime audience mask.
                if any('nome_' in q for q in variants):
                    for j,suffix in enumerate(('95ab','959a','95b5')):
                        parts=[q for q in variants if suffix in q]
                        for i,q in enumerate(parts):
                            cue(q,duration*(i+1)//len(parts)-duration*i//len(parts),16+j)
                else:
                    if not variants:raise ValueError((n,lang))
                    for i,q in enumerate(variants):cue(q,duration*(i+1)//len(variants)-duration*i//len(variants))
            def uncover(q,rate,duration):
                for line in range(8):cue(q,rate,line)
                cue(q,duration-8*rate,8)
            caption(13,ticks(0x9011));cue('s_ship',ticks(0x903c))
            if good:
                cue('s_card0_'+lang,ticks(0x905e)+ticks(0x906c))
                caption(19,ticks(0x9082))
                caption(20,ticks(0x90af)+ticks(0x90d3))
                uncover('s_panel',1,ticks(0x90ff))
                caption(21,ticks(0x911a))
            else:
                beam=[q for q in names if q.startswith('s_beam')]
                for q in beam[:-1]:cue(q,src.read(10,0x915e,1)[0]+1)
                cue(beam[-1],ticks(0x917d));cue('s_hit',ticks(0x9199))
                caption(14,ticks(0x91ad));caption(15,ticks(0x91c1))
                caption(16,ticks(0x91f3));uncover('s_portrait',src.read(10,0x920e,1)[0]+1,ticks(0x9204))
                # E35E gates the recovered warning and its two following cards.
                pos=len(program);caption(17,ticks(0x9225));cue('s_card5_'+lang,ticks(0x924b))
                caption(18,ticks(0x9269))
                for i in range(pos,len(program),4):program[i+1]=32
            cue('s_end',ticks(0x913a))
            programs.append(save(program+b'\xff'))
    result=triple('lat_story',programs)
    selectors=[]
    for jp in (0,1):
        for mask in range(8):
            for index in range(3):
                key=f'radar{jp}_{mask}_{index}'
                selectors.append(names.index(key) if key in names else 255)
    result+=db('lat_radar_screen',selectors)
    # All latches after the first are preloaded a full interrupt in advance,
    # as in the V5 title. Scanline-clock acknowledgements retain the divider.
    sched=[]
    for lines in range(9):
        points={40+24*j:[4*(j+1),None] for j in range(7)}
        if 0<lines<8:
            for y in range(16,208,8):
                points.setdefault(y,[255,None])[1]=0x1e
                points.setdefault(y+lines,[255,None])[1]=0x16
        elif lines!=8:
            points.setdefault(16,[255,None])[1]=0x16
        events=sorted(points)
        # lat_film_vblank enables the counter early on line 242. Raising
        # each interrupt one line ahead of its event leaves the handler's
        # latency to bring the CHR writes into that line's horizontal blank.
        delays=[256-(events[0]+19)]+[256-(b-a) for a,b in zip(events,events[1:])]+[0,0]
        if any(n<0 or n>255 for n in delays):raise ValueError('VRC7 film latch')
        payload=bytearray([len(events),*delays[:2]])
        mask=0x1e
        for i,y in enumerate(events):
            reg,change=points[y]
            if change is not None:mask=change
            payload.extend((delays[i+2],reg,mask))
        sched.append(save(payload))
    return result+triple('lat_shutter',sched)
