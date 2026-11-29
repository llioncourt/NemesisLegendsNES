"""Exporta percursos do CNROM e a colisão temporal da fase dos tentáculos."""
import csv
import gzip
import json
import struct
from collections import Counter

import numpy as np
from PIL import Image,ImageDraw
from common import ROOT,base,corpus,dump,read,rel,write
from graphics import palette_nes,tiles_nes
from msx import write_grid
from nes_maps import once
from verify_terrain import call
from py65.devices.mpu6502 import MPU

ARM_BYTES=708
PROFILE=struct.Struct("<IIBH16s")

def expected(r,walk):
    o=bytearray(walk[:192]);d=r['program'];chart=r['chart']
    rows=[]
    for base_slot in (0,48,96,144):
        if o[base_slot]==0:continue
        angle=(o[base_slot+0x15]>>2)&15
        for i in range(6):
            x=o[base_slot+24+i];y=o[base_slot+32+i]
            if x==0 or x>=244:continue
            tip=i==5
            tile=d[chart[0]+angle] if tip else 0xf7
            attr=d[chart[1]+(angle>>2)] if tip else 2 if i==2 else 1
            y=(y-8*int(tip and attr&128!=0))&255
            rows.append([base_slot,i,y,tile,attr,x])
    return rows

def render(parts,bank,h,pattern,pal,cart,oam):
    img=np.zeros((240,256,4),np.uint8)
    chrtiles=cart[bank];colors=palette_nes()[np.frombuffer(pal,np.uint8)&63]
    # Prioridade de OAM e os oito primeiros sprites elegíveis de cada linha.
    mask=np.zeros((64,240),bool)
    for row in range(240):
        found=[slot for slot in range(64) if oam[4*slot]+1<=row<oam[4*slot]+1+h]
        mask[found[:8],row]=True
    for part in sorted((part for part in parts if part[7]>=0),key=lambda part:-part[7]):
        _,_,sy,t,attr,x,_,slot=part
        if h==16:
            pos=(t&1)*256+(t&254);ids=np.vstack((chrtiles[pos],chrtiles[pos+1]))
        else:ids=chrtiles[pattern//16+t]
        if attr&64:ids=ids[:,::-1]
        if attr&128:ids=ids[::-1]
        y=sy+1
        if y>=240:continue
        color=colors[4*(attr&3)+ids];rgba=np.dstack((color,(ids>0).astype(np.uint8)*255))
        target=img[y:min(240,y+h),x:min(256,x+8)]
        source=rgba[:target.shape[0],:target.shape[1]];np.copyto(target,source,where=(source[:,:,3:]>0)&mask[slot,y:y+target.shape[0],None,None])
    return Image.fromarray(img)

def export(r):
    rid=r["id"];b=base(r);rom=(ROOT/r["rom"]).read_bytes();prg=rom[r["prg_start"]:r["prg_start"]+r["prg_size"]]
    records=[];startdir=b/"Validation"/rid
    for stage in range(1,8):
        d=startdir/f"cnrom-{stage:02d}";q=read(d/"percurso.json")
        raw=(ROOT/q["camera"]).read_bytes()
        assert len(raw)==8*int(q["terminal"]["frame"])
        start=int(q["start"]["frame"]);stop=int(q["transition"]["frame"]) if q["transition"] else len(raw)//8
        seen=np.frombuffer(raw,np.uint8).reshape(-1,8)[start-1:stop-1];assert (seen[:,0]==stage-1).all()
        height=seen[:,4].astype(int)+256*seen[:,5].astype(int)
        visited=sorted(set(seen[:,6].tolist()))
        records.append(dict(id=rid+f":stage:{stage:02d}",stage=stage,run=rel(d/"percurso.json"),transition=q["transition"],max_camera=int(height.max()),
                            recovered_deaths=q["guards"],loader_pages=visited,frame_interval=[start,stop],samples=len(seen)))
    out=b/"Stages/Events"/rid/"percursos.json";dump(out,records)
    draw=once(prg,bytes.fromhex("a90585aaa4a884a9b91506"));idx=draw-32768
    chart=[struct.unpack_from("<H",prg,idx+i)[0]-32768 for i in (20,25)]
    assert prg[idx+19]==0xbd and prg[idx+24]==0xb9
    routine=once(prg,bytes.fromhex('a90585ab8a18690585aaa6aaa5a038fd1806'))
    limit=routine+0x37;at=limit-32768;assert prg[at:at+3]==bytes.fromhex('a417d9');threshold=struct.unpack_from("<H",prg,at+3)[0]
    levels=list(prg[threshold-32768:threshold-32768+9])
    engine={"program":prg,"chart":chart}
    d=startdir/'cnrom-05';raw=(d/'bracos.bin').read_bytes();v=(d/'bracos-video.bin').read_bytes()
    assert raw and len(raw)%ARM_BYTES==0 and len(v)//PROFILE.size==len(raw)//ARM_BYTES
    samples=[];shadow=0;hardware=0;total=0;profiles={};chosen=[]
    cart={k:tiles_nes(rom[r['chr_start']+k:r['chr_start']+k+8192]) for k in range(0,r['chr_size'],8192)}
    for j,k in enumerate(range(0,len(raw),ARM_BYTES)):
        row=raw[k:k+ARM_BYTES];frame=struct.unpack_from('<I',row)[0];time,bank,h,pattern,pal=PROFILE.unpack_from(v,j*PROFILE.size)
        assert time==frame
        key=(bank,h,pattern,pal.hex());prof=profiles.setdefault(key,len(profiles))
        parts=expected(engine,row[4:]);shadow_oam={row[196+4*i:200+4*i]:i for i in reversed(range(64))};video_oam={row[452+4*i:456+4*i]:i for i in reversed(range(64))}
        for part in parts:
            pixels=bytes(part[2:]);part.extend([shadow_oam.get(pixels,-1),video_oam.get(pixels,-1)]);shadow+=int(part[-2]>=0);hardware+=int(part[-1]>=0);total+=1
        samples.append([frame,k,prof,parts])
    positive=[i for i,s in enumerate(samples) if any(a[-1]>=0 for a in s[-1])]
    assert positive and hardware and shadow
    folder=b/"Entities/Enemies"/rid/"tentaculos";folder.mkdir(parents=True,exist_ok=True)
    steps=sorted(set(positive[int(i)] for i in np.linspace(0,len(positive)-1,12)))
    panel=Image.new('RGB',(3*256,4*262),(11,16,24));drawn=ImageDraw.Draw(panel)
    for i,index in enumerate(steps):
        f,k,prof,parts=samples[index];_,bank,h,pattern,pal=PROFILE.unpack_from(v,index*PROFILE.size)
        pic=render(parts,bank,h,pattern,pal,cart,raw[k+452:k+708]);outpic=folder/f"quad-{f:05d}.png";pic.save(outpic)
        x,y=(i%3)*256,(i//3)*262;panel.paste(pic,(x,y),pic);drawn.text((x+5,y+241),f"Quadro {f}",fill=(215,226,235))
        chosen.append({"frame":f,"raw_offset":k,"image":rel(outpic),"index":index,"oam_matching_segments":sum(a[-1]>=0 for a in parts)})
    preview=folder/'movimento.png';panel.save(preview)
    data=folder/'posicoes.json.gz';write_grid(data,{"sample_fields":["frame","raw_offset","profile","segments"],"segment_fields":["slot_RAM","segment","y_OAM","tile","attributes","x_OAM","shadow_OAM_slot_or_minus1","hardware_OAM_slot_or_minus1"],
                "profile_fields":["CHR_offset","height","pattern_address","palettes_hex"],"profiles":list(profiles),"samples":samples})
    entry={"id":rid+":entity:tentaculos","rom_id":rid,"name":"Tentáculos articulados da fase 5","source":rel(d/'bracos.bin'),"image":rel(preview),"data":rel(data),
           "parts":6,"simultaneous_groups":4,"pool_RAM":[0x600,0x630,0x660,0x690],"drawing_cpu":draw,"head_tile_attr_tables_cpu":[k+32768 for k in chart],
           "shot_collision_cpu":routine,"player_contact_cpu":once(prg,bytes.fromhex('a29086a9a6a9bd0006f02d')),
           "damageable_segment":2,"vulnerability_check_cpu":routine+0x26,"resistance_CPU_table":threshold,"resistance_by_rank":levels,
           "profile_data":rel(d/'bracos-video.bin'),"samples":len(samples),"positions":total,"OAM_matches":hardware,"shadow_matches":shadow,"poses":chosen,
           "scope":"Os quatro grupos usam seis segmentos. A nave pode colidir com todos. Tiros atingem o segmento de índice 2 para acumular dano. As coordenadas usam a origem do OAM, um pixel acima do desenho. As pranchas contêm apenas segmentos presentes no OAM físico e respeitam a prioridade dos sprites e o limite de oito por linha."}
    dump(folder/'entidade.json',[entry])
    static=read(b/"Stages/Maps"/rid/"index.json")[4];w,h=static['dimensions_px']
    collision=b/"Stages/Collision"/rid/'stage-05.json.gz';write_grid(collision,{"id":rid+":collision:classic-05","two_bit_cells":[[0]*(w//8) for i in range(h//8)],"background_gate_cpu":once(prg,bytes.fromhex('a419c004f0')),
               "player_gate_cpu":once(prg,bytes.fromhex('a519c902f005c904d00660')),"moving_obstacles":rel(data),"entity":rel(folder/'entidade.json'),
               "model":"A fase pula a escrita de colisões na grade de terreno e usa a área 0600–06BF para os quatro grupos móveis. As células zero descrevem apenas o teste de terreno."})
    print(r['name'],sum(bool(x['transition']) for x in records),len(samples),hardware,total)
if __name__=="__main__":
    for r in corpus():
        if r['platform']=='NES' and r['game']=='gradius':export(r)
