"""Compile Nemesis 2's return to Gradius from its MSX cartridge."""
import struct
import numpy as np
from assets import sequel_readers
from asset_rom import sprite16, tms_pose
from planet_one import Planet
from planet_colors import field_pages
from stage4 import descriptors, directory
from stage5 import pack_actors


def compile_homeworld(room, objects, protected, palette, db):
    cart = Planet()
    _, drawers, _, video = sequel_readers()
    def table(bank, vector, width):
        return list(cart.records(bank, cart.word(bank, vector), width))
    gates = table(12, 0xba12, 3)
    mobiles = table(14, 0x9a67, 4)
    guns = table(14, 0x9554, 3)
    sectors = cart.block(14, cart.word(14, 0x99c7), 16)
    assert all(c & 31 == 13 for a,b,c in gates)
    assert all(c == 14 for a,b,c,y in mobiles)
    core = cart.block(1, 0x786a, 8)
    shutters = cart.block(11, 0xa875, 64)
    thresholds = cart.block(11, 0xa82a, 4)
    sites = [(a+256*(b&7), b>>3, c>>5) for a,b,c in gates]
    core_col = room['width']-32+(cart.word(1, 0x7857)-0xed00)%32
    core_row = (cart.word(1, 0x7857)-0xed00)//32
    features = [(x,y,4,4,0) for x,y,_ in sites]+[(core_col,core_row,2,2,0)]
    def variants(i,x,y):
        if i == len(sites):
            return (core[2*y+x], core[4+2*y+x])
        return tuple(shutters[n*16+y*4+x] for n in range(4))
    look, stats = field_pages(room,video.de_la_fase(0),video,drawers,features,variants,single_bank=True)
    columns=[]
    for x,col in enumerate(room['columns']):
        bits=sum((9 <= row[x] < room['collision_limit']) << y for y,row in enumerate(room['grid']))
        columns.append(col[:22]+bits.to_bytes(3,'little')+col[25:])
    room['columns']=columns
    room['checkpoint']=cart.word(1,0x694a)-31
    sprites=video.sprites_de_la_fase(0)
    colors=cart.block(2,0x9c87,6)
    poses=[]
    for kind,inks in ((14,[cart.block(0,0x4f45+14*7+5,1)[0]&15]),(20,colors)):
        pat=cart.block(0,0x4f45+kind*7+4,1)[0]
        for ink in inks:
            poses.append(tms_pose([(0,0,sprite16(sprites,pat),ink)],drawers.PALETA))
    from g2_sprites import restyle_art
    poses=[im for _,im in restyle_art([(f'MSX/00/{i:02x}',im) for i,im in enumerate(poses)],palette=bytes(palette),flips=True)]
    sheet, shapes=pack_actors(room,palette,objects,protected,poses,allow_background=True)
    # The same physical pages hold the shutter/core replacements and the
    # background-table half of the native 8x16 ship and enemy records.
    used={name for band in look for name in band}
    for pose in shapes:
        for _,name,_,_ in pose:
            if not name&1:used.update((name,name+1))
    room['field_references']=used
    masks=[np.packbits(np.asarray(im.getchannel('A'))!=0,axis=1,bitorder='little').T.tobytes() for im in poses]
    t=dict(vn_guns=b''.join(guns)+b'\xff\xff',vn_mob=b''.join(mobiles),vn_sectors=sectors,
           vn_gate_lo=[x&255 for x,y,k in sites],vn_gate_hi=[x>>8 for x,y,k in sites],
           vn_gate_y=[y for x,y,k in sites],vn_gate_limit=[thresholds[k] for x,y,k in sites],
           vn_gate_ink=[look[band][code] for band in range(3) for code in shutters],
           vn_gate_wall=[int(9<=code<room['collision_limit']) for code in shutters],
           vn_core_tiles=[look[(core_row+i%4//2)//8][code] for i,code in enumerate(core)],
           vn_ring_x=[cart.block(1,0x713f+2*j+1,1)[0] for j in range(1,9)],
           vn_ring_y=[cart.block(1,0x713f+2*j,1)[0] for j in range(1,9)],
           vn_shot_y=[cart.block(1,0x78c4,1)[0]+40,cart.block(1,0x78c9,1)[0]+40],
           vn_gun_wait=cart.block(1,0x66c0,16),vn_walk_y=cart.block(1,0x705d,8))
    constants=dict(VN_STOP=room['end'],VN_CORE_COL=core_col,VN_CORE_ROW=core_row,
        VN_HIT_X=cart.block(1,0x7838,1)[0],VN_HIT_Y=cart.block(1,0x7835,1)[0]+32,
        VN_HP=cart.block(1,0x784c,1)[0],VN_BOX=cart.block(2,0x929f,1)[0],
        VN_RED=cart.block(1,0x78b7,1)[0],VN_NORMAL_FIRE=cart.block(1,0x78b9,1)[0],
        VN_RED_FIRE=cart.block(1,0x78bd,1)[0],VN_SHAKE=cart.block(1,0x7899,1)[0],
        VN_GATES=len(sites),VN_GATE_WAIT=cart.block(11,0xa83c,1)[0],
        VN_MOBILE_BYTES=len(mobiles)*4,VN_RING_WAIT=cart.block(2,0x9c53,1)[0])
    assert constants['VN_HIT_X']==160 and constants['VN_HIT_Y']==112
    asm=''.join(f'{k} = {v}\n' for k,v in constants.items())+''.join(db(k,v) for k,v in t.items())
    asm+=descriptors('vn_shape',shapes,db)+directory('vn_mask',['vn_mask_'+str(i) for i in range(len(masks))])
    asm+=''.join(db('vn_mask_'+str(i),mask) for i,mask in enumerate(masks))
    return asm,sheet,dict(source=cart.cart['sha256'],tiles=stats['native_drawings'],gates=sites,
                          guns=len(guns),mobiles=len(mobiles),core_column=core_col,core_row=core_row)

def verify_homeworld(rom, labels, room, cinema):
    from hashlib import sha256
    from homebound_audit import terrain
    from packed_fields import cartridge_column
    p=Planet()
    def read(b,a,n):
        if isinstance(a,str):a=labels[a]
        pos=16+8192*b+(a&8191)
        assert 0<=b<rom[4]*2 and 0<=n<=8192-(a&8191)
        return rom[pos:pos+n]
    def byte(b,k,i=0):return read(b,labels[k]+i,1)[0]
    def op(code,label):return bytes([code])+struct.pack('<H',labels[label])
    def program(b,a,z):return read(b,a,labels[z]-labels[a])
    _,_,stop,columns=terrain(p,0)
    assert len(columns)==room['width']==448 and room['end']==stop
    b=byte(3,'room_sequence_bank',27)
    addr=byte(3,'room_sequence_lo',27)+256*byte(3,'room_sequence_hi',27)
    header=16+rom[4]*16384
    chr_head=byte(3,'room_chr',27)
    chr_tail=byte(3,'room_tail',27)+1
    sheet=b''.join(rom[header+1024*n:header+1024*(n+1)] for n in [chr_head,chr_tail,chr_tail+1])
    _,D,_,V=sequel_readers()
    vram=V.de_la_fase(0)
    def mask(code,band):
        off=band*2048+8*code
        return bytes((bits if ink>>4>1 else 0)|((255^bits) if (ink&15)>1 else 0)
                     for ink,bits in zip(vram[V.COLORES+off:V.COLORES+off+8],vram[V.DIBUJOS+off:V.DIBUJOS+off+8]))
    def check_tile(i,code,band):
        bits=sheet[i*16:i*16+16]
        assert bytes(a|b for a,b in zip(bits[:8],bits[8:]))==mask(code,band),(code,band,i)
    for x,column in enumerate(columns):
        rec=cartridge_column(read,b,addr,x)
        assert rec==room['columns'][x]
        assert int.from_bytes(rec[22:25],'little')==sum((9<=c<p.block(1,0x697a,1)[0])<<y for y,c in enumerate(column))
        for y,c in enumerate(column):check_tile(rec[y],c,y//8)
    sites=list(p.records(12,p.word(12,0xba12),3))
    gates=list(zip(read(37,'vn_gate_lo',len(sites)),read(37,'vn_gate_hi',len(sites)),read(37,'vn_gate_y',len(sites)),read(37,'vn_gate_limit',len(sites))))
    assert gates==[(a,b&7,b>>3,p.block(11,0xa82a+(c>>5),1)[0]) for a,b,c in sites]
    frames=p.block(11,0xa875,64)
    for a,hi,row,threshold in gates:
        for i,c in enumerate(frames):
            band=(row+(i%16)//4)//8
            check_tile(byte(37,'vn_gate_ink',64*band+i),c,band)
    for i,c in enumerate(p.block(1,0x786a,8)):
        check_tile(byte(37,'vn_core_tiles',i),c,1)
    guns=b''.join(p.records(14,p.word(14,0x9554),3))
    mobile=b''.join(p.records(14,p.word(14,0x9a67),4))
    assert read(37,'vn_guns',len(guns)+2)==guns+b'\xff\xff'
    assert read(37,'vn_mob',len(mobile))==mobile
    assert read(37,'vn_sectors',16)==p.block(14,p.word(14,0x99c7),16)
    # Follow the live native directories through the actual return decisions.
    itinerary=[26]
    while itinerary[-1]!=27:
        q=itinerary[-1]
        assert len(itinerary)<10
        itinerary.append(byte(3,'return_exit',q-12))
    assert itinerary==[26,23,21,19,16,14,12,27]
    assert [byte(46,'cin_msx_stage',i-12) for i in itinerary]==[7,6,5,4,3,2,1,0]
    assert [byte(39,'home_continue_rank',i-12) for i in itinerary[1:]]==[4,4,5,5,6,6,7]
    assert [byte(60,'home_salvo_count',j) for j in range(2)]==[p.block(11,a,1)[0] for a in (0xadbf,0xadc8)]
    assert [byte(60,'home_salvo_wait',j) for j in range(2)]==[p.block(11,a,1)[0] for a in (0xadbe,0xadc7)]
    assert bytes([0xa9,p.block(1,0x784c,1)[0]]) in program(37,'vn_end','vn_core_picture')
    assert bytes([0xa9,p.block(1,0x7899,1)[0]]) in program(37,'vn_hit','vn_battle')
    assert op(0x4c,'vn_dispatch') in program(3,'cr_bridge','vn_far')
    for i,k in enumerate(('tick','reset','hit','column','flush','actor','draw','mask','edge','end','gun','clear')):
        assert byte(37,'vn_methods_lo',i)+256*byte(37,'vn_methods_hi',i)==labels['vn_'+k]
    assert cinema['campaign_late_events']['epilogue']['reachable']
    assert {'ending_en','ending_jp','afterword'}<=set(cinema['scripts'])
    return dict(msx_sha256=p.cart['sha256'],route=itinerary,map_columns=len(columns),background_cells=len(columns)*22,
                map_sha256=sha256(b''.join(columns)).hexdigest(),turrets=len(guns)//3,authored_mobile_entries=len(mobile)//4,
                shutters=len(sites),shutter_poses=4,core_initial_counter=p.block(1,0x784c,1)[0],
                core_hp_defeat_condition='signed underflow',endings=['en','ja'],emulator_run=False)
