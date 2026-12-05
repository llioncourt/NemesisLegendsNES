"""RC-764 hidden weapon bays. Rebuild the fitted component from its original SAT."""
from functools import lru_cache
import struct
import numpy as np

from asset_rom import sprite16, tms_pose
from extract_nemesis3_msx import BANKS_26, PAL
from gofer_fields import source


@lru_cache(1)
def components():
    src=source();w=src.win(BANKS_26);v=bytearray(16384)
    for entry in (0x6f94,0x6fa2):
        root=w.word(entry+1)+2
        if w(entry)!=0x21 or w(root+4)!=255:raise ValueError('RC-764 workshop sprite loader')
        src.rle(v,w,w.word(root+2),0x1800+8*w(root))
    drawings={}
    for hull in range(4):
        plans=w.word(w.word(0x71e3)+2*hull)
        legends=w.word(w.word(0x6fca)+2*hull)
        for level in range(1,8):
            pc=w.word(plans+2*level);parts=[]
            for i in range(w(pc)):
                y,x,t=w.raw(pc+1+3*i,3)
                parts.append((x,y+1,sprite16(v,t),1 if t==w(0x71fe) else w(0x71ce)))
            rgba=np.array(tms_pose(parts,PAL))
            ink=rgba[:,:,:3].any(axis=2)&(rgba[:,:,3]!=0)
            yy,xx=np.where(ink)
            ink=ink[yy.min():yy.max()+1,xx.min():xx.max()+1]
            # Magnify the acquired component. The widely separated two mounts
            # of kit IV/6 remain at their source separation on one screen.
            scale=4 if ink.shape[0]<=32 and ink.shape[1]<=64 else 2
            expanded=np.repeat(np.repeat(ink,scale,axis=0),scale,axis=1)
            expanded=np.pad(expanded,((0,-expanded.shape[0]%8),(0,-expanded.shape[1]%8)))
            if expanded.shape[1]>256 or expanded.shape[0]>144:raise ValueError('Weapon diagram viewport')
            h,wi=(s//8 for s in expanded.shape)
            tiles=expanded.reshape(h,8,wi,8).transpose(0,2,1,3)
            grid=[[np.packbits(t,axis=1).tobytes()+bytes(8) for t in row] for row in tiles]
            drawings[hull,level]=(ink,scale,grid,w(legends+level),w(w.word(0x700b)+level))
    return drawings


def workshop(storage,deck,names,labels,tiles,font_page):
    from chapter_menu import encode
    w=source().win(BANKS_26)
    def card(regs,rows):
        block=bytearray([*regs,0,len(rows)])
        for row,col,data in rows:
            addr=0x2000+32*row+col
            block.extend((addr>>8,addr&255,len(data)));block.extend(data)
        return struct.pack('<BH',*storage.intern(block))
    # p26:6F2E supplies two lines of original English tile codes.
    p=w.word(0x6f2f);lines=[]
    while True:
        loc=w.word(p)-0xca00;p+=2;word=''
        while w(p)<254:
            c=w(p);p+=1
            word+=' ' if not c else chr(ord('A')+c-0x12)
        lines.append((2+loc//32,loc%32,encode(word)))
        end=w(p);p+=1
        if end==255:break
    full=card([font_page]*4,lines)
    directory=[]
    for hull in range(4):
        directory.append(full)
        for level in range(1,8):
            ink,scale,grid,legend,slot=components()[hull,level]
            y0=2+(18-len(grid))//2;x0=(32-len(grid[0]))//2
            rows=[]
            for y,row in enumerate(grid):
                used=[x for x,t in enumerate(row) if any(t)]
                if used:
                    start,end=used[0],used[-1]+1
                    rows.append((y0+y,x0+start,bytes(tiles[t] if any(t) else 0 for t in row[start:end])))
            rows.append((22,7,labels[legend]))
            gauge=b''.join(bytes(names[2:4] if j==slot else names[:2]) for j in range(1,9))
            rows.append((25,8,gauge))
            directory.append(card(deck,rows))
    return storage.intern(b''.join(directory))


def verify_workshop(rom,root,labels_ref):
    from chapter_menu import encode
    from gofer_gear import art
    def read(bank,addr,n):
        if not 0xc000<=addr<=0xe000-n:raise ValueError('Workshop PRG pointer')
        off=16+8192*bank+addr-0xc000
        return rom[off:off+n]
    def triple(b):return struct.unpack('<BH',b)
    directory=read(*root,96);base=16+16384*rom[4];observed=[]
    def card(k):
        b,p=triple(directory[3*k:3*k+3]);regs=read(b,p,4)
        blank,rows=read(b,p+4,2);p+=6;nt=np.full((30,32),blank,np.uint8)
        for _ in range(rows):
            hi,lo,n=read(b,p,3);y,x=divmod(256*hi+lo-0x2000,32);p+=3
            nt[y,x:x+n]=np.frombuffer(read(b,p,n),np.uint8);p+=n
        return regs,nt
    forms=art()[0]
    for hull in range(4):
        _,nt=card(8*hull)
        for loc,words in ((0x22a,'FULL POWERUP'),(0x26d,'ALREADY')):
            y,x=divmod(loc+64,32)
            if nt[y,x:x+len(words)].tobytes()!=bytes(encode(words)):raise ValueError('Workshop full-power message')
    for (hull,level),(ink,scale,grid,legend,slot) in components().items():
        regs,nt=card(8*hull+level)
        if nt[22,7:25].tobytes()!=read(labels_ref[0],labels_ref[1]+18*legend,18):
            raise ValueError(('Workshop nameplate',hull,level))
        for i,name in enumerate(map(int,nt[25,8:24])):
            at=base+1024*regs[name//64]+16*(name%64)
            if rom[at:at+16]!=forms[(2 if i//2+1==slot else 0)+i%2]:
                raise ValueError(('Workshop gauge',hull,level))
        nrow,ncol=len(grid),len(grid[0]);y=2+(18-nrow)//2;x=(32-ncol)//2
        buf=np.zeros((8*nrow,8*ncol),bool)
        for yy,row in enumerate(nt[y:y+nrow,x:x+ncol]):
            for xx,name in enumerate(map(int,row)):
                off=base+1024*regs[name//64]+16*(name%64)
                pat=np.frombuffer(rom[off:off+16],np.uint8)
                buf[8*yy:8*yy+8,8*xx:8*xx+8]=np.unpackbits(pat[:8]|pat[8:]).reshape(8,8)
        want=np.zeros_like(buf);ex=np.repeat(np.repeat(ink,scale,axis=0),scale,axis=1)
        want[:len(ex),:ex.shape[1]]=ex
        if not np.array_equal(buf,want):raise ValueError(('Incorrect workshop part',hull,level))
        observed.append(dict(kit=hull+1,level=level,source_ink=int(ink.sum()),scale=scale,
                             source_legend=legend,meter_slot=slot))
    return observed
