"""Conferência independente das ondas, dos ciclos e dos pixels de Gradius II, lendo a PRG e a CHR do cartucho."""
from collections import Counter
from functools import lru_cache
import numpy as np
from PIL import Image
from common import ROOT,corpus,base,read,dump
from graphics import palette_nes
from cartridge_terrain import Layout

def run():
    rom=next(r for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius2")
    raw=(ROOT/rom["rom"]).read_bytes();prg=rom["prg_start"];chr0=rom["chr_start"];master=palette_nes()
    root=base(rom)/"AssetsROM"/rom["id"];assets=read(root/"index-formacoes.json")["assets"]
    idx={a["id"]:a for a in assets+[a for section in ("bancos","ave-de-fogo","chefes-de-fundo") for a in read(root/("index-"+section+".json"))["assets"]]};stats=Counter();members={}
    word=lambda p:raw[p]|raw[p+1]<<8
    signed=lambda v:(v^128)-128
    @lru_cache(maxsize=128)
    def context(stage,tick):
        layout=idx[rom["id"]+"/mapas/fase-"+str(stage)]["source"]
        p=layout["palette_file"];values=iter(raw[p:p+24]);palette=[next(values) if i%4 else 15 for i in range(32)]
        # LDA da tabela de bancos fixa na parte superior da PRG.
        p=prg+rom["prg_size"]-8192+(0xea1d&8191)+8*(stage-1)
        banks=raw[p:p+8]
        for evt in read(root/"eventos-graficos"/f"fase-{stage}.json"):
            if evt["after_scroll_pixel"]>=tick:continue
            for ch in evt["changes"]:
                p=ch["table_file"]
                if ch["op"]=="palette":palette[raw[p]:raw[p]+3]=list(raw[p+1:p+4])
                else:banks=raw[p:p+8]
        return banks,palette
    @lru_cache(maxsize=8)
    def world(stage):
        layer=Layout(rom,stage-1);pages=[layer.render_page(pg) for pg in layer.seq]
        return layer,[np.hstack([p[q] for p in pages]) for q in range(3)]
    @lru_cache(maxsize=128)
    def bg(stage,tick):
        banks,pal=context(stage,tick)
        from_chr=bytes().join(raw[chr0+1024*b:chr0+1024*(b+1)] for b in banks[4:])
        planar=np.frombuffer(from_chr,np.uint8).reshape(256,2,8)
        planes=np.unpackbits(planar[:,:,:,None],axis=3)
        return (planes[:,0]+2*planes[:,1]),np.array(pal)
    def background(a,d,source):
        with Image.open(ROOT/a["file"]) as im:actual=np.array(im.convert("RGBA"))
        for c in source["contexts"]:
            stage=d["stage"];layer,grid=world(stage);l,t,r,b=c["world_tile_box"]
            for order,page,p in c["map_pages"]:assert raw[p]==layer.seq[order]==page
            ids,col,valid=[g[t:b,l:r].copy() for g in grid]
            if c["transparency_outside_writes"]:valid[:]=False
            for x,y,tile,offset in c["writes_xy_tile_file"]:
                assert raw[offset]==tile,(a["id"],offset,tile)
                ids[y,x]=raw[offset];valid[y,x]=True
            for x,y,value in c["written_attributes"]:col[y,x]=value
            tiles,lut=bg(stage,c["scroll"]);pix=tiles[ids]
            lut_idx=np.where(pix,4*col[:,:,None,None]+pix,0)
            colors=master[lut[lut_idx]&63]
            out=np.zeros((*pix.shape,4),np.uint8)
            out[:,:,:,:,:3]=np.where(valid[:,:,None,None,None],colors,0)
            out[:,:,:,:,3]=255*valid[:,:,None,None]
            out=out.transpose(0,2,1,3,4).reshape(8*(b-t),8*(r-l),4)
            assert np.array_equal(out,actual),(a["id"],c["scroll"],(l,t))
            stats["background_contexts_rebuilt_from_chr"]+=1
        stats["backgrounds"]+=1
    for a in assets:
        role=a["role"];d=a.get("details",{});s=a["source"]
        if role=="enemy.wave.background":background(a,d,s)
        if role in ("enemy.formation.pose","enemy.wave.pose"):
            with Image.open(ROOT/a["file"]) as im:actual=np.asarray(im.convert("RGBA"))
            for c in s["contexts"]:
                stage=c.get("stage",d.get("stage"));tick=c.get("after_scroll",c.get("scroll"));banks,lut=context(stage,tick);template=idx[c["record_asset"]]
                rec=d["record"];src=template["source"]["file_offset"];attr=d["attribute"]
                if rec<128:pieces=[(-8,raw[src],raw[src+1]|attr,-8),(-8,raw[src+2],raw[src+3]|attr,0)]
                elif raw[src]&128:pieces=[(-8,raw[src+1],raw[src+2]|attr,-4)]
                else:
                    n=raw[src];assert n%4==0
                    pieces=[]
                    for j in range(n-3,0,-4):
                        y,t,flags,x=raw[src+j:src+j+4];pieces.append((signed(y),t,flags|attr,signed(x)))
                x0=min(p[3] for p in pieces);y0=min(p[0] for p in pieces)
                out=np.zeros((max(p[0] for p in pieces)-y0+16,max(p[3] for p in pieces)-x0+8,4),np.uint8)
                for y,t,flags,x in reversed(pieces):
                    for yy in range(16):
                        sy=15-yy if flags&128 else yy
                        address=4096*(t&1)+16*(t&254)+16*(sy//8)+(sy&7)
                        p=chr0+1024*banks[address//1024]+(address%1024)
                        for xx in range(8):
                            bit=xx if flags&64 else 7-xx
                            pixel=((raw[p]>>bit)&1)+2*((raw[p+8]>>bit)&1)
                            if pixel:out[y-y0+yy,x-x0+xx]=[*master[lut[16+4*(flags&3)+pixel]&63],255]
                assert np.array_equal(out,actual) and [x0,y0]==d["origin"],(a["id"],stage,tick)
                stats["graphics_contexts_rebuilt_from_chr"]+=1
            stats["poses"]+=1
        if role=="enemy.formation.animation" or (role=="enemy.wave.animation" and d["native_cycle"] is not None):
            code=s["selector"]["cycle"];bank3=prg+3*8192
            def byte(cpu):return raw[bank3+(cpu&8191)]
            cursor=0;duration=byte(0xacfe+code)+1;seen=[]
            for i in range(byte(0xad1e+code)+1):
                cursor=cursor-1 if cursor else byte(0xad1e+code)
                seen.append(byte(0xad3e+((1+byte(0xadaa+code)+cursor)&255)))
            assert d["record_cycle"]==seen and d["ticks_per_frame"]==[duration]*len(seen),a["id"]
            assert [idx[v]["details"]["record"] for v in s["frame_assets"]]==seen
            stats["cycles"]+=1
        if role=="enemy.formation.schedule":
            stage=int(a["id"].split("-")[-1]);sheet=read(ROOT/a["file"]);models=sheet["groups"];points=set()
            wave_base=prg+(raw[s["wave_bank_file"]]&15)*8192
            rootptr=word(s["stage_table_file"]);pages=(word(wave_base+rootptr-0x8000+2)-rootptr)//2;all_members=[]
            for page in range(1,pages):
                cmd=wave_base+word(wave_base+rootptr+page*2-0x8000)-0x8000
                while raw[cmd]!=255:
                    count=(raw[cmd+1]>>6)+1
                    for j in range(count):
                        of=cmd+2+2*j
                        all_members.append((page,cmd,of,page*256+raw[cmd]+1,(raw[cmd+1]&63)+64*int(stage>=5),raw[of],raw[of+1]))
                    cmd+=2+2*count
            entries=sheet["entries"]
            assert [(e["page"],e["command_file"],e["member_file"],e["first_scroll"],e["actor"],e["cross"],e["parameter"]) for e in entries]==all_members
            assert all(key in models for e in entries for key in e["groups"])
            stats["all_wave_entries_read"]+=len(entries)
            for m in models.values():
                actor=m["actor"]
                if m["mode"]=="roteiro":
                    st=m["state_table"];bank=raw[s["body_bank_file"]]&15
                    cpuoff=lambda addr:prg+(14+(addr>=0xe000) if addr>=0xc000 else bank if addr<0xa000 else 3)*8192+(addr&8191)
                    ptr=0xf810+2*actor
                    assert st["dispatch_file"]==cpuoff(ptr) and word(cpuoff(ptr))==st["state_table_cpu"]
                    ip=cpuoff(st["state_table_cpu"]+2)
                    assert st["init_pointer_file"]==ip and st["init_cpu"]==word(ip)
                    assert set(m["pose_assets"])=={ref for act in m["actions"] for ref in act["pose_assets"]}
                    for act in m["actions"]:
                        assert act["source"]["instruction_files"]
                        if "animation_asset" in act:assert idx[act["animation_asset"]]["source"]["frame_assets"]==act["pose_assets"]
                    stats["previously_unlinked_entries"]+=len(m["occurrences"])
                assert all(ref in idx for ref in m["pose_assets"]) and (not m["animation_asset"] or m["animation_asset"] in idx)
                for occ in m["occurrences"]:
                    pg=occ["page"];wp=word(s["stage_table_file"])+2*pg
                    assert wave_base+wp-0x8000==occ["page_pointer_file"]
                    cmd=occ["command_file"];off=occ["member_file"]
                    assert cmd>=wave_base+word(occ["page_pointer_file"])-0x8000 and cmd+2<=off<cmd+2+2*(1+(raw[cmd+1]>>6))
                    assert (raw[cmd+1]&63)+(64 if stage>=5 else 0)==actor
                    assert raw[cmd]==occ["trigger"] and raw[off]==occ["cross"] and raw[off+1]==occ["script_parameter"]
                    assert occ["via_actor_02"]==bool(raw[off+1]&128)
                    assert occ["actor_parameter"] in ({raw[off+1],raw[off+1]|1} if raw[off+1]&192==192 else {raw[off+1]})
                    points.add((pg,off))
            assert points=={(e["page"],e["member_file"]) for e in entries if e["groups"]}
            members[stage]={"linked":len(points),"total":len(entries)}
    stats["wave_entries"]=sum(v["linked"] for v in members.values())
    dump(ROOT/"Comparacao/verificacao-formacoes-gradius-ii.json",{"rom":rom["sha256"],"counts":dict(stats),"stage_entries":members})
    print("Gradius II",dict(stats),flush=True)
if __name__=="__main__":run()

