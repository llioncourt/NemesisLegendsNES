"""Read the assembled PRG directories and both CHR pattern tables with no CPU emulation."""
from functools import lru_cache
import struct
import numpy as np
from planet_one import Planet
from planet_three import source
from assets import RGB,sequel_readers,tiles_nes


def verify_ruins(rom,labels,end,rooms,report):
    p=Planet();_,_,_,V=sequel_readers()
    sc=end+22;ai=end+21;chr0=16+16384*rom[4]
    def read(b,addr,n):
        if isinstance(addr,str):addr=labels[addr]
        assert (addr&8191)+n<=8192
        off=16+b*8192+(addr&8191)
        return rom[off:off+n]
    def val(b,name,i=0):
        return read(b,labels[name]+i,1)[0]
    def ptr(b,name,i):
        return val(b,name+'_lo',i)+256*val(b,name+'_hi',i)
    forms,placements,events,treasures=source(p)
    names=report.pop('sources')
    for name,values in names.items():
        bank=sc if name.startswith(('p3_initial','p3_native','p3_broken','p3_flags','p3_left','p3_high','p3_w','p3_h','p3_lanes',
                    'p3_basewall','p3_ink','p3_form_','p3_run_','p3_prize_points')) else ai
        if name.startswith('p3_hatch_'):bank=ai
        assert read(bank,name,len(values))==bytes(values),name
    page=val(3,'room_chr',16)
    assert page==val(3,'room_chr',18)
    bg=rom[chr0+page*1024:chr0+page*1024+4096]
    obj=val(3,'sequel_sprite_page')
    sheet=rom[chr0+obj*1024:chr0+obj*1024+4096]
    sv=V.de_la_fase(3)
    @lru_cache(None)
    def native(code,band):
        a=2048*band+8*code
        bits=np.unpackbits(np.array(sv[V.DIBUJOS+a:V.DIBUJOS+a+8],np.uint8)).reshape(8,8)
        inks=np.array(sv[V.COLORES+a:V.COLORES+a+8])[:,None]
        return np.packbits(np.where(bits,inks>>4,inks&15)>1,axis=1).tobytes()
    @lru_cache(None)
    def drawn(i):
        block=bg[16*i:16*i+16]
        return bytes(a|b for a,b in zip(block,block[8:]))
    def original(a,n):
        at=13*8192+a-0x6000
        return p.rom[at:at+n]
    native_ids=read(sc,'p3_native',len(names['p3_native']))
    total=0
    for ri,(slot,stage) in enumerate(((16,3),(18,9))):
        first,last,endcol=struct.unpack('<3H',p.block(1,0x6986+6*stage,6))
        low=p.word(13,0x7900+2*stage)
        limit=p.block(0,0x494a+stage,1)[0];tiles=p.word(0,0x5557+stage*2)
        seq=ptr(3,'room_sequence',slot);bank=val(3,'room_sequence_bank',slot)
        stars=p.block(0,0x49e8,32);solid=p.block(1,0x697a+stage,1)[0]
        for x in range(endcol+1):
            if first<=x<last:
                dx=x-first
                column=[]
                for n in original(low+6*(dx//4),6):
                    if n<4:chars=original(0x6000+16*n,16)
                    elif n<4+limit:chars=original(tiles+16*(n-4),16)
                    else:chars=original(tiles+16*limit+8*(n-4-limit),8)+bytes(8)
                    column.extend(chars[dx%4::4])
                column=column[:22]
            else:column=[254+(stars[x%32]&1) if y+1==stars[x%32] else 0 for y in range(22)]
            from packed_fields import cartridge_column
            rec=cartridge_column(read,bank,seq,x)
            assert all(drawn(t)==native(c,y//8) for y,(t,c) in enumerate(zip(rec,column))),(stage,x)
            assert int.from_bytes(rec[22:25],'little')==sum(int(0<c<solid)<<y for y,c in enumerate(column))
            lane=val(sc,'p3_lanes'+str(ri),x);a=ptr(sc,'p3_run',lane)
            ids=[i+(len(placements[0]) if ri else 0) for i,(left,y,k,_,hp) in enumerate(placements[ri])
                 if left<=x<left+forms[k][0]]
            assert read(sc,a,len(ids)+1)==bytes([*ids,255])
            total+=1
        for left,y,k,fl,hp in placements[ri]:
            for form in {k,(k+3 if 5<=k<=7 else k-3 if 11<=k<=13 else 18 if k==19 else k)}:
                w,h,data=forms[form]
                assert bytes(native_ids[i] for i in read(sc,ptr(sc,'p3_form',form),w*h))==data
                for top in range(y,23-h if k<=10 else y+1):
                    for dy in range(h):
                        for c in data[dy*w:dy*w+w]:
                            assert drawn(val(sc,'p3_ink'+str((top+dy)//8),native_ids.index(c)))==native(c,(top+dy)//8)
    for i,pose in enumerate(report.pop('poses_raw')):
        a=ptr(ai,'p3_shapes',i);n=read(ai,a,1)[0]
        got=list(struct.iter_unpack('bBBb',read(ai,a+1,4*n)))
        assert got==pose
        image=np.zeros((16,16),bool)
        for dy,t,flags,dx in got:
            table=sheet if t&1 else bg
            b=table[(t&254)*16:(2+(t&254))*16]
            px=np.unpackbits(np.frombuffer(b,np.uint8)).reshape(2,2,8,8).any(1).reshape(16,8)
            if flags&64:px=px[:,::-1]
            if flags&128:px=px[::-1]
            image[dy+8:dy+24,dx+8:dx+16]|=px
        assert read(ai,ptr(ai,'p3_masks',i),32)==np.packbits(image,axis=1,bitorder='little').T.tobytes()
    from planet_two_boss import battle_pixels
    assert p.block(1,0x7adf,2)==bytes.fromhex('2e04')
    boss2=battle_pixels(2);boss3=battle_pixels(3)
    assert np.array_equal(boss2[1],boss3[1]) and boss2[2:]==boss3[2:]
    assert read(end+20,'p2_desc',10)==boss3[2]
    assert val(3,'exit_normal',14)==16 and read(3,labels['exit_normal']+16,3)==bytes([19]*3)
    assert ptr(3,'checkpoint',16)==p.word(1,0x6950)-31
    assert val(3,'exit_bonus',16)==18 and ptr(3,'bonus_end',16)==rooms[16]['end']
    # The same starfield and ring phase feed the boss arena from both planets.
    assert rooms[14]['end']==rooms[16]['end']
    assert [row[-32:] for row in rooms[14]['grid']]==[row[-32:] for row in rooms[16]['grid']]
    assert val(3,'field_biases',16)==val(3,'field_biases',14)
    assert all(x+forms[k][0]<=480 for x,_,k,_,_ in placements[0])
    assert val(end+5,'live_stage_slot',16)==7
    # Recreate every star pixel through the two real NES palette lookups, including
    # the right edge that the live display list leaves until its last vblank.
    palette=read(end+6,labels['room_palettes']+16*16,16)
    terrain=read(end+4,'arena_ink_16',4)
    colors=RGB.astype(int)
    dist=((colors[:,None]-colors[np.frombuffer(terrain,np.uint8)])**2*[3,5,2]).sum(2)
    dist[:,0]=1<<28
    for k in range(1,4):
        if terrain[k]==15:dist[:,k]=1<<28
    nearest=dist.argmin(1);nearest[15]=0
    a=labels['arena_field_16'];scene=bytearray()
    while True:
        count=read(end+4,a,1)[0]
        if not count:break
        scene.extend(read(end+4,a+1,1)*count);a+=2
    assert len(scene)==26*32
    registers=read(3,'p2_chr_pages',4)
    arena=tiles_nes(b''.join(rom[chr0+1024*k:chr0+1024*(k+1)] for k in registers))
    field=tiles_nes(bg)
    for x,rec in enumerate(rooms[16]['columns'][-32:]):
        for y,t in enumerate(rec[:22]):
            shift=2*((x//2)&1)+4*((y//2)&1)
            group=(rec[25+y//4]>>shift)&3
            inks=np.frombuffer(palette[4*group:4*group+4],np.uint8)
            assert np.array_equal(nearest[inks[field[t]]],arena[scene[(y+4)*32+x]]),(x,y,'arena seam')
    # Check the gun positions and flags independently against the bank-14 lists.
    for slot,stage in ((16,3),(18,9)):
        first=val(3,'mount_start',slot-12);last=val(ai,'mount_end',slot-12)
        guns=list(p.records(14,p.word(14,0x9554+2*stage),3))
        assert last-first==len(guns)
        for i,(lo,hi,fl) in enumerate(guns,first):
            assert ptr(ai,'mount_col',i)==lo+256*hi
            assert val(ai,'mount_y',i)==40+8*(fl&31)
            assert val(ai,'mount_side',i)==(5 if fl&32 else 0)
            assert val(ai,'mount_drop',i)==(1+(fl>>7) if fl&64 else 0)
    # Each fixed enemy record is four bytes; repeated columns carry independent spawns.
    records=list(p.records(14,p.word(14,0x9a6d),4))
    for i,(lo,flags,kind,y) in enumerate(records):
        assert ptr(ai,'p3_event',i)==lo+256*(flags&3)
        assert val(ai,'p3_event_side',i)==flags>>2
        assert val(ai,'p3_event_k',i)==kind&63
        assert val(ai,'p3_event_y',i)==y+40
        assert val(ai,'p3_event_drop',i)==(2 if kind&128 else int(bool(kind&64)))
        if kind&63==2:
            gate=val(ai,'p3_event_gate',i)
            assert val(sc,'p3_initial_y',gate)==(y+(-16 if y<88 else 16))//8
            oriented=p.block(11,(0xb98f if y<96 else 0xb993),4)
            f=ptr(sc,'p3_form',val(sc,'p3_initial_k',gate))
            assert bytes(native_ids[t] for t in read(sc,f,4))==oriented[::2]+oriented[1::2]
    native_sectors=p.block(14,p.word(14,0x99cd),16)
    assert read(ai,'p3_sectors',16)==native_sectors
    assert {v>>4 for v in native_sectors}|{v&15 for v in native_sectors}=={0,1,6}
    assert read(ai,'p3_turns',12)==p.block(3,0xbb84,12)
    assert rom[:4]==b'NES\x1a' and ((rom[6]>>4)|(rom[7]&240))==85
    return dict(report,verified_world_columns=total,scheduled_actors=len(events),hidden_route_pickups=len(treasures),
                boss_health=p.block(11,0xad46,1)[0]+1,
                visual_validation='N8 PRG/CHR readback against SCREEN 2 and OAM silhouettes')

