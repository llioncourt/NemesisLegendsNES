"""Verifica as quatro salas finais, as peças, todos os tempos da órbita e os pixels do APNG."""
import struct
import zlib
from bisect import bisect_left
from collections import Counter
import numpy as np
from PIL import Image
from common import ROOT,base,corpus,read,dump
from cartridge_terrain import Layout


def run():
    result={};counts=Counter()
    for row in (r for r in corpus() if r["platform"]=="NES" and r["game"]=="salamander"):
        folder=base(row)/"AssetsROM"/row["id"];raw=(ROOT/row["rom"]).read_bytes();japan=row["region"]=="Japan";start=row["prg_start"]
        items=read(folder/"index-chefe-final.json")["assets"]+read(folder/"index-ondas-finais.json")["assets"];banked=read(folder/"index-bancos.json")["assets"]
        ix={a["id"]:a for a in items+banked};byrole=lambda r:next(x for x in items if x["role"]==r)
        path=byrole("boss.final.serpent-path");pathdata=read(ROOT/path["file"]);movie=byrole("boss.final.serpent-orbit")
        fixed=lambda a:len(raw)-16384+(a&16383)
        bank=raw[fixed(0xe5bf if japan else 0xe6b9)]&7
        def ofs(cpu):return fixed(cpu) if cpu>=0xc000 else start+16384*bank+(cpu&16383)
        def word(p):return int.from_bytes(raw[p:p+2],"little")
        def cpuword(a):return word(ofs(a))
        def byte(a):return raw[ofs(a)]
        def raw_table(cpu,n):return list(raw[ofs(cpu):ofs(cpu)+n])
        cat=0xd269 if japan else 0xd595
        st=lambda actor,n:cpuword(cpuword(cat+2*actor)+2*n)
        body=st(0x65,2);head=cpuword(st(0x65,1)+11);count=byte(st(0x66,3)+1)+1
        lags=raw_table(cpuword(body+8),count-1)
        assert count==pathdata["segment_count"] and lags==[4*n for n in pathdata["lag_in_position_writes"]]
        specs={};bg=next(x for x in banked if x["role"]=="stage.map" and x["group"]=="6")
        pal=np.full(32,15,np.uint8);pal[np.arange(32)%4!=0]=list(raw[bg["source"]["palette_file"]:bg["source"]["palette_file"]+24])
        buf=bytearray(8192)
        for msg in bg["source"]["chr"]["streams"]:
            p=msg["file_offset"];target=word(p);p+=2
            while raw[p]!=255:
                op=raw[p];p+=1
                if op==127:target=word(p);p+=2;continue
                n=(op&127) or 256
                if op&128:chunk=raw[p:p+n];p+=n
                else:chunk=bytes([raw[p]])*n;p+=1
                for i,x in enumerate(chunk):
                    if target+i<8192:buf[target+i]=x
                target+=n
            assert p+1==msg["file_offset"]+msg["length"]
        from graphics import palette_nes
        rgb=palette_nes()
        def hw(t,x,y):
            q=16*t+y
            return ((buf[q]>>(7-x))&1)|(((buf[q+8]>>(7-x))&1)<<1)
        for a in (a for a in items if a["role"] in ("boss.final.serpent-part","boss.final.serpent-shot","enemy.final-wave.pose")):
            d=a["details"];rec=d["record"];flag=d.get("actor_attribute",d.get("attribute",0))
            ptr=ix[a["source"]["record_asset"]]["source"]["file_offset"]
            if rec<128:parts=[(-8,raw[ptr],raw[ptr+1],-8),(-8,raw[ptr+2],raw[ptr+3],0)];simple=True
            elif (raw[ptr]==253 if japan else raw[ptr]>=128):
                parts=[(-8,raw[ptr+1],raw[ptr+2],-4)];simple=True
            else:
                marker=raw[ptr];mirror=japan and marker in (254,255);first=ptr+1+int(mirror)
                size=raw[first-1];parts=[];signed=lambda x:(x+128)%256-128
                for k in range(size):
                    y,t,attr,x=raw[first+4*k:first+4*k+4]
                    parts.append((-16-signed(y) if mirror else signed(y),t,attr^(128 if mirror else 0),signed(x)))
                simple=False
            left=min(x for _,_,_,x in parts);top=min(y for y,_,_,_ in parts)
            pic=np.zeros((max(y for y,_,_,_ in parts)-top+16,max(x for _,_,_,x in parts)-left+8),np.uint8)
            for y,t,f,x in reversed(parts):
                flags=f|flag if simple or flag==0 else (f&252)|(((f&3)^1) if flag&8 else flag&3)
                for i in range(16):
                    sy=15-i if flags&128 else i
                    for j in range(8):
                        ink=hw(256*(t&1)+(t&254)+sy//8,7-j if flags&64 else j,sy%8)
                        if ink:pic[y-top+i,x-left+j]=1+pal[16+4*(flags&3)+ink]
            expected=np.zeros((*pic.shape,4),np.uint8);visible=pic!=0;expected[visible,:3]=rgb[pic[visible]-1];expected[visible,3]=255
            with Image.open(ROOT/a["file"]) as image:assert np.array_equal(expected,np.asarray(image.convert("RGBA"))),a["id"]
            specs[rec,flag]=(left,top,pic);counts["sprite_images_checked"]+=1
        schedule=read(ROOT/byrole("enemy.final-wave.schedule")["file"]);wave=cpuword((0xc065 if japan else 0xc2ad)+10)
        wavepos=lambda a:start+65536+(a&16383)
        stage_num=(word(wavepos(wave))-wave)//2
        canonical=[]
        for pg in range(stage_num):
            q=wavepos(word(wavepos(wave+pg*2)))
            while raw[q]!=255:
                header=raw[q+1];n=1+(header>>6);tid=header&63
                for k in range(n):
                    m=q+2+k*2;canonical.append((pg,m,tid+64 if tid else 0,raw[q],raw[m],raw[m+1]))
                q+=2+2*n
        assert canonical==[(e["page"],e["member_file"],e["actor"],e["trigger"],e["cross"],e["flag"]) for e in schedule["entries"]]
        all_ids={a["id"] for f in folder.glob("index-*.json") for a in read(f)["assets"]}
        def check_links(value):
            if isinstance(value,dict):
                for v in value.values():check_links(v)
            elif isinstance(value,list):
                for v in value:check_links(v)
            elif isinstance(value,str) and value.startswith(row["id"]+"/"):assert value in all_ids
        check_links(schedule)
        counts["final_wave_placements_checked"]+=len(canonical)
        assert set(schedule["actors"])=={f"{t:02x}" for p,m,t,tr,c,f in canonical}
        for e in schedule["entries"]:
            actor=e["actor"];f=e["flag"];a=schedule["actors"][f"{actor:02x}"]
            if actor in (0x46,0x47):
                cp=cpuword(st(0x47,3)+1);seq=raw_table(cpuword(cp+27),7)
                assert seq==[ix[k]["details"]["record"] for k in e["drawings"]["poses"]]
                assert [ix[k]["details"]["attribute"] for k in e["drawings"]["poses"]]==[int(bool(f&4))]*7
            elif actor==0x68:
                q=cpuword(st(actor,1)+11)
                selector=a["by_angle_0_to_31"][str(int(bool(f&4)))]
                for h,k in enumerate(selector):
                    base_record=byte(q+(13 if h&16 else 1));u=h%16
                    assert ix[k]["details"]["record"]==base_record+(0 if not u else (u+6)//6)
            elif actor==0x54:
                assert e["drawings"]["also_creates_opposite_wall"]==bool(f&16)
        per_stage=cpuword(0xe255 if japan else 0xe471)
        base_tiles=ofs(cpuword(per_stage+10))
        for a in (a for a in items if a["role"]=="stage.final-wall.patch"):
            d=a["details"];ink=d["attribute"];s=d["side"];pixels=np.zeros((16,16,3),np.uint8)
            for y in range(16):
                for x in range(16):
                    t=raw[base_tiles+4*s+2*(y//8)+x//8];c=hw(256+t,x%8,y%8)
                    pixels[y,x]=rgb[pal[4*ink+c if c else 0]]
            with Image.open(ROOT/a["file"]) as picture:assert np.array_equal(pixels,np.asarray(picture.convert("RGB")))
            counts["final_wall_patches_checked"]+=1
        layout=Layout(row,5);cores=[a for a in items if a["role"]=="boss.final.arena"];reader=cpuword(st(0x66,5)+1)
        table=cpuword(reader+11)
        for i,a in enumerate(cores):
            order=a["source"]["placement"][0]+1;num=layout.seq[order];grid,attrs,valid=layout.render_page(num);grid=grid.copy()
            p=ofs(cpuword(table+2*i))+1;matches=0
            while raw[p]!=255:
                hi,lo,n=raw[p:p+3];y,x=divmod(hi*256+lo-8192,32)
                for j,ch in enumerate(raw[p+3:p+3+n]):
                    if i==0:assert grid[y,x+j]==ch;matches+=1
                    grid[y,x+j]=ch
                p+=n+3
            if i==0:counts["base_cells_verified"]+=matches
            axy=np.indices((240,256));y,x=axy[0],axy[1]
            key=4096+(grid[y//8,x//8].astype(np.int32)*16)+(y%8);planes=np.frombuffer(buf,np.uint8)
            c=((planes[key]>>(7-x%8))&1)|(((planes[key+8]>>(7-x%8))&1)<<1)
            expected=rgb[pal[np.where(c,4*attrs[y//8,x//8]+c,0)]&63]
            with Image.open(ROOT/a["file"]) as im:assert np.array_equal(expected,np.asarray(im.convert("RGB")))
            counts["arena_states_checked"]+=1
        # Forma fechada das três contagens, à parte da transcrição iterativa usada para construir o arquivo.
        offs=0x20f if japan else 0
        b0=raw_table(cpuword(0xb21a+offs),64);s2=raw_table(cpuword(0xb23b+offs),64);c2=raw_table(cpuword(0xb240+offs),64)
        if japan:
            num=4;assert cpuword(0xe78e+2*num)==0x64a0
            amplitude=byte(0xe7be+num);s0=[v*amplitude//256 for v in raw_table(cpuword(0xe805),64)]
            c0=s0[32:]+s0[:32]
        else:s0,c0=[raw_table(cpuword(a),64) for a in (0xb267,0xb26c)]
        frames=pathdata["frames"];period=pathdata["period_ticks"]
        assert len(frames)==period==5376
        n=period+512;times=np.arange(n,dtype=np.int32)
        A=np.where(times<2,0,(times-2)//2+1)%128;B=np.where(times<255,0,(times-255)//3+1)%128;C=-np.where(times<255,0,(times-255)//21+1)%128
        def sign(x,neg):return np.where(neg,-x,x)
        def arr(l,angle):return np.asarray(l,dtype=np.int32)[angle%64]
        middle=lambda angle:(angle>=32)&(angle<96)
        P=arr(s0,A)*arr(b0,B)//256;U=arr(c0,A)*arr(s2,C)//256;V=arr(c0,A)*arr(c2,C)//256
        x=128+sign(P*arr(s2,C)//256,~((C>=64)^(A>=64)^middle(B)))+sign(V,middle(C)^middle(A))
        y=80+sign(P*arr(c2,C)//256,middle(C)^(A>=64)^middle(B))+sign(U,(C>=64)^middle(A))
        back=((A>=64)^(B>=64)).astype(np.int32)
        hist=np.flatnonzero((times==0)|((times>=2)&((times-2)%2==0))|((times>=255)&((times-255)%3==0))|((times>=255)&((times-255)%21==0))).tolist()
        model=np.asarray(frames,dtype=np.int32)
        rec0=np.array(raw_table(cpuword(head+46),2));ink=np.array([byte(0xb2eb+offs),byte(0xb2ef+offs)])
        headrec=rec0[back]+((A+C+byte(head+15))%128)//16
        assert np.array_equal(model[:,0,:],np.stack((x,y,headrec,ink[back]),axis=1)[512:])
        for part,lag in enumerate(lags,1):
            q=np.asarray([hist[bisect_left(hist,i)-1-lag//4] for i in range(512,n)])
            records=byte(body+42)+back[q]+2*int(part==len(lags))
            assert np.array_equal(model[:,part,:],np.stack((x[q],y[q],records,ink[back[q]]),axis=1))
        counts["native_orbit_ticks_checked"]+=period;counts["segment_positions_checked"]+=count*period
        # Descomprime inclusive os retângulos transparentes de cada quadro físico e compara com a montagem das peças.
        image=np.zeros((240,256),np.uint8);blob=(ROOT/movie["file"]).read_bytes();p=8;t=0;images=0
        while p<len(blob):
            size=int.from_bytes(blob[p:p+4],"big");tag=blob[p+4:p+8];v=blob[p+8:p+8+size];p+=size+12
            if tag==b"fcTL":
                _,w,h,l,u,nt,den,disposal,blend=struct.unpack(">5I2H2B",v);assert not (disposal or blend) and den==pathdata["ticks_per_second"]
            if tag in (b"IDAT",b"fdAT"):
                scan=np.frombuffer(zlib.decompress(v[4:] if tag==b"fdAT" else v),np.uint8).reshape(h,1+w)
                assert not scan[:,0].any();image[u:u+h,l:l+w]=scan[:,1:]
                for frame in frames[t:t+nt]:
                    native=np.zeros_like(image)
                    for px,py,rec,flag in reversed(frame):
                        l0,t0,spr=specs[rec,flag];l0+=px;t0+=py
                        x0=max(0,-l0);y0=max(0,-t0);x1=min(spr.shape[1],256-l0);y1=min(spr.shape[0],240-t0)
                        if x0>=x1 or y0>=y1:continue
                        s=spr[y0:y1,x0:x1];np.copyto(native[t0+y0:t0+y1,l0+x0:l0+x1],s,where=s!=0)
                    assert np.array_equal(native,image),[row["name"],t]
                t+=nt;images+=1
        assert t==period;counts["orbit_apng_frames_checked"]+=images
        result[row["id"]]={"segment_count":count,"period_ticks":period,"apng_frames":images,"room_page":cores[0]["source"]["map_page"]}
    dump(ROOT/"Comparacao/verificacao-chefe-final-salamander.json",{"by_rom":result,"checks":dict(counts)})
    print("Salamander, chefe final",dict(counts),flush=True)
if __name__=="__main__":run()

