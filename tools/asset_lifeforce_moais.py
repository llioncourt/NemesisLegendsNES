"""Moais da sexta fase de Salamander e Life Force. Matrizes, poses móveis e aro provêm da PRG de cada edição."""
import sys
from collections import defaultdict
import numpy as np
from asset_animations import animate
from asset_nes_boss_layers import palette_and_chr,tile_picture
from asset_nes_classic import compose
from asset_rom import AssetBook,ROOT,corpus,read
from cartridge_terrain import Layout
from graphics import palette_nes,tiles_nes


def run(row):
    book=AssetBook(row,"moais-fase-final");raw=book.raw;jp=row["region"]=="Japan";prg=row["prg_start"];last=prg+row["prg_size"]-16384
    h=lambda west,japan:japan if jp else west
    fixed=lambda a:last+(a&16383)
    dispatch=h(0xd595,0xd269);bankreg=fixed(h(0xe6b4,0xe5ba)+5);bank=raw[bankreg]&7
    def off(a):return fixed(a) if a>=0xc000 else prg+bank*16384+(a&16383)
    def word(a):return int.from_bytes(raw[off(a):off(a)+2],"little")
    def byte(a):return raw[off(a)]
    def expect(a,code):
        value=bytes.fromhex(code);assert raw[off(a):off(a)+len(value)]==value,(row["name"],hex(a),value.hex())
    def arg(a,opcode=0xb9):
        assert byte(a)==opcode,(row["name"],hex(a),opcode)
        return word(a+1)
    def imm(a,opcode=0xa9):
        assert byte(a)==opcode,(row["name"],hex(a),opcode)
        return byte(a+1)
    def st(t):return word(word(dispatch+2*t)+2)
    def ref(a,n):return {"cpu":a,"file_offset":off(a),"length":n}
    wave=word(h(0xc2ad,0xc065)+10);base=prg+8*8192
    waveoff=lambda a:base+a-0x8000
    waveword=lambda a:int.from_bytes(raw[waveoff(a):waveoff(a)+2],"little")
    formations=defaultdict(list)
    for page in range((waveword(wave)-wave)//2):
        slot=wave+2*page;p=waveoff(waveword(slot))
        while raw[p]!=255:
            n=1+(raw[p+1]>>6);actor=raw[p+1]&63
            if actor:actor+=64
            for k in range(n):
                q=p+2+2*k
                formations[actor].append({"page":page,"page_pointer_file":waveoff(slot),"command_file":p,"member_file":q,
                     "trigger":raw[p],"cross":raw[q],"flag":raw[q+1]})
            p+=2+n*2
    lay=Layout(row,5);tiles,pal,gfx=palette_and_chr(book,6);patterns=tiles_nes(bytes(tiles));rgb=palette_nes()
    records={a["details"]["record"]:a for a in read(book.root/"index-bancos.json")["assets"] if a["category"]=="metasprites" and a["details"]["stage"]==6}
    def pose(category,tag,name,record,ink,source,role):
        tem=records[record];p=tem["source"]["file_offset"]
        common=record<128 or (raw[p]==0xfd if jp else raw[p]>=128)
        parts=[(y,t,at|ink if common or not ink else (at&252)|ink,x) for y,t,at,x in tem["details"]["parts_y_tile_attr_x"]]
        return book.add(category,tag,name,compose(parts,patterns,pal[16:],rgb),
              {"selector":source,"record_asset":tem["id"],"record_source":tem["source"],"graphics":gfx},role=role,
              detail={"record":record,"attribute":ink,"parts_y_tile_attr_x":parts,"origin":[min(a[3] for a in parts),min(a[0] for a in parts)]})
    # O leitor da PPU copia o comprimento e seus tiles. Os deslocamentos são relativos em células de 32 colunas.
    switch=h(0xad2f,0xaf45);tab=arg(switch)
    openpc=h(0xacfa,0xaf10);closepc=openpc+4;breakpc=openpc+8
    assert [imm(a,0xa0) for a in (openpc,closepc,breakpc)]==[0,4,8]
    expect(switch-4,"b0 02 c8 c8")
    def packet(index):
        ptr=word(tab+2*index);p=ptr;cells=[]
        while byte(p)!=255:
            rel=byte(p);n=byte(p+1);assert 0<n<=8
            for j in range(n):cells.append((rel%32+j,rel//32,byte(p+2+j),off(p+2+j)))
            p+=2+n
            assert p-ptr<256
        return cells,{"pointer":ref(tab+2*index,2),"packet":ref(ptr,p-ptr+1),"reader":ref(h(0xad91,0xafb0),4)}
    packets=[packet(i) for i in range(6)]
    shot_id=imm(h(0xa9a6,0xabb2));assert shot_id==imm(h(0xab6b,0xad6f))
    child=st(shot_id);shot_record=imm(child+5);colmask=imm(child+11,0x29)
    shift=h(0xaa80,0xac86);assert byte(shift)==0xfe and imm(shift+6,0x29)==colmask
    hz=50 if row["region"]=="Europe" else 60
    rings=[pose("tiros",f"moai-aro-cor-{i}","Aro do moai · cor "+str(i),shot_record,i,
           [ref(h(0xa9a6,0xabb2),4),ref(h(0xab6b,0xad6f),4),ref(child+5,11),ref(shift,11)],"enemy.moai.shot") for i in range(colmask+1)]
    duration=[round(1000*(i+1)/hz)-round(1000*i/hz) for i in range(len(rings))]
    clip,origin=animate(rings,duration,True)
    pulse=book.add("animacoes","moai-aro","Aro do moai · ciclo de quatro cores",clip,{"frame_assets":[a["id"] for a in rings],"selector":ref(shift,11)},
         extension="png",role="enemy.moai.ring.animation",detail={"origin":origin,"ticks_per_frame":[1]*len(rings),"rate_hz":hz,"loop":True})
    mobile=h(0xa954,0xab60);assert arg(mobile+3,0x7d)==h(0x4d8,0x57e)
    start=imm(mobile);assert imm(h(0xa9d9,0xabe5),0x29)==3;sidepc=h(0xa81f,0xaa2a)
    # Uma regra escolhe o lado (2), outra a metade vertical (4), e o temporizador incrementa a pose para abrir a boca.
    assert imm(sidepc)==2 and imm(h(0xa9e4,0xabf0),0x09)==4
    mouth_inc=h(0xa977,0xab83);assert byte(mouth_inc)==0xfe and word(mouth_inc+1)==arg(mobile+3,0x7d)
    poses=[]
    for i in range(8):
        tag=f"moai-movel-{i//2}-"+("aberto" if i&1 else "fechado")
        item=pose("inimigos",tag,f"Moai móvel · orientação {i//2+1} · boca "+("aberta" if i&1 else "fechada"),start+i,0,
                  [ref(mobile,10),ref(sidepc,5),ref(mouth_inc,3),ref(h(0xa9cf,0xabdb),29)],"enemy.moai.mobile")
        poses.append(item["id"])
    placements=[];seen={}
    for obj in formations[0x56]:
        pg=obj["page"]+1;side=int(not (obj["flag"]&1));trigger=obj["trigger"]
        dx=imm(openpc+31 if side else openpc+27)
        dy=imm(openpc+16,0xe9)
        x=(obj["cross"]+dx-256)//8
        y=(240-trigger-dy)//8
        grid,attrs,valid=lay.render_page(lay.seq[pg]);width=8;height=8
        original=grid[y:y+height,x:x+width];inks=attrs[y:y+height,x:x+width];mask=valid[y:y+height,x:x+width]
        assert original.shape==(height,width) and mask.all(),(row["name"],obj,x,y)
        artwork={}
        for i,name in ((1,"fechada"),(0,"aberta"),(2,"destruida")):
            form=original.copy();shape,source=packets[2*i+side]
            for xx,yy,t,p in shape:
                if i==1:assert form[yy,xx]==t,(row["name"],obj,(x,y),(xx,yy),int(form[yy,xx]),t)
                form[yy,xx]=t
            rect=[x,y,x+width,y+height];source={**source,"graphics":gfx,"base_page":lay.page_meta[lay.seq[pg]],"order_file":lay.offset(lay.order+pg),
                 "tile_box":rect,"writes_xy_tile_file":shape,"spawn":obj,"graphic_bank_selector":bankreg}
            im=tile_picture(form,inks,mask,tiles,pal,False);token=(side,name,im.tobytes(),im.getpalette().__repr__())
            if token not in seen:
                tag=f"moai-p{pg:02d}-x{x:02d}-y{y:02d}-"+name
                seen[token]=book.add("inimigos",tag,"Moai de cenário · boca "+name if i!=2 else "Moai de cenário · estátua destruída",
                   im,{"contexts":[source]},role="enemy.moai.scenery",detail={"state":name,"side":side,"tiles":form.tolist(),"attributes":inks.tolist()})
            else:seen[token]["source"]["contexts"].append(source)
            artwork[name]=seen[token]["id"]
        placements.append({**obj,"order_index":pg,"map_page":int(lay.seq[pg]),"tile_xy":[x,y],"drawings":artwork})
    for actor in (0x55,0x5c):
        for obj in formations[actor]:placements.append({**obj,"actor":actor,"drawings":{"poses":poses}})
    model={"stage":6,"scenery_actor":0x56,"mobile_actors":[0x5c,0x55],"projectile_actor":shot_id,"ring":pulse["id"],"ring_poses":[a["id"] for a in rings],
           "mobile_poses":poses,"scenery_and_mobile":placements,"mouth_logic_files":[off(h(0xa976,0xab82)),off(openpc),off(closepc)]}
    book.add("ataques","moais-boca-e-aro","Moais da última fase · boca, lançamento e destruição",model,
             {"dispatch_files":[off(dispatch+2*t) for t in (0x55,0x56,0x5c,shot_id)],"moving_shot_request":ref(h(0xa9a6,0xabb2),4),
              "wall_shot_request":ref(h(0xab6b,0xad6f),4),"spawn_helper":ref(h(0xabb3,0xadb7),32),"wave_table":ref(h(0xc2b7,0xc06f),2)},
             role="enemy.moai.mouth-and-ring",detail={"scenery_count":len(formations[0x56]),"mobile_count":len(formations[0x55])+len(formations[0x5c])})
    book.finish()


if __name__=="__main__":
    for row in corpus():
        if row["platform"]=="NES" and row["game"]=="salamander" and (len(sys.argv)==1 or sys.argv[1] in row["id"]):run(row)

