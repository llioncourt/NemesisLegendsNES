"""Nemesis 2 planet five: cartridge-driven gates, organic walls, waves and boarding."""
import struct
from hashlib import sha256

import numpy as np

from assets import RGB, sequel_readers
from asset_rom import sprite16, tms_pose
from planet_colors import field_pages
from planet_one import Planet
from stage4 import descriptors, directory
from stage5 import pack_actors


def geometry(p):
    statics=list(p.records(12,p.word(12,0xba12+2*5),3))
    gates=[(lo+256*(b&7),b>>3,c>>7) for lo,b,c in statics]
    assert all((v[2]&127)==7 for v in statics)
    first,last,stop=struct.unpack('<HHH',p.block(1,0x6986+6*5,6))
    event=list(struct.iter_unpack('<BB',p.block(3,p.word(3,0xa0e9),12)))
    gates += [(stop-31+x//8,y//8,2) for y,x in event]
    at=p.word(11,0xb433)
    pillars=[int.from_bytes(v,'little') for v in p.records(11,at,2)]
    forms=[p.block(15,p.word(15,0xb661+i*2),48) for i in range(31,47)]
    heads=[p.block(11,p.word(11,0xb5c2)+i*7,84) for i in range(3)]
    broken=[p.block(11,p.word(11,p.word(11,0xb566)+2*i),28) for i in range(5)]
    assert (first,last,stop)==(128,416,415) and len(statics)==8 and len(pillars)==5
    return gates,pillars,forms,heads,broken


def terrain(room):
    p=Planet();_,D,_,V=sequel_readers()
    gates,pillars,forms,heads,broken=geometry(p)
    features=[(x,y,8,6,0) for x,y,_ in gates]+[(x,5,7,12,0) for x in pillars]
    def variants(i,x,y):
        if i<len(gates):
            base=8*int(gates[i][1]>7)
            return {f[8*y+x] for f in forms[base:base+8]}
        codes={f[7*y+x] for f in heads}
        for h in range(8,14):
            if h<=5+y<h+4:codes.update(f[7*(5+y-h)+x] for f in broken)
        return codes
    ray_codes=[p.block(2,0x980a,1)[0]+i for i in range(4)]+[p.block(2,0x9860,1)[0]]
    lookup,stats=field_pages(room,V.de_la_fase(5),V,D,features,variants,overflow=True,single_bank=True,resident=ray_codes)
    ray_tiles=[lookup[0][code] for code in ray_codes]
    assert all(lookup[b][code]==tile for b in (1,2) for code,tile in zip(ray_codes,ray_tiles))
    room['field_fourth']=room['chr'][3072:];room['chr']=room['chr'][:3072]+bytes(1024)
    room['checkpoint']=p.word(1,0x694a+10)-31
    room['end']+=p.word(1,0x7b51)
    # Convert at the original destination's SCREEN 2 screen third. Deduplicate
    # 7- or 8-wide rows after conversion, including their original solid-cell bits.
    cells={};dirs={}
    def rows(name,frames,top,width):
        for f in frames:
            seq=[]
            for pos in range(0,len(f),width):
                row=f[pos:pos+width];band=(top+pos//width)//8
                key=bytes(lookup[band][v] for v in row)+bytes([sum((0<v<room['collision_limit'])<<j for j,v in enumerate(row))])
                seq.append(cells.setdefault(key,'p5_row_'+str(len(cells))))
            dirs.setdefault(name,[]).extend(seq)
    rows('p5_gates',forms[:8],1,8);rows('p5_gates',forms[8:],15,8)
    rows('p5_heads',heads,5,7)
    # The damage can span any of two screen thirds independently of the random hole height.
    for band in (1,2):rows('p5_fracture'+str(band),broken,band*8,7)
    return gates,pillars,stats,cells,dirs,ray_tiles


def compile_fifth_planet(room,opening,protected,palette,db):
    p=Planet();_,D,_,V=sequel_readers()
    gates,pillars,stats,cells,dirs,ray_tiles=terrain(room)
    vr=V.sprites_de_la_fase(5)
    tables={'p5_ray_tiles':ray_tiles};pictures=[];ids=[]
    def native(group,kind,patterns,colors):
        seq=[]
        for color in colors:
            for pattern in patterns:
                tag=(kind,pattern,color)
                if tag not in ids:
                    ids.append(tag);pictures.append(tms_pose([(0,0,sprite16(vr,pattern),color)],D.PALETA))
                seq.append(ids.index(tag))
        tables['p5_'+group]=seq
    attr=lambda kind:p.block(0,0x4f45+7*kind,7)
    native('orbit',13,p.block(2,0x9beb,6),[attr(13)[5]])
    native('loop',17,p.block(2,0x9d67,4),[attr(17)[5]])
    native('flyer',15,p.block(2,0x9c3c,4),[attr(15)[5]])
    tables['p5_shot_delay']=list(p.block(0,0x4ea4,16))
    colors=p.block(3,0xa013,4)
    for kind,name in ((0x25,'spore'),(0x30,'shard')):
        n=attr(kind)[4]
        native(name,kind,(n,n^4),list(colors))
    # The rotating GII fighter already occupies the opening OBJ sheet. Keep
    # that sheet intact even where generators 4 and 5 overlap the opening wave.
    room['chr']=room['chr'][:3072]+room['field_fourth']
    extra=[*range(104,112),*range(117,128)]
    from g2_sprites import restyle_art
    pictures=[im for _,im in restyle_art([(f'MSX/05/{k:02x}/{pat:02x}/{c:02x}',im) for (k,pat,c),im in zip(ids,pictures)],palette=bytes(palette),flips=True)]
    sheet,poses=pack_actors(room,palette,opening,protected,pictures,background_pairs=extra)
    room['field_fourth']=room['chr'][3072:];room['chr']=room['chr'][:3072]+bytes(1024)
    tables['p5_sectors']=list(p.block(14,p.word(14,0x99c7+10),16))
    tables['p5_xlo']=[x&255 for x,_,_ in gates]+[x&255 for x in pillars]
    tables['p5_xhi']=[x>>8 for x,_,_ in gates]+[x>>8 for x in pillars]
    tables['p5_top']=[y for _,y,_ in gates]+[5]*len(pillars)
    tables['p5_flags']=[flag for _,_,flag in gates]
    # Index the original extents once. Sweeping a laser must not test all
    # nineteen sites for each of its four-pixel probes.
    extents=[(x,8) for x,_,_ in gates]+[(x,7) for x in pillars]
    groups={};candidates=[];index=[]
    for col in range(512):
        group=tuple(i for i in reversed(range(len(extents))) if extents[i][0]<=col<sum(extents[i]))
        if group not in groups:
            groups[group]=len(candidates);candidates.extend((*group,255))
        index.append(groups[group])
    assert len(candidates)<=256
    tables['p5_hit_first']=index[:256];tables['p5_hit_second']=index[256:]
    tables['p5_candidates']=candidates
    speeds=list(struct.iter_unpack('<hh',p.block(2,0x9fcd,32)))
    fragments=list(struct.iter_unpack('<hhh',p.block(3,0xa741,24)))
    for group,vs in (('spore',speeds),('shard',fragments)):
        for axis,index in (('vy',0),('vx',1)):
            vals=[v[index]&65535 for v in vs]
            tables['p5_'+group+'_'+axis+'l']=[v&255 for v in vals]
            tables['p5_'+group+'_'+axis+'h']=[v>>8 for v in vals]
    constants={'P5_ROOM':21,'P5_STOP':room['end']-p.word(1,0x7b51),'P5_END':room['end'],
               'P5_HOLD':p.word(3,0xa03e),'P5_RETURN_HOLD':p.word(3,0xa047),
               'P5_OPEN_END':p.block(1,0x6ec6,1)[0],'P5_STATIC':8,'P5_GATES':len(gates),'P5_SITES':len(gates)+len(pillars)}
    # Immediate operands of generator 5, its actor, and both gate schedules.
    source_bytes={'P5_WAVE_GAP':(1,0x71f5), 'P5_BATCH_GAP':(1,0x71ff),
                  'P5_LOW_Y':(1,0x720b), 'P5_HIGH_Y':(1,0x7207),
                  'P5_RAY_COUNT':(2,0x89df), 'P5_RAY_RATE':(2,0x981e),
                  'P5_ENTRY_X':(1,0x720d), 'P5_DROP':(1,0x720f),
                  'P5_CENTRE_Y':(2,0x9c19), 'P5_FIRE_RANK':(2,0x9c44),
                  'P5_REOPEN':(3,0xa1f0), 'P5_RETURN_REOPEN':(3,0xa1f4)}
    constants.update({key:p.block(bank,addr,1)[0] for key,(bank,addr) in source_bytes.items()})
    constants.update(P5_FLYER_VX=p.word(2,0x9bf8), P5_FLYER_VY=p.word(2,0x9bfe),
                     P5_FLYER_ACCEL=p.word(2,0x9c23))
    assert room['end']==447 and not room['mounts'] and p.block(1,0x7b5d,5)==bytes.fromhex('2e02cd817a')
    layout=''.join(db(k,v) for v,k in cells.items())+''.join(directory(k,v) for k,v in dirs.items())
    actors=''.join(db(k,v) for k,v in tables.items())+descriptors('p5_shapes',poses,db)
    masks=[]
    for i,im in enumerate(pictures):
        bits=np.packbits(np.asarray(im)[:,:,3]>0,axis=1,bitorder='little').T.tobytes()
        masks.append(bits)
    names={v:'p5_mask_'+str(i) for i,v in enumerate(dict.fromkeys(masks))}
    actors+=''.join(db(k,v) for v,k in names.items())+directory('p5_masks',[names[v] for v in masks])
    return ''.join(f'{k} = {v}\n' for k,v in constants.items()),actors,layout,dict(source=p.cart['sha256'],terrain=stats,
        tables=tables,cells=cells,dirs=dirs,masks=masks,source_actors=ids,window=[room['tile_start'],room['tile_stop'],room['end']],
        script=p.block(1,0x7b2d,0x35).hex(),placements=gates,pillars=pillars,checkpoint=room['checkpoint']),sheet

def verify_fifth_planet(rom,labels,rooms,proof):
    def read(bank,pc,n):
        at=16+8192*bank+(pc&8191)
        return rom[at:at+n]
    tables=proof.pop('tables')
    for k,v in tables.items():assert read(56,labels[k],len(v))==bytes(v),k
    cells=proof.pop('cells')
    for v,k in cells.items():assert read(55,labels[k],len(v))==v,k
    for name,rows in proof.pop('dirs').items():
        assert read(55,labels[name+'_lo'],len(rows))==bytes(labels[k]&255 for k in rows),name
        assert read(55,labels[name+'_hi'],len(rows))==bytes(labels[k]>>8 for k in rows),name
    from flight_combat import opaque
    chr_start=16+rom[4]*16384
    def page(n):
        return rom[chr_start+n*1024:chr_start+(n+1)*1024]
    def pointer(bank,name,i):
        return read(bank,labels[name+'_lo']+i,1)[0]+256*read(bank,labels[name+'_hi']+i,1)[0]
    bank_directory=read(3,labels['p4_obj_pages'],12)
    field_page=proof['field_page']
    assert read(3,labels['room_field_last']+21,1)==bytes([field_page])
    assert bytes.fromhex('ad3c718de907') in read(3,labels['p4_video'],32)
    chr_base=read(3,labels['room_chr']+21,1)[0]
    tail=read(3,labels['room_tail']+21,1)[0]
    bg=b''.join(page(n) for n in (chr_base,tail+1,tail+2,field_page))
    field_sprites=b''.join(page(n) for n in bank_directory[8:12])
    def pose(bank,name,i):
        addr=pointer(bank,name,i);count=read(bank,addr,1)[0]
        return [(y,t,attr,x) for y,t,attr,x in struct.iter_unpack('<bBBb',read(bank,addr+1,4*count))]
    opening=b''.join(page(n) for n in bank_directory[:4])
    for name in ('open','flash'):
        for i in read(1,labels['p4_'+name+'_poses'],8):
            for y,t,attr,x in pose(1,'p4_shapes',i):
                assert t&1
                o=(t&254)*16
                assert field_sprites[o:o+32]==opening[o:o+32],('Opening fighter',name,i)
    for i,bits in enumerate(proof.pop('masks')):
        a=read(56,labels['p5_masks_lo']+i,1)[0]+256*read(56,labels['p5_masks_hi']+i,1)[0]
        assert read(56,a,len(bits))==bits
        pieces=pose(56,'p5_shapes',i)
        pixels=opaque([s for s in pieces if s[1]&1],field_sprites)|opaque([s for s in pieces if not s[1]&1],bg)
        assert pixels and all(-8<=x<8 and -8<=y<8 for x,y in pixels),('Sprite bounds',i)
        mask=np.zeros((16,16),np.uint8)
        for x,y in pixels:mask[y+8,x+8]=1
        assert np.packbits(mask,axis=1,bitorder='little').T.tobytes()==bits,('Sprite silhouette read back',i)
    assert bg[3072:3584]==rooms[21]['field_fourth'][:512]
    assert bg[3744:]==rooms[21]['field_fourth'][672:]
    assert read(2,labels['p5_sky_y'],32)==bytes(next((y for y,line in enumerate(rooms[21]['grid']) if line[x]),255) for x in range(416,448))
    assert [r['native_stage'] for r in rooms[21:24]]==[5,8,6]
    assert read(3,labels['exit_normal']+21,2)==bytes([23,23])
    def block(bank,first,last):
        return read(bank,labels[first],labels[last]-labels[first])
    def addr(op,name):
        return bytes([op])+struct.pack('<H',labels[name])
    stop=block(56,'p5_stop','p5_tick')
    length=Planet().word(3,0xa03e)
    assert bytes([0xa9,length&255,0x8d,0xe1,0x62,0xa9,length>>8,0x8d,0xe2,0x62]) in stop
    assert addr(0x4c,'p4_enter_mother') in block(2,'p4_enter_battle','p4_battle_tick')
    assert addr(0x4c,'cin_capture_bridge') in block(40,'sequel_encounter','core_start')
    assert read(46,labels['cin_msx_stage']+21-12,3)==bytes((5,8,6))
    from packed_fields import cartridge_column
    stage=rooms[21]
    base=read(3,labels['room_sequence_lo']+21,1)[0]+256*read(3,labels['room_sequence_hi']+21,1)[0]
    bank=read(3,labels['room_sequence_bank']+21,1)[0]
    columns=b''.join(cartridge_column(read,bank,base,i) for i in range(stage['width']))
    assert len(columns)==448*32 and columns==b''.join(stage['columns'])
    return dict(**proof,sector_bytes=tables['p5_sectors'],capture_slot=22,next_planet=23,terminal_hold_ticks=length,
                map_columns=stage['width'],map_sha256=sha256(columns).hexdigest(),native_poses_checked=len(proof['source_actors']),
                opening_donor='Gradius II (Japan), actor 04, eight orientations in two palettes',
                theater_capture_results=[0,1,2],emulator_run=False)
