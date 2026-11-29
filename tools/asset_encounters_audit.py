"""Releitura das listas e remontagem independente dos sprites e dos objetos que alteram o cenário."""
from collections import Counter
from functools import lru_cache
import sys
from PIL import Image
import numpy as np
from common import ROOT,corpus,base,read,dump
from cartridge_terrain import Layout
from graphics import palette_nes


def run():
    carts=corpus();evidence={};counts=Counter()
    def same(key,im):
        with Image.open(ROOT/key["file"]) as file:assert file.convert("RGBA").tobytes()==im.tobytes() and file.size==im.size,key["id"]
    def assets(row,section):return read(base(row)/"AssetsROM"/row["id"]/("index-"+section+".json"))["assets"]
    for row in (r for r in carts if r["platform"]=="NES" and r["game"]=="salamander"):
        raw=(ROOT/row["rom"]).read_bytes();jp=row["region"]=="Japan";prg=row["prg_start"]
        def word(pos):return int.from_bytes(raw[pos:pos+2],"little")
        @lru_cache(maxsize=2)
        def graphics(stage):
            src=next(a["source"] for a in assets(row,"bancos") if a["category"]=="mapas" and a["group"]==str(stage))
            ram=bytearray(8192)
            for block in src["chr"]["streams"]:
                q=block["file_offset"];end=q+block["length"]
                dest=word(q);q+=2
                while q<end:
                    control=raw[q];q+=1
                    if control==255:break
                    if control==127:
                        dest=word(q);q+=2
                        continue
                    size=(control&127) or 256
                    if control&128:
                        data=raw[q:q+size];q+=size
                    else:
                        data=bytes([raw[q]])*size;q+=1
                    for i,value in enumerate(data):
                        if dest+i<8192:ram[dest+i]=value
                    dest+=size
                assert q==end and raw[q-1]==255
            pal=[15]*32;p=src["palette_file"];col=iter(raw[p:p+24])
            for i in range(32):
                if i%4:pal[i]=next(col)
            return ram,pal
        # Constrói cada tile através de seus dois planos e aplica flips com a ordem da OAM.
        def hw(ram,pal,banktile,x,y,slot):
            q=16*banktile+y;shift=7-x;v=(ram[q]>>shift&1)+2*(ram[q+8]>>shift&1)
            return v,tuple(rgb[pal[slot*4+v if v else 0]&63])
        rgb=palette_nes()
        relevant=assets(row,"moais-fase-final")+assets(row,"asteroides")
        index={a["id"]:a for a in relevant};banked={a["id"]:a for a in assets(row,"bancos")}
        layout=Layout(row,5);summary=Counter()
        for a in relevant:
            d=a.get("details",{});s=a["source"]
            if a["role"] in ("enemy.moai.mobile","enemy.moai.shot","enemy.asteroid.pose"):
                stage=d.get("stage",6);ram,pal=graphics(stage);r=d["record"];att=d.get("attribute",d.get("actor_attribute"))
                template=banked[s["record_asset"]];p=template["source"]["file_offset"]
                parts=[]
                if r<128:
                    parts=[(-8,raw[p],raw[p+1],-8)]+([(-8,raw[p+2],raw[p+3],0)] if raw[p+2] or jp else [])
                    simple=True
                elif (raw[p]==253 if jp else raw[p]>=128):
                    parts=[(-8,raw[p+1],raw[p+2],-4)];simple=True
                else:
                    flip=jp and raw[p]>253;start=p+1+flip;size=raw[start-1];sgn=lambda v:(v^128)-128
                    for y,t,fl,x in zip(*[iter(raw[start:start+4*size])]*4):
                        yy=sgn(y);parts.append((-16-yy if flip else yy,t,fl^128 if flip else fl,sgn(x)))
                    simple=False
                x0=min(p[3] for p in parts);y0=min(p[0] for p in parts)
                pic=Image.new("RGBA",(max(p[3] for p in parts)-x0+8,max(p[0] for p in parts)-y0+16))
                for y,t,fl,x in reversed(parts):
                    f=(fl|att) if simple or att==0 else (fl&252)|(att&3)
                    for py in range(16):
                        yy=15-py if f&128 else py
                        for px in range(8):
                            xx=7-px if f&64 else px
                            ink,color=hw(ram,pal,256*(t&1)+(t&254)+yy//8,xx,yy%8,4+(f&3))
                            if ink:pic.putpixel((x-x0+px,y-y0+py),(*color,255))
                same(a,pic);summary["sprite_images_from_planes"]+=1
            if a["role"]=="enemy.moai.scenery":
                ram,pal=graphics(6)
                for c in s["contexts"]:
                    z=c["spawn"];p=z["member_file"];assert list(raw[p:p+2])==[z["cross"],z["flag"]]
                    xpos=(z["cross"]-(36 if z["flag"]&1 else 20))//8;ypos=(240-z["trigger"]-36)//8
                    assert [xpos,ypos,xpos+8,ypos+8]==c["tile_box"] and raw[c["order_file"]]==layout.seq[z["page"]+1]
                    top=layout.render_page(raw[c["order_file"]]);grid=top[0][ypos:ypos+8,xpos:xpos+8].copy();attr=top[1][ypos:ypos+8,xpos:xpos+8]
                    q=c["packet"]["file_offset"];start=q;cells=[]
                    while raw[q]!=255:
                        y,x=divmod(raw[q],32);n=raw[q+1];q+=2
                        for k in range(n):
                            tile=raw[q+k];cells.append([x+k,y,tile,q+k])
                            if d["state"]=="fechada":assert grid[y,x+k]==tile
                            grid[y,x+k]=tile
                        q+=n
                    assert c["writes_xy_tile_file"]==cells and q-start+1==c["packet"]["length"]
                    out=Image.new("RGBA",(64,64));pixels=out.load()
                    for y in range(64):
                        for x in range(64):
                            yi,xi=y//8,x//8;_,color=hw(ram,pal,256+int(grid[yi,xi]),x%8,y%8,int(attr[yi,xi]));pixels[x,y]=(*color,255)
                    same(a,out);summary["scenery_states_rebuilt"]+=1
                    if d["state"]=="fechada":summary["mouth_cells_matching_cartridge_map"]+=len(cells)
            if a["role"]=="enemy.moai.mouth-and-ring":
                data=read(ROOT/a["file"]);assert len(data["scenery_and_mobile"])==d["scenery_count"]+d["mobile_count"]
                for z in data["scenery_and_mobile"]:
                    pos=z["member_file"];cmd=z["command_file"];pg=z["page"]
                    assert raw[cmd]==z["trigger"] and list(raw[pos:pos+2])==[z["cross"],z["flag"]]
                    assert raw[z["page_pointer_file"]]+256*raw[z["page_pointer_file"]+1]>=0x8000
                    assert 64+(raw[cmd+1]&63)==z.get("actor",data["scenery_actor"])
                summary["moai_placements"]=len(data["scenery_and_mobile"])
            if a["role"]=="enemy.asteroid.split":
                z=read(ROOT/a["file"]);assert len(z["children"])==2 and len(z["large"])==5 and len(z["small"])==65
                for members,typ in ((z["large"],0x3a),(z["small"],0x3c)):
                    for m in members:
                        p=m["member_file"];assert raw[m["command"]+1]&63==typ and list(raw[p:p+2])==[m["cross"],m["flags"]]
                summary["asteroid_placements"]=len(z["large"])+len(z["small"])
        evidence[row["id"]]=dict(summary);counts.update(summary)
    row=next(r for r in carts if r["platform"]=="MSX" and r["game"]=="salamander");raw=(ROOT/row["rom"]).read_bytes()
    sys.path.insert(0,str(ROOT/"vendor/msx-salamander/tools"));import vram as V,dibuja as D,bloques as B
    assert B.ROM==raw
    src=next(r for r in carts if r["platform"]=="MSX" and r["game"]=="gradius2")
    neighbour=V.ram_del_vecino;V.ram_del_vecino=lambda:neighbour(str(ROOT/src["rom"]))
    sprites=lru_cache(maxsize=7)(V.sprites_de_la_fase);terrain=lru_cache(maxsize=7)(V.de_la_fase)
    result=Counter();book=assets(row,"encontros");idx={a["id"]:a for a in book};allfiles=set()
    for a in book:
        d=a.get("details",{});s=a["source"]
        if a["role"]=="enemy.encounter.schedule":
            z=read(ROOT/a["file"]);t=z["actor"];st=z["stage"]
            for m in z["entries"]:
                p=m["entry_file"];assert raw[p+2]&63==t and raw[p+3]==m["cross"] and raw[p+2]>>6==m["native_flags"]
                assert m["scroll"]==(int.from_bytes(raw[p:p+2],"little")&1023)
                allfiles.add((st,p));result["placed_actors"]+=1
            for act in z["actions"]:assert all(i in idx for i in act["poses"]) and ("animation" not in act or act["animation"] in idx)
        if a["role"]=="enemy.encounter.sprite":
            ptn=sprites(d["stage"]);parts=d["planes_xy_pattern_colour"];x0,y0=d["origin"]
            out=Image.new("RGBA",(max(p[0] for p in parts)-x0+16,max(p[1] for p in parts)-y0+16));pix=out.load()
            for x,y,pattern,col in reversed(parts):
                q=0x1800+8*(pattern&252)
                for yy in range(16):
                    for xx in range(16):
                        if col&15 and ptn[q+yy+(xx//8)*16]&(128>>(xx%8)):pix[x-x0+xx,y-y0+yy]=(*D.PALETA[col&15],255)
            same(a,out);result["sprites_rebuilt"]+=1
        if a["role"]=="enemy.encounter.tile":
            pt=s["shape_pointer"]["file_offset"];pointer=int.from_bytes(raw[pt:pt+2],"little")
            p=14*8192+(pointer&8191);tiles=np.array(s["tiles"]);h,w=tiles.shape
            assert list(raw[p:p+w*h])==tiles.flatten().tolist()
            data=terrain(d["stage"])
            for start in d["initial_screen_rows"]:
                row0=start+s["origin"][1]//8
                out=Image.new("RGBA",(w*8,h*8));pix=out.load()
                for yy in range(h*8):
                    for xx in range(w*8):
                        q=((row0+yy//8)//8%3)*2048+8*int(tiles[yy//8,xx//8])+yy%8
                        c=data[q]>>4 if data[q+8192]&(128>>(xx%8)) else data[q]&15
                        pix[xx,yy]=(*D.PALETA[c],255 if c else 0)
                same(a,out);result["tile_placement_variants_rebuilt"]+=1
    true=set()
    for st in range(1,8):
        for table in (0x85d1,0x85df):
            p=14*8192+((table+2*st)&8191);q=14*8192+(int.from_bytes(raw[p:p+2],"little")&8191)
            while raw[q:q+2]!=bytes([255,255]):true.add((st,q));q+=4
    assert allfiles==true
    evidence[row["id"]]=dict(result);counts.update(result);dump(ROOT/"Comparacao/verificacao-encontros-salamander.json",{"by_rom":evidence,"checks":dict(counts)})
    print("Salamander",dict(counts),flush=True)
if __name__=="__main__":run()

