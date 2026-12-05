"""The first Nemesis fortress's two rotating guns, shutter, and six wall spawns."""
import struct
import numpy as np
from PIL import Image
from assets import RGB, packed_tile


def compile_fortress(raw, room, db):
    import graficos
    vram=graficos.caracteres_de_la_fase(raw,8)
    def u(addr):
        return raw[0x4000+(addr&8191)]
    def w(addr):
        return u(addr)+256*u(addr+1)
    def signed(v):
        return v if v<128 else v-256
    entry=struct.unpack_from("<H",raw,0x2f51)[0]
    door=w(0x8836)
    final_stop=w(0x8877)
    built=bytearray(room["chr"])
    used=max(max(c[:22]) for c in room["columns"])+1
    cache={bytes(built[i*16:i*16+16]):i for i in range(used)}
    def tile(code,row,x):
        cell=room["columns"][x]
        shift=((x//2)&1)*2+((row//2)&1)*4
        pal=(cell[25+row//4]>>shift)&3
        colors=RGB[np.frombuffer(room["palette"][4*pal:4*pal+4],np.uint8)].astype(np.int32)
        im=Image.new("RGB",(8,8))
        graficos.dibuja_caracter(im.load(),vram,code,0,0,row//8)
        delta=np.asarray(im).astype(np.int32)[:,:,None,:]-colors
        key=packed_tile((delta**2*[3,5,2]).sum(axis=3).argmin(axis=2))
        n=cache.get(key)
        if n is None:
            nonlocal used
            n=used
            used+=1
            if n>=256:raise ValueError("Fortress static/dynamic background exceeds 256 tiles")
            cache[key]=n
            built[n*16:n*16+16]=key
        return n
    panels=[]
    solids=[]
    cutoff=raw[0x9903-0x4000]
    def panel(x,y,width,height,values):
        if len(values)!=width*height or not 0<=y<=22-height:raise ValueError((x,y,width,height))
        pixels=[tile(values[dy*width+dx],y+dy,x+dx) for dx in range(width) for dy in range(height)]
        panels.append((x,y,width,height,pixels))
        solids.append([sum((0<values[dy*width+dx]<cutoff)<<dy for dy in range(height)) for dx in range(width)])
    for frame in range(14):
        p=w(0x8b4c+2*frame)
        y0=u(0x8815 if frame<7 else 0x8825)
        y=(y0+signed(u(p)))//8
        x=entry+u(p+1)//8
        h,wi=u(p+2),u(p+3)
        panel(x,y,wi,h,[u(p+4+i) for i in range(h*wi)])
    for f in range(6):
        panel(door,u(0x884e)//8,4,6,[u(0x8953+24*f+i) for i in range(24)])
    wall_x=[]
    for i in range(6):
        pos=0x88f8+3*i
        x=256+u(pos)
        y=u(pos+1)//8
        picture=u(pos+2)
        p=5*8192+0x11d1+4*picture
        wall_x.append(x&255)
        panel(x,y,2,2,raw[p:p+4])
    if u(0x890a)!=255:raise ValueError("Unterminated fortress spawns")
    # Type 2 is the ceiling hatch. Both installations have separate state.
    def word_at(a):
        return struct.unpack_from("<H",raw,a-0x4000)[0]
    hp=word_at(word_at(0x62dd)+2*8)
    while word_at(hp)!=0xffff:
        col=word_at(hp)
        flags=raw[hp+2-0x4000]
        assert flags>>7==1
        for state in (2,3):
            src=word_at(word_at(0x61f8)+2*state)-0x4000
            panel(col,flags&31,4,4,raw[src:src+16])
        hp+=3
    assert len(panels)==30
    from field_effects import FIRST_PAIR
    if used>FIRST_PAIR*2:
        raise ValueError(("Fortress tiles overlap fixed effects",used))
    room["chr"]=bytes(built)
    room["dissolve_columns"]={}
    for x,y,width,height,names in panels:
        for dx in range(width):
            room["dissolve_columns"].setdefault(x+dx,set()).update(names[dx*height:(dx+1)*height])
    meta={"fort_start":[entry&255],"fort_door":[door&255],"fort_stop":[final_stop&255],
          "fort_hold":raw[0x483b:0x483d],"fort_y_limit":[u(0x8864)],
          "fort_aim":bytes(u(0x8b2c+i) for i in range(32)),
          "fort_muzzle":bytes(u(0x8a93+i) for i in range(28)),
          "fort_gun_y":[u(0x8815)+32,u(0x8825)+32],
          "fort_guard_hp":[u(0x881b),u(0x882b)],"fort_wall_x":wall_x,
          "fort_wall_y":[p[1]*8+32 for p in panels[20:26]],
          "fort_width":[p[2] for p in panels],"fort_height":[p[3] for p in panels],
          "fort_left":[p[0]&255 for p in panels],"fort_row":[p[1] for p in panels]}
    text="".join(db(name,vals) for name,vals in meta.items())
    keys=[f"fort_frame_{i}" for i in range(len(panels))]
    for name,op in (("fort_lo","<"),("fort_hi",">")):
        text+=name+":\n db "+",".join(op+k for k in keys)+"\n"
    for name,panel in zip(keys,panels):
        text+=db(name,panel[-1])
    groups=[range(0,7),range(7,14),range(14,20),*((i,) for i in range(20,26)),(26,27),(28,29)]
    first=[min(panels[i][0] for i in group) for group in groups]
    stop=[max(panels[i][0]+panels[i][2] for i in group) for group in groups]
    if len({x for a,b in zip(first,stop) for x in range(a,b)})>=64:
        raise ValueError("Fortress columns exceed the redraw queue")
    lanes=[[],[]]
    for x in range(256,final_stop+8):
        hits=[n for n,(a,b) in enumerate(zip(first,stop)) if a<=x<b]
        if len(hits)>2:raise ValueError(('Overlapping structures',x,hits))
        for lane,group in zip(lanes,hits+[255,255]):
            lane.append(group)
    text+=db('s8_scene_lane0',lanes[0])+db('s8_scene_lane1',lanes[1])
    text+=db('s8_scene_first',[x&255 for x in first])+db('s8_scene_width',[b-a for a,b in zip(first,stop)])
    text+=f'S8_SCENE_END = {len(lanes[0])}\n'
    text+='fort_solid_lo:\n db '+','.join(f'<fort_solid_{i}' for i in range(len(solids)))+'\n'
    text+='fort_solid_hi:\n db '+','.join(f'>fort_solid_{i}' for i in range(len(solids)))+'\n'
    for i,mask in enumerate(solids):text+=db(f'fort_solid_{i}',mask)
    return text,{k:list(v) for k,v in meta.items()}
