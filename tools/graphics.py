"""Decodificação dos planos CHR, sprites da OAM e fundos de nametable/SCREEN 2."""
from collections import Counter
from pathlib import Path
import re
import numpy as np
from PIL import Image
from common import *

def palette_nes():
    txt=(ROOT/"vendor/nes-gradius/games/gradius/src/render/nespalette.js").read_text(encoding="utf8")
    table=txt.split("NES_RGB =",1)[1].split("]);",1)[0]
    values=[bytes.fromhex(x) for x in re.findall(r"0x([0-9a-fA-F]{6})\b",table)]
    assert len(values)==64
    return np.array([list(x) for x in values],dtype=np.uint8)

def tiles_nes(raw):
    a=np.frombuffer(raw,np.uint8).reshape(-1,2,8)
    planes=np.unpackbits(a[:,:,:,None],axis=3)
    return planes[:,0]+2*planes[:,1]

def read_state(path):
    return dict(s.split("=",1) for s in path.read_text(encoding="utf8").splitlines() if "=" in s)

def nes_nt(vram,state,master,nt):
    raw=np.frombuffer(vram,np.uint8)
    ofs=int(state.get("ppu.control.backgroundPatternAddr",0))
    tiles=tiles_nes(vram[ofs:ofs+4096])
    rows,cols=np.indices((30,32))
    table=0x2000+1024*nt
    ids=raw[table:table+960].reshape(30,32)
    att=(raw[table+960+(rows//4)*8+cols//4]>>((rows%4//2)*4+(cols%4//2)*2))&3
    idx=tiles[ids]
    p=raw[0x3f00+(att[:,:,None,None]*4)+idx]&63
    p=np.where(idx==0,raw[0x3f00]&63,p)
    return master[p].transpose(0,2,1,3,4).reshape(240,256,3)

TMS=np.array([(0,0,0),(0,0,0),(33,200,66),(94,220,120),(84,85,237),(125,118,252),(212,82,77),(66,235,245),(252,85,84),(255,121,120),(212,193,84),(230,206,128),(33,176,59),(201,91,186),(204,204,204),(255,255,255)],dtype=np.uint8)

def msx_nt(v,regs):
    rr,cc=np.indices((192,256));row=rr//8;col=cc//8
    raw=np.frombuffer(v,np.uint8)
    ids=raw[((regs[2]&15)<<10)+row*32+col]
    offsets=((rr//64)*0x800+ids.astype(np.int32)*8+(rr&7))
    pb=(regs[4]&4)<<11;cb=(regs[3]&128)<<6
    pattern=raw[pb+(offsets&(((regs[4]&3)<<11)|0x7ff))]
    colour=raw[cb+(offsets&(((regs[3]&127)<<6)|63))]
    index=np.where((pattern>>(7-cc%8))&1,colour>>4,colour&15)
    return TMS[np.where(index==0,regs[7]&15,index)]

def sprite_records(v,state,oam,msx=False):
    if not msx:
        pal=palette_nes()
        large=state.get("ppu.control.largeSprites")=="true"
        both=tiles_nes(v[:8192])
        for slot in range(64):
            y,t,flags,x=oam[slot*4:slot*4+4]
            if y>=239:continue
            idx=(t&1)*256+(t&254) if large else int(state.get("ppu.control.spritePatternAddr",0))//16+t
            bitmap=np.vstack((both[idx],both[idx+1])) if large else both[idx]
            if flags&64:bitmap=bitmap[:,::-1]
            if flags&128:bitmap=bitmap[::-1]
            colors=np.array([v[0x3f10+(flags&3)*4+i]&63 for i in range(4)])
            rgba=np.dstack((pal[colors[bitmap]],np.where(bitmap!=0,255,0).astype(np.uint8)))
            yield {"slot":slot,"x":x,"y":y+1,"tile":t,"pattern_address":16*idx,"attribute":flags,"priority_behind_bg":bool(flags&32),"palette":colors.tolist()},rgba
    else:
        regs=state;attr=(regs[5]&127)<<7;pat=(regs[6]&7)<<11
        size=16 if regs[1]&2 else 8;mag=2 if regs[1]&1 else 1
        for slot in range(32):
            y,x,t,flags=v[attr+4*slot:attr+4*slot+4]
            if y==208:break
            y=(y+1) if y<=224 else y-255
            if flags&128:x-=32
            color=flags&15
            if color==0:continue
            idx=(t&252) if size==16 else t
            bits=np.unpackbits(np.frombuffer(v[pat+idx*8:pat+idx*8+size*size//8],np.uint8)).reshape(-1,8)
            bitmap=np.hstack((bits[:16],bits[16:])) if size==16 else bits
            rgba=np.zeros((size,size,4),np.uint8);rgba[bitmap!=0,:3]=TMS[color];rgba[bitmap!=0,3]=255
            if mag==2:rgba=rgba.repeat(2,axis=0).repeat(2,axis=1)
            yield {"slot":slot,"x":x,"y":y,"tile":t,"pattern_address":pat+idx*8,"attribute":flags,"early_clock":bool(flags&128),"scale":mag},rgba

def observations(row):
    b=base(row);rid=row["id"];msx=row["platform"]=="MSX";master=None if msx else palette_nes()
    observed={};scenes=[];palettes={}
    pic=b/"Graphics/Sprites"/rid/"hardware";pic.mkdir(parents=True,exist_ok=True)
    scene_folder=b/"Graphics/Backgrounds"/rid;scene_folder.mkdir(parents=True,exist_ok=True)
    captures=sorted((b/"Validation"/rid/"partida").glob("*.vram" if msx else "*.ppu"))
    for path in captures:
        v=path.read_bytes(); frm=int(path.stem[1:])
        if msx:
            state=path.with_suffix(".vdp").read_bytes()
            # SCREEN 2 habilitado. Modos de boot são preservados no dump original.
            if not state[0]&2 or not state[1]&64:continue
            oam=None; bg=msx_nt(v,state);palette=TMS.tolist()
        else:
            state=read_state(path.with_suffix(".state"));oam=path.with_suffix(".oam").read_bytes()
            bg=nes_nt(v,state,master,0);palette=list(v[0x3f00:0x3f20])
        palette_id=sha(bytes(v[0x3f00:0x3f20]) if not msx else TMS.tobytes())[:16]
        palettes[palette_id]=palette
        out=scene_folder/(path.stem+".png");Image.fromarray(bg).save(out)
        positions=[]
        for rec,rgba in sprite_records(v,state,oam,msx):
            if not rgba[:,:,3].any():continue
            sig=sha(rgba.tobytes()+bytes(rgba.shape[:2]))
            key=f"{rid}:sprite:{sig[:20]}"
            if key not in observed:
                f=pic/(sig[:20]+".png");Image.fromarray(rgba).save(f)
                observed[key]={"id":key,"rom_id":rid,"category":"hardware_sprite","image":rel(f),"rgba_sha256":sig,"size_px":[rgba.shape[1],rgba.shape[0]],"first_source":rel(path),"first_frame":frm,"method":"VDP SAT" if msx else "PPU OAM","sample_count":0}
            observed[key]["sample_count"]+=1
            positions.append(dict(rec,sprite=key))
        scenes.append({"id":f"{rid}:frame:partida:{frm}","rom_id":rid,"frame":frm,"source":rel(path),"image":rel(out),"screenshot":rel(path.with_suffix(".png")),"oam":positions,"palette_id":palette_id})
    dump(pic.parent/"index.json",list(observed.values()));dump(scene_folder/"index.json",scenes)
    dump(b/"Graphics/Palettes"/(rid+".json"),{"rom_id":rid,"palettes":palettes,"rgb_basis":"TMS9918" if msx else "Mesen 2.1.1 nominal 64-color lookup","emphasis_applied":False})
    if not msx and row["chr_size"]:
        raw=(ROOT/row["rom"]).read_bytes()[row["chr_start"]:];ids=tiles_nes(raw)
        folder=b/"Graphics/Tiles"/rid;folder.mkdir(parents=True,exist_ok=True)
        found={}
        for i,t in enumerate(ids):
            bits=raw[16*i:16*i+16];sig=sha(bits)
            found.setdefault(sig,[]).append(row["chr_start"]+16*i)
        for bank in range(len(ids)//256):
            tiles=ids[bank*256:(bank+1)*256].reshape(16,16,8,8).transpose(0,2,1,3).reshape(128,128)
            Image.fromarray((tiles*85).astype(np.uint8)).save(folder/f"page-{bank:02d}.png")
        dump(folder/"index.json",[{"id":f"{rid}:tile:{sig}","sha256":sig,"first_index":(loc[0]-row["chr_start"])//16,"file_offsets":loc,"codec":"NES 2bpp, 16 bytes","rom_id":rid} for sig,loc in sorted(found.items())])
    return len(observed),len(scenes)
if __name__=="__main__":
    for r in corpus(): print(r["id"],observations(r),flush=True)
