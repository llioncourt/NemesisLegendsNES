"""The fourth outbound planet, its two fleets and the boarding branch (direct cartridge data)."""
from hashlib import sha256
import numpy as np
from assets import RGB, packed_tile, sequel_readers
from asset_rom import sprite16,tms_pose
from asset_tile_layers import assemble,tile_image
from enemy_art import formation,book
from planet_one import Planet
from planet_colors import field_pages
from stage4 import descriptors,directory
from stage5 import pack_actors


def compile_factory(room,objects,protected,palette,db):
    p=Planet();B,D,_,V=sequel_readers()
    script=p.block(1,0x7ae6,71)
    assert script[21:24]==bytes.fromhex('215802') and script[39:42]==bytes.fromhex('212002')
    assert script[52:57]==bytes.fromhex('2e05cd817a') and script[-7:-2]==bytes.fromhex('2e02cd817a')
    stop=p.word(1,0x6986+6*4+4);hold=p.word(1,0x7ae6+22);end=p.word(1,0x7ae6+40)
    assert room['end']==stop and room['width']>end
    room['checkpoint']=p.word(1,0x694a+2*4)-31
    room['end']=end
    places=[];lookup={}
    for lo,b,k in p.records(12,p.word(12,0xba12+2*4),3):
        kind=k&31;side=(k>>5)&1
        w,h=(2,2) if kind==14 else (4,3)
        assert kind in (14,16)
        forms=([47,48,49,50] if kind==14 else [58+7*side+i for i in range(7)]+[51+side])
        for f in forms:
            lookup[f]=p.block(15,p.word(15,0xb661+2*f),w*h)
        places.append((lo+256*(b&7),b>>3,w,h,kind,side,forms))
    features=[(x,y,w,h,0) for x,y,w,h,k,s,forms in places]
    vr=V.de_la_fase(4)
    def variants(i,x,y):
        _,_,w,h,k,s,forms=places[i]
        return {lookup[q][y*w+x] for q in forms}
    ink,stats=field_pages(room,vr,V,D,features,variants)
    assert room['planet_upper']==room['chr'][2048:3072],stats
    # The four timed pattern writes come from the native VDP animation table.
    star_anim=p.block(9,p.word(9,0xb909)+1,40)
    assert star_anim[0::10]==bytes([183,184,183,184]) and set(star_anim[1::10])=={7}
    # The four native writes light two originally blank characters.
    covers={(x+i,y+j) for x,y,w,h,*_ in places for i in range(w) for j in range(h)}
    points=[];starts=[];bg=bytearray(room['chr']);slots={}
    def tile_slot(tile):
        if tile not in slots:
            matches=[j for j in range(1,190) if bytes(bg[j*16:j*16+16])==tile]
            idx=matches[0] if matches else next(j for j in range(189,0,-1) if not any(bg[j*16:j*16+16]))
            bg[idx*16:idx*16+16]=tile;slots[tile]=idx
        return slots[tile]
    for x in range(room['width']):
        if x%32==0:starts.append(len(points))
        for y,row in enumerate(room['grid']):
            code=row[x]
            if code not in (183,184) or (x,y) in covers:continue
            attr=room['columns'][x][25+y//4]>>((x&2)+2*(y&2))&3
            colors=RGB[list(room['palette'][4*attr+1:4*attr+4])].astype(int)
            ref=np.asarray(D.PALETA[10]).astype(int)
            level=1+int((((colors-ref)**2)*[3,5,2]).sum(1).argmin())
            dots=[]
            for rec in (code-183,2+code-183):
                bits=np.unpackbits(np.frombuffer(star_anim[rec*10+2:rec*10+10],np.uint8)).reshape(8,8)
                tile=packed_tile(bits*level)
                dots.append(tile_slot(tile))
            points.append((x&31,y|((code-183)<<7),*dots))
    desc=p.block(0,0x4f45+7*0x41,7)
    ray=p.block(8,p.word(8,0x9da5+2*desc[6]),22)
    assert ray==bytes([0x6f])*22
    rays=[];ray_origin=[]
    for x,y,w,h,k,side,_ in places:
        line=[];col=x+2;start=y+h if side else y-1
        ray_origin.append(start&255)
        if k==16:
            for j in range(22):
                row=start+(j if side else -j)
                if not 0<=row<22:break
                c=room['grid'][row][col]
                if 0<c<room['collision_limit']:break
                attr=room['columns'][col][25+row//4]>>((col&2)+2*(row&2))&3
                colors=RGB[list(room['palette'][4*attr+1:4*attr+4])].astype(int)
                im=np.asarray(tile_image(vr,[[ray[j]]],row,D.PALETA,True))
                idx=(((im[:,:,:3,None].astype(int)-colors.T[None,None])**2)*np.array([3,5,2])[None,None,:,None]).sum(axis=2).argmin(2)+1
                line.append(tile_slot(packed_tile(np.where(im[:,:,3],idx,0))))
        rays.append(line)
    room['chr']=bytes(bg);starts.append(len(points))
    art=[];seq={}
    def add(group,items):
        seq[group]=[]
        for tag,img in items:
            if tag not in [s for s,m in art]:art.append((tag,img))
            seq[group].append(next(i for i,(s,m) in enumerate(art) if tag==s))
    def nes(actor,records,attr):
        for rec in records:
            meta,img=formation(actor,rec,attr,1)
            yield meta['id']+f'/{attr:02x}',img
    meta,_=formation(4,11,0x22,1)
    selector=meta['source']['selector']
    records=[book().raw[o] for o in selector['record_files']]
    add('open',nes(4,records,0x22));add('flash',nes(4,records,0x21))
    add('track',nes(6,(0x16,0x18,0x17),0x22))
    sv=V.sprites_de_la_fase(4)
    def native(kind,pat,colors=None):
        for pattern in pat:
            color=p.block(0,0x4f45+7*kind+5,1)[0] if colors is None else colors
            yield f'MSX/{kind:02X}/{pattern:02X}/{color:02X}',tms_pose([(0,0,sprite16(sv,pattern),color)],D.PALETA)
    add('seek',native(9,p.block(2,0x9b9f,7)))
    add('orbit',native(13,p.block(2,0x9bf1,6)))
    for name,color in [('rock',14),('flare',15)]:add(name,native(25,range(0xd4,0xe0,4),color))
    add('child',native(64,range(0xc4,0xd0,4)))
    # The encounter loads a different sprite list over the upper half of the SAT.
    boss_sv=bytearray(sv)
    V.rachas(boss_sv,B.Ventana((7,8,9)),0xbf6d,0x1e80)
    cycle=p.block(11,0xa634,16)
    drones=[tms_pose([(0,0,sprite16(boss_sv,pattern),next(c for c in cycle if c&15))],D.PALETA) for pattern in range(0xd0,0xe4,4)]
    from g2_sprites import restyle_art
    drones=[im for _,im in restyle_art([(f'MSX/boss/38/{0xd0+4*i:02x}',im) for i,im in enumerate(drones)],palette=bytes(palette),flips=True)]
    art=restyle_art(art,palette=bytes(palette),flips=True)
    sheet,drone_poses=pack_actors(room,palette,objects,protected,drones,allow_background=False)
    used=protected|{t//2 for pose in drone_poses for _,t,_,_ in pose}
    nopen=len(seq['open'])+len(seq['flash'])
    opening,first=pack_actors(room,palette,objects,protected,[im for _,im in art[:nopen]],allow_background=False)
    sheet,field=pack_actors(room,palette,sheet,used,[im for _,im in art[nopen:]])
    poses=first+field
    for i,im in enumerate(drones):art.append((f'MSX/boss/38/{0xd0+4*i:02x}',im))
    seq['drone']=list(range(len(poses),len(poses)+5))
    poses+=drone_poses
    tables={}
    def put(key,values):tables['p4_'+key]=list(values)
    for k,v in seq.items():put(k+'_poses',v)
    put('light_first',starts)
    for i,name in enumerate(('lx','ly','dot','cross')):put(name,[pt[i] for pt in points])
    put('drone_route',p.block(11,0xa7bf,82))
    put('drone_top',p.block(11,0xa75c,5));put('drone_bottom',p.block(11,0xa761,5))
    put('drone_threshold',p.block(11,0xa73a,10))
    y,t,attr,x=drone_poses[0][0]
    raw_pair=sheet[(t//2)*32:(t//2+1)*32]
    from assets import tiles_nes
    weight=next(int(v) for v in np.unique(tiles_nes(raw_pair)) if v)
    rgb=RGB[list(palette)].reshape(4,4,3)[:,weight].astype(int)
    put('drone_palette',[int((((rgb-np.asarray(D.PALETA[c&15]))**2)*[3,5,2]).sum(1).argmin()) for c in cycle])
    put('sectors',p.block(14,p.word(14,0x99c7+8),16))
    put('rock_clock',p.block(1,0x7097,8));put('rock_speed',p.block(3,0xa48d,8))
    for k,vals in [('xlo',[v[0]&255 for v in places]),('xhi',[v[0]>>8 for v in places]),
                   ('row',[v[1] for v in places]),('width',[v[2] for v in places]),
                   ('height',[v[3] for v in places]),('kind',[v[4] for v in places]),('side',[v[5] for v in places])]:put(k,vals)
    mats={};refs=[]
    for x,top,w,h,k,side,forms in places:
        states=[]
        for form in forms:
            chars=lookup[form]
            # Store each column's converted CHR and its MSX solidity bits.
            state=b''.join(bytes([*(ink[(top+y)//8][chars[y*w+dx]] for y in range(h)),
                     sum((0<chars[y*w+dx]<room['collision_limit'])<<y for y in range(h))]) for dx in range(w))
            name=mats.setdefault(state,'p4_tiles_'+str(len(mats)))
            states.append(name)
        refs.append(states)
    txt=''.join(db(k,v) for k,v in tables.items())+descriptors('p4_shapes',poses,db)
    txt+=db('p4_beam_row',ray_origin)+db('p4_beam_max',[len(a) for a in rays])
    distinct={v:i for i,v in enumerate(dict.fromkeys(tuple(r) for r in rays))}
    for v,i in distinct.items():txt+=db(f'p4_beam_art_{i}',list(v) or [0])
    txt+=directory('p4_rayart',[f'p4_beam_art_{distinct[tuple(r)]}' for r in rays])
    for raw,k in mats.items():txt+=db(k,raw)
    starts=[];flat=[]
    for states in refs:starts.append(len(flat));flat+=states
    txt+=db('p4_forms',starts)+directory('p4_frame',flat)
    masks={}
    for _,im in art:
        bits=np.packbits(np.asarray(im)[:,:,3]>0,axis=1,bitorder='little').T.tobytes()
        masks.setdefault(bits,'p4_mask_'+str(len(masks)))
    txt+=''.join(db(k,v) for v,k in masks.items())+directory('p4_masks',[masks[np.packbits(np.asarray(im)[:,:,3]>0,axis=1,bitorder='little').T.tobytes()] for _,im in art])
    const=dict(P4_ROOM=19,P4_STOP=stop,P4_END=end,P4_HOLD=hold,P4_COUNT=len(places),
               P4_RANK=2,P4_OPEN_END=p.block(1,0x6ec5,1)[0])
    assert len(places)==24 and len(room['mounts'])==47 and len(records)==8
    proof=dict(source=p.cart['sha256'],script=script.hex(),sectors=tables['p4_sectors'],placements=len(places),
               stop=stop,hold=hold,end=end,checkpoint=room['checkpoint'],terrain=stats,actors=[k for k,_ in art],
               opening_pairs=sorted({t//2 for pose in first for _,t,_,_ in pose}),tables=tables,frames=len(flat),star_writes=star_anim.hex(),light_tiles=sorted(slots.values()),light_locations=len(points))
    return ''.join(f'{k} = {v}\n' for k,v in const.items()),txt,proof,(opening,sheet)


def factory_boss_art(chrrom,spares,room,db,other):
    from cinema import PatternPages
    p=Planet();B,D,_,V=sequel_readers()
    window=B.Ventana((13,14,15))
    def shape(n):
        a=p.word(9,0xbb01+2*n);h,w=p.block(9,a,2)
        return np.frombuffer(p.block(9,a+2,h*w),np.uint8).reshape(h,w)
    counts=[];pictures=[]
    for addr,box,hp_at in ((0xaffe,0xb0e3,0xafef),(0xac49,0xac88,0xac3d)):
        vr=V.de_la_fase(4)
        lists=(0xb3af,0xb3bc) if addr==0xaffe else (0x556f,0x559a)
        V.lista_caracteres(vr,window,lists[0]);V.copias(vr,window,lists[1],True)
        if addr==0xac49:
            other_vr=V.de_la_fase(5)
            V.lista_caracteres(other_vr,window,lists[0]);V.copias(other_vr,window,lists[1],True)
        desc=p.block(11,addr,10);dy=p.block(11,box+1,1)[0]
        dx2,dx=p.block(11,box+3,2);barrier,step=p.block(11,box+9,2)
        hp=p.block(11,hp_at,1)[0]
        assert (desc[0],hp,step) in ((5,23,4),(2,34,5)),(desc,hp,step)
        variants=[]
        for i in range(hp//step+2):
            opened=i>hp//step
            cells,_=assemble([(0,0,shape(desc[7])),(dx//8,dy//8,shape(barrier+(0 if opened else i))),
                              ((dx+dx2)//8,dy//8,shape(p.block(11,0xa945,1)[0] if opened else desc[9]))])
            im=tile_image(vr,cells,8,D.PALETA,True).convert('RGB')
            if addr==0xac49:
                assert tile_image(other_vr,cells,8,D.PALETA,True).convert('RGB').tobytes()==im.tobytes(), 'Planet-five mothership artwork differs'
            variants.append(np.asarray(im))
        pictures.extend(variants);counts.append(len(variants))
    # A single shared arena palette allows the two independently moving hulls to cross NES attribute boundaries.
    from itertools import combinations
    colors,freq=np.unique(np.concatenate([f.reshape(-1,3) for f in pictures]),axis=0,return_counts=True)
    opaque=colors.any(axis=1);colors=colors[opaque].astype(int);freq=freq[opaque]
    legal=[n for n in range(64) if n%16<13 and n not in (0x20,)]
    err=(((colors[:,None]-RGB[None,legal].astype(int))**2)*[3,5,2]).sum(2)
    candidates=sorted(set(err.argmin(1)))
    choice=min(combinations(candidates,3),key=lambda c:float(freq@err[:,c].min(1)))
    palette=[legal[j] for j in choice];inks=RGB[palette].astype(int)
    tiles={};frames=[]
    for image in pictures:
        h,w,_=image.shape
        grid=np.where(image.any(2),1+(((image[:,:,None].astype(int)-inks)**2)*[3,5,2]).sum(3).argmin(2),0)
        frame=[]
        for y in range(0,h,8):
            for x in range(0,w,8):
                pat=packed_tile(grid[y:y+8,x:x+8]);tiles.setdefault(pat,len(tiles));frame.append(pat)
        frames.append(frame)
    skies=[]
    for stage in (room,other):
        sky_rows=[];sky_pats=[];pattern=stage['chr'][:3072]+stage.get('field_fourth',stage['chr'][3072:])
        for x in range(stage['end']-31,stage['end']+1):
            col=stage['columns'][x];occupied=[y for y,row in enumerate(stage['grid']) if row[x]]
            assert len(occupied)<=1,('Unexpected terrain inside fixed boss arena',x,occupied)
            y=occupied[0] if occupied else 255;sky_rows.append(y)
            n=0 if y==255 else col[y]
            pat=pattern[n*16:n*16+16];sky_pats.append(pat);tiles.setdefault(pat,len(tiles))
        skies.append((sky_rows,sky_pats))
    atlas=PatternPages(chrrom,spares)
    assigned=atlas.assign(list(tiles),limit=3)
    if assigned is None:raise ValueError('Factory boss CHR windows')
    regs,indices=assigned
    # The shared Gradius explosion renderer addresses the 8x16 pair at $0BE0.
    # This copy must stay independent of the cinema allocator's free cells.
    last_page=bytearray(chrrom[1024*regs[2]:1024*(regs[2]+1)])
    used={indices[t] for t in tiles}
    for t in tiles:
        if indices[t] in (190,191):
            spare=next(n for n in range(128,190) if n not in used)
            last_page[16*(spare%64):16*(spare%64+1)]=t
            indices[t]=spare;used.add(spare)
    last_page[992:]=room['chr'][190*16:192*16]
    page=len(chrrom)//1024
    if page>=256:raise ValueError('Factory explosion CHR window')
    chrrom.extend(last_page);regs[2]=page
    # Reserve assigned slots against subsequent cinema allocation.
    spares[:]=[(i,j,j+1) for i,free in enumerate(atlas.free) for j in sorted(free)]
    txt=db('p4_boss_chr',regs)+db('p4_boss_colors',([15]+palette)*3)
    for prefix,(sky_rows,sky_pats) in zip(('p4','p5'),skies):
        txt+=db(prefix+'_sky_y',sky_rows)+db(prefix+'_sky_ink',[indices[t] for t in sky_pats])
    for name,base in [('r',0x7480),('s',0x7800),('nt_',0x2080)]:
        for part,shift in [('lo',0),('hi',8)]:txt+=db('p4_'+name+part,[((base+32*y)>>shift)&255 for y in range(22)])
    assert indices[bytes(16)]==0,('Factory arena requires blank nametable tile 0',regs)
    maps=[];unique={}
    for f in frames:
        cells=bytes(indices[t] for t in f);maps.append(cells)
        lab=unique.setdefault(cells,'p4_hull_'+str(len(unique)))
    txt+=''.join(db(k,v) for v,k in unique.items())
    txt+=directory('p4_hulls',[unique[m] for m in maps])
    txt+=db('p4_piece_period',p.block(11,0xb080,8))
    volley=p.block(11,0xb0f9,16)
    txt+=db('p4_muzzle_y',volley[::4])+db('p4_muzzle_x',volley[2::4])+db('p4_shot_dir',volley[3::4])
    txt+=f'P4_MOTHER_FIRST = {counts[0]}\nP4_MOTHER_OPEN = {len(maps)-1}\nP4_BG_ZERO = {indices[bytes(16)]}\n'
    # Each screen cell's original eight coverage bytes; use direct lookup for hull collision.
    occupied={indices[t]:bytes(a|b for a,b in zip(t[:8],t[8:])) for t in tiles}
    lut=bytearray((max(occupied)+1)*8)
    for k,row in occupied.items():lut[k*8:k*8+8]=row
    txt+=db('p4_hull_ink',lut)
    return txt,dict(frames=counts,regs=regs,tiles=len(tiles),palette=palette,
                    silhouettes=[sha256(im.any(2).tobytes()).hexdigest() for im in pictures],
                    frame_hashes=[sha256(m).hexdigest() for m in maps],maps=maps,
                    registers=regs,patterns={indices[t]:t for t in tiles})


def verify_factory(rom,labels,rooms,field,bosses):
    def read(bank,label,n):
        a=labels[label] if isinstance(label,str) else label
        at=16+8192*bank+(a&8191)
        return rom[at:at+n]
    from assets import tiles_nes
    from flight_combat import opaque
    source_tables=field.pop('tables')
    for name,expected in source_tables.items():
        if read(1,name,len(expected))!=bytes(expected):raise ValueError(('Factory table',name))
    def pointer(bank,label,index):
        return read(bank,labels[label+'_lo']+index,1)[0]+256*read(bank,labels[label+'_hi']+index,1)[0]
    start=16+16384*rom[4]
    def page(index):
        return rom[start+1024*index:start+1024*(index+1)]
    early=set(source_tables['p4_open_poses']+source_tables['p4_flash_poses'])
    obj=read(3,'p4_obj_pages',8)
    sheets=[b''.join(page(j) for j in obj[i:i+4]) for i in (0,4)]
    field_chr=read(3,labels['room_chr']+19,1)[0]
    background=b''.join(page(field_chr+i) for i in range(4))
    for i,actor in enumerate(field['actors']):
        a=pointer(1,'p4_shapes',i)
        n,=read(1,a,1)
        raw=read(1,a+1,n*4)
        pose=[((dy+128)%256-128,t,attr,(dx+128)%256-128) for dy,t,attr,dx in zip(*[iter(raw)]*4)]
        visible=opaque([piece for piece in pose if not piece[1]&1],background)
        visible|=opaque([piece for piece in pose if piece[1]&1],sheets[0 if i in early else 1])
        assert visible and all(-8<=x<8 and -8<=y<8 for x,y in visible),actor
        mask=np.zeros((16,16),dtype=bool)
        for x,y in visible:mask[y+8,x+8]=True
        bits=np.packbits(mask,axis=1,bitorder='little').T.tobytes()
        assert read(1,pointer(1,'p4_masks',i),32)==bits,('Factory hardware sprite',actor)
    field['actor_poses_read_back']=len(field['actors'])
    frames=bosses.pop('maps')
    bg=b"".join(rom[start+1024*g:start+1024*(g+1)] for g in bosses["regs"])
    decoded=tiles_nes(bg)
    for i,m in enumerate(frames):
        addr=read(2,labels['p4_hulls_lo']+i,1)[0]+256*read(2,labels['p4_hulls_hi']+i,1)[0]
        stored=read(2,addr,len(m));assert stored==m
        h,w=(8,11) if i<bosses["frames"][0] else (12,14)
        ids=np.frombuffer(stored,np.uint8).reshape(h,w)
        image=decoded[ids].transpose(0,2,1,3).reshape(8*h,8*w)
        assert sha256((image!=0).tobytes()).hexdigest()==bosses["silhouettes"][i]
        for tile in set(stored):
            hit=np.packbits(decoded[tile]!=0,axis=1).tobytes()
            assert hit==read(2,labels["p4_hull_ink"]+8*tile,8)
    assert bg[190*16:192*16]==rooms[19]["chr"][190*16:192*16]
    for n,t in bosses.pop('patterns').items():
        off=start+1024*bosses['regs'][n//64]+16*(n%64)
        assert rom[off:off+16]==t
    assert read(3,labels['exit_normal']+19,2)==bytes([21,21])
    assert [r['native_stage'] for r in rooms[19:22]]==[4,8,5]
    return dict(**field,bosses=bosses,turrets=len(rooms[19]['mounts']),interior=20,next_planet=21,
                theater='Original capture results 0, 1 and 2',emulator_run=False)

