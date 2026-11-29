"""Reconstrói as operações de Nemesis 3 desenhadas por objetos na tabela de nomes do VDP."""
from collections import defaultdict
from pathlib import Path
import struct
import numpy as np
from PIL import Image,ImageDraw
from common import ROOT,base,corpus,dump,read,rel,sha,write
from graphics import msx_nt,sprite_records
from msx import write_grid

RECORD=16402
def snapshot(stream,index):
    stream.seek(RECORD*index);raw=stream.read(RECORD);assert len(raw)==RECORD
    return struct.unpack_from("<IHHBB",raw),raw[10:18],raw[18:]

def composed(v,regs):
    bg=msx_nt(v,regs);result=bg.copy();linecount=np.zeros(192,int);assigned=np.zeros((192,256),bool)
    # A avaliação de quatro sprites por linha inclui entradas de cor transparente.
    sat=(regs[5]&127)<<7;active={a["slot"]:(a,p) for a,p in sprite_records(v,regs,b"",True)}
    height=(16 if regs[1]&2 else 8)*(2 if regs[1]&1 else 1)
    for n in range(32):
        y=v[sat+4*n]
        if y==208:break
        y=y+1 if y<=224 else y-255
        yy=np.arange(max(0,y),min(192,y+height));visible=yy[linecount[yy]<4];linecount[yy]+=1
        if n not in active:continue
        a,pix=active[n];x=a["x"];x0=max(0,x);x1=min(256,x+pix.shape[1])
        if x0>=x1:continue
        for sy in visible:
            row=pix[sy-y,x0-x:x1-x];hit=(row[:,3]!=0)&~assigned[sy,x0:x1]
            result[sy,x0:x1][hit]=row[hit,:3];assigned[sy,x0:x1]|=hit
    return bg,result

def body(bg):
    # Componentes na malha de caracteres com pelo menos um oitavo da célula pintado.
    m=(bg[:176].max(2)>80).reshape(22,8,32,8).sum((1,3))>=8
    choices=[]
    for y in range(22):
        for x in range(32):
            if not m[y,x]:continue
            todo=[(y,x)];m[y,x]=False;pts=[]
            while todo:
                cy,cx=todo.pop();pts.append((cy,cx))
                for yy,xx in ((cy-1,cx),(cy+1,cx),(cy,cx-1),(cy,cx+1)):
                    if 0<=yy<22 and 0<=xx<32 and m[yy,xx]:m[yy,xx]=False;todo.append((yy,xx))
            if len(pts)<18:continue
            ys,xs=zip(*pts);box=(min(xs)*8,min(ys)*8,(max(xs)+1)*8,(max(ys)+1)*8)
            # Exige os quatro limites no campo visível para a ficha do chefe.
            if box[0] and box[2]<256 and box[1] and box[3]<176:choices.append((len(pts),box))
    return max(choices,default=(0,None))

def scene(r,stage,kind,rom):
    b=base(r);rid=r["id"];d=b/"Stages/Maps"/rid/f"cena-{stage:02d}";d.mkdir(parents=True,exist_ok=True)
    avail=[(p,read(p)) for p in (b/"Validation"/rid).glob(f"scene-{stage:02d}-from-*/route.json")]
    positive=sorted(((p,q) for p,q in avail if q["samples"]>0),key=lambda t:(not bool(t[1]["exit"]),-t[1]["samples"],t[0].name))
    p,q=positive[0];source=ROOT/q["frames"];frames=[];segments=[];firstboss=None;all_best=defaultdict(list);stars=0;eligible=0
    table_offset=19*8192+0x90f+6*stage;params=struct.unpack_from("<3H",rom,table_offset);assert params[:2]==(65535,65535)
    with source.open("rb") as f:
        for i in range(q["samples"]):
            header,regs,v=snapshot(f,i);frame,scroll,st,mode,boss=header
            assert st==stage and mode==5
            if boss==kind and firstboss is None:firstboss=i
            nt=(regs[2]&15)<<10;names=np.frombuffer(v[nt:nt+704],np.uint8);stars+=int(np.isin(names,[0,30,31]).sum());eligible+=704
            if boss in ((kind,) if stage==1 else (11,1,3,4)) and i%6==0:
                count,box=body(msx_nt(v,regs))
                if box:
                    l,t,rr,bb=box;all_best[boss].append((count,i,box))
            delta=0 if i==0 else (scroll-frames[-1][1]+32768)%65536-32768
            frames.append([frame,scroll,boss,i*RECORD,delta]);direction=int(np.sign(delta))
            if direction and (not segments or segments[-1]["direction"]!=direction):
                segments.append({"direction":direction,"from_frame":frame,"from_counter":scroll-delta,"to_frame":frame,"to_counter":scroll})
            elif direction:segments[-1].update(to_frame=frame,to_counter=scroll)
    assert all_best[kind] and firstboss is not None
    selected=[]
    # O horizonte da ficha termina com a saída observada ou na primeira janela completa do chefe.
    limit=q["samples"]-1 if q["exit"] else min(q["samples"]-1,firstboss+160)
    boss_at=min(firstboss,limit)
    for i in np.linspace(0,max(0,boss_at-1),8,dtype=int).tolist()+np.linspace(boss_at,limit,8,dtype=int).tolist():
        if i not in selected:selected.append(i)
    cells=[];board=Image.new("RGB",(4*256,4*211),"#20262B");draw=ImageDraw.Draw(board)
    portrait=base(r)/"Entities/Bosses"/rid/f"cena-{stage:02d}";portrait.mkdir(parents=True,exist_ok=True);poses=[]
    with source.open("rb") as f:
        for num,i in enumerate(selected):
            head,regs,v=snapshot(f,i);bg,game=composed(v,regs);fpage=d/f"quadro-{head[0]:05d}.png";im=Image.fromarray(game);im.save(fpage)
            x=num%4*256;y=num//4*211;board.paste(im,(x,y));draw.text((x+3,y+192),f"Quadro {head[0]}    scroll {head[1]}",fill="white")
            cells.append({"frame":head[0],"scroll":head[1],"boss_type":head[4],"raw_offset":i*RECORD,"image":rel(fpage),"VDP_registers_hex":regs.hex(),"NT_VRAM":(regs[2]&15)<<10})
        # Cada tipo preserva as suas poses e o quadro original de cada recorte.
        bosses={}
        for typ,best in sorted(all_best.items()):
            poses=[]
            for count,i,box in sorted(best,key=lambda t:(-t[0],t[1])):
                if any(abs(i-z[0])<8 for z in poses):continue
                head,regs,v=snapshot(f,i);bg=msx_nt(v,regs);l,t,rr,bb=box;rgb=bg[t:bb,l:rr];alpha=np.where(rgb.max(2)>0,255,0).astype(np.uint8)
                pic=Image.fromarray(np.dstack((rgb,alpha)));name=portrait/f"t{typ:02x}-f{head[0]:05d}.png";pic.save(name)
                poses.append((i,{"frame":head[0],"raw_offset":i*RECORD,"bbox_px":box,"image":rel(name),"visible_name_cells":count,"name_table_VRAM":(regs[2]&15)<<10,"registers":regs.hex(),"composed_pixels_sha256":sha(rgb.tobytes())}))
                if len(poses)==8:break
            first=poses[0][1];poses=[k for _,k in sorted(poses)]
            name="Ave de fogo" if typ==6 else "Núcleo mecânico de quatro braços" if typ==11 else f"Chefe {typ:02X} da sequência da fase 4"
            stable=rid+f":boss:cena-{stage:02d}"+("" if typ==kind else f"-{typ:02x}")
            bosses[typ]=dict(id=stable,rom_id=rid,type=typ,name=name,image=first["image"],observations=poses,room=stage,source=q["frames"],sample_test="Padrões e cores dos caracteres a partir da VRAM real. Cada pose possui posição, quadro e área do plano de nomes.")
    overview=d/"sequencia.png";board.save(overview)
    index=d/"indices.json.gz";write_grid(index,{"fields":["frame","scroll_u16","boss","raw_offset","signed_scroll_delta"],"events":frames,"counter_runs":segments})
    bossrec=bosses[kind]
    record={"id":rid+f":stage:{stage:02d}","stage":stage,"rom_id":rid,"rom_sha256":r["sha256"],"static_range_file_offset":table_offset,"range_and_limit":params,
            "star_table_file_offset":0x1428,"star_rows":list(rom[0x1428:0x1448]),"zero_or_star_cells_observed":stars,"sampled_cells":eligible,
            "stage_driver_cpu":[0x5345,0x5357,0x5404],"field":"O motor escolhe o gerador de estrelas. Os sóis, oponentes e o chefe ocupam a tabela de nomes e mudam durante a partida.",
            "selected_run":rel(p),"runs":[rel(x) for x,_ in avail],"observed_exit":q["exit"],"conditional_exit_input":q.get("hardware_condition"),"interboss_timer_inputs":q.get("timer_gates"),"frames_sampled":q["samples"],"raw_frames":q["frames"],"frame_index":rel(index),
            "proofs":cells,"panels":rel(overview),"boss":bossrec,"bosses":list(bosses.values()),"boss_selector_ROM_offset":0x2243 if stage==4 else None,"boss_order_ROM":list(rom[0x2243:0x2247]) if stage==4 else [6],"sample_spacing_frames":16,"phase":"curso observado até a mudança de fase" if q["exit"] else "curso observado dentro do horizonte de captura"}
    dump(d/"cena.json",record);return record

def main():
    r=next(k for k in corpus() if k["game"]=="nemesis3");raw=(ROOT/r["rom"]).read_bytes()
    result=[scene(r,s,k,raw) for s,k in [(1,6),(4,11)]];dump(base(r)/"Entities/Bosses"/r["id"]/"cenas.json",[v for k in result for v in k["bosses"]])
    print([(k["stage"],k["frames_sampled"],k["observed_exit"],k["boss"]["image"]) for k in result],flush=True)
if __name__=="__main__":main()
