"""Auditoria independente dos mapas. Executa o código original 6502 e reabre PPU, PNG e matrizes."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
import struct
import numpy as np
from PIL import Image
from py65.devices.mpu6502 import MPU
from common import ROOT,base,dump,rel,read,sha
from stream import views
from terrain_trace import dest,rows,stages

def grid(path):return json.loads(gzip.decompress(path.read_bytes()))
def poke(mem,addr,val):struct.pack_into("<H",mem,addr,val)
def peek(mem,addr):return struct.unpack_from("<H",mem,addr)[0]
def call(m,pc,a=0,y=0):
    m.sp=0xff;m.stPushWord(0x07ef);m.pc=pc;m.a=a;m.y=y;m.x=0;m.p=0x20
    for _ in range(300000):
        if m.pc==0x07f0:return
        m.step()
    raise ValueError(f"Rotina {pc:04X} sem retorno, PC={m.pc:04X}")

def load_native(r,s,j):
    raw=(ROOT/r["rom"]).read_bytes();prg=raw[r["prg_start"]:r["prg_start"]+r["prg_size"]]
    bank=j["bank_8k_at_8000"];memory=bytearray(65536);memory[0x8000:0xc000]=prg[bank*8192:bank*8192+16384];memory[0xc000:]=prg[-16384:]
    cpu=MPU(memory=memory);g2=r["game"]=="gradius2";jp=not g2 and r["region"]=="Japan"
    memory[0x63 if g2 else 0x30]=s
    if g2:
        call(cpu,0xf282)
        assert [peek(memory,addr) for addr in (0x32,0x34,0x3c4,0x36)]==j["stage_pointers_cpu"]
    if jp:
        call(cpu,0xf7b2)
        expected=bytes(x for block in j["metatile_dictionary"] for x in block)
        assert memory[0x6800:0x6800+len(expected)]==expected
    return cpu,g2,jp

def hardware_check(r,s,j,sections):
    g2=r["game"]=="gradius2";jp=not g2 and r["region"]=="Japan"
    pageaddr=0x78 if g2 else 0x4b if jp else 0x4a
    d=base(r)/"Validation"/r["id"]/f"continuous-{s:02d}"
    tested=set();entries=[];matched=0
    order=j["page_order"];height=j["page_size_tiles"][1];vertical=j["axis"]=="Y-"
    for offset,f,_,_,stage,_,ram,ppu,_ in views(d):
        if stage!=s or f<768 or f%192:continue
        page=ram[pageaddr]
        tables=[np.frombuffer(ppu[0x2000+n*1024:0x2000+n*1024+960],np.uint8).reshape(30,32) for n in range(4)]
        attr=[np.frombuffer(ppu[0x23c0+n*1024:0x2400+n*1024],np.uint8).reshape(8,8) for n in range(4)]
        choices=range(max(0,page-2),min(len(order),page+2))
        for index in choices:
            tiles,pal,valid=sections[index]
            for plane in range((height+29)//30):
                ids=tiles[plane*30:(plane+1)*30];aa=pal[plane*30:(plane+1)*30];mk=valid[plane*30:(plane+1)*30]
                offset_y=0 if g2 or vertical else 5
                # Compara 4x4 na mesma posição de escrita do mapa circular, evitando o HUD.
                for y in range((-offset_y)%4,len(ids)-3,4):
                    v=y+offset_y
                    if v+4>30:continue
                    ref=ids[y:y+4].reshape(4,8,4).transpose(1,0,2)
                    color=aa[y:y+4].reshape(4,8,4).transpose(1,0,2)
                    varied=(np.sort(ref.reshape(8,16),axis=1)[:,1:]!=np.sort(ref.reshape(8,16),axis=1)[:,:-1]).sum(axis=1)>=2
                    eligible=varied & (mk[y:y+4].reshape(4,8,4).min(axis=(0,2))!=0)
                    if not eligible.any():continue
                    for nt,tbl in enumerate(tables):
                        actual=tbl[v:v+4].reshape(4,8,4).transpose(1,0,2)
                        okay=eligible & (ref==actual).all(axis=(1,2))
                        if not okay.any():continue
                        shift=np.array([[0,2],[4,6]]);palbits=(attr[nt][v//4].astype(int)[:,None,None]>>shift)&3
                        okay &= (color[:,::2,::2]==palbits).all(axis=(1,2))
                        for x in np.where(okay)[0]:
                            key=(index,plane,y,int(x))
                            matched+=1
                            if key in tested:continue
                            tested.add(key);entries.append([index,plane,y,int(x),f,offset,nt])
    return {"source":rel(d/"video.wire"),"unit":"bloco 4×4 com pelo menos três índices de tile e o byte de atributos coincidente na posição de VRAM",
            "matches_across_snapshots":matched,"distinct_page_placements":len(tested),"pages_with_exact_blocks":sorted({k[0] for k in tested}),
            "first_witness_page_plane_tileY_blockX_frame_wireOffset_nametable":entries}

def validate(task):
    r,s=task;d=base(r)/"Stages/Maps"/r["id"];stem=f"stage-{s+1:02d}"
    j=grid(d/(stem+".json.gz"));collision=grid(ROOT/j["collision"])
    cpu,g2,jp=load_native(r,s,j);mem=cpu.memory
    ids=np.asarray(j["tiles"],np.uint8);colors=np.asarray(j["attributes"],np.uint8);valid=np.asarray(j["owned"],np.uint8)
    col=np.asarray(collision["cells"],np.uint8)
    def section(a,i):
        return a[(len(j["page_order"])-1-i)*30:(len(j["page_order"])-i)*30,:] if j["axis"]=="Y-" else a[:,i*32:(i+1)*32]
    sections=[tuple(section(a,i) for a in (ids,colors,valid)) for i in range(len(j["page_order"]))]
    page_lookup={p["id"]:p for p in j["page_definitions"]};order=j["order_storage"]
    unique={};dispatch_calls=0;column_calls=0;block_calls=0;tiles_checked=0;coll_checked=0;attrs_checked=0
    for page,screen in enumerate(order):
        desc=page_lookup[screen];ptr=desc["cpu"]
        if g2:
            mem[0x78]=page;mem[0x77]=0;call(cpu,0xef10);assert peek(mem,0)==ptr
        else:
            paddr=0x4b if jp else 0x4a;mem[paddr]=page;mem[paddr+1]=255
            call(cpu,0xdd86 if jp else 0xe043)
            if jp:
                assert list(mem[0x600:0x640])==sum(desc["metatiles"],[])
            else:
                assert peek(mem,0x56)==ptr and list(mem[ptr:ptr+desc["source_bytes"]])==sum(desc["metatiles"],[])
        dispatch_calls+=1
        thresholds=tuple(j["profile_selections"][page]["collision_thresholds"]) if not jp else ()
        cache=(screen,thresholds)
        if cache not in unique:
            if g2:
                grids=[];solids=[];palettes=[]
                for plane in range(j["page_size_tiles"][1]//30):
                    t=np.zeros((30,32),np.uint8);c=np.zeros_like(t);a=np.zeros_like(t)
                    if len(desc["metatiles"])>plane*8:
                        mem[0x3ce],mem[0x3cf]=thresholds
                        for x in range(32):
                            mem[0x78]=page;mem[0x77]=x*8;mem[0x1e]=0
                            call(cpu,0xef10)
                            poke(mem,0,peek(mem,0)+64*plane)
                            call(cpu,0xeeae,0x20+plane*8,0x60+plane)
                            assert list(mem[0x300:0x304])==[7,0x20+8*plane,x,30]
                            t[:,x]=list(mem[0x304:0x322]);column_calls+=1
                            c[:,x]=[(mem[0x6000+256*plane+8*y+x//4]>>(6-2*(x%4)))&3 for y in range(30)]
                        for y in range(min(30,4*(len(desc["metatiles"])-8*plane))):
                            for x in range(32):
                                attr=mem[peek(mem,0x36)+mem[ptr+64*plane+(y//4)*8+x//4]]
                                a[y,x]=(attr>>((y%4//2)*4+(x%4//2)*2))&3
                    grids.append(t);solids.append(c);palettes.append(a)
                unique[cache]=(np.vstack(grids),np.vstack(palettes),np.vstack(solids))
            else:
                h,w=len(desc["metatiles"])*4,32
                it=np.zeros((h,w),np.uint8);ic=np.zeros_like(it);ia=np.zeros_like(it)
                for by,line in enumerate(desc["metatiles"]):
                    for bx,block in enumerate(line):
                        k=("lifeforce-block",block,thresholds)
                        if k not in unique:
                            mem[4]=block;poke(mem,0,0x2000);mem[0x21]=0;mem[0x6e]=0;mem[0x10e]=0
                            if not jp:mem[0x4fc],mem[0x4ff]=thresholds
                            call(cpu,0xe01b if jp else 0xe292,4)
                            t=np.asarray([list(mem[0x704+n*7:0x708+n*7]) for n in range(4)],np.uint8)
                            attr=mem[0x720];a=np.array([[(attr>>((yy//2)*4+(xx//2)*2))&3 for xx in range(4)] for yy in range(4)],np.uint8)
                            c=np.array([[((mem[0x6000+y*8]>>(x*2))&3) if jp else ((mem[0x500+4*y]>>(7-x))&1) for x in range(4)] for y in range(4)],np.uint8)
                            unique[k]=(t,a,c);block_calls+=1
                        for a,q in zip((it,ia,ic),unique[k]):a[by*4:by*4+4,bx*4:bx*4+4]=q
                use=slice(0,30) if j["axis"]=="Y-" else slice(1,25 if s==0 and not jp else 26)
                unique[cache]=it[use],ia[use],ic[use]
        if page>=len(j["page_order"]):continue
        t,a,c=unique[cache];expected,palette,mask=sections[page];keep=mask!=0
        for label,left,right in [("tile",t,expected),("atributo",a,palette),("colisão",c,section(col,page))]:
            if not np.array_equal(left[keep],right[keep]):
                y,x=np.argwhere(keep & (left!=right))[0]
                raise ValueError((r["id"],s,page,label,int(x),int(y),int(left[y,x]),int(right[y,x])))
        n=int(keep.sum());tiles_checked+=n;attrs_checked+=n;coll_checked+=n
    from graphics import palette_nes
    master=palette_nes()
    with Image.open(d/(stem+".png")) as im:
        assert im.size==(ids.shape[1]*8,ids.shape[0]*8)
        for i,(expected,attribute,mask) in enumerate(sections):
            source=(ROOT/j["profile_selections"][i]["file"]).read_bytes()
            patterns=np.frombuffer(source[:4096],np.uint8).reshape(256,2,8)
            bits=np.unpackbits(patterns,axis=2).reshape(256,2,8,8)
            index=bits[:,0]+2*bits[:,1];tile=index[expected]
            palette=np.frombuffer(source[4096:],np.uint8)&63
            rgb=master[np.where(tile==0,palette[0],palette[4*attribute[:,:,None,None]+tile])]
            rgb=rgb.transpose(0,2,1,3,4).reshape(expected.shape[0]*8,256,3)
            x,y=(0,(len(sections)-1-i)*240) if j["axis"]=="Y-" else (i*256,0)
            actual=np.asarray(im.crop((x,y,x+256,y+len(rgb))).convert("RGBA"))
            assert np.array_equal(actual[:,:,3],mask.repeat(8,0).repeat(8,1)*255)
            assert np.array_equal(actual[:,:,:3],rgb),(r["id"],s,i,"pixels do mapa")
    hw=hardware_check(r,s,j,sections)
    evidence=dest(r,s)/"validation.json"
    dump(evidence,{"rom_id":r["id"],"stage":s+1,"cpu":"py65 original PRG with mapped stage banks","native_order_dispatches":dispatch_calls,
         "distinct_native_block_calls":block_calls,"native_column_calls":column_calls,"native_tile_cells_checked":tiles_checked,"attribute_cells_checked":attrs_checked,
         "native_collision_cells_checked":coll_checked,"rendered_pixels_checked":int(ids.size)*64,"physical_order_bytes":len(order),"main_pages":len(j["page_order"]),"continuous_PPU":hw,
         "mask_sha256":sha(valid.tobytes()),"tiles_sha256":sha(ids.tobytes()),"attributes_sha256":sha(colors.tobytes()),"collision_sha256":sha(col.tobytes())})
    print(r["id"],s,tiles_checked,hw["distinct_page_placements"],flush=True)
    return rel(evidence)

if __name__=="__main__":
    pa=argparse.ArgumentParser();pa.add_argument("--jobs",type=int,default=4);pa.add_argument("--select",default="");pa.add_argument("--slot",type=int);a=pa.parse_args()
    jobs=[(r,s) for r,s in stages() if a.select in r["id"] and (a.slot is None or a.slot==s)]
    if a.jobs==1:
        for task in jobs:validate(task)
    else:
        with ProcessPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(validate,jobs))
