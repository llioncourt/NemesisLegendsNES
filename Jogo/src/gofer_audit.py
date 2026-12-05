"""Reopen the N8 image and follow the fourth chapter's PRG and PPU pointers."""
import hashlib
import struct
import numpy as np
from gofer_fields import source
from extract_nemesis3_msx import BANKS_6, BANKS_19


def verify(rom, directory, courses):
    origin=16+rom[4]*16384
    chrmem=np.frombuffer(rom[origin:],np.uint8).reshape(256,64,16)
    def read(bank,p,n):
        if not 0<=bank<64 or not 0xc000<=p<=0xe000-n:
            raise ValueError(('RC-764 PRG pointer',bank,p,n))
        start=16+8192*bank+p-0xc000
        return rom[start:start+n]
    def ptr(data,at):
        return struct.unpack_from('<BH',data,at)
    def equal(actual,wanted,what):
        if not np.array_equal(actual,wanted):
            raise ValueError(('RC-764 readback',stage,what))
    heads=read(*directory,33)
    original=source()
    w=original.win(BANKS_19);guns=original.win(BANKS_6)
    result=[]
    for stage,ref in enumerate(courses,1):
        h=read(*ptr(heads,3*(stage-1)),81)
        x0,y0,width,height,stripbank=struct.unpack_from('<HHHHB',h,20)
        equal((x0,y0,width,height),(0,0,ref['grid'].shape[1],24),'geometry')
        tiles=np.zeros((24,width),np.uint8)
        walls=np.zeros_like(tiles,bool)
        attributes=np.zeros((12,width//2),np.uint8)
        upper=read(*ptr(h,29),2*(width//4))
        blocks=read(*ptr(h,32),19*h[54])
        for x,(q,) in enumerate(struct.iter_unpack('<H',upper)):
            for y,code in enumerate(read(stripbank,q,height//4)):
                block=blocks[19*code:19*(code+1)]
                tiles[4*y:4*y+4,4*x:4*x+4]=np.frombuffer(block[:16],np.uint8).reshape(4,4)
                val=int.from_bytes(block[17:19],'little')
                for i in range(16):walls[4*y+i//4,4*x+i%4]=bool(val>>i&1)
                for i in range(4):attributes[2*y+i//2,2*x+i%2]=block[16]>>(2*i)&3
        expected=np.frombuffer(ref['sheet'],np.uint8).reshape(-1,16)[ref['grid']]
        regs=[list(h[a:a+4]) for a in (0,69,55,73,59,77)]
        for band,reg in enumerate(regs):
            cut=slice(4*band,4*band+4)
            ids=tiles[cut]
            equal(chrmem[np.asarray(reg)[ids//64],ids%64],expected[cut],'physical CHR')
        equal(h[4:20],ref['palette'],'NES palette')
        equal(walls,ref['source'].walls,'hull collisions')
        equal(attributes,ref['attributes'],'NES attribute quadrants')
        p0=w.word(0xa974+stage*2)
        equal(struct.unpack_from('<H',h,50)[0],p0,'checkpoint')
        def source_list(window,table,index,stride,at):
            orig=window.word(table+2*index)
            p=orig
            while window.word(p)!=65535:p+=stride
            actual=read(*ptr(h,at),p-orig+2)
            equal(actual,window.raw(orig,p-orig+2),'ordered source spawns')
            return (p-orig)//stride
        ng=source_list(guns,0x8000,stage-1,3,41)
        nm=source_list(w,0xa000,stage-1,4,44)
        npieces=source_list(w,0xa696,stage-1,3,66)
        f=ref['source']
        door=read(*ptr(h,47),len(f.doors)+2)
        equal(door[:-2],w.raw(w.word(0xa3c8+2*stage),len(f.doors)),'secret doors')
        equal(door[-2:],b'\xff\xff','door sentinel')
        for at,base,stream in ((38,0xa27c,f.loose),(63,0xa347,f.groups)):
            if stream:equal(read(*ptr(h,at),len(stream)),w.raw(w.word(base+2*(stage-1)),len(stream)),'sector pattern')
        path=read(*ptr(h,35),len(ref['paths'])*5+1)
        equal([(k,p) for k,p,_ in struct.iter_unpack('<BHH',path[:-1])],ref['paths'],'stage end triggers')
        if path[-1]:raise ValueError('RC-764 route terminator')
        result.append(dict(stage=stage,original_map_columns=(f.end-f.start),
                           source_terrain_cells=(f.end-f.start)*22,
                           camera_columns=width,scroll_stop=f.stop,checkpoint=p0,
                           turret_entries=ng,scripted_mobiles=nm,scenery_pieces=npieces,secret_sites=len(f.doors)//4,
                           loose_sectors=len(f.loose),formation_sectors=len(f.groups),bosses=f.bosses,
                           chr_hash=hashlib.sha256(expected.tobytes()).hexdigest()))
    return result

def verify_ending(rom,labels,ids,directory):
    from gofer_story import caption_rows,ending_sequences
    from extract_nemesis3_msx import BANKS_20
    chapter=35
    def read(bank,addr,n):
        if not (0<=bank<64 and 0xc000<=addr and addr+n<=0xe000):raise ValueError(('Ending PRG',bank,addr,n))
        off=16+8192*bank+addr-0xc000
        return rom[off:off+n]
    def triple(data):
        return struct.unpack('<BH',data)
    chr_offset=16+16384*rom[4]
    src=source();font=src.win(BANKS_20);base=src.win((1,2,3)).word(0x4f10)
    root=read(*directory,len(ids)*3)
    expected_groups=ending_sequences();events=0;glyphs=set();painted=0
    for lane in range(2):
        deck=bytes(read(chapter,labels['gofer_end_'+n]+lane,1)[0] for n in ('bank','lo','hi'))
        bank,pos=triple(deck)
        for pc,group in expected_groups:
            for ja,en,ticks in group:
                index,hidden,hold=struct.unpack('<BBH',read(bank,pos,4));pos+=4
                if ids[index]!=(ja,en)[lane] or hold!=ticks or hidden!=int(pc in (0x87cf,0x8833)):
                    raise ValueError(('Native ending cue',hex(pc),lane))
                events+=1
        if read(bank,pos,1)!=bytes([255]):raise ValueError('Unterminated ending playlist')
    for idx,n in enumerate(ids):
        bank,pos=triple(root[3*idx:3*idx+3])
        deck=read(bank,pos,4);blank,count=read(bank,pos+4,2);pos+=6
        rows=caption_rows(n)
        if count!=len(rows):raise ValueError(('Caption row count',n))
        def pattern(name):
            off=chr_offset+1024*deck[name//64]+16*(name%64)
            return rom[off:off+16]
        if pattern(blank)!=font.raw(base,8)+bytes(8):raise ValueError(('Backdrop glyph',n))
        for loc,letters in rows:
            high,low,size=read(bank,pos,3);pos+=3
            if 256*high+low!=0x2040+loc or size!=len(letters):raise ValueError(('Caption layout',n,loc))
            for name,letter in zip(read(bank,pos,size),letters):
                wanted=font.raw(base+8*letter,8)+bytes(8)
                if pattern(name)!=wanted:raise ValueError(('Caption glyph',n,letter))
                glyphs.add(wanted);painted+=1
            pos+=size
    return dict(cards=len(ids),source_tables=len(expected_groups),language_cues=events,
                distinct_glyphs=len(glyphs),checked_glyph_placements=painted,secret=11)
