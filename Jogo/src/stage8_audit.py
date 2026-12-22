"""Read back the eighth field from the assembled cartridge and the unmodified sources."""
import struct
import sys

import numpy as np

from assets import BASE, RGB, cartridge, encode_background, pack_columns, packed_tile, tiles_nes
from asset_tile_layers import tile_image
from enemy_art import formation
from stone_field import curve_frames, stone_frames


def verify_eighth(n8,labels,end):
    msx,m=cartridge('MSX','gradius')
    gii,_=cartridge('NES','gradius2')
    bank=end+17
    combat=end+3
    def eq(a,b,name):
        if a!=b:
            raise ValueError(('Stage eight readback',name,a,b))
    def read(b,address,n):
        address=labels.get(address,address)
        p=address&8191
        assert p+n<=8192
        start=16+8192*b+p
        return n8[start:start+n]
    def val(b,label,i=0):
        return read(b,labels[label]+i,1)[0]
    def ptr(b,k,i):
        return val(b,k+'_lo',i)+256*val(b,k+'_hi',i)
    def orig(p,n=1):
        return m[p-0x4000:p-0x4000+n]
    def word(p):
        return int.from_bytes(orig(p,2),'little')
    def code(b,a,z):
        return read(b,a,labels[z]-labels[a])
    def op(cmd,address):
        return bytes([cmd])+struct.pack('<H',labels.get(address,address))
    def uses(b,a,z,*patterns):
        for pattern in patterns:
            if pattern not in code(b,a,z):
                raise ValueError(('Missing stage eight gameplay path',a,pattern.hex()))
    eq(n8[:8],bytes.fromhex('4e45531a20205250'),'mapper 85 on the original N8')
    sys.path.insert(0,str(BASE/'vendor/msx-gradius/tools'))
    import graficos as g
    vr=g.caracteres_de_la_fase(m,8)
    grid=g.mapa_de_la_fase(m,8)
    width=len(grid[0])
    eq(ptr(3,'room_width',7),width,'entire map width')
    tiles,attrs,native_chr,pal=encode_background(g.dibuja_mapa(vr,grid))
    chars=np.asarray(grid)
    wall_max=orig(0x9903)[0]
    columns=pack_columns(tiles,attrs,(chars!=0)&(chars<wall_max))
    eq(read(end+6,labels['room_palettes']+112,16),pal,'terrain palettes')
    off=16+n8[4]*16384
    def chr_sheet(page):
        k=off+page*1024
        return n8[k:k+4096]
    bg=chr_sheet(val(3,'room_chr',7))
    seq=ptr(3,'room_sequence',7)
    seqbank=val(3,'room_sequence_bank',7)
    used=set()
    for x in range(width):
        from packed_fields import cartridge_column
        rec=cartridge_column(read,seqbank,seq,x)
        eq(rec,columns[x],('tile IDs, attributes and collision',x))
        used.update(rec[:22])
    for i in used:
        eq(bg[16*i:16*i+16],native_chr[16*i:16*i+16],('terrain pixels',i))
    entry=word(0x6f51)
    door=word(0x8836)
    stop=word(0x8877)
    for k,x in [('fort_start',entry),('fort_door',door),('fort_stop',stop)]:
        eq(256+val(bank,k),x,k)
    eq(ptr(3,'end',7),word(0x4499+8*6+4),'initial scroll limit')
    eq(ptr(3,'checkpoint',7),word(word(0x41dc)+2*8)-31,'midfield restart')
    sector=orig(word(word(0xa391)+16),16)
    eq(read(end+5,labels['sectors']+112,16),sector,'sector waves')
    events=[]
    for kind,p in enumerate((word(0x90d5),word(0x62dd))):
        p=word(p+16)
        while word(p)!=65535:
            events.append((word(p),kind,orig(p+2)[0]))
            p+=3
    events.sort(key=lambda e:e[:2])
    hatches=[]
    for i,(x,kind,flags) in enumerate(events):
        eq(val(bank,'s8_page',i)*256+val(bank,'s8_col',i),x,('spawn',i))
        eq(val(bank,'s8_flags',i),flags,('carrier/side',i))
        if kind:hatches.append((x,flags))
        eq(val(bank,'s8_install',i),len(hatches) if kind else 0,'independent installation slot')
        eq(val(bank,'s8_top',i),40+8*(flags&31),'installation height')
    rocks=[]
    for i in range(orig(0xac0f)[0]):
        mark=word(word(0xac0b)+2*i)
        rocks.append(mark&0x7fff)
        eq(val(bank,'s8_rock_page',i)*256+val(bank,'s8_rock_col',i),rocks[-1],'rock marker')
        eq(val(bank,'s8_rock_x',i),8+orig(0xac46 if mark&0x8000 else 0xac41)[0],'rock X')
    for i in (1,2,3):
        eq(val(bank,'s8_rock_y',i),40+orig(word(0xac5c)+1+i)[0],'rock row')
    for rank in range(7,16):
        eq(val(bank,'s8_walk_gap',rank),orig(0xa61e)[0]-4*rank,'Ducker delay')
        for j in range(64):
            i=(rank-7)*64+j
            value=val(bank,'s8_rock_speed_lo',i)+256*val(bank,'s8_rock_speed_hi',i)
            eq(value,(rank+orig(0xad22)[0])*orig(0x6853+j)[0]*8//256,'rock aim')
    eq(read(bank,'s8_bursts',16),orig(0xa4aa,16),'ranked tracker bursts')
    eq(read(bank,'fort_guard_hp',2),bytes(orig(p)[0] for p in (0x881b,0x882b)),'guard HP')
    eq(read(bank,'s8_shot_start',2),bytes(orig(p)[0] for p in (0x881a,0x882a)),'independent gun clocks')
    eq(read(bank,'fort_muzzle',28),orig(0x8a93,28),'all signed muzzle offsets')
    eq(read(bank,'fort_hold',2),orig(0x883b,2),'shutter timer')
    eq(read(bank,'fort_aim',32),orig(0x8b2c,32),'guard steering')
    def signed(v):return (v+128)%256-128
    panels=[]
    for i in range(14):
        p=word(0x8b4c+i*2)
        dy,dx,h,w=orig(p,4)
        gy=orig(0x8815 if i<7 else 0x8825)[0]
        panels.append((entry+dx//8,(gy+signed(dy))//8,w,h,orig(p+4,w*h)))
    for i in range(6):
        panels.append((door,orig(0x884e)[0]//8,4,6,orig(0x8953+24*i,24)))
    for i in range(6):
        x,y,frame=orig(0x88f8+3*i,3)
        p=5*8192+((word(0x48cc)+4*frame)&8191)
        panels.append((256+x,y//8,2,2,m[p:p+4]))
    for x,flags in hatches:
        for frame in (2,3):
            panels.append((x,flags&31,4,4,orig(word(word(0x61f8)+2*frame),16)))
    groups=[(0,7),(7,14),(14,20),*((i,i+1) for i in range(20,26)),(26,28),(28,30)]
    footprints=[set(x for px,_,w,*_ in panels[a:b] for x in range(px,px+w)) for a,b in groups]
    assert len(set.union(*footprints))<64
    for x in range(256,stop+8):
        found=[j for j,cols in enumerate(footprints) if x in cols]
        eq([val(bank,'s8_scene_lane'+str(i),x-256) for i in range(2)],(found+[255,255])[:2],('shared overlay column',x))
    for j,cols in enumerate(footprints):
        eq(val(bank,'s8_scene_first',j),min(cols)&255,'first redraw column')
        eq(val(bank,'s8_scene_width',j),max(cols)-min(cols)+1,'redraw span')
    from PIL import Image
    for i,(x,y,w,h,cells) in enumerate(panels):
        eq((val(bank,'fort_left',i)+256,val(bank,'fort_row',i),val(bank,'fort_width',i),val(bank,'fort_height',i)),(x,y,w,h),('panel geometry',i))
        pic=read(bank,ptr(bank,'fort',i),w*h)
        mask=read(bank,ptr(bank,'fort_solid',i),w)
        for dx in range(w):
            solid=0
            for dy in range(h):
                ch=cells[dy*w+dx]
                solid|=int(0<ch<wall_max)<<dy
                xx,yy=x+dx,y+dy
                rec=columns[xx]
                shift=((xx//2)&1)*2+((yy//2)&1)*4
                color=(rec[25+yy//4]>>shift)&3
                inks=RGB[np.frombuffer(pal[4*color:4*color+4],np.uint8)].astype(np.int32)
                im=Image.new('RGB',(8,8))
                g.dibuja_caracter(im.load(),vr,ch,0,0,yy//8)
                delta=np.asarray(im).astype(np.int32)[:,:,None,:]-inks
                expected=packed_tile((delta**2*[3,5,2]).sum(axis=3).argmin(axis=2))
                index=pic[dx*h+dy]
                eq(bg[16*index:16*index+16],expected,('panel CHR',i,dx,dy))
            eq(mask[dx],solid,('panel collision',i,dx))
    cold=code(4,'warm_room','read_column')
    sig=bytes.fromhex('e007d002a9')
    from latis_fields import legacy_objects
    obj=legacy_objects(n8,off,cold[cold.index(sig)+len(sig)],val(3,'ship_axis_page'))
    patterns=[tiles_nes(s) for s in (bg,obj)]
    ink=RGB[np.frombuffer(read(3,'sprite_palettes',16),np.uint8).reshape(4,4)[:,1:]].astype(np.int32)
    dispatch=code(combat,'actor_test','local_interval')
    sig=op(0x20,'eighth_pose')+bytes.fromhex('1869')
    maskbase=dispatch[dispatch.index(sig)+len(sig)]
    expected_art=[im for _,im in curve_frames()]
    expected_art.extend(formation(6,j,0x22,1)[1] for j in (0x16,0x18,0x17))
    expected_art.extend(im for _,im in stone_frames())
    expected_art.extend(formation(9,j,f,2)[1] for f in (0,128) for j in range(0x22,0x1d,-1))
    native_count=len(expected_art)
    cyc=orig(word(0x5ef7),8)
    for n in sorted(set(cyc)):
        p=5*8192+((word(0x48cc)+4*n)&8191)
        expected_art.append(tile_image(vr,np.frombuffer(m[p:p+4],np.uint8).reshape(2,2),3,g.PALETA,True))
    # Gradius II art rule (22/12/2026): the MSX hatchlings are compared after
    # the same redraw the build applies (g2_sprites).
    from g2_sprites import restyle_art
    expected_art=[im for _,im in restyle_art([("nes" if i<native_count else "msx-",im) for i,im in enumerate(expected_art)],
                                              palette=bytes(read(3,'sprite_palettes',16)),flips=True)]
    eq(read(bank,'s8_children',8),bytes(22+n-min(cyc) for n in cyc),'hatchling animation order')
    def mask_pixels(alpha):
        return bytes(sum(int(alpha[y,x+k])<<k for k in range(8)) for x in (0,8) for y in range(16))
    def raster(addr,source_bank):
        parts=read(source_bank,addr+1,4*read(source_bank,addr,1)[0])
        for dy,t,a,dx in struct.iter_unpack('bBBb',parts):
            sheet=patterns[t&1];top=t&254
            pixels=np.vstack((sheet[top],sheet[top+1]))
            if a&64:pixels=pixels[:,::-1]
            if a&128:pixels=pixels[::-1]
            yield dy+8,dx+8,a&3,pixels
    for i,im in enumerate(expected_art):
        source=np.asarray(im)
        alpha=source[:,:,3]!=0
        recon=np.zeros((16,16),bool)
        for y,x,a,pix in raster(ptr(bank,'s8_shapes',i),bank):
            part=source[y:y+16,x:x+8]
            opaque=part[:,:,3]!=0
            d=((part[:,:,:3].astype(np.int32)[:,:,None,None,:]-ink)**2*[3,5,2]).sum(axis=4)
            best=int(d.min(axis=3)[opaque].sum(axis=0).argmin())
            eq(a,best,('sprite palette',i))
            np.testing.assert_array_equal(pix,np.where(opaque,1+d[:,:,best].argmin(axis=2),0))
            recon[y:y+16,x:x+8]|=pix!=0
        np.testing.assert_array_equal(recon,alpha)
        eq(read(combat,ptr(combat,'ink',maskbase+i),32),mask_pixels(alpha),('actor collision mask',i))
    for i in range(6):
        _,y,_,_,cells=panels[20+i]
        im=tile_image(vr,np.frombuffer(cells,np.uint8).reshape(2,2),y,g.PALETA,True)
        eq(read(combat,ptr(combat,'ink',maskbase+27+i),32),mask_pixels(np.asarray(im)[:,:,3]!=0),'terminal actor mask')
    # Fighters, both Ducker directions and both ceiling/floor orientations
    # live in the shared OBJ atlas. Read the actual stage-eight CHR window.
    fighter_base=val(4,'flyer_pose')
    walk_base=val(4,'walk_cycle')
    def shared_pose(image,addr,b):
        target=np.asarray(image)[:,:,3]!=0
        recon=np.zeros((16,16),bool)
        for y,x,a,pixels in raster(addr,b):
            recon[y:y+16,x:x+8]|=pixels!=0
        np.testing.assert_array_equal(recon,target)
    for i in range(3):
        shared_pose(formation(3,8+i,0,1)[1],ptr(3,'shape',fighter_base+i),3)
    for i in range(6):
        im=formation(12,0x31+i,0x22,3)[1]
        shared_pose(im,ptr(3,'shape',walk_base+i),3)
        shared_pose(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM),ptr(end+1,'s4_ceiling',i),end+1)
    # Confirm the dispatch selects the original cutoff, not the 128-column
    # limit of the preceding field. Confirm shared group art and timings.
    eq(orig(word(0xa532)+8)[0],0x22,'all opening aircraft turn')
    eq(read(end+5,'s7_open_y',2),bytes(orig(p)[0]+40 for p in (0xa599,0xa59e)),'opening heights')
    eq(read(end+5,'s4_walk_y',8),bytes(v+40 for v in orig(word(0xa628),8)),'Ducker sides')
    uses(end+5,'field_open_groups','s3_sector',bytes([0xc9,orig(0xa521)[0]]),op(0xb9,'s7_open_y'))
    uses(bank,'s8_reset','s8_tick',bytes([0xa9,orig(0x420f)[0]])+op(0x8d,0x7222))
    uses(end+5,'s4_sector_tick','s4_walkers',op(0xb9,labels['sectors']+112),op(0x20,'s4_walkers'))
    uses(end+5,'s4_walkers','s4_ground_wave',op(0xad,0x7204))
    uses(bank,'s8_installations','s8_rocks',op(0x20,'eighth_mount'),op(0x9d,0x7205))
    uses(bank,'s8_actor','s8_aim',bytes.fromhex('69 08 90 02 a9 ff'),op(0x20,'fire_aimed'))
    uses(bank,'s8_fort_step','fort_set_timer',op(0xad,0x7210),op(0x20,'fort_countdown'),op(0x4c,'start_dissolve'))
    uses(bank,'s8_hit','s8_intersect',op(0x20,'s8_muzzle'),op(0x20,'s8_intersect'),op(0x20,'s8_hurt_gun'))
    uses(bank,'s8_finish_block','s8_fort_step',bytes([0xa9,2])+op(0x20,'blast_spawn'))
    for room in (6,11):eq(val(3,'exit_normal',room),7,'continuous warp into final field')
    eq(val(3,'exit_normal',7),255,'end of first chapter')
    uses(4,'step_world','move_ship',op(0x20,'eighth_tick'),op(0x20,'fort_step'),op(0x20,'fort_column'))
    uses(bank,'s8_tick','s8_installations',op(0x20,'eighth_groups'),op(0x20,'s8_rocks'),op(0x20,'s8_hatches'))
    uses(bank,'s8_fort_column','fort_guns',op(0x20,'eighth_alloc'),bytes([0xa9,22]))
    uses(4,'transition','draw_all',op(0x4c,'flow_begin'))
    uses(3,'flow_mount','flow_erase_vblank',op(0x4c,'start_ending'))
    origin=16+n8[4]*16384
    def window(page):
        return n8[origin+page*1024:origin+(page+3)*1024]
    plain=window(val(3,'room_chr',7))
    edits={}
    for i,(x,y,w,h,source) in enumerate(panels):
        names=read(bank,ptr(bank,'fort',i),w*h)
        for dx in range(w):edits.setdefault(x+dx,set()).update(names[dx*h:(dx+1)*h])
    for pose,mask in enumerate((254,252,248,240,224,192,128,0)):
        sheet=window(val(3,'dissolve_chr',8+pose))
        names={0}
        for x in range(stop-33+4*pose,stop+3):
            names.update(columns[x][:22])
            names.update(edits.get(x,()))
        for tile in names:
            for line in range(16):
                k=16*tile+line
                rot=(3*line)%8
                eq(sheet[k],plain[k]&((mask>>rot)|(mask<<(8-rot)))&255,'stage eight visible dissolve')
    return {'rom_msx':msx['sha256'],'rom_gradius_ii':gii['sha256'],'map_columns':width,'map_cells':width*22,
            'map_tiles':len(used),'sector_masks':list(sector),'mounts':len(events)-len(hatches),'hatches':len(hatches),
            'stone_markers':rocks,'stone_groups_before_fortress':sum(c<entry for c in rocks),
            'guard_entry':entry,'door':door,'final_scroll_stop':stop,'panel_packets_checked':len(panels),
            'field_actor_poses_checked':len(expected_art)+15,'gradius_ii_poses_including_reflections':32,'terminal_actors':6,'warp_to_first_ending':True}
