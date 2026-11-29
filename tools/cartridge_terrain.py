"""Mapas nativos VRC4, VRC3 e UxROM. Os endereços são CPU salvo indicação de offset."""
import argparse
import struct
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from common import ROOT,base,dump,read,rel,sha,write
from graphics import palette_nes,tiles_nes
from msx import write_grid
from terrain_trace import dest,rows,stages

def word(data,pos):
    return struct.unpack_from("<H",data,pos)[0]

class Layout:
    def __init__(self,r,s):
        self.r,self.s=r,s
        self.g2=r["game"]=="gradius2"
        self.jp=not self.g2 and r["region"]=="Japan"
        self.count=7 if self.g2 else 6
        self.raw=(ROOT/r["rom"]).read_bytes()
        self.prg=self.raw[r["prg_start"]:r["prg_start"]+r["prg_size"]]
        self.fixed=self.prg[-16384:]
        self.table=0xf300 if self.g2 else 0xc035 if self.jp else 0xc27d
        self.order,self.layout,self.meta,self.attr=[self.fixed_word(self.table+2*(j*self.count+s)) for j in range(4)]
        candidates=[]
        for bank in range(0,len(self.prg)//8192-2,2):
            data=self.prg[bank*8192:(bank+2)*8192]
            seq=data[self.order-0x8000:self.layout-0x8000]
            start=word(data,self.layout-0x8000)
            if not seq or not self.layout<start<self.meta or (start-self.layout)%2:continue
            count=(start-self.layout)//2
            if not 1<=count<=128 or max(seq)>=count:continue
            pointers=struct.unpack_from("<"+"H"*count,data,self.layout-0x8000)
            if min(pointers)==start and max(pointers)<self.meta:candidates.append((bank,data,list(seq),pointers))
        if len(candidates)!=1:raise ValueError(("banco ou tabela ambíguos",r["id"],s,[k[0] for k in candidates]))
        self.bank,self.data,self.seq,self.pages=candidates[0]
        if self.g2:assert self.fixed[0xfd8a-0xc000+s]&15==self.bank
        self.two_planes=self.g2 and self.fixed[0xec3f-0xc000+s]<128
        self.vertical=not self.g2 and s%2==1
        self.blocks,self.block_origins=self.tileset()
        self.attrs=self.take(self.attr,len(self.blocks))
        self.grids={};self.page_meta={}
        bounds=sorted(set(self.pages)|{self.meta})
        for i,ptr in enumerate(self.pages):
            end=bounds[bounds.index(ptr)+1]
            raw=self.take(ptr,end-ptr)
            if self.jp:
                grid=expand_page(raw)
            else:
                grid=raw
            if len(grid) not in (56,64,128):raise ValueError(("tamanho de página",s,i,len(grid)))
            if max(grid)>=len(self.blocks):raise ValueError(("metatile fora do dicionário",s,i,max(grid),len(self.blocks)))
            self.grids[i]=np.frombuffer(grid,np.uint8).reshape(-1,8)
            self.page_meta[i]={"id":i,"cpu":ptr,"rom_offset":self.offset(ptr),"source_bytes":len(raw),"source_sha256":sha(raw),
                               "metatiles":self.grids[i].tolist(),"encoding":"RLE D/E/F e cópia da linha anterior" if self.jp else "8 colunas, índice por byte"}

    def fixed_word(self,addr):return word(self.fixed,addr-0xc000)
    def offset(self,addr):
        assert 0x8000<=addr<0xc000
        return self.r["prg_start"]+self.bank*8192+addr-0x8000
    def take(self,addr,n):
        assert 0x8000<=addr<=addr+n<=0xc000
        return self.data[addr-0x8000:addr-0x8000+n]
    def tileset(self):
        buf=self.take(self.meta,self.attr-self.meta)
        if self.jp:
            p=0;out=bytearray();origins=[]
            while buf[p]!=255:
                command=buf[p];start=p;p+=1;count=(command&127) or 256
                if command&128:
                    out.extend(buf[p:p+count]);p+=count
                else:
                    out.extend(bytes([buf[p]])*count);p+=1
                origins.append([len(out)-count,count,self.offset(self.meta+start),p-start])
            assert p+1==len(buf)
        else:
            out=buf;origins=[[0,len(out),self.offset(self.meta),len(out)]]
        assert len(out)%16==0 and 0<len(out)<=4096
        return np.frombuffer(bytes(out),np.uint8).reshape(-1,4,4),origins

    def render_page(self,ident):
        grid=self.grids[ident];parts=[];attr_parts=[];masks=[]
        if self.g2:       # Cada coluna da PPU escreve 30 tiles. A ROM também usa telas curtas de sete linhas.
            for start in range(0,16 if self.two_planes else 8,8):
                ng=grid[start:start+8]
                tile=np.zeros((30,32),np.uint8);a=np.zeros_like(tile);mask=np.zeros_like(tile)
                if len(ng):
                    ii,aa=expand_blocks(ng,self.blocks,self.attrs)
                    n=min(30,len(ii));tile[:n]=ii[:n];a[:n]=aa[:n];mask[:n]=1
                parts.append(tile);attr_parts.append(a);masks.append(mask)
        else:
            ii,aa=expand_blocks(grid,self.blocks,self.attrs)
            # E073 / DDFB omite a primeira fileira de tiles, E07E / DE0A limita a última.
            use=slice(0,30) if self.vertical else slice(1,25 if self.s==0 and not self.jp else 26)
            parts=[ii[use]];attr_parts=[aa[use]];masks=[np.ones_like(parts[0])]
        return tuple(np.vstack(v) for v in (parts,attr_parts,masks))

def expand_page(data):
    out=[];pos=0
    while len(out)<64:
        op=data[pos];pos+=1
        if op<0xd0:out.append(op);continue
        n=(op&15) or 256
        if op>=0xf0:out.extend([0]*n)
        elif op>=0xe0:out.extend([data[pos]]*n);pos+=1
        else:
            for _ in range(n):
                assert len(out)>=8
                out.append(out[-8])
    assert len(out)==64 and pos==len(data)
    return bytes(out)

def expand_blocks(grid,tileset,palettes):
    h,w=grid.shape
    ids=tileset[grid].transpose(0,2,1,3).reshape(h*4,w*4)
    yy,xx=np.indices((4,4));shifts=(yy//2)*4+(xx//2)*2
    attrs=np.frombuffer(palettes,np.uint8)[grid]
    a=((attrs[:,:,None,None]>>shifts)&3).transpose(0,2,1,3).reshape(h*4,w*4)
    return ids,a.astype(np.uint8)

def ordered_profiles(layout):
    d=dest(layout.r,layout.s)
    extra=base(layout.r)/"Validation"/layout.r["id"]/f"raster-{layout.s+1:02d}"
    bypage=defaultdict(Counter);patterns={};first={};conditions=defaultdict(Counter);files={};observed=set()
    early=extra.with_name(f"early-{layout.s+1:02d}")
    for run,folder in enumerate((d,extra,early)):
        log=rows(folder/"order.tsv");samples=rows(folder/"profiles.tsv")
        valid=[line for line in log if int(line["stage"])==layout.s and int(line["order_cpu"])==layout.order]
        assert valid
        for line in valid:
            pg=int(line["page"]);assert pg<len(layout.seq) and int(line["prg_offset"])==layout.offset(layout.order+pg)-layout.r["prg_start"]
            assert int(line["value"])==layout.seq[pg];observed.add(pg)
        previous_pages=set(bypage)
        for line in samples:
            if int(line["stage"])!=layout.s or int(line["frame"])<int(valid[0]["frame"]):continue
            if layout.g2 and int(line["threshold_b"])==0:continue
            p=int(line["page"]);number=int(line["profile"]);idx=number+100000*run;sl=int(line["scanline"])
            if p in previous_pages:continue
            if run==2:
                # Durante a inicialização, a câmera pode carregar uma tela com os
                # padrões da fase e a paleta anterior. Exija o par completo em jogo.
                test=(folder/f"profile-{number}.bin").read_bytes()
                if not any(q.read_bytes()==test for q in files.values()):continue
            assert 80<=sl<=159
            if idx not in patterns:
                files[idx]=folder/f"profile-{number}.bin"
                raw=files[idx].read_bytes();patterns[idx]=(tiles_nes(raw[:4096]),np.frombuffer(raw[4096:],np.uint8)&63)
            if layout.g2:
                opaque=files[idx].read_bytes()[:4096]
                for z,offset in enumerate(map(int,line["physical_chr_1k"].split(","))):
                    assert opaque[1024*z:1024*z+1024]==layout.raw[layout.r["chr_start"]+offset:layout.r["chr_start"]+offset+1024]
            bypage[p][idx]+=1
            conditions[p][int(line["threshold_a"]),int(line["threshold_b"])]+=1
            first.setdefault((p,idx),int(line["frame"]))
    assert bypage
    selected=[]
    for p in range(len(layout.seq)):
        use=min(bypage,key=lambda j:(abs(p-j),j))
        # Exclui estados de escurecimento quando há uma paleta de jogo no mesmo setor.
        nonfaded=[i for i in bypage[use] if len(set(patterns[i][1].tolist()))>=5]
        ix=min(nonfaded or list(bypage[use]),key=lambda i:(-bypage[use][i],first[use,i]))
        selected.append({"page":p,"profile_page":use,"profile":ix,"frame":first[use,ix],"file":rel(files[ix]),
                         "source":"captura no índice da página" if use==p else "perfil da página amostrada mais próxima",
                         "collision_thresholds":list(conditions[use].most_common(1)[0][0])})
    proof=extra.with_name(f"page-witness-{layout.s+1:02d}")/"proof.json"
    if proof.is_file():
        for e in read(proof):
            p=e["page"];ix=300000+p;raw=(ROOT/e["file"]).read_bytes()
            assert sha(raw[:4096])==e["pattern_sha256"] and sha(raw[4096:])==e["palette_sha256"]
            patterns[ix]=(tiles_nes(raw[:4096]),np.frombuffer(raw[4096:],np.uint8)&63)
            selected[p]={"page":p,"profile_page":p,"profile":ix,"frame":e["frame"],"file":e["file"],
                         "source":"leitor nativo e PPU com índice condicionado" if e["display_condition"]=="assisted_native_reader" else "leitor nativo e PPU com índice original",
                         "display_condition":e["display_condition"],"screen_evidence":rel(proof),"collision_thresholds":e["collision_thresholds"]}
    return selected,patterns,sorted(observed)

def collision_class(layout,tiles,thresholds):
    if layout.jp:
        ptr=layout.fixed_word(0xe157+layout.s*2)
        limits=list(layout.fixed[ptr-0xc000:ptr-0xc000+4])
        codes=list(layout.fixed[0xe17b-0xc000:0xe17b-0xc000+4])
        return np.select([tiles<k for k in limits],codes,default=0).astype(np.uint8)
    lo,hi=thresholds
    if layout.g2:return np.where((tiles==0)|(tiles>=hi),0,np.where(tiles<lo,1,2)).astype(np.uint8)
    return ((tiles>=lo)&(tiles<hi)).astype(np.uint8)

def build(r,s):
    model=Layout(r,s);entries,patterns,seen=ordered_profiles(model)
    b=base(r);rid=r["id"];d=b/"Stages/Maps"/rid;d.mkdir(parents=True,exist_ok=True)
    layers={k:model.render_page(k) for k in model.page_meta}
    master=palette_nes();tiles=[];attrs=[];ownership=[];images=[];collisions=[]
    if model.g2:
        script=model.fixed_word(0xf338+s*2);event_bank=model.fixed[0xfd62-0xc000]&15
        event_prg=model.prg[event_bank*8192:(event_bank+2)*8192]
        # O primeiro ponteiro de eventos pertence à página 1. A tabela começa dois bytes antes.
        first=word(event_prg,script+2-0x8000)
        active_count=(first-script)//2
        assert 2<=active_count<=len(model.seq)
    else:active_count=len(model.seq)
    for p,(ident,entry) in enumerate(zip(model.seq,entries)):
        t,a,mask=layers[ident];patterns8,pal=patterns[entry["profile"]];pix=patterns8[t]
        rgba=master[np.where(pix==0,pal[0],pal[a.astype(int)[:,:,None,None]*4+pix])].transpose(0,2,1,3,4).reshape(t.shape[0]*8,256,3)
        image=Image.fromarray(rgba).convert("RGBA");image.putalpha(Image.fromarray(np.repeat(np.repeat(mask*255,8,axis=0),8,axis=1)))
        c=collision_class(model,t,entry["collision_thresholds"]);c=np.where(mask,c,255)
        tiles.append(t);attrs.append(a);ownership.append(mask);images.append(image);collisions.append(c)
    def merge(items):
        return np.vstack(items[::-1]) if model.vertical else np.hstack(items)
    def assemble(items):
        w,h=items[0].size;img=Image.new("RGBA",(w,len(items)*h) if model.vertical else (w*len(items),h))
        for j,im in enumerate(items[::-1] if model.vertical else items):img.paste(im,(0,h*j) if model.vertical else (w*j,0))
        return img
    label=f"stage-{s+1:02d}";png=d/(label+".png");grid=d/(label+".json.gz")
    order=model.seq[:active_count]
    assemble(images[:active_count]).save(png)
    appendix=None
    if active_count<len(model.seq):
        p=d/(label+"-order-tail.png");assemble(images[active_count:]).save(p);appendix=rel(p)
    ident=rid+f":stage:{s+1:02d}"
    cd=b/"Stages/Collision"/rid/(label+".json.gz")
    write_grid(cd,{"id":ident+":collision","rom_id":rid,"stage":s+1,"format":"classes nativas, 255 sem célula atribuída",
                   "reader_cpu":0xf0e4 if model.g2 else 0xe0fa if model.jp else 0xe30b,
                   "threshold_source":"tabela de quatro limites E157 e códigos E17B" if model.jp else "registros capturados por página",
                   "per_page_thresholds":[k["collision_thresholds"] if not model.jp else None for k in entries],"cells":merge(collisions[:active_count]).tolist()})
    write_grid(grid,{"id":ident,"rom_id":rid,"stage":s+1,"format":"banked-terrain-v1","rom_sha256":r["sha256"],
               "axis":"Y-" if model.vertical else "X+","page_size_tiles":list(layers[0][0].shape[::-1]),"tile_pixels":8,"page_order":order,
               "order_storage":model.seq,"order_tail":model.seq[active_count:],"order_tail_image":appendix,"page_order_rom_offset":model.offset(model.order),
               "page_order_extent":"ponteiro da primeira página e início da tabela seguinte",
               "main_extent":"páginas compartilhadas com a tabela de eventos de spawn" if model.g2 else "todas as entradas da tabela de ordem",
               "bank_8k_at_8000":model.bank,"table_cpu":[model.table+2*(j*model.count+s) for j in range(4)],
               "stage_pointers_cpu":[model.order,model.layout,model.meta,model.attr],"page_definitions":list(model.page_meta.values()),
               "metatile_origins":[{"output_byte":q,"length":n,"rom_offset":rp,"input_bytes":nr} for q,n,rp,nr in model.block_origins],
               "metatile_dictionary":model.blocks.reshape(-1,16).tolist(),"attribute_rom_offset":model.offset(model.attr),"attribute_dictionary":list(model.attrs),
               "tiles":merge(tiles[:active_count]).tolist(),"attributes":merge(attrs[:active_count]).tolist(),"owned":merge(ownership[:active_count]).tolist(),
               "profile_selections":entries,"observed_order_reads":seen,"raster_log":rel(dest(r,s)/"profiles.tsv"),"order_log":rel(dest(r,s)/"order.tsv"),"additional_raster_log":rel(base(r)/"Validation"/r["id"]/f"raster-{s+1:02d}"/"profiles.tsv"),
               "collision":rel(cd),"representation":"tiles e atributos do terreno. Máscara delimita os bytes próprios de cada tela. Objetos, HUD e alterações por eventos são camadas separadas."})
    im=images[0];w,h=im.size
    return {"id":ident,"rom_id":rid,"slot":s+1,"category":"stage","revision_sha256":r["sha256"],"image":rel(png),"data":rel(grid),"collision":rel(cd),
            "source":f"PRG bancos {model.bank:02X}/{model.bank+1:02X}, ordem em CPU {model.order:04X}, páginas {model.layout:04X}, metatiles {model.meta:04X}, cores {model.attr:04X}",
            "method":"tabelas físicas, descompressão regional, renderização de tiles e paleta no meio da tela",
            "dimensions_px":[w,h*active_count] if model.vertical else [w*active_count,h],"pages":active_count,"stored_order_count":len(model.seq),
            "order_tail_image":appendix,"page_definitions":len(model.grids),"metatiles":len(model.blocks),"observed_pages":len(set(seen)&set(range(active_count))),
            "collision_classes":int(np.unique(merge(collisions[:active_count])[merge(ownership[:active_count])>0]).size)}

def main():
    pa=argparse.ArgumentParser();pa.add_argument("--jobs",type=int,default=4);pa.add_argument("--select",default="");args=pa.parse_args()
    tasks=[(r,s) for r,s in stages() if args.select in r["id"]]
    grouped=defaultdict(list)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for (r,s),item in zip(tasks,pool.map(lambda t:build(*t),tasks)):
            grouped[r["id"]].append(item);print(r["name"],s+1,item["pages"],item["dimensions_px"],flush=True)
    for rid,records in grouped.items():dump(ROOT/"BaseNES/Stages/Maps"/rid/"index.json",records)

if __name__=="__main__":main()
