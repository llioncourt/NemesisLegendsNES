"""Gradius CNROM. Recompõe o palco, as telas e as peças OAM a partir da PRG e da CHR."""
import numpy as np
from asset_rom import *
from classic_screens import ALPHA,STRIPS,TEXT_PACKETS,packet_bytes,screen_data,word
from graphics import nes_nt,palette_nes,tiles_nes
from nes_maps import once,unpack


def compose(parts,bank,pal,master):
    y0=min(dy for dy,t,a,x in parts)
    x0=min(x for dy,t,a,x in parts)
    w=max(x+8 for dy,t,a,x in parts)-x0
    h=max(dy+16 for dy,t,a,x in parts)-y0
    img=Image.new("RGBA",(w,h))
    for dy,t,attr,x in reversed(parts):
        i=(t&1)*256+(t&254)
        pix=np.vstack((bank[i],bank[i+1]))
        if attr&64:pix=pix[:,::-1]
        if attr&128:pix=pix[::-1]
        colors=master[pal[((attr&3)*4)+pix]&63]
        rgba=np.dstack((colors,((pix!=0)*255).astype(np.uint8)))
        img.alpha_composite(Image.fromarray(rgba),(x-x0,dy-y0))
    return img


def run(r):
    b=AssetBook(r,"cnrom")
    start,cstart=r["prg_start"],r["chr_start"]
    prg=b.raw[start:start+r["prg_size"]]
    chrdata=b.raw[cstart:cstart+r["chr_size"]]
    master=palette_nes()
    p=lambda a:word(prg,a)
    at=lambda a:prg[a-0x8000]
    off=lambda a:start+a-0x8000
    entry=once(prg,bytes.fromhex("859a0aaabd"));tab=p(entry+5)
    packets=[(p(tab+j*2),packet_bytes(prg,p(tab+j*2))) for j in range(39)]
    def psource(j):
        a,raw=packets[j]
        return {"table_offset":off(tab+2*j),"file_offset":off(a),"length":len(raw)}
    for j,(a,raw) in enumerate(packets):
        if j in TEXT_PACKETS or j in STRIPS:
            mode=TEXT_PACKETS.get(j,"equipamento")
            ids=raw[:-1].split(b"\xfd")[0]
            if j not in STRIPS or j==15:ids=ids[2:]
            alpha=dict(ALPHA)
            if r["region"]!="Japan" and mode!="fim de jogo":alpha[0x34]="P"
            s=STRIPS[j] if j in STRIPS else "".join(alpha.get(v,f"[{v:02X}]") for v in ids).strip()
            if s:
                b.add("textos",f"pacote-{j:02d}",s,s,psource(j),role="text.label",detail={"glyphs":list(ids),"context":mode})
    banks=[tiles_nes(chrdata[i:i+8192]) for i in range(0,len(chrdata),8192)]
    stagepc=once(prg,bytes.fromhex("852da509"))-5
    assert at(stagepc)==0xa4 and at(stagepc+2)==0xb9
    stab=p(stagepc+3)
    latchpc=once(prg,bytes.fromhex("a42db9"))
    latch=p(latchpc+3)
    pp=np.frombuffer(packets[7][1][2:18],np.uint8)
    assert len(pp)==16
    dispatcher=once(prg,bytes.fromhex("0ab00aa8"))
    code=prg[dispatcher-0x8000:dispatcher-0x8000+32]
    lo,hi=[p(dispatcher+i+1) for i in range(30) if code[i]==0xbe]
    first=min(p(hi+i) for i in range(0,72,2) if hi<p(hi+i)<hi+256)
    weapon=once(prg,bytes.fromhex("a644bd"));assert [at(weapon+i) for i in (5,10,15)]==[0x85]*3
    port_a,port_b=p(weapon+3),p(weapon+13)
    arms={}
    for item,table,mode,name in (("shot",port_a,0,"Tiro frontal"),("laser",port_a,1,"Laser"),("double",port_b,2,"Double · disparo diagonal")):
        arms[at(table+mode)]=(item,name,off(table+mode))
    for k in range(128+(first-hi)//2):
        ptr=(hi if k>=128 else lo)+2*(k&127)
        addr=p(ptr)
        if addr<0x8000 or not at(addr):continue
        n=at(addr)
        raw=prg[addr-0x8000+1:addr-0x8000+1+n*4]
        assert len(raw)==4*n
        parts=[(signed(y),t,a,signed(x)) for y,t,a,x in zip(*[iter(raw)]*4)]
        cat="naves" if 1<=k<=3 else "satelites" if k in (4,5) else "tiros" if k in (6,7,8,10,0x24) else "metasprites"
        role={"naves":"player.ship","satelites":"player.option","tiros":"player.projectile"}.get(cat,"")
        label={1:"Nave",2:"Nave",3:"Nave",4:"Option",5:"Option",6:"Disparo",7:"Disparo",8:"Míssil",10:"Míssil",0x24:"Disparo"}.get(k,"Metasprite")
        if k in arms:role="player."+arms[k][0];label=arms[k][1]
        variants={}
        for bank,tiles in enumerate(banks):
            image=compose(parts,tiles,pp,master)
            key=(image.size,image.tobytes())
            if key not in variants:variants[key]=[image,[]]
            variants[key][1].append(bank)
        for image,bankids in variants.values():
            src={"table_offset":off(ptr),"file_offset":off(addr),"length":1+n*4,
                 "palette":psource(7),"chr_tile_offsets_by_bank":{str(j):[cstart+j*8192+16*((t&1)*256+(t&254)) for dy,t,a,x in parts] for j in bankids}}
            if k in arms:src["player_weapon_table_file"]=arms[k][2]
            b.add(cat,f"ficha-{k:02x}-chr-{bankids[0]}",f"{label} 0x{k:02X}",image,src,
                  role=role,group=f"registro-{k:02x}",detail={"record":k,"banks":bankids,"parts_y_tile_attr_x":parts,"context":"paleta-base de jogo (pacote 7); banco(s) indicados"})
    v=bytearray(0x4000)
    screen_tab=p(once(prg,bytes.fromhex("a202d002a200bd"))+7)
    for j in (0,1):
        table=p(screen_tab+j*2)
        chunks=[];body=bytearray()
        for z in range(6):
            a=p(table+z*2)
            data,count=screen_data(prg,a);body.extend(data)
            chunks.append([off(a),count])
        bank=at(latch+(3 if j else at(stab)))&3
        v[:8192]=chrdata[bank*8192:(bank+1)*8192]
        v[0x2000:0x2000+len(body)]=body
        palette=packets[6 if j else 30][1][2:34]
        assert len(palette)==32
        v[0x3f00:0x3f20]=palette
        b.add("telas","titulo" if j else "entrada","Título · fundo" if j else "Entrada · fundo",
              Image.fromarray(nes_nt(v,{},master,0)),{"RLE":chunks,"chr_offset":cstart+bank*8192,"palette":psource(6 if j else 30)},
              role="screen.title" if j else "screen.intro",detail={"layers":"fundo, anterior aos letreiros e sprites"})
        if j:
            full=bytearray(v);refs=[]
            for req in (4,3,2,1):
                pkt=packets[req][1];dst=int.from_bytes(pkt[:2],"big")
                full[dst:dst+len(pkt)-3]=pkt[2:-1];refs.append(psource(req))
            if r["region"]=="Japan":
                instr=once(prg,bytes.fromhex("8de107a9008500"))
                assert at(instr-2)==0xa9
                val=at(instr-1);digits=bytes(0x30+n for n in (0,0,val>>4,val&15,0,0,0))
                pkt=packets[29][1];dst=int.from_bytes(pkt[:2],"big");content=pkt[2:-1]+digits
                full[dst:dst+len(content)]=content;refs.extend([psource(29),{"reset_bcd_offset":off(instr-1)}])
            b.add("telas","titulo-com-menu","Título · menu e letreiros de abertura",Image.fromarray(nes_nt(full,{},master,0)),
                  {"RLE":chunks,"chr_offset":cstart+bank*8192,"palette":psource(6),"overlays":refs},role="screen.title",
                  detail={"state":"abertura com o placar inicial na edição japonesa"})
    lens=once(prg,bytes.fromhex("0e0e0e0e0d0c0d"));th=once(prg,bytes.fromhex("4041404040424040"))
    ft=once(prg,bytes.fromhex("00003adc40ddbb00000000edeee3ebe5"));fill=prg[ft-0x8000:ft-0x8000+16]
    tabs=[th+8+16*i for i in range(4)]
    yy,xx=np.indices((4,4))
    for s in range(7):
        order=p(tabs[0]+s*2);width=at(lens+s)
        ids=np.zeros((28,width*32),np.uint8);att=np.zeros_like(ids)
        sources={}
        for page in range(width):
            sc=at(order+page);eff=s
            if s and not sc:eff,sc=0,0
            elif s:sc-=1
            layout=p(tabs[1]+2*eff)+56*sc
            blocks=p(tabs[2]+2*eff);colors=p(tabs[3]+2*eff)
            for j in range(56):
                t=at(layout+j);a=p(blocks+2*t);y,x=(j//8)*4,(j%8)*4+page*32
                ids[y:y+4,x:x+4]=np.array(unpack(prg,a,fill)).reshape(4,4)
                att[y:y+4,x:x+4]=(at(colors+t)>>(4*(yy//2)+2*(xx//2)))&3
                sources[f"{eff}:{t}"]=[off(a),off(colors+t)]
        bank=at(latch+at(stab+s))&3
        pal=np.frombuffer(packets[16][1][2:10]+packets[8+s][1][:8],np.uint8)
        pix=banks[bank][ids];indices=np.where(pix==0,pal[0],pal[att.astype(int)[:,:,None,None]*4+pix])
        pic=Image.fromarray(master[indices&63].transpose(0,2,1,3,4).reshape(224,width*256,3))
        src={"order_file":off(order),"pages":width,"bank_table":off(stab+s),"chr_bank":bank,"chr_file":cstart+8192*bank,
             "palettes":[psource(16),psource(8+s)],"metatile_sources":sources}
        b.add("cenarios",f"fase-{s+1}",f"Cenário · fase {s+1}",pic,src,role="stage.map",group=str(s+1))
        b.add("mapas",f"fase-{s+1}",f"Mapa de tiles · fase {s+1}",{"tiles":ids.tolist(),"attributes":att.tolist()},src,group=str(s+1))
    b.finish()

if __name__=="__main__":
    import sys
    for r in corpus():
        if len(sys.argv)>1 and sys.argv[1] not in r["id"]:continue
        if r["platform"]=="NES" and r["game"]=="gradius":run(r)

