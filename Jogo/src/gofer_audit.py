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
        h=read(*ptr(heads,3*(stage-1)),105)
        x0,y0,width,height,stripbank=struct.unpack_from('<HHHHB',h,20)
        equal((x0,y0,width,height),(0,0,ref['grid'].shape[1],24),'geometry')
        tiles=np.zeros((24,width),np.uint8)
        walls=np.zeros_like(tiles,bool)
        attributes=np.zeros((12,width//2),np.uint8)
        from latis_audit import field_dictionary,field_stripes
        upper=field_stripes(read,ptr(h,29),width,height)
        blocks=field_dictionary(read,ptr(h,32),h[54])
        for x,q in enumerate(upper):
            for y,code in enumerate(read(stripbank,q,height//4)):
                block=blocks[19*code:19*(code+1)]
                tiles[4*y:4*y+4,4*x:4*x+4]=np.frombuffer(block[:16],np.uint8).reshape(4,4)
                val=int.from_bytes(block[17:19],'little')
                for i in range(16):walls[4*y+i//4,4*x+i%4]=bool(val>>i&1)
                for i in range(4):attributes[2*y+i//2,2*x+i%2]=block[16]>>(2*i)&3
        expected=np.frombuffer(ref['sheet'],np.uint8).reshape(-1,16)[ref['grid']]
        regs=[list(h[a:a+4]) for a in (0,81,69,85,55,89,73,93,59,97,77,101)]
        for band,reg in enumerate(regs):
            cut=slice(2*band,2*band+2)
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

def verify_ending(rom,labels,ids,directory,film_root,first,proof,order):
    from gofer_story import caption_rows,ending_sequences
    from gofer_epilogue import playlist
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
        routes=[[],[]]
        while read(bank,pos,1)!=b'\xff':
            index,flags,ticks,tune=struct.unpack('<BBHB',read(bank,pos,5));pos+=5
            if flags&124 or flags&3==3:raise ValueError(('Ending flags',lane,flags))
            key,caption=order[index-first] if flags&128 else (None,ids[index])
            if flags&128 and not first<=index<first+len(order):raise ValueError('Epilogue picture number')
            for secret,route in enumerate(routes):
                if (flags&3) in (0,1 if secret else 2):route.append((key,caption,ticks,tune))
            events+=1
        for secret,route in enumerate(routes):
            if route!=playlist(lane,secret):raise ValueError(('Ending playlist readback',secret,lane))
            wanted=[entry[lane] for pc,group in expected_groups
                    if pc not in ((0x8945,0x897c) if secret else (0x87cf,0x8833)) for entry in group]
            if [cap for _,cap,_,_ in route if cap is not None]!=wanted:
                raise ValueError(('Mutually exclusive RC-764 dialogue',lane,secret))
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
    used={c for _,group in expected_groups for ja,en,_ in group for c in (ja,en)}
    frames=verify_epilogue_screens(rom,read,film_root,first,proof,order,ids)
    return dict(cards=len(used),font_catalogue_cards=len(ids),source_tables=len(expected_groups),language_cues=events,
                distinct_glyphs=len(glyphs),checked_glyph_placements=painted,secret=11,art=frames,
                compositions=len(order),route_cues=[len(playlist(1,s)) for s in (0,1)])

def verify_score(rom,labels):
    from gofer_score import conductor,voices
    data=memoryview(rom)
    def read(bank,p,n):
        if not (0<=bank<64 and 0xc000<=p<=0xe000-n):raise ValueError(('RC-764 music PRG window',bank,p,n))
        off=16+8192*bank+p-0xc000
        return data[off:off+n]
    def far(s):return struct.unpack('<BH',s)
    def expand(ref,count):
        bank,p=far(ref);out=bytearray()
        while len(out)<count:
            flags=read(bank,p,1)[0];p+=1
            for bit in range(8):
                if len(out)==count:break
                if flags&(1<<bit):
                    distance,n=read(bank,p,2);p+=2
                    if not 1<=distance<=min(len(out),128) or n<3 or n+len(out)>count:
                        raise ValueError(('Invalid RC-764 musical phrase',bank,p,n,distance))
                    for _ in range(n):out.append(out[-distance])
                else:out.extend(read(bank,p,1));p+=1
        return out
    def section(ref):
        if not any(ref):return b''
        s=read(*far(ref),9)
        n,relative=struct.unpack_from('<HB',s)
        times=expand(s[3:6],n);pitches=expand(s[6:],n)
        out=bytearray();last=0
        for t,p in zip(times,pitches):
            if not t:raise ValueError('Zero RC-764 musical duration')
            if p!=255:
                if relative:p=(last+p)&127
                last=p
            out.extend((t,p))
        return bytes(out)
    tracks=voices();ids=list(read(35,labels['gofer_song_id'],len(tracks)));results=[]
    if ids!=sorted(tracks):raise ValueError('RC-764 request list')
    for i,r in enumerate(ids):
        ptr=bytes(read(35,labels['gofer_song_'+a]+i,1)[0] for a in ('bank','lo','hi'))
        lanes=read(*far(ptr),48);counts=[];loops=[]
        for ch,original in enumerate(tracks[r]):
            pre,loop=original or (b'',b'')
            first=section(lanes[ch*6:ch*6+3]);repeat=section(lanes[ch*6+3:ch*6+6])
            if first!=(pre or loop) or repeat!=loop:raise ValueError(('Wrong RC-764 voice or loop',r,ch))
            counts.append((len(pre)+len(loop))//2);loops.append(sum(loop[::2]))
        results.append(dict(request=r,events_per_lane=counts,loop_ticks=loops))
    for stage,rows in enumerate(conductor()):
        start=read(35,labels['gofer_tune_offset']+stage,1)[0]
        for j,(request,column) in enumerate(rows,start):
            keys=[read(35,labels['gofer_tune_'+k]+j,1)[0] for k in ('request','lo','hi')]
            if (keys[0],keys[1]+256*keys[2])!=(request,column):raise ValueError(('Music cue',stage,j))
    return results

def verify_narrative(rom,labels,ids,film_root,first,expected):
    from flight_briefing import read_panel
    from assets import encode_background
    from gofer_story import illustrations,cut_sequences
    from gofer_tiles import unpack
    def read(b,a,n):
        if not (0<=b<64 and 0xc000<=a<=0xe000-n):raise ValueError(('Narrative address',b,a,n))
        off=16+8192*b+(a&8191)
        return rom[off:off+n]
    def far(s):return struct.unpack('<BH',s)
    cells=np.frombuffer(rom[16+rom[4]*16384:],np.uint8).reshape(256,64,16)
    screens=illustrations();original_open,computer=cut_sequences()
    scenes=[]
    for index,fr in enumerate(screens):
        root=read(film_root[0],film_root[1]+6*(index+first),6)
        screen=read_panel(read,*far(root[:3]));banks=read(*far(root[3:]),32)
        grid,attrs,sheet,inks=encode_background(fr['image'],max_tiles=None)
        if screen[-16:]!=inks:raise ValueError(('RC-764 chronicle palette',index+1))
        nt=np.frombuffer(screen[:960],np.uint8).reshape(30,32)
        quad=np.frombuffer(screen[960:1024],np.uint8).reshape(8,8)
        real_attrs=np.zeros((16,16),np.uint8)
        for n in range(4):real_attrs[n//2::2,n%2::2]=(quad>>(n*2))&3
        if not np.array_equal(real_attrs[1:13],attrs):raise ValueError(('RC-764 chronicle attributes',index+1))
        changed=0
        for b in range(8):
            y=3*b;deck=np.frombuffer(banks[b*4:b*4+4],np.uint8)
            names=nt[y+2:y+5];physical=cells[deck[names//64],names%64].reshape(-1,16)
            source_image=np.frombuffer(sheet,np.uint8).reshape(-1,16)[grid[y:y+3]].reshape(-1,16)
            changed+=int(np.count_nonzero(unpack(physical)!=unpack(source_image)))
        if changed!=expected[index]['changed_palette_indices']:raise ValueError(('RC-764 chronicle CHR',index+1))
        scenes.append(dict(expected[index],texels=256*192))
    cue_counts=[]
    for cut in range(1+len(computer)):
        for language in range(2):
            k=cut*2+language
            p=bytes(read(35,labels['gofer_cut_'+s]+k,1)[0] for s in ('bank','lo','hi'));b,pc=far(p)
            def captions(rows,tune):
                return [(ids.index(r[language]),0,r[2],tune) for r in rows]
            if cut==0:
                wanted=captions(original_open[0],0x4a)
                wanted+=[(first+i,128,r['ticks'],0x3e) for i,r in enumerate(screens)]
                for r in original_open[1:]:wanted.extend(captions(r,0x3e))
            else:wanted=captions(computer[cut-1],0x3f)
            got=list(struct.iter_unpack('<BBHB',read(b,pc,5*len(wanted))))
            if got!=wanted or read(b,pc+len(wanted)*5,1)!=b'\xff':
                raise ValueError(('Chronicle or computer cue sequence',cut,language))
            cue_counts.append(len(got))
    return dict(intro_scenes=scenes,cues_per_language=cue_counts,caption_cards=len(ids))


def verify_actors(rom,labels):
    """Read the banked NES OAM records back and redraw every pose.

    Since the Gradius II restyle the MSX layers of a pose merge into one sprite
    of three tones (gofer_style). The pixels must keep the MSX silhouette (the
    union of the layers, plus the small enclosed holes drawn as the dark
    tone), show the tones gofer_style derives from the MSX colours, and use
    one sprite palette per pose.
    """
    from gofer_actors import actor_frames
    from gofer_style import msx_pose,sprite_tones,sprite_palette,sprite_slots

    def read(bank,pc,n):
        start=16+bank*8192+(pc&8191)
        if pc<0x8000 or (pc&8191)+n>8192:raise ValueError(('OBJ pointer',bank,pc,n))
        return rom[start:start+n]
    def item(label,i):
        return read(35,labels[label]+i,1)[0]
    def signed(n):
        return n-256 if n>127 else n
    base=16+16384*rom[4]
    fixed=list(read(3,labels['sequel_obj_registers'],3))
    palette=read(3,labels['sprite_palettes'],16)
    inks=[tuple(palette[4*i+1:4*i+4]) for i in range(4)]
    original=source();report=[]
    for stage in range(1,12):
        i=stage-1
        regs=fixed+[item('gofer_obj_bank3',i)]
        bank=item('gofer_art_bank',i)
        pc=item('gofer_art_lo',i)+256*item('gofer_art_hi',i)
        count=read(bank,pc,1)[0];pc+=1
        kinds=list(struct.iter_unpack('BBB',read(bank,pc,3*count)));pc+=3*count
        total=read(bank,pc,1)[0];pc+=1
        poses=[p for (p,) in struct.iter_unpack('<H',read(bank,pc,2*total))]
        source_sets=actor_frames(stage);sprite=original.sprites(stage)
        if [k for k,_,_ in kinds]!=sorted(source_sets):raise ValueError(('OBJ classes',stage))
        cells=0;pixels=0;first=0
        for kind,offset,size in kinds:
            if offset!=first or size!=len(source_sets[kind]):raise ValueError(('OBJ repertoire',stage,kind))
            first+=size
            for addr,pose in zip(poses[offset:offset+size],source_sets[kind],strict=True):
                pic,x0,y0=msx_pose(pose,sprite)
                group=sprite_palette(pic,inks)
                want=sprite_slots(sprite_tones(pic),inks[group])
                h,w=pic.shape
                drawn=np.zeros((h+32,w+32),np.uint8)
                parts=read(bank,addr,1)[0]
                for y,tile,attr,x in struct.iter_unpack('BBBB',read(bank,addr+1,4*parts)):
                    if not tile&1 or attr&3!=group:
                        raise ValueError(('OBJ pattern table or palette',stage,kind,tile,attr))
                    tile0=(tile&63)&~1
                    pos=base+regs[tile//64]*1024+tile0*16
                    hw=rom[pos:pos+32]
                    oy,ox=signed(y)-y0,signed(x)-x0
                    if oy<0 or ox<0 or oy>h or ox>w:raise ValueError(('OBJ position',stage,kind))
                    for r in range(16):
                        v=15-r if attr&128 else r
                        top=16*(v//8)+v%8
                        for col in range(8):
                            bit=col if attr&64 else 7-col
                            index=(hw[top]>>bit&1)+2*(hw[top+8]>>bit&1)
                            if index:drawn[oy+r,ox+col]=index
                    cells+=1
                drawn=drawn[:h,:w]
                if not np.array_equal(drawn,want):
                    raise ValueError(('OBJ PPU pixels',stage,kind,int((drawn!=want).sum())))
                silhouette=pic>0
                extra=(drawn>0)&~silhouette
                if (silhouette&(drawn==0)).any() or (extra&(drawn!=want)).any():
                    raise ValueError(('OBJ silhouette',stage,kind))
                pixels+=int(silhouette.sum())
        if first!=total:raise ValueError(('OBJ dangling pose',stage))
        report.append(dict(stage=stage,source_types=sorted(source_sets),poses=total,
                           nes_cells=cells,checked_opaque_pixels=pixels,chr_pages=regs))
    return report


def verify_gear(rom,labels,words,selector):
    from gofer_gear import art,lettering
    from extract_nemesis3_msx import BANKS_14
    def read(b,p,n):
        i=16+8192*b+(p&8191)
        if (p&8191)+n>8192:raise ValueError(('HUD PRG window',b,p))
        return rom[i:i+n]
    def table(name,n):return read(35,labels[name],n)
    w=source().win((1,4,5));font=source().win(BANKS_14)
    forms,images=art()
    deck=table('gofer_hud_deck',4)
    base=16+16384*rom[4]
    def tile(name):
        p=base+1024*deck[name//64]+16*(name%64)
        return rom[p:p+16]
    if any(tile(0)) or any(any(tile(n)) for n in range(192)):raise ValueError('Nonblank panel backdrop')
    # The panel spells each nameplate in the Gradius II letters of the fourth
    # page: the text reads back as the name, with one letter per stroke of
    # the original nameplate, and the page is the generated panel page.
    from gofer_gear import N3_NAMES, N3_HASH, n3_panel_page
    panel=n3_panel_page()
    if rom[base+1024*deck[3]:base+1024*deck[3]+1024]!=panel:raise ValueError('RC-764 panel page')
    font_table=w.word(0x4f6f);ink_total=0;glyphs=set()
    def char(n):
        if n==0:return ' '
        if n==N3_HASH:return '#'
        if 0xc0<=n<=0xc9:return chr(48+n-0xc0)
        if 0xca<=n<=0xe3:return chr(65+n-0xca)
        raise ValueError(('Nameplate tile',hex(n)))
    for k,line in enumerate(images):
        raw=font.raw(font.word(font_table+2*k),72)
        ink_total+=sum(bin(b).count('1') for b in raw)
        strip=read(words[0],words[1]+18*k,18)
        if ''.join(map(char,strip)).strip()!=N3_NAMES[k]:raise ValueError(('Nameplate text',k))
        if len(lettering(line))!=len(N3_NAMES[k].replace(' ','')):raise ValueError(('Nameplate strokes',k))
        glyphs.update(n for n in strip if n)
    caps=table('gofer_gear_caps',64)
    if caps!=w.raw(w.word(0x94cc)+1,64):raise ValueError('Purchase limits')
    for kit in range(4):
        menu=w.word(0x95f9+2*kit)
        for slot in range(1,7):
            levels=max(caps[slot::8]);p=w.word(menu+2*(slot+1))
            if read(selector[0],selector[1]+32*kit+4*slot,levels)!=w.raw(p,levels):
                raise ValueError(('Weapon selection',kit,slot+1))
    immune=set(range(0x38,0x40))|{0x46,0x47,0x27,0x33,0x20,0x25,0x12}
    if table('gofer_blue_target',75)!=bytes(k not in immune for k in range(75)):
        raise ValueError('Smart capsule target types')
    return dict(nameplates=len(images),original_label_ink_pixels=ink_total,native_legend_glyphs=len(glyphs),
                gauge_patterns=len(forms),loadouts=4,slots=8,secret_levels=8,
                regular_formation_size=6,blue_on_every_nth_complete_formation=8)

def verify_battles(rom, labels, references, final_ref, field_directory):
    from gofer_art import boss_cards, boss_vram, shapes_from_rom
    from gofer_final import encounter
    from extract_nemesis3_msx import PAL
    from asset_nemesis3_terrain_motion import pixel_grid
    from assets import encode_background, packed_tile, RGB
    from PIL import Image
    from gofer_tiles import unpack
    def read(bank,addr,n):
        if not 0xc000<=addr<=0xe000-n:raise ValueError(('Battle window',bank,addr,n))
        off=16+8192*bank+addr-0xc000
        return rom[off:off+n]
    def local(bank,key,n):return read(bank,labels[key],n)
    def far(rec):return struct.unpack('<BH',rec)
    cells=np.frombuffer(rom[16+16384*rom[4]:],np.uint8).reshape(256,64,16)
    cards=boss_cards();result=[];last_field=final_ref['source']
    w=source().win((1,4,5))
    for ref in references:
        k=ref['id']
        entry=bytes(local(35,'gofer_guard_'+c,18)[k] for c in ('bank','lo','hi'))
        bank,p=far(entry)
        header=read(bank,p,34)
        if header[20]!=1 or header[22]!=0:raise ValueError(('Battle view count/origin',k))
        r,pc=far(header[23:26])
        def line(size):
            nonlocal pc
            raw=bytearray()
            while len(raw)<size:
                op=read(r,pc,1)[0];pc+=1
                if not op&127:raise ValueError(('Empty battle RLE',k))
                if op>=128:
                    n=op-128;raw.extend(read(r,pc,n));pc+=n
                else:
                    raw.extend(read(r,pc,1)*op);pc+=1
            if len(raw)!=size:raise ValueError(('Battle scanline',k))
            return raw
        nt=np.array([list(line(32)) for _ in range(22)],np.uint8)
        attributes=np.frombuffer(line(48),np.uint8).reshape(6,8)
        attr=np.empty((12,16),np.uint8)
        for i in range(4):attr[i//2::2,i%2::2]=(attributes>>(2*i))&3
        parts=list(struct.iter_unpack('<hHBBB',read(bank,p+34,7*header[21])))
        if parts!=ref['parts']:raise ValueError(('Battle geometry',k,parts))
        stage,im,anchor,desc,_=cards[k]
        if k==16:
            expected,strips,jaws=encounter()
            if parts!=expected:raise ValueError('RC-764 final weak parts')
            start=last_field.stop-31;codes=last_field.codes[:22,start:start+32].copy()
            solid=last_field.walls[:22,start:start+32].copy()
            for (x,y,width,height,hp),strip in zip(parts,strips,strict=True):
                row,col=y//8,x//8
                codes[row:row+height//8,col]=list(strip)
                solid[row:row+height//8,col]=False
            for x,y,states in jaws:
                codes[y//8:y//8+2,x//8:x//8+2]=shapes_from_rom()[states[0]]
            vram=boss_vram(11,k);rgb=np.asarray(PAL,np.uint8)
            frame=Image.fromarray(rgb[pixel_grid(vram,codes,(np.arange(22)//8)[:,None,None])])
            if local(34,'gofer_final_masks',88)!=np.packbits(solid,axis=1,bitorder='little').tobytes():
                raise ValueError('Final boss scenery collision')
        else:
            left=max(0,min(160,(256-im.width)//8*8));top=max(0,min(160,desc[3]+anchor[1]*8))
            if im.height+top>176:top=max(0,(176-im.height)//8*8)
            frame=Image.new('RGB',(256,176));frame.paste(im,(left,top))
        if k==16:
            bank,p=field_directory
            fb,fa=far(read(bank,p+30,3));fh=read(fb,fa,105)
            pal=fh[4:20];inks=final_ref['attributes'][:11,start//2:start//2+16]
            groups=RGB[np.frombuffer(pal,np.uint8).reshape(4,4)].astype(np.int32)
            pixels=np.asarray(frame,np.int32).reshape(22,8,32,8,3).transpose(0,2,1,3,4)
            s=[]
            for (y,x),_ in np.ndenumerate(nt):
                diff=pixels[y,x,:,:,None,:]-groups[inks[y//2,x//2]]
                s.append(packed_tile((diff**2*np.array([3,5,2])).sum(axis=3).argmin(axis=2)))
            source_tiles=np.frombuffer(b''.join(s),np.uint8).reshape(22,32,16)
            regs=np.frombuffer(local(34,'gofer_final_raster',44),np.uint8).reshape(11,4)
            if list(regs[0])!=list(header[:4]):raise ValueError('Final arena first raster')
            band=2
        else:
            orig,inks,sheet,pal=encode_background(frame,max_tiles=None)
            source_tiles=np.frombuffer(sheet,np.uint8).reshape(-1,16)[orig]
            regs=np.array([list(header[:4]),list(header[26:30]),list(header[30:34])],np.uint8)
            band=8
        if pal!=header[4:20] or not np.array_equal(attr[:11],inks):
            raise ValueError(('Battle palette or attributes',k))
        real=cells[regs[np.arange(22)[:,None]//band,nt//64],nt%64]
        errors=int(np.count_nonzero(unpack(real.reshape(-1,16))!=unpack(source_tiles.reshape(-1,16))))
        item=dict(encounter=k,stage=stage,parts=parts,ppu_tiles=nt.size,changed_palette_indices=errors)
        if k==16:
            origins=[(x,y) for x,y,*_ in parts]+[(x,y) for x,y,_ in jaws]
            addrs=[0x2100+32*(y//8)+x//8 for x,y in origins]
            if list(zip(local(34,'gofer_final_ppu_lo',7),local(34,'gofer_final_ppu_hi',7)))!=[(a&255,a>>8) for a in addrs]:
                raise ValueError('Final boss update addresses')
            tiles=iter(local(34,'gofer_final_jaw_names',20))
            blank=iter(local(34,'gofer_final_clean',sum(h//8 for _,_,_,h,_ in parts)))
            changes=[]
            for x,y,states in jaws:
                for state in states:
                    for (row,col),tile in np.ndenumerate(shapes_from_rom()[state]):
                        changes.append((x//8+col,y//8+row,tile,next(tiles)))
            for x,y,_,h,_ in parts:
                for i in range(h//8):changes.append((x//8,y//8+i,0,next(blank)))
            patch_error=0
            for x,y,ch,ntname in changes:
                native=unpack([cells[int(regs[y//band,ntname//64]),ntname%64]]).reshape(8,8)
                px=rgb[pixel_grid(vram,np.array([[ch]],np.uint8),y//8)].astype(np.int32)
                colors=RGB[np.frombuffer(pal,np.uint8).reshape(4,4)[inks[y//2,x//2]]].astype(np.int32)
                expected=((px[:,:,None,:]-colors)**2*np.array([3,5,2])).sum(axis=3).argmin(axis=2)
                patch_error+=int(np.count_nonzero(native!=expected))
            if errors+patch_error!=ref['changed_pixels']:raise ValueError(('Final arena CHR',errors,patch_error,ref['changed_pixels']))
            if local(34,'gofer_final_top_ticks',3)!=bytes(w(n) for n in (0xbdf3,0xbe03,0xbe16)):
                raise ValueError('Final double emitter timing')
            item.update(verified_patch_tiles=len(changes),changed_patch_indices=patch_error,
                        camera_columns=[start,last_field.stop],exit_scroll=last_field.last,
                        upper_poses=len(jaws[0][2]),lower_poses=len(jaws[1][2]))
        elif errors!=ref['changed_pixels']:raise ValueError(('Battle CHR',k,errors,ref['changed_pixels']))
        result.append(item)
    return result

def verify_epilogue_screens(rom,read,root,first,proof,order,ids):
    from gofer_story import caption_rows
    from gofer_tiles import unpack
    def far(b):return struct.unpack('<BH',b)
    def packet(bank,pc,size):
        out=bytearray()
        while True:
            n=read(bank,pc,1)[0];pc+=1
            if not n:break
            if n<128:out+=read(bank,pc,1)*n;pc+=1
            else:n-=127;out+=read(bank,pc,n);pc+=n
            if len(out)>size:raise ValueError('Movie slab overflow')
        if len(out)!=size:raise ValueError('Movie slab truncation')
        return out
    bank,pc=root
    hardware=np.frombuffer(rom[16+16384*rom[4]:],np.uint8).reshape(256,64,16)
    images={p['name']:p for p in proof};seen={};slots={};cockpits={}
    for i,(key,cap) in enumerate(order):
        rec=read(bank,pc+6*(first+i),6)
        blob,addr=far(rec[:3])
        if not blob&128:raise ValueError('Epilogue slab descriptor')
        frame=read(blob&63,addr,4)
        if frame[3]!=(255 if cap is None else ids.index(cap)):raise ValueError('Epilogue title overlay')
        if cap is not None and any(not 18<=p//32<=20 for p,_ in caption_rows(cap)):
            raise ValueError(('Caption covers changing hardware band',key,cap))
        physical=frame[:3]+rec[3:]
        if key in ('arrival','departure','star_in'):key='planet3'
        if key=='star_out':key='black'
        if key in seen:
            if seen[key]!=physical:raise ValueError(('Regional edition changes art',key))
            continue
        seen[key]=physical
        h=read(*far(frame[:3]),40);regs=np.frombuffer(read(*far(rec[3:]),32),np.uint8)
        screen=b''.join(packet(*far(h[3*j:3*j+3]),size)
                        for j,size in enumerate((160,96,96,96,96,96,96,288)))
        source=images[key];q=np.zeros((16,16),np.uint8);q[1:13]=source['attrs']
        att=(q[::2,::2]+4*q[::2,1::2]+16*q[1::2,::2]+64*q[1::2,1::2]).tobytes()
        if screen[960:]!=att or h[24:]!=source['palette']:raise ValueError(('Movie colour readback',key))
        nt=np.frombuffer(screen[:960],np.uint8).reshape(30,32);error=0
        if key in ('ship','ship2'):cockpits[key]=bytearray()
        for band in range(8):
            y=3*band;names=nt[y+2:y+5];pages=regs[4*band:4*band+4]
            real=hardware[pages[names//64],names%64].reshape(-1,16)
            original=np.frombuffer(source['source_sheet'],np.uint8).reshape(-1,16)[source['grid'][y:y+3]].reshape(-1,16)
            decoded=unpack(real)
            error+=int(np.count_nonzero(decoded!=unpack(original)))
            if key in cockpits and band in (1,2,3):
                cockpits[key].extend(decoded.reshape(3,32,64)[:,10:22].tobytes())
        if error!=source['changed_palette_indices']:raise ValueError(('Epilogue tile mismatch',key))
        slots[key]={k:source[k] for k in ('source_graphics','source_names','changed_palette_indices')}
    if any(order[i+1]!=('ship2',cap) for i,(key,cap) in enumerate(order) if key=='ship'):
        raise ValueError('Cockpit pilot selection')
    if cockpits['ship']==cockpits['ship2']:raise ValueError('The two Life Force pilots share the same diagram')
    if set(seen)!=set(images):raise ValueError(('Unreachable ending graphics',set(images)-set(seen)))
    return slots

def verify_epilogue_motion(rom,labels):
    from gofer_epilogue import flybys
    from gofer_score import scc_epilogue
    def read(bank,pc,n):
        if (pc&8191)+n>8192:raise ValueError(('RC-764 operand crosses bank',pc))
        off=16+8192*bank+(pc&8191)
        return rom[off:off+n]
    def table(label,n):return read(34,labels[label],n)
    original=source()
    source_ending=original.win((26,27,29));gun=original.win((1,2,3))
    flight=[]
    for i,(initial_y,initial_x,expected) in enumerate(flybys()):
        pos=list(struct.unpack('<HH',table('gofer_origin_'+str(i),4)))
        if pos!=[initial_y,initial_x]:raise ValueError('Epilogue flight initial position')
        count=source_ending(0x8af3);dur=table('gofer_fly_time',2*count)
        dy=table('gofer_fly_dy',2*count);dyh=table('gofer_fly_dyhi',2*count)
        dx=table('gofer_fly_dx',2*count);dxh=table('gofer_fly_dxhi',2*count)
        coords=bytearray()
        for phase,(time,vy,vx) in enumerate(expected,i*count):
            sy=int.from_bytes(bytes([dy[phase],dyh[phase]]),'little',signed=True)
            sx=int.from_bytes(bytes([dx[phase],dxh[phase]]),'little',signed=True)
            if (dur[phase],sy,sx)!=(time,vy,vx):raise ValueError(('Cinematic flight segment',phase))
            for tick in range(time):
                pos=[(pos[0]+sy)&65535,(pos[1]+sx)&65535]
                coords.extend((pos[0]>>8,pos[1]>>8))
        flight.append(dict(ticks=len(coords)//2,positions_sha256=hashlib.sha256(coords).hexdigest()))
    rules=table('gofer_impact_rules',25)
    expected={i:1 for i in (*range(gun(0x65e1),gun(0x65e1)+gun(0x65e3)),gun(0x65d4),gun(0x65d7),gun(0x65da))}
    expected[gun(0x65dd)]=0
    for at in (0x65cc,0x65d0):expected[gun(at)]=2
    if rules!=bytes(expected.get(i,0) for i in range(25)):raise ValueError('Weapon impact rules')
    start,raw,signal=scc_epilogue()
    bank,addr=struct.unpack('<BH',table('gofer_voice_reference',3))
    native=read(bank,addr,len(signal))
    if native!=signal:raise ValueError('Native final SCC-to-FM effect')
    requests=read(35,labels['gofer_song_id'],labels['gofer_song_bank']-labels['gofer_song_id'])
    if not {0x4d,0x52}.issubset(requests):raise ValueError('Missing emergency sound')
    return dict(flybys=flight,starfield=verify_ending_stars(rom,labels,read),impact_classes=len(rules),
                waveform_source=hex(start),source_waveform_frames=(len(raw)-2)//34,
                fm_events=len(signal)//3,register_bytes=len(signal),native_voice_sha256=hashlib.sha256(native).hexdigest())

def verify_ending_stars(rom,labels,read):
    from gofer_stars import source_material
    from gofer_epilogue import playlist
    from gofer_tiles import unpack
    from extract_nemesis3_msx import BANKS_26
    (cy,cx),seeds,source_masks=source_material()
    source_scene=source().win(BANKS_26)
    n=source_scene(0xbc8e);limit=source_scene(0xbc7a);interval=source_scene(0xbc72)
    def table(key,length):return read(34,labels['gofer_star_'+key],length)
    xs,ys=table('sx',n),table('sy',n)
    def velocity(axis):
        lo,hi=table(axis,n),table(axis+'hi',n)
        return [int.from_bytes(bytes([a,b]),'little',signed=True) for a,b in zip(lo,hi,strict=True)]
    vx,vy=velocity('dx'),velocity('dy')
    msx_colors=(14,4,6,10,15)
    colors=[msx_colors[i] for i in table('color',n)]
    if list(zip(ys,xs,vy,vx,colors))!=seeds:raise ValueError('Star trajectories in ROM')
    code=read(34,labels['gofer_fly_begin'],labels['gofer_hide_flyby']-labels['gofer_fly_begin'])
    update=read(34,labels['gofer_fly_tick'],32)
    star_call=bytes.fromhex('a9028d008020')+struct.pack('<H',labels['gofer_stars_tick'])+bytes.fromhex('a9038d0080')
    if star_call not in update:raise ValueError('Missing timed star update')
    pages=table('pages',4);chr_start=16+rom[4]*16384
    for reg,mapper in enumerate((0xc000,0xc010,0xd000,0xd010)):
        if b'\xad'+struct.pack('<H',labels['gofer_star_pages']+reg)+b'\x8d'+struct.pack('<H',mapper) not in code:
            raise ValueError('Star CHR bank')
    masks=[]
    for i,name in enumerate(table('tiles',6)):
        if not name&1:raise ValueError('Star sprite window')
        start=chr_start+1024*pages[name//64]+16*((name&63)-1)
        pair=unpack([rom[start:start+16],rom[start+16:start+32]]).reshape(16,8)
        if not np.array_equal(pair,source_masks[i%3]*(1 if i<3 else 3)):raise ValueError('RC-764 star mask')
        if i<3:masks.append(int(np.count_nonzero(pair)))
    inks=read(2,labels['gofer_star_inks'],10)
    pilot=read(3,labels['sprite_palettes'],16)
    if inks[:5]!=bytes(pilot[i] for i in (1,5,9,13,3)) or len(set(inks[5:]))!=5:
        raise ValueError('Cinema palettes for stars and returning pilots')
    results=[]
    route=playlist(0,False)
    for reverse,keys in enumerate((('star_out','planet0','planet1','planet2','planet3'),
                                   ('star_in','recede3','recede2','recede1','recede0'))):
        ticks=sum(t for key,cap,t,_ in route if cap is None and key in keys)
        slots=[None]*limit;delay=1;seed=0;peak=0;born=0;digest=hashlib.sha256()
        sign=-1 if reverse else 1
        for _ in range(ticks):
            frame=bytearray()
            for i,star in enumerate(slots):
                if star is None:continue
                x,y,k=star;x=(x+sign*vx[k])&65535;y=(y+sign*vy[k])&65535
                ix,iy=x>>8,y>>8
                removed=(120<=ix<136 or 88<=iy<104) if reverse else (not 8<=ix<248 or iy>=192)
                slots[i]=None if removed else (x,y,k)
                if not removed:frame+=bytes((i,ix,iy,k))
            delay-=1
            if not delay:
                if None in slots:
                    seed=(seed+1)%n;i=slots.index(None);born+=1
                    slots[i]=((xs[seed] if reverse else cx)<<8,(ys[seed] if reverse else cy)<<8,seed)
                    delay=interval
                else:delay=1
            peak=max(peak,limit-slots.count(None));digest.update(bytes([len(frame)])+frame)
        if not born or peak<2:raise ValueError('No moving starfield')
        results.append(dict(ticks=ticks,emitted=born,peak=peak,positions_sha256=digest.hexdigest()))
    return dict(source='p28:BBE9-BE34',timelines=results,seed_positions=n,slots=limit,
                mask_pixels=masks,source_colors=len(msx_colors),refresh='deterministic 16-bit sequence')
