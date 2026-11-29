"""Camadas de cenário lidas pelos atores de onda de Gradius II no Famicom."""
from asset_rom import signed

def bounds(cells):
    x,y=zip(*cells)
    return min(x),min(y),max(x)+1,max(y)+1

def ppuxy(page,address):
    assert 0x2000<=address<0x3000 and address%1024<960,hex(address)
    y,x=divmod(address%1024,32)
    return page*32+x,30*((address>>11)&1)+y

def absolute(d,pointer,increment,*,length=None,stop=255,page=None):
    pg=d.page if page is None else page
    cells={};attrs={};p=pointer
    while (p<pointer+length) if length is not None else (d.byte(p)!=stop):
        address=256*d.byte(p)+d.byte(p+1);n=d.byte(p+2);p+=3
        assert 0<n<=128 and 0x2000<=address<0x3000,(d.stage,hex(pointer),hex(address),n)
        for k in range(n):
            a=address+k*increment;part=a%1024
            if part<960:
                x,y=ppuxy(pg,a);cells[x,y]=(d.byte(p+k),d.off(p+k))
            else:
                ay,ax=divmod(part-960,8)
                for yy in range(4):
                    for xx in range(4):
                        y=4*ay+yy
                        if y<30:attrs[32*pg+4*ax+xx,30*((a>>11)&1)+y]=(d.byte(p+k)>>(2*(2*(yy//2)+xx//2)))&3
        p+=n
    if length is not None:assert p==pointer+length
    return cells,attrs,p-pointer+int(length is None)

def solar(d):
    f=d.flag;cx=d.cx//8;cy=(d.cy%240)//8;outer=d.arg(0x8703);inner=d.word(outer+2*(f&3));n=d.imm(0x86c5,0xc0)
    timing=d.arg(0x86c9);phases=[];cover=set()
    for i in range(n):
        p=d.word(inner+2*i);j=p;patch={}
        while d.byte(j)<254:
            num=d.byte(j);dx=signed(d.byte(j+1));dy=signed(d.byte(j+2));j+=3
            assert 0<num<=30 and j-p<256
            for k in range(num):
                patch[cx+dx,cy+dy+k]=(d.byte(j+k),d.off(j+k))
            j+=num
        phases.append((patch,d.span(p,j-p+1)));cover.update(patch)
    box=bounds(cover);alltiles={};frames=[]
    for i,(patch,source) in enumerate(phases):
        alltiles.update(patch);d.backdrop(f"Erupção · passo {i+1}","erupcao",alltiles,[0x8699,0x86f2,0x8703,0x8765],framebox=box,
                                           source={"frame_pointer_file":d.off(inner+2*i),"packet":source})
        frames.append(d.actions[-1])
    steps=[2*d.byte(timing+i+1) for i in range(n-1)]+[2]
    d.film("Erupção completa",frames,steps,[0x869c,0x86bf,0x86c9])

def moai(d):
    f=d.flag;x=d.cx;y=d.cy%240;matrix=d.arg(0x8364);mouth_table=d.arg(0x826e)
    def body(step):
        idx=step+11*(f&1);p=matrix+4*idx;ptr=d.word(p);q=ptr
        cx=(x+signed(d.byte(p+3)))//8;cy=(y+signed(d.byte(p+2)))//8;out={}
        while d.byte(q)<128:
            n=d.byte(q);dy=d.byte(q+1);dx=signed(d.byte(q+2));q+=3
            assert dy%32==0 and n and q-ptr<255
            for i in range(n):out[cx+dx,cy+dy//32+i]=(d.byte(q+i),d.off(q+i))
            q+=n
        return out,{"pointer_entry":d.span(p,4),"packet":d.span(ptr,q-ptr+1)}
    def mouth(opened):
        k=(f&3)+(4 if f&16 else 0);p=mouth_table+4*k+2*opened;ptr=d.word(p)
        cx=(x+signed(d.byte(ptr+1)))//8;cy=(y+signed(d.byte(ptr)))//8
        return {(cx+ix,cy+iy):(d.byte(ptr+2+2*ix+iy),d.off(ptr+2+2*ix+iy)) for ix in range(2) for iy in range(2)},{"pointer_entry":d.span(p,2),"packet":d.span(ptr,7)}
    death=d.imm(0x8226,0x69)+int(bool(f&2))+2*int(bool(f&16));dead,ds=body(death)
    closed,cs=mouth(False);opened,os=mouth(True)
    pos=bounds(set(dead)|set(closed)|set(opened))
    d.backdrop("Corpo no mapa","corpo",{},[0x8011,0x823e,0x8356],framebox=pos,source=ds)
    for nm,patch,src in (("Boca fechada",closed,cs),("Boca aberta",opened,os)):
        d.backdrop(nm,"boca",patch,[0x823e,0x826e,0x82b5],framebox=pos,source=src)
    if f&8:
        sp=d.arg(0x8030);i=d.byte(sp+((f>>1)&7));delta=-1 if f&2 else 1
        for _ in range(7):
            changed,src=body(i)
            d.backdrop(f"Giro · posição {i}","giro",changed,[0x8030,0x807b,0x8356],framebox=bounds(set(closed)|set(dead)|set(changed)),source=src)
            i+=delta
            if 2<=i<5:break
            assert 0<=i<=6
    d.backdrop("Estátua destruída","destruicao",dead,[0x820c,0x8226,0x8356],framebox=pos,source=ds)

def boss_moai(d):
    body_table=d.arg(0x8b1b);mouth_table=d.arg(0x8a87)
    d.expect(0xabcf,"85 09 a0 00 a6 1e a9 07")
    for side,orientation in enumerate(("esquerda","direita")):
        entry=body_table+2*side;ptr=d.word(entry)
        body,colors,n=absolute(d,ptr,32)
        box=bounds(body);ref={"body_pointer":d.span(entry,2),"body_packet":d.span(ptr,n)}
        d.backdrop("Cabeça do chefe · "+orientation,"estatua",body,[0x8955,0x8b1b,0xabdb],framebox=box,attrs=colors,alpha=True,source=ref)
        for opened,pose in enumerate(("fechada","aberta")):
            entry=mouth_table+side*4+opened*2;ptr=d.word(entry)
            change,ink,n=absolute(d,ptr,32)
            d.backdrop("Chefe · "+orientation+" · boca "+pose,"estatua",body|change,[0x8a29,0x8a87,0xabdb],
                       framebox=box,attrs=colors|ink,alpha=True,source={**ref,"mouth_pointer":d.span(entry,2),"mouth_packet":d.span(ptr,n)})

def crystal_gate(d):
    table=d.arg(0x9256);width=d.imm(0x9147,0xc9);height=d.imm(0x9299)
    start=2*(d.flag&1)
    for variant in (start,start^1):
        ptr=d.word(table+2*variant);cx=d.cx//8;cy=(d.cy%240)//8
        cells={(cx+x,cy+y):(d.byte(ptr+height*x+y),d.off(ptr+height*x+y)) for x in range(width+1) for y in range(height)}
        d.backdrop(f"Barreira · posição {variant}","barreira",cells,[0x90e9,0x919e,0x924b,0x9256,0x92a3],
                   source={"shape":d.span(ptr,(width+1)*height),"selector_entry":d.span(table+2*variant,2),"coordinates":"desenho relativo à posição do ator; a colisão ajusta a altura durante o percurso"})

def closing_wall(d):
    f=d.flag;slot=(f&3)*4;descriptor=d.arg(0x8232);a=d.byte(descriptor+slot+1);b=d.byte(descriptor+slot+2)
    cx=d.cx//8;origin=d.cy;other=(origin+d.byte(descriptor+slot))%480
    v=d.arg(0x83bc);top=origin;bottom=other;states=[]
    for mode in (0,1) if f&4 else (0,):
        seq=[]
        for i in range(max(a,b)):
            patch={}
            for j,(n,yy) in enumerate(((a,top),(b,bottom))):
                if i>=n:continue
                offset=8*j+4*mode
                for k in range(4):
                    cell=v+offset+k;patch[cx+k%2,(yy//8+k//2)%60]=(d.byte(cell),d.off(cell))
            if i+1<a:top=(top+(-8 if mode else 8))%480
            if i+1<b:bottom=(bottom+(8 if mode else -8))%480
            seq.append(patch)
        states.extend((mode,j,m) for j,m in enumerate(seq))
    alltiles={};box=bounds({k for _,_,m in states for k in m});frames=[]
    for mode,i,m in states:
        alltiles.update(m)
        d.backdrop(("Retração" if mode else "Avanço")+f" · passo {i+1}","blocos",alltiles,[0x82b2,0x82c7,0x8381,0x83bc],framebox=box,
                   source={"parameters":d.span(descriptor+slot,3),"tiles":d.span(v,16)})
        frames.append(d.actions[-1])
    if len(frames)>1:
        wait=d.imm(0x837b);steps=[wait]*len(frames)
        if f&4 and max(a,b)<len(steps):steps[max(a,b)-1]=d.imm(0x8282)+1
        d.film("Movimento dos blocos",frames,steps,[0x8273,0x8282,0x837b])

def erase_wall(d):
    rows=d.imm(0x84bd);cols=d.imm(0x84cd);tile=d.imm(0x84d4);cx=(d.cx-d.imm(0x84ab,0xe9))//8;cy=(d.cy-d.imm(0x84a3,0xe9))//8
    cells={(cx+x,cy+y):(tile,d.off(0x84d5)) for y in range(rows) for x in range(cols)};box=bounds(cells)
    for name,changes in (("Parede antes da destruição",{}),("Abertura depois da destruição",cells)):
        d.backdrop(name,"parede",changes,[0x848a,0x849f,0x84c1,0x84d4],framebox=box,source={"writer":d.span(0x849f,103)})

def construction(d):
    sel=d.arg(0x831d);slot=d.flag&d.imm(0x830b,0x29);ptr=d.word(sel+2*slot);p=ptr;per=d.byte(d.arg(0x830e)+slot)
    cx=d.cx//8;cy=d.cy//8;records=[]
    while d.byte(p)!=0x80:
        y=signed(d.byte(p));x=signed(d.byte(p+1));records.append(((cx+x,cy+y),(d.byte(p+2),d.off(p+2))));p+=3
        assert p-ptr<2048
    shape=bounds({k for k,v in records});applied={};frames=[]
    for i in range(0,len(records),per):
        applied.update(records[i:i+per]);d.backdrop(f"Construção · atualização {i//per+1}","construcao",applied,[0x8308,0x8369,0x8390,0x83ca],
                     framebox=shape,source={"stream":d.span(ptr,p-ptr+1),"records_per_update":per,"slot_file":d.off(sel+2*slot)})
        frames.append(d.actions[-1])
    d.film("Construção completa",frames,[d.imm(0x834a)]*len(frames),[0x834a,0x8369])

def packet_shapes(d,table,slots,name,pcs,*,vertical=False,prefixed=False,stop=255,pg=None):
    pick=[];used=set()
    for idx in slots:
        addr=d.word(table+2*idx)
        if addr in used:continue
        used.add(addr)
        p=addr+int(prefixed)
        m,att,length=absolute(d,p,32 if vertical else 1,length=d.byte(addr) if prefixed else None,stop=stop,page=pg)
        if m:pick.append((idx,m,att,{"selector_entry":d.span(table+2*idx,2),"packet":d.span(addr,length+int(prefixed))}))
    if not pick:return
    shape=bounds({k for _,m,_,_ in pick for k in m})
    for idx,m,att,ref in pick:d.backdrop(f"{name} · forma {idx}","nametable",m,pcs,framebox=shape,attrs=att,source=ref)

def panel(d,ptr,offsets,pg,name,pcs,base_changes=None,retract=False,opening=None):
    # Cabeçalho: destino PPU, ponteiro de colisão, modo, largura, limite de altura, deslocamento inicial.
    header=ptr if opening is None else opening
    address=d.word(header);mode=d.byte(header+4);w=d.byte(header+5);limit=d.byte(header+6);cursor=(8+d.byte(header+7))&255
    height=mode>>4;cells={};attrs=base_changes or {};steps=[];states=[]
    for _ in range(limit+1):
        states.append((address,height,cursor))
        height+=1
        if height>=limit:break
        if mode&1:address-=32
        else:cursor=(cursor-w)&255
    if retract:states.reverse()
    for address,height,cursor in states:
        group={}
        for yy in range(height+1):
            for xx in range(w):
                pc=ptr+((cursor+yy*w+xx)&255);x,y=ppuxy(pg,address+32*yy+xx)
                group[x,y]=d.byte(pc),d.off(pc)
        cells.update(group);steps.append(dict(cells))
    rect=bounds({k for m in steps for k in m})
    for i,m in enumerate(steps):
        d.backdrop(f"{name} · extensão {i+1}","painel",m,pcs,framebox=rect,attrs=attrs,source={"header":d.span(ptr,8),"pointer_entry":offsets})
    return rect

def fortress(d):
    thresholds=d.arg(0x8609,0xd9);data=d.arg(0x8620);patchtab=d.arg(0x86dc)
    n=d.imm(0x8676);latest={}
    for i in range(n):
        page=d.byte(thresholds+2*i);screen=d.byte(thresholds+2*i+1)
        ptr=d.word(data+2*i);pp=d.word(patchtab+2*i)
        if d.byte(pp):
            _,col,_=absolute(d,pp,1,page=page);latest.update(col)
        d.ctx=max(v for v in d.limits if v<=page*256+screen)
        panel(d,ptr,d.span(data+2*i,2),page,f"Painel {i+1}",[0x8602,0x8620,0x8676,0x8792],latest)

def final_wall(d):
    table=d.arg(0x8b7a);v=(d.flag&1)*2
    for i in range(2):
        ptr=d.word(table+2*(v+i))
        panel(d,ptr,d.span(table+2*(v+i),2),d.page,"Parede móvel" if i==0 else "Quadros de recolhimento",
              [0x8a88,0x8b6f,0x8b8b,0x8bde],retract=bool(i),opening=d.word(table+2*v))

def fortress_boss(d):
    table=d.arg(0x95b6);seen=set()
    d.expect(0x95ab,"a5 0b 29 07");d.expect(0x95ce,"b1 08")
    for phase in range(8):
        for side in range(1,8):
            p=table+16*phase+2*side;ptr=d.word(p)
            if ptr in seen:continue
            seen.add(ptr);q=ptr;cells={}
            while d.byte(q)!=128:
                dx=signed(d.byte(q));dy=signed(d.byte(q+1));n=d.byte(q+2)&127
                assert n and q-ptr<256
                for j in range(n):
                    x=(d.cx+dx)//8;y=(d.cy+dy)//8+j
                    cells[x,y]=(d.byte(q+3+j),d.off(q+3+j))
                q+=3+n
            if cells:d.backdrop(f"Corpo · ângulo {phase} · seleção {side}","corpo",cells,[0x9543,0x958e,0x95b6,0x962a],alpha=True,
                           source={"pointer":d.span(p,2),"packet":d.span(ptr,q-ptr+1),"coordinates":"peças relativas à âncora da entrada, antes do recorte na borda da tela"})

def add(d):
    t=d.actor
    if t==0x1c:solar(d)
    elif t==0x25:packet_shapes(d,d.arg(0x87f8),range(4),"Abertura",[0x8783,0x87e1,0x87f3,0x8811],vertical=True,prefixed=True)
    elif t==0x29:packet_shapes(d,d.arg(0x8eaf),range(3),"Corpo e abertura",[0x8cbf,0x8eaa,0x8ec7],stop=253)
    elif t==0x33:crystal_gate(d)
    elif t==0x36:moai(d)
    elif t==0x38:boss_moai(d)
    elif t==0x5c:closing_wall(d)
    elif t==0x5d:erase_wall(d)
    elif t==0x5f:fortress(d)
    elif t==0x70:construction(d)
    elif t==0x71:final_wall(d)
    elif t==0x74:
        order=d.arg(0x8f60);d.expect(0x8d9a,"c9 06")
        slots=[v//2 for v in d.data(order,d.byte(0x8d9b))]
        packet_shapes(d,d.arg(0x8f64),slots,"Movimento do chefe",[0x8d83,0x8f5d,0x8f64,0x8f7c])
    elif t==0x78:fortress_boss(d)

