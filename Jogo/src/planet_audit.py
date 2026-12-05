"""Independent readback of the outbound planet and the chapter bridge in an assembled N8 image."""
from functools import lru_cache
import struct
import numpy as np
from assets import cartridge, sequel_readers
from asset_rom import sprite16
from enemy_art import formation


def verify_planet(n8,labels,end,upper_page,split):
    msx,src=cartridge('MSX','gradius2')
    nes,_=cartridge('NES','gradius2')
    def eq(a,b,what):
        if a!=b:raise ValueError(('Nemesis 2 cartridge readback',what,a,b))
    def old(bank,pc,n):
        i=bank*8192+(pc&8191)
        return src[i:i+n]
    def ptr(bank,pc):
        return int.from_bytes(old(bank,pc,2),'little')
    def records(bank,pc,n):
        while ptr(bank,pc)!=65535:
            yield old(bank,pc,n)
            pc+=n
    field_bank=end+18;tile_bank=end+19
    def prg(b,pc,n):
        pc=labels.get(pc,pc)
        assert (pc&8191)+n<=8192
        start=16+b*8192+(pc&8191)
        return n8[start:start+n]
    def entry(b,name,index):
        return prg(b,labels[name]+index,1)[0]
    def address(b,name,index):
        return entry(b,name+'_lo',index)+256*entry(b,name+'_hi',index)
    def op(code,label):
        return bytes([code])+struct.pack('<H',labels[label])
    def contains(b,start,last,sequence):
        if sequence not in prg(b,start,labels[last]-labels[start]):
            raise ValueError(('Unconnected cartridge routine',start,sequence.hex()))
    def vectors(b,name,n):
        return list(prg(b,name,n))
    eq(n8[:8],bytes.fromhex('4e45531a20205250'),'original N8 iNES mapper 85 and battery')
    eq(len(n8),16+(512+256)*1024,'cartridge size')
    # Independent reproduction of the p00:48F1 4x4/4x2 decoder, through the three mapper windows.
    def imagebyte(pc,n):
        return old(13+(pc-0x6000)//8192,pc,n)
    start=ptr(13,0x7902);stop=ptr(13,0x7904)
    table=ptr(0,0x5559);short=old(0,0x494b,1)[0]
    first,last,limit=struct.unpack('<HHH',old(1,0x698c,6))
    star=old(0,0x49e8,32)
    direct=[[254+(star[x&31]&1) if y+1==star[x&31] else 0 for y in range(22)]
            for x in range(limit+1)]
    count=0
    for at in range(start,stop,6):
        blocks=imagebyte(at,6)
        for dx in range(4):
            col=[]
            for block_id in blocks:
                if block_id<4:data=imagebyte(0x6000+16*block_id,16)
                elif block_id<short+4:data=imagebyte(table+16*(block_id-4),16)
                else:data=imagebyte(table+16*short+8*(block_id-4-short),8)+bytes(8)
                col.extend(data[dx::4])
            if first+count<last:direct[first+count]=col[:22]
            count+=1
    eq(count,last-first,'terrain columns')
    limit_id=old(1,0x697b,1)[0]
    room_seq=address(3,'room_sequence',12)
    seq_bank=entry(3,'room_sequence_bank',12)
    bg=entry(3,'room_chr',12)
    chr_start=16+n8[4]*16384
    def chrdata(page,n=1024):return n8[chr_start+1024*page:chr_start+1024*page+n]
    chrs=[chrdata(bg,4096)]
    chrs.append(chrs[0][:2048]+chrdata(upper_page)+chrs[0][3072:])
    eq(chrs[0][190*16:],chrs[1][190*16:],'HUD, effects, bank seam')
    B,D,T,V=sequel_readers();eq(bytes(B.ROM),src,'MSX graphics source')
    v=V.de_la_fase(1)
    @lru_cache(None)
    def original_ink(c,band):
        a=band*2048+c*8
        colors=np.array(v[V.COLORES+a:V.COLORES+a+8])
        marks=np.unpackbits(np.array(v[V.DIBUJOS+a:V.DIBUJOS+a+8],np.uint8)).reshape(8,8)
        return np.packbits(np.where(marks,colors[:,None]>>4,colors[:,None]&15)>1,axis=1).tobytes()
    @lru_cache(None)
    def final_ink(bank,idx):
        b=chrs[bank][16*idx:16*idx+16]
        return bytes(a|c for a,c in zip(b[:8],b[8:]))
    def check_tile(x,y,c,tile):
        banks=[bank for bank,shown in enumerate((x<split+33,x>=split)) if shown]
        for b in banks:eq(final_ink(b,tile),original_ink(c,y//8),('tile',b,x,y,c))
    for x,original in enumerate(direct):
        from packed_fields import cartridge_column
        data=cartridge_column(prg,seq_bank,room_seq,x)
        eq(int.from_bytes(data[22:25],'little'),sum(int(0<c<limit_id)<<y for y,c in enumerate(original)),('collision',x))
        for y,c in enumerate(original):
            check_tile(x,y,c,data[y])
    eq(address(3,'checkpoint',12)+31,ptr(1,0x694c),'checkpoint')
    eq(address(3,'end',12),limit,'boss trigger')
    scripted=[(a+256*(b&3),25 if c&63==2 else 24,b>>2,40+y,c>>6) for a,b,c,y in records(14,ptr(14,0x9a69),4)]
    mounts=[(a+256*b,7,c,40+8*(c&31),(1+(c>>7)) if c&64 else 0) for a,b,c in records(14,ptr(14,0x9556),3)]
    events=sorted(mounts+scripted,key=lambda e:e[0])
    for i,want in enumerate(events):
        got=(address(field_bank,'n2_col',i),*(entry(field_bank,k,i) for k in ('n2_kind','n2_property','n2_y','n2_drop')))
        eq(got,want,('placement',i))
    for key,b,pc,n in [('n2_sectors',14,ptr(14,0x99c9),16),('n2_count',1,0x700a,16),('n2_track_y',1,0x7006,4),
                        ('n2_walk_y',1,0x7055,8),('n2_seek_y',1,0x7240,8),('n2_carry',1,0x6f22,16),
                        ('n2_rotor_reload',11,0xb2a8,16),('n2_port_delay',11,0xb997,8),('n2_fan_angles',11,0xbabb,6)]:
        eq(prg(field_bank,key,n),old(b,pc,n),key)
    hatch=[(a+256*(b&7),(b&248)//8,6,3,(c>>5)&3) for a,b,c in records(12,ptr(12,0xba14),3)]
    rotor=[(a+256*(b&63),4,4,14,b&192) for a,b,d in records(11,0xb179,3)]
    doors=[(x,(y-40+(-16 if y-40<88 else 16))//8,2,2,side) for x,t,side,y,_ in scripted if t==25]
    features=hatch+rotor+doors
    lanes=[255]*len(direct);dynamic_cells=0
    for i,(left,top,w,h,side) in enumerate(features):
        eq((entry(tile_bank,'np_left',i)+256*entry(tile_bank,'np_left_hi',i),
            *(entry(tile_bank,k,i) for k in ('np_top','np_width','np_height','np_flags'))),(left,top,w,h,side),('installation',i))
        if i<4:
            ids=[3*side,3*side+1,3*side+2,6+side]
            frames=[]
            for t in ids:
                orig=old(15,ptr(15,0xb661+2*(0x15+t)),18)
                eq(prg(tile_bank,labels['np_hatch']+18*t,18),orig,('hatch',t))
                frames.append(orig)
        elif i<12:
            direction=old(11,0xb179+3*(i-4)+2,1)[0]
            eq(entry(field_bank,'n2_rotor_dir',i-4),direction,('rotor',i))
            frames=[]
            for t in range(3):
                orig=old(11,ptr(11,0xb362+2*t),56)
                eq(prg(tile_bank,labels['np_rotor']+56*t,56),orig,('rotor pattern',t))
                for k in ([direction] if side&64 else range(14)):
                    frames.append(orig[k*4:]+orig[:k*4])
        else:
            raw=old(11,0xb987+4*(1-side),4)
            eq(prg(tile_bank,labels['np_gate']+4*(1-side),4),raw,('door',i))
            frames=[bytes((raw[0],raw[2],raw[1],raw[3]))]
        for dx in range(w):lanes[left+dx]=i
        for frame in frames:
            for pos,c in enumerate(frame):
                dy,dx=divmod(pos,w);y=top+dy
                tile=entry(tile_bank,'np_ink'+str(y//8),c)
                check_tile(left+dx,y,c,tile)
                dynamic_cells+=1
    eq(vectors(tile_bank,'np_lane',len(lanes)),lanes,'column to installation')
    # Recompose the actual NES 8x16 pairs and compare with fresh donor drawings and hit masks.
    from latis_fields import sequel_objects
    obj=sequel_objects(n8,labels)
    expected=[]
    for actor,attrs,stage,ids in [(3,(0,),1,(8,9,10)),(12,(0x22,0xa2),3,range(0x31,0x37)),(6,(0x22,),1,(0x16,0x18,0x17))]:
        for attr in attrs:
            for rec in ids:
                _,im=formation(actor,rec,attr,stage)
                yy,xx=np.asarray(im)[:,:,3].nonzero()
                expected.append({(x-im.width//2,y-im.height//2) for x,y in zip(xx,yy)})
    spr=V.sprites_de_la_fase(1)
    for pat in (0xf8,0xfc,0xa4,0xa8,0xac,0xb0,0xf0,0xf4,0xec):
        raw=sprite16(spr,pat)
        b=np.unpackbits(np.frombuffer(bytes(raw),np.uint8)).reshape(2,16,8)
        yy,xx=np.concatenate((b[0],b[1]),axis=1).nonzero()
        expected.append({(x-8,y-8) for x,y in zip(xx,yy)})
    for i,want in enumerate(expected):
        pc=address(field_bank,'n2_shapes',i)
        n=prg(field_bank,pc,1)[0];found=set()
        for dy,t,attr,dx in struct.iter_unpack('bBBb',prg(field_bank,pc+1,4*n)):
            eq(t&1,1,'OBJ pattern table')
            for y in range(16):
                row=15-y if attr&128 else y
                a=(t&254)*16+16*(row//8)+(row&7)
                bits=obj[a]|obj[a+8]
                for x in range(8):
                    if bits&(1<<(x if attr&64 else 7-x)):found.add((dx+x,dy+y))
        eq(found,want,('actor silhouette',i))
        mask=bytes(sum(1<<(x&7) for x in range(half,half+8) if (x,y) in want)
                   for half in (-8,0) for y in range(-8,8))
        eq(prg(field_bank,address(field_bank,'n2_masks',i),32),mask,('collision mask',i))
    contains(4,'start_wave','ground_wall',op(0x4c,'planet_column_event'))
    contains(4,'update_enemies','turning_fighter',op(0x20,'planet_actor'))
    contains(4,'game_nmi','game_rti',op(0x20,'planet_chr_vblank'))
    contains(4,'planet_chr_vblank','planet_tick',bytes((0xa9,upper_page,0xd0)))
    contains(4,'planet_chr_vblank','planet_tick',bytes((0xc9,split)))
    contains(4,'step_world','move_ship',op(0x20,'planet_tick'))
    contains(end,'ending_step','ending_screen',op(0x4c,'brief_step'))
    contains(end,'brief_step','brief_open_scene',bytes.fromhex('a90a8d0006'))
    contains(end,'brief_step','brief_open_scene',op(0x4c,'cin_pilot_bridge'))
    contains(end+6,'cin_finished','cin_menu',op(0x4c,'cin_launch_bridge'))
    contains(3,'cin_launch_bridge','theater_brief_bridge',bytes.fromhex('a90b8d0006'))
    contains(end,'brief_complete','sequel_music',op(0x4c,'enter_room'))
    contains(end,'sequel_encounter','core_start',bytes((0xc9,12)))
    nav=old(10,0xb0e1,90)
    for i in range(30):
        _,x,y=nav[3*i:3*i+3]
        eq(address(end,'brief_nav',i),0x2060+32*y+x,('star chart',i))
    # Read both the blank launch and the chapter crest as real PPU data.
    def panel(i):
        b=entry(end,'brief_bank',i);a=address(end,'brief',i)
        from flight_briefing import read_pose
        patch=(entry(end,'brief_patch_bank',i),address(end,'brief_patch',i))
        return read_pose(prg,(b,a),patch)
    title=entry(end,'brief_first',10);launch=entry(end,'brief_first',11)
    source,vr=T.pantalla(False,True)
    source_logo=np.asarray(D.pinta(source,vr).crop((0,16,256,96))).any(axis=2)
    curve=[]
    for i in range(title,launch):
        nt=panel(i)
        page=chrdata(entry(end,'brief_chr',i),4096)
        curve.append(sum(any(page[t*16:t*16+16]) for t in nt[:960]))
    if curve!=sorted(curve) or curve[-1]<100 or curve[0]>=curve[-1]:raise ValueError(('logo reveal',curve))
    nt=panel(launch-1)
    bg=chrdata(entry(end,'brief_chr',launch-1),4096)
    planes=np.unpackbits(np.frombuffer(bg,np.uint8)).reshape(256,2,8,8)
    emitted=planes.any(axis=1)[np.frombuffer(nt[:960],np.uint8).reshape(30,32)].transpose(0,2,1,3).reshape(240,256)
    eq(emitted[64:144,:].tobytes(),source_logo.tobytes(),'original title crest pixels')
    eq(panel(launch)[:960],bytes(960),'launch starfield')
    return dict(source_msx=msx['sha256'],source_gradius_ii=nes['sha256'],world_columns=len(direct),
                terrain_cells_checked=len(direct)*22,visible_structure_cells_checked=dynamic_cells,
                graphical_poses_checked=len(expected),event_records=len(events),sector_records=16,
                native_star_chart_markers=30,chapter_logo_reveal=curve,checkpoint_column=ptr(1,0x694c),
                verification='Static readback of the compiled N8 image against both cartridges')
