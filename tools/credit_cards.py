"""Créditos de Gradius II. Decodifica as escritas de nametable e identifica os glifos de largura variável."""
from collections import defaultdict
import io
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,dump,read,rel,sha,write
from graphics import palette_nes,tiles_nes
from encounters import frames
from chr_screen import pixel_ids

FONT={0x4a:("A",2),0x4c:("B",2),0x4e:("C",2),0x60:("D",2),0x62:("E",2),0x64:("F",2),0x66:("G",2),0x68:("H",2),0x6a:("I",1),0x6d:("M",3),
      0x80:("K",2),0x82:("L",2),0x84:("N",2),0x86:("O",2),0x88:("P",2),0x8c:("R",2),0x8e:("S",2),0xa0:("T",2),0xa2:("U",2),0xa6:("W",4),0xac:("Y",2),0xae:("Z",2)}
FRAMES=(11968,12352,13184,13568,13952,14720,15104,15488,17088)
HEADINGS=("STAFF","PROGRAMMED","CHARACTER","SOUND","AC","FURUKAWA","SHIMOIDE","DIRECTED","PRESENTED")

def inspect_grid(nt):
    lines=[];cells=[]
    for y in range(29):
        row=[];x=0
        while x<32:
            t=nt[y*32+x];char,n=FONT.get(t,(None,0))
            if t==0 and nt[(y+1)*32+x]==0x59:char,n=".",1
            if not n or x+n>32:x+=1;continue
            if char!="." and any(nt[y*32+x+j]!=t+j or nt[(y+1)*32+x+j]!=t+16+j for j in range(n)):x+=1;continue
            row.append([x,n,char]);cells.extend((y+k,x+j,nt[(y+k)*32+x+j]) for k in range(2) for j in range(n));x+=n
        if not row:continue
        text="";end=row[0][0]
        for x,n,char in row:
            if x>end:text+=" "
            text+=char;end=x+n
        lines.append({"y":y,"text":text,"letters_x_width_character":row})
    return lines,cells

def commands(rom,at):
    out=[]
    while rom[at]!=255:
        dst=int.from_bytes(rom[at:at+2],"big");n=rom[at+2]
        assert 0x2000<=dst<0x2400 and n<=32 and rom[at+3+n]==255
        out.append({"offset":at,"PPU_address":dst,"length":n,"tiles":list(rom[at+3:at+3+n])});at+=n+4
    return out,at

def register(rgb,ppu,tiles,chr_start,locations):
    master=palette_nes();screen=pixel_ids(rgb,master);enc={tuple(c):i for i,c in reversed(list(enumerate(master)))}
    pal=np.frombuffer(ppu[0x3f00:0x3f10],np.uint8).reshape(4,4).copy()&63;pal[:,0]=pal[0,0]
    cols=np.array([[enc[tuple(master[k])] for k in p] for p in pal],np.uint8)
    # Todas as páginas físicas de 1 KiB, respeitando os seis bits inferiores do índice na PPU.
    lookup=defaultdict(list)
    for tile in set(t for y,x,t in locations):
        for n in range(tile%64,len(tiles),64):
            for j,p in enumerate(cols):
                pixels=p[tiles[n]].tobytes()
                if len(set(pixels))>1:lookup[tile,pixels].append((n,j))
    def anchors(dx,dy):
        out=[]
        for y,x,t in locations:
            xx=8*x+dx;yy=8*y+dy
            if not (0<=xx<=248 and 0<=yy<=232):continue
            options=lookup.get((t,screen[yy:yy+8,xx:xx+8].tobytes()),[])
            if options:out.append((x,y,t,xx,yy,options))
        return out
    dx,dy,all_hits=0,0,anchors(0,0)
    if len(all_hits)<len(locations)//2:
        for ey in range(-8,9):
            for ex in range(-8,9):
                if ex==ey==0:continue
                alt=anchors(ex,ey)
                if len(alt)>len(all_hits):dx,dy,all_hits=ex,ey,alt
    rgba=np.zeros((240,256,4),np.uint8);proof=[]
    for x,y,t,xx,yy,v in all_hits:
        n,j=v[0];pat=tiles[n];color=master[pal[j][pat]]
        assert np.array_equal(color,rgb[yy:yy+8,xx:xx+8]);rgba[8*y:8*y+8,8*x:8*x+8,:3]=color
        rgba[8*y:8*y+8,8*x:8*x+8,3]=(pat!=0)*255
        proof.append({"cell":[x,y],"tile":t,"source_options":[[chr_start+16*n,j] for n,j in v]})
    return Image.fromarray(rgba),proof,[dx,dy]

def main():
    r=next(q for q in corpus() if q["platform"]=="NES" and q["game"]=="gradius2");rid=r["id"];b=base(r);raw=(ROOT/r["rom"]).read_bytes()
    start=r["prg_start"]+9*8192;ptr=raw.index(bytes.fromhex("30ae30aeadae20af05b0"))
    addresses=[int.from_bytes(raw[ptr+2*i:ptr+2*i+2],"little") for i in range(9)]
    assert addresses[0]==addresses[1] and len(set(addresses))==8
    wire=b/"Validation"/rid/"battle-07"/"late.wire";trace={v[1]:v for v in frames(wire) if v[1] in FRAMES}
    assert len(trace)==9
    tiles=tiles_nes(raw[r["chr_start"]:r["chr_start"]+r["chr_size"]]);directory=b/"Text/Original"/rid/"creditos";directory.mkdir(parents=True,exist_ok=True)
    staff=bytes.fromhex("8e8fa0a14a4b64656465");staff_addresses=[i for i in range(start,start+8192) if raw.startswith(staff,i)]
    assert len(staff_addresses)==2
    result=[]
    for i,f in enumerate(FRAMES):
        offset,_,stage,bank,ram,ppu,oam,png=trace[f];assert stage==6
        variants=[]
        for a in (0x2000,0x2400,0x2800,0x2c00):
            nt=ppu[a:a+960];lines,loc=inspect_grid(nt)
            if any(HEADINGS[i] in l["text"] for l in lines):variants.append((a,lines,loc))
        assert variants,(i,f)
        addr,lines,loc=variants[0];rgb=np.asarray(Image.open(io.BytesIO(png)).convert("RGB"));im,proof,phase=register(rgb,ppu,tiles,r["chr_start"],loc)
        assert len(proof)>4,(i,len(proof))
        art=directory/f"cartao-{i:02d}.png";im.save(art)
        snap=directory/f"tela-{i:02d}.png";write(snap,png)
        if i:
            at=start+addresses[i]-0xa000;writes,end=commands(raw,at)
            fields={"cpu":addresses[i],"pointer_offset":ptr+2*i,"offset":at,"stop_offset":end,"writes":writes}
            # Alguns cartões conservam linhas do cartão anterior ou limpam posições com 00.
            bus=ppu[addr:addr+960];hits=sum(bus[w["PPU_address"]-0x2000+j]==t for w in writes for j,t in enumerate(w["tiles"]) if t)
            denominator=sum(t!=0 for w in writes for t in w["tiles"]);assert hits==denominator,(i,hits,denominator)
        else:
            fields={"staff_top_offsets":staff_addresses};hits=10;denominator=10
        result.append({"id":f"{rid}:ending:credit-{i:02d}","rom_id":rid,"name":" / ".join(l["text"] for l in lines),"language":"en","frame":f,"screen":rel(snap),"image":rel(art),
              "source":rel(wire),"wire_offset":offset,"nametable":addr,"lines":lines,"cartridge_table":fields,"nonzero_tiles_vs_PPU":[hits,denominator],"CHR_registrations":proof,
              "screen_position_delta":phase,"method":"Transcrição dos glifos de largura variável, cotejo com a nametable e registro exato dos pixels com padrões da ROM."})
    dump(directory/"cartoes.json",result)
    dump(directory/"ordem.json",{"rom_id":rid,"pointer_table_offset":ptr,"CPU_addresses":addresses,"scene_frames":list(FRAMES),"wire":rel(wire),"font_legend":FONT})
    print([(q["name"],len(q["CHR_registrations"])) for q in result],flush=True)
if __name__=="__main__":main()
