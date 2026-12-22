"""Decode the ruins, their two routes, formations and mutable architecture from the cartridge."""
import numpy as np
from asset_rom import sprite16,tms_pose
from assets import sequel_readers
from enemy_art import formation,book
from planet_one import Planet
from planet_colors import field_pages
from stage4 import descriptors,directory
from stage5 import pack_actors


def source(p):
    forms={};pieces=[];events=[];treasures=[]
    for k in range(1,14):
        h,w=p.block(15,0xa561+2*k,2)
        forms[k]=(w,h,p.block(15,p.word(15,0xa581+2*k),w*h))
    for side in (0,1):
        forms[14+side]=(4,3,p.block(15,p.word(15,0xb661+2*(0x38+side)),12))
        form=p.block(11,0xb98f+4*side,4)
        forms[16+side]=(2,2,bytes(form[2*x+y] for y in range(2) for x in range(2)))
    codes=p.block(8,p.word(8,0x9da5+2*0x38),4)
    forms[18]=(2,2,codes)
    forms[19]=(2,2,bytes(4))
    for stage,addr in ((3,p.word(1,0x6ae4)),(9,p.word(1,0x6b7f))):
        rows=[]
        for lo,flags,k in p.records(15,addr,3):
            hp=16 if k<5 else p.block(1,0x6b7c+(k-5)%6,1)[0]
            rows.append((lo+256*(flags&1),flags>>3,k,flags&2,hp))
        if stage==3:
            for lo,b,c in p.records(12,p.word(12,0xba18),3):
                assert c&31==10
                rows.append((lo+256*(b&7),b>>3,14+(c>>5&1),0,8))
            for lo,b,kind,y in p.records(14,p.word(14,0x9a6d),4):
                col=lo+256*(b&3);typ=kind&63;gate=255
                if typ==2:
                    gate=len(rows)
                    rows.append((col,(y+(-16 if y<88 else 16))//8,16+int(y>=96),0,0))
                else:assert typ==14
                events.append((col,typ,b>>2,y+40,2 if kind&128 else int(bool(kind&64)),gate))
        pieces.append(rows)
    for k,lo,b in p.records(15,0xa0db,3):
        assert k in (3,11)
        treasures.append((lo+256*(b&7),40+(b&248),k))
        pieces[1].append((lo+256*(b&7),b>>3,18 if k==11 else 19,0,1))
    return forms,pieces,events,treasures


def compile_ruins(main,cave,objects,palette,db):
    p=Planet();_,D,_,V=sequel_readers()
    forms,lists,events,treasures=source(p)
    assert len(lists[0])==68 and len(events)==20 and len(main["mounts"])==21
    assert p.block(1,0x6ef5,1)==bytes([0x31]) and p.block(1,0x68ad,2)==bytes.fromhex("cb3f")
    vr=V.de_la_fase(3)
    assert vr==V.de_la_fase(9)
    width=main['width']
    room=dict(main,grid=[a+b for a,b in zip(main['grid'],cave['grid'])])
    allrows=lists[0]+lists[1]
    xoffset=[0]*len(lists[0])+[width]*len(lists[1])
    features=[];variants=[]
    for (x,y,k,flag,hp),off in zip(allrows,xoffset):
        w,h,f=forms[k]; depth=22-y if k<=10 else h
        features.append((x+off,y,w,depth,0))
        choices=[f]
        if k in (5,6,7):choices.append(forms[k+3][2])
        if k==19:choices.append(forms[18][2])
        if k in (11,12,13):choices.append(forms[k-3][2])
        variants.append((w,h,k,choices))
    def cells(i,dx,dy):
        w,h,k,choices=variants[i]
        return {f[w*j+dx] for f in choices for j in (range(max(0,dy-21),min(h,dy+1)) if k<=10 else (dy,))}
    inks,stats=field_pages(room,vr,V,D,features,cells)
    assert room['planet_upper']==room['chr'][2048:3072],stats
    for dest,columns in ((main,room['columns'][:width]),(cave,room['columns'][width:])):
        dest.update(chr=room['chr'],palette=room['palette'],columns=columns,
                    field_references={name for band in inks for name in band})
    main['checkpoint']=p.word(1,0x694c+4)-31
    # The generator-$01 tracker uses the NES counterpart already carried by the first planet.
    art=[];frames={}
    sv=V.sprites_de_la_fase(3)
    def native(name,k,patterns):
        frames[name]=[]
        for pattern in patterns:
            ink=p.block(0,0x4f45+7*k+5,1)[0]
            tag=f'MSX/03/{k:02x}/{pattern:02x}'
            if tag not in [n for n,_ in art]:
                art.append((tag,tms_pose([(0,0,sprite16(sv,pattern),ink)],D.PALETA)))
            frames[name].append([n for n,_ in art].index(tag))
    # Both are the profile-changing rotating formation ship. Keep the MSX $31
    # trajectory and the 16-tick source revolution, with all eight NES drawings.
    first,_=formation(4,11,0x22,1)
    nes=book().raw;selector=first['source']['selector']
    sequence=[nes[off] for off in selector['record_files']]
    assert len(sequence)==nes[selector['last_file']]+1==8
    for key,attr in [('open',0x22),('flash',0x21)]:
        frames[key]=[]
        for rec in sequence:
            meta,img=formation(4,rec,attr,1)
            frames[key].append(len(art));art.append((meta['id'],img))
    native('loop',17,p.block(2,0x9d63,4))
    native('port',2,(0x74,0x78,0x74^12,0x78^12))
    native('stalk',14,(0xfc,))
    native('child',16,(0x58,0x5c,0x60,0x64))
    for rec in (0x16,0x18,0x17):
        meta,img=formation(6,rec,0x22,1)
        frames.setdefault('track',[]).append(len(art));art.append((meta['id'],img))
    from g2_sprites import restyle_art
    art=restyle_art(art,palette=bytes(palette),flips=True)
    sheet,poses=pack_actors(main,palette,objects,set(range(128)),[im for _,im in art])
    assert sheet==objects
    cave['chr']=main['chr']
    scene={'p3_initial_y':[r[1] for r in allrows],'p3_initial_k':[r[2] for r in allrows],
           'p3_initial_hp':[r[4] for r in allrows],'p3_flags':[r[3] for r in allrows],
           'p3_left':[r[0]&255 for r in allrows],'p3_high':[r[0]>>8 for r in allrows],
           'p3_broken':[0,0,0,0,0,8,9,10,8,9,10,8,9,10,14,15,16,17,18,19]}
    scene['p3_w']=[0]+[forms[i][0] for i in range(1,20)]
    scene['p3_h']=[0]+[forms[i][1] for i in range(1,20)]
    # Each column has a short, ordered list of source objects. Keep the list index and the data separate.
    runs={():0}
    walls=[];active=[];neighbors=[]
    for index,(dest,rows) in enumerate(zip((main,cave),lists)):
        ids=[];base=len(lists[0]) if index else 0
        for sector in range(16):
            left=32*sector
            active.append([base+i for i,(x,y,k,fl,hp) in enumerate(rows) if x<left+64 and x+forms[k][0]>left])
        for i,(left,y,k,fl,hp) in enumerate(rows):
            adjacent=[]
            for j,(x,yy,other,_,_) in enumerate(rows):
                lo=max(left,x)-x;hi=min(left+forms[k][0],x+forms[other][0])-x
                if j==i or other>=18 or lo>=hi:continue
                damage=other+3 if other in (5,6,7) else other-3 if other in (11,12,13) else other
                masks=[]
                for form in (other,damage):
                    w,h,pixels=forms[form]
                    masks.append(sum(1<<dy for dy in range(h) if any(0<c<dest['collision_limit']
                                     for c in pixels[dy*w+lo:dy*w+hi])))
                adjacent.extend([base+j,*masks])
            neighbors.append(adjacent)
        for x in range(dest['width']):
            hits=tuple(base+i for i,(left,y,k,fl,hp) in enumerate(rows) if left<=x<left+forms[k][0])
            ids.append(runs.setdefault(hits,len(runs)))
        scene['p3_lanes'+str(index)]=ids
        for left,y,k,fl,hp in rows:
            w=forms[k][0]
            mask=sum(1<<j for j,row in enumerate(dest['grid']) if any(0<c<dest['collision_limit'] for c in row[left:left+w]))
            walls.append(mask)
    codes=sorted({c for _,_,drawing in forms.values() for c in drawing})
    indices={c:i for i,c in enumerate(codes)}
    scene['p3_native']=codes
    for i in range(3):
        scene['p3_basewall'+str(i)]=[(v>>(8*i))&255 for v in walls]
        scene['p3_ink'+str(i)]=[inks[i][c] for c in codes]
    scene.update({f'p3_form_{i}':[indices[c] for c in f] for i,(w,h,f) in forms.items()})
    scene.update({f'p3_run_{i}':[*v,255] for v,i in runs.items()})
    scene['p3_prize_points']=[int(f'{p.word(2,0x9024+2*i):x}') for i in range(1,8)]
    txt=''.join(db(k,v) for k,v in scene.items())
    txt+=directory('p3_run',[f'p3_run_{i}' for i in range(len(runs))])
    txt+=directory('p3_form',['p3_form_1']+[f'p3_form_{i}' for i in range(1,20)])
    for label,groups in [('p3_active',active),('p3_neighbor',neighbors)]:
        distinct={row:i for i,row in enumerate(dict.fromkeys(map(tuple,groups)))}
        for group,i in distinct.items():txt+=db(f'{label}_{i}',[*group,255])
        txt+=directory(label,[f'{label}_{distinct[tuple(row)]}' for row in groups])
    wavet={'p3_sectors':p.block(14,p.word(14,0x99cd),16),'p3_turns':p.block(3,0xbb84,12),
           'p3_firewait':p.block(2,0x9cbb,4),'p3_stalk_wait':p.block(3,0xa43f,8),
           'p3_reload':p.block(0,0x4ea4,16)}
    for i in range(6):
        if i==0:
            wavet['p3_event_lo']=[r[0]&255 for r in events];wavet['p3_event_hi']=[r[0]>>8 for r in events]
        else:wavet[['','p3_event_k','p3_event_side','p3_event_y','p3_event_drop','p3_event_gate'][i]]=[r[i] for r in events]
    for key,i in [('lo',0),('hi',0),('y',1),('kind',2)]:
        wavet['p3_prize_'+key]=[(r[i]>>8 if key=='hi' else r[i]&255) for r in treasures]
    wavet['p3_aim_angles']=p.block(2,0x94d9,256)
    for i,speed in enumerate([0x40]+[0x70+2*r for r in range(16)]):
        vals=[n*speed//32 for n in p.block(2,0x95d9,64)]
        for part,shift in [('lo',0),('hi',8)]:
            wavet[f'p3_seek_{part}{i}']=[(n>>shift)&255 for n in vals]
    wavet['p3_carries']=p.block(1,0x6f22,16)
    wavet['p3_gate_wait']=p.block(11,0xb997,8)
    hats=[r for r in lists[0] if r[2] in (14,15)]
    for tag,vs in [('lo',[r[0]&255 for r in hats]),('hi',[r[0]>>8 for r in hats]),
                   ('y',[40+8*r[1]+(-12 if r[2]==14 else 20) for r in hats]),
                   ('vx',[253 if r[2]==14 else 3 for r in hats]),('vy',[251 if r[2]==14 else 4 for r in hats])]:
        wavet['p3_hatch_'+tag]=vs
    for k,v in frames.items():wavet['p3_'+k+'_poses']=v
    for axis,addr in [('x',0x4cf6),('y',0x4cd6)]:
        for part,shift in [('lo',0),('hi',8)]:
            wavet['p3_dir_'+axis+part]=[(p.word(0,addr+2*i)*speed>>shift)&255 for speed in (4,6) for i in range(16)]
    wave=''.join(db(k,v) for k,v in wavet.items())+descriptors('p3_shapes',poses,db)
    for part in ('lo','hi'):wave+=directory('p3_seek_'+part,[f'p3_seek_{part}{i}' for i in range(17)])
    for i,(_,im) in enumerate(art):
        assert im.size==(16,16)
        wave+=db(f'p3_mask_{i}',np.packbits(np.asarray(im)[:,:,3]>0,axis=1,bitorder='little').T.tobytes())
    wave+=directory('p3_masks',[f'p3_mask_{i}' for i in range(len(art))])
    const=dict(P3_COUNT=len(lists[0]),P3_ALL=len(allrows),P3_EVENTS=len(events),P3_PRIZES=len(treasures),
               P3_HATCH=next(i for i,r in enumerate(lists[0]) if r[2]==14),P3_ROOM=16,P3_CAVE=18,
               P3_BASE_RANK=main["native_stage"]//2,P3_GATE_HEIGHT=p.block(3,0xbfbc,1)[0],P3_GATE_LO=p.word(3,0xbf7b)&255,P3_GATE_HI=p.word(3,0xbf7b)>>8,P3_GATE_Y=p.block(3,0xbf80,1)[0]+40,
               P3_OPEN_END=p.block(1,0x6ec4,1)[0],P3_SOLID=main['collision_limit'])
    return ''.join(f'{k} = {v}\n' for k,v in const.items()),txt,wave,dict(rom=p.cart['sha256'],columns=width,
        cave_columns=cave['width'],terrain=stats,architecture=[sum(k<=13 for _,_,k,_,_ in rows) for rows in lists],hatches=len(hats),
        port_doors=sum(k in (16,17) for _,_,k,_,_ in lists[0]),column_events=len(events),
        turrets=len(main['mounts']),poses=[n for n,_ in art],sources={**scene,**wavet},poses_raw=poses)

