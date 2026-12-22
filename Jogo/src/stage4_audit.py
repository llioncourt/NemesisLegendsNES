"""Read the fourth field back from the shipped mapper-85 cartridge."""
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

from assets import BASE, RGB, cartridge, encode_background, tiles_nes
from stage4 import source_art, stage_source
from flight_combat import opaque, pieces
from n1_formations import rank_values
from n1_rank_audit import RAM

# Stage 4 at a cold start on the main route: E111 = stage - 1, no power-up.
REFERENCE_RANK = 3


def check_routes(tables, start_x, start_y, duration, gap, capacity, min_y):
    # The MSX's ten equality tests are followed by alignment and a leftward exit.
    # Walking the decoded route is arithmetic on data, independent of either CPU.
    expected = [(230,24),(206,48),(152,48),(128,24),(102,24),
                (78,48),(24,48),(8,32),(8,120),(224,120)]
    def travel(pilot, launch):
        x,y,state = start_x,start_y,0
        for tick in range(1,1201):
            if state<10:
                x = (x+tables['s4_dx'][state])&255
                y = (y+tables['s4_dy'][state])&255
                pos = y if tables['s4_axis'][state] else x
                if pos==tables['s4_threshold'][state]:
                    if (x,y-32)!=expected[state]:
                        raise ValueError(('Formation waypoint',state,x,y))
                    state+=1
            elif state==10:
                delta = pilot(launch+tick)-8-y
                if abs(delta)<=8:
                    state+=1
                else:
                    y+=2 if delta>0 else -2
                    if not 0x30<=y-32<0x88:
                        state+=1
            else:
                x=(x-2)&255
                if x>=0xf0:
                    return tick
        raise ValueError('A formation did not exit')
    pilots = [lambda tick,y=y:y for y in range(min_y,206)]
    def triangle(t, speed):
        span=205-min_y
        return min_y+abs((speed*t)%(2*span)-span)
    pilots.extend(lambda tick,v=v:triangle(tick,v) for v in (1,2,4))
    count=maximum=last=0
    for pilot in pilots:
        alive=[]
        for when in range(gap,duration,gap):
            alive=[until for until in alive if until>when]
            if len(alive)>=capacity:
                raise ValueError('Source formation exhausted its eight slots')
            until=when+travel(pilot,when)
            alive.append(until)
            last=max(last,until)
            maximum=max(maximum,len(alive))
            count+=1
    return {'ship_paths_checked':count,'pilot_paths':len(pilots),'max_concurrent_on_tested_paths':maximum,
            'latest_exit_tick_on_tested_paths':last,'launch_ticks':list(range(gap,duration,gap)),
            'native_waypoints_xy':expected}


def make_atlas(output, field, figures, points):
    canvas = Image.new('RGB',(944,924),(17,19,25))
    draw = ImageDraw.Draw(canvas)
    draw.text((16,9),'NEMESIS  /  FASE 4',fill=(246,245,232))
    draw.text((16,28),'Mapa e sprites da ROM do N8. Os números indicam as colunas do MSX.',fill=(199,205,216))
    columns=field.width//8
    for row in range(4):
        start=columns*row//4
        stop=columns*(row+1)//4
        y=55+197*row
        draw.text((16,y-5),f'{start:03d} - {stop-1:03d}',fill=(189,206,236))
        canvas.paste(field.crop((8*start,0,8*stop,field.height)),(16,y+10))
        for value,label in points:
            if start<=value<stop:
                x=16+8*(value-start)
                draw.line((x,y+6,x,y+10),fill=(255,204,105))
                draw.text((x+2,y-5),f'{value}  {label}',fill=(255,204,105))
    draw.text((16,839),'Formação antes do Big Core',fill=(235,239,244))
    draw.text((280,839),'Cinco canhões',fill=(235,239,244))
    draw.text((566,839),'Projéteis',fill=(235,239,244))
    for i,im in enumerate(figures):
        x = 16+100*i if i<2 else 280+49*(i-2) if i<7 else 566+60*(i-7)
        zoom=2
        im=im.resize((im.width*zoom,im.height*zoom),Image.Resampling.NEAREST)
        canvas.paste(im,(x,856),im)
    canvas.save(output/'nemesis-fase-4.png')


def verify_fourth(rom,labels,end_bank,report,output):
    act,combat,third,flow=end_bank+1,end_bank+3,end_bank+5,end_bank+6
    fixed=2*rom[4]-1
    chroff=16+16384*rom[4]
    def read(bank,addr,n=1):
        addr=labels[addr] if isinstance(addr,str) else addr
        at=16+8192*bank+(addr&8191)
        if (addr&8191)+n>8192:
            raise ValueError(('Stage 4 read crosses bank',bank,addr,n))
        return rom[at:at+n]
    def value(bank,name,index=0):
        return read(bank,labels[name]+index)[0]
    def pair(bank,name,index):
        return value(bank,name+'_lo',index)+256*value(bank,name+'_hi',index)
    def pose(bank,name,i):
        addr=pair(bank,name,i)
        return list(struct.iter_unpack('bBBb',read(bank,addr+1,4*read(bank,addr)[0])))
    def require(bank,start,stop,*patterns):
        a=labels[start]
        code=read(bank,a,labels[stop]-a)
        for part in patterns:
            if part not in code:
                raise ValueError(('Stage 4 instruction',start,part.hex()))
    def op(code,target):
        addr=labels[target] if isinstance(target,str) else target
        return bytes([code])+struct.pack('<H',addr)

    row,source=cartridge('MSX','gradius')
    constants,expected=stage_source(source)
    tables={}
    for key,vals in expected.items():
        # The stage 4 masks are rows 48..63 of the room-indexed 'sectors' table.
        tables[key]=list(read(third,labels['sectors']+48 if key=='s4_sectors' else key,len(vals)))
        if tables[key]!=vals:
            raise ValueError(('Stage 4 source table',key))

    # Check the call sites and both sides of each actual mapper switch.
    def bankset(n):
        return bytes([0xa9,n,0x8d,0,0x90])
    require(4,'step_world','move_ship',op(0x20,'fourth_tick'),op(0xad,0x7d40))
    require(fixed,'fourth_tick','fourth_hit',bankset(third)+op(0x4c,'s4_tick'))
    require(fixed,'fourth_hit','fourth_bounds',bankset(third)+op(0x4c,'s4_hit'))
    require(fixed,'fourth_bounds','fourth_row',bankset(third)+op(0x20,'s4_bounds')+op(0x4c,'fourth_combat_return'))
    require(fixed,'fourth_row','fourth_combat_return',bankset(third)+op(0x20,'s4_row'))
    if read(fixed,'fourth_combat_return',6)!=bankset(combat)+b'\x60':
        raise ValueError('Stage 4 collision returns in the wrong PRG bank')
    require(4,'shot_hits_actor','harm',op(0x20,'fourth_hit'))
    require(4,'bolts_step','bolts_draw',op(0x20,'stage4_bolt_wall'))
    require(4,'bolts_draw','arms_clear',op(0x20,'stage4_bolt_draw'))
    require(third,'s4_tick','s4_sector_tick',op(0x20,'s4_rush')+op(0x4c,'s4_sector_tick'),
            op(0x20,'s4_start_nodes'),bytes([0xc9,constants['S4_STOP']&255]),
            bytes([0xc9,constants['S4_NODES']&255]),
            bytes([0xa9,constants['S4_DURATION']&255])+op(0x8d,0x7dc9),
            bytes([0xa9,constants['S4_DURATION']>>8])+op(0x8d,0x7dca))
    require(third,'s4_sector_tick','s4_walkers',op(0x20,'field_open_groups'),op(0xb9,'sectors'),
            op(0x20,'fourth_fliers'),op(0x20,'s4_walkers'),op(0x4c,'s4_ground_wave'))
    require(third,'s4_start_nodes','s4_nodes_tick',bytes([0xa9,constants['S4_NODE_HP']])+op(0x9d,0x7e00))
    require(third,'s4_nodes_tick','s4_rush',op(0x20,'bolt_slot'),bytes([0xa9,constants['S4_BOLT_VX']]),
            op(0xad,RAM['n1_reload']))
    require(third,'s4_start_nodes','s4_nodes_tick',op(0xad,RAM['n1_node_gap'])+op(0x8d,0x7dcb)+op(0x8d,RAM['n1_reload']))
    require(third,'s4_tick','s4_sector_tick',op(0xad,RAM['n1_s4_gap'])+op(0x8d,0x7dcb)+op(0x8d,RAM['n1_reload']))
    require(third,'s4_rush','s4_move',op(0xad,RAM['n1_reload']),bytes([0xa9,constants['S4_SHIP_HP']]),
            op(0x20,'s4_move'),op(0xbd,0x7040),op(0xbd,0x7030),op(0x8d,0x7d40))
    require(third,'s4_move','fourth_actor_shape',op(0x79,'s4_dx'),op(0x79,'s4_dy'),
            op(0xb9,'s4_axis'),op(0xd9,'s4_threshold'),bytes.fromhex('c0 0a'),bytes.fromhex('c9 f0'))
    require(combat,'special_path','kill_actor',op(0x20,'fourth_bounds'),op(0x4c,'boss_path'))
    require(third,'s4_cockpit','s4_ink',op(0x20,'s4_bounds'),op(0x20,'s4_row'),op(0x20,'s4_first_ink'))
    require(third,'live_stage_draw','live_maybe_prepare',op(0x20,'s4_draw_objects'))
    require(third,'s4_draw_objects','s4_cockpit',op(0x20,'stage4_smooth'),op(0x20,'s4_shape'))
    require(4,'transition','draw_all',op(0x4c,'flow_begin'))
    if value(3,'exit_normal',2)!=3 or value(3,'exit_normal',3)!=4 or pair(3,'end',3)!=constants['S4_BOSS']:
        raise ValueError('Stage 4 entry, Big Core or warp destination')

    width=pair(3,'room_width',3)
    seq=pair(3,'room_sequence',3)
    bank=value(3,'room_sequence_bank',3)
    page=value(3,'room_chr',3)
    page4=rom[chroff+1024*page:chroff+1024*page+4096]
    tiles=tiles_nes(page4)
    pal=read(flow,labels['room_palettes']+3*16,16)
    obj=bytearray(read(3,'sprite_palettes',16))
    obj[14]=report['first_nemesis_stage_2']['tracker_ink']
    sys.path.insert(1,str(BASE/'vendor/msx-gradius/tools'))
    import graficos as g
    grid=np.asarray(g.mapa_de_la_fase(source,4))
    if grid.shape!=(22,width):
        raise ValueError(('Different native map dimensions',grid.shape,width))
    tms=g.dibuja_mapa(g.caracteres_de_la_fase(source,4),grid.tolist())
    from g2_fields import FIELDS, field_background
    if 4 in FIELDS:
        # Gradius II art standard (g2_fields.py): the same inking as the build.
        ids,attrs,patterns,reference_palette=field_background(4,tms,g.PALETA)
    else:
        ids,attrs,patterns,reference_palette=encode_background(tms)
    if pal!=reference_palette:
        raise ValueError('Stage 4 field palette')
    native_tiles=tiles_nes(patterns)
    rgb=np.zeros((176,width*8,3),np.uint8)
    colors=RGB[np.frombuffer(pal,np.uint8)]
    for x in range(width):
        from packed_fields import cartridge_column
        col=cartridge_column(read,bank,seq,x)
        expected_walls=((0<grid[:,x])&(grid[:,x]<0x77))|((0xba<=grid[:,x])&(grid[:,x]<0xc6))
        if sum(int(s)<<y for y,s in enumerate(expected_walls))!=int.from_bytes(col[22:25],'little'):
            raise ValueError(('Stage 4 collision column',x))
        for y in range(22):
            group=(col[25+y//4]>>((x&2)+2*(y&2)))&3
            pattern=tiles[col[y]]
            if group!=attrs[y//2,x//2] or not np.array_equal(pattern,native_tiles[ids[y,x]]):
                raise ValueError(('Stage 4 native tile or attribute',x,y))
            rgb[8*y:8*y+8,8*x:8*x+8]=colors[group*4+pattern]

    # Follow the muzzle and the same tile probed by the port as the camera advances.
    # A gun that spawns its missile inside the carrier hull cannot threaten the pilot.
    # The guns step every $5C - 4*E111 updates (p02:$8E80), latched at their start.
    volleys_by_rank={}
    for rank in range(16):
      volleys={}
      period=rank_values(rank)['node']
      for elapsed in range(period,256,period):
        visible=[]
        for i,node_x in enumerate(tables['s4_node_x']):
            screen_x=node_x-elapsed-1
            if screen_x<constants['S4_NODE_MIN_X']:
                continue
            origin=screen_x-constants['S4_MUZZLE']
            native_row=(tables['s4_muzzle_y'][i]-4-32)//8
            for flight in range(1,65):
                x=origin+flight*(constants['S4_BOLT_VX']-256)
                if x<0:
                    break
                world=constants['S4_NODES']-31+(elapsed+flight+x)//8
                tile=grid[native_row,world]
                if 0<tile<0x77 or 0xba<=tile<0xc6:
                    break
            if flight<3:
                raise ValueError(('Projectile obstructed at emission',elapsed,i,x))
            visible.append(i)
        if visible:
            volleys[elapsed]=visible
      volleys_by_rank[rank]=volleys
    volleys=volleys_by_rank[REFERENCE_RANK]
    if list(volleys.values())!=[list(range(5))]*2:
        raise ValueError(('Stage 4 gunfire at the reference difficulty',volleys))

    hull_ink=[]
    figures=[]
    actual_art=source_art(source,row)
    for i,(key,image) in enumerate(actual_art):
        parts=pose(third,'s4_shapes',i)
        if not parts or any(t&1 for _,t,_,_ in parts):
            raise ValueError(('Wrong 8x16 CHR half',key))
        painted=opaque(parts,page4)
        dx,dy=(8,8) if i<12 else (8,4) if i>=19 else (0,0)
        reference={(int(x)-dx,int(y)-dy) for y,x in zip(*np.asarray(image)[:,:,3].nonzero())}
        if reference!=painted:
            raise ValueError(('Stage 4 sprite silhouette',key))
        if i<12:
            mi=24+i if i<8 else 32+i
            mask=read(combat,pair(combat,'ink',mi),32)
            collision={(x-8,y-8) for y in range(16) for x in range(16) if mask[x//8*16+y]&(1<<(x&7))}
        elif i<19:
            w,h=image.size
            stride=w//8
            mask=read(third,pair(third,'s4_masks',i-12),h*stride)
            collision={(x,y) for y in range(h) for x in range(w) if mask[y*stride+x//8]&(1<<(x&7))}
            hull_ink.append(len(collision))
        else:
            collision=None
        if collision is not None and painted!=collision:
            raise ValueError(('Stage 4 projectile/contact mask',key))
        if i>=12:
            w,h=image.size
            pixels=np.zeros((h,w,4),np.uint8)
            for (x,y,piece),(_,_,attr,_) in zip(pieces(parts,page4),parts):
                yy,xx=piece.nonzero()
                pixels[y+dy+yy,x+dx+xx,:3]=RGB[np.asarray(obj)[4*(attr&3)+piece[yy,xx]]]
                pixels[y+dy+yy,x+dx+xx,3]=255
            figures.append(Image.fromarray(pixels))

    resident=1024*value(3,'ship_axis_page',0)+chroff
    sprites=rom[resident:resident+4096]
    for i in range(6):
        ground=opaque(pose(3,'shape',report['ship_pose_count']+3+i),sprites)
        upside_down=opaque(pose(act,'s4_ceiling',i),sprites)
        mask=read(combat,pair(combat,'ink',46+i),32)
        hit={(x-8,y-8) for x in range(16) for y in range(16) if mask[x//8*16+y]&(1<<(x&7))}
        if upside_down!={(x,-1-y) for x,y in ground} or hit!=upside_down:
            raise ValueError(('Reflected walker art and hitbox',i))
    routes=check_routes(tables,constants['S4_SHIP_X'],constants['S4_SHIP_Y'],
                        constants['S4_DURATION'],rank_values(REFERENCE_RANK)['s4_gap'],constants['S4_SLOTS'],value(end_bank+6,'min_ship_y',3))
    make_atlas(output,Image.fromarray(rgb),figures,[(value(3,'lava_stage4_col')+256,'Erupção'),
               (constants['S4_NODES'],'Canhões'),(constants['S4_STOP'],'Formação'),(constants['S4_BOSS'],'Big Core')])
    return {'source':'finished N8 PRG/CHR and original cartridges','world_columns':width,'map_and_collision_cells':width*22,
            'producer_sectors':len(tables['s4_sectors']),'poses_with_source_silhouette':len(actual_art),
            'reflected_walker_poses_and_masks':6,'object_mask_opaque_pixels':hull_ink,
            'unopposed_battery_volleys':volleys,'reference_rank':REFERENCE_RANK,
            'battery_volleys_by_rank':{r:list(v) for r,v in volleys_by_rank.items()},'routes':routes,'stage_exit':value(3,'exit_normal',3)+1,'emulator_or_hardware_run':False}
