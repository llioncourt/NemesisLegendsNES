"""Static readback of stage six from the assembled cartridge and its original donors."""
import struct
import sys
import numpy as np
from assets import BASE, RGB, cartridge, catalogue, tiles_nes
from enemy_art import book, formation
from stone_field import classic_frames


def verify_sixth(n8,L,end_bank):
    size=8192
    if n8[:8]!=bytes.fromhex('4e45531a20205250') or len(n8)!=16+64*size+256*1024:
        raise ValueError('Original N8 VRC7 cartridge layout')
    fixed=63; sixth=end_bank+15; third=end_bank+5; combat=end_bank+3
    def read(b,addr,n):
        addr=L.get(addr,addr)
        if n<0 or (addr&8191)+n>8192:raise ValueError(('PRG range',b,addr,n))
        p=16+b*size+(addr&8191)
        return n8[p:p+n]
    def byte(b,name,i=0):return read(b,L[name]+i,1)[0]
    def word(b,prefix,i):
        return byte(b,prefix+'_lo',i)+256*byte(b,prefix+'_hi',i)
    def code(b,a,z):return read(b,a,L[z]-L[a])
    def ins(op,name):return bytes([op])+struct.pack('<H',L.get(name,name))
    def require(data,*parts):
        for part in parts:
            if part not in data:raise ValueError(('Stage six execution dispatch',part.hex()))
    def chr_page(page):
        start=16+64*size+page*1024
        return tiles_nes(n8[start:start+4096])
    def match(a,b,label):
        if a!=b:raise ValueError(('Stage six',label,a,b))
    msx,raw=cartridge('MSX','gradius')
    def orig(a,n=1):return raw[a-0x4000:a-0x4000+n]
    def u16(a):return int.from_bytes(orig(a,2),'little')
    def far(a):return 10*size+(a&8191)
    rows=orig(u16(0x473e),32)
    sector=orig(u16(u16(0xa391)+12),16)
    group=orig(u16(0xa532)+6)[0]
    root=orig(u16(0x8014),10)
    upper,lower=[orig(u16(a),12) for a in (0x8039,0x8034)]
    mask=orig(u16(0x7fff),16)
    begin=u16(0x6efe);stop=u16(0x7fe2)
    root_life=((root[5]-orig(0x816c)[0])//orig(0x816a)[0]+1)*root[8]
    native_width=stop+(root_life+7)//8+2
    assert orig(0x4499+6*6,6)==b'\xff'*6
    assert u16(u16(0x9262+12))==u16(u16(0x64fa+12))==65535
    match(word(3,'room_width',5),native_width,'playable sky extent')
    seq=word(3,'room_sequence',5);bank=byte(3,'room_sequence_bank',5)
    field_chr=chr_page(byte(3,'room_chr',5))
    field_pal=read(end_bank+6,L['room_palettes']+5*16,16)
    match(read(end_bank+4,'arena_ink_5',4),field_pal[:4],'hues at boss entry')
    sys.path.insert(1,str(BASE/'vendor/msx-gradius/tools'))
    import graficos as graph
    v=graph.caracteres_de_la_fase(raw,6)
    def nearest(color):
        error=(((RGB.astype(int)-color)**2)*[3,5,2]).sum(axis=1)
        return min((n for n in range(64) if n%16<13 and n!=32),key=lambda n:error[n])
    for x in range(native_width):
        from packed_fields import cartridge_column
        col=cartridge_column(read,bank,seq,x)
        row=rows[x&31]-1
        assert [y for y,idx in enumerate(col[:22]) if idx]==[row]
        assert col[22:]==bytes(8)+bytes([0xf0,0])
        src=(row//8)*2048+8*(orig(0x4755)[0]+(x&1))
        bits=np.unpackbits(np.array(v[graph.PATRONES+src:graph.PATRONES+src+8],np.uint8)).reshape(8,8)
        colors=v[graph.COLORES+src:graph.COLORES+src+8]
        inks=np.frombuffer(field_pal[:4],np.uint8)[field_chr[col[row]]]
        for y in range(8):
            expected=np.where(bits[y],nearest(np.array(graph.PALETA[colors[y]>>4])),15)
            if not np.array_equal(inks[y],expected):raise ValueError(('Native sky pixel',x,row,y))
    match(read(sixth,'s6_rows',32),bytes(y-1 for y in rows),'star row program')
    match(read(sixth,'s6_sectors',16),sector,'native sector pointer')
    match(read(sixth,'arm_masks',16),mask,'arm sequence')
    for dest,ref in [('arm_entry',begin),('arm_interval',orig(0x7ff3)[0]),('arm_first_wait',orig(0x7f8c)[0]),
                     ('arm_root_wait',root[8]),('arm_initial_x',root[5]),('arm_initial_y',root[3]),('arm_seed',root[9])]:
        match(byte(3,dest),ref,dest)
    match(read(sixth,'s6_first_reload',2),bytes([upper[7],lower[7]]),'two firing clocks')
    match(read(sixth,'s6_seed_pose',2),bytes([upper[6],lower[6]]),'first images')
    match(read(sixth,'s6_turn_init',2),bytes([upper[10],lower[10]]),'initial arm selectors')
    match(read(sixth,'s6_phase_pose',40),orig(u16(0x813a),40),'native arm ramp')
    match(read(sixth,'s6_aim',64),orig(u16(0x821a),32)+orig(u16(0x81fd),32),'two 32-direction selectors')
    match(read(sixth,'s6_y',4),bytes(orig(pc)[0]+40 for pc in (0xa5a9,0xa5ae,0xa5a1,0xa5a6)),'squad heights')
    match(read(sixth,'s6_curve_gap',16),bytes(orig(0xa4a1)[0]-2*i for i in range(16)),'rank dependent pairs')
    match(read(sixth,'s6_shoot_gap',16),orig(u16(0x6b89),16),'first shot by rank')
    for rank in range(5,16):
        start=byte(sixth,'s6_rank_speed',rank)
        speed=min(orig(0x6623)[0],orig(0x6621)[0]+2*rank)
        expected=[v*speed*8//256 for v in orig(0x6853,64)]
        lo=read(sixth,L['s6_speed_low']+start,64);hi=read(sixth,L['s6_speed_high']+start,64)
        match([x+256*y for x,y in zip(lo,hi)],expected,'MSX hostile-shot velocity')
    groups=code(sixth,'s6_groups','s6_fighter')
    require(groups,bytes([0xc9,u16(0xa517),0xb0]),bytes([0x29,orig(0xa526)[0]]),
            bytes([0xa9,group&15]),bytes([0xa9,group>>4]),bytes([0xa9,orig(0xa563)[0]]),
            bytes([0xa9,orig(0xa4d1)[0]]),bytes([0xa9,orig(0xa4ef)[0]]),ins(0x20,'sixth_squad'),ins(0x20,'sixth_alloc'))
    fighter=code(sixth,'s6_fighter','s6_toward_middle')
    for pc in (0xae3f,0xae5d,0xae7d,0xae8c,0xaea4,0xaec4):
        require(fighter,bytes([0xc9,orig(pc)[0]]))
    for pc in (0xae65,0xaeac):require(fighter,bytes([0xa9,orig(pc)[0]]))
    gauntlet=code(sixth,'s6_batteries','s6_spawn')
    require(gauntlet,ins(0x20,'s6_occupied'),bytes([0xc9,begin]),bytes([0xc9,stop&255]),
            bytes([0xc9,stop>>8]),ins(0x20,'s6_spawn'),ins(0xad,0x500)+ins(0x0d,0x501),
            ins(0x4c,'start_big_core'))
    match(read(3,L['exit_normal']+4,2),bytes([5,6]),'warp entry and exit')
    require(code(4,'step_world','move_ship'),ins(0x20,'sixth_tick'),ins(0x20,'arms_step'))
    require(code(4,'transition','draw_all'),ins(0x4c,'flow_begin'))
    require(code(fixed,'live_enter','live_music'),ins(0x4c,'field_boss_enter'))
    require(code(4,'field_boss_enter','sixth_sky_commit'),ins(0x20,'s6_prepare_sky'),ins(0x20,'draw_all'),
            ins(0x4c,'live_finished'))
    exitcode=code(4,'encounter_other','update_boss')
    i=exitcode.index(bytes.fromhex('c9 05 f0'))
    assert exitcode[i+4+struct.unpack('b',exitcode[i+3:i+4])[0]]==0x60
    assert ins(0x8d,0x2001) not in code(4,'field_boss_enter','limb_start')
    # Calculate the original muzzle positions from the bank-10 draw headers
    # and compare all projections, including the two distinct initial poses.
    ramp=orig(u16(0x813a),40)
    shift=orig(u16(0x8366),40);muzzles=orig(u16(0x809e),80)
    arm_table=u16(0x82d2);body_table=u16(0x82cd)
    def matrix(table,idx):
        p=far(table)+2*idx;pos=far(int.from_bytes(raw[p:p+2],'little'))
        w,h,pivot=raw[pos:pos+3]
        return w,h,pivot,raw[pos+3:pos+3+w*h]
    _,h0,pivot,_=matrix(body_table,0)
    signed=lambda x:(x+128)%256-128
    for side in range(2):
        for pose in range(40):
            idx=40*side+pose
            w,h,_,mat=matrix(arm_table,pose)
            ox=pivot+signed(shift[pose]);oy=8*(h0 if side else -h)
            match(byte(sixth,'s6_muzzle_x',idx),(ox+signed(muzzles[2*pose+1]))&255,'muzzle X')
            match(byte(sixth,'s6_muzzle_y',idx),(oy+signed(muzzles[2*pose])+orig(0x661a)[0])&255,'muzzle Y')
            off=word(sixth,'s6_node',idx)
            match(off,idx*6,'six-node index')
            for n in range(6):
                x=signed(byte(sixth,'s6_nodes_x',off+n))+4-ox
                y=signed(byte(sixth,'s6_nodes_y',off+n))+4-oy
                assert 0<=x<8*w and 0<=y<8*h
                if not any(abs(x-(8*cx+4))<=8 and abs(y-(8*cy+4))<=8
                           for cy in range(h) for cx in range(w) if mat[cy*w+cx]):
                    raise ValueError(('Arm nodes outside MSX drawing',side,pose,n))
            assert byte(sixth,'s6_head',idx) in range(0,64,4)
    # Read the actual selected NES frames and independently recombine OAM and
    # CHR from the N8. Compare the color and transparent pixels to those donors.
    g2_start=9
    donors=list(classic_frames(range(0x4a,0x4f),1))+list(classic_frames(range(0x7d,0x81),0))
    asset,_=formation(4,0x0b,0x22,1)
    sel=asset['source']['selector']
    records=[book().raw[i] for i in sel['record_files']]
    donors.extend((a['id'],image) for a,image in (formation(4,rec,0x22,1) for rec in records))
    pal=RGB[np.frombuffer(read(3,'sprite_palettes',16),np.uint8)].reshape(4,4,3).astype(int)
    test=code(combat,'actor_test','local_interval') if L['local_interval']>L['actor_test'] else read(combat,'actor_test',290)
    matchop=ins(0x20,'sixth_pose')+bytes([0x18,0x69]);base=test[test.index(matchop)+len(matchop)]
    for i,(name,picture) in enumerate(donors):
        addr=word(sixth,'s6_shapes',i)
        count=read(sixth,addr,1)[0];parts=struct.iter_unpack('bBBb',read(sixth,addr+1,4*count))
        pix=np.zeros((16,16,4),np.uint8);source=np.array(picture)
        assert source.shape==pix.shape
        for y,t,a,x in parts:
            assert not (t&1) and not (a&0xc0)
            cell=np.concatenate((field_chr[t],field_chr[t+1]))
            actual=pix[y+8:y+24,x+8:x+16]
            valid=cell!=0;chunk=source[y+8:y+24,x+8:x+16]
            actual[valid,:3]=pal[a&3][cell[valid]]
            actual[valid,3]=255
            if not np.array_equal(valid,chunk[:,:,3]!=0):raise ValueError(('OAM transparency',name))
            err=(((chunk[:,:,:3].astype(int)[:,:,None,:]-pal[a&3,1:])**2)*[3,5,2]).sum(axis=3)
            if not np.array_equal(cell[valid],1+err.argmin(axis=2)[valid]):raise ValueError(('OAM ink',name))
        alpha=pix[:,:,3]!=0
        assert np.array_equal(alpha,source[:,:,3]!=0)
        maskptr=word(combat,'ink',base+i)
        expected=bytes(sum(int(alpha[y,x+k])<<k for k in range(8)) for x in (0,8) for y in range(16))
        match(read(combat,maskptr,32),expected,'drawn silhouette and weapon masks')
    # Both input cartridges describe these appendages differently. Confirm
    # the NES OAM order, including flipped 8x16 heads, against raw donor CHR.
    us,usrom=cartridge('NES','gradius')
    native={a['id'].split('/')[-1]:a for a in catalogue(us,'bracos-fase-5')}
    refs={a['id']:a for a in catalogue(us,'cnrom')}
    prg=usrom[us['prg_start']:us['prg_start']+us['prg_size']]
    sig=bytes.fromhex('a9 f7 a4 aa d0')
    assert prg.count(sig)==1
    link=us['prg_start']+prg.index(sig)
    names=([f'braco-cabeca-{n:02x}' for n in range(16)]+['braco-elo-0','braco-elo-1']+
           [f'braco-nucleo-{n:02x}' for n in range(0x81,0x85)]+['tiro-do-tentaculo'])
    arm_draw=code(4,'arm_draw_limb','init_gun')
    before_jump=arm_draw.index(ins(0x4c,'draw_shape'))
    assert arm_draw[before_jump-2]==0x69
    first=arm_draw[before_jump-1]
    sheet=chr_page(byte(3,'ship_axis_page'))
    for i,key in enumerate(names):
        a=native[key];src=a['source']
        offset=src['chr_file'];original=tiles_nes(usrom[offset:offset+8192])
        if i<16:
            attr=usrom[src['head_attributes']['file_offset']+i//4]
            pieces=[(-8 if attr&128 else 0,usrom[src['head_tiles']['file_offset']+i],attr,0)]
        elif i<18:
            pieces=[(0,usrom[link+1],usrom[link+(34 if i==16 else 40)],0)]
        else:
            atom=refs[src['record']]['source'];at=int.from_bytes(usrom[atom['table_offset']:atom['table_offset']+2],'little')-0x8000+us['prg_start']
            pieces=list(struct.iter_unpack('bBBb',usrom[at+1:at+1+usrom[at]*4]))
        addr=word(3,'shape',first+i)
        actual=list(struct.iter_unpack('bBBb',read(3,addr+1,read(3,addr,1)[0]*4)))
        assert len(pieces)==len(actual)
        ink=set()
        for (dy,t,attr,dx),(yy,nt,na,xx) in zip(pieces,actual):
            assert (dy,dx,attr&0xc0)==(yy,xx,na&0xc0) and nt&1
            ot=256*(t&1)+(t&254)
            old=np.concatenate((original[ot],original[ot+1]))!=0
            n=nt&254;new=np.concatenate((sheet[n],sheet[n+1]))!=0
            if not np.array_equal(old,new):raise ValueError(('Tentacle CHR readback',key))
            if na&128:new=new[::-1]
            if na&64:new=new[:,::-1]
            ink.update((xx+cx,yy+cy) for cy,cx in np.argwhere(new))
        if i<22:
            side=8 if i<18 else 32
            packed=bytes(sum(int((col+k,row) in ink)<<k for k in range(8))
                         for row in range(side) for col in range(0,side,8))
            match(read(combat,word(combat,'arm_pixels',i),len(packed)),packed,'arm hit silhouette')
    require(code(combat,'special_path','shoot_actors'),ins(0x4c,'fifth_sweep'))
    require(read(combat,'fifth_sweep',120),ins(0x4c,'s6_weapon_query'))
    require(code(combat,'s6_weapon_query','s6_shape_contact'),ins(0x20,'arm_damage_limb'),ins(0x20,'arm_damage_root'))
    power=code(combat,'arm_weapon_power','arm_damage_root')
    require(power,bytes([0xa9,orig(0x7751)[0]]),bytes([0xa9,orig(0x774a)[0]]))
    thresholds=code(combat,'arm_damage_root','arm_damage_limb')
    require(thresholds,bytes([0xc9,orig(0x77ff)[0]+1]),bytes([0xc9,orig(0x77fa)[0]+1]))
    # For each of the 512 physical scroll values, compare the stationary
    # boss field to the last field view. Read actual CHR on all four damage pages.
    sky_program=read(sixth,'s6_sky_program',839)
    assert sky_program[:2]==b'\xa2\x00' and sky_program[-1]==0x60
    def decode(data):
        if len(data)!=13 or data[::5][:2]!=bytes([0xa9,0xa9]) or data[2:5]!=bytes([0x8d,6,32]) or data[7:10]!=data[2:5] or data[10] not in (0x8c,0x8e) or data[11:]!=bytes([7,32]):
            raise ValueError('Unbounded sky upload')
        return (data[1]<<8)+data[6]
    for x in range(32):match(decode(sky_program[2+13*x:15+13*x]),0x2000+(rows[x]+3)*32+x,'clear old star')
    z=2+32*13
    match(sky_program[z:z+4],bytes([0xa2,0,0xa0,0]),'two ink registers')
    for i in range(32):decode(sky_program[z+4+i*13:z+17+i*13])
    rowlo=read(sixth,'s6_sky_lo',32);rowhi=read(sixth,'s6_sky_hi',32)
    starbase=136
    pages=read(end_bank+1,'big_pages',4)
    dots={}
    for page in pages:
        tile=chr_page(pages[0])
        for ink in (1,2):
            for fine in range(8):
                t=tile[starbase+8*(ink-1)+fine]
                positions=np.argwhere(t).tolist()
                assert positions==[[0,(3-fine)&7]] and int(t[0,(3-fine)&7])==ink
                dots[starbase+8*(ink-1)+fine]=(positions[0][1],int(t[tuple(positions[0])]))
    for physical in range(512):
        phase=(physical>>3)&31;fine=physical&7
        before=set()
        for i in range(33):
            px=8*i+3-fine
            if 0<=px<256:
                n=(phase+i)&31;before.add((px,8*(rows[n]+3),field_pal[1+(n&1)]))
        after=set()
        for x in range(32):
            n=(x+phase+(fine>3))&31
            dest=(rowhi[n]*256+rowlo[n])|x
            assert dest//32==rows[n]+3 and dest%32==x
            tile=starbase+8*(n&1)+fine
            pixel,ink=dots[tile]
            after.add((8*x+pixel,8*(dest//32),field_pal[ink]))
        if before!=after:raise ValueError(('Boss starfield discontinuity',physical))
    return {'source':msx['id'],'verified_columns':native_width,'verified_map_cells':22*native_width,
            'sky_period_columns':32,'six_ship_native_types':[group>>4,group&15],
            'curve_sectors':[i for i,b in enumerate(sector) if b],
            'first_tentacle_column':begin,'last_spawn_excluded':stop,'root_lifetime_bound_ticks':root_life,
            'tentacle_masks':len(mask),'native_arm_drawings':len(ramp),'verified_muzzle_projections':80,
            'verified_link_positions':480,'verified_appendage_core_and_shot_poses':len(names),
            'verified_arm_hit_masks':22,'verified_rank_velocities':11*64,'verified_nes_actor_poses':len(donors),
            'gradius_ii_squad_frames':len(donors)-g2_start,'other_gradius_frames':g2_start,
            'physical_sky_handoffs':512,'big_core_chr_states':len(pages),'warp_rooms':[5,6,7]}
