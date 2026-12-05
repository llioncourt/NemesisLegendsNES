"""RC-764 ending imagery and the mutually exclusive routes at p27:8786."""
from functools import lru_cache
import struct

import numpy as np
from PIL import Image
from asset_msx_screen import put_rect,render_screen,rle2
from extract_nemesis3_msx import BANKS_26,BANKS_29,PAL
from gofer_fields import source
from gofer_story import ending_sequences,ending_tunes

@lru_cache(1)
def plates():
    src=source();w=src.win(BANKS_29);c=src.win(BANKS_26)
    pal=np.asarray(PAL,np.uint8)
    def console():
        v=bytearray(0x4000);n=bytearray(768)
        src.graphics_list(v,c,c.word(0x73b1));src.copies(v,c,c.word(0x73b8),'ending console')
        for code,placement in ((0x7344,0x734d),(0x7359,0x7362)):
            tmp=bytearray(65536);src.rle(tmp,c,c.word(code+1),0xcd00,'ending p26:7344',65535)
            size=c.word(placement+7);rows,cols=divmod(size,256)
            put_rect(n,32,c.word(placement+4)-0xca00,cols,rows,tmp[0xcd00:])
        for pc in range(0x736e,0x7396,5):n[c.word(pc+3)-0xca00]=c(pc+1)
        for pc in (0x7396,0x73a2):
            rows,cols=divmod(c.word(pc+7),256)
            put_rect(n,32,c.word(pc+4)-0xca00,cols,rows,c.raw(c.word(pc+1),rows*cols))
        for table,loc,rows,cols in ((0x7573,0xca42,8,4),(0x75fb,0xcb42,6,3),
                                      (0x764b,0xcbc6,2,10),(0x76b7,0xcafa,4,4)):
            put_rect(n,32,loc-0xca00,cols,rows,c.raw(c.word(table+2),rows*cols))
        return v,n
    v,n=console();out={}
    def capture(key,pc,original,draw=None):
        im=render_screen(v,np.frombuffer(n,np.uint8),pal)
        if draw:draw(im)
        out[key]=dict(image=im,source_names=w.offset(original),source_graphics=w.offset(pc))
    def load(pc,copy):
        src.graphics_list(v,w,pc)
        if copy:src.copies(v,w,copy,'RC-764 ending')
    def patch(table,i):
        at=w.word(table+2*i);loc=w.word(at)-0xca00;rows=w(at+2);cols=w(at+3);fmt=w(at+4)
        if not 0<=loc<768 or loc//32+rows>24 or loc%32+cols>32:raise ValueError(('Ending rect',hex(at)))
        if fmt==0:data=w.raw(at+5,rows*cols)
        elif fmt==1:
            tmp=bytearray(65536);src.rle(tmp,w,at+5,0xcd00,'ending p26:6080',65535)
            data=tmp[0xcd00:0xcd00+rows*cols]
        elif fmt==2:data=rle2(w,at+5)
        else:raise ValueError(('Ending rectangle codec',fmt))
        put_rect(n,32,loc,cols,rows,data)
        return at
    def sprites(raw):
        def draw(im):
            pix=im.load()
            for y,x,t,ink in reversed(list(struct.iter_unpack('BBBB',raw))):
                y=(y+1)&255
                if ink&128:x-=32
                if not ink&15:continue
                for dx in range(16):
                    for dy in range(16):
                        bits=v[0x1800+(t&252)*8+16*(dx//8)+dy]
                        if bits&(128>>(dx&7)) and 0<=x+dx<256 and 0<=y+dy<192:
                            pix[x+dx,y+dy]=tuple(PAL[ink&15])
        return draw
    capture('cockpit',0x73e0,0x7344)
    for i in range(12):
        if i in (0,4):
            pc=w.word(0x8467 if i==0 else 0x84cc);load(pc,w.word(0x846e if i==0 else 0x84d3))
        a=patch(w.word(0x84ab),i);capture('alarm'+str(i),pc,a)
    n=bytearray(768);v=bytearray(16384)
    pc=w.word(0x8a84);load(pc,w.word(0x8a8b))
    for i in range(4):
        a=patch(w.word(0x858b),i);capture('planet'+str(i),pc,a)
    # The return trip clears the old rectangle before each smaller image.
    for i in range(3,-1,-1):
        n=bytearray(768);a=patch(w.word(0x858b),i);capture('recede'+str(i),pc,a)
    v,n=console()
    # The cockpit monitor shows the active pilot's craft. Use the cartridge
    # chosen for all playable craft in this campaign, including the epilogue.
    from assets import RGB,SHIP_STATES,compose,player_art,tiles_nes
    banks,poses,palettes,_=player_art()
    bank=tiles_nes(bytes(4096)+banks[0].ljust(4096,b'\0'))
    inks=np.frombuffer(palettes[0],np.uint8)
    for pilot,key in enumerate(('ship','ship2')):
        ship=compose(poses[pilot*len(SHIP_STATES)],bank,inks,RGB)
        draw=ship.resize((ship.width*2,ship.height*2),Image.Resampling.NEAREST)
        def monitor(im,overlay=draw):
            im.paste(overlay,(128-overlay.width//2,64-overlay.height//2),overlay)
        capture(key,0x73e0,0x8d3e,monitor)
    pc=w.word(0x8dde);tail=pc
    while w(tail):tail+=6
    load(pc,tail+1);src.rle(v,w,w.word(0x8de9),w.word(0x8dec))
    data=rle2(w,w.word(0x8e25));rows,cols=divmod(w.word(0x8e2e),256)
    put_rect(n,32,w.word(0x8e34)-0xca00,cols,rows,data)
    for i,at in enumerate((0x8e19,0x8e11)):
        put_rect(n,32,w.word(0x8e08)-0xca00,4,2,w.raw(at,8))
        capture('portrait'+str(i),pc,w.word(0x8e25),sprites(w.raw(0x8e48,4)))
    # p27:89ED rebuilds the portrait on a cleared screen after the last text.
    n=bytearray(768)
    put_rect(n,32,w.word(0x8e34)-0xca00,cols,rows,data)
    put_rect(n,32,w.word(0x8e08)-0xca00,4,2,w.raw(0x8e19,8))
    capture('last_portrait',pc,w.word(0x8e25),sprites(w.raw(0x8e48,4)))
    v,n=console();pc=w.word(0x8e51);load(pc,None)
    src.rle(v,w,w.word(0x8e57),w.word(0x8e5a))
    put_rect(n,32,w.word(0x8e67)-0xca00,4,3,w.raw(w.word(0x8e64),12))
    for i in range(4):
        a=w.word(w.word(0x8e95)+2*i)
        capture('signal'+str(i),pc,0x8e70,sprites(w.raw(a+1,w(a))))
    v=bytearray(16384);n=bytearray(768);pc=w.word(0x8893);load(pc,w.word(0x889a))
    # p27:88A5 fades the colour table in afterwards. Preserve the final inks.
    rows,cols=divmod(w.word(0x88b0),256)
    a=w.word(0x88aa);put_rect(n,32,w.word(0x88ad)-0xca00,cols,rows,w.raw(a,rows*cols))
    capture('signature',pc,a)
    n=bytearray(768);v=bytearray(16384)
    capture('black',0x5959,0x5959)
    return out


def flybys():
    w=source().win(BANKS_29)
    paths=[]
    for origin,selector in ((0x8aae,0x8bf1),(0x8aa4,0x8bfa)):
        if w(origin)!=0x21 or w(origin+3)!=0x11 or w(selector)!=0x21:
            raise ValueError(('RC-764 flyby',hex(origin)))
        sections=list(struct.iter_unpack('<Bhh',w.raw(w.word(selector+1),5*w(0x8af3))))
        paths.append((w.word(origin+1),w.word(origin+4),sections))
    return paths


def playlist(language,secret):
    w=source().win(BANKS_29);groups=ending_sequences();tunes=ending_tunes()
    if w.raw(0x8786,13)!=bytes.fromhex('3a96e3b72007cd1084cd1084c9') or w.raw(0x8918,5)!=bytes.fromhex('af3228e3c9'):
        raise ValueError('RC-764 exclusive ending branch')
    out=[]
    def image(key,ticks,group):
        if ticks:out.append((key,None,ticks,tunes[group]))
    def caption(group,key):
        for ja,en,ticks in groups[group][1]:
            out.append((key,(ja,en)[language],ticks,tunes[group]))
    image('cockpit',w(0x8450),0)
    caption(0,'alarm0')
    for n in range(w(0x848a)-1):image('alarm'+str(n),w(0x849d),0)
    caption(1,'alarm3')
    for n in range(w(0x84dc),w(0x84dc)+w(0x84dd)-1):image('alarm'+str(n),w(0x84f0),1)
    counter=w(0x84fd)-1
    while counter:
        frame=w(0x8512) if counter&8 else w(0x850e)
        duration=min(counter,(counter&7)+1)
        image('alarm'+str(frame),duration,1);counter-=duration
    caption(2,'alarm10')
    if w(0x854c)!=0xaf:raise ValueError('RC-764 star timer initialization')
    image('star_out',256,2)
    for n in range(w(0x856d)-1):image('planet'+str(n),w(0x8580),2)
    paths=flybys()
    image('arrival',sum(s[0] for s in paths[0][2]),3)
    caption(3,'planet3')
    image('departure',sum(s[0] for s in paths[1][2]),3)
    image('star_in',w(0x85d0),3)
    for n in range(w(0x85e1),-1,-1):image('recede'+str(n),w(0x85f8),3)
    system=source().win((1,2,3))
    out.append(('black',None,w(0x8665),system(w.word(0x866a)+1)))
    out.append(('cockpit',None,w(0x869e),system(w.word(0x8686)+1)))
    caption(4,'cockpit')
    image('ship',w(0x86e0),4);caption(5,'ship')
    image('portrait0',w(0x8729),5);caption(6,'portrait1')
    image('cockpit',w(0x8751),6);caption(7,'cockpit')
    if secret:
        caption(8,'cockpit')
        sound_start=len(out)
        for n in range(4):image('signal'+str(n),w(0x881d) if n<3 else w(0x8823),9)
        caption(9,'signal3');image('cockpit',w(0x8861),9)
        # p27:87F3 zeroes the score clock. The signature holds only until
        # that clock reaches the p27:88D4 threshold, including prior cues.
        elapsed=sum(item[2] for item in out[sound_start:])
        image('signature',max(1,w.word(0x88d5)-elapsed),9)
    else:
        caption(10,'cockpit');caption(11,None)
        key,cap,_,track=out[-1]
        out[-1]=(key,cap,w.word(0x89a4),track)
        image('black',w.word(0x89cd)-w.word(0x89a4)+w.word(0x89de),11)
        out.append(('last_portrait',None,w(0x8a30),0x53))
        out.append(('last_portrait',None,w.word(0x8a56),0x01))
    return out

def pack_bytes(data):
    """Packets consumed by the existing cinematic tile writer, terminated by zero."""
    data=bytes(data);p=0;out=bytearray()
    def repeated(i):
        end=i+1
        while end<min(i+127,len(data)) and data[end]==data[i]:end+=1
        return end-i
    while p<len(data):
        n=repeated(p)
        if n>=3:out.extend((n,data[p]));p+=n
        else:
            start=p;p+=1
            while p<len(data) and p-start<128 and repeated(p)<3:p+=1
            out.append(127+p-start);out.extend(data[start:p])
    return bytes(out)+b'\0'


def epilogue_cart(atlas,storage,db,ids,first):
    from assets import encode_background
    from gofer_tiles import NativePictures
    images=plates();ink=NativePictures(atlas);bases={};directions={};evidence=[]
    def far(blob):return struct.pack('<BH',*storage.intern(blob))
    groups=[list(k for k in images if not k.startswith(('planet','recede')) and k not in ('signature','black')),
            [k for k in images if k.startswith(('planet','recede'))],['signature','black']]
    for names in groups:
        montage=Image.new('RGB',(256,len(names)*192))
        for i,name in enumerate(names):montage.paste(images[name]['image'],(0,192*i))
        raw,attrs,sheet,pal=encode_background(montage,max_tiles=None)
        raw=raw.reshape(len(names),24,32);attrs=attrs.reshape(len(names),12,16)
        converted=np.zeros(raw.shape,dtype=np.uint8);registers=[];errors=np.zeros(len(names),int)
        room=sum(map(len,atlas.free));weight={'cockpit':0.76,'planet0':0.82,'signature':1.0}[names[0]]
        budget=int(room*weight)
        loads=[len(np.unique(raw[:,i:i+3]))-1 for i in range(0,24,3)]
        for i in range(8):
            org=raw[:,3*i:3*i+3]
            names_in_band=np.unique(org)
            pats=[sheet[16*int(k):16*int(k)+16] for k in names_in_band]
            allot=min(loads[i],budget*loads[i]//max(1,sum(loads)))
            native,regs,_=ink.band(org.reshape(-1,32),sheet,allot)
            native=native.reshape(org.shape)
            converted[:,3*i:3*i+3]=native;registers.extend(regs)
            from gofer_tiles import unpack
            wanted=unpack(pats)[np.searchsorted(names_in_band,org)]
            real=ink.pages[np.asarray(regs)[native//64],native%64]
            errors+=np.count_nonzero(real!=wanted,axis=(1,2,3))
        deck=far(bytes(registers))
        for i,key in enumerate(names):
            nt=np.zeros((30,32),np.uint8);nt[2:26]=converted[i]
            for band,where in ((0,slice(0,2)),(7,slice(26,30))):
                regs=registers[4*band:4*band+4]
                black=next(k for k in range(256) if not any(atlas.pages[regs[k//64]][k%64])
                           and k%64 not in atlas.free[regs[k//64]])
                nt[where]=black
            q=np.zeros((16,16),np.uint8);q[1:13]=attrs[i]
            attr=(q[::2,::2]+4*q[::2,1::2]+16*q[1::2,::2]+64*q[1::2,1::2]).tobytes()
            screen=nt.tobytes()+attr
            cuts=[0,160,256,352,448,544,640,736,1024]
            slabs=b''.join(far(pack_bytes(screen[left:right])) for left,right in zip(cuts,cuts[1:]))
            bases[key]=far(slabs+pal),deck
            evidence.append(dict(name=key,source_graphics=images[key]['source_graphics'],
                                 source_names=images[key]['source_names'],changed_palette_indices=int(errors[i]),
                                 grid=raw[i],source_sheet=sheet,attrs=attrs[i],palette=pal))
    for name in ('arrival','departure','star_in'):bases[name]=bases['planet3']
    bases['star_out']=bases['black']
    order=[];lanes=[]
    def add_picture(key,cap):
        pair=(key,cap)
        if pair not in directions:
            body,deck=bases[key]
            ref=far(body+bytes([255 if cap is None else ids.index(cap)]))
            directions[pair]=bytes([ref[0]|128])+ref[1:]+deck
            order.append(pair)
            if key=='ship':add_picture('ship2',cap)
        return first+order.index(pair)
    for lang in range(2):
        normal=playlist(lang,False);secret=playlist(lang,True);split=0
        while split<min(len(normal),len(secret)) and normal[split]==secret[split]:split+=1
        lane=bytearray()
        for records,route in ((normal[:split],0),(secret[split:],1),(normal[split:],2)):
            for key,cap,ticks,tune in records:
                if key is None:code=ids.index(cap);flag=route
                else:
                    code=add_picture(key,cap);flag=128|route
                if not 0<ticks<=65535 or code>=255:raise ValueError(('Ending cue',key,cap,ticks,code))
                lane.extend(struct.pack('<BBHB',code,flag,ticks,tune))
        lanes.append(far(bytes(lane)+b'\xff'))
    tables=''.join(db('gofer_end_'+n,[r[i] for r in lanes]) for i,n in enumerate(('bank','lo','hi')))
    for i,name in enumerate(('arrival','departure')):
        tables+=f'GOFER_FLY_{i} = {first+order.index((name,None))}\n'
    for direction,keys in (('OUT',['star_out']+['planet'+str(i) for i in range(4)]),
                           ('IN',['star_in']+['recede'+str(i) for i in range(3,-1,-1)])):
        indices=[first+order.index((key,None)) for key in keys]
        if indices!=list(range(indices[0],indices[-1]+1)):raise ValueError('Star camera order')
        tables+=f'GOFER_STAR_{direction} = {indices[0]}\nGOFER_STAR_{direction}_LAST = {indices[-1]}\n'
    displays=[i for i,(key,cap) in enumerate(order) if key=='ship']
    if len(displays)!=3 or first+len(order)>255:raise ValueError('Cockpit film directory')
    for i,index in enumerate(displays):
        tables+=f'GOFER_DISPLAY_SHIP_{i} = {first+index}\n'
    return b''.join(directions[p] for p in order),tables,evidence,order


def flyby_tables(db):
    out=''
    for i,(y,x,sections) in enumerate(flybys()):
        out+=db(f'gofer_origin_{i}',struct.pack('<HH',y,x))
    lanes=[part for _,_,sections in flybys() for part in sections]
    for tag,position in (('time',0),('dy',1),('dx',2)):
        out+=db('gofer_fly_'+tag,[s[position]&255 for s in lanes])
        if position:out+=db('gofer_fly_'+tag+'hi',[(s[position]>>8)&255 for s in lanes])
    return out
