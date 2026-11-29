"""Relê os gráficos e os comandos dos esquadrões por um segundo decodificador."""
import sys
import numpy as np
from PIL import Image
from common import ROOT,corpus,base,read,dump
from graphics import palette_nes

def msx_memory(raw,stage):
    # Mapeamento fixado pela escrita do cartucho em 4232, 4238 e 423D.
    def pos(a):return a-0x4000 if a<0x6000 else a+8192
    def w(a):return int.from_bytes(raw[pos(a):pos(a)+2],"little")
    mem=bytearray(16384)
    def stream(a,to):
        i=pos(a)
        while raw[i]:
            n=raw[i];i+=1
            if n==128:to=int.from_bytes(raw[i:i+2],"little");i+=2;continue
            if n<128:
                run=bytes([raw[i]])*n;i+=1
            else:
                run=raw[i:i+n-128];i+=len(run)
            for v in run:
                mem[to&16383]=v;to+=1
    for table in (0x932d,w(0x92e3+2*stage)):
        i=pos(table)
        while raw[i]:
            flags,a,b,c,d,e=raw[i:i+6]
            for third in range(3):
                if flags&(4>>third):
                    dest=third*2048+c*8
                    stream(a+b*256,0x2000+dest);stream(d+e*256,dest)
            i+=6
    for table,vert in ((0x92fb,False),(0x9313,True)):
        i=pos(w(table+stage*2))
        while raw[i]:
            old,new,f,n=raw[i:i+4];i+=4
            source=next(j for j in range(3) if f&(4>>j))
            for layer in (0,0x2000):
                start=layer+source*2048+8*old
                v=np.frombuffer(bytes(mem[start:start+8*n]),np.uint8).reshape(n,8)
                if vert:v=v[:,::-1]
                elif layer:v=np.packbits(np.unpackbits(v[:,:,None],axis=2)[:,:,::-1],axis=2)[:,:,0]
                for j in range(3):
                    if f&(32>>j):
                        target=layer+2048*j+new*8
                        mem[target:target+8*n]=v.tobytes()
    stream(w(0x424d),0x1800)
    for j in (0,3):
        a=0x42ad+stage*6+j;stream(w(a),0x1800+8*raw[pos(a+2)])
    if stage==raw[pos(0x427e)]:stream(w(0x4285),w(0x4282))
    for j in range(3):
        for tile in (246,247,248):mem[0x2000+j*2048+tile*8]=16
    return mem

def msx_image(cells,y,mem,palette):
    cells=np.asarray(cells,int);h,w=cells.shape
    image=np.empty((h*8,w*8,4),np.uint8)
    for line in range(h*8):
        base_addr=((y+line//8)//8%3)*2048+cells[line//8]*8+(line&7)
        buf=np.frombuffer(mem,np.uint8);p=buf[0x2000+base_addr];c=buf[base_addr]
        for col in range(8):
            idx=np.where(p&(128>>col),c>>4,c&15);image[line,col::8]=palette[idx]
    return image

def check_msx(raw,directory,assets):
    sys.path.insert(0,str(ROOT/"vendor/msx-gradius/tools"));from graficos import PALETA
    pal=np.asarray([(*colour,255 if i else 0) for i,colour in enumerate(PALETA)],np.uint8)
    memory={sid:msx_memory(raw,sid) for sid in range(1,13)}
    def at(bank,a):return bank*8192+(a&8191)
    def obj(v):return int.from_bytes(raw[at(1,v):at(1,v)+2],"little")
    points=0;phases=0
    for a in assets:
        if a["role"] not in ("enemy.squad.pose","enemy.moai.shot"):continue
        d=a["details"]
        for c in d.get("contexts",[{"stage":3,"spawn_y":None}]):
            mem=memory[c["stage"]];pat=d["pattern"]
            if d.get("character_matrix"):
                cells=d["character_matrix"];p=at(5,0x91d1+4*pat)
                assert list(raw[p:p+4])==cells
                expected=msx_image(np.array(cells).reshape(2,2),c["spawn_y"]//8,mem,pal)
            else:
                p=0x1800+8*(pat&252)
                bits=np.unpackbits(np.frombuffer(mem[p:p+32],np.uint8)[:,None],axis=1).reshape(2,16,8).transpose(1,0,2).reshape(16,16)
                expected=np.zeros((16,16,4),np.uint8);expected[bits!=0]=pal[d.get("colour")]
            with Image.open(ROOT/a["file"]) as im:assert np.array_equal(np.asarray(im.convert("RGBA")),expected),a["id"]
            points+=1
    moai=read(directory/"mapas/fase-03-moais.json")
    grid=np.zeros((22,432),int)
    for x in range(432):
        y=raw[at(0,0x478e+x%32)]
        if 1<=y<=22:grid[y-1,x]=246
    for e in moai["objects"]:
        typ=e["type"];idx=(typ-1)*2
        rect=obj(0x6231);dims=at(1,rect+3*idx);h,w,s=raw[dims:dims+3]
        pos=at(1,obj(obj(0x61f8)+2*idx));rect=np.asarray(list(raw[pos:pos+h*w])).reshape(h,w)
        y=e["row"]+(s>>7);x=e["distance"]+(s&127)//8
        if y<22:grid[y:min(22,y+h),x:x+w]=rect[:22-y]
        st=at(1,obj(0x625b)+2*idx);y=e["row"]+raw[st]//8
        pos=at(1,obj(0x626b)+10*raw[st+1])
        if y<22:grid[y,e["distance"]:e["distance"]+10]=list(raw[pos:pos+10])
    assert np.array_equal(grid,moai["tiles"])
    with Image.open(directory/"cenarios/fase-03-moais.png") as im:
        assert np.array_equal(np.asarray(im.convert("RGB")),msx_image(grid,0,memory[3],pal)[:,:,:3])
    for a in assets:
        if a["role"]!="enemy.squad.schedule":continue
        m=read(ROOT/a["file"]);phases+=1
        for wall in m["wall_groups"].get("triggers",[]):
            p=wall["file"];n=int.from_bytes(raw[p:p+2],"little");assert wall["distance"]==(n&32767)
            assert all(pt[0]==(64 if n>>15 else 192) for pt in wall["xy"])
        for e in m["script"]:
            p=e["file"];n=int.from_bytes(raw[p:p+2],"little");assert [n&511,(n>>9)&3,n>>8&248]==[e["distance"],e["variant"],e["xy"][1]]
    return dict(poses_and_stage_banks_checked=points,schedules_checked=phases,moai_panorama_pixels_checked=432*22*64,statues=44)

def check_nes(row,raw,folder,assets):
    palette=np.asarray(palette_nes(),np.uint8);nwaves=nmembers=checks=0
    for a in assets:
        d=a.get("details",{});s=a["source"]
        if a["role"]=="enemy.squad.schedule":
            m=read(ROOT/a["file"]);count=0
            for e in m["waves"]:
                p=e["wave_file"];chunk=e["chunk_pointer_file"];cmd=raw[p+1]
                assert bytes(e["bytes"])==raw[p:p+(5 if cmd>=240 else 2)]
                assert p>=row["prg_start"]+int.from_bytes(raw[chunk:chunk+2],"little")-32768
                if 128<=cmd<240:
                    ptr=s["formation_descriptors_file"]+4*(cmd&63);assert ptr==e["descriptor_file"]
                    anim,actor,_,_=raw[ptr:ptr+4];assert (e["actor"],e["animation"])==(actor,anim)
                    q=e["formation_file"];step=e["spacing_file"]
                    n=raw[q]&15;x=raw[q]&240;y0=raw[q+1];dy=raw[step+1];att=3*(raw[step+2]&1)
                    assert e["members"]==[{"xy":[x,(y0+(i+1)*dy)&255],"attribute":att} for i in range(n)]
                elif cmd<128:
                    ptr=s["individual_descriptors_file"]+3*cmd
                    motion,values,y=raw[ptr:ptr+3];v=(motion-160)&255
                    assert e["actor"]==(v if v<48 else (v-48)%256)
                    assert e["members"]==[{"xy":[240 if v<48 else 16,y],"attribute":3*(values&1)}]
                else:
                    assert e["actor"]==(150 if m["stage"]==3 else raw[p+3])
                count+=len(e["members"])
            nwaves+=len(m["waves"]);nmembers+=count
            assert count==m["count_requested_members"]
        if a["role"] not in ("enemy.squad.pose","enemy.moai.shot"):continue
        native=s.get("native_record",s.get("record"));rp=native["file_offset"]
        parts=np.frombuffer(raw[rp+1:rp+1+4*raw[rp]],np.uint8).astype(int).reshape(-1,4)
        parts[:,[0,3]]=(parts[:,[0,3]]+128)%256-128
        parts[:,2]|=d.get("attribute",0)
        assert parts.tolist()==d["parts_y_tile_attr_x"]
        y0,x0=parts[:,0].min(),parts[:,3].min()
        h,w=int(parts[:,0].max()-y0+16),int(parts[:,3].max()-x0+8)
        p=native["palette"]["file_offset"];lut=raw[p+2:p+18]
        banks={e["chr_bank"] for e in d.get("contexts",[])}
        if not banks:banks={(s["stage_chr_file"]-row["chr_start"])//8192}
        for bank in banks:
            im=np.zeros((h,w,4),np.uint8)
            for y,t,f,x in parts[::-1]:
                start=row["chr_start"]+bank*8192+16*((t%2)*256+(t&254))
                for yy in range(16):
                    sy=15-yy if f&128 else yy;idx=start+16*(sy//8)+sy%8
                    for xx in range(8):
                        bit=xx if f&64 else 7-xx
                        val=((raw[idx]>>bit)&1)+2*((raw[idx+8]>>bit)&1)
                        if val:im[y-y0+yy,x-x0+xx]=[*palette[lut[4*(f&3)+val]&63],255]
            with Image.open(ROOT/a["file"]) as got:assert np.array_equal(im,np.asarray(got.convert("RGBA"))),a["id"]
            checks+=1
    return dict(commands_checked=nwaves,requested_members_checked=nmembers,poses_and_chr_banks_checked=checks)

def run():
    report={};all_assets={}
    for r in corpus():
        if r["game"]!="gradius":continue
        folder=base(r)/"AssetsROM"/r["id"];raw=(ROOT/r["rom"]).read_bytes()
        assets=[a for fn in ("index-esquadroes.json","index-tiros-moais.json") for a in read(folder/fn)["assets"]]
        all_assets.update((a["id"],a) for a in assets)
        checks=check_msx(raw,folder,assets) if r["platform"]=="MSX" else check_nes(r,raw,folder,assets)
        for a in assets:
            if a["role"]!="enemy.squad.animation":continue
            d=a["details"];ids=d["frames"]
            tick=d.get("ticks_per_frame");ticks=([tick]*len(ids)) if tick is not None else d["ticks"]
            pictures=[]
            for k in ids:
                with Image.open(ROOT/all_assets[k]["file"]) as im:pictures.append(im.convert("RGBA").tobytes())
            with Image.open(ROOT/a["file"]) as im:
                total=0
                # Alguns ciclos repetem a mesma imagem em épocas consecutivas.
                rendered=[];run_lengths=[]
                for p,t in zip(pictures,ticks):
                    if rendered and rendered[-1]==p:run_lengths[-1]+=t
                    else:rendered.append(p);run_lengths.append(t)
                assert im.n_frames==len(rendered)
                for k,pixels in enumerate(rendered):
                    im.seek(k);assert im.convert("RGBA").tobytes()==pixels,(a["id"],k)
                    total+=im.info["duration"]
                assert abs(total-round(sum(ticks)*1000/d["reference_hz"]))<=1,a["id"]
            checks["animation_frames_checked"]=checks.get("animation_frames_checked",0)+len(ids)
        report[r["id"]]=checks
    pairs=0
    for m in read(ROOT/"Comparacao/assets-em-comum.json"):
        groups=m["detail"].get("matched_native_shapes")
        if groups is None:continue
        for g in groups:
            for nes in g["NES"]:
                def ink(k):
                    with Image.open(ROOT/all_assets[k]["file"]) as im:
                        alpha=im.convert("RGBA").getchannel("A")
                        if alpha.getextrema()[0]==255:alpha=im.convert("L").point(lambda x:255 if x else 0)
                        return alpha.crop(alpha.getbbox())
                left=ink(g["MSX_asset"]);right=ink(nes["NES_asset"])
                assert left.size==right.size and left.tobytes()==right.tobytes() and left.histogram()[255]==nes["ink_pixels"]
                pairs+=1
    dump(ROOT/"Comparacao/verificacao-esquadroes.json",{"roms":report,"cross_platform_frame_pairs_checked":pairs})
    print("Verificação dos esquadrões",len(report),"cartuchos",pairs,"pares de quadros",flush=True)

if __name__=="__main__":run()

