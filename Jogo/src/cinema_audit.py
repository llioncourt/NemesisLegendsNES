"""Inspect the published PRG paths and reconstruct every cinematic tile from the N8 image."""
from hashlib import sha256
import json
import struct

from assets import BASE,cartridge,catalogue
from flight_briefing import read_panel


def verify_cinema(rom,labels,end,proof,rooms,requests):
    row,msx=cartridge('MSX','gradius2')
    flow=end+6
    chr_offset=16+16384*rom[4]

    def require(value,detail):
        if not value:raise ValueError(('Nemesis 2 cinematic readback',detail))

    def prg(bank,addr,count):
        if isinstance(addr,str):addr=labels[addr]
        require(0<=bank<rom[4]*2 and 0<=count<=8192-(addr&8191),('PRG window',bank,addr,count))
        start=16+bank*8192+(addr&8191)
        return rom[start:start+count]

    def entry(name,i,bank=flow):
        return prg(bank,labels[name]+i,1)[0]

    def pointer(name,i):
        return entry(name+'_lo',i)+256*entry(name+'_hi',i)

    def ref(op,name):
        return bytes([op])+struct.pack('<H',labels[name])

    def code(bank,first,last,needle):
        require(needle in prg(bank,first,labels[last]-labels[first]),('missing path',first,needle.hex()))

    def source(bank,pc,n):
        at=8192*bank+(pc&8191)
        return msx[at:at+n]

    require(sha256(msx).hexdigest()==proof['msx']==row['sha256'],'selected MSX cart')
    bases=[];changes=[];represented=[];checks=0;most_batches=0
    total=proof['frames'];group_count=proof['groups']
    for g in range(group_count):
        base=read_panel(prg,entry('cin_base_bank',g),pointer('cin_base',g))
        addr=pointer('cin_cells',g);bank=entry('cin_cells_bank',g)
        count=entry('cin_variables',g)
        require(prg(bank,addr,1)==bytes([count]),('patch length',g))
        offsets=[a-0x2000 for (a,) in struct.iter_unpack('>H',prg(bank,addr+1,count*2))]
        require(all(0<=i<1024 for i in offsets) and len(set(offsets))==count,('PPU address list',g))
        require(entry('cin_blank_tile',g)==base[0],('palette commit dummy',g))
        require(entry('cin_group_of',entry('cin_first_frame',g))==g,('base pose',g))
        bases.append(base);changes.append(offsets)
    for i,(expected,pages) in enumerate(proof['expected']):
        group=entry('cin_group_of',i)
        regs=[entry('cin_chr'+str(reg),group) for reg in range(4)]
        require(regs==pages and max(regs)<rom[5]*8,('CHR pages',i))
        offsets=changes[group]
        data=prg(entry('cin_ink_bank',i),pointer('cin_ink',i),16+len(offsets))
        screen=bytearray(bases[group])
        for j,tile in zip(offsets,data[16:]):screen[j]=tile
        screen[1024:]=data[:16]
        require(bytes(screen)==expected,('RLE/nametable/palette',i))
        art=b''.join(rom[chr_offset+1024*p:chr_offset+1024*(p+1)] for p in regs)
        raster=sha256(b''.join(art[t*16:t*16+16] for t in screen[:960])).digest()
        require(raster==proof['pixels'][i],('decoded cartridge tiles',i))
        require(all(v<64 for v in data[:16]),('palette index',i))
        for other,(prior,_) in enumerate(proof['expected']):
            if entry('cin_group_of',other)!=group:continue
            # Either nametable can hold any earlier pose in this shot.
            prior=bytearray(prior)
            delta=[(j,tile) for j,tile in zip(offsets,data[16:]) if prior[j]!=tile]
            most_batches=max(most_batches,(len(delta)+23)//24)
            for first in range(0,len(delta),24):
                for j,tile in delta[first:first+24]:prior[j]=tile
            prior[1024:]=data[:16]
            require(prior==screen,('non-reversible nametable delta',other,i))
            checks+=1
        represented.append(group)
    order=proof['order'];cues={};timing={}
    sounds=(0x3e,0x37,0x37,0x37,0x40,0x41,0x3f,0x40,0x41,None,0x38)
    orders=['latis_opening',*(f'latis_{s}' for s in range(1,8)),*(f'latis_{s}_jp' for s in (3,4,5))]
    sounds+=tuple(None for _ in orders)
    for i,name in enumerate(order):
        seq=proof['scripts'][name]
        addr=pointer('cin_script',i)
        require(addr==labels['cin_seq_'+name],('script pointer',name))
        raw=prg(flow,addr,len(seq))
        require(raw==seq and raw[-1]==255,('script data',name))
        records=list(struct.iter_unpack('<BBBBH',raw[:-1]))
        for frame,alt,mask,threshold,duration in records:
            require(duration>0 and (frame<total or frame in range(240,246)),('invalid cue',name,frame))
            require(not mask or (0<threshold<=mask and alt<total),('alternate',name,alt))
        require(entry('cin_sound',i)==(255 if sounds[i] is None else requests.index(sounds[i])),('native music route',name))
        timing[name]=sum(r[-1] for r in records);cues[name]=len(records)
    def word(bank,pc):return int.from_bytes(source(bank,pc,2),'little')
    require(cues['crystal']==34 and timing['crystal']==33+source(11,0xa33f,1)[0], 'crystal pattern passes and final hold')
    require(timing['intro_jp']==word(10,0xa628),'Japanese prologue clock')
    require(timing['ending_en']==timing['ending_jp']==word(10,0xbb70),'two ending clocks')
    require(timing['afterword']==48+word(0,0x59b3)+256,'post-credits prompt and original timeout')
    code(flow,'cin_tick','cin_new_cue',ref(0x4c,'cin_display'))
    post_pc=labels['cin_seq_afterword']+18
    patch=bytes((0xa9,post_pc&255,0x8d,0x49,0x60,0xa9,post_pc>>8,0x8d,0x4a,0x60))
    code(flow,'cin_tick','cin_new_cue',patch)
    code(3,'brief_transfer','fm_read_event',ref(0x20,'cin_first_pose'))
    code(flow,'cin_fill','cin_variant_ptr',bytes.fromhex('d98060'))
    code(flow,'cin_finish_delta','cin_fade',bytes.fromhex('9d6460'))
    require(source(10,0xb9f4,5)==bytes.fromhex('3e28cde44a'),'MSX distress effect')
    require(source(1,0x7587,3)==bytes.fromhex('212577') and source(1,0x75a4,3)==bytes.fromhex('213177'),'original capture captions')
    require(proof['captures']==list(source(1,0x77a8,7)),'source weapon-label sequence')
    lit_pairs=proof['meter_pairs']
    require(len({proof['pixels'][i] for i,_ in lit_pairs[:7]})==7,'distinct original weapon labels')
    for dim,lit in lit_pairs:
        require(proof['pixels'][dim]!=proof['pixels'][lit] or proof['expected'][dim][0][960:]!=proof['expected'][lit][0][960:],
                ('meter highlight',dim,lit))
        require(represented[dim]==represented[lit],('flashing meter crosses CHR groups',dim,lit))
    require(source(1,0x7bf4,8)==bytes.fromhex('af32d6e13c32e6e1'),'distant boss requests the return transmission')
    require([word(2,0x9238),word(2,0x9240)]==[300,900],'original fight thresholds')
    require(prg(flow,'cin_msx_stage',len(rooms))==bytes(r['native_stage'] for r in rooms),'per-room native stage identities')
    code(4,'transition','draw_all',ref(0x4c,'flow_begin'))
    code(3,'flow_begin','flow_travel_begin',ref(0x4c,'cin_route'))
    for dest in ('cin_end_first','flow_travel_begin','cin_enter_next','cin_start'):
        code(flow,'cin_route','cin_enter_next',ref(0x4c,dest))
    code(end,'sequel_encounter','core_start',ref(0x4c,'cin_capture_bridge'))
    code(4,'step_world','move_ship',ref(0x20,'cin_interior_bridge'))
    code(flow,'cin_interior','cin_steer',ref(0x20,'cin_steer'))
    code(end,'brief_step','brief_open_scene',ref(0x4c,'cin_pilot_bridge'))
    code(flow,'cin_finished','cin_menu',ref(0x4c,'cin_launch_bridge'))
    code(3,'cin_launch_bridge','theater_brief_bridge',ref(0x20,'forge_quiet'))
    code(4,'music_step','music_selected',bytes.fromhex('ad0006c90c'))
    code(4,'music_step','music_selected',bytes.fromhex('c90bd00160'))
    code(4,'save_progress','combat_draw',ref(0x20,'cin_store_slot'))
    code(flow,'cin_finished','cin_menu',ref(0x4c,'cin_preview_done'))
    code(flow,'cin_finished','cin_menu',bytes.fromhex('9d4060'))
    require(timing['return_en']==4520 and timing['pilot']==352,'score gates')
    radio=next(a for a in catalogue(row,'audio') if a['category']=='partituras' and a['id'].endswith('-28'))
    lanes=json.loads((BASE/radio['file']).read_bytes())['channels']
    for lane in lanes:
        stream=prg(end,'cin_radio_lane'+str(lane['channel']),86)
        held=255;heard=[]
        for event in stream:
            if event!=254:held=event
            heard.append(held)
        notes=[255]*86
        for start,release,pitch in lane['notes']:notes[start:release]=[pitch]*(release-start)
        require(heard==notes,('distress signal notes',lane['channel']))
    forge=end+2
    routines=['theater_escape','theater_brief','cin_begin_bridge','cin_launch_bridge','theater_capture','latis_preview_bridge','gofer_preview_bridge']
    pointers=[entry('theater_entry_lo',i,forge)+256*entry('theater_entry_hi',i,forge) for i in range(len(routines))]
    require(pointers==[labels[name] for name in routines],'Theater playback vectors')
    itinerary=[(routines[entry('theater_reel',i,forge)],entry('theater_argument',i,forge)) for i in range(45+len(orders))]
    def cut(name):return ('cin_begin_bridge',order.index(name))
    expected=[('theater_escape',0),('theater_brief',10),('theater_brief',0),cut('intro_jp'),cut('pilot'),
              ('cin_launch_bridge',11)]+[('theater_capture',i) for i in range(14)]
    expected.extend(cut(key) for key in ('crystal','return_en','return_jp','ending_en','ending_jp','afterword'))
    expected.extend(cut(key) for key in orders)
    expected.extend(('latis_preview_bridge',i) for i in range(4))
    expected.extend(('gofer_preview_bridge',i) for i in (2,3,4,5,6,0,1,7,8,9,10,11,12,13,14))
    require(itinerary==expected,'listed Theater itinerary')
    offsets=prg(forge,'theater_bay_offset',4)
    require(offsets==bytes((16,24,32,40)),'weapon service kits')
    code(forge,'theater_dispatch','theater_bay_offset',bytes((0xe0,len(itinerary))))
    code(forge,'theater_dispatch','theater_bay_offset',ref(0x4c,'gofer_preview_bridge'))
    itinerary.extend(('gofer_preview_bridge',offsets[i//7]+i%7) for i in range(28))
    itinerary.append(('gofer_preview_bridge',15))
    require(prg(forge,'theater_solo',11)==bytes((0,0,0,1,2,4,5,6,21,23,20)),'individual entries and language pairs')
    code(forge,'theater_next','theater_exit',bytes((0xc9,len(itinerary))))   # stop after the final cut
    code(forge,'theater_dispatch','theater_brief',bytes.fromhex('6c8c00'))
    code(4,'check_menu_input','controllers',ref(0x4c,'theater_poll'))
    code(3,'theater_poll','theater_planet_bridge',ref(0x20,'cin_finish_preview_bridge'))
    code(3,'theater_poll','theater_planet_bridge',ref(0x20,'theater_next_bridge'))
    code(flow,'cin_finished','cin_menu',ref(0x4c,'theater_next_bridge'))
    code(end,'brief_step','brief_open_scene',ref(0x4c,'theater_escape_bridge'))
    code(end,'brief_step','brief_open_scene',ref(0x4c,'theater_next_bridge'))
    require(ref(0x4c,'theater_next_bridge') in prg(end,'brief_complete',12),'launch and gallery return')
    code(forge,'theater_escape','theater_escape_tick',ref(0x4c,'brief_transfer'))
    code(3,'theater_planet_bridge','cin_launch_bridge',ref(0x4c,'ending_screen'))
    # The Theater must hand back the suspended battle at every cut, including
    # during the first game's planet particles. Check the actual RAM addresses
    # in the store/load pairs, without booting a CPU or running an emulator.
    for src,dst in ((0x600,0x6f00),(0x200,0x7f00),(0x700,0x6d20),(0x6ef4,0x6c20)):
        for name,stop,origin,target in (('theater_menu','theater_next',src,dst),('theater_exit','theater_dispatch',dst,src)):
            code(forge,name,stop,b'\xbd'+struct.pack('<H',origin)+b'\x9d'+struct.pack('<H',target))
    # The preview branches around the real bonus and the chapter save. The
    # reads below check the destinations of the conditional branch and JMP.
    award=prg(end,'ending_step',labels['ending_screen']-labels['ending_step'])
    award_at=award.index(bytes.fromhex('ad4660d0'))
    offset=struct.unpack('b',award[award_at+4:award_at+5])[0]
    require(award[award_at+5+offset:award_at+7+offset]==bytes((0xa9,180)),'preview skips score write')
    require(prg(end,'brief_complete',8)==bytes.fromhex('ad4660f003')+ref(0x4c,'theater_next_bridge'),'preview bypasses unlock and save')
    # Compare the exit scenery with each of the native stage 8 column and
    # attribute records in the final cartridge, independent of the menu compiler.
    fort=read_panel(prg,forge,labels['theater_fortress'])
    _,first_cart=cartridge('MSX','gradius')
    stop=struct.unpack_from('<H',first_cart,0x4000+(0x8877&8191))[0]
    left=stop-31
    seq=entry('room_sequence_lo',7,3)+256*entry('room_sequence_hi',7,3)
    bank=entry('room_sequence_bank',7,3)
    for x in range(32):
        from packed_fields import cartridge_column
        column=cartridge_column(prg,bank,seq,left+x)
        for y in range(22):
            line=y+4
            require(fort[line*32+x]==column[y],('exit terrain',x,y))
            ink=(fort[960+(line//4)*8+x//4]>>(2*((x//2)&1)+4*((line//2)&1)))&3
            group=(column[25+y//4]>>(2*(((left+x)//2)&1)+4*((y//2)&1)))&3
            require(ink==group,('exit attribute',x,y))
    require(fort[1024:]==prg(flow,labels['room_palettes']+7*16,16),'escape stage 8 palette')
    theater={'clips':len(itinerary),'native_routes':itinerary,'capture_outcomes':14,
             'includes_extended_afterword':True,'fortress_cells_checked':32*22,'both_languages_in_play_all':True}
    directory={key:labels['cin_'+key] for key in ('group_of','first_frame','variables','chr0','chr1','chr2','chr3','overlay',
            'base_bank','base_lo','base_hi','cells_bank','cells_lo','cells_hi','ink_bank','ink_lo','ink_hi')}
    return {'msx_sha256':row['sha256'],'screen_directory':{'prg_bank':flow,'cpu_addresses':directory,'first_pose':proof['names']},
            'source_regions':['p00:5727-5788','p01:74C4-77B5','p01:7A4C-7BFC',
            'p02:8570-8675','p02:9218-925C','p10:A000-B0E1','p10:B98E-BFF3','p14:91A8-950F'],
            'native_frames_checked':total,'chr_groups_checked':group_count,'prior_pose_transitions_checked':checks,
            'max_vblanks_per_delta':most_batches,'max_cells_per_vblank':24,
            'scripts':{name:{'cues':cues[name],'clock_ticks':timing[name]} for name in order},
            'original_weapon_labels':len(proof['captures']),'capture_results':[0,1,2],
            'boarding_and_capture_slots':[12+i for i,r in enumerate(rooms) if r['native_stage']==8],
            'theater':theater,'gallery':['first_finale','chapter_crest','prologue','pilot','launch','capture','distress','ending'],'languages':['en','ja'],
            'campaign_late_events':{'transmission':{'msx_stage':7,'reachable':prg(3,labels['exit_normal']+26,1)==bytes([23])},'epilogue':{'msx_stage':0,'reachable':any(r['native_stage']==0 and prg(3,'return_exit',2)==bytes([12+i,12+i]) for i,r in enumerate(rooms))}},
            'source':'MSX cartridge data and routines','validation':'bank, CHR, PPU, score and branch readback','emulator_run':False}

