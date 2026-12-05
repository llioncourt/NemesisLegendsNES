"""Independent readback from a finished iNES image for the RC-758 chapter."""
import hashlib
import struct

import numpy as np
from PIL import Image
from assets import encode_background
from flight_briefing import read_panel
from latis_fields import BOSS, WAVE, CORE
from latis_art import boss_image, boss_records


def field_dictionary(read,ref,count):
    bank,p=ref
    headers=read(bank,p,8*count);start=p+8*count;records=[]
    for i in range(count):
        h=headers[i*8:i*8+8]
        names=[h[row]+256*((h[4]>>(2*row))&3) for row in range(4)]
        records.append(b''.join(read(bank,start+4*n,4) for n in names)+h[5:])
    return b''.join(records)


def field_stripes(read,ref,width,height):
    bank,address=ref
    cursor,stride=struct.unpack('<HB',read(bank,address,3))
    if stride!=height//4:raise ValueError('Native field strip height')
    out=[]
    for offset in range(3,256):
        op=read(bank,address+offset,1)[0]
        if op==0:
            if len(out)!=width//4:raise ValueError('Native field strip width')
            return out
        if op>=192:
            n=op-191
            out.extend(range(cursor,cursor+stride*n,stride))
            cursor+=stride*n
        elif op>=160:
            if not out:raise ValueError('Repeat before first strip')
            out.extend([out[-1]]*(op-159))
        else:
            if op>len(out):raise ValueError('Forward strip reference')
            out.append(out[op-1])
        if len(out)>width//4:raise ValueError('Field strip overflow')
    raise ValueError('Unterminated field directory')


def verify(rom,labels,decks,bosses,film_names,film_sources):
    size=rom[4]*16384
    if (rom[6]>>4 | (rom[7]&240),size,rom[5]*8192)!=(85,524288,262144):
        raise ValueError("RC-758 campaign cartridge")
    chrmem=np.frombuffer(rom[16+size:],np.uint8).reshape(256,64,16)
    def read(bank,addr,n):
        if not 0<=bank<64 or (addr&8191)+n>8192:raise ValueError(('Read crosses PRG',bank,addr,n))
        pos=16+bank*8192+(addr&8191)
        return rom[pos:pos+n]
    def local(name,i,n=1):return read(36,labels[name]+i,n)
    def ptr(label,index):
        return local(label+'_bank',index)[0],local(label+'_lo',index)[0]+256*local(label+'_hi',index)[0]
    def unpack(info,at):return struct.unpack_from('<BH',info,at)
    def eq(a,b,label):
        if not np.array_equal(a,b):raise ValueError(('RC-758 readback',label))
    def colors(names,pages):return chrmem[np.asarray(pages)[names//64],names%64]
    fields=[]
    for i,(_,source) in enumerate(decks):
        f=source['source'];head=read(*ptr('lat_heads',i),55)
        regs=list(head[:4]);cx,cy,width,height,strip_bank=struct.unpack_from('<HHHHB',head,20)
        eq((cx,cy),tuple(v-k for v,k in zip(f.first_camera,source['origin'])),('camera',i))
        eq((height,width),source['codes'].shape,('dimensions',i));eq(head[4:20],source['palette'],('palette',i))
        upper=field_stripes(read,unpack(head,29),width,height)
        dictionary=np.frombuffer(field_dictionary(read,unpack(head,32),head[54]),np.uint8).reshape(-1,19)
        ids=np.array([list(read(strip_bank,entry,height//4)) for entry in upper]).T
        block=dictionary[ids]
        def grid(parts,step):return parts.transpose(0,2,1,3).reshape(height//4*step,width//4*step)
        tiles=grid(block[:,:,:16].reshape(*ids.shape,4,4),4)
        attrs=grid(((block[:,:,16,None]>>np.array([0,2,4,6]))&3).reshape(*ids.shape,2,2),2)
        solid=grid(np.unpackbits(block[:,:,17:19],axis=2,bitorder='little').reshape(*ids.shape,4,4),4)
        expected=np.frombuffer(source['sheet'],np.uint8).reshape(-1,16)[source['grid']]
        eq(colors(tiles,regs),expected,('patterns',i));eq(attrs,source['attributes'],('quadrants',i))
        eq(solid,source['codes']>=f.threshold,('walls',i));eq(head[52],f.threshold,('collision cutoff',i))
        eq(int.from_bytes(head[50:52],'little'),f.checkpoint,('restart column',i))
        count=[len(f.sectors)]
        eq(read(*unpack(head,38),count[0]),f.sectors,('sectors',i))
        for j,stream in enumerate(f.lists):
            eq(read(*unpack(head,41+j*3),len(stream)),stream,('spawn bytes',i,j))
            count.append((len(stream)-2)//(3 if j==0 else 4))
        instructions=read(*unpack(head,35),len(f.route)*5+1)
        if instructions[-1]!=0:raise ValueError('Missing route end')
        for src,(op,x,y) in zip(f.route,struct.iter_unpack('<BHH',instructions[:-1])):
            decoded=(op&127,x&255,x>>8) if op&128 else (op,x,y) if op==WAVE else (op,x)
            eq(decoded,src,('route',i))
        fields.append(dict(stage=i+1,width=width,height=height,verified_cells=width*height,
                           populated_msx_cells=len(f.cells),sector_bytes=count[0],ground_spawns=count[1],
                           main_placements=count[2],detour_placements=count[3],path=list(f.route),
                           pattern_sha256=hashlib.sha256(expected.tobytes()).hexdigest()))
    from latis_fields import source as rc758
    original=rc758()
    seeds=local('lat_hidden_seed',0,36)
    eq(seeds,original.rom[0x18c5:0x18e9],'four item distributions')
    slots=local('lat_hidden_slots',0,9)
    positions=[(lo+256*hi,y) for lo,hi,y in zip(local('lat_hidden_lo',0,9),
               local('lat_hidden_hi',0,9),local('lat_hidden_cross',0,9))]
    eq(positions,[(original.special.word(0xa6fa+2*j),original.special(0xa70c+j)) for j in range(9)],'relic sites')
    crystals=[]
    for i in range(4):
        distribution=seeds[9*i:9*i+9]
        eq(distribution.count(1),1,'single Crystal Breeze')
        slot=distribution.index(1)
        site=slots.index(slot)
        crystals.append(dict(seed=i,stage=3 if site<4 else 5,scroll=positions[site][0],cross=positions[site][1]))
    store=read(46,labels['lat_record_state'],labels['lat_read_state']-labels['lat_record_state'])
    restore=read(46,labels['lat_read_state'],90)
    for part in (0x6068,0x6028):
        addr=struct.pack('<H',part)
        if b'\x9d'+addr not in store or b'\xbd'+addr not in restore:raise ValueError('Two-part campaign save')
    for code in (store,restore):
        if bytes.fromhex('4993') not in code or bytes.fromhex('c00f') not in code:raise ValueError('Save checksum length')
    journal=[{0x6068+3*x+j for j in range(12)}|{0x6028+x+j for j in range(4)} for x in (0,4)]
    if journal[0]&journal[1] or len(journal[0]|journal[1])!=32:raise ValueError('Journal slots overlap')
    records=boss_records();encounters=[]
    for spec in bosses:
        b=spec['id'];stage=spec['stage'];bank,p=ptr('lat_arena',b-1)
        h=read(bank,p,22);regs=list(h[:4]);nv,nparts=h[20:]
        desc=read(bank,p+22,4*nv+7*nparts)
        picture,donor=boss_image(stage,b)
        ox,oy=spec['origin']
        surface=Image.new('RGB',(256,max(176,(oy+picture.height+15)//16*16)))
        surface.paste(picture,(ox,oy),picture)
        screen,attributes,patterns,pal=encode_background(surface);eq(pal,h[4:20],('boss ink',b))
        patterns=np.frombuffer(patterns,np.uint8).reshape(-1,16)
        tops=[]
        for top,sbank,addr in struct.iter_unpack('<BBH',desc[:4*nv]):
            data=bytearray()
            for width in [32]*21+[48]:
                line=bytearray()
                while len(line)<width:
                    op=read(sbank,addr,1)[0];addr+=1
                    if not op&127:raise ValueError(('Empty arena packet',b,addr))
                    if op&128:
                        n=op&127;line.extend(read(sbank,addr,n));addr+=n
                    else:
                        line.extend(read(sbank,addr,1)*op);addr+=1
                if len(line)!=width:raise ValueError(('Arena row length',b,width))
                data.extend(line)
            tiles=np.frombuffer(data[:672],np.uint8).reshape(21,32)
            eq(colors(tiles,regs),patterns[screen[top:top+21]],('boss PPU tiles',b,top))
            bits=np.frombuffer(data[672:],np.uint8).reshape(6,8)
            matrix=np.zeros((12,16),np.uint8)
            for q in range(4):matrix[q//2::2,q%2::2]=(bits>>(2*q))&3
            eq(matrix[:11],attributes[top//2:top//2+11],('boss attributes',b,top))
            tops.append(top)
        parts=list(struct.iter_unpack('<hHBBB',desc[4*nv:]))
        eq(parts,[(ox+x,oy+y,w,hh,hp) for x,y,w,hh,hp in records[b]],('weak spots',b))
        encounters.append(dict(encounter=b,stage=stage,source=donor,views=tops,damage_boxes=parts))
    pictures=[]
    import latis_story
    from latis_story import story_screens
    originals=story_screens()
    # Directory location is read back from the native loader operands.
    op=read(36,labels['lat_film_show'],260)
    sub=op.index(bytes.fromhex('a5901869'))
    lo=op[sub+4];hi=op[sub+10]
    if op[sub+7:sub+10]!=bytes.fromhex('a59169') or op[sub+13]!=169:raise ValueError('Film directory literal')
    bank=op[sub+14];start=lo+256*hi
    for i,name in enumerate(film_names):
        dir=read(bank,start+i*6,6)
        native=read_panel(read,*unpack(dir,0));regs=read(*unpack(dir,3),32)
        image=originals[name].convert('RGB')
        grid,attrs,sheet,pal=encode_background(image);eq(native[1024:],pal,('film palette',name))
        names=np.frombuffer(native[:960],np.uint8).reshape(30,32)
        src=np.frombuffer(sheet,np.uint8).reshape(-1,16)
        for j in range(8):
            pages=list(regs[4*j:4*j+4]);lines=slice(3*j,3*j+3)
            eq(colors(names[2:26][lines],pages),src[grid[lines]],('film cells',name,j))
        quadrants=np.frombuffer(native[960:1024],np.uint8).reshape(8,8)
        expanded=np.zeros((16,16),np.uint8)
        for q in range(4):expanded[q//2::2,q%2::2]=(quadrants>>(2*q))&3
        eq(expanded[1:13],attrs,('film attributes',name))
        pictures.append(name)
    return dict(fields=fields,encounters=encounters,film=pictures,crystal_breeze=crystals,validation='Static readback of mapper 85 image')
