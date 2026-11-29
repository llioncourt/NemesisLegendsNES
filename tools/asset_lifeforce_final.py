"""Última sala, núcleo e serpente de Salamander/Life Force. Leitura dos pacotes e da geometria do cartucho."""
import math
import struct
import sys
import zlib
import numpy as np
from asset_rom import AssetBook,ROOT,corpus,read
from asset_nes_boss_layers import palette_and_chr,tile_picture
from asset_nes_classic import compose
from asset_animations import animate
from cartridge_terrain import Layout
from graphics import tiles_nes,palette_nes


def orbit(seq,centre,distances,draw):
    """Tradução aritmética da projeção de três ângulos. A multiplicação do cartucho conserva o byte alto."""
    rates,step,table,mask=seq
    period=math.lcm(*(r*(mask+1)//math.gcd(mask+1,abs(inc)) for r,inc in zip(rates,step)))
    def geometry(a,b,c):
        lo=mask//2;half=(mask+1)//2
        neg=lambda k:k>=half
        middle=lambda k:half//2<=k<3*half//2
        op=lambda value,sign:-value if sign else value
        mul=lambda x,y:(x*y)>>8
        sx,cx=table[3][a&lo],table[4][a&lo];cb=table[0][b&lo];sc,cc=table[1][c&lo],table[2][c&lo]
        k=mul(cb,sx)
        y=op(mul(sc,cx),neg(c)^middle(a))+op(mul(k,cc),middle(c)^neg(a)^middle(b))
        x=op(mul(cc,cx),middle(c)^middle(a))+op(mul(k,sc),True^neg(c)^neg(a)^middle(b))
        return [centre[0]+x,centre[1]+y,int(neg(b)^neg(a))]
    timer=[3,0,0];ph=[0,0,0];history=[];out=[]
    for tick in range(512+2*period):
        followers=[history[lag] for lag in distances] if tick>=512 else []
        change=False
        for i in range(3):
            timer[i]=(timer[i]-1)&255
            if not timer[i]:
                ph[i]=(ph[i]+step[i])&mask;timer[i]=rates[i];change=True
        if change or not history:
            history.insert(0,geometry(*ph));del history[1+max(distances):]
        if tick<512:continue
        head=history[0];r=draw["head"][head[2]]+(((ph[0]+ph[2]+draw["angle_offset"])&mask)>>4)
        frame=[[*head[:2],r,draw["attributes"][head[2]]]]
        for part,(x,y,behind) in enumerate(followers,1):
            frame.append([x,y,draw["body"]+behind+2*int(part==len(distances)),draw["attributes"][behind]])
        out.append(frame)
    assert out[:period]==out[period:] and all(0<=v<=255 for frame in out for x,y,_,_ in frame for v in (x,y))
    return out[:period]


def transparent_animation(trajectory,stamps,palette,hz):
    """APNG indexado. Um quadro contém somente o retângulo de pixels que muda entre duas atualizações."""
    canvas_width,canvas_height=256,240
    chunk=lambda tag,data:struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
    frames=[];last=None
    for parts in trajectory:
        surface=np.zeros((canvas_height,canvas_width),np.uint8)
        for x,y,r,f in reversed(parts):
            dx,dy,stamp=stamps[r,f];xx=x+dx;yy=y+dy
            sx=max(0,-xx);sy=max(0,-yy);ex=min(stamp.shape[1],canvas_width-xx);ey=min(stamp.shape[0],canvas_height-yy)
            if sx>=ex or sy>=ey:continue
            piece=stamp[sy:ey,sx:ex];area=surface[yy+sy:yy+ey,xx+sx:xx+ex]
            np.copyto(area,piece,where=piece!=0)
        if last is None:x0=y0=0;w=canvas_width;h=canvas_height
        else:
            diff=surface!=last;ys=np.flatnonzero(diff.any(axis=1))
            if not len(ys):frames[-1][4]+=1;continue
            xs=np.flatnonzero(diff.any(axis=0));x0=int(xs[0]);y0=int(ys[0]);w=int(xs[-1])+1-x0;h=int(ys[-1])+1-y0
        block=np.zeros((h,1+w),np.uint8);block[:,1:]=surface[y0:y0+h,x0:x0+w]
        frames.append([w,h,x0,y0,1,zlib.compress(block.tobytes(),1)]);last=surface
    chunks=[b"\x89PNG\r\n\x1a\n",chunk(b"IHDR",struct.pack(">2I5B",canvas_width,canvas_height,8,3,0,0,0)),
            chunk(b"PLTE",b"\0\0\0"+palette.tobytes()),chunk(b"tRNS",bytes([0])),chunk(b"acTL",struct.pack(">II",len(frames),0))]
    seq=0
    for i,(w,h,x,y,ticks,data) in enumerate(frames):
        chunks.append(chunk(b"fcTL",struct.pack(">5I2H2B",seq,w,h,x,y,ticks,hz,0,0)));seq+=1
        if i==0:chunks.append(chunk(b"IDAT",data))
        else:chunks.append(chunk(b"fdAT",struct.pack(">I",seq)+data));seq+=1
    chunks.append(chunk(b"IEND",b""));return b"".join(chunks),len(frames)


def run(row):
    b=AssetBook(row,"chefe-final");raw=b.raw;jp=row["region"]=="Japan";hz=50 if row["region"]=="Europe" else 60
    start=row["prg_start"];last=start+row["prg_size"]-16384
    fixed=lambda cpu:last+(cpu&16383)
    selector=(0xe5ba if jp else 0xe6b4)+5;bank=raw[fixed(selector)]&7
    off=lambda cpu:fixed(cpu) if cpu>=0xc000 else start+bank*16384+(cpu&16383)
    word=lambda pc:int.from_bytes(raw[off(pc):off(pc)+2],"little")
    def ref(pc,length):return {"cpu":pc,"file_offset":off(pc),"length":length}
    def arg(pc,op=0xb9):
        assert raw[off(pc)]==op,(row["name"],hex(pc))
        return word(pc+1)
    def imm(pc,op=0xa9):
        assert raw[off(pc)]==op,(row["name"],hex(pc))
        return raw[off(pc)+1]
    def at(pc,n):return raw[off(pc):off(pc)+n]
    dispatch=0xd269 if jp else 0xd595
    def state(t,i):return word(word(dispatch+2*t)+2*i)
    wa=word((0xc065 if jp else 0xc2ad)+10)
    wp=lambda pc:start+65536+(pc&16383)
    ww=lambda pc:int.from_bytes(raw[wp(pc):wp(pc)+2],"little")
    placed=[]
    for n in range((ww(wa)-wa)//2):
        p=wp(ww(wa+2*n))
        while raw[p]!=255:
            count=1+(raw[p+1]>>6)
            if raw[p+1]&63==0x26:
                for k in range(count):placed.append([n,p+2+2*k,raw[p],raw[p+2+2*k]])
            p+=2+count*2
    assert len(placed)==1
    stage=6;layout=Layout(row,5);patterns,pal,graphics=palette_and_chr(b,6);tiles=tiles_nes(patterns);master=palette_nes()
    records={a["details"]["record"]:a for a in read(b.root/"index-bancos.json")["assets"] if a["category"]=="metasprites" and a["details"]["stage"]==6}
    step=state(0x66,5);reader=arg(step,0x20);tab=arg(reader+10)
    n=imm(reader+45,0xc9);ticks=imm(reader+54)
    assert n==3 and ticks==8
    packets=[]
    for i in range(n):
        pointer=word(tab+2*i);q=pointer
        assert at(q,1)==bytes([5]);q+=1;ops=[]
        while raw[off(q)]!=255:
            hi,lo,length=at(q,3);address=256*hi+lo;assert 0x2000<=address<=0x23bf and 0<length<=32
            for j,val in enumerate(at(q+3,length)):
                yy,xx=divmod(address-8192+j,32);ops.append([xx,yy,val,off(q+3+j)])
            q+=length+3
        packets.append((ops,ref(pointer,q+1-pointer)))
    pages={page:layout.render_page(page) for page in set(layout.seq)}
    hit=[pg for pg,(g,a,v) in pages.items() if all(g[y,x]==val for x,y,val,_ in packets[0][0])]
    assert len(hit)==1 and layout.seq[placed[0][0]+1]==hit[0]
    page=hit[0];g,attrs,valid=pages[page];key=f"fase-6-nucleo";cores=[]
    src={"placement":placed[0],"map_page":page,"page_source":layout.page_meta[page],"page_order_file":layout.offset(layout.order+placed[0][0]+1),
         "graphics":graphics,"selector":ref(reader,60),"table":ref(tab,6),"messages":[p for ops,p in packets]}
    for i,(ops,packet) in enumerate(packets):
        grid=g.copy()
        for x,y,ch,q in ops:grid[y,x]=ch
        core=b.add("arenas",key+f"-{i}",f"Sala do núcleo · quadro {i+1}",tile_picture(grid,attrs,valid,patterns,pal,False),
            dict(src,packet=packet,writes_xy_tile_file=ops),role="boss.final.arena",detail={"stage":6,"state":i,"origin":[0,0]})
        cores.append(core)
    clip,origin=animate(cores,[round((i+1)*ticks*1000/hz)-round(i*ticks*1000/hz) for i in range(n)],True)
    b.add("animacoes",key,"Sala do núcleo · pulsação",clip,dict(src,frame_assets=[a["id"] for a in cores]),extension="png",role="boss.final.core-cycle",
          detail={"ticks_per_frame":[ticks]*n,"origin":origin,"rate_hz":hz,"frames":n})
    birth=state(0x66,3);tail=imm(birth);child=imm(birth+37);assert child==0x65
    init=state(child,1);head=arg(init+10,0x20);body=state(child,2);motion=arg(head+3,0x20)
    offset=0x20f if jp else 0
    def pc(west):return west+offset
    angles=[arg(pc(a)) for a in (0xb219,0xb23a,0xb23f,0xb266,0xb26b)]
    sine_data=[at(a,64) for a in angles[:3]]
    sine_proof=[ref(a,64) for a in angles[:3]]
    for addr in angles[3:]:
        if addr>=0x8000:
            sine_data.append(at(addr,64));sine_proof.append(ref(addr,64))
            continue
        # O Famicom calcula o raio em RAM na inicialização, usando a onda em PRG e multiplicação de 8 bits.
        dest_table=arg(0xe7f2);length_table=arg(0xe7e9);mode_table=arg(0xe7da);amp_table=arg(0xe7df);stride_table=arg(0xe7e4)
        n=imm(0xe7d6,0xa0)+1
        i=next(i for i in range(n) if word(dest_table+2*i)<=addr and addr+64<=word(dest_table+2*i)+raw[off(length_table+i)])
        dest=word(dest_table+2*i);step=raw[off(stride_table+i)];amp=raw[off(amp_table+i)];mode=raw[off(mode_table+i)]
        wave=arg(0xe804,0xbd);assert mode==1 and step==1
        sine_data.append(bytes((raw[off(wave+(k%64))]*amp)>>8 for k in range(addr-dest,addr-dest+64)))
        sine_proof.append({"ram_cpu":addr,"destination":ref(dest_table+2*i,2),"generator":ref(0xe7d6,0xe83d-0xe7d6),
                           "parameters":[ref(t+i,1) for t in (mode_table,amp_table,stride_table,length_table)],"wave":ref(wave,64)})
    rates=[imm(pc(a)) for a in (0xb1b4,0xb1cc,0xb1e4)];incs=[imm(pc(a)) for a in (0xb1b9,0xb1d1,0xb1e9)]
    incs=[x-256 if x>=128 else x for x in incs];mask=imm(pc(0xb1bf),0x29)
    body_table=arg(body+7);delays=list(at(body_table,tail));assert all(q%4==0 for q in delays)
    head_table=arg(head+45)
    draw={"head":list(at(head_table,2)),"angle_offset":imm(head+14,0x69),"body":imm(body+41,0xa0),
          "attributes":[imm(pc(0xb2ea)),imm(pc(0xb2ee))]}
    intro=state(0x66,2);centre=[imm(intro+20+int(jp)),imm(intro+9+int(jp))]
    model_src={"stage":6,"graphics":graphics,"stage_mapper":ref(selector,1),"boss_dispatch":ref(dispatch+2*0x66,2),
               "segment_count":ref(birth,48),"segment_dispatch":ref(dispatch+2*child,2),"head_reader":ref(head,94),"body_reader":ref(body,70),
               "centre":ref(intro,32),"orientation_table":ref(head_table,2),"head_projection":ref(motion,pc(0xb31e)-motion),
               "path_lags":ref(body_table,tail),"trigonometric_tables":sine_proof,"multiply_high_byte":ref(arg(pc(0xb28a),0x20),22)}
    step_loop=0xd224 if jp else 0xd4a4
    alloc=arg(birth+4,0x20)
    assert at(step_loop,2)==bytes.fromhex("a2 10") and at(alloc,2)==bytes.fromhex("a2 10")
    assert bytes.fromhex("ca 10") in at(step_loop,86) and bytes.fromhex("ca 10") in at(alloc,12)
    model_src["descending_actor_loop"]=ref(step_loop,40 if jp else 84);model_src["descending_allocator"]=ref(alloc,12)
    poses={};stamps={};model_index={}
    def add_pose(k,flag,label):
        a=records[k];simple=k<128 or (raw[a["source"]["file_offset"]]==253 if jp else raw[a["source"]["file_offset"]]>=128)
        parts=[]
        for y,t,attr,x in a["details"]["parts_y_tile_attr_x"]:
            # Em fichas compostas o bit 3 da cor do ator inverte o bit 0 original. Estes estados usam 07 ou 26.
            final=(attr|flag) if simple or not flag else (attr&252)|(flag&3)
            parts.append((y,t,final,x))
        im=compose(parts,tiles,pal[16:],master);left=min(x for y,t,f,x in parts);top=min(y for y,t,f,x in parts)
        sk=np.zeros((im.height,im.width),np.uint8)
        for y,t,f,x in reversed(parts):
            n=(t&1)*256+(t&254);patch=np.vstack((tiles[n],tiles[n+1]))
            if f&64:patch=patch[:,::-1]
            if f&128:patch=patch[::-1]
            dst=sk[y-top:y-top+16,x-left:x-left+8]
            np.copyto(dst,1+(pal[16+(f&3)*4+patch]&63),where=patch!=0)
        stamps[k,flag]=(left,top,sk)
        obj=b.add("pecas-chefes",f"serpente-{label}-f{k:02x}-a{flag:02x}",label.capitalize()+f" da serpente · ficha {k:02X}",im,
            dict(model_src,record_asset=a["id"],record_source=a["source"]),role="boss.final.serpent-part",
            detail={"record":k,"actor_attribute":flag,"origin":[left,top],"parts_y_tile_attr_x":parts,"stage":6})
        poses[k,flag]=obj["id"];model_index[f"{k:02x}-{flag:02x}"]=obj["id"]
    for side,attr in enumerate(draw["attributes"]):
        for k in range(8):add_pose(draw["head"][side]+k,attr,"cabeca")
        for z,label in ((0,"corpo"),(2,"cauda")):add_pose(draw["body"]+side+z,attr,label)
    trajectory=orbit((rates,incs,sine_data,mask),centre,[q//4 for q in delays],draw)
    model={"segment_count":tail+1,"lag_in_position_writes":[d//4 for d in delays],"origin_xy":centre,"orientation":draw,"frame_layout":"[x,y,metasprite,atributo do ator] da cabeça à cauda",
           "period_ticks":len(trajectory),"reference_tick_after_native_counter_start":512,"ticks_per_second":hz,
           "angular_timer_periods":rates,"angular_steps":incs,"pose_assets":model_index,"frames":trajectory}
    path=b.add("sequencias-chefes","serpente-fase-final","Serpente · trajetória completa e peças de cada quadro",model,model_src,role="boss.final.serpent-path",
           detail={"stage":6,"native_ticks":len(trajectory),"segment_count":tail+1})
    data,frame_count=transparent_animation(trajectory,stamps,master,hz)
    b.add("animacoes","serpente-fase-final","Serpente da última fase · órbita completa",data,
        dict(model_src,path_asset=path["id"],pose_assets=list(poses.values())),extension="png",role="boss.final.serpent-orbit",
        detail={"stage":6,"segment_count":tail+1,"native_ticks":len(trajectory),"distinct_animation_frames":frame_count,
                "rate_hz":hz,"scope":"serpente isolada, posição de cada segmento por atualização","origin":[0,0]})
    # A cabeça cria o ator 62. A rotina do projétil escolhe três fichas no relógio de quatro atualizações.
    shot_id=imm(pc(0xb17e));shot=state(shot_id,2)
    assert shot_id==0x62 and imm(shot+2,0x29)==3
    n_shot=imm(shot+12,0xc9);first=imm(shot+22,0x69)
    seq=[]
    for i in range(n_shot):
        rec=first+i;a=records[rec];parts=a["details"]["parts_y_tile_attr_x"]
        seq.append(b.add("tiros",f"serpente-disparo-{i}","Disparo da serpente · forma "+str(i+1),compose(parts,tiles,pal[16:],master),
            dict(model_src,firing_request=ref(pc(0xb179),20),shot_selector=ref(shot,32),record_asset=a["id"]),role="boss.final.serpent-shot",
            detail={"stage":6,"record":rec,"origin":[min(p[3] for p in parts),min(p[0] for p in parts)]}))
    clip,anchor=animate(seq,[round((i+1)*4000/hz)-round(i*4000/hz) for i in range(len(seq))],True)
    b.add("animacoes","serpente-disparo","Disparo da serpente · ciclo",clip,
          dict(model_src,frame_assets=[a["id"] for a in seq]),role="boss.final.shot-cycle",extension="png",
          detail={"ticks_per_frame":[4]*len(seq),"origin":anchor,"rate_hz":hz})
    b.finish()
if __name__=="__main__":
    for r in corpus():
        if r["platform"]=="NES" and r["game"]=="salamander" and (len(sys.argv)<2 or sys.argv[1] in r["id"]):run(r)

