"""As duas posições da mandíbula do dragão, com os pacotes de nametable da terceira fase."""
import re
from collections import Counter
import numpy as np
from asset_rom import read
from asset_nes_banked import u16


def dragon(book, layout, page, grid, patterns, palette, metadata):
    from asset_nes_boss_layers import crop_grid, tile_picture
    raw=book.raw
    code=list(re.finditer(rb"\xa0\x02\x20..\xa9\x0c\xd0.\xa0\x00\x20",raw,re.S))
    assert len(code)==1
    entry=code[0].start()
    bank=(entry-book.row["prg_start"])//8192
    phys=lambda p:book.row["prg_start"]+8192*bank+(p&8191)
    proc=phys(u16(raw,entry+3));assert proc==phys(u16(raw,entry+12))
    table=phys(u16(raw,proc+1))
    assert table+1==phys(u16(raw,proc+6))
    streams=[]
    for mode in range(2):
        addr=phys(u16(raw,table+2*mode));pos=addr;writes=[]
        while raw[pos]!=255:
            nt=256*raw[pos]+raw[pos+1];n=raw[pos+2];pos+=3
            assert 0x2400<=nt<0x27c0 and n>0
            for k,t in enumerate(raw[pos:pos+n]):
                writes.append(((nt+k)%32,((nt+k)%1024)//32,t))
            pos+=n
        streams.append((addr,pos-addr+1,writes))
    ids,attrs,mask=grid
    # Find the page origin from the closed jaw's native tiles. At each nonzero
    # table value, at the same nametable column, vote for the matching map row.
    align=Counter()
    for x,y,value in streams[0][2]:
        if value:
            for py in np.where(ids[:,x]==value)[0]:
                align[int(py)-y]+=1
    deltay,votes=align.most_common(1)[0]
    assert votes>=14 and all(score<votes for delta,score in align.items() if delta!=deltay)
    union=(ids!=0)&mask.astype(bool)
    for _,_,pack in streams:
        for x,y,t in pack:union[y+deltay,x]=True
    _,bounds=crop_grid(grid,union)
    x0,y0,x1,y1=bounds
    for mode,(addr,length,pack) in enumerate(streams):
        t=ids.copy()
        for x,y,char in pack:t[y+deltay,x]=char
        img=tile_picture(t[y0:y1,x0:x1],attrs[y0:y1,x0:x1],(t[y0:y1,x0:x1]!=0)&mask[y0:y1,x0:x1].astype(bool),patterns,palette,True)
        state=("fechada","aberta")[mode]
        book.add("chefes","fase-3-dragao-boca-"+state,"Dragão de fogo · boca "+state,img,
                 dict(metadata,command_file=entry,packet_reader_file=proc,pointer_file=table+2*mode,packet={"file_offset":addr,"length":length}),
                 role="boss.dragon.jaw",detail={"stage":3,"mode":state,"native_nametable_updates":pack,
                   "y_offset":deltay,"alignment_confirmations":votes,"box_tiles":bounds,
                   "scope":"cabeça depois da escrita da mandíbula no plano de fundo, antes dos sprites móveis"})

