"""Camadas do encerramento. Programas de cor, rolagem horizontal, estrelas e cartela final."""
from io import BytesIO
import numpy as np
from PIL import Image
from asset_rom import msx_source
from asset_tile_layers import tile_image


def layers(b,rom,code,bank11,mem,palette,tilegfx,window,op,imm,V,card_one):
    def ref(a,n):return msx_source(10,a,n)
    def data(addr,n):return bytes(code(addr+i) for i in range(n))
    def png(memory,grid):return tile_image(memory,grid,0,palette).convert("RGB")
    def apng(images,ticks):
        buf=BytesIO();elapsed=np.r_[0,np.cumsum(ticks)]
        pauses=np.diff(np.rint(elapsed*1000/60).astype(int)).tolist()
        images[0].save(buf,"PNG",save_all=True,append_images=images[1:],duration=pauses,loop=1,disposal=0,blend=0)
        return buf.getvalue()
    # O painel de 90F3 também usa o alfabeto do banco 11. Primeiro vêm B957 e B8D7, depois o modo 32.
    def font11(v):
        def block(a,n):return bytes(bank11(a+i) for i in range(n))
        for pc in (0xb957,0xb962,0xb96d):
            dst=op(bank11,pc,0x21);n=op(bank11,pc+3,1);v[dst:dst+n]=bytes([imm(bank11,pc+6,0x3e)])*n
        p=op(bank11,0xb978,0x11);d=op(bank11,0xb97b,0x21);n=op(bank11,0xb97e,1);v[d:d+n]=block(p,n)
        alphabet=op(bank11,0xb9a4,0x11)
        for pc in (0xb984,0xb98d):
            p=op(bank11,pc,0x11);d=op(bank11,pc+3,0x21)
            while bank11(p):
                v[d:d+8]=block(alphabet+8*bank11(p),8);d+=8;p+=1
        for pc in (0xb8d7,0xb8e3,0xb8ef):
            if pc==0xb8ef:
                d=op(bank11,pc+2,0x21);n=op(bank11,pc+5,1);chunk=bytes([imm(bank11,pc,0x3e)])*n
            else:
                d=op(bank11,pc+3,0x21);n=op(bank11,pc+6,1);chunk=block(op(bank11,pc,0x11),n)
            for third in (0,2048,4096):v[d+third:d+third+n]=chunk
    rom.reset();large=mem.copy();font11(large);tilegfx(large,imm(code,0x90e3,6))
    sc=op(code,0x90f6,0x11);location=op(code,0x90f3,0x21)-0x3800;h,w=divmod(op(code,0x90f9,1),256)
    grid=np.zeros((24,32),np.uint8);y,x=divmod(location,32)
    grid[y:y+h,x:x+w]=np.array(list(data(sc,w*h)),np.uint8).reshape(h,w)
    full_src={"mode":ref(0x90e3,5),"tile_matrix":msx_source(15,sc,w*h),"rectangle_call":ref(0x90f3,12),"loaders":rom.ranges()}
    # O programa 9E13 apaga uma faixa de cores. 9E97 devolve uma linha de cada tile por chamada.
    reveals=[]
    for slug,buffer,names,src,count,thirds,dest,rate in (
            ("painel",large,grid,full_src,imm(code,0x90eb,6),imm(code,0x90e8,0x3e),op(code,0x90ed,0x21),1),
            ("retrato",card_one[0],card_one[1],card_one[2],imm(code,0x91de,6),imm(code,0x91dc,0x0e),op(code,0x91e0,0x21),imm(code,0x920d,0xe6)+1)):
        canvas=buffer.copy();span=count*8;saved=bytes(canvas[dest:dest+span])
        for k in range(thirds):canvas[dest+k*2048:dest+k*2048+span]=bytes(span)
        images=[];ids=[]
        for line in range(9):
            if line:
                idx=line-1
                for k in range(thirds):
                    start=dest+k*2048+idx
                    canvas[start:start+span:8]=saved[idx::8]
            img=png(canvas,names);images.append(img)
            asset=b.add("cenas",f"final-{slug}-revelacao-{line}",f"Final · {slug} · {line} de 8 linhas visíveis",img,
                        {**src,"colour_program":ref(0x9e97,65),"clear":ref(0x9e13,43)},role="scene.salamander.reveal-frame",
                        detail={"origin":[0,0],"rows_drawn":line,"range":[dest,count,thirds],"native_nametable":names.tolist()})
            ids.append(asset["id"])
        track=b.add("animacoes",f"final-{slug}-revelacao",f"Final · revelação do {slug}",apng(images,[rate]*8+[rate]),
                    {"frames":ids,"colour_program":ref(0x9e97,65)},extension="png",role="scene.salamander.reveal",
                    detail={"ticks_per_frame":[rate]*9,"origin":[0,0],"rate_hz":60,"scope":"o último quadro permanece à disposição do roteiro"})
        reveals.append(track["id"])
    rom.reset();travel=mem.copy();tilegfx(travel,imm(code,0x9051,6))
    width=op(code,0x92c5,1);height=imm(code,0x92c2,6);stride=imm(code,0x9657,0x3e);view_width=op(code,0x964a,1);view_height=imm(code,0x9301,6)
    begin=imm(code,0x92f5,0x3e);buffer_base=op(code,0x92f8,0x11)
    windows=[]
    for addr,pc in ((0x92d6,0x92d9),(0x92bc,0x92bf)):
        src=op(code,addr,0x21);target=op(code,pc,0x11)-buffer_base
        windows.append((target,np.array(list(data(src,width*height)),np.uint8).reshape(height,width),msx_source(15,src,width*height)))
    edges=[imm(code,0x92e6,0x0e),imm(code,0x92e0,0x0e)]
    duration=[imm(code,0x92e4,6)+1,imm(code,0x92de,6)+1];hold=op(code,0x90af,0x21)
    stride_ram=width+imm(code,0x92cb,0x3e);assert stride_ram==stride
    matrix=[]
    # A fonte tem efetivamente 32 registros Y,X e um ponto no canto do sprite 0. As cores circulam em quatro fases.
    sat=op(code,0x933d,0x21);num=imm(code,0x9340,6);pointsrc=op(code,0x9334,0x11);spat=code.w(pointsrc)
    V.rachas(travel,code,pointsrc+2,spat);bitmap=bytes(travel[spat:spat+32]);assert bitmap==b"\x80"+bytes(31)
    coords=[(code(sat+2*j+1), (code(sat+2*j)+1)&255) for j in range(num)]
    inks=op(code,0x931e,0x11);inks=list(data(inks,imm(code,0x931c,0xe6)+1))
    step=imm(code,0x9329,0xd6)
    assert op(code,0x87e9,0x21)==0x3b00 and op(code,0x87ec,0x11)==op(code,0x933a,0x11)
    visible=[i for i,(x,y) in enumerate(coords) if sum((y-prev_y)%256<16 for _,prev_y in coords[:i])<4]
    def stars(img,t):
        z=img.copy();pix=z.load()
        for i in visible:
            xx,yy=coords[i]
            if yy<z.height:pix[(xx-step*t)&255,yy]=tuple(palette[inks[t%len(inks)]])
        return z
    points=b.add("efeitos","final-estrelas-programa","Final · 32 estrelas",{"initial_x_y":coords,"sprite_size":16,"scanline_limit":4,"visible_star_indices":visible,"colours":inks,"horizontal_pixels_per_update":-step,"pattern_hex":bitmap.hex()},
                 {"initial_sat":ref(sat,2*num),"sat_transfer":ref(0x87e9,12),"cycle":ref(0x9316,30),"data":ref(pointsrc,7),"colours":ref(op(code,0x931e,0x11),len(inks))},role="scene.salamander.stars")
    for label,choices in (("primeira",[0]),("segunda",[1]),("duas",[0,1])):
        sheet=np.zeros((24,stride),np.uint8)
        for idx in choices:
            target,rect,_=windows[idx];y,x=divmod(target,stride);sheet[y:y+height,x:x+width]=rect
        digests=rom.ranges();backgrounds=[];fingerprints=[]
        for offset in range(edges[-1]+1):
            names=np.zeros((24,32),np.uint8);left=begin-offset
            names[:view_height]=sheet[:view_height,left:left+view_width]
            backgrounds.append(png(travel,names).crop((0,0,256,128)));fingerprints.append(names[:view_height].tobytes().hex())
        source={"windows":[windows[i][2] for i in choices],"loader":digests,"camera":ref(0x92de,46),"screen_copy":ref(0x9647,27)}
        # A imagem mostra a camada de cenário. As estrelas são um programa independente,
        # inclusive durante a pausa no centro. Para a vista composta a fase inicial do contador é zero.
        counts=[duration[0] if j<edges[0] else duration[1] for j in range(len(backgrounds))]
        counts[edges[0]]=duration[0]+hold+duration[1];counts[-1]=duration[1]
        variant=b.add("animacoes","final-janelas-"+label,"Final · rolagem de cenário · "+label,apng(backgrounds,counts),
                      source,extension="png",role="scene.salamander.pilots-scroll",
                      detail={"origin":[0,0],"viewport_by_offset":fingerprints,"ticks_per_offset":counts,"rate_hz":60,
                              "scope":"camada de cenário das primeiras 16 linhas da tela, com a pausa do roteiro"})
        preview=stars(backgrounds[edges[0]],edges[0]*duration[0])
        view=b.add("cenas","final-janelas-"+label,"Final · vista com estrelas · "+label,preview,
                   {**source,"star_program":points["id"]},role="scene.salamander.pilots-star-view",
                   detail={"origin":[0,0],"global_colour_phase_on_entry":0,"offset":edges[0],"star_updates":edges[0]*duration[0]})
        matrix.append({"selector":label,"program":variant["id"],"composite":view["id"]})
    rom.reset();last=mem.copy()
    for a in (0x9251,0x9256,0x925b):window(last,imm(code,a,0x06))
    packet=op(code,0x912f,0x11);p=packet;grid=np.zeros((24,32),np.uint8);base=0x3800
    while True:
        dest=code.w(p)-base;p+=2
        while code(p)<254:grid.reshape(-1)[dest]=code(p);dest+=1;p+=1
        if code(p)==255:break
        p+=1
    card=b.add("cenas","final-the-end","Cartela de encerramento · THE END",png(last,grid),
               {"write_list":ref(packet,p-packet+1),"common_exit":ref(0x9129,21),"font":rom.ranges()},role="screen.salamander.the-end",
               detail={"origin":[0,0],"native_nametable":grid.tolist()})
    return {"reveals":reveals,"scroll_variants":matrix,"star_program":points["id"],"last_card":card["id"]}

