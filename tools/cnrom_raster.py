"""Compara as grades do primeiro Gradius com a fila produzida pelo 6502 e as páginas vistas pelo PPU."""
import csv
import json
import gzip
import struct
import numpy as np
from PIL import Image
from py65.devices.mpu6502 import MPU
from common import ROOT,base,corpus,dump,read,rel
from graphics import tiles_nes,palette_nes
from nes_maps import once
from audit_tentacles import stop

def oracle(cpu,prg,j,cache,entry,exit_pc):
    m=cpu.memory;ids=np.array(j["tiles"],np.uint8);attr=np.array(j["attributes"],np.uint8)
    table=j["table_cpu"];st=j["stage"]-1
    def word(a):return struct.unpack_from("<H",prg,a-32768)[0]
    cnt=0
    for index,screen in enumerate(j["page_order"]):
        sub=st if screen else 0
        layout=word(table[1]+2*sub)+56*(screen-(1 if screen and st else 0));desc=word(table[2]+2*sub)
        for bi in range(56):
            val=m[layout+bi];ptr=word(desc+2*val)
            if ptr not in cache:
                m[0xa4:0xa6]=struct.pack("<H",ptr);m[0xaa:0xac]=b'\0\x20';cpu.pc=entry;cpu.x=0
                stop(cpu,{exit_pc})
                line=[list(m[0x703+k*8:0x707+k*8]) for k in range(4)]
                assert all(m[0x700+8*k:0x703+8*k]==bytes([1,32,32*k]) and m[0x707+k*8]==255 for k in range(4))
                cache[ptr]=np.array(line,np.uint8)
            y=4*(bi//8);x=32*index+4*(bi%8)
            assert np.array_equal(ids[y:y+4,x:x+4],cache[ptr])
            selector=m[word(table[3]+2*sub)+val]
            for dy in range(2):
                for dx in range(2):
                    expected=selector>>(4*dy+2*dx)&3
                    assert np.all(attr[y+2*dy:y+2*dy+2,x+2*dx:x+2*dx+2]==expected)
            cnt+=16
    return cnt

def capture_page(cells,colors,v,idx):
    nt=np.frombuffer(v[0x2000+1024*(idx%2):0x2400+1024*(idx%2)],np.uint8)
    tiles=nt[:960].reshape(30,32);attribute=nt[960:].reshape(8,8);hits=[]
    for y in range(0,28,4):
        for x in range(0,32,4):
            a=cells[y:y+4,x:x+4]
            if len(np.unique(a))<3 or not np.array_equal(a,tiles[y:y+4,x:x+4]):continue
            color=colors[y:y+4:2,x:x+4:2]
            if all(int(color[yy,xx])==(int(attribute[y//4,x//4])>>(4*yy+2*xx)&3) for yy in range(2) for xx in range(2)):
                hits.append([x,y])
    return hits

def run(r):
    b=base(r);rid=r["id"];rom=(ROOT/r["rom"]).read_bytes();prg=rom[r["prg_start"]:r["prg_start"]+r["prg_size"]];cpu=MPU(memory=bytearray(32768)+bytearray(prg))
    entry=once(prg,bytes.fromhex("a9f0859aa000a9048598"));end=once(prg,bytes.fromhex("860ea419c004f0"))
    folder=b/"Stages/Maps"/rid/"camera";folder.mkdir(exist_ok=True);records=[];master=palette_nes();cache={}
    for stage in read(folder.parent/"index.json"):
        st=stage["slot"];j=json.loads(gzip.decompress((ROOT/stage["data"]).read_bytes()))
        gids=np.array(j["tiles"],np.uint8);gpal=np.array(j["attributes"],np.uint8)
        count=oracle(cpu,prg,j,cache,entry,end)
        directory=b/"Validation"/rid/f"cnrom-video-{st:02d}";pt=directory/"telas.tsv"
        with pt.open() as f:shots={int(line["page"]):line for line in csv.DictReader(f,delimiter="\t")}
        assert shots and read(directory/"percurso.json")["transition"]
        pages=[];pics=[];matches=0
        for idx in range(len(j["page_order"])):
            nearest=min(shots,key=lambda i:(abs(i-idx),i));shot=shots[nearest];stem=directory/shot["file"];p=stem.with_suffix(".ppu");v=p.read_bytes()
            bank=int(shot["CHR_offset"]);ofs=int(shot["background_pattern"]);physical=r["chr_start"]+bank+ofs
            assert rom[physical:physical+4096]==v[ofs:ofs+4096]
            cells=gids[:,idx*32:(idx+1)*32];colors=gpal[:,idx*32:(idx+1)*32]
            pal=np.frombuffer(v[0x3f00:0x3f10],np.uint8)&63;patterns=tiles_nes(v[ofs:ofs+4096])[cells]
            rgb=master[np.where(patterns==0,pal[0],pal[4*colors.astype(int)[:,:,None,None]+patterns])].transpose(0,2,1,3,4).reshape(224,256,3)
            pics.append(rgb)
            hits=capture_page(cells,colors,v,idx) if nearest==idx else []
            matches+=len(hits)
            pages.append(dict(page=idx,frame=int(shot["frame"]),camera_pixels=int(shot["camera_pixel"]),sample_page=nearest,CHR_file_offset=physical,PPU=rel(p),
                              screenshot=rel(stem.with_suffix(".png")),RAM=rel(stem.with_suffix(".ram")),OAM=rel(stem.with_suffix(".oam")),native_4x4_blocks_at_same_PPU_position=hits))
        im=folder/f"fase-{st:02d}.png";Image.fromarray(np.concatenate(pics,axis=1)).save(im)
        data=folder/f"fase-{st:02d}.json"
        record={"id":stage["id"],"stage":st,"source_map":stage["data"],"pages":pages,"image":rel(im),"data":rel(data),"native_cells":count,"hardware_blocks":matches,"program_cpu_start_stop":[entry,end],
                "transition":read(directory/"percurso.json")["transition"],"route":rel(directory/"percurso.json"),"additional_pages_from_camera":sorted(set(shots)-set(range(len(pages)))),
                "scope":"Terreno decodificado e paleta em uma posição amostrada por página. Cavidades de objetos e mudanças na RAM durante o combate têm seus próprios registros."}
        dump(data,record);records.append({k:record[k] for k in ("id","stage","source_map","image","data","native_cells","hardware_blocks","transition","route")})
    dump(folder/"index.json",records)
    print(r["name"],sum(x["native_cells"] for x in records),sum(x["hardware_blocks"] for x in records))
if __name__=="__main__":
    for r in corpus():
        if r["game"]=="gradius" and r["platform"]=="NES":run(r)
