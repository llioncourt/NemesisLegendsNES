"""Identifica perfis observados na PPU e mede a coincidência da nametable com cada página."""
from collections import Counter
import numpy as np
from common import ROOT,base,dump,file_sha,read,rel,sha
from cartridge_terrain import Layout
from terrain_trace import rows,stages
from page_witness import targets

def compare_nt(model,p,buf):
    tile,attr,mask=model.render_page(model.seq[p])
    banks=np.frombuffer(buf,np.uint8).reshape(4,1024);best=None
    for plane in range(0,len(tile),30):
        t=tile[plane:plane+30];a=attr[plane:plane+30];owned=mask[plane:plane+30]!=0
        h=len(t);offset=0 if model.vertical or model.g2 else 5
        y,x=np.indices((h,32));y+=offset
        for n,row in enumerate(banks):
            actual=row[:960].reshape(30,32)[y,x]
            actual_attr=(row[960+(y//4)*8+x//4]>>((y%4//2)*4+(x%4//2)*2))&3
            eq=(actual==t)&owned;both=eq&(actual_attr==a)
            stats=(int(both.sum()),int(eq.sum()),int((both&(t!=0)).sum()))
            if best is None or stats>best[0]:
                best=(stats,{"nametable":n,"plane":plane//30,"expected_cells":int(owned.sum()),"tiles_equal":stats[1],"tiles_and_attributes_equal":stats[0],"nonzero_both_equal":stats[2],"distinct_expected_tiles":len(np.unique(t[owned]))})
    return best[1]

def select(r,s):
    d=base(r)/"Validation"/r["id"]/f"page-witness-{s+1:02}"
    cap=read(d/"capture.json");trace=rows(d/"video.tsv");order=rows(d/"order.tsv");l=Layout(r,s);result=[]
    active=base(r)/"Validation"/r["id"]/f"raster-{s+1:02}"
    ref={sha(z.read_bytes()) for z in active.glob("profile-*.bin")}
    for p in targets(r,s):
        orig=next(o for o in order if int(o["index"])==p);assist=int(orig["original"])!=p
        assert int(orig["stage"])==s and int(orig["value"])==l.seq[p] and int(orig["prg"])+r["prg_start"]==l.offset(l.order+p)
        hits=[];nt_cache={}
        for i,row in enumerate(trace):
            if int(row["index"])!=p or int(row["stage"])!=s or not row.get("backing"):continue
            if p==0 and int(row["world"])!=0:continue
            raw=(d/row["profile"]).read_bytes();phys=(d/row["backing"]).read_bytes()
            assert raw[:4096]==phys and len(raw)==4112
            if len(set(raw[4096:]))<5:continue
            offsets=list(map(int,row["physical"].split(",")))
            if l.g2:
                c=r["chr_start"];assert phys==b"".join(l.raw[c+o:c+o+1024] for o in offsets)
            else:
                assert sorted(offsets)==list(range(offsets[0],offsets[0]+4096,1024)) and 0<=min(offsets)<=4096 and offsets[0]%4096==0
            if row["nametables"] not in nt_cache:
                nt_cache[row["nametables"]]=compare_nt(l,p,(d/row["nametables"]).read_bytes())
            n=nt_cache[row["nametables"]]
            # When the end page is preloaded under a running boss, wait for the
            # upload to take effect. The unassisted final transition has four frames.
            if assist and int(row["frame"])-int(orig["frame"])<16:continue
            score=(sha(raw) in ref,n["tiles_and_attributes_equal"],n["nonzero_both_equal"],n["tiles_equal"],-int(row["frame"]))
            hits.append((score,i,row,n,raw))
        if not hits:raise ValueError((r["id"],s+1,p,"sem captura de jogo"))
        _,i,row,n,raw=max(hits,key=lambda k:k[0]);pal=raw[4096:];addr=int(row["ppu_fetch"])
        assert 0x2000<=addr<0x3000 and (addr&1023)<960 and 80<=int(row["scanline"])<=140
        result.append({"page":p,"display_condition":"assisted_native_reader" if assist else "unaltered_page_index","stage":s+1,"rom_id":r["id"],"rom_sha256":r["sha256"],
               "order_offset":l.offset(l.order+p),"order_cpu":l.order+p,"screen_id":l.seq[p],"read_frame":int(orig["frame"]),"original_index":int(orig["original"]),"reader_cpu":cap["reader_cpu"],
               "frame":int(row["frame"]),"scanline":int(row["scanline"]),"dot":int(row["dot"]),"world":int(row["world"]),"loader_index_at_capture":int(row["loader"]),"ppu_fetch":addr,"bg_start":int(row["bg"]),
               "physical_chr_offsets":list(map(int,row["physical"].split(","))),"backing_kind":"CHR ROM" if l.g2 else "CHR RAM","palette":list(pal),"pattern_sha256":sha(raw[:4096]),"palette_sha256":sha(pal),
               "file":rel(d/row["profile"]),"physical_file":rel(d/row["backing"]),"nametable_file":rel(d/row["nametables"]),"trace_file":rel(d/"video.tsv"),"trace_line":i+2,"order_file":rel(d/"order.tsv"),
               "collision_thresholds":[int(row["threshold_a"]),int(row["threshold_b"])],"same_full_profile_in_stage_run":sha(raw) in ref,"samples_considered":len(hits),"nametable_agreement":n})
    dump(d/"proof.json",result)
    return result

def main():
    records=[v for r,s in stages() if targets(r,s) for v in select(r,s)]
    conditions=Counter(v["display_condition"] for v in records);assert len(records)==42 and len({(v["rom_id"],v["stage"],v["page"]) for v in records})==42
    dump(ROOT/"Comparacao/paginas-de-borda.json",{"pages":records,"counts":conditions,"criterion":"Leitura do índice pela CPU, leitura de nametable durante o raster visível, igualdade integral das quatro janelas físicas com a tabela de padrões da PPU e 16 bytes de paleta na mesma amostra. A coincidência de células descreve a parte residente na nametable nessa ocasião."})
    print(len(records),dict(conditions),flush=True)

if __name__=="__main__":main()
