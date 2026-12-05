"""RC-764 phase 11. Rebuild the live playfield, breakable columns and both emitters."""
import numpy as np
from assets import RGB, packed_tile
from gofer_fields import source
from gofer_art import boss_vram, shapes_from_rom
from asset_nemesis3_terrain_motion import pixel_grid
from extract_nemesis3_msx import BANKS_19, PAL


def encounter():
    src=source()
    w=src.win((1,4,5));art=src.win((1,2,8))
    desc=w.word(0xbdA0)
    count=w(0xbe77)
    parts=[];strips=[]
    for n in range(1,count+1):
        pos=w.word(w.word(0xbe7a)+2*n)
        x,y=pos>>8,pos&255
        rows=w(w.word(0xbeb0)+n);columns=w(0xbe9b)
        parts.append((x,y,columns*8,rows*8,w(0xbe97)))
        matrix=art.word(0xb834+2*(w(0xbea8)+n))
        strips.append(art.raw(matrix,rows*columns))
    jaws=[(w.word(desc+5),w.word(desc+3),[w(desc+7),w(0xbdf7),w(0xbe0a)]),
          (w.word(0xbdbc),w.word(0xbdb6),[w(desc+8),w(0xbe2d)])]
    return parts,strips,jaws


def native_art(field,attrs,pal):
    parts,strips,jaws=encounter()
    left=field.stop-31
    scene=field.codes[:22,left:left+32].copy()
    walls=field.walls[:22,left:left+32].copy()
    for (x,y,width,height,_),strip in zip(parts,strips,strict=True):
        r,c=y//8,x//8
        scene[r:r+height//8,c:c+width//8]=np.frombuffer(strip,np.uint8).reshape(-1,width//8)
        walls[r:r+height//8,c:c+width//8]=False
    for x,y,states in jaws:
        scene[y//8:y//8+2,x//8:x//8+2]=shapes_from_rom()[states[0]]
    vram=boss_vram(11,16)
    rgb=np.asarray(PAL,np.int32)
    colors=np.asarray(RGB,np.int32)[list(pal)].reshape(4,4,3)
    cache={}
    def pattern(col,row,ch):
        group=int(attrs[row//2,(left+col)//2]);which=(row//8,int(ch),group)
        if which not in cache:
            px=rgb[pixel_grid(vram,np.array([[ch]],np.uint8),row//8)]
            delta=px[:,:,None,:]-colors[group]
            cache[which]=packed_tile(np.sum(delta**2*np.array([3,5,2]),axis=-1).argmin(axis=2))
        return row//2,cache[which]
    background=[pattern(c,r,ch) for (r,c),ch in np.ndenumerate(scene)]
    poses=[pattern(x//8+c,y//8+r,ch) for x,y,states in jaws for state in states
           for (r,c),ch in np.ndenumerate(shapes_from_rom()[state])]
    clears=[pattern(x//8,y//8+i,0) for x,y,_,h,_ in parts for i in range(h//8)]
    return dict(background=background,poses=poses,clears=clears,walls=walls)


def bind_final_art(ref,atlas):
    art=native_art(ref['source'],ref['attributes'],ref['palette'])
    names={};decks=[]
    for band in range(11):
        patterns=sorted({pat for key in ('background','poses','clears') for i,pat in art[key] if i==band})
        field_deck=ref['regs'][band]
        existing={pat:i for i in reversed(range(256)) if i%64 not in atlas.free[field_deck[i//64]]
                  for pat in [atlas.pages[field_deck[i//64]][i%64]]}
        if all(pat in existing for pat in patterns):
            regs,local=field_deck,existing
        else:
            result=atlas.assign(patterns)
            if result is None:raise ValueError(('RC-764 final arena CHR',band,len(patterns)))
            regs,local=result
        decks.append(regs)
        names.update({(band,pat):local[pat] for pat in patterns})
    ref.update(final_art=art,final_names=names,final_regs=decks)


def final_screen(ref,db):
    w=source().win((1,4,5));mob=source().win(BANKS_19)
    parts,_,jaws=encounter()
    f=ref['source'];left=f.stop-31;art=ref['final_art'];names=ref['final_names']
    def mapped(key):return [names[k] for k in art[key]]
    native=np.asarray(mapped('background'),np.uint8).reshape(22,32)
    attrs=ref['attributes'][:11,left//2:(left+32)//2]
    regs=[ref['final_regs'][i] for i in (0,4,8)]
    walls=art['walls'];cleared=mapped('clears')
    out=db('gofer_final_clean',cleared)
    out+=db('gofer_pilot_right',[240,w(0x81e8)])+db('gofer_pilot_top',[4,w(0x81cb)-w(0x81d3)])
    out+=db('gofer_pilot_bottom',[160,w(0x81d1)-w(0x81d3)])
    out+=db('gofer_final_raster',[p for d in ref['final_regs'] for p in d])
    out+=db('gofer_final_clean_offset',np.cumsum([0]+[p[3]//8 for p in parts[:-1]]).tolist())
    out+=db('gofer_final_jaw_names',mapped('poses'))
    def address(x,y):return 0x2100+32*(y//8)+x//8
    origins=[address(x,y) for x,y,*_ in parts]+[address(x,y) for x,y,_ in jaws]
    out+=db('gofer_final_ppu_lo',[p&255 for p in origins])+db('gofer_final_ppu_hi',[p>>8 for p in origins])
    out+=db('gofer_final_masks',np.packbits(walls,axis=1,bitorder='little').flatten().tolist())
    out+=db('gofer_final_bits',[1<<n for n in range(8)])
    top_x,top_y,_=jaws[0];offset=mob.word(0xb1b5);lower=w.word(0xbe6d)
    out+=db('gofer_final_fire_x',[(top_x+(offset>>8))&255,lower>>8])
    out+=db('gofer_final_fire_y',[(top_y+(offset&255))&255,lower&255])
    kinds=[mob(0xb1c8),w(0xbe72)]
    out+=db('gofer_final_kind',kinds)+db('gofer_final_health',[mob(0xa48a+7*k) for k in kinds])
    out+=db('gofer_final_top_ticks',[w(0xbdf3),w(0xbe03),w(0xbe16)])
    for key,value in dict(TOP_START=w(0xbdcb),LOWER_START=w(0xbdcf),LOWER_OPEN=w(0xbe31),
                          LOWER_REST=w(0xbe49),LOWER_GROUP=w(0xbe35),LOWER_GAP=w(0xbe65)).items():
        out+=f'GOFER_FINAL_{key} = {value}\n'
    return native,attrs,ref['palette'],regs,0,parts,out
