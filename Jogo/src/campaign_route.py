"""Static checks of the four native campaign handoffs and RC-764 return paths."""
import struct
from gofer_fields import source
from extract_nemesis3_msx import BANKS_19


def verify(rom,labels,field_directory,fields,report):
    def read(bank,key,n):
        addr=labels[key] if isinstance(key,str) else key
        off=addr&8191
        if not 0<=bank<64 or not 0<=n<=8192-off:raise ValueError(('Campaign pointer',bank,key,n))
        return rom[16+8192*bank+off:16+8192*bank+off+n]
    def far(rec):return struct.unpack('<BH',rec)
    def dest(op,name):return bytes([op])+struct.pack('<H',labels[name])
    def path(bank,start,end,*operations):
        code=read(bank,start,labels[end]-labels[start]);where=0
        for part in operations:
            found=code.find(part,where)
            if found<0:raise ValueError(('Campaign handoff',start,end,part.hex()))
            where=found+len(part)
    def expect(a,b,name):
        if a!=b:raise ValueError((name,a,b))
    normal=read(3,'exit_normal',28);bonus=read(3,'exit_bonus',12)
    def trace(table,start,finish,base=0):
        out=[start]
        while out[-1]!=finish:
            i=out[-1]-base
            if not 0<=i<len(table) or table[i] in out:raise ValueError(('Campaign loop',out))
            out.append(table[i])
        return out
    first=trace(normal,0,7)
    outward=trace(normal,12,26)
    home=trace(read(3,'return_exit',16),26,27,12)
    expect(first,list(range(8)),'Nemesis route')
    expect(outward,[12,14,16,19,21,23,26],'Nemesis 2 outward course')
    expect(home,report['nemesis2_homeworld']['route'],'Nemesis 2 homeward course')
    doors=[(i,b,normal[b]) for i,b in enumerate(bonus) if b!=255]
    expect(len({b for _,b,_ in doors}),4,'Nemesis bonus chambers')
    path(3,'cin_end_first','cin_interior_bridge',dest(0x4c,'start_ending'))
    start=read(40,'brief_complete',60)
    if bytes((0xa9,12,0x85,0x11)) not in start:
        raise ValueError('Nemesis 2 bridge start')
    if dest(0x20,'save_progress') not in start or dest(0x4c,'enter_room') not in start:
        raise ValueError('Nemesis 2 bridge save')
    path(46,'cin_finished','cin_menu',dest(0x4c,'latis_enter'))
    path(46,'latis_enter','gofer_save_room',bytes((0x69,27)),dest(0x20,'save_progress'),dest(0x4c,'latis_resume'))
    path(36,'lat_end_course','lat_next_order',dest(0x4c,'lat_ending'),dest(0x4c,'lat_radar'))
    path(36,'lat_film_preview','lat_ending_music',bytes((0xa9,35))+dest(0x4c,'gofer_commit'))
    path(35,'gofer_next_room','gofer_planets',dest(0x4c,'gofer_ending'),dest(0x4c,'gofer_between'),dest(0x4c,'gofer_commit'))
    path(35,'gofer_ending','gofer_final_film',bytes.fromhex('2908'))
    path(35,'gofer_final_film','gofer_caption',bytes.fromhex('c9fe'),dest(0x4c,'gofer_restore_screen'),bytes.fromhex('c9ff'),
         dest(0x4c,'gofer_commit'),bytes.fromhex('0901'),dest(0x4c,'gofer_commit'))
    path(46,'gofer_save_end','lat_fresh_state',dest(0x20,'save_progress'),bytes.fromhex('4c00e0'))
    path(35,'gofer_frame','gofer_audio',dest(0x20,'gofer_camera'),dest(0x20,'gofer_purchase'),
         dest(0x20,'gofer_door_touch'),dest(0x20,'gofer_flight_combat'),bytes.fromhex('a90a')+dest(0x20,'gofer_auxiliary'))
    src=source();logic=src.win(BANKS_19);ship=src.win((1,4,5));game=src.win((1,2,3))
    if logic.raw(0xa96c,3)!=bytes.fromhex('e73803'):
        raise ValueError('Checkpoint comparison operand')
    bounds=[read(34,'gofer_pilot_'+name,2)[1] for name in ('right','top','bottom')]
    expect(bounds,[ship(0x81e8),ship(0x81cb)-ship(0x81d3),ship(0x81d1)-ship(0x81d3)],'Pilot travel')
    expected=logic.word(0xa970)
    start=read(34,'gofer_retry_origin',labels['gofer_prime_window']-labels['gofer_retry_origin'])
    if b'\xa9'+bytes([expected])+b'\x60' not in start:raise ValueError('Retry start column')
    path(35,'gofer_purchase','gofer_prepare_hud',
         bytes((0xc9,logic(0xa960))),bytes.fromhex('a906')+dest(0x20,'gofer_auxiliary'),dest(0x4c,'gofer_pick_origin'))
    path(34,'gofer_prime_window','gofer_final_prepare',dest(0x20,'gofer_prime_event'),bytes.fromhex('c9f8'))
    main=read(35,'gofer_events',labels['gofer_strides']-labels['gofer_events'])
    if dest(0x20,'gofer_dispatch') not in main or dest(0x4c,'gofer_sector') not in main:raise ValueError('Screen entry events')
    targets=read(35,'gofer_planets',3)
    required={seed:{} for seed in range(4)}
    resumes=[]
    for idx,ref in enumerate(fields):
        stage=idx+1;f=ref['source']
        entry=read(field_directory[0],field_directory[1]+3*idx,3);bank,addr=far(entry);h=read(bank,addr,105)
        point=int.from_bytes(h[50:52],'little')
        expect(point,logic.word(0xa974+stage*2),'Checkpoint ROM source')
        if stage!=4:
            initial=f.stop
            if stage==9:initial=logic.word(0x618a)
            if not expected<=point<=initial:raise ValueError(('Checkpoint beyond first trigger',stage,point,initial))
            resumes.append(dict(stage=stage,threshold=point,start=expected,after=point))
        else:resumes.append(dict(stage=stage,boss_rush=True))
        data=read(*far(h[47:50]),len(f.doors)+2)
        for col,tag,y in struct.iter_unpack('<HBB',data[:-2]):
            kind,seed=divmod(tag,16)
            if not 8<=kind<=11:continue
            if kind<=10:expect(stage,targets[kind-8]-34,'Return to missing map')
            # x and y refer to the ship origin at exact entry contact. Apply the
            # two terrain probes from p04:991B at the same camera position.
            dy=game(0x813f)+game(0x8142);dx=game(0x814a)+game(0x814d)
            samples=[(d,sy) for sy in range(bounds[1],bounds[2]+1) if ((sy+dy-y)&255)<game(0x8144)
                     for d in range(-dx,game(0x814f)-dx)
                     if not f.walls[(sy+ship(0x991f))//8,col+d//8+1]
                     and ((d&7)>=ship(0x9928) or not f.walls[(sy+ship(0x991f))//8,col+d//8])]
            if not samples:raise ValueError(('Unreachable original hidden hatch',stage,col,y,seed))
            if kind in required[seed]:raise ValueError(('Duplicate seeded destination',stage,seed))
            required[seed][kind]=dict(stage=stage,column=col,y=y,clear_contact_positions=len(samples))
    for seed,sites in required.items():expect(set(sites),{8,9,10,11},('Missing progression item',seed))
    # Port branches preserve the middle-planet radar permutations with either
    # route. One crystal-bearing location per seed is verified independently.
    masks=read(36,'lat_masks',3);expect(list(masks),[1,2,4],'Radar mask order')
    path(36,'lat_radar','lat_ending',bytes([0xbd])+struct.pack('<H',labels['lat_masks']),
         bytes.fromhex('8a186903')+dest(0x4c,'lat_next_order'))
    radar=[]
    def choices(mask,ordered):
        if not mask:radar.append(ordered)
        for i,bit in enumerate(masks):
            if mask&bit:choices(mask^bit,ordered+[i+3])
    choices(7,[])
    if len(report['salamander']['crystal_breeze'])!=4:raise ValueError('Salamander radar sources')
    return dict(method='static cartridge readback',nemesis_stages=[i+1 for i in first],nemesis_secret_exits=doors,
                nemesis2_outward=outward,nemesis2_return=home,salamander_middle_orders=radar,
                salamander_final_routes=[[6],[7,6]],nemesis3_stages=list(range(1,12)),nemesis3_retry=resumes,
                nemesis3_map_and_ending_sites=required,completion_record=True)
