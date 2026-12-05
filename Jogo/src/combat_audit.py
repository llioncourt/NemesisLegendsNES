"""Inspect the final NES graphics, collision geometry, weapon operands and preview scores."""
import numpy as np
from PIL import Image
from assets import RGB, cartridge, compose, tiles_nes

def verify_combat(rom,labels,end,report,output):
    chr_base=16+rom[4]*16384
    def read(bank,cpu,n):
        i=16+bank*8192+(cpu&8191)
        return rom[i:i+n]
    def data(bank,name,n):return read(bank,labels[name],n)
    def pointer(bank,name,i):
        return data(bank,name+"_lo",i+1)[i]+256*data(bank,name+"_hi",i+1)[i]
    def pattern(page):
        i=chr_base+1024*page
        return tiles_nes(bytes(4096)+rom[i:i+4096])
    p=report["ship_pose_count"];stage2=p+len(report["encounter_poses"]);arm=stage2-23
    combat=end+3
    first=data(3,"ship_axis_page",1)[0];second=data(3,"sequel_sprite_page",1)[0]
    from latis_fields import sequel_objects
    tiles={first:pattern(first),second:tiles_nes(bytes(4096)+sequel_objects(rom,labels))}
    pals={first:np.frombuffer(data(3,"sprite_palettes",16),np.uint8),
          second:np.frombuffer(data(3,"sequel_palette",16),np.uint8)}
    def sprite(i,page):
        addr=pointer(3,"shape",i)
        n=read(3,addr,1)[0]
        parts=np.frombuffer(read(3,addr+1,4*n),np.uint8).astype(int).reshape(-1,4)
        parts[:,[0,3]]=(parts[:,[0,3]]+128)%256-128
        im=compose(parts.tolist(),tiles[page],pals[page],RGB).convert("RGBA")
        left,top=int(parts[:,3].min()),int(parts[:,0].min())
        yy,xx=np.nonzero(np.array(im)[:,:,3])
        return set(zip(xx+left,yy+top)),im,left,top
    sprites=[(p+i,first) for i in range(13)]+[(stage2+i,second) for i in range(10)]+[(p+23,first)]
    masks=[]
    for i,(pose,page) in enumerate(sprites):
        ink=sprite(pose,page)[0];packed=read(combat,pointer(combat,"ink",i),32)
        actual={(x-8,y-8) for y in range(16) for x in range(16) if packed[y+16*(x//8)]&(1<<(x%8))}
        if actual!=ink:raise ValueError(("Enemy collision and final OAM",pose))
        masks.append(actual)
    for i in range(20):
        ink=sprite(arm+i,first)[0];w=8 if i<18 else 32
        raw=read(combat,pointer(combat,"arm_pixels",i),w*w//8)
        actual={(x,y) for y in range(w) for x in range(w) if raw[(y*w+x)//8]&(1<<(x%8))}
        if actual!=ink:raise ValueError(("Tentacle collision and OAM anchor",i))
    # Enumerate every interval of a target row, validating encoded left/right masks.
    def span(name):
        lo=data(combat,name+"_lo",16);hi=data(combat,name+"_hi",16)
        return [a+256*b for a,b in zip(lo,hi)]
    left,right=span("span_from"),span("span_to")
    windows=0
    for ink in masks:
        for y in range(16):
            points={x+8 for x,ry in ink if ry==y-8};row=sum(1<<int(x) for x in points)
            for lo in range(16):
                for hi in range(lo,16):
                    if bool(row&left[lo]&right[hi])!=any(lo<=x<=hi for x in points):
                        raise ValueError(("Clipped silhouette",y,lo,hi))
                    windows+=1
    sweeps=[(15,8,0),(p+20,8,-4)]+[(p+i,3,dy) for i in (18,19) for dy in (-2,0,1,2,3)]
    def signed(b):return b if b<128 else b-256
    for i,(pose,dx,dy) in enumerate(sweeps):
        ink=sprite(pose,first)[0]
        swept={(x+k,y+round(k*dy/dx)) for x,y in ink for k in range(dx+1)}
        lt,rt,top,btm=[signed(data(combat,"sweep_"+n,12)[i]) for n in ("left","right","top","bottom")]
        if (lt,rt,top,btm)!=(min(x for x,y in swept),max(x for x,y in swept),min(y for x,y in swept),max(y for x,y in swept)):
            raise ValueError(("Projectile bounds",i))
        at=data(combat,"sweep_offset",12)[i]
        for y in range(top,btm+1):
            l,r=[signed(read(combat,labels["sweep_row_"+n]+at+y-top,1)[0]) for n in ("left","right")]
            xs=[x for x,sy in swept if sy==y]
            if (l,r)!=(min(xs),max(xs)):raise ValueError(("Projectile swept row",i,y))
    # Decode each boss scanline independently from the nametable and selected CHR banks.
    checked=0;frontlines={}
    for name,bank,forms,h in (("big",end+1,4,64),("core",end,10,80)):
        tileset=data(bank,"big_tiles" if name=="big" else "core_nametable",12*(h//8))
        tile=np.frombuffer(tileset,np.uint8).reshape(h//8,12)
        for f in range(forms):
            if name=="big":
                planes=data(bank,"big_pages",forms);pages=[planes[f],planes[0]+1,planes[0]+2,data(3,'room_chr',1)[0]+3]
            else:pages=data(3,"core_chr_pages",4*forms)[4*f:4*f+4]
            chrset=b"".join(rom[chr_base+1024*g:chr_base+1024*(g+1)] for g in pages)
            ink=tiles_nes(chrset)[tile].transpose(0,2,1,3).reshape(h,96)!=0
            directory=read(bank,pointer(bank,name+"_hull_form",f),h)
            decoded=np.array([np.unpackbits(np.frombuffer(read(bank,pointer(bank,name+"_hull_ink",idx),12),np.uint8),bitorder="little") for idx in directory])
            if not np.array_equal(decoded,ink):raise ValueError(("Boss damage shape",name,f))
            checked+=h*96
            if name=="core" and f==9:continue
            low,high=(data(end+1,"big_target",4)[f],data(end+1,"big_target_end",4)[f]) if name=="big" else (16,57)
            reachable=[]
            for y in range(25 if name=="big" else 27,39):
                row=np.flatnonzero(ink[y])
                if len(row) and low<=row[0]<high:reachable.append(y)
            if not reachable:raise ValueError(("Weak point inaccessible from the front",name,f))
            frontlines[f"{name}-{f}"]=reachable
    stripes=data(4,"beam_tiles",16);attrs=data(4,"beam_attrs",2);stripe_checks=0
    for player in range(2):
        _,ref,_,_=sprite(20+29*player,first)
        for i in range(8):
            for page in (first,second):
                tileid=stripes[8*player+i]
                art=compose([[-8,tileid,attrs[player],0]],tiles[page],pals[page],RGB).convert("RGBA")
                arr=np.asarray(art);source=np.array(ref);source[:,i+1:,3]=0
                if not np.array_equal(arr[:,:,3],source[:,:,3]) or not np.array_equal(arr[arr[:,:,3]!=0],source[source[:,:,3]!=0]):
                    raise ValueError(("Cropped Life Force beam",player,i,page))
                stripe_checks+=1
    _,msx=cartridge("MSX","gradius")
    lengths=list(data(combat,"beam_maximum",2));growth,travel,retract=data(combat,"beam_motion",3)
    if lengths!=[8*v for v in msx[0x5dce:0x5dd0]] or [growth,travel,retract]!=[8*msx[0x5e8b],msx[0x5ec0],8*(msx[0x5eb3]-1)]:
        raise ValueError("Laser growth, flight and retraction operands")
    # Endpoints, clipping, and both interleaved OAM phases at every visible width.
    for width in range(1,max(lengths)+1):
        phases=[]
        for frame in range(4):
            step=8 if width<=16 else 16;first_strip=0 if step==8 else 8*(frame&1)
            positions=list(range(first_strip,width,step))
            if frame&2:positions.reverse()
            phases.append({x for start in positions for x in range(start,min(start+8,width))})
        if phases[0]|phases[1]!=set(range(width)) or phases[:2]!=phases[2:]:
            raise ValueError(("Laser OAM refresh coverage",width))
    example=[]
    for cap in lengths:
        for muzzle in (19,92,228):
            leftx=muzzle;remain=cap;length=0;states=[]
            for t in range(16):
                if remain:
                    extend=min(remain,growth);remain-=extend;length+=extend
                else:leftx+=travel
                if leftx>=256:break
                length=min(length,256-leftx);states.append((leftx,length))
            if remain or len(states)>=16 or max(n for _,n in states)!=min(cap,256-muzzle):
                raise ValueError(("Laser viewport exit",cap,muzzle))
            example.append({"level_length":cap,"muzzle_x":muzzle,"visible_tail_and_length_by_tick":states})
    # Check actual entry points for these tables in assembled gameplay.
    def op(code,name):return bytes([code])+labels[name].to_bytes(2,"little")
    mov=read(combat,labels["move_beam"],labels["beam_terrain"]-labels["move_beam"])
    for sig in (op(0xcd,"beam_motion"),op(0xed,"beam_motion"),op(0x20,"beam_terrain"),
                op(0x20,"special_path"),op(0x20,"shoot_actors"),bytes.fromhex("fe096d"),bytes.fromhex("bd126d")):
        if sig not in mov:raise ValueError(("Beam phase dispatch",sig.hex()))
    if data(4,"harm",3)!=bytes.fromhex("adf707"):raise ValueError("Invincibility before shield and death")
    # Compare the actual ROM operands of the original MSX follower and the NES port.
    def msx_code(cpu,n):
        return msx[cpu-0x4000:cpu-0x4000+n]
    gate=msx_code(0x9c57,15)
    if gate!=bytes.fromhex("3a09e0e60fc8fe03c8fe0cc8fe0fc8") or msx_code(0x9c37,6)!=bytes.fromhex("3e08c53d20fc"):
        raise ValueError("MSX directional gate or eight-position pickup queue")
    gate_start=labels['position_options'];trail=labels['option_trail_motion']
    dispatch=read(4,gate_start,trail-gate_start)
    if (dispatch[:4]!=bytes.fromhex("a5 11 c9 0e") or dispatch[6:11]!=bytes.fromhex("ad 3b 65 c9 03")
            or any(dispatch[i]!=0xd0 or gate_start+i+2+dispatch[i+1]!=trail for i in (4,11))
            or dispatch[-3:]!=op(0x4c,'p2_orbit_options')):
        raise ValueError("Native D.VARRIOR switch before the ordinary option trail")
    assert data(4,"option_trail_motion",3)==op(0x4c,"option_trail_fixed")
    motion=data(63,"option_trail_fixed",labels["option_trail_end"]-labels["option_trail_fixed"])
    blocked=[0,gate[7],gate[10],gate[13]]
    if motion[:2]!=bytes.fromhex("a570") or motion[4:8]!=bytes.fromhex("a518290f"):
        raise ValueError("Option count or control input")
    for offset in (2,8,12,16,20):
        if motion[offset]!=0xf0 or offset+2+motion[offset+1]!=len(motion)-1:
            raise ValueError("Stationary formation exits before writing positions")
    if [motion[i] for i in (11,15,19)]!=blocked[1:] or motion[22:24]!=bytes.fromhex("a671"):
        raise ValueError("Option direction mask or queue head")
    first_step=bytes.fromhex("bc8004 a51a 9d8004 8cc004 bca004 a51b 9da004 8cc204")
    second_step=bytes.fromhex("bc8804 adc004 9d8804 8cc104 bca804 adc204 9da804 8cc304")
    wrap=bytes.fromhex("e88a2907857160")
    if motion[24:]!=first_step+bytes.fromhex("a570c90290")+bytes([len(second_step)])+second_step+wrap:
        raise ValueError("Follower coordinates, two separate queues or wrap")
    assert op(0x20,"set_options_banked") in data(4,"set_options",14)
    pickup=data(1,"set_options_banked",labels["set_options_end"]-labels["set_options_banked"])
    if bytes.fromhex("a51aa41be000f006adc004acc204") not in pickup or bytes.fromhex("a207b98004998104b9a00499a104c8cad0f0") not in pickup:
        raise ValueError("Follower pickup seeds the queue from its leader")
    def bridge(bank,entry,extent):
        return op(0x20,"set_options") in data(bank,entry,extent)
    if not all((bridge(4,"enter_room",350),bridge(4,"weapons",400),
                bridge(end+2,"forge_upgrade_action",labels["forge_upgrade_zp"]-labels["forge_upgrade_action"]))):
        raise ValueError("Room, capsule or Have Upgrade bypasses follower initialization")
    pulse=bytes.fromhex("ad84074a4a38e55b1869032903a412f0020904a8")+op(0xb9,"option_pose")
    if pulse not in data(4,"draw_all",labels["smooth_anchor"]-labels["draw_all"]):
        raise ValueError("Option refresh divider, slot phase or player pose selection")
    # Source sprites at their native anchors, in the animation actually selected by the cartridge.
    order=data(4,"option_pose",8)
    for player in range(2):
        frames=[]
        for index in order[4*player:4*player+4]:
            _,im,x,y=sprite(index,first);frame=Image.new("RGBA",(16,16))
            frame.paste(im,(8+x,8+y));frames.append(frame)
        frames[0].save(output/f"option-gradius-ii-j{player+1}.png",save_all=True,append_images=frames[1:],
                       duration=[67,66,67,67],loop=0,disposal=0,blend=0)
    return {"enemy_and_rock_poses":len(masks),"arm_poses":20,"enemy_row_intersections":windows,
            "swept_projectile_profiles":len(sweeps),"boss_pixels_checked":checked,"exposed_weak_point_rows":frontlines,
            "option_trail_samples_per_follower":msx_code(0x9c37,2)[1],"option_hold_directions":blocked,
            "life_force_beam_fragment_checks":stripe_checks,"laser_levels_px":lengths,"growth_px":growth,
            "travel_px":travel,"wall_retraction_px":retract,"laser_edge_cases":example}
