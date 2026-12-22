"""Read the first outbound planet, its generators and animated terrain from Nemesis 2."""
import numpy as np
from assets import cartridge, sequel_readers
from asset_rom import sprite16, tms_pose
from enemy_art import formation
from stage4 import descriptors, directory
from stage5 import pack_actors


class Planet:
    def __init__(self):
        self.cart,self.rom=cartridge('MSX','gradius2')

    def block(self,bank,at,size):
        start=bank*8192+(at&8191)
        assert size+(at&8191)<=8192
        return self.rom[start:start+size]

    def word(self,bank,at):
        return int.from_bytes(self.block(bank,at,2),'little')

    def records(self,bank,at,size):
        while self.word(bank,at)!=65535:
            yield self.block(bank,at,size)
            at+=size

    def placements(self):
        actors=[(a+256*(b&3),c&63,b>>2,y,(c>>6)) for a,b,c,y in
                self.records(14,self.word(14,0x9a69),4)]
        hatches=[(a+256*(b&7),b&248,(c>>5)&3) for a,b,c in
                 self.records(12,self.word(12,0xba14),3) if c&31==9 and not c&128]
        rotors=[(a+256*(b&63),b&192,c) for a,b,c in self.records(11,0xb179,3)]
        return actors,hatches,rotors


def drawings(p,palette=None):
    """Actors of the first planet; with the flight palette, the MSX ones are
    redrawn in the Gradius II style (g2_sprites)."""
    _,D,_,V=sequel_readers()
    vr=V.sprites_de_la_fase(1)
    art=[]
    def nes(actor,records,attr,stage):
        for rec in records:
            entry,image=formation(actor,rec,attr,stage)
            art.append((entry['id'],image))
    nes(3,(8,9,10),0,1)
    for attr in (0x22,0xa2):nes(12,range(0x31,0x37),attr,3)
    nes(6,(0x16,0x18,0x17),0x22,1)
    def msx(pat,ink):
        art.append((f"{p.cart['id']}/01/OBJ/{pat:02x}-{ink:02x}",
                    tms_pose([(0,0,sprite16(vr,pat),ink)],D.PALETA)))
    # Native sprite attributes are in the enemy initializers' descriptor table.
    for pat in (0xf8,0xfc):msx(pat,p.block(0,0x4f45+7*2+5,1)[0])
    for pat in dict.fromkeys(p.block(2,0x9b98,7)):msx(pat,p.block(0,0x4f45+7*9+5,1)[0])
    for pat in (0xf0,0xf4,0xec):msx(pat,p.block(0,0x4f45+7*(7 if pat!=0xec else 0x34)+5,1)[0])
    if palette is not None:
        from g2_sprites import restyle_art
        art=restyle_art(art,palette=bytes(palette),flips=True)
    return art


def compile_planet(room,palette,objects,protected,db):
    p=Planet()
    actors,hatches,rotors=p.placements()
    sectors=p.block(14,p.word(14,0x99c9),16)
    mounts=[(int.from_bytes(v[:2],'little'),v[2]) for v in p.records(14,p.word(14,0x9556),3)]
    assert len(mounts)==len(room['mounts']) and all(a==b['trigger_scroll_column'] for (a,_),b in zip(mounts,room['mounts']))
    room['checkpoint']=p.word(1,0x694c)-31
    entries=[(col,7,flag,40+8*(flag&31),int(bool(flag&64))*(1+(flag>>7))) for col,flag in mounts]
    entries+= [(col,25 if kind==2 else 24,side,40+y,drop) for col,kind,side,y,drop in actors]
    assert {v[1] for v in actors}=={2,3}
    entries.sort(key=lambda e:e[0])
    table=dict(n2_sectors=sectors,n2_col_lo=[e[0]&255 for e in entries],n2_col_hi=[e[0]>>8 for e in entries],
               n2_kind=[e[1] for e in entries],n2_property=[e[2] for e in entries],
               n2_y=[e[3] for e in entries],n2_drop=[e[4] for e in entries],
               n2_count=p.block(1,0x700a,16),n2_track_y=p.block(1,0x7006,4),
               n2_walk_y=p.block(1,0x7055,8),n2_seek_y=p.block(1,0x7240,8),
               n2_carry=p.block(1,0x6f22,16),n2_seek_anim=[20+(code-0xa4)//4 for code in p.block(2,0x9b98,7)],
               n2_port_delay=p.block(11,0xb997,8),n2_zig_lo=p.block(3,0xa62c,16)[::2],
               n2_zig_hi=p.block(3,0xa62c,16)[1::2])
    art=drawings(p,palette)
    obj,poses=pack_actors(room,palette,objects,protected,[im for _,im in art],allow_background=False)
    masks=[]
    for _,im in art:
        y,x=np.asarray(im)[:,:,3].nonzero()
        masks.append({(int(a)-im.width//2,int(b)-im.height//2) for a,b in zip(x,y)})
    text=f'N2_EVENTS = {len(entries)}\nN2_OPEN_END = {p.block(1,0x6ec2,1)[0]}\nN2_GATE_WAIT = {p.block(1,0x6945,1)[0]}\n'
    text+=''.join(db(k,v) for k,v in table.items())+descriptors('n2_shapes',poses,db)
    for i,mask in enumerate(masks):
        text+=db(f'n2_mask_{i}',bytes(sum(1<<(x&7) for x in range(left,left+8) if (x,y) in mask)
                                      for left in (-8,0) for y in range(-8,8)))
    text+=directory('n2_masks',[f'n2_mask_{i}' for i in range(len(masks))])
    features=[(a,y//8,6,3,side) for a,y,side in hatches]+[(a,4,4,14,flag) for a,flag,d in rotors]
    gates=[a for a,kind,_,_,_ in actors if kind==2]
    table={'n2_fx_left':[a&255 for a,y,w,h,f in features], 'n2_fx_hi':[a>>8 for a,y,w,h,f in features],
           'n2_fx_y':[y*8+32 for a,y,w,h,f in features],'n2_fx_width':[w for a,y,w,h,f in features],
           'n2_fx_flags':[f for a,y,w,h,f in features], 'n2_rotor_dir':[d for a,f,d in rotors],
           'n2_feature_gate':[12+gates.index(a) if kind==25 else 255 for a,kind,_,_,_ in entries],
           'n2_rotor_reload':p.block(11,0xb2a8,16),'n2_rotor_cycle':p.block(11,0xb35c,6),
           'n2_fan_angles':p.block(11,0xbabb,6)}
    table['n2_aim_angle']=p.block(2,0x94d9,256)
    speed=p.block(2,0x933e,1)[0]
    components=[s*speed//32 for s in p.block(2,0x95d9,64)]
    table['n2_aim_lo']=[v&255 for v in components];table['n2_aim_hi']=[v>>8 for v in components]
    for axis,addr in (('dx',0x4cf6),('dy',0x4cd6)):
        vs=[(2*p.word(0,addr+2*d))&65535 for d in table['n2_fan_angles']]
        table['n2_fan_'+axis]=[v&255 for v in vs]
        table['n2_fan_'+axis+'h']=[v>>8 for v in vs]
    # Upgrade-specific unsigned 8.8 rank increments. Speed at $7E2E returns directly.
    bonus=[0,0,p.word(1,0x7e4a),p.word(1,0x7f06),p.word(1,0x7f62),p.word(1,0x7f7d),p.word(1,0x7f9f)]
    table['n2_rank_low']=[n&255 for n in bonus];table['n2_rank_high']=[n>>8 for n in bonus]
    text+=''.join(db(k,v) for k,v in table.items())
    scenery,stats=compile_scenery(p,room,hatches,rotors,actors,db)
    return obj,text,scenery,dict(msx=p.cart['sha256'],actors=actors,hatches=hatches,rotors=rotors,
        mounts=mounts,sectors=list(sectors),checkpoint=room['checkpoint']+31,poses=[k for k,_ in art],**stats)


def compile_scenery(p,room,hatches,rotors,actors,db):
    _,D,_,V=sequel_readers()
    vr=V.de_la_fase(1)
    rotor=[p.block(11,p.word(11,0xb362+2*i),56) for i in range(3)]
    forms=[p.block(15,p.word(15,0xb661+2*i),18) for i in range(0x15,0x1d)]
    shutters=[p.block(11,0xb987+4*i,4) for i in range(2)]
    features=[(c,y//8,6,3,side) for c,y,side in hatches]+[(c,4,4,14,flag) for c,flag,_ in rotors]
    # A type 02 writes a two-by-two gate into the incoming name columns at raw X=$f0.
    for col,kind,side,y,_ in actors:
        if kind==2:
            features.append((col,(y+(-16 if y<88 else 16))//8,2,2,side))
    def variants(i,x,y):
        flag=features[i][4]
        if i<4:
            return {forms[n][y*6+x] for n in [3*flag,3*flag+1,3*flag+2,6+flag]}
        if i<12:
            ds=[rotors[i-4][2]] if flag&64 else range(14)
            return {v[4*((y+d)%14)+x] for v in rotor for d in ds}
        return {shutters[1-flag][2*x+y]}
    from planet_colors import field_pages
    lookup,metrics=field_pages(room,vr,V,D,features,variants)
    room['field_references']={name for band in lookup for name in band}
    lanes=[255]*room['width']
    for i,(x,y,w,h,flags) in enumerate(features):
        for dx in range(w):
            assert lanes[x+dx]==255,(i,x,dx)
            lanes[x+dx]=i
    scene=dict(np_lane=lanes,np_left=[x&255 for x,*_ in features],np_left_hi=[x>>8 for x,*_ in features],
               np_top=[f[1] for f in features],np_width=[f[2] for f in features],np_height=[f[3] for f in features],
               np_flags=[f[4] for f in features],
               np_rotor=b''.join(rotor),np_hatch=b''.join(forms),np_gate=b''.join(shutters),
               np_cycle=p.block(11,0xb35c,6))
    for i,lut in enumerate(lookup):scene[f'np_ink{i}']=lut
    asm=''.join(db(k,v) for k,v in scene.items())+directory('np_ink',[f'np_ink{i}' for i in range(3)])
    asm+=f'NP_FEATURES = {len(features)}\nNP_SOLID = {room["collision_limit"]}\n'
    return asm,dict(features=features,**metrics)
