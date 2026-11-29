"""Compile collision silhouettes and laser fragments from the game's hardware sprites."""
import numpy as np
from assets import SHIP_STATES, cartridge, packed_tile, tiles_nes

def pieces(pose,table):
    tiles=tiles_nes(table)
    for y,t,a,x in pose:
        n=t&254
        area=np.vstack((tiles[n],tiles[n+1]))
        if a&128:area=area[::-1]
        if a&64:area=area[:,::-1]
        yield x,y,area

def opaque(pose,table):
    return {(ox+x,oy+y) for ox,oy,area in pieces(pose,table) for y,x in zip(*np.nonzero(area))}

def laser_art(table,poses,db):
    blocks={table[i:i+32]:i//32 for i in range(0,len(table),32)}
    slots=[];attrs=[]
    for player in range(2):
        pose=poses[player*len(SHIP_STATES)+20]
        (x,y,area),=pieces(pose,table)
        if (x,y)!=(0,-8) or not area[7:9].all() or area[:7].any() or area[9:].any():raise ValueError("Life Force laser stripe")
        attrs.append(pose[0][2]&63)
        for width in range(1,9):
            chunk=area.copy();chunk[:,width:]=0
            key=packed_tile(chunk[:8])+packed_tile(chunk[8:])
            pair=blocks.setdefault(key,len(blocks))
            if pair>=128:raise ValueError("Laser fragment capacity")
            slots.append(2*pair+1)
    return b"".join(blocks),db("beam_tiles",slots)+db("beam_attrs",attrs)

def combat_tables(db,pilot,field,enemy_poses,second,turrets,shot,stone_poses,stone_chr,third_poses,third_chr,ceiling_poses,fifth_masks):
    _,msx=cartridge("MSX","gradius")
    def opcode(address,wanted):
        data=msx[address-0x4000:address-0x4000+len(wanted)]
        if data!=wanted:raise ValueError(("MSX weapon operand",hex(address)))
        return data[-1]
    growth=opcode(0x9e8a,bytes.fromhex("0604"))*8
    travel=opcode(0x9ebf,bytes.fromhex("3e20"))
    step=opcode(0x9eb2,bytes.fromhex("d605"))-1
    lengths=[v*8 for v in msx[0x5dce:0x5dd0]]
    if lengths!=[64,120]:raise ValueError("Two original laser lengths")
    out=db("beam_maximum",lengths)+db("beam_motion",[growth,travel,step*8])
    masks=[]
    for p,t in [(p,field) for p in enemy_poses[:13]]+[(p,second) for p in turrets[:10]]+[(enemy_poses[23],field)]+[(p,stone_chr) for p in stone_poses]+[(p,third_chr) for p in third_poses]+[(p,field) for p in ceiling_poses]:
        ink=opaque(p,t)
        if not ink or not all(-8<=x<8 and -8<=y<8 for x,y in ink):raise ValueError("Actor leaves sixteen-pixel local space")
        masks.append(bytes(sum(1<<(x&7) for x in range(x0,x0+8) if (x,y) in ink)
                           for x0 in (-8,0) for y in range(-8,8)))
    names=[]
    shared={}
    for i,m in enumerate(masks+fifth_masks):
        if m not in shared:
            shared[m]=f"ink_actor_{i}";out+=db(shared[m],m)
        names.append(shared[m])
    for part,op in (("lo","<"),("hi",">")):
        out+=f"ink_{part}:\n"
        for i in range(0,len(names),24):
            out+=" db "+",".join(op+k for k in names[i:i+24])+"\n"
    for part,shift in (("lo",0),("hi",8)):
        out+=db("span_from_"+part,[((0xffff<<n)>>shift)&255 for n in range(16)])
        out+=db("span_to_"+part,[(((2<<n)-1)>>shift)&255 for n in range(16)])
    # Per-row swept projectile envelopes. Include both endpoints of the step.
    shots=[(shot[15],pilot,8,0),(enemy_poses[20],field,8,-4)]
    for frame in (18,19):
        for dy in (-2,0,1,2,3):shots.append((enemy_poses[frame],field,3,dy))
    descriptors=[];rows=[]
    for pose,table,dx,dy in shots:
        pixels=opaque(pose,table)
        swept={(x+i,y+int(round(i*dy/dx))) for x,y in pixels for i in range(dx+1)}
        ymin=min(y for x,y in swept);ymax=max(y for x,y in swept)
        descriptors.append((min(x for x,y in swept),max(x for x,y in swept),ymin,ymax,len(rows)))
        for y in range(ymin,ymax+1):
            xs=sorted(x for x,yy in swept if yy==y)
            rows.append((xs[0],xs[-1]))
    for i,name in enumerate(("left","right","top","bottom","offset")):out+=db("sweep_"+name,[(d[i]&255) for d in descriptors])
    out+=db("sweep_row_left",[x&255 for x,_ in rows])+db("sweep_row_right",[x&255 for _,x in rows])
    return out


def arm_collision_table(db,poses,art):
    pointers=[]; blocks=[]; shared={}
    for i,pose in enumerate(poses[:22]):
        size=8 if i<18 else 32
        ink=opaque(pose,art)
        if not all(0<=x<size and 0<=y<size for x,y in ink):raise ValueError("Arm sprite origin")
        packed=bytes(sum(1<<bit for bit in range(8) if (col+bit,row) in ink)
                     for row in range(size) for col in range(0,size,8))
        key=shared.get(packed)
        if key is None:
            key=f"arm_pixels_{i}";shared[packed]=key;blocks.append(db(key,packed))
        pointers.append(key)
    return ("".join(f"arm_pixels_{part}:\n db "+",".join(op+n for n in pointers)+"\n"
                    for part,op in (("lo","<"),("hi",">")))+"".join(blocks))
