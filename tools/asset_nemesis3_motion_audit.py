"""Releitura das tabelas, quadros e posições de terreno e torretas no cartucho de Nemesis 3."""
import sys
from collections import Counter
from functools import lru_cache
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,read,dump


def run():
    row=next(r for r in corpus() if r["game"]=="nemesis3")
    folder=base(row)/"AssetsROM"/row["id"];raw=(ROOT/row["rom"]).read_bytes()
    items={a["id"]:a for k in ("cenario-animado","torretas") for a in read(folder/("index-"+k+".json"))["assets"]}
    sys.path.insert(0,str(ROOT/"vendor/msx-nemesis3/tools"));import bloques as B,vram as V,dibuja as D,sprites as S
    assert raw==B.ROM
    def at(bank,cpu):return bank*8192+(cpu&8191)
    def word(p):return raw[p]|(raw[p+1]<<8)
    def cart8(bank,cpu):return raw[at(bank,cpu)]
    def addr(bank,cpu):return word(at(bank,cpu))
    counts=Counter()
    def png_bytes(key):
        with Image.open(ROOT/items[key]["file"]) as im:return im.convert("RGBA").tobytes()
    read_image=lru_cache(maxsize=None)(png_bytes)
    def tile(ram,c,k,colours,opaque):
        out=bytearray(256);q=2048*k+8*c
        for y in range(8):
            shade=ram[q+y];bits=ram[8192+q+y]
            for x in range(8):
                ink=shade>>4 if bits&(128>>x) else shade&15
                p=(8*y+x)*4;out[p:p+4]=bytes([*colours[ink],255 if opaque or ink else 0])
        return np.frombuffer(out,np.uint8).reshape(8,8,4)
    def read_palette(address,colours):
        p=at(16,address)
        while raw[p]!=255:
            i,rb,g=raw[p:p+3];colours[i]=((rb>>4,g,rb&7));p+=3
    def spin(a,frames,ticks):
        with Image.open(ROOT/a["file"]) as im:
            im.seek(0);end=im.info.get("duration",0)
            # Pillow combina quadros consecutivos idênticos na codificação de APNG.
            for j,f in enumerate(frames):
                target=round(j*ticks*1000/60)
                while im.tell()+1<im.n_frames and end<=target:
                    im.seek(im.tell()+1);end+=im.info["duration"]
                assert im.convert("RGBA").tobytes()==f,a["id"]
                counts["animation_steps_checked"]+=1
            assert abs(end-round(len(frames)*ticks*1000/60))<=len(frames),a["id"]
    for st in range(1,12):
        ramps=[None]*16;read_palette(0x67ae,ramps);read_palette(addr(16,0x67dd+st*2),ramps)
        rawpal=next(a for a in items.values() if a["role"]=="stage.palette.schedule" and a["group"]==str(st))
        pd=read(ROOT/rawpal["file"]);assert [list(c) for c in ramps]==pd["initial_rgb333"];counts["stage_palettes_checked"]+=1
        n=cart8(16,0x6d5c+st);assert n==len(pd["cycle_writes"])
        for j,packet in enumerate(pd["cycle_writes"]):
            p=at(16,addr(16,addr(16,0x6cda+2*st)+2*j))
            assert list(raw[p:p+len(packet)*3+1])==[v for i,(r,g,b) in packet for v in (i,16*r+b,g)]+[255]
            counts["palette_switches_checked"]+=1
        palettes={"msx1":D.PALETA,"msx2":[tuple((n*255+3)//7 for n in col) for col in ramps]}
        banks=V.tramos(st)
        for a in (a for a in items.values() if a["role"]=="stage.motion.program" and a["group"]==str(st)):
            doc=read(ROOT/a["file"]);left,right=doc["native_scroll_range"];q=at(7,addr(7,0xb1f5+2*st))
            while word(q+2)<=left:q+=4
            assert word(q+2)==right;program=at(7,word(q));ticks=raw[program]+1
            steps=[]
            for j in range(raw[program+1]):
                p=at(7,word(program+2+2*j));pack=[]
                while raw[p]:
                    c,fl=raw[p:p+2];pack.append([c,fl,list(raw[p+2:p+10])]);p+=10
                steps.append(pack)
            assert steps==[f["writes"] for f in doc["frames"]]
            cols=dict(D.columnas(st))
            affected={(k,c) for frame in steps for c,fl,b in frame for k in range(3) if fl&(4>>k)}
            site_count=0
            for v in doc["variants"]:
                start,end=v["scroll_range"];load=v["graphics_from_scroll"]
                selectors=sorted({c for k,c in affected})
                pos=[(s,y,c) for s in range(start,end) for y,c in enumerate(cols[s]) if (y//8,c) in affected]
                assert {tuple(x) for x in v["map_cells"]}==set(pos)
                site_count+=len(pos)
                if pos:
                    x0=min(s for s,y,c in pos);y0=min(y for s,y,c in pos);assert [x0,y0]==v["origin_tiles"]
                    w=1+max(s-x0 for s,y,c in pos);h=1+max(y-y0 for s,y,c in pos)
                    layout=[(s-x0,y-y0,y//8,c) for s,y,c in pos]
                else:
                    w=len(selectors);h=3
                    layout=[(selectors.index(c),k,k,c) for k,c in sorted(affected)]
                ram=bytearray(dict(banks)[load]);expected=[]
                def apply(packet):
                    for c,fl,b in packet:
                        for k in range(3):
                            if fl&(4>>k):
                                dest=(0 if fl&8 else 8192)+k*2048+8*c
                                ram[dest:dest+8]=b
                for frame in steps:apply(frame)
                for frame in steps:
                    apply(frame)
                    image=np.zeros((8*h,8*w,4),np.uint8)
                    brushes={(k,c):tile(ram,c,k,palettes["msx1"],True) for k,c in affected}
                    for x,y,k,c in layout:image[8*y:8*y+8,8*x:8*x+8]=brushes[k,c]
                    expected.append(image.tobytes())
                spin(items[v["asset"]],expected,ticks)
            assert site_count==doc["tile_occurrences"];counts["native_motion_programs"]+=1;counts["animated_tile_positions"]+=site_count
        sat=S.de_la_fase(st)
        def check_shape(key,num,h,y,scroll,hw):
            a=items[key];assert a["details"]["shape"]==num and a["details"]["rows"]==h
            _,vr=max((s,data) for s,data in banks if s<=scroll)
            ptr=at(8,addr(8,0xbd4c+2*num));pic=np.zeros((h*8,16,4),np.uint8)
            for j in range(2*h):
                r,c=divmod(j,2);pic[8*r:8*r+8,8*c:8*c+8]=tile(vr,raw[ptr+j],(y+r)//8,palettes[hw],False)
            assert pic.tobytes()==read_image(key),key
            counts["turret_poses_at_placements"]+=1
        schedule=next((a for a in items.values() if a["role"]=="enemy.turret.schedule" and a["group"]==str(st)),None)
        p=at(6,addr(6,0x8000+2*(st-1)))
        if schedule is None:
            assert word(p)==65535
            continue
        doc=read(ROOT/schedule["file"]);actor=cart8(1,0x7157+st)
        for m in doc["entries"]:
            s=word(p);f=raw[p+2];y=f&31;side=2*((f>>5)&1)+1-((f>>6)&1)
            assert [s,f,p,y,side,actor]==[m["scroll"],m["flags"],m["file_offset"],m["row"],m["side"],m["actor"]];p+=3
            if actor==47:
                initial=cart8(3,0xb30c+side)
                for hw in palettes:check_shape(m["emerging"][hw],initial,1,y,s,hw)
                if side<2:y-=1
                enlarged=initial if side<2 else (0x37 if initial==0x3c else 0x3a)
                for hw in palettes:check_shape(m["raised"][hw],enlarged,2,y,s,hw)
                assert bool(f&128)==m["immediate_transform"] and ("shell_animation" in m)==(f&128==0)
            first=cart8(2,0x9185+4*st+side)
            for direction in range(3):
                for hw in palettes:
                    check_shape(m["aim"][direction][hw],first+direction,2,y,s,hw)
                    if actor==40:check_shape(m["firing"][direction][hw],first+direction+cart8(2,0x9613),2,y,s,hw)
            counts["placed_turrets_checked"]+=1
        assert word(p)==65535
        def check_sprite(key):
            a=items[key];d=a["details"];k=d["pattern"];col=d["colour"];hw=d["hardware"]
            shape=bytearray(sat[0x1800+8*(k&252):0x1820+8*(k&252)])
            if k==0x58:
                seq=a["source"]["selectors"][-1]["file_offset"];shape[1:4]=raw[seq:seq+3]
            pic=bytearray(1024)
            for y in range(16):
                for x in range(16):
                    if shape[(x//8)*16+y]&(128>>(x&7)):
                        ofs=(y*16+x)*4;pic[ofs:ofs+4]=bytes([*palettes[hw][col],255])
            assert bytes(pic)==read_image(key);counts["projectile_or_shell_patterns_checked"]+=1
        for pk,seqs in (("shot_frames","shots"),("shell_frames","shells")):
            for colour,seq in doc[pk].items():
                for f in seq:
                    for hw,key in f.items():check_sprite(key)
                for hw in palettes:
                    cyclic=items[doc[seqs][colour][hw]]
                    spin(cyclic,[read_image(f[hw]) for f in seq],cyclic["details"]["ticks_per_frame"][0])
    dump(ROOT/"Comparacao/verificacao-nemesis3-cenarios-torretas.json",{"rom":row["id"],"rom_sha256":row["sha256"],"checks":dict(counts)})
    print("Nemesis 3",dict(counts),flush=True)
if __name__=="__main__":run()

