"""Moais da terceira fase de Gradius. Monta a cabeça, a abertura e as ruínas no mapa nativo."""
import sys
from collections import defaultdict
import numpy as np
from PIL import Image
from asset_rom import AssetBook, ROOT, corpus, read
from classic_screens import word
from nes_maps import once
from graphics import palette_nes, tiles_nes


def run(row):
    book=AssetBook(row,"moais")
    start=row["prg_start"]
    d=book.raw[start:start+row["prg_size"]]
    at=lambda a:d[a-0x8000]
    w=lambda a:word(d,a)
    off=lambda a:start+a-0x8000
    unique=lambda hex_:once(d,bytes.fromhex(hex_))
    mouth=unique("85aaa901a40e990007")
    selector=w(mouth+0x2a)
    assert [w(mouth+j) for j in (0x2a,0x31,0x3e,0x60)]==[selector,selector+1,selector+2,selector+3]
    smash=unique("e65fa55fc90a9004a9018539")
    jump=unique("a5a90a85a9a6a9bd")
    rubble_table=w(jump+8)
    loader=unique("a5190aa8b9")
    wave_table=w(loader+5)
    stage,end=w(wave_table+4),w(wave_table+6)
    trigger=loader+0xa466-0xa2d1
    assert d[trigger-0x8000:trigger-0x8000+7]==bytes.fromhex("a519c902f0034c")
    spawn=unique("a5669dbc03a5679dec03a996")
    assert at(spawn+11)==0x96
    stage_map=next(a for a in read(book.root/"index-cnrom.json")["assets"] if a["category"]=="mapas" and a["group"]=="3")
    model=read(ROOT/stage_map["file"])
    ids=np.array(model["tiles"],int); attrs=np.array(model["attributes"],int)
    src=stage_map["source"];chr_offset=src["chr_file"]
    bank=tiles_nes(book.raw[chr_offset:chr_offset+4096])
    pa,pb=src["palettes"]
    p0,p1=pa["file_offset"],pb["file_offset"]
    palette=np.array(list(book.raw[p0+2:p0+10]+book.raw[p1:p1+8]),int)
    master=palette_nes()
    base_source={"map_asset":stage_map["id"],"chr_file":chr_offset,"chr_bank":src["chr_bank"],"palettes":src["palettes"],
                 "stage_selector_file":off(trigger),"spawn_file":off(spawn),"mouth_writer_file":off(mouth),
                 "rubble_dispatch_file":off(jump),"damage_test_file":off(smash)}
    def blocks(variant):
        pos=w(rubble_table+2*variant);origin=pos;entries=[];sign=-1
        while True:
            delta=at(pos)*sign;pos+=1
            block=[]
            while at(pos)<254:
                block.append(at(pos));pos+=1
            last=at(pos);pos+=1
            entries.append((delta,block))
            if last==255 and sign==1:break
            if last==254:sign=1
        return entries,off(origin),pos-origin
    def mouth_at(variant,closed,adr):
        tab=selector+(16 if closed else 0)+4*variant
        # The extra byte on the next scan of tiles uses the original NT address.
        t0=(adr&0xff00)|((adr-int(variant==2))&255)
        writes=[(t0,[at(tab),at(tab+1)])]
        if at(tab+2)==0:writes.append((adr+32,[at(tab+3)]))
        return writes
    def pixels(c,a):
        px=bank[c]
        index=np.where(px,palette[4*a[:,:,None,None]+px],palette[0])
        return Image.fromarray(master[index&63].transpose(0,2,1,3,4).reshape(8*c.shape[0],8*c.shape[1],3))
    records=[]
    for chunk in range((end-stage)//2):
        q=w(stage+2*chunk)
        while at(q)!=255:
            cmd=at(q+1);n=5 if cmd>=240 else 2
            if n==5:
                variant=cmd-240
                assert 0<=variant<=3
                addr=256*at(q+3)+at(q+4);scroll=512*chunk+2*at(q)
                x=addr%32
                # The actor enters at X=F0. Its tile address repeats every nametable.
                world_x=x+32*round((((scroll+240)/8)-x)/32)
                world_y=(addr%1024)//32
                records.append((variant,addr,world_x,world_y,scroll,chunk,q,off(stage+2*chunk)))
            q+=n
    cases={};extras=[];catalog=[]
    for v,adr,x,y,scroll,chunk,q,ptr in records:
        def local(a,k=0):
            return x+((a+k)%32-adr%32),y+((a+k)%1024//32-adr%1024//32)
        def flat(writes):
            return [(local(a,k),value) for a,data in writes for k,value in enumerate(data)]
        closed=flat(mouth_at(v,True,adr));opened=flat(mouth_at(v,False,adr))
        ev={"variant":v,"wave_file":off(q),"wave_bytes":list(d[q-0x8000:q-0x8000+5]),"wave_pointer_file":ptr,
            "chunk":chunk,"scroll":scroll,"nametable":adr,"world_tile":[x,y]}
        if not all(0<=xx<ids.shape[1] and 0<=yy<ids.shape[0] and ids[yy,xx]==val for (xx,yy),val in closed):
            extras.append(ev)
            continue
        writes,begin,size=blocks(v)
        broken=flat([(adr+delta,data) for delta,data in writes])
        cells=[xy for xy,value in broken+closed+opened]
        x0,x1=max(0,min(a for a,b in cells)-1),min(ids.shape[1],max(a for a,b in cells)+2)
        y0,y1=max(0,min(b for a,b in cells)-1),min(ids.shape[0],max(b for a,b in cells)+2)
        tiles=ids[y0:y1,x0:x1].copy(); attr=attrs[y0:y1,x0:x1]
        key=(v,tiles.shape,tiles.tobytes(),attr.tobytes(),x-x0,y-y0)
        if key not in cases:
            cases[key]={"original":tiles,"attrs":attr,"x":x0,"y":y0,"closed":closed,"opened":opened,"broken":broken,
                        "variant":v,"rubble_file":begin,"rubble_bytes":size,"occur":[]}
        cases[key]["occur"].append(ev)
    assert len({off(q) for v,adr,x,y,sc,c,q,p in records})==45
    by_variant=defaultdict(int)
    for case in cases.values():
        v=case["variant"];n=by_variant[v];by_variant[v]+=1
        details={"variant":v,"scene_variant":n,"instances":case["occur"],"scope":"região escrita pelo objeto, com uma borda de cenário de até um tile"}
        source=dict(base_source,rubble={"file_offset":case["rubble_file"],"length":case["rubble_bytes"]},wave_records=[e["wave_file"] for e in case["occur"]],
                    open_tiles_file=off(selector+4*v),closed_tiles_file=off(selector+16+4*v))
        for state,title in (("closed","boca fechada"),("opened","boca aberta"),("broken","destruído")):
            t=case["original"].copy()
            for (xx,yy),val in case[state]:
                t[yy-case["y"],xx-case["x"]]=val
            img=pixels(t,case["attrs"])
            item=book.add("inimigos",f"moai-{v}-cenario-{n:02d}-{state}",f"Moai {v+1} · {title}",img,source,
                          role="enemy.moai."+state,detail=dict(details,tiles=t.tolist(),attribute_indices=case["attrs"].tolist()))
            catalog.append(item["id"])
    placed=sum(len(a["occur"]) for a in cases.values())
    book.add("entidades","moais-fase-3","Moais da terceira fase · ocorrências, poses e destruição",
             {"appearances":placed,"unique_record_offsets":len({off(q) for v,a,x,y,sc,c,q,p in records}),
              "all_chunk_visits":len(records),"unplaced_references":extras,"assets":catalog,
              "criterion":"O endereço da boca e todos os tiles da pose fechada coincidem na grade da fase."},
             base_source,role="enemy.moai.catalog")
    book.finish()

if __name__=="__main__":
    for row in corpus():
        if row["platform"]=="NES" and row["game"]=="gradius" and (len(sys.argv)==1 or sys.argv[1] in row["id"]):
            run(row)

