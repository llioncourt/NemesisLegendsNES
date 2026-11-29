"""Place the four Famicom statue orientations on the original MSX islands."""
from functools import lru_cache
import json
import numpy as np
from assets import BASE, RGB, cartridge, catalogue, encode_background, packed_tile, tiles_nes
from flight_seams import physical_bias
from enemy_art import background, book, actor_picture, video

@lru_cache(maxsize=1)
def statues():
    g=book()
    entries={a["id"]:a for a in json.loads((g.root/"lista.json").read_bytes())["assets"]}
    attacks=json.loads((g.root/"ataques/moais-boca-e-aro.json").read_bytes())["instances"]
    selected=[next(i for i in attacks if i["flag"]==f) for f in (0x41,0x43,0x50,0x53)]
    return entries,selected

def rings():
    entries,selected=statues()
    for key in selected[0]["shot"]:
        a=entries[key]
        yield a,actor_picture(a,4,0)

def moai_field(model,vram,g):
    msx,rom=cartridge("MSX","gradius")
    refs={a["id"]:a for a in catalogue(msx,"moais")}
    entries,selected=statues()
    banks,pal=video(4,0)
    art=tiles_nes(banks[4096:])
    width=model["width_tiles"]
    sky=np.asarray([g.columna_de_estrellas(rom,x) for x in range(width)],np.uint8).T.copy()
    # Independently follow the MSX object directory through its terminator.
    # Repaint the source map (including zero cells) before substituting FC art.
    word=lambda a:int.from_bytes(rom[a-0x4000:a-0x4000+2],"little")
    ptr=word(word(0x62dd)+6)-0x4000
    actual=[]
    while int.from_bytes(rom[ptr:ptr+2],"little")!=0xffff:
        distance=int.from_bytes(rom[ptr:ptr+2],"little")
        f=rom[ptr+2]
        actual.append((distance,f&31,3+(f>>6),f,ptr))
        ptr+=3
    recorded=[(e["distance"],e["row"],e["type"],e["flag"],e["file_offset"]) for e in model["objects"]]
    if actual!=recorded or width!=word(0x6e05)+1:
        raise ValueError("Incomplete MSX Moai map or object directory")
    msx_map=sky.copy()
    for e in sorted(model["objects"],key=lambda e:(e["type"],e["row"])):
        src=refs[e["closed_asset"]]["source"]
        def source(key):
            loc=src[key]
            return rom[loc["file_offset"]:loc["file_offset"]+loc["length"]]
        h,w,xy=source("rectangle_layout")
        foot,_=source("strip_selector")
        for dx,dy,data in (((xy&127)//8,xy>>7,np.frombuffer(source("rectangle"),np.uint8).reshape(h,w)),
                            (0,foot//8,np.frombuffer(source("strip"),np.uint8)[None,:])):
            x,y=e["distance"]+dx,e["row"]+dy
            rows=min(data.shape[0],22-y)
            if rows>0:
                msx_map[y:y+rows,x:x+data.shape[1]]=data[:rows]
    if not np.array_equal(msx_map,model["tiles"]):
        raise ValueError("MSX star, rock or statue placement differs from the ROM")
    solids=np.zeros(sky.shape,bool)
    records=[]
    death_forms={}
    closed_tiles={};open_tiles={}
    for event in model["objects"]:
        x,y,kind=event["distance"],event["row"],event["type"]-3
        off=event["file_offset"]
        if int.from_bytes(rom[off:off+2],"little")!=x or rom[off+2]!=event["flag"]:
            raise ValueError("MSX moai placement")
        a=refs[event["closed_asset"]];pose=a["details"]
        source=a["source"]["strip"];start=source["file_offset"]
        strip=rom[start:start+10]
        rows=[n for n,line in enumerate(pose["tiles"]) if list(strip)==line]
        if len(rows)!=1:raise ValueError("MSX island row")
        foot=y+pose["tile_origin_relative"][1]+rows[0]
        if 0<=foot<22:
            sky[foot,x:x+10]=list(strip)
            solids[foot,x:x+10]=np.array([bool(t) and (t<0x77 or 0xa1<=t<0xbc) for t in strip])
        fc=selected[kind]
        closed=entries[fc["mouth_closed"]];opened=entries[fc["mouth_open"]]
        _,shut,colors=background(closed,4,0);_,wide,_=background(opened,4,0)
        wreck=entries[fc["destroyed"]]
        _,dead,_=background(wreck,4,0)
        death_forms[kind]=(shut,wide,dead,wreck["id"])
        if not (colors==1).all():raise ValueError("Statue palette")
        h,w=shut.shape
        left=x+(10-w)//2
        top=foot+1 if kind==2 else foot-h
        for yy,xx in np.ndindex(h,w):
            cell=(top+yy,left+xx)
            if 0<=cell[0]<22 and 0<=cell[1]<width and (art[shut[yy,xx]].any() or art[wide[yy,xx]].any() or art[dead[yy,xx]].any()):
                closed_tiles[cell]=int(shut[yy,xx])
                solids[cell]=bool(art[shut[yy,xx]].any())
        writes=opened["source"]["contexts"][0]["writes_xy_tile_file"]
        changes=[]
        for xx,yy,index,addr in writes:
            if book().raw[addr]!=index or wide[yy,xx]!=index:raise ValueError("Moai mouth PRG write")
            cell=(top+yy,left+xx)
            if not (0<=cell[0]<22 and 0<=cell[1]<width):continue
            # On screen even a blank tile restores the cell the Famicom wrote.
            closed_tiles[cell]=int(shut[yy,xx]);open_tiles[cell]=index
            changes.append(cell)
        ax=min(col for row,col in changes);ay=min(row for row,col in changes)
        origin=(8*ax+(0,15,8,8)[kind],32+8*ay+(8,8,15,0)[kind])
        records.append((x,y,kind,origin,changes,closed["id"],opened["id"],left,top))
    # Preserve MSX sky and rock ink using two palettes. Group 2 is the native
    # Gradius II Moai palette, and group 3 belongs to the flight HUD.
    image=g.dibuja_mapa(vram,sky.tolist()).convert("RGB")
    _,_,_,base=encode_background(image)
    palette=base[:8]+bytes(pal[4:8])+base[12:]
    rgb=np.asarray(image,dtype=np.int32)
    groups=RGB[np.frombuffer(palette,dtype=np.uint8)[:12]].astype(np.int32).reshape(3,4,3)
    colors,inv=np.unique(rgb.reshape(-1,3),axis=0,return_inverse=True)
    errors=((colors[:,None,None,:]-groups[None,:,:,:])**2*[3,5,2]).sum(-1)
    pix=inv.reshape(rgb.shape[:2])
    blocks=pix.reshape(11,16,width//2,16).transpose(0,2,1,3)
    attrs=errors.min(2)[blocks][...,:2].sum((2,3)).argmin(2)
    for yy,xx in closed_tiles:attrs[yy//2,xx//2]=2
    full_groups=attrs.repeat(16,0).repeat(16,1)
    pixels=errors.argmin(2)[pix,full_groups].astype(np.uint8)
    pool={bytes(16):0}
    def pattern(tile):
        bits=packed_tile(tile)
        if bits not in pool and len(pool)>=256:raise ValueError("Moai CHR budget")
        return pool.setdefault(bits,len(pool))
    ids=np.zeros((22,width),np.uint8)
    for y,x in np.ndindex(ids.shape):
        key=(y,x)
        pixels8=art[closed_tiles[key]] if key in closed_tiles else pixels[8*y:8*y+8,8*x:8*x+8]
        ids[y,x]=pattern(pixels8)
    runtime=[];sources=[]
    for x,y,kind,(gunx,guny),changes,closed,opened,left,top in records:
        patches=[]
        for yy,xx in changes:
            col=(xx+physical_bias(width-1))&63
            addr=0x2000+(col//32)*1024+(yy+4)*32+col%32
            patches.append((addr,int(ids[yy,xx]),pattern(art[open_tiles[yy,xx]])))
        if len(patches)!=4:raise ValueError("Clipped statue mouth")
        runtime.append((gunx,guny,kind,gunx-x*8,32+y*8,patches,left,top))
        sources.append(dict(msx_column=x,msx_row=y,type=kind+3,closed=closed,opened=opened,
                            muzzle_world_xy=[gunx,guny],destroyed=death_forms[kind][3],world_tile_origin=[left,top]))
    forms=[]
    for kind in range(4):
        shut,wide,dead,_=death_forms[kind]
        changes=[];coverage=[];solid=[]
        for y in range(dead.shape[0]):
            cover=block=0
            for x in range(dead.shape[1]):
                old,active,new=art[shut[y,x]],art[wide[y,x]],art[dead[y,x]]
                if np.array_equal(old,new) and np.array_equal(active,new):continue
                changes.append((x,y,pattern(new)))
                cover|=1<<x
                if new.any():block|=1<<x
            coverage.append(cover);solid.append(block)
        forms.append((changes,coverage,solid))
    return (ids,attrs,b"".join(pool).ljust(4096,b"\0"),palette,solids),runtime,sources,forms

def moai_tables(records,forms,width,db):
    tables={"mo_xlo":[v[0]&255 for v in records],"mo_xhi":[v[0]>>8 for v in records],
            "mo_y":[v[1] for v in records],"mo_kind":[v[2] for v in records],
            "mo_offset":[v[3] for v in records],"mo_anchor_y":[v[4] for v in records]}
    patches=[p for v in records for p in v[5]]
    tables.update(mo_addr_lo=[p[0]&255 for p in patches],mo_addr_hi=[p[0]>>8 for p in patches],
                  mo_shut=[p[1] for p in patches],mo_open=[p[2] for p in patches])
    tables.update(mo_left_lo=[r[6]&255 for r in records],mo_left_hi=[r[6]>>8 for r in records],
                  mo_top=[r[7] for r in records])
    groups={};flat=[];lanes=[]
    for col in range(width):
        ids=tuple(i+1 for i,r in enumerate(records) if 0<=col-r[6]<(7 if r[2]>=2 else 6))
        if ids not in groups:
            groups[ids]=len(flat);flat.extend((*ids,0))
        lanes.append(groups[ids])
    edits=[e for changes,_,_ in forms for e in changes]
    tables.update(mo_lanes=lanes,mo_lane_ids=flat,mo_changed=[v for _,a,_ in forms for v in (a+[0]*6)[:6]],
                  mo_solid=[v for _,_,a in forms for v in (a+[0]*6)[:6]],
                  mo_death_start=[sum(len(f[0]) for f in forms[:i]) for i in range(4)],
                  mo_death_end=[sum(len(f[0]) for f in forms[:i+1]) for i in range(4)],
                  mo_edit_x=[p[0] for p in edits],mo_edit_y=[p[1] for p in edits],mo_edit_tile=[p[2] for p in edits])
    _,msx=cartridge("MSX","gradius")
    def bank1(cpu,n):return msx[8192+(cpu&8191):8192+(cpu&8191)+n]
    if bank1(0x6318,2)[0]!=0x36 or bank1(0x7af8,2)[0]!=0x0e or bank1(0x7aff,2)[0]!=0x0e:
        raise ValueError("MSX moai damage operands")
    tables.update(mo_hp_native=bank1(0x6319,1),mo_laser_damage=bank1(0x7af9,1),mo_normal_damage=bank1(0x7b00,1))
    return f"MO_COUNT = {len(records)}\n"+"".join(db(name,values) for name,values in tables.items())
