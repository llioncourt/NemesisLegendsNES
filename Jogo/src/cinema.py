"""Compile original story cuts to native CHR, nametables and a timed NES cue sheet."""
from functools import lru_cache
from hashlib import sha256
import struct

import numpy as np
from PIL import Image

from assets import encode_background
from cinema_art import StoryROM
from flight_briefing import pack_panel


class PatternPages:
    """Allocate only explicitly unused slots. Existing pictures can be read from any page."""
    def __init__(self,cart,spares):
        self.cart=cart
        self.pages=[];self.free=[]
        for i in range(len(cart)//1024):
            self.pages.append([bytes(cart[1024*i+16*t:1024*i+16*t+16]) for t in range(64)])
            self.free.append(set())
        for p,first,stop in spares:
            for n in range(first,stop):
                if any(self.pages[p][n]):raise ValueError(("Reserved story CHR is occupied",p,n))
                self.free[p].add(n)
        self.original=len(cart)//1024

    def assign(self,patterns,limit=4):
        need=set(patterns)
        available=[{pat for i,pat in enumerate(row) if i not in self.free[p]} & need
                   for p,row in enumerate(self.pages)]
        useful=[p for p in range(len(self.pages)) if self.free[p] or available[p]-{bytes(16)}]
        # A small beam keeps alternatives for the NES's four independent 1 KiB registers.
        states=[((),set(),0)]
        best=None
        for _ in range(limit):
            candidates={}
            for chosen,found,nfree in states:
                for p in useful:
                    if p in chosen:continue
                    key=tuple(sorted((*chosen,p)))
                    if key in candidates:continue
                    covered=found|available[p];free=nfree+len(self.free[p])
                    rank=(max(0,len(need-covered)-free),-len(covered),-free,key)
                    candidates[key]=(rank,key,covered,free)
                    if rank[0]==0:
                        quality=(len(need-covered),len(key),free-len(need-covered),key)
                        if best is None or quality<best[0]:best=(quality,key)
            states=[(k,c,f) for _,k,c,f in sorted(candidates.values())[:32]]
        if best is None:
            if len(self.pages)<256:
                self.pages.append([bytes(16)]*64);self.free.append(set(range(1,64)))
                self.cart.extend(bytes(1024))
                return self.assign(patterns,limit)
            return None
        banks=list(best[1])
        indices={}
        for reg,p in enumerate(banks):
            for i,pat in enumerate(self.pages[p]):
                if i not in self.free[p]:indices.setdefault(pat,reg*64+i)
        for pat in patterns:
            if pat in indices:continue
            reg=next(i for i,p in enumerate(banks) if self.free[p])
            p=banks[reg];slot=min(self.free[p]);self.free[p].remove(slot)
            self.pages[p][slot]=pat
            offset=1024*p+16*slot;self.cart[offset:offset+16]=pat
            indices[pat]=64*reg+slot
        return (banks+[banks[0]]*limit)[:limit],indices


def title_spares(meta, reference):
    # All 13 V5 title nametables share the IRQ's eight raster splits.
    # Protect the neighboring character rows on either side of each split.
    active=set()
    for state in meta['states']:
        names=state['nt']
        assert len(names)==960
        for band in meta['bands']:
            begin=max(0,band['start']//8-1)*32
            end=min(30,band['end']//8+1)*32
            active.update((band['banks'][v//64],v%64) for v in names[begin:end])
    return [(page,i,i+1) for page in range(meta['sprite_page']) for i in range(1,64)
            if (page,i) not in active]


def compile_cinema(chrrom,storage,db,spares,requests,logo_patterns):
    src=StoryROM()
    atlas=PatternPages(chrrom,spares)
    # The destruction sequence needs nearly four whole pattern windows at
    # once. Allocate that deck before assigning the shorter subtitle shots.
    from planet_six import dissolution,cinematic_panels
    crystal=dissolution()
    crystal_frames=cinematic_panels(crystal)
    crystal_set=list(dict.fromkeys(tile for tiles,_,_,_ in crystal_frames for tile in tiles))
    if atlas.assign(crystal_set) is None:raise ValueError("Crystal sequence CHR deck")
    logo=atlas.assign(logo_patterns,limit=3)
    if logo is None:raise ValueError("Silicon Forge logo cannot fit its three CHR windows")
    states=[];groups=[];names={};expected=[];pixels=[]
    group_of=[];patches=[];scripts={};dedup={}
    def store(blob):
        if blob not in dedup:dedup[blob]=storage.intern(blob)
        return dedup[blob]
    def panel(image):
        surface=Image.new('RGB',(256,240))
        surface.paste(image,(0,32 if image.height in (176,184) else 24))
        grid,attr,sheet,pal=encode_background(surface)
        g=np.zeros((16,16),np.uint8);g[:15]=attr
        attrs=(g[::2,::2]+4*g[::2,1::2]+16*g[1::2,::2]+64*g[1::2,1::2]).tobytes()
        tiles=[sheet[16*i:16*i+16] for i in range(int(grid.max())+1)]
        return tiles,grid,attrs,pal
    def assign(tag,panels,overlay):
        pats=list(dict.fromkeys(p for tiles,_,_,_ in panels for p in tiles))
        half=len(panels)//2
        if tag=='weapon_meter' and len(panels)>2:half=max(2,half&~1)
        placement=atlas.assign(pats) if len(pats)<=256 else None
        if placement is None:
            if len(panels)<2:raise ValueError(("CHR windows for story",tag,len(pats)))
            assign(tag,panels[:half],overlay);assign(tag,panels[half:],overlay);return
        regs,lookup=placement
        screens=[]
        for tiles,grid,attrs,pal in panels:
            mapped=np.array([lookup[t] for t in tiles],np.uint8)[grid]
            screens.append(mapped.tobytes()+attrs+pal)
        variable=[i for i in range(1024) if any(s[i]!=screens[0][i] for s in screens[1:])]
        if len(variable)>220:
            assign(tag,panels[:half],overlay);assign(tag,panels[half:],overlay);return
        group=len(groups);base=len(states)
        groups.append((base,regs,store(pack_panel(screens[0])),overlay,len(variable)))
        # One shared address list per shot. Each pose supplies only its new tile values.
        addresses=b''.join(bytes([0x20+i//256,i&255]) for i in variable)
        loc=store(bytes([len(variable)])+addresses)
        for screen,(tiles,grid,_,_) in zip(screens,panels):
            states.append(tag);group_of.append(group)
            patches.append((loc,store(screen[1024:]+bytes(screen[i] for i in variable))))
            expected.append((screen,regs))
            pixels.append(sha256(b''.join(tiles[i] for i in grid.flat)).digest())
    def add(tag,images,overlay=0):
        names[tag]=len(states)
        assign(tag,[panel(im) for im in images],overlay)
        return names[tag]
    def cue(frame,duration,alt=None,mask=0,threshold=0):
        assert 0<duration<65536
        return struct.pack('<BBBBH',frame,frame if alt is None else alt,mask,threshold,duration)
    def script(name,seq):
        scripts[name]=b''.join(seq)+bytes([255])
    def w(bank,at):return src.word(bank,at)
    def b(bank,at):return src.block(bank,at,1)[0]
    start=add('pilot',src.pilot_frames(),3)
    dark=add('pilot_wait',[Image.new('RGB',(256,192))])
    seq=[cue(dark,b(0,0x5787))]+[cue(start+i,8) for i in range(7)]+[cue(start+7,60,start+8,3,2),
         cue(start+9,4),cue(start+10,4),cue(start+11,48),cue(start+12,15,start+13,15,8)]
    seq.append(cue(dark,music_duration(0x3e)-sum(int.from_bytes(c[4:],'little') for c in seq)))
    script('pilot',seq)
    images=src.captures()
    cap=add('capture',images[:12],1)
    meter=add('weapon_meter',[pose for pair in zip(images[12:31],images[31:]) for pose in pair],1)
    meter_pairs=[(meter+2*i,meter+2*i+1) for i in range(19)]
    anim=src.block(1,0x7565,4)
    pre=[cue(cap,1),*[cue(cap+1+i,10) for i in range(4)],
         cue(cap+5,60,cap+6,3,2),*[cue(cap+5+i,4) for i in anim],
         cue(cap+6,30),cue(cap+10,30)]
    for n in range(3):
        result=[cue(cap+11,30)] if n==0 else [cue(240,60)]
        if n==2:result += [cue(245,30),cue(241,60)]
        script('capture'+str(n),pre+result+[cue(242,45)])
    # Two warnings blink independently on the same screen in the international version.
    alert=add('alert_en',[src.message('alert',[(14,addr) for bit,addr in enumerate((0x94c4,0x94d1)) if n&(1<<bit)]) for n in range(4)])
    score_ticks=music_duration(0x40)
    script('return_en',[cue(243,score_ticks)])
    hang=add('end_en',[src.message('hangar',[(10,0xbc23)])],2)
    peace=add('peace_en',[src.message('',[(10,0xbd1a)])])
    hold=w(10,0xbbd1);end_time=w(10,0xbb70)
    script('ending_en',[cue(hang,hold),cue(244,32),cue(peace,end_time-hold-32)])
    # Japanese prologue has three panels that are skipped by the international branch.
    deadlines=[w(10,at+1) for at in (0xa045,0xa0b9,0xa0fa,0xa16b,0xa1a8,0xa1e8,0xa2cd,0xa3ff,0xa45a,0xa52e,0xa54c,0xa598,0xa627)]
    jp=[]
    for i,deadline in enumerate(deadlines):
        ims=src.japanese_intro(i)
        p=add('intro_jp_'+str(i),ims,{4:2,11:2}.get(i,0))
        duration=deadline-(deadlines[i-1] if i else 0)
        if i==2:jp += [cue(p,8),cue(p+1,duration-8,p+2,15,8)]
        elif i==5:jp.append(cue(p,duration,p+1,15,8))
        elif i in (7,8,9,10,12) and len(ims)>1:
            jp += [cue(p+j,8) for j in range(len(ims)-1)]+[cue(p+len(ims)-1,duration-8*(len(ims)-1))]
        else:jp.append(cue(p,duration))
    script('intro_jp',jp)
    # Bank 14 tables contain zero sentinels between pages; those really clear the subtitles.
    def lines(table,n):
        return [ptr if b(14,ptr) else 0 for ptr in (w(14,table+2*i) for i in range(n))]
    logs=lines(0x9222,5);ins=lines(0x9281,6)
    pages=add('jp_transmission',src.subtitles('alert',logs))
    jp=[cue(pages+i,(300 if ptr else 1) if i!=4 else 60) for i,ptr in enumerate(logs)]
    alerts=src.subtitles('alert',ins,warning=True)
    for i,ptr in enumerate(ins):
        k=add('jp_warning_'+str(i),alerts[2*i:2*i+2])
        jp.append(cue(k,1 if not ptr else 120 if i==5 else 300,k+1,15,8))
    for j,ptr in enumerate((0x9317,0x9361)):
        v=src.font.copy();src.route(v);src.text(v,14,ptr)
        ims=[]
        for last in (range(14,31) if j==0 else (30,)):
            q=v.copy();src.chart_marks(q,14,last,True);ims.append(src.screen(q))
        q=v.copy();src.chart_marks(q,14,30,False);ims.append(src.screen(q))
        k=add('jp_return_chart_'+str(j),ims)
        jp.extend(cue(k+i,8) for i in range(len(ims)-2))
        jp.append(cue(k+len(ims)-2,(1740 if j==0 else 1680)-8*(len(ims)-2),k+len(ims)-1,31,16))
    script('return_jp',jp)
    seq=[]
    captions=lines(0x93b4,7)
    for first,stop,art in ((0,2,'face'),(2,4,'alert'),(4,5,'face'),(5,6,'alert'),(6,7,'face')):
        for i,im in enumerate(src.subtitles(art,captions[first:stop]),first):
            k=add('jp_epilogue_'+str(i),[im])
            seq.append(cue(k,540 if i==6 else (480 if captions[i] else 1)))
    k=add('jp_hangar',[src.message('hangar',[(14,0x950f)])],2)
    k2=add('jp_peace',[src.message('',[(10,0xbc85)])])
    seq.extend((cue(k,hold),cue(244,32),cue(k2,end_time-sum(struct.unpack('<H',c[4:])[0] for c in seq)-hold-32)))
    script('ending_jp',seq)
    last=add('afterword',src.afterword())
    script('afterword',[cue(dark,b(0,0x595d)),cue(last,w(0,0x59b3)),cue(last+2,256)])
    first=names['crystal_field']=len(states)
    assign('crystal_field',crystal_frames,0)
    script('crystal',[cue(first+i,t) for i,(_,t) in enumerate(crystal)])
    from latis_cards import Orders
    orders=Orders()
    period,up,down,hold=orders.brightness()
    opening=[]
    for number,characters in enumerate(orders.opening()):
        inks=list(dict.fromkeys(c>>4 for c in up+down if c>>4))
        first=add('latis_heading_'+str(number),[orders.picture(characters,ink) for ink in inks])
        by_ink={0:dark,**{ink:first+i for i,ink in enumerate(inks)}}
        opening.append(cue(dark,period))
        for level in up[1:]:
            opening.append(cue(by_ink[level>>4],period+(period+hold if level==up[-1] else 0)))
        for level in down[1:]:
            opening.append(cue(by_ink[level>>4],period+(1 if level==down[-1] else 0)))
    script('latis_opening',opening)
    cards=[(i,False) for i in range(1,8)]+[(i,True) for i in (3,4,5)]
    first=add('latis_orders',[orders.picture(orders.card(stage,jp)) for stage,jp in cards])
    for i,(stage,jp) in enumerate(cards):
        script(f'latis_{stage}'+('_jp' if jp else ''),[cue(first+i,orders.hold)])
    if len(states)>=240:raise ValueError(("Too many story poses",len(states)))
    tables={}
    def pointers(key,pairs):
        tables[key+'_bank']=[v[0] for v in pairs];tables[key+'_lo']=[v[1]&255 for v in pairs]
        tables[key+'_hi']=[v[1]>>8 for v in pairs]
    tables['cin_group_of']=group_of
    for i in range(4):tables[f'cin_chr{i}']=[g[1][i] for g in groups]
    tables['cin_overlay']=[g[3] for g in groups]
    tables['cin_first_frame']=[g[0] for g in groups]
    tables['cin_variables']=[g[4] for g in groups]
    tables['cin_blank_tile']=[expected[g[0]][0][0] for g in groups]
    pointers('cin_base',[g[2] for g in groups])
    pointers('cin_cells',[patches[g[0]][0] for g in groups])
    pointers('cin_ink',[pair[1] for pair in patches])
    order=list(scripts)
    # Scripts stay in the flow bank, so a cue never straddles a PRG window.
    inc=''.join(db(k,v) for k,v in tables.items())
    for i,key in enumerate(order):
        inc+=f'CIN_{key.upper()} = {i}\n'+db('cin_seq_'+key,scripts[key])
    inc+=f'cin_afterword_end = cin_seq_afterword+{len(scripts["afterword"])-1}\n'
    for part,op in (('lo','<'),('hi','>')):
        inc+='cin_script_'+part+':\n db '+','.join(op+'cin_seq_'+key for key in order)+'\n'
    inc+=f'CIN_CAP = {cap}\nCIN_ALERT = {alert}\nCIN_QUICK = {w(2,0x9238)}\nCIN_SLOW = {w(2,0x9240)}\n'
    tracks=[0x3e,0x37,0x37,0x37,0x40,0x41,0x3f,0x40,0x41,None,0x38]
    tracks.extend([None]*(1+len(cards)))
    assert order[:11]==['pilot','capture0','capture1','capture2','return_en','ending_en','intro_jp','return_jp','ending_jp','afterword','crystal']
    inc+=db('cin_sound',[255 if n is None else requests.index(n) for n in tracks])
    inc+=f'CIN_THE_END = {last}\nCIN_EXTEND_WAIT = {b(0,0x59a5)}\n'
    inc+=db('cin_badge_dim',[d for d,_ in meter_pairs])+db('cin_badge_lit',[l for _,l in meter_pairs])
    inc+=f'CIN_ACQUIRE_TUNE = {requests.index(0x22)}\nCIN_EXIT_TUNE = {requests.index(0x3c)}\n'
    inc+=f'CIN_JP_SHIP = {names["intro_jp_4"]}\n'
    inc+=f'CIN_RADIO_JP = {names["jp_warning_0"]}\n'
    inc+=f'CIN_CORE_COL = {w(2,0x857f)}\nCIN_CORE_X = {b(2,0x858d)}\n'
    inc+=f'CIN_CENTER_X = {b(1,0x76fe)}\nCIN_CENTER_Y = {32+b(1,0x76ea)}\n'
    return inc,dict(msx=src.cart['sha256'],names=names,order=order,scripts=scripts,expected=expected,
                    pixels=pixels,meter_pairs=meter_pairs,frames=len(states),groups=len(groups),captures=list(src.block(1,0x77a8,7))),logo,atlas


@lru_cache(None)
def music_duration(request):
    import json
    from assets import BASE,cartridge,catalogue
    rows=catalogue(cartridge('MSX','gradius2')[0],'audio')
    score=next(a for a in rows if a['category']=='partituras' and int(a['id'].rsplit('-',1)[-1],16)==request)
    return max(c['ticks'] for c in json.loads((BASE/score['file']).read_bytes())['channels'])

