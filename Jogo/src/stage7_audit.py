"""Independent cartridge readback of the stage-seven map, spawns, object art and warp."""
import struct
import sys
import numpy as np
from assets import BASE, RGB, cartridge, encode_background, pack_columns, tiles_nes
from asset_rom import sprite16, tms_pose
from asset_tile_layers import tile_image
from enemy_art import formation
from stone_field import curve_frames


def verify_seventh(n8,L,end):
    page_size=8192
    flight=4; actor=end+1; combat=end+3; third=end+5; bank=end+16
    msx,m=cartridge('MSX','gradius')
    g2,fc=cartridge('NES','gradius2')
    def equal(a,b,label):
        if a!=b:raise ValueError(('Seventh field',label,a,b))
    equal(n8[:8],bytes.fromhex('4e45531a20205250'),'N8 iNES1 VRC7')
    def read(b,p,n):
        if isinstance(p,str):p=L[p]
        offset=p&8191
        if n<0 or offset+n>8192:raise ValueError(('Bank overflow',b,p,n))
        start=16+b*page_size+offset
        return n8[start:start+n]
    def value(b,name,i=0):
        return read(b,L[name]+i,1)[0]
    def ptr(b,name,i):
        return value(b,name+'_lo',i)+256*value(b,name+'_hi',i)
    def orig(p,n=1):
        return m[p-0x4000:p-0x4000+n]
    def u16(p):
        return int.from_bytes(orig(p,2),'little')
    def span(b,start,end):
        return read(b,start,L[end]-L[start])
    def ins(op,p):
        return bytes([op])+struct.pack('<H',L.get(p,p))
    def requires(b,start,stop,*patterns):
        code=span(b,start,stop)
        for pat in patterns:
            if pat not in code:raise ValueError(('Missing cartridge path',start,pat.hex()))
    chr_start=16+n8[4]*16384
    def sheet(page):
        off=chr_start+1024*page
        return n8[off:off+4096]
    sys.path.insert(0,str(BASE/'vendor/msx-gradius/tools'))
    import graficos as g
    room=6
    start_col,end_col,stop=struct.unpack('<3H',orig(0x4499+7*6,6))
    grid=g.mapa_de_la_fase(m,7)
    width=len(grid[0])
    equal(ptr(3,'room_width',room),width,'map width')
    equal(ptr(3,'end',room),stop,'cannon entry column')
    raw_vram=g.caracteres_de_la_fase(m,7)
    tiles,attributes,native_chr,palette=encode_background(g.dibuja_mapa(raw_vram,grid))
    ids=np.asarray(grid)
    walls=(ids!=0)&(ids<orig(0x9903)[0])
    source_columns=pack_columns(tiles,attributes,walls)
    equal(read(end+6,L['room_palettes']+16*room,16),palette,'map palettes')
    bgpage=value(3,'room_chr',room);background=sheet(bgpage)[:3072]+sheet(value(3,'room_field_last',room))[:1024]
    sequence=ptr(3,'room_sequence',room)
    seqbank=value(3,'room_sequence_bank',room)
    frag_min,frag_count=orig(0x9951)[0],orig(0x9953)[0]
    code_count=[0,0]
    native_ink=set()
    for x in range(width):
        from packed_fields import cartridge_column
        record=cartridge_column(read,seqbank,sequence,x)
        equal(record[:31],source_columns[x][:31],('PPU and collision',x))
        native_ink.update(record[:22])
        fragile=sum(value(bank,'s7_frag_'+str(j),record[31])<<(8*j) for j in range(3))
        expected=0
        for y in range(22):
            code=grid[y][x]
            if frag_min<=code<frag_min+frag_count:
                expected|=1<<y
                code_count[code-frag_min]+=1
                if not record[y]:raise ValueError(('Invisible destructible tile',x,y))
        equal(fragile,expected,('breakable terrain',x))
    for tile in native_ink:
        equal(background[16*tile:16*tile+16],native_chr[16*tile:16*tile+16],('CHR terrain',tile))
    equal(orig(0x45a0,6),bytes.fromhex('cd415dcdc190'),'live actor order')
    equal(orig(0xa381,3),bytes.fromhex('cdf3ae'),'chaser before mounted gun')
    events=[];p=u16(0xaf2d)
    while u16(p)!=65535:
        lo,flags=orig(p,2)
        events.append((lo+256*(flags&1),0,40+(flags&248),(flags>>1)&3))
        p+=2
    for kind,directory in [(1,u16(0x90d5)),(2,u16(0x62dd))]:
        p=u16(directory+2*7)
        while u16(p)!=65535:
            flag=orig(p+2)[0]
            events.append((u16(p),kind,40+8*(flag&31),flag))
            p+=3
    events.sort(key=lambda e:(e[0],e[1]))
    schedule=[(value(bank,'s7_col',i)+256*value(bank,'s7_page',i),value(bank,'s7_kind',i),
               value(bank,'s7_y',i),value(bank,'s7_flags',i)) for i in range(len(events))]
    equal(schedule,events,'all same-column records and native carrier bits')
    group=orig(u16(0xa532)+7)[0]
    sector=orig(u16(u16(0xa391)+14),16)
    equal(read(end+5,L['sectors']+room*16,16),sector,'sector masks')
    equal(group,0x22,'six-ship opening')
    equal(read(third,'s7_open_y',2),bytes(orig(p)[0]+40 for p in (0xa599,0xa59e)),'opening heights')
    equal(read(bank,'s7_bursts',16),orig(0xa4aa,16),'tracker count by rank')
    equal(read(bank,'s7_waits',2),bytes(orig(p)[0] for p in (0xb01d,0xb015)),'pursuer animation delays')
    equal(read(bank,'s7_children',8),bytes(25+x-4 for x in orig(u16(0x5ef7),8)),'hatchling sequence')
    speeds=orig(u16(0xaff4),16)
    for rank in range(6,16):
        off=64*(rank-6)
        low=read(bank,L['s7_seek_low']+off,64);high=read(bank,L['s7_seek_high']+off,64)
        for i,w in enumerate(orig(0x6853,64)):
            equal(low[i]+256*high[i],w*speeds[rank]*8//256,('pursuit velocity',rank,i))
        for name,dest in [('speed','low'),('high','high')]:
            selected=value(bank,'s7_'+name+'_ptr_l',rank-6)+256*value(bank,'s7_'+name+'_ptr_h',rank-6)
            equal(selected,L['s7_seek_'+dest]+off,'rank-selected velocity pointer')
    # Decode graphics independently of stage7's packing and numbering code.
    # First identify the two physical OBJ views from the code that installs them.
    cold=span(flight,'warm_room','read_column')
    marker=bytes.fromhex('e006d002a9')
    at=cold.index(marker)+len(marker)
    objpage=cold[at]
    requires(bank,'s7_tick','s7_script',bytes([0xa9,objpage+4])+ins(0x8d,0x712b))
    from latis_fields import legacy_objects
    canonical=value(3,'ship_axis_page')
    texture=[tiles_nes(legacy_objects(n8,chr_start,objpage+j,canonical)) for j in (0,4)]
    expected=[im for _,im in curve_frames()]
    g2keys=[(6,p,0x22,1) for p in (0x16,0x18,0x17)]
    g2keys.extend((9,p,c,2) for c in (0,128) for p in (0x22,0x21,0x20,0x1f,0x1e))
    choice=formation(0x6d,64,0x23,7)[0]['source']['selector']
    g2keys.extend((0x6d,fc[p],0x23,7) for p in choice['record_files'])
    expected.extend(formation(*key)[1] for key in g2keys)
    native_count=len(expected)
    for j in (0,3):
        loc=u16(0x425a)+7*6+j
        source=u16(loc)
        g.descomprime(m,raw_vram,g.banco_de(source,g.GRAFICOS),source,0x1800+8*orig(loc+2)[0])
    source=u16(0x4285)
    g.descomprime(m,raw_vram,g.banco_de(source,g.GRAFICOS),source,u16(0x4282))
    def native_sprite(pat,ink):
        return tms_pose([(0,0,sprite16(raw_vram,pat),ink)],g.PALETA)
    expected.append(native_sprite(orig(0xafaf)[0],orig(0xafb3)[0]))
    for n in sorted(set(orig(u16(0x5ef7),8))):
        pos=5*page_size+((u16(0x48cc)+4*n)&8191)
        cells=np.frombuffer(m[pos:pos+4],np.uint8).reshape(2,2)
        expected.append(tile_image(raw_vram,cells,13,g.PALETA,True))
    template=u16(0x6af6)+4*16
    expected.append(native_sprite(orig(template+1)[0],orig(template+2)[0]))
    matrix_ptr=u16(0x61f8)
    for i in range(2):
        mat=np.frombuffer(orig(u16(matrix_ptr+2*i),16),np.uint8).reshape(4,4)
        expected.append(tile_image(raw_vram,mat,14,g.PALETA,True))
        native_masks=bytes(sum(int(0<val<orig(0x9903)[0])<<x for x,val in enumerate(row)) for row in mat)
        equal(read(bank,L['s7_hatch_wall']+4*i,4),native_masks,'hatch collision')
    # Gradius II art rule (22/12/2026): the MSX drawings derived above are
    # compared after the same redraw the build applies (g2_sprites).
    from g2_sprites import restyle_art
    expected=[im for _,im in restyle_art([("nes" if i<native_count else "msx-",im) for i,im in enumerate(expected)],
                                          palette=bytes(read(3,'sprite_palettes',16)),flips=True)]
    # Read the collision directory offset used by the actual actor dispatch.
    act=span(combat,'actor_test','local_interval')
    marker=ins(0x20,'seventh_pose')+bytes.fromhex('1869')
    maskbase=act[act.index(marker)+len(marker)]
    pal=np.frombuffer(read(3,'sprite_palettes',16),np.uint8).reshape(4,4)
    colors=RGB[pal[:,1:]].astype(np.int32)
    def check_pose(im,addr,sprites,mask_id):
        source=np.asarray(im)
        h,w,_=source.shape
        result=np.zeros_like(source)
        count=read(bank,addr,1)[0]
        for dy,t,attr,dx in struct.iter_unpack('bBBb',read(bank,addr+1,4*count)):
            if not t&1:raise ValueError('Stage 7 actor references dissolving scenery')
            p=t&254
            pix=np.vstack((sprites[p],sprites[p+1]))
            if attr&64:pix=pix[:,::-1]
            if attr&128:pix=pix[::-1]
            x=w//2+dx;y=h//2+dy
            result[y:y+16,x:x+8,3]=255*(pix!=0)
            source_part=source[y:y+16,x:x+8]
            opaque=source_part[:,:,3]!=0
            err=((source_part[:,:,:3].astype(np.int32)[:,:,None,None,:]-colors)**2*[3,5,2]).sum(axis=4)
            best=int(err.min(axis=3)[opaque].sum(axis=0).argmin())
            equal(attr&3,best,'native graphic palette')
            want=np.where(opaque,err[:,:,best].argmin(axis=2)+1,0)
            if not np.array_equal(pix,want):raise ValueError(('CHR color or orientation',mask_id,t))
        if not np.array_equal(result[:,:,3],source[:,:,3]):raise ValueError(('OAM reconstruction',mask_id))
        if mask_id is not None:
            bitmap=source[:,:,3]!=0
            want=bytes(sum(int(bitmap[y,x+k])<<k for k in range(8)) for x in (0,8) for y in range(16))
            equal(read(combat,ptr(combat,'ink',mask_id),32),want,'weapon and cockpit masks')
    for i,im in enumerate(expected):
        check_pose(im,ptr(bank,'s7_shapes',i),texture[int(i>=8)],maskbase+i if i<31 else None)
    # Common GII squad drawings live in both OBJ sets, alongside both players.
    base_marker=read(4,'flyer_pose',9)
    for record_index,idx in enumerate(dict.fromkeys(base_marker)):
        a,im=formation(3,record_index+8,0,1)
        addr=ptr(3,'shape',idx)
        pieces=list(struct.iter_unpack('bBBb',read(3,addr+1,read(3,addr,1)[0]*4)))
        for sprites in texture:
            pixels=set()
            for y,t,attr,x in pieces:
                s0=t&254;z=np.vstack((sprites[s0],sprites[s0+1]))
                if attr&64:z=z[:,::-1]
                if attr&128:z=z[::-1]
                pixels.update((x+xx,y+yy) for yy,xx in np.argwhere(z!=0))
            ink={(xx-8,yy-8) for yy,xx in np.argwhere(np.asarray(im)[:,:,3]!=0)}
            equal(pixels,ink,'shared Gradius II fighter in both OBJ windows')
    # Native gun: both muzzle states, signed spread, terminal tile patches.
    duration=u16(0x872d)
    equal(read(3,'gun_duration',2),struct.pack('<H',duration),'cannon countdown')
    equal(value(3,'gun_hp'),orig(0x8751)[0],'cannon health')
    equal(value(3,'gun_delay'),orig(0x87a5)[0],'post-cannon interval')
    equal(read(3,'gun_shot_y',2),bytes(orig(a)[0]+40 for a in (0x8777,0x877e)),'muzzle heights')
    spread=struct.unpack('<16H',orig(u16(0x876e),32))
    for i,speed in enumerate([*spread,*[(-n)&65535 for n in spread]]):
        equal(ptr(bank,'gun_vel',i),speed,('cannon spread',i))
    cell=u16(0x87d0)-0xed00
    row,col=divmod(cell,32)
    wx=stop-31+col
    address=0x2000+((wx//32)&1)*0x400+(row+4)*32+wx%32
    equal(read(3,'gun_ppu',2),address.to_bytes(2,'big'),'cannon nametable address')
    for i,pc in enumerate((0x873d,0x8799,0x879e)):
        for dy,t in enumerate(reversed(orig(pc+1,2))):
            yy=row+dy;entry=source_columns[wx]
            q=((wx//2)&1)*2+((yy//2)&1)*4
            group=(entry[25+yy//4]>>q)&3
            rgb=RGB[np.frombuffer(palette[4*group:4*group+4],np.uint8)].astype(np.int32)
            from PIL import Image
            img=Image.new('RGB',(8,8))
            g.dibuja_caracter(img.load(),raw_vram,t,0,0,yy//8)
            difference=np.asarray(img).astype(np.int32)[:,:,None,:]-rgb
            expect=(difference**2*[3,5,2]).sum(axis=3).argmin(axis=2)
            actual=tiles_nes(background)[value(3,'gun_tiles',2*i+dy)]
            if not np.array_equal(expect,actual):raise ValueError(('Cannon tiles',t))
    for p,mask in enumerate((254,252,248,240,224,192,128,0)):
        scene=sheet(value(3,'dissolve_chr',p))
        names={0}
        if stop-33+p*4<=wx<stop+3:names.update(read(3,'gun_tiles',6))
        for x in range(stop-31+p*4-2,stop+3):names.update(source_columns[x][:22])
        for tile in names:
            for k in range(16*tile,16*(tile+1)):
                n=3*(k%8)%8
                if scene[k]!=(background[k]&((mask>>n)|(mask<<(8-n)))&255):
                    raise ValueError(('Fortress visible dissolve',p,k))
    equal(sheet(value(3,'dissolve_hud'))[:1024],background[3072:],'HUD throughout dissolve')
    # Verify actual call sites and native bounds on all three field entrances.
    equal(value(3,'exit_normal',5),6,'arrival from sixth stage')
    equal(value(3,'exit_normal',6),7,'ordinary exit to eighth stage')
    equal(value(3,'exit_bonus',6),orig(0x6f25)[0]-1,'secret exit')
    equal(value(3,'exit_normal',11),orig(0x6fb8)[0]-1,'return from secret stage')
    equal(ptr(3,'gate_col',5),u16(0xb0b9),'secret entry column')
    equal(value(3,'gate_y',5),orig(0xb0be)[0]+40,'secret target height')
    equal(ptr(3,'bonus_end',6),u16(0xb11a),'bonus warp threshold')
    requires(4,'step_world','move_ship',ins(0x20,'seventh_tick'),ins(0x20,'secret_contact'))
    requires(bank,'s7_tick','s7_script',ins(0x20,'seventh_rank'),ins(0x20,'seventh_groups'),ins(0x20,'s7_script'),ins(0x4c,'s7_hatch_step'))
    requires(third,'s4_sector_tick','s4_walkers',ins(0xb9,L['sectors']),ins(0x20,'fourth_fliers'))
    requires(third,'field_open_groups','s3_sector',ins(0xb9,'s7_open_y'))
    requires(bank,'s7_script','s7_claim',ins(0x20,'s7_hatch_install'),ins(0x20,'s7_chaser'),ins(0x20,'s7_mount'))
    requires(bank,'s7_actor','s7_pursuit',ins(0x20,'s7_child'),ins(0x20,'s7_pursuit'),ins(0x20,'s7_projectile'))
    requires(bank,'s7_pursuit','s7_stop',bytes([0xa9,orig(0xafdB)[0]]),ins(0x4c,'s7_aim'))
    requires(bank,'s7_hatch_step','s7_child',bytes([0xa9,20]),ins(0x20,'s7_claim'))
    requires(flight,'gun_step','paint_gun',ins(0x20,'blast_spawn'),ins(0x4c,'s7_cannon_shot'),ins(0x4c,'start_dissolve'))
    requires(flight,'start_dissolve','dissolve_step',bytes.fromhex('a9018544'),ins(0x4c,'bolts_clear'))
    requires(end+6,'flow_scroll','flow_right',ins(0x20,'flow_fortress_dissolve'))
    requires(end+6,'flow_fortress_dissolve','flow_draw_stars',ins(0xbd,'dissolve_chr'))
    requires(flight,'encounter_end','update_boss',ins(0x4c,'init_gun'))
    requires(flight,'transition','draw_all',ins(0x4c,'flow_begin'))
    requires(3,'flow_mount','flow_erase_vblank',ins(0x20,'warm_room'))
    requires(3,'rock_break','rock_paint',ins(0x20,'s7_break_mask'))
    requires(flight,'field_wall','bit_masks',ins(0x4c,'s7_wall'))
    return {'rom_msx':msx['sha256'],'rom_gradius_ii':g2['sha256'],'map_columns':width,'map_cells':width*22,
            'terrain_start':start_col,'terrain_end':end_col,'cannon_column':stop,'sectors':list(sector),
            'chasers':sum(e[1]==0 for e in events),'mounted_guns':sum(e[1]==1 for e in events),
            'hatches':sum(e[1]==2 for e in events),'destructible_cells_by_character':dict(zip(('61','62'),code_count)),
            'verified_object_poses':len(expected)+3,'gradius_ii_poses':len(g2keys)+3,
            'ranked_pursuit_vectors':640,'cannon_spread_vectors':32,'normal_exit_stage':8,
            'secret_exit_stage':12,'warp_return_stage':8,'verification':'direct PRG/CHR readback'}
